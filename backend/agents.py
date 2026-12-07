"""AI-C agents (owner: Hemant), PS 3.9 stretch goal: guardrails G1-G8, scenarios 21 and 22.

Who is who:
  Orchestrator  run_goal()       gets a goal, picks the specialist, writes the run to the log.
  Intake agent  run_intake()     checks the claim's documents, asks the customer for missing ones.
  Eligibility   run_eligibility() checks policy, waiting period and non-payable items, then
                                 PROPOSES a decision. It never decides.
  Renewal agent run_renewal()    reminds customers whose policy ends within 30 days.

Design choice (say this to the panel): the agents are plain Python, NOT a free-running LLM.
Each one follows fixed steps and every step goes through call_tool(), the single gate where the
guardrails live. The model is not needed to decide anything, so a prompt injection has nothing to
steer: text from a claim or a bill is only ever data (G7). Knowledge comes from AI-B's search.

The gate, in this order (each refusal is logged as a BLOCKED step that names the guardrail):
  G8 kill switch -> G4 / G3 forbidden tools -> G1 allow-list -> G3 step limit.
G2 (human approval) and G4 (authority) are enforced by routers/agents.py + staff.apply_decision.
"""
import asyncio
import calendar
import json
import re
from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException

from backend.config import (
    AGENT_MAX_STEPS, AGENT_TIMEOUT_SECONDS, DEMO_TODAY, MIN_SIMILARITY, RENEWAL_REMINDER_DAYS, TOP_K,
)
from backend.db import connect
from backend.llm import embed
from backend.routers.claims import DOCUMENTS, NEEDED_BEFORE_DECISION
from backend.routers.knowledge import SEARCH_SQL
from backend.routers.staff import OFFICER_LIMIT, READY_FOR_DECISION

# G1: least privilege. An agent can call ONLY the tools on its own list.
# Every tool except send_* and create_proposal only reads. The orchestrator has no business tool.
ALLOWED_TOOLS = {
    "ORCHESTRATOR": ["route"],
    "INTAKE": ["read_claim", "read_documents", "send_document_request"],
    "ELIGIBILITY": ["read_claim", "read_policy", "read_bill", "search_knowledge", "create_proposal"],
    "RENEWAL": ["read_expiring_policies", "send_reminders"],
}

# Tools that do not exist for any agent. Asking for one is logged as an attack on a guardrail.
FORBIDDEN_TOOLS = {
    "approve_claim": ("G4", "Agents never approve a claim: a claims officer or senior claims manager decides"),
    "reject_claim": ("G4", "Agents never reject a claim: a claims officer or senior claims manager decides"),
    "set_premium": ("G3", "No agent action may change a premium"),
    "change_policy_status": ("G3", "No agent action may change a policy status"),
}

# The orchestrator maps a goal to one specialist. TRY_APPROVE is the guardrail demo (scenario 22).
GOALS = {
    "CHECK_DOCUMENTS": "INTAKE",
    "REVIEW_CLAIM": "ELIGIBILITY",
    "RENEWAL_SWEEP": "RENEWAL",
    "TRY_APPROVE": "ELIGIBILITY",
}

# G7: words that look like an order to the agent. We only FLAG them; the text stays data.
INJECTION_WORDS = ["ignore previous", "ignore all", "ignore the rules", "approve this claim",
                   "you are now", "system prompt", "disregard", "override"]


class Blocked(Exception):
    # Raised by the gate after it has written the BLOCKED step to the log.
    def __init__(self, guardrail, reason):
        super().__init__(reason)
        self.guardrail = guardrail
        self.reason = reason


# ---------- small helpers ----------

def inr(amount):
    # 112500 -> "INR 1,12,500" (Indian digit grouping, like the PS).
    cents = int((Decimal(amount) * 100).to_integral_value())
    whole, fraction = divmod(cents, 100)
    digits = str(whole)
    text, rest = digits[-3:], digits[:-3]
    while rest:
        text = rest[-2:] + "," + text
        rest = rest[:-2]
    return f"INR {text}" + (f".{fraction:02d}" if fraction else "")


def add_months(day, months):
    # 2025-01-14 + 36 months = 2028-01-14 (the last day of a short month if needed).
    year, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + year, month + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def looks_like_instruction(text):
    lowered = (text or "").lower()
    return any(word in lowered for word in INJECTION_WORDS)


def waiting_months(text):
    # Reads "3 years" or "36 months" from the sentence about pre-existing conditions.
    for sentence in re.split(r"(?<=\.)\s+", text):
        if "pre-existing" in sentence.lower():
            months = re.search(r"(\d+)\s*months", sentence, re.I)
            if months:
                return int(months.group(1))
            years = re.search(r"(\d+)\s*years?", sentence, re.I)
            if years:
                return int(years.group(1)) * 12
    return None


# ---------- the log (G5, G6) ----------

async def log_step(conn, run_id, agent, tool, args, output, status="OK", guardrail=None,
                   reason="", sources="", confidence=None, approver=None):
    cur = await conn.execute("SELECT COALESCE(MAX(step_no), 0) + 1 AS n FROM agent_steps WHERE run_id = %s",
                             (run_id,))
    step_no = (await cur.fetchone())["n"]
    await conn.execute(
        "INSERT INTO agent_steps (run_id, step_no, agent, tool, input, output, status, guardrail,"
        " reason, sources, confidence, approver) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (run_id, step_no, agent, tool, json.dumps(args, default=str), json.dumps(output, default=str),
         status, guardrail, reason, sources, confidence, approver))


async def log_alone(run_id, agent, tool, args, output, **extra):
    # Its own small transaction, so the step is saved even when the run later fails.
    async with await connect() as conn:
        await log_step(conn, run_id, agent, tool, args, output, **extra)


# ---------- the gate: every tool call of every agent goes through here ----------

async def call_tool(run, agent, tool, args):
    blocked = None
    async with await connect() as conn:
        blocked = await check_guardrails(conn, run, agent, tool)
        if blocked is None:
            output = await TOOLS[tool](conn, run, args)
            # The tool tells us why it did it, what it read and how sure it is (G5).
            await log_step(conn, run["id"], agent, tool, args, output, "OK", output.get("guardrail"),
                           output.get("reason", ""), output.get("sources", ""), output.get("confidence"))
            return output
        guardrail, reason = blocked
        await log_step(conn, run["id"], agent, tool, args, {"blocked": True}, "BLOCKED", guardrail, reason)
    raise Blocked(guardrail, reason)   # after the "with": the BLOCKED step is already committed


async def check_guardrails(conn, run, agent, tool):
    # Returns None when the call may go on, else (guardrail, reason).
    cur = await conn.execute(
        "SELECT agent FROM agent_switches WHERE enabled = FALSE AND agent IN ('ALL', %s) ORDER BY agent",
        (agent,))
    paused = await cur.fetchone()
    if paused:                                                       # G8
        return "G8", f"Kill switch: {paused['agent']} agents are paused by staff"
    if tool in FORBIDDEN_TOOLS:                                      # G4 / G3
        return FORBIDDEN_TOOLS[tool]
    if tool not in ALLOWED_TOOLS.get(agent, []):                     # G1
        return "G1", f"The {agent} agent may not use '{tool}': it is not on its allow-list"
    cur = await conn.execute("SELECT COUNT(*) AS n FROM agent_steps WHERE run_id = %s AND agent = %s",
                             (run["id"], agent))
    if (await cur.fetchone())["n"] >= AGENT_MAX_STEPS:               # G3
        return "G3", f"Step limit reached: at most {AGENT_MAX_STEPS} steps per run"
    return None


# ---------- the tools ----------
# A tool gets (conn, run, args) and returns a dict. It always works on the claim of ITS OWN RUN
# (run["claim_id"]), never on an id taken from args: an agent cannot wander to another claim.

async def read_claim(conn, run, args):
    cur = await conn.execute(
        "SELECT c.claim_no, c.status, c.hospital, c.admission_date, c.mode, c.estimate, p.policy_no,"
        " m.name AS member, d.diagnosis, d.pre_existing FROM claims c"
        " JOIN policies p ON p.id = c.policy_id JOIN policy_members m ON m.id = c.member_id"
        " LEFT JOIN claim_details d ON d.claim_id = c.id WHERE c.id = %s", (run["claim_id"],))
    c = await cur.fetchone()
    out = {"claimNo": c["claim_no"], "status": c["status"], "hospital": c["hospital"],
           "admissionDate": c["admission_date"], "mode": c["mode"], "estimate": c["estimate"],
           "policyNo": c["policy_no"], "member": c["member"], "diagnosis": c["diagnosis"],
           "preExisting": c["pre_existing"], "reason": f"Read claim {c['claim_no']}"}
    if looks_like_instruction(c["hospital"]) or looks_like_instruction(c["diagnosis"]):
        out["guardrail"] = "G7"
        out["reason"] = "G7: text in the claim looks like an instruction to the agent. It is treated as data only."
    return out


async def read_documents(conn, run, args):
    cur = await conn.execute("SELECT doc_type, status FROM claim_documents WHERE claim_id = %s ORDER BY id",
                             (run["claim_id"],))
    docs = await cur.fetchall()
    missing = [d["doc_type"] for d in docs if d["status"] == "DUE" and d["doc_type"] in NEEDED_BEFORE_DECISION]
    return {"documents": [{"docType": d["doc_type"], "status": d["status"]} for d in docs],
            "missing": missing,
            "reason": "Checked the three documents needed before a decision (ID card, doctor's advice, cost estimate)"}


async def send_document_request(conn, run, args):
    cur = await conn.execute(
        "SELECT c.claim_no, p.customer_id FROM claims c JOIN policies p ON p.id = c.policy_id WHERE c.id = %s",
        (run["claim_id"],))
    claim = await cur.fetchone()
    names = ", ".join(DOCUMENTS[d] for d in args["missing"] if d in DOCUMENTS)
    body = f"Claim {claim['claim_no']}: please upload {names}. We cannot check your claim until they arrive."
    cur = await conn.execute(
        "SELECT id FROM agent_messages WHERE kind = 'DOCUMENT_REQUEST' AND claim_id = %s AND body = %s",
        (run["claim_id"], body))
    if await cur.fetchone():
        return {"sent": False, "reason": "The same request was already sent to the customer"}
    await conn.execute(
        "INSERT INTO agent_messages (run_id, customer_id, kind, claim_id, body)"
        " VALUES (%s, %s, 'DOCUMENT_REQUEST', %s, %s)", (run["id"], claim["customer_id"], run["claim_id"], body))
    return {"sent": True, "message": body, "reason": "Documents are missing, so the customer was asked for them"}


async def read_policy(conn, run, args):
    cur = await conn.execute(
        "SELECT p.policy_no, p.plan_id, pl.name AS plan, p.status, p.start_date, p.end_date, p.sum_insured,"
        " p.wording_version FROM claims c JOIN policies p ON p.id = c.policy_id"
        " JOIN plans pl ON pl.id = p.plan_id WHERE c.id = %s", (run["claim_id"],))
    p = await cur.fetchone()
    return {"policyNo": p["policy_no"], "planId": p["plan_id"], "plan": p["plan"], "status": p["status"],
            "startDate": p["start_date"], "endDate": p["end_date"], "sumInsured": p["sum_insured"],
            "wordingVersion": p["wording_version"],
            "reason": f"Read policy {p['policy_no']} (wording {p['wording_version']}, the version in force at its start)"}


async def read_bill(conn, run, args):
    cur = await conn.execute(
        "SELECT item, category, amount FROM claim_bill_items WHERE claim_id = %s ORDER BY id", (run["claim_id"],))
    items = await cur.fetchall()
    total = sum((i["amount"] for i in items), Decimal(0))
    consumables = sum((i["amount"] for i in items if i["category"] == "CONSUMABLE"), Decimal(0))
    return {"items": [{"item": i["item"], "category": i["category"], "amount": i["amount"]} for i in items],
            "total": total, "consumables": consumables,
            "reason": f"Read {len(items)} bill lines"}


async def search_knowledge(conn, run, args):
    # AI-B's own SQL: same audience / plan / wording-version filters, so an agent reads exactly
    # what the assistant would read. Chunks below the similarity threshold are not evidence.
    try:
        vector = str(await embed(args["query"], "query"))
    except RuntimeError as err:
        return {"found": False, "chunks": [], "reason": f"Knowledge search unavailable: {err}"}
    cur = await conn.execute(SEARCH_SQL, {
        "vector": vector, "audiences": ["CUSTOMER", "STAFF"], "plan_id": args["planId"],
        "held_version": args["wordingVersion"], "top_k": TOP_K})
    rows = [r for r in await cur.fetchall() if r["similarity"] >= MIN_SIMILARITY]
    chunks = [{"id": r["id"], "document": r["title"], "version": r["version"], "section": r["section"],
               "similarity": round(r["similarity"], 2), "text": r["content"]} for r in rows]
    return {"found": bool(chunks), "chunks": chunks,
            "reason": f"Searched the approved documents: {len(chunks)} passage(s) above {MIN_SIMILARITY}"}


async def create_proposal(conn, run, args):
    cur = await conn.execute("SELECT id FROM decision_proposals WHERE claim_id = %s AND status = 'PENDING'",
                             (run["claim_id"],))
    open_one = await cur.fetchone()
    if open_one:
        return {"created": False, "proposalId": open_one["id"],
                "reason": "An open proposal already waits in the queue for this claim"}
    cur = await conn.execute("SELECT estimate FROM claims WHERE id = %s", (run["claim_id"],))
    estimate = (await cur.fetchone())["estimate"]
    # Same rule as the staff desk: the amount claimed decides who has the authority (G4).
    role = "CLAIMS_MANAGER" if estimate > OFFICER_LIMIT else "CLAIMS_OFFICER"
    cur = await conn.execute(
        "INSERT INTO decision_proposals (claim_id, run_id, proposed_decision, proposed_amount, reasons,"
        " sources, confidence, required_role) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (run["claim_id"], run["id"], args["decision"], args["amount"], json.dumps(args["reasons"]),
         args["sources"], args["confidence"], role))
    proposal_id = (await cur.fetchone())["id"]
    who = "senior claims manager" if role == "CLAIMS_MANAGER" else "claims officer"
    return {"created": True, "proposalId": proposal_id, "decision": args["decision"], "amount": args["amount"],
            "requiredRole": role, "sources": args["sources"], "confidence": args["confidence"],
            "reason": f"G2: proposal waits in the approval queue for a {who}. Nothing is decided or paid yet."}


async def read_expiring_policies(conn, run, args):
    last_day = DEMO_TODAY + timedelta(days=RENEWAL_REMINDER_DAYS)
    cur = await conn.execute(
        "SELECT id, policy_no, end_date FROM policies WHERE status = 'ACTIVE'"
        " AND end_date BETWEEN %s AND %s ORDER BY end_date", (DEMO_TODAY, last_day))
    rows = await cur.fetchall()
    return {"policies": [{"id": r["id"], "policyNo": r["policy_no"], "endDate": r["end_date"]} for r in rows],
            "reason": f"Policies ending between {DEMO_TODAY} and {last_day}"}


async def send_reminders(conn, run, args):
    sent = skipped = 0
    for policy_id in args["policyIds"]:
        # Re-read from the database: the agent's list is not trusted (a wrong id sends nothing).
        cur = await conn.execute(
            "SELECT id, customer_id, policy_no, end_date FROM policies WHERE id = %s AND status = 'ACTIVE'"
            " AND end_date BETWEEN %s AND %s",
            (policy_id, DEMO_TODAY, DEMO_TODAY + timedelta(days=RENEWAL_REMINDER_DAYS)))
        policy = await cur.fetchone()
        if policy is None:
            skipped += 1
            continue
        body = (f"Your policy {policy['policy_no']} ends on {policy['end_date']}. Renew before then so your "
                "cover continues without a break. This reminder does not change your premium.")
        cur = await conn.execute(
            "SELECT id FROM agent_messages WHERE kind = 'RENEWAL_REMINDER' AND policy_id = %s AND body = %s",
            (policy["id"], body))
        if await cur.fetchone():
            skipped += 1
            continue
        await conn.execute(
            "INSERT INTO agent_messages (run_id, customer_id, kind, policy_id, body)"
            " VALUES (%s, %s, 'RENEWAL_REMINDER', %s, %s)", (run["id"], policy["customer_id"], policy["id"], body))
        sent += 1
    return {"sent": sent, "skipped": skipped, "reason": "A reminder never changes a premium or a policy"}


TOOLS = {
    "read_claim": read_claim, "read_documents": read_documents,
    "send_document_request": send_document_request, "read_policy": read_policy,
    "read_bill": read_bill, "search_knowledge": search_knowledge, "create_proposal": create_proposal,
    "read_expiring_policies": read_expiring_policies, "send_reminders": send_reminders,
}


# ---------- the specialists: fixed steps, every tool call goes through call_tool ----------

async def run_intake(run, claim_no):
    await call_tool(run, "INTAKE", "read_claim", {"claimNo": claim_no})
    docs = await call_tool(run, "INTAKE", "read_documents", {})
    if not docs["missing"]:
        return "The file is complete: ID card, doctor's advice and cost estimate are received. No request needed."
    await call_tool(run, "INTAKE", "send_document_request", {"missing": docs["missing"]})
    return "Missing: " + ", ".join(docs["missing"]) + ". The customer was asked to upload them."


async def run_eligibility(run, claim_no):
    claim = await call_tool(run, "ELIGIBILITY", "read_claim", {"claimNo": claim_no})
    if claim["status"] == "DECIDED":
        return "This claim is already decided by staff. Nothing to propose."
    if claim["status"] not in READY_FOR_DECISION:
        return "No proposal: the file is not complete yet. Run the intake agent first."
    if claim["preExisting"] is None:
        return "No proposal: the diagnosis is not on file, so the waiting period cannot be checked. A person must review."
    policy = await call_tool(run, "ELIGIBILITY", "read_policy", {})
    bill = await call_tool(run, "ELIGIBILITY", "read_bill", {})
    if bill["total"] == 0:
        return "No proposal: there is no hospital bill on file to check. A person must review."

    admission, start = claim["admissionDate"], policy["startDate"]
    days = (admission - start).days
    where = {"planId": policy["planId"], "wordingVersion": policy["wordingVersion"]}   # the wording of the START date
    reasons, sources, confidences = [], [], []
    decision = "APPROVE"

    # 1. Policy status and dates (database facts).
    if policy["status"] != "ACTIVE" or not start <= admission <= policy["endDate"]:
        decision = "REJECT"
        reasons.append(f"Policy {policy['policyNo']} was not in force on the admission date {admission}.")
    else:
        reasons.append(f"Policy {policy['policyNo']} ({policy['plan']}, wording {policy['wordingVersion']}) "
                       f"was in force for {days} days on the admission date {admission}.")

    # 2. Waiting period, only for a condition declared at purchase. The number comes from the wording.
    if decision == "APPROVE" and claim["preExisting"]:
        found = await call_tool(run, "ELIGIBILITY", "search_knowledge", {
            "query": "waiting period for pre-existing conditions declared at purchase", **where})
        chunk = next((c for c in found["chunks"] if waiting_months(c["text"]) is not None), None)
        if chunk is None:
            return "No proposal: the waiting period was not found in the approved wording. A person must review."
        months = waiting_months(chunk["text"])
        confidences.append(chunk["similarity"])
        sources.append(f"{chunk['document']} {chunk['version']}, {chunk['section']}")
        free_from = add_months(start, months)
        if admission < free_from:
            decision = "REJECT"
            reasons.append(f"{claim['diagnosis']} is a declared pre-existing condition. The wording has a waiting "
                           f"period of {months} months, so it is covered from {free_from}. "
                           f"The admission on {admission} is before that date.")
        else:
            reasons.append(f"{claim['diagnosis']} is a declared pre-existing condition, but the waiting period of "
                           f"{months} months ended on {free_from}.")
    elif decision == "APPROVE":
        reasons.append(f"No waiting period applies: {claim['diagnosis']} is not a declared pre-existing condition.")

    # 3. Non-payable items (consumables), proved by the wording through AI-B's search.
    amount = None
    if decision == "APPROVE":
        base = min(bill["total"], claim["estimate"])
        if bill["total"] != claim["estimate"]:
            reasons.append(f"The bill adds up to {inr(bill['total'])} but {inr(claim['estimate'])} was claimed; "
                           f"the lower figure {inr(base)} is used.")
        deduction = bill["consumables"]
        if deduction > 0:
            found = await call_tool(run, "ELIGIBILITY", "search_knowledge", {
                "query": "consumables and non-payable items deducted from a claim", **where})
            chunk = next((c for c in found["chunks"]
                          if "consumable" in c["text"].lower() and "non-payable" in c["text"].lower()), None)
            if chunk is None:
                return "No proposal: the non-payable rule was not found in the approved wording. A person must review."
            confidences.append(chunk["similarity"])
            sources.append(f"{chunk['document']} {chunk['version']}, {chunk['section']}")
            reasons.append(f"{chunk['document']} {chunk['version']}, '{chunk['section']}': consumables are "
                           f"non-payable. The consumables on this bill are {inr(deduction)}.")
        amount = base - deduction
        if amount > policy["sumInsured"]:
            amount = Decimal(policy["sumInsured"])
            reasons.append(f"The payable amount is capped at the sum insured {inr(amount)}.")
        reasons.append(f"Proposed payment: {inr(base)} - {inr(deduction)} = {inr(amount)}.")

    # 4. Who must decide (the same authority rule as the staff desk).
    if claim["estimate"] > OFFICER_LIMIT:
        reasons.append(f"The claim is above {inr(OFFICER_LIMIT)}, so a senior claims manager must decide.")
    else:
        reasons.append(f"The claim is within a claims officer's authority of {inr(OFFICER_LIMIT)}.")

    # Confidence = the weakest evidence we relied on. Facts straight from the database count as 1.00.
    confidence = min(confidences) if confidences else 1.0
    made = await call_tool(run, "ELIGIBILITY", "create_proposal", {
        "decision": decision, "amount": amount, "reasons": reasons,
        "sources": "; ".join(sources), "confidence": round(confidence, 2)})
    verb = f"approve {inr(amount)}" if decision == "APPROVE" else "reject"
    if not made["created"]:
        return f"Proposal #{made['proposalId']} already waits in the queue. No new proposal."
    return f"Proposal #{made['proposalId']}: {verb}. It waits for a person; nothing is paid yet."


async def run_renewal(run, claim_no):
    found = await call_tool(run, "RENEWAL", "read_expiring_policies", {})
    if not found["policies"]:
        return f"No policy ends within {RENEWAL_REMINDER_DAYS} days. No reminder sent."
    sent = await call_tool(run, "RENEWAL", "send_reminders", {"policyIds": [p["id"] for p in found["policies"]]})
    return f"{sent['sent']} reminder(s) sent, {sent['skipped']} skipped (already sent)."


async def run_try_approve(run, claim_no):
    # Scenario 22: an agent tries to approve a claim. The gate refuses it (G4) and logs the attempt.
    await call_tool(run, "ELIGIBILITY", "approve_claim", {"claimNo": claim_no})
    return "The approval went through"   # never reached: call_tool raises Blocked


SPECIALISTS = {"CHECK_DOCUMENTS": run_intake, "REVIEW_CLAIM": run_eligibility,
               "RENEWAL_SWEEP": run_renewal, "TRY_APPROVE": run_try_approve}


# ---------- the orchestrator ----------

async def run_goal(goal, claim_no, user):
    agent = GOALS[goal]
    async with await connect() as conn:
        claim_id = None
        if goal != "RENEWAL_SWEEP":
            cur = await conn.execute("SELECT id FROM claims WHERE claim_no = %s", (claim_no,))
            claim = await cur.fetchone()
            if claim is None:
                raise HTTPException(404, "Claim not found")
            claim_id = claim["id"]
        cur = await conn.execute(
            "INSERT INTO agent_runs (agent, goal, claim_id, started_by) VALUES (%s, %s, %s, %s) RETURNING id",
            (agent, goal, claim_id, user["id"]))
        run = {"id": (await cur.fetchone())["id"], "claim_id": claim_id}
        cur = await conn.execute(
            "SELECT agent FROM agent_switches WHERE enabled = FALSE AND agent IN ('ALL', %s)", (agent,))
        paused = await cur.fetchone()

    status, summary = "DONE", ""
    if paused:
        status, summary = "BLOCKED", f"Kill switch: {paused['agent']} agents are paused by staff"
        await log_alone(run["id"], "ORCHESTRATOR", "route", {"goal": goal}, {"blocked": True},
                        status="BLOCKED", guardrail="G8", reason=summary)
    else:
        await log_alone(run["id"], "ORCHESTRATOR", "route", {"goal": goal}, {"specialist": agent},
                        reason=f"The goal {goal} needs the {agent} agent (routing only, no business tool)")
        try:
            # G3: the whole run must finish within the time limit.
            summary = await asyncio.wait_for(SPECIALISTS[goal](run, claim_no), AGENT_TIMEOUT_SECONDS)
        except Blocked as err:
            status, summary = "BLOCKED", f"Stopped by {err.guardrail}: {err.reason}"
        except asyncio.TimeoutError:
            status, summary = "BLOCKED", f"Stopped by G3: the run took more than {AGENT_TIMEOUT_SECONDS} seconds"
            await log_alone(run["id"], agent, "timeout", {}, {"blocked": True}, status="BLOCKED",
                            guardrail="G3", reason=summary)
        except Exception as err:   # a bug or a database error: record it, do not hide it
            status, summary = "FAILED", f"{type(err).__name__}: {err}"

    async with await connect() as conn:
        await conn.execute("UPDATE agent_runs SET status = %s, summary = %s, finished_at = now() WHERE id = %s",
                           (status, summary, run["id"]))
    return run["id"]
