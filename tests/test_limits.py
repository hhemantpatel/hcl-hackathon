"""Test for the visitor call limit on the AI routes (owner: Hemant). See backend/limits.py.
Ask SecureShield needs login, so the visitor limit matters for the plan advisor (open to visitors)."""
from backend import limits

ADVISOR_URL = "/api/ai/advisor"
MESSAGE = {"message": "Family of three in Pune, 10 lakh cover"}


def test_visitor_call_limit(client, monkeypatch, model_off, priya_headers):
    monkeypatch.setattr(limits, "VISITOR_AI_CALLS", 2)  # a small limit keeps the test short
    # model_off: every call ends in the quick fallback reply, so no model is needed.

    assert client.post(ADVISOR_URL, json=MESSAGE).status_code == 200
    assert client.post(ADVISOR_URL, json=MESSAGE).status_code == 200

    third = client.post(ADVISOR_URL, json=MESSAGE)
    assert third.status_code == 429
    assert int(third.headers["Retry-After"]) > 0

    # A logged-in customer is not limited.
    assert client.post(ADVISOR_URL, json=MESSAGE, headers=priya_headers).status_code == 200
