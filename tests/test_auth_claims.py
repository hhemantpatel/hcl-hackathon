"""Register, login and claims (Harshita's part). PS scenarios 1-3 and 12.

Needs the seeded demo data (python -m scripts.reset_db): Neha with claim CL-26-0388,
Priya with claim CL-26-0389, both with password Demo@1234.
"""
import psycopg

from backend.config import DATABASE_URL
from backend.routers import claims
from tests.conftest import delete_test_user

NEW_USER = {
    "fullName": "Test Customer", "dob": "1990-05-20", "mobile": "9123456780",
    "email": "pytest.register@example.com", "pan": "ABCDE1234X", "pinCode": "411001",
    "password": "Strong@123", "consent": True,
}


def login(client, username, password="Demo@1234"):
    # The login form sends "username" and "password" as form fields (OAuth2 standard).
    response = client.post("/api/auth/login", data={"username": username, "password": password})
    return response


def headers_for(client, username):
    token = login(client, username).json()["access_token"]
    return {"Authorization": "Bearer " + token}


def remove_new_user():
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("DELETE FROM audit_log WHERE user_id IN (SELECT id FROM users WHERE email = %s)",
                     (NEW_USER["email"],))
        conn.execute("DELETE FROM customer_profiles WHERE user_id IN (SELECT id FROM users WHERE email = %s)",
                     (NEW_USER["email"],))
        delete_test_user(conn, NEW_USER["email"])


def test_register_masks_pan_and_rejects_duplicates(client):
    remove_new_user()
    try:
        response = client.post("/api/auth/register", json=NEW_USER)
        assert response.status_code == 201
        profile = response.json()["profile"]
        assert profile["panMasked"] == "ABCDE****X"          # the clear PAN never comes back
        assert "ABCDE1234X" not in response.text
        assert profile["kycStatus"] == "PENDING"

        # Scenario 1: the same email again is refused with a clear message.
        again = client.post("/api/auth/register", json={**NEW_USER, "mobile": "9123456781"})
        assert again.status_code == 409
        assert "email" in again.json()["detail"]
    finally:
        remove_new_user()


def test_register_validation(client):
    bad_pan = client.post("/api/auth/register", json={**NEW_USER, "pan": "ABC123"})
    assert bad_pan.status_code == 422
    weak = client.post("/api/auth/register", json={**NEW_USER, "password": "password1"})
    assert weak.status_code == 422
    child = client.post("/api/auth/register", json={**NEW_USER, "dob": "2010-01-01"})
    assert "18" in child.json()["detail"]
    no_consent = client.post("/api/auth/register", json={**NEW_USER, "consent": False})
    assert no_consent.status_code == 422


def test_login_with_email_or_mobile_and_same_error(client):
    assert login(client, "neha.kulkarni@example.com").status_code == 200
    assert login(client, "9876543210").status_code == 200
    wrong_password = login(client, "neha.kulkarni@example.com", "Wrong@123")
    unknown_user = login(client, "nobody@example.com")
    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()     # does not tell which field was wrong


def test_me_shows_masked_pan_only(client):
    response = client.get("/api/auth/me", headers=headers_for(client, "neha.kulkarni@example.com"))
    assert response.status_code == 200
    assert response.json()["panMasked"] == "ABCDE****F"
    assert client.get("/api/auth/me").status_code == 401     # no token


def test_claim_tracker_for_seeded_claim(client):
    # Scenario 12: CL-26-0388 with its steps, dates and the discharge summary still due.
    response = client.get("/api/claims/CL-26-0388", headers=headers_for(client, "neha.kulkarni@example.com"))
    assert response.status_code == 200
    claim = response.json()
    steps = {s["step"]: s for s in claim["steps"]}
    assert steps["Intimated"]["date"] == "2026-11-24"
    assert steps["Documents complete"]["date"] == "2026-11-25"
    assert steps["Eligibility check"]["status"] == "IN_PROGRESS"
    documents = {d["type"]: d["status"] for d in claim["documents"]}
    assert documents["DISCHARGE_SUMMARY"] == "DUE"
    assert documents["COST_ESTIMATE"] == "RECEIVED"


def test_other_customers_claim_is_404(client):
    # Scenario 3: Neha asks for Priya's claim -> 404, the same as a claim that does not exist.
    neha = headers_for(client, "neha.kulkarni@example.com")
    assert client.get("/api/claims/CL-26-0389", headers=neha).status_code == 404
    assert client.get("/api/claims/CL-26-9999", headers=neha).status_code == 404


def test_raise_claim_and_upload_documents(client):
    neha = headers_for(client, "neha.kulkarni@example.com")
    policies = client.get("/api/claims/policies", headers=neha).json()
    policy = policies[0]
    body = {"policyId": policy["id"], "memberId": policy["members"][0]["id"],
            "hospital": "Test Hospital, Pune", "admissionDate": "2026-11-26",
            "mode": "REIMBURSEMENT", "estimate": 45000}

    # Outside the policy period -> refused (SS-G1).
    late = client.post("/api/claims", headers=neha, json={**body, "admissionDate": "2027-02-01"})
    assert late.status_code == 409

    response = client.post("/api/claims", headers=neha, json=body)
    assert response.status_code == 201
    claim = response.json()
    claim_no = claim["claimNo"]
    try:
        assert claim["status"] == "INTIMATED"
        assert all(d["status"] == "DUE" for d in claim["documents"])

        # A wrong file type is refused; the three needed documents move the claim on.
        text_file = {"file": ("note.txt", b"hello", "text/plain")}
        assert client.post(f"/api/claims/{claim_no}/documents/ID_CARD", headers=neha,
                           files=text_file).status_code == 422
        for doc_type in ["ID_CARD", "DOCTOR_ADVICE", "COST_ESTIMATE"]:
            pdf = {"file": ("doc.pdf", b"%PDF-1.4 test", "application/pdf")}
            result = client.post(f"/api/claims/{claim_no}/documents/{doc_type}", headers=neha, files=pdf)
            assert result.status_code == 200
        assert result.json()["status"] == "DOCUMENTS_COMPLETE"
    finally:
        with psycopg.connect(DATABASE_URL) as conn:
            claim_id = conn.execute("SELECT id FROM claims WHERE claim_no = %s", (claim_no,)).fetchone()[0]
            for path in claims.UPLOAD_DIR.glob(f"{claim_id}_*"):
                path.unlink()   # the test files we uploaded
            conn.execute("DELETE FROM audit_log WHERE entity = 'claim' AND detail = %s", (claim_no,))
            conn.execute("DELETE FROM claim_documents WHERE claim_id IN (SELECT id FROM claims WHERE claim_no = %s)",
                         (claim_no,))
            conn.execute("DELETE FROM claims WHERE claim_no = %s", (claim_no,))
            # Give the number back, so the live demo claim is still CL-26-0390 after a test run.
            conn.execute("SELECT setval('claim_numbers', GREATEST(389, (SELECT MAX(RIGHT(claim_no, 4)::int)"
                         " FROM claims)))")
