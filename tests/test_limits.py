"""Test for the visitor call limit on the AI routes (owner: Hemant). See backend/limits.py."""
from backend import limits

ASK_URL = "/api/ai/knowledge/ask"
QUESTION = {"question": "What is the free-look period?"}


def test_visitor_call_limit(client, monkeypatch, model_off, priya_headers):
    monkeypatch.setattr(limits, "VISITOR_AI_CALLS", 2)  # a small limit keeps the test short
    # model_off: every call ends in the quick fallback reply, so no model is needed.

    assert client.post(ASK_URL, json=QUESTION).status_code == 200
    assert client.post(ASK_URL, json=QUESTION).status_code == 200

    third = client.post(ASK_URL, json=QUESTION)
    assert third.status_code == 429
    assert int(third.headers["Retry-After"]) > 0

    # The advisor shares the same allowance: the visitor is blocked there too.
    blocked = client.post("/api/ai/advisor", json={"message": "Family of three in Pune"})
    assert blocked.status_code == 429

    # A logged-in customer is not limited.
    assert client.post(ASK_URL, json=QUESTION, headers=priya_headers).status_code == 200
