"""Tests for add-ons and saved quotes (owner: Vaibhav). SS-C4, SS-C5.

Needs the seeded database (python -m scripts.reset_db). DEMO_TODAY = 2026-11-26 (.env default),
so a quote saved "today" is valid till 3 Dec 2026.
"""
import re
from datetime import date

import psycopg
import pytest

from backend.config import DATABASE_URL, DEMO_TODAY
from backend.security import create_access_token

QUOTES_URL = "/api/quotes"
EMAIL = "pytest.quotes@example.com"
FAMILY_SHIELD_WITH_ADDONS = {
    "planId": "BG-FS", "members": [35, 33, 6], "cover": 1000000,
    "addons": ["CRITICAL_ILLNESS", "PERSONAL_ACCIDENT"],
}


def delete_quote_user(conn):
    # children first (foreign keys): the user's quotes, then the user
    conn.execute("DELETE FROM quotes WHERE customer_id IN (SELECT id FROM users WHERE email = %s)", (EMAIL,))
    conn.execute("DELETE FROM users WHERE email = %s", (EMAIL,))


@pytest.fixture
def customer():
    """A temporary customer: yields (user_id, login headers); removed again after the test."""
    with psycopg.connect(DATABASE_URL) as conn:   # the "with" block commits at the end
        delete_quote_user(conn)                    # in case a crashed run left one behind
        user_id = conn.execute(
            "INSERT INTO users (email, mobile, password_hash) VALUES (%s, '9999999911', 'not-used')"
            " RETURNING id", (EMAIL,)).fetchone()[0]
    yield user_id, {"Authorization": "Bearer " + create_access_token({"id": user_id, "role": "CUSTOMER"})}
    with psycopg.connect(DATABASE_URL) as conn:
        delete_quote_user(conn)


def quote_rows(user_id):
    with psycopg.connect(DATABASE_URL) as conn:
        return conn.execute(
            "SELECT quote_ref, plan_id, sum_insured, member_ages, plan_premium, discount, addon_codes,"
            " addons_total, total, valid_till FROM quotes WHERE customer_id = %s", (user_id,)).fetchall()


# ---------- add-ons ----------

def test_addons_list_comes_from_the_table(client):
    response = client.get("/api/addons")
    assert response.status_code == 200
    assert [(a["code"], a["price"]) for a in response.json()] == [
        ("CRITICAL_ILLNESS", 2300), ("OPD", 1400), ("PERSONAL_ACCIDENT", 650)]


# ---------- save quote (login required) ----------

def test_save_quote_without_token_gives_401(client):
    assert client.post(QUOTES_URL, json=FAMILY_SHIELD_WITH_ADDONS).status_code == 401


def test_save_quote_with_a_bad_token_gives_401(client):
    response = client.post(QUOTES_URL, json=FAMILY_SHIELD_WITH_ADDONS,
                           headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


def test_save_quote(client, customer):
    user_id, headers = customer
    response = client.post(QUOTES_URL, json=FAMILY_SHIELD_WITH_ADDONS, headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()

    assert re.fullmatch(r"FS-10L-2026-\d{4}", body["quoteRef"])
    assert body["validTill"] == "2026-12-03"            # DEMO_TODAY 26 Nov 2026 + 7 days (SS-C5)
    assert date.fromisoformat(body["validTill"]) == date(2026, 12, 3)
    assert DEMO_TODAY == date(2026, 11, 26)
    assert body["total"] == 23296
    assert isinstance(body["quoteId"], int)

    # SS-C4: every part of the price and the add-ons are stored with the quote
    [row] = quote_rows(user_id)
    ref, plan_id, cover, ages, plan_premium, discount, addon_codes, addons_total, total, valid_till = row
    assert (ref, plan_id, cover, ages) == (body["quoteRef"], "BG-FS", 1000000, [35, 33, 6])
    assert (plan_premium, discount, addons_total, total) == (21417, 1071, 2950, 23296)
    assert addon_codes == ["CRITICAL_ILLNESS", "PERSONAL_ACCIDENT"]
    assert valid_till == date(2026, 12, 3)


def test_two_saved_quotes_get_different_refs(client, customer):
    user_id, headers = customer
    first = client.post(QUOTES_URL, json=FAMILY_SHIELD_WITH_ADDONS, headers=headers).json()
    second = client.post(QUOTES_URL, json=FAMILY_SHIELD_WITH_ADDONS, headers=headers).json()
    assert first["quoteRef"] != second["quoteRef"]
    assert len(quote_rows(user_id)) == 2


def test_price_is_worked_out_by_the_server(client, customer):
    # A browser cannot send its own price: extra fields are ignored, the engine prices it.
    user_id, headers = customer
    payload = {**FAMILY_SHIELD_WITH_ADDONS, "total": 1, "planPremium": 1}
    body = client.post(QUOTES_URL, json=payload, headers=headers).json()
    assert body["total"] == 23296


@pytest.mark.parametrize("payload, status", [
    ({"planId": "BG-FS", "members": [55, 50], "cover": 1000000}, 422),   # not rated
    ({"planId": "HL-PH", "members": [35], "cover": 500000}, 422),        # not offered
    ({"planId": "NOPE", "members": [35], "cover": 1000000}, 404),        # unknown plan
])
def test_save_quote_errors_store_nothing(client, customer, payload, status):
    user_id, headers = customer
    assert client.post(QUOTES_URL, json=payload, headers=headers).status_code == status
    assert quote_rows(user_id) == []
