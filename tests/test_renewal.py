"""Renew now (PS SS-F3): each policy year is paid exactly once. Owner: Hemant.

A temporary customer gets a policy that ends 20 days after DEMO_TODAY (26 Nov 2026), so the
renewal window (60 days before expiry to 30 days after) is open. Everything is deleted again.
"""
import uuid
from datetime import date, timedelta

import psycopg
import pytest

from backend.config import DATABASE_URL, DEMO_TODAY
from backend.security import create_access_token

EMAIL = "pytest.renewal@example.com"


def delete_renewal_user():
    with psycopg.connect(DATABASE_URL) as conn:
        policies = "SELECT p.id FROM policies p JOIN users u ON u.id = p.customer_id WHERE u.email = %s"
        conn.execute(f"DELETE FROM installments WHERE policy_id IN ({policies})", (EMAIL,))
        conn.execute(f"DELETE FROM payments WHERE policy_id IN ({policies})", (EMAIL,))
        conn.execute(f"DELETE FROM policies WHERE id IN ({policies})", (EMAIL,))
        conn.execute("DELETE FROM audit_log WHERE user_id IN (SELECT id FROM users WHERE email = %s)", (EMAIL,))
        conn.execute("DELETE FROM users WHERE email = %s", (EMAIL,))


def make_policy(days_left):
    # A one-year policy, year 1 already paid, that ends `days_left` days after DEMO_TODAY.
    end = DEMO_TODAY + timedelta(days=days_left)
    start = date(end.year - 1, end.month, end.day) + timedelta(days=1)
    with psycopg.connect(DATABASE_URL) as conn:
        user_id = conn.execute("SELECT id FROM users WHERE email = %s", (EMAIL,)).fetchone()[0]
        policy_id = conn.execute(
            "INSERT INTO policies (policy_no, customer_id, plan_id, sum_insured, start_date, end_date,"
            " free_look_end, premium_paid, wording_version) VALUES (%s, %s, 'OR-CP', 1000000, %s, %s,"
            " %s, 10000, '2025.1') RETURNING id",
            (f"POL-PYTEST-{uuid.uuid4().hex[:8]}", user_id, start, end, start + timedelta(days=29)),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO installments (policy_id, policy_year, year_start, year_end, amount)"
            " VALUES (%s, 1, %s, %s, 10000)", (policy_id, start, end))
    return policy_id


@pytest.fixture
def renewal_headers():
    delete_renewal_user()
    with psycopg.connect(DATABASE_URL) as conn:
        user_id = conn.execute(
            "INSERT INTO users (email, mobile, password_hash) VALUES (%s, '9999999904', 'not-used')"
            " RETURNING id", (EMAIL,)).fetchone()[0]
    yield {"Authorization": "Bearer " + create_access_token({"id": user_id, "role": "CUSTOMER"})}
    delete_renewal_user()


def renew(client, headers, policy_id, token="test@okbank", key=None):
    body = {"idempotencyKey": key or str(uuid.uuid4()), "method": "UPI", "sandboxToken": token}
    return client.post(f"/api/policies/{policy_id}/renew", headers=headers, json=body)


def test_each_policy_year_is_paid_once(client, renewal_headers):
    policy_id = make_policy(days_left=20)
    listed = client.get("/api/policies", headers=renewal_headers).json()["items"][0]
    assert listed["canRenew"] and listed["renewalAmount"] == "10000.00"

    # A failed payment pays nothing, and the customer may try again.
    failed = renew(client, renewal_headers, policy_id, token="test@fail")
    assert failed.status_code == 201 and failed.json()["status"] == "FAILED"

    key = str(uuid.uuid4())
    paid = renew(client, renewal_headers, policy_id, key=key)
    assert paid.status_code == 201
    assert paid.json()["status"] == "SUCCESS" and paid.json()["policyYear"] == 2

    # Retry with the SAME key (lost reply): the first receipt again, no new charge.
    retry = renew(client, renewal_headers, policy_id, key=key)
    assert retry.status_code == 200 and retry.json()["paymentId"] == paid.json()["paymentId"]

    # A NEW key (second tab): year 2 is paid, the window has moved a year on -> refused.
    second_tab = renew(client, renewal_headers, policy_id)
    assert second_tab.status_code == 409 and "Renewal opens" in second_tab.json()["detail"]

    with psycopg.connect(DATABASE_URL) as conn:
        years = conn.execute(
            "SELECT policy_year, year_start, year_end FROM installments WHERE policy_id = %s"
            " ORDER BY policy_year", (policy_id,)).fetchall()
        successes = conn.execute(
            "SELECT COUNT(*) FROM payments WHERE policy_id = %s AND status = 'SUCCESS'",
            (policy_id,)).fetchone()[0]
    assert [y[0] for y in years] == [1, 2] and successes == 1
    assert years[1][1] == years[0][2] + timedelta(days=1)    # no gap in cover


def test_database_refuses_a_second_payment_for_the_same_year(client, renewal_headers):
    # Even if the route code had a bug, the database itself refuses a second paid year 2.
    policy_id = make_policy(days_left=20)
    assert renew(client, renewal_headers, policy_id).status_code == 201
    with psycopg.connect(DATABASE_URL) as conn:
        with pytest.raises(psycopg.errors.UniqueViolation):     # ux_successful_renewal
            conn.execute(
                "INSERT INTO payments (policy_id, policy_year, idempotency_key, method, amount, status)"
                " VALUES (%s, 2, %s, 'UPI', 10000, 'SUCCESS')", (policy_id, str(uuid.uuid4())))
    with psycopg.connect(DATABASE_URL) as conn:
        with pytest.raises(psycopg.errors.UniqueViolation):     # installments UNIQUE (policy, year)
            conn.execute(
                "INSERT INTO installments (policy_id, policy_year, year_start, year_end, amount)"
                " VALUES (%s, 2, '2027-01-01', '2027-12-31', 10000)", (policy_id,))


@pytest.mark.parametrize("days_left, message", [
    (100, "Renewal opens"),        # too early: the window opens 60 days before expiry
    (-40, "grace period has ended"),  # expired 40 days ago: the 30-day grace is over
])
def test_renewal_only_inside_the_window(client, renewal_headers, days_left, message):
    policy_id = make_policy(days_left)
    response = renew(client, renewal_headers, policy_id)
    assert response.status_code == 409 and message in response.json()["detail"]


def test_cannot_renew_someone_elses_policy(client, renewal_headers, customer_headers):
    policy_id = make_policy(days_left=20)
    assert renew(client, customer_headers, policy_id).status_code == 404
