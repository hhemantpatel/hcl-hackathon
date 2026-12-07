"""Staff roles (PS 3.3, SS-G5) and the KYC portal (SS-A2, SS-A5). Owner: Hemant.

Needs the seeded demo data (python -m scripts.reset_db): the staff accounts, Priya's claim
CL-26-0389 (INR 90,000) and Neha's claim CL-26-0388 (INR 1,25,000), password Demo@1234.
Every test puts the demo rows back the way it found them, so the live demo still works.
"""
import uuid

import psycopg
import pytest

from backend.config import DATABASE_URL
from backend.routers.auth import KYC_MISMATCH
from tests.test_auth_claims import NEW_USER, headers_for, remove_new_user

OFFICER = "claims.officer@secureshield.example"
MANAGER = "claims.manager@secureshield.example"
UNDERWRITER = "underwriter@secureshield.example"
ADMIN = "admin@secureshield.example"


def restore_claim(claim_no, status):
    # Undo a test decision: the demo claim goes back to "not decided".
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(
            "DELETE FROM audit_log WHERE entity = 'claim' AND action LIKE 'CLAIM_%%'"
            " AND entity_id = (SELECT id FROM claims WHERE claim_no = %s)", (claim_no,))
        conn.execute(
            "UPDATE claims SET status = %s, decision = NULL, approved_amount = NULL,"
            " decision_note = NULL, decided_by = NULL, decided_on = NULL WHERE claim_no = %s",
            (status, claim_no))


# ---------- who may use the staff desk ----------

@pytest.mark.parametrize("path", ["/api/staff/claims", "/api/staff/proposals",
                                  "/api/staff/documents", "/api/staff/ai-logs"])
def test_staff_routes_refuse_customers_and_visitors(client, path):
    assert client.get(path).status_code == 401                                   # not logged in
    assert client.get(path, headers=headers_for(client, "9876543210")).status_code == 403  # Neha


def test_each_staff_role_sees_only_its_own_desk(client):
    officer = headers_for(client, OFFICER)
    assert client.get("/api/staff/claims", headers=officer).status_code == 200
    assert client.get("/api/staff/proposals", headers=officer).status_code == 403
    assert client.get("/api/staff/ai-logs", headers=officer).status_code == 403
    admin = headers_for(client, ADMIN)
    docs = client.get("/api/staff/documents", headers=admin).json()
    assert docs and all(d["indexed"] for d in docs)
    assert client.get("/api/staff/ai-logs", headers=admin).status_code == 200


def test_register_cannot_create_staff(client):
    # PS 3.3: "Staff accounts must never be creatable through the public registration form."
    remove_new_user()
    try:
        response = client.post("/api/auth/register", json={**NEW_USER, "role": "ADMIN"})
        assert response.status_code == 201
        assert response.json()["profile"]["role"] == "CUSTOMER"
    finally:
        remove_new_user()


# ---------- claims queue with the authority limit (SS-G5) ----------

def test_officer_decides_within_the_limit(client):
    officer = headers_for(client, OFFICER)
    queue = {c["claimNo"]: c for c in client.get("/api/staff/claims", headers=officer).json()}
    assert queue["CL-26-0389"]["canDecide"] and not queue["CL-26-0388"]["canDecide"]
    try:
        response = client.post("/api/staff/claims/CL-26-0389/decision", headers=officer,
                               json={"decision": "APPROVE", "approvedAmount": "80000",
                                     "note": "Room rent above the plan limit deducted"})
        assert response.status_code == 200
        assert response.json()["approvedAmount"] == "80000.00"
        # The customer (Priya) sees the decision on her tracker.
        detail = client.get("/api/claims/CL-26-0389", headers=headers_for(client, "9876543211")).json()
        assert detail["status"] == "DECIDED"
        assert detail["steps"][3]["status"] == "DONE"
        assert detail["steps"][3]["note"].startswith("Approved: INR 80,000.00")
        # A second decision on the same claim is refused.
        again = client.post("/api/staff/claims/CL-26-0389/decision", headers=officer,
                            json={"decision": "REJECT", "note": "second try"})
        assert again.status_code == 409
    finally:
        restore_claim("CL-26-0389", "DOCUMENTS_COMPLETE")


def test_claim_above_one_lakh_needs_the_senior_manager(client):
    try:
        officer = client.post("/api/staff/claims/CL-26-0388/decision", headers=headers_for(client, OFFICER),
                              json={"decision": "APPROVE", "note": "officer tries"})
        assert officer.status_code == 403                      # INR 1,25,000 is above 1,00,000
        manager = headers_for(client, MANAGER)
        too_much = client.post("/api/staff/claims/CL-26-0388/decision", headers=manager,
                               json={"decision": "APPROVE", "approvedAmount": "130000", "note": "too much"})
        assert too_much.status_code == 422                     # more than the amount claimed
        ok = client.post("/api/staff/claims/CL-26-0388/decision", headers=manager,
                         json={"decision": "APPROVE", "note": "Within policy terms"})
        assert ok.status_code == 200 and ok.json()["approvedAmount"] == "125000.00"
    finally:
        restore_claim("CL-26-0388", "ELIGIBILITY_CHECK")


def test_incomplete_file_cannot_be_decided(client):
    restore_claim("CL-26-0389", "INTIMATED")   # pretend the documents are still due
    try:
        response = client.post("/api/staff/claims/CL-26-0389/decision", headers=headers_for(client, OFFICER),
                               json={"decision": "REJECT", "note": "no documents"})
        assert response.status_code == 409
    finally:
        restore_claim("CL-26-0389", "DOCUMENTS_COMPLETE")


# ---------- underwriter review, KYC portal and the KYC gate on payment ----------

def make_referred_proposal(user_id):
    # A quote for one adult aged 36 and a proposal that the rules sent to an underwriter.
    with psycopg.connect(DATABASE_URL) as conn:
        quote_id = conn.execute(
            "INSERT INTO quotes (quote_ref, customer_id, plan_id, sum_insured, member_ages, base_premium,"
            " family_factor, age_factor, plan_premium, discount, addon_codes, addons_total, taxes, total,"
            " valid_till) VALUES ('PYTEST-UW', %s, 'OR-CP', 1000000, '{36}', 10600, 1.00, 1.00, 10600,"
            " 530, '{}', 0, 0, 10070, '2026-12-03') RETURNING id", (user_id,)).fetchone()[0]
        proposal_id = conn.execute(
            "INSERT INTO proposals (quote_id, status, uw_reason, nominee_name, nominee_relationship,"
            " nominee_share, address, declaration_accepted, wording_read) VALUES (%s, 'REFERRED',"
            " 'Heart disease declared within 5 years', 'Test Nominee', 'SPOUSE', 100, 'Pune 411001',"
            " true, true) RETURNING id", (quote_id,)).fetchone()[0]
        conn.execute(
            "INSERT INTO proposal_members (proposal_id, name, dob, relationship, condition, condition_since)"
            " VALUES (%s, 'Test Customer', '1990-05-20', 'SELF', 'Heart disease', '2024-02-01')",
            (proposal_id,))
    return proposal_id


def remove_journey_rows(user_id, sequence):
    # Children first (foreign keys), then put the policy-number sequence back.
    with psycopg.connect(DATABASE_URL) as conn:
        policies = "SELECT id FROM policies WHERE customer_id = %s"
        proposals = "SELECT pr.id FROM proposals pr JOIN quotes q ON q.id = pr.quote_id WHERE q.customer_id = %s"
        conn.execute(f"DELETE FROM installments WHERE policy_id IN ({policies})", (user_id,))
        conn.execute(f"DELETE FROM policy_members WHERE policy_id IN ({policies})", (user_id,))
        conn.execute("DELETE FROM policies WHERE customer_id = %s", (user_id,))
        conn.execute(f"DELETE FROM audit_log WHERE entity = 'proposal' AND entity_id IN ({proposals})", (user_id,))
        conn.execute(f"DELETE FROM payments WHERE proposal_id IN ({proposals})", (user_id,))
        conn.execute(f"DELETE FROM proposal_members WHERE proposal_id IN ({proposals})", (user_id,))
        conn.execute(f"DELETE FROM proposals WHERE id IN ({proposals})", (user_id,))
        conn.execute("DELETE FROM quotes WHERE customer_id = %s", (user_id,))
        conn.execute("SELECT setval('issued_policy_numbers', %s, %s)", sequence)


def test_referred_proposal_kyc_then_payment(client):
    remove_new_user()
    with psycopg.connect(DATABASE_URL) as conn:
        sequence = conn.execute("SELECT last_value, is_called FROM issued_policy_numbers").fetchone()
    registered = client.post("/api/auth/register", json=NEW_USER).json()
    customer = {"Authorization": "Bearer " + registered["access_token"]}
    user_id = registered["profile"]["id"]
    try:
        proposal_id = make_referred_proposal(user_id)
        underwriter = headers_for(client, UNDERWRITER)
        queue = client.get("/api/staff/proposals", headers=underwriter).json()
        assert [p["members"][0]["age"] for p in queue if p["proposalId"] == proposal_id] == [36]

        # A REFERRED proposal cannot be paid; the underwriter accepts it.
        pay = {"proposalId": proposal_id, "method": "UPI", "sandboxToken": "test@okbank"}
        assert client.post("/api/payments", headers=customer,
                           json={**pay, "idempotencyKey": str(uuid.uuid4())}).status_code == 409
        review = client.post(f"/api/staff/proposals/{proposal_id}/review", headers=underwriter,
                             json={"decision": "ACCEPT", "note": "Stable for 2 years, cardiologist letter seen"})
        assert review.json()["status"] == "ACCEPTED"
        assert client.post(f"/api/staff/proposals/{proposal_id}/review", headers=underwriter,
                           json={"decision": "DECLINE", "note": "second try"}).status_code == 409

        # Accepted, but KYC is still PENDING: payment waits for the KYC portal.
        blocked = client.post("/api/payments", headers=customer, json={**pay, "idempotencyKey": str(uuid.uuid4())})
        assert blocked.status_code == 409 and "KYC" in blocked.json()["detail"]

        # KYC portal: identity check before the OTP is refused, wrong OTP, then the sandbox OTP.
        details = {"fullName": "  test   CUSTOMER ", "dob": NEW_USER["dob"], "pan": "abcde1234x"}
        assert client.post("/api/auth/kyc/verify", headers=customer, json=details).status_code == 409
        assert client.post("/api/auth/kyc/otp/send", headers=customer).json()["sentTo"] == "91******80"
        assert client.post("/api/auth/kyc/otp/verify", headers=customer, json={"otp": "000000"}).status_code == 422
        assert client.post("/api/auth/kyc/otp/verify", headers=customer, json={"otp": "123456"}).json()["mobileVerified"]
        # A wrong PAN gets the same message as a wrong name: it never says which detail was wrong.
        wrong = client.post("/api/auth/kyc/verify", headers=customer, json={**details, "pan": "ABCDE9999X"})
        assert wrong.status_code == 422 and wrong.json()["detail"] == KYC_MISMATCH
        verified = client.post("/api/auth/kyc/verify", headers=customer, json=details).json()
        assert verified["kycStatus"] == "VERIFIED" and verified["panMasked"] == "ABCDE****X"

        paid = client.post("/api/payments", headers=customer, json={**pay, "idempotencyKey": str(uuid.uuid4())})
        assert paid.status_code == 201 and paid.json()["policyNo"].startswith("POL-HF-26-")
    finally:
        remove_journey_rows(user_id, sequence)
        remove_new_user()
