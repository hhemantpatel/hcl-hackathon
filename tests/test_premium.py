"""Tests for the premium engine and the plan / quote routes (owner: Vaibhav).

The expected numbers are the PS 3.12 worked example. Needs the seeded database
(python -m scripts.reset_db). Run from the repo root:  python -m pytest -q tests/test_premium.py
"""
import asyncio
from decimal import Decimal

import pytest

from backend.db import connect
from backend.premium import (
    InvalidMembersError,
    NotOfferedError,
    NotRatedError,
    UnknownAddonError,
    UnknownPlanError,
    family_type,
    plan_premium,
    quote_breakdown,
    round_rupee,
)

NEHA_FAMILY = [35, 33, 6]   # 2 adults + 1 child, eldest in the 31-35 band
TEN_LAKH = 1000000
TWENTY_LAKH = 2000000
FIVE_LAKH = 500000


def breakdown(plan_id, ages, cover, addons=()):
    """Call the async engine from a normal test.

    SelectorEventLoop: psycopg's async mode does not work on Windows' default loop.
    """
    async def go():
        async with await connect() as conn:
            return await quote_breakdown(conn, plan_id, ages, cover, addons)

    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        return runner.run(go())


# ---------- pure functions: no database needed ----------

def test_round_half_up_not_bankers_rounding():
    assert round_rupee(Decimal("29947.50")) == 29948
    assert round_rupee(Decimal("1070.85")) == 1071
    assert round_rupee(Decimal("2.5")) == 3    # Python's round(2.5) would give 2


def test_family_type_from_ages():
    assert family_type([35, 33, 6]) == "2A1C"
    assert family_type([40]) == "1A0C"
    assert family_type([40, 38, 10, 8]) == "2A2C"
    assert family_type([18, 17]) == "1A1C"     # 18 is an adult, 17 a child
    assert family_type([38, 9, 6, 2]) == "1A3C"    # a parent on their own, three children


@pytest.mark.parametrize("ages", [[], [6], [35, -1], [35, 121], [35, 33, 6, 5, 4, 3, 2]])
def test_family_type_rejects_bad_members(ages):
    with pytest.raises(InvalidMembersError):
        family_type(ages)


def test_plan_premium_formula():
    # Family Shield, 20 lakh: 16,500 x 1.65 x 1.10 = 29,947.50 -> 29,948
    assert plan_premium(Decimal("16500"), Decimal("1.65"), Decimal("1.10")) == 29948


# ---------- engine with the seeded rating tables (PS 3.12) ----------

@pytest.mark.parametrize("plan_id, expected", [
    ("OR-CB", 14883), ("OR-CP", 19239), ("BG-FS", 21417), ("HL-PH", 27951),
])
def test_neha_family_ten_lakh(plan_id, expected):
    result = breakdown(plan_id, NEHA_FAMILY, TEN_LAKH)
    assert result["planPremium"] == expected
    assert result["familyType"] == "2A1C"
    assert result["ageBand"] == "31-35"


def test_twenty_lakh_rounds_half_up():
    assert breakdown("BG-FS", NEHA_FAMILY, TWENTY_LAKH)["planPremium"] == 29948


def test_breakdown_with_two_addons():
    result = breakdown("BG-FS", NEHA_FAMILY, TEN_LAKH, ["CRITICAL_ILLNESS", "PERSONAL_ACCIDENT"])
    assert result["basePremium"] == 11800
    assert result["planPremium"] == 21417
    assert result["discount"] == 1071                 # 5% of 21,417, half up
    assert result["addonsTotal"] == 2950              # 2,300 + 650
    assert result["total"] == 23296
    assert [a["code"] for a in result["addons"]] == ["CRITICAL_ILLNESS", "PERSONAL_ACCIDENT"]
    # SS-C2: every part adds up to the total
    assert (result["planPremium"] - result["discount"] + result["addonsTotal"]
            + result["taxes"]) == result["total"]


def test_duplicate_addon_counted_once():
    result = breakdown("BG-FS", NEHA_FAMILY, TEN_LAKH, ["OPD", "OPD"])
    assert result["addonsTotal"] == 1400


def test_eldest_55_is_not_rated():
    with pytest.raises(NotRatedError):
        breakdown("BG-FS", [55, 50], TEN_LAKH)


def test_premier_health_not_offered_at_five_lakh():
    with pytest.raises(NotOfferedError):
        breakdown("HL-PH", NEHA_FAMILY, FIVE_LAKH)


def test_unknown_plan_and_addon():
    with pytest.raises(UnknownPlanError):
        breakdown("NOPE", NEHA_FAMILY, TEN_LAKH)
    with pytest.raises(UnknownAddonError):
        breakdown("BG-FS", NEHA_FAMILY, TEN_LAKH, ["GOLD_CARD"])


# ---------- GET /api/plans (public) ----------

# Six synthetic plans added by the team on 7 Dec (seed.sql), sold at 5 and 20 lakh only.
EXTRA_PLANS = {"SL-EC", "SL-YF", "MA-CS", "MA-MC", "KG-SH", "KG-TP"}

def test_plan_list_has_the_four_ps_premiums(client):
    response = client.get("/api/plans", params={"members": "35,33,6", "cover": TEN_LAKH})
    assert response.status_code == 200
    body = response.json()
    premiums = [(p["planName"], p["annualPremium"]) for p in body["plans"]]
    assert premiums == [("Care Basic", 14883), ("Care Plus", 19239),
                        ("Family Shield", 21417), ("Premier Health", 27951)]   # cheapest first
    # The six extra plans are sold only at 5 and 20 lakh, so at 10 lakh they are "not offered"
    # and the PS demo (scenario 4) still shows exactly these four plans.
    assert {p["planId"] for p in body["notOffered"]} == EXTRA_PLANS


def test_plan_list_same_value_as_breakdown(client):
    # SS-C3: the plan card and the breakdown show the same premium
    card = client.get("/api/plans", params={"members": "35,33,6", "cover": TWENTY_LAKH}).json()
    shield = next(p for p in card["plans"] if p["planId"] == "BG-FS")
    preview = client.post("/api/quotes/preview", json={
        "planId": "BG-FS", "members": NEHA_FAMILY, "cover": TWENTY_LAKH}).json()
    assert shield["annualPremium"] == preview["planPremium"] == 29948


def test_plan_list_five_lakh_lists_premier_as_not_offered(client):
    body = client.get("/api/plans", params={"members": "35,33,6", "cover": FIVE_LAKH}).json()
    ids = [p["planId"] for p in body["plans"]]
    assert set(ids) == {"OR-CB", "OR-CP", "BG-FS"} | EXTRA_PLANS
    assert ids.index("OR-CB") < ids.index("OR-CP") < ids.index("BG-FS")   # cheapest first
    assert body["notOffered"] == [{"planId": "HL-PH", "planName": "Premier Health"}]


@pytest.mark.parametrize("params", [
    {"members": "55,50", "cover": TEN_LAKH},       # eldest outside the age table: not rated
    {"members": "abc", "cover": TEN_LAKH},         # not ages
    {"members": "6", "cover": TEN_LAKH},           # no adult
    {"members": "35,33,6", "cover": 123},          # cover not in the rating table
    {"members": "35,33,6", "cover": -5},           # negative cover
])
def test_plan_list_bad_input_gives_422(client, params):
    assert client.get("/api/plans", params=params).status_code == 422


def test_plan_list_not_rated_message(client):
    response = client.get("/api/plans", params={"members": "55,50", "cover": TEN_LAKH})
    assert "Not rated" in response.json()["detail"]


# ---------- POST /api/quotes/preview (public) ----------

def test_preview_full_breakdown(client):
    response = client.post("/api/quotes/preview", json={
        "planId": "BG-FS", "members": NEHA_FAMILY, "cover": TEN_LAKH,
        "addons": ["CRITICAL_ILLNESS", "PERSONAL_ACCIDENT"]})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 23296
    assert body["planName"] == "Family Shield"
    assert body["familyFactor"] == 1.65 and body["ageFactor"] == 1.1


@pytest.mark.parametrize("payload, status", [
    ({"planId": "NOPE", "members": [35], "cover": TEN_LAKH}, 404),
    ({"planId": "BG-FS", "members": [55, 50], "cover": TEN_LAKH}, 422),
    ({"planId": "HL-PH", "members": [35], "cover": FIVE_LAKH}, 422),
    ({"planId": "BG-FS", "members": [35], "cover": TEN_LAKH, "addons": ["GOLD_CARD"]}, 422),
    ({"planId": "BG-FS", "members": [], "cover": TEN_LAKH}, 422),
])
def test_preview_errors(client, payload, status):
    assert client.post("/api/quotes/preview", json=payload).status_code == status


def test_single_parent_and_larger_families_are_rated():
    # A parent on their own (for example after a death) with children, and 3 or 4 children with
    # two parents: each child adds 0.10 to the family factor, as in the PS rows.
    one_child = breakdown("BG-FS", [38, 9], TEN_LAKH)
    assert one_child["familyType"] == "1A1C" and str(one_child["familyFactor"]) == "1.10"
    three_children = breakdown("BG-FS", [38, 9, 6, 2], TEN_LAKH)
    assert three_children["familyType"] == "1A3C" and str(three_children["familyFactor"]) == "1.30"
    four_children = breakdown("BG-FS", [40, 38, 12, 9, 6, 2], TEN_LAKH)
    assert four_children["familyType"] == "2A4C" and str(four_children["familyFactor"]) == "1.95"
    # Still not rated online: three adults. The message says what we do price.
    with pytest.raises(NotRatedError) as refused:
        breakdown("BG-FS", [60, 35, 33], TEN_LAKH)
    assert "one or two adults" in str(refused.value)
