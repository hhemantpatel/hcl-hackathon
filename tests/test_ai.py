"""Tests for the two AI features (owner: Hemant).

PS 3.13 asks for "at least one test that checks the AI response against its JSON schema".
No real model runs here: the model is replaced by small fake functions, so the tests are
fast and give the same result every time. What we test is OUR code around the model:
the checks, the filters, the premiums, the fallbacks and the shape of the reply.
"""
import json

import psycopg
from pydantic import BaseModel, ConfigDict

from backend import llm
from backend.config import DATABASE_URL
from backend.routers import advisor, knowledge

ADVISOR_URL = "/api/ai/advisor"
ASK_URL = "/api/ai/knowledge/ask"


# ---------- AI-A response contract (PS 3.9), written as Pydantic models ----------
# extra="forbid": an unexpected key fails the test. strict=True: 21417.0 is not an int.
# So the reply cannot drift away from the contract without a test going red.

class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    planId: str
    insurer: str
    planName: str
    annualPremium: int
    reason: str
    withinBudget: bool
    flags: list[str]


class ExcludedPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    planName: str
    why: str


class AdvisorReply(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    interpretedRequirement: str | None
    members: list[int]
    coverAmount: int | None
    budget: int | None
    recommendations: list[Recommendation]
    excludedPlans: list[ExcludedPlan]
    clarifyingQuestion: str | None
    message: str | None   # our addition: no-promise, budget or fallback text
    fallback: bool        # our addition: true = the model was not available
    disclaimer: str


# What the model should read out of the PS scenario 13 sentence (the Kulkarni family).
KULKARNI_NEED = {"members": [35, 33, 6], "city": "Pune", "coverAmount": 1000000, "budget": 25000,
                 "needsMaternity": False, "priority": "SHORT_WAIT"}


def test_advisor_reply_matches_schema(client, monkeypatch):
    async def fake_model(prompt, json_mode=False):
        if prompt.startswith("You extract"):
            return json.dumps(KULKARNI_NEED)
        return json.dumps({"reasons": {}})  # no model reasons: the code-built reasons stay
    monkeypatch.setattr(advisor, "ask_llm", fake_model)

    response = client.post(ADVISOR_URL, json={"message": "Family of three in Pune, 35, 33 and 6, "
                           "INR 10 lakh, short waiting period first, under INR 25,000, no maternity"})

    assert response.status_code == 200
    reply = AdvisorReply.model_validate(response.json())  # raises if the shape is wrong
    # PS scenario 13: premiums come from the rating engine, ranking is done in code.
    ranked = [(r.planName, r.annualPremium, r.withinBudget) for r in reply.recommendations]
    assert ranked == [("Family Shield", 21417, True), ("Care Plus", 19239, True),
                      ("Premier Health", 27951, False)]
    assert reply.recommendations[2].flags == ["Above budget by INR 2,951"]
    assert "Care Basic" in [p.planName for p in reply.excludedPlans]


def test_advisor_asks_instead_of_guessing(client, monkeypatch):
    # PS scenario 15: "I need health insurance." -> a question, no recommendations.
    async def fake_model(prompt, json_mode=False):
        return json.dumps({"members": [], "city": None, "coverAmount": None, "budget": None,
                           "needsMaternity": None, "priority": None})
    monkeypatch.setattr(advisor, "ask_llm", fake_model)

    response = client.post(ADVISOR_URL, json={"message": "I need health insurance."})

    reply = AdvisorReply.model_validate(response.json())
    assert reply.clarifyingQuestion is not None
    assert reply.recommendations == []


def test_advisor_falls_back_when_model_is_off(client, model_off):
    # PS scenario 20: the journey keeps working; the reply still follows the contract.
    response = client.post(ADVISOR_URL, json={"message": "Family of three in Pune, 10 lakh cover"})

    assert response.status_code == 200
    reply = AdvisorReply.model_validate(response.json())
    assert reply.fallback is True
    assert reply.message == advisor.FALLBACK_TEXT
    assert reply.recommendations == []


# ---------- AI-B knowledge assistant ----------

def stored_vector(title, version, section):
    # The embedding saved for one document chunk at ingest time. A test uses it as the
    # "question vector", so it decides exactly which chunks are the closest.
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT c.embedding::text FROM kb_chunks c JOIN kb_documents d ON d.id = c.document_id"
            " WHERE d.title = %s AND d.version = %s AND c.section = %s",
            (title, version, section)).fetchone()
    assert row is not None, f"chunk missing: {title} {version} {section} (run scripts.ingest)"
    return json.loads(row[0])  # "[0.1, 0.2, ...]" -> a Python list of 768 numbers


def test_knowledge_needs_login(client):
    # Ask SecureShield is for signed-in customers only: no token -> 401.
    assert client.post(ASK_URL, json={"question": "What is the free-look period?"}).status_code == 401


def test_knowledge_not_found_does_not_call_the_model(client, monkeypatch, customer_headers):
    # PS scenario 18: no approved document covers it -> honest "not found", no guessing.
    # The question vector points the OPPOSITE way to a real chunk, so every chunk scores
    # below MIN_SIMILARITY. Code must stop there without asking the model.
    opposite = [-x for x in stored_vector("Family Shield Policy Wording", "2026.1", "Waiting periods")]
    model_calls = []

    async def fake_embed(text, kind):
        return opposite

    async def fake_model(prompt, json_mode=False):
        model_calls.append(prompt)
        return "{}"
    monkeypatch.setattr(knowledge, "embed", fake_embed)
    monkeypatch.setattr(knowledge, "ask_llm", fake_model)

    reply = client.post(ASK_URL, json={"question": "Does it cover treatment in Singapore?"},
                        headers=customer_headers).json()

    assert reply["answer"] == knowledge.NOT_FOUND_TEXT
    assert reply["sources"] == []
    assert reply["followUpRequired"] is True
    assert model_calls == []


def test_staff_document_hidden_from_customers(client, monkeypatch, admin_headers, customer_headers):
    # PS scenario 19. The question vector IS the staff document's own vector: the best match
    # possible. A customer must still never get it, not even inside the prompt to the model.
    staff_vector = stored_vector("Claims Approval Authority Matrix", "2026.1", "Approval authority")
    prompts = []

    async def fake_embed(text, kind):
        return staff_vector

    async def fake_model(prompt, json_mode=False):
        prompts.append(prompt)
        return json.dumps({"found": False})
    monkeypatch.setattr(knowledge, "embed", fake_embed)
    monkeypatch.setattr(knowledge, "ask_llm", fake_model)
    question = {"question": "Who can approve a claim above INR 1,00,000?"}

    customer = client.post(ASK_URL, json=question, headers=customer_headers).json()

    assert customer["answer"] == knowledge.NOT_FOUND_TEXT
    assert all("Authority Matrix" not in p for p in prompts)

    # Control: an admin DOES get the document, so the check above is not passing by accident.
    prompts.clear()
    client.post(ASK_URL, json=question, headers=admin_headers)
    assert any("Authority Matrix" in p for p in prompts)


def test_knowledge_falls_back_when_model_is_off(client, model_off, customer_headers):
    reply = client.post(ASK_URL, json={"question": "What is the free-look period?"},
                        headers=customer_headers).json()

    assert reply["answer"] == knowledge.FALLBACK_TEXT
    assert reply["confidence"] == "LOW"
    assert reply["sources"] == []


def test_priya_gets_wording_in_force_at_her_start_date(client, monkeypatch, priya_headers,
                                                       customer_headers):
    # PS scenario 17. Priya's Family Shield started 22 Oct 2025, so wording 2025.2 (36 months)
    # applies, not the current 2026.1 (24 months). The question vector is the 2026.1 chunk on
    # purpose: the version filter in SQL must still give her 2025.2.
    current = stored_vector("Family Shield Policy Wording", "2026.1", "Waiting periods")

    async def fake_embed(text, kind):
        return current
    monkeypatch.setattr(knowledge, "embed", fake_embed)
    # The model stays the "fake" provider: it answers with the closest chunk it was given.
    question = {"question": "What is the waiting period for existing conditions on my plan?"}

    priya = client.post(ASK_URL, json=question, headers=priya_headers).json()

    source = priya["sources"][0]
    assert (source["document"], source["section"], source["version"]) == (
        "Family Shield Policy Wording", "Waiting periods", "2025.2")
    assert len(priya["sources"]) == 1  # the 2026.1 wording was never even searched for her
    assert "36 months" in priya["answer"]
    assert priya["confidence"] == "HIGH"

    # Someone without a policy, looking at Family Shield, gets the current wording.
    other = client.post(ASK_URL, json={**question, "planId": "BG-FS"}, headers=customer_headers).json()
    assert other["sources"][0]["version"] == "2026.1"
    assert "24 months" in other["answer"]


def test_missing_number_is_added_back():
    # Scenario 16: the model copied only the first rule of the chunk. Code must add back the
    # sentence with the 30-day initial waiting period, and only sentences about the question.
    chunk = {"content": "Conditions you declared at purchase are covered after 24 months of continuous "
                        "cover. An initial waiting period of 30 days applies to illness claims. It does "
                        "not apply to accidents. This wording applies to Family Shield policies that "
                        "started on or after 1 April 2026."}
    model_answer = "Conditions you declared at purchase are covered after 24 months of continuous cover."

    answer = knowledge.add_missing_numbers(
        model_answer, "What is the waiting period for existing conditions on my plan?", [chunk])

    assert "30 days" in answer
    assert answer.count("24 months") == 1   # already there: not added twice
    assert "April 2026" not in answer        # not about the question: left out


def test_personal_data_is_masked_before_the_model():
    # PS 1.4: a PAN (any letter case), a mobile number and an email never reach the model or a log.
    text = llm.mask_personal_data("pan abcde1234f, PAN ABCDE1234F, call 9876543210, mail a.b@example.com")
    assert "abcde1234f" not in text and "ABCDE1234F" not in text
    assert "9876543210" not in text and "a.b@example.com" not in text
    assert text.count("[PAN]") == 2

