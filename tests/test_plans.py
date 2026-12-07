"""Tests for plan search, filters, sort and compare (owner: Vaibhav). SS-B2..B4, SS-C3.

Needs the seeded database (python -m scripts.reset_db).
Seed (PS 3.12), Neha's family [35, 33, 6] at 10 lakh:
    Care Basic 14,883 (10% co-pay, 36 m) | Care Plus 19,239 (36 m) | Family Shield 21,417 (24 m)
    | Premier Health 27,951 (12 m, maternity)
"""
import pytest

PLANS_URL = "/api/plans"
COMPARE_URL = "/api/plans/compare"
NEHA = {"members": "35,33,6", "cover": 1000000}


def plan_ids(client, **filters):
    response = client.get(PLANS_URL, params={**NEHA, **filters})
    assert response.status_code == 200, response.text
    return [p["planId"] for p in response.json()["plans"]]


# ---------- filters (SS-B4) ----------

def test_no_copay_removes_care_basic(client):
    assert plan_ids(client, noCopay="true") == ["OR-CP", "BG-FS", "HL-PH"]


def test_maternity_keeps_only_premier_health(client):
    assert plan_ids(client, maternity="true") == ["HL-PH"]


@pytest.mark.parametrize("q, expected", [
    ("shield", ["BG-FS"]),            # plan name, any case
    ("ORION", ["OR-CB", "OR-CP"]),    # insurer name
    ("care", ["OR-CB", "OR-CP"]),
    ("zzz", []),
])
def test_search_by_plan_or_insurer(client, q, expected):
    assert plan_ids(client, q=q) == expected


def test_search_text_with_like_wildcards_is_literal(client):
    # "%" and "_" are matched as plain characters, not as "anything"
    assert plan_ids(client, q="%") == []
    assert plan_ids(client, q="_") == []


def test_max_premium(client):
    assert plan_ids(client, maxPremium=20000) == ["OR-CB", "OR-CP"]


def test_filters_combine(client):
    assert plan_ids(client, noCopay="true", maxPremium=22000) == ["OR-CP", "BG-FS"]


def test_no_match_is_an_empty_list_not_an_error(client):
    response = client.get(PLANS_URL, params={**NEHA, "maxPremium": 1})
    assert response.status_code == 200
    assert response.json()["plans"] == []


def test_max_premium_uses_the_same_value_as_the_card(client):
    # SS-C3: the SQL filter and the displayed premium must agree to the rupee.
    # 20 lakh includes the half-up case: Family Shield 29,947.50 -> 29,948.
    for cover in (500000, 1000000, 2000000):
        cards = client.get(PLANS_URL, params={"members": "35,33,6", "cover": cover}).json()["plans"]
        for card in cards:
            premium = card["annualPremium"]
            assert card["planId"] in plan_ids(client, cover=cover, maxPremium=premium)
            assert card["planId"] not in plan_ids(client, cover=cover, maxPremium=premium - 1)


def test_popular_label_comes_from_the_plans_table(client):
    # SS-B5: the seed marks Family Shield as popular
    plans = client.get(PLANS_URL, params=NEHA).json()["plans"]
    assert [p["planId"] for p in plans if p["popular"]] == ["BG-FS"]
    compared = client.get(COMPARE_URL, params={"ids": "BG-FS,OR-CP"}).json()["plans"]
    assert [p["popular"] for p in compared] == [True, False]


# ---------- sort (in SQL) ----------

@pytest.mark.parametrize("sort, expected", [
    ("premium", ["OR-CB", "OR-CP", "BG-FS", "HL-PH"]),
    ("premium_desc", ["HL-PH", "BG-FS", "OR-CP", "OR-CB"]),
    ("wait", ["HL-PH", "BG-FS", "OR-CB", "OR-CP"]),        # 12, 24, then 36 months by premium
    ("hospitals", ["HL-PH", "BG-FS", "OR-CB", "OR-CP"]),   # 11,500 / 9,800 / 6,200 / 6,200
    ("claims", ["HL-PH", "BG-FS", "OR-CB", "OR-CP"]),      # 97 / 96 / 94 / 94
])
def test_sort(client, sort, expected):
    assert plan_ids(client, sort=sort) == expected


def test_unknown_sort_gives_422(client):
    assert client.get(PLANS_URL, params={**NEHA, "sort": "name; DROP TABLE plans"}).status_code == 422


# ---------- compare (SS-B3) ----------

def test_compare_three_plans_in_the_picked_order(client):
    response = client.get(COMPARE_URL, params={"ids": "HL-PH,OR-CP,BG-FS"})
    assert response.status_code == 200
    plans = response.json()["plans"]
    assert [p["planId"] for p in plans] == ["HL-PH", "OR-CP", "BG-FS"]
    for key in ("roomRent", "copayPct", "pedWaitMonths", "restoration", "maternityCover",
                "cashlessHospitals", "claimSettlementPct"):
        assert key in plans[0]
    assert all(p["annualPremium"] is None for p in plans)   # no family given: no premiums


def test_compare_four_plans_gives_422(client):
    response = client.get(COMPARE_URL, params={"ids": "OR-CB,OR-CP,BG-FS,HL-PH"})
    assert response.status_code == 422


def test_compare_unknown_plan_gives_404(client):
    assert client.get(COMPARE_URL, params={"ids": "OR-CP,NOPE"}).status_code == 404


def test_compare_with_family_shows_engine_premiums(client):
    response = client.get(COMPARE_URL, params={"ids": "OR-CP,BG-FS,HL-PH", **NEHA})
    premiums = [p["annualPremium"] for p in response.json()["plans"]]
    assert premiums == [19239, 21417, 27951]


def test_compare_not_offered_cover_has_no_premium(client):
    response = client.get(COMPARE_URL, params={"ids": "BG-FS,HL-PH", "members": "35,33,6",
                                               "cover": 500000})
    premiums = {p["planId"]: p["annualPremium"] for p in response.json()["plans"]}
    assert premiums["HL-PH"] is None
    assert premiums["BG-FS"] is not None


def test_compare_duplicate_ids_count_once(client):
    response = client.get(COMPARE_URL, params={"ids": "BG-FS,BG-FS,OR-CP,OR-CP"})
    assert [p["planId"] for p in response.json()["plans"]] == ["BG-FS", "OR-CP"]
