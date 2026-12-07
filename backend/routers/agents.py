"""AI-C agents: run them, approval queue, activity timeline, kill switch (owner: Hemant).

PS 3.9 AI-C, guardrails G1-G8, scenarios 21 and 22. The agent logic is in backend/agents.py;
this file is the HTTP side. Who may do what:
  run an agent / see the timeline / pause agents : claims officer, senior claims manager, admin
  accept or dismiss a proposal                    : claims officer (up to INR 1,00,000), manager (any)
  read "my messages"                              : the customer the message was sent to
"""
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.agents import GOALS, log_step, run_goal
from backend.db import connect
from backend.routers.staff import READY_FOR_DECISION, apply_decision
from backend.security import CLAIMS_STAFF, get_current_user

router = APIRouter(prefix="/api/agents", tags=["agents"])

# Admin may run and pause agents (operations) but never decides a claim: apply_decision refuses.
AGENT_STAFF = CLAIMS_STAFF + ("ADMIN",)


class RunRequest(BaseModel):
    goal: str = Field(pattern="^(CHECK_DOCUMENTS|REVIEW_CLAIM|RENEWAL_SWEEP|TRY_APPROVE)$")
    claimNo: str | None = Field(default=None, pattern=r"^CL-\d{2}-\d{4}$")


class SwitchRequest(BaseModel):
    agent: str = Field(pattern="^(ALL|INTAKE|ELIGIBILITY|RENEWAL)$")
    enabled: bool


class ProposalDecision(BaseModel):
    action: str = Field(pattern="^(ACCEPT|DISMISS)$")
    note: str = Field(min_length=5, max_length=400)   # a person always gives a reason


def staff_only(user):
    if user["role"] not in AGENT_STAFF:
        raise HTTPException(403, "Claims staff or admin only")


@router.get("/status")
async def status(user=Depends(get_current_user)):
    staff_only(user)
    async with await connect() as conn:
        cur = await conn.execute("SELECT agent, enabled, changed_at FROM agent_switches ORDER BY agent = 'ALL' DESC, agent")
        switches = await cur.fetchall()
    return {"switches": [{"agent": s["agent"], "enabled": s["enabled"], "changedAt": s["changed_at"]} for s in switches],
            "goals": list(GOALS)}


@router.post("/switch")
async def switch(body: SwitchRequest, user=Depends(get_current_user)):
    # G8: pause or resume all agents, or one. Takes effect before the very next tool call.
    staff_only(user)
    async with await connect() as conn:
        await conn.execute(
            "UPDATE agent_switches SET enabled = %s, changed_by = %s, changed_at = now() WHERE agent = %s",
            (body.enabled, user["id"], body.agent))
        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, detail) VALUES (%s, %s, 'agent', %s)",
            (user["id"], "AGENT_RESUMED" if body.enabled else "AGENT_PAUSED", body.agent))
    return {"agent": body.agent, "enabled": body.enabled}


@router.post("/run")
async def run(body: RunRequest, user=Depends(get_current_user)):
    staff_only(user)
    if body.goal != "RENEWAL_SWEEP" and body.claimNo is None:
        raise HTTPException(422, "This goal needs a claim number")
    run_id = await run_goal(body.goal, body.claimNo, user)
    async with await connect() as conn:
        return (await load_runs(conn, "r.id = %s", (run_id,)))[0]


@router.get("/runs")
async def recent_runs(user=Depends(get_current_user)):
    # The activity timeline (G6): the last 15 runs with every step, newest first.
    staff_only(user)
    async with await connect() as conn:
        return await load_runs(conn, "TRUE", ())


async def load_runs(conn, where, params):
    cur = await conn.execute(
        "SELECT r.id, r.agent, r.goal, r.status, r.summary, r.started_at, c.claim_no FROM agent_runs r"
        " LEFT JOIN claims c ON c.id = r.claim_id WHERE " + where + " ORDER BY r.id DESC LIMIT 15", params)
    runs = await cur.fetchall()
    result = []
    for r in runs:
        cur = await conn.execute(
            "SELECT s.step_no, s.agent, s.tool, s.input, s.output, s.status, s.guardrail, s.reason, s.sources,"
            " s.confidence, s.created_at, u.email AS approver FROM agent_steps s"
            " LEFT JOIN users u ON u.id = s.approver WHERE s.run_id = %s ORDER BY s.step_no", (r["id"],))
        steps = await cur.fetchall()
        result.append({
            "runId": r["id"], "agent": r["agent"], "goal": r["goal"], "status": r["status"],
            "summary": r["summary"], "claimNo": r["claim_no"], "startedAt": r["started_at"],
            "steps": [{"stepNo": s["step_no"], "agent": s["agent"], "tool": s["tool"], "input": s["input"],
                       "output": s["output"], "status": s["status"], "guardrail": s["guardrail"],
                       "reason": s["reason"], "sources": s["sources"],
                       "confidence": float(s["confidence"]) if s["confidence"] is not None else None,
                       "at": s["created_at"], "approver": s["approver"]} for s in steps]})
    return result


@router.get("/proposals")
async def proposals(user=Depends(get_current_user)):
    # G2: the approval queue. Open proposals first, then the latest decided ones.
    staff_only(user)
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT dp.id, dp.proposed_decision, dp.proposed_amount, dp.reasons, dp.sources, dp.confidence,"
            " dp.required_role, dp.status, dp.decided_note, dp.created_at, c.claim_no, c.estimate, c.hospital,"
            " c.status AS claim_status, m.name AS member, p.policy_no, u.email AS decided_by"
            " FROM decision_proposals dp JOIN claims c ON c.id = dp.claim_id"
            " JOIN policies p ON p.id = c.policy_id JOIN policy_members m ON m.id = c.member_id"
            " LEFT JOIN users u ON u.id = dp.decided_by"
            " ORDER BY dp.status = 'PENDING' DESC, dp.id DESC LIMIT 30")
        rows = await cur.fetchall()
    result = []
    for d in rows:
        # Buttons are only UX; decide_proposal checks the same rules again on the server.
        my_authority = user["role"] == "CLAIMS_MANAGER" or (
            user["role"] == "CLAIMS_OFFICER" and d["required_role"] == "CLAIMS_OFFICER")
        open_proposal = d["status"] == "PENDING"
        result.append({
            "id": d["id"], "claimNo": d["claim_no"], "policyNo": d["policy_no"], "member": d["member"],
            "hospital": d["hospital"], "estimate": str(d["estimate"]), "claimStatus": d["claim_status"],
            "decision": d["proposed_decision"],
            "amount": str(d["proposed_amount"]) if d["proposed_amount"] is not None else None,
            "reasons": json.loads(d["reasons"]), "sources": d["sources"], "confidence": float(d["confidence"]),
            "requiredRole": d["required_role"], "status": d["status"], "decidedNote": d["decided_note"],
            "decidedBy": d["decided_by"], "createdAt": d["created_at"],
            "canAccept": open_proposal and my_authority and d["claim_status"] in READY_FOR_DECISION,
            "canDismiss": open_proposal and my_authority,
        })
    return result


@router.post("/proposals/{proposal_id}/decide")
async def decide_proposal(proposal_id: int, body: ProposalDecision, user=Depends(get_current_user)):
    if user["role"] not in CLAIMS_STAFF:
        raise HTTPException(403, "Claims staff only")
    async with await connect() as conn:   # one transaction: claim decision + proposal + log, or nothing
        # FOR UPDATE: two people clicking at once cannot both decide the same proposal.
        cur = await conn.execute(
            "SELECT dp.id, dp.run_id, dp.status, dp.proposed_decision, dp.proposed_amount, dp.required_role,"
            " c.claim_no FROM decision_proposals dp JOIN claims c ON c.id = dp.claim_id"
            " WHERE dp.id = %s FOR UPDATE OF dp", (proposal_id,))
        proposal = await cur.fetchone()
        if proposal is None:
            raise HTTPException(404, "Proposal not found")
        if proposal["status"] != "PENDING":
            raise HTTPException(409, f"This proposal is already {proposal['status'].lower()}")
        # G4: the named person. A claims officer cannot touch a proposal for a senior manager.
        if proposal["required_role"] == "CLAIMS_MANAGER" and user["role"] != "CLAIMS_MANAGER":
            raise HTTPException(403, "Above your authority of INR 1,00,000: a senior claims manager must decide")

        outcome = {"proposal": "dismissed"}
        if body.action == "ACCEPT":
            # The very same function and rules as a person's own decision on the staff desk.
            outcome = await apply_decision(
                conn, user, proposal["claim_no"], proposal["proposed_decision"], proposal["proposed_amount"],
                f"Agent proposal #{proposal_id} accepted: {body.note}")
        new_status = "ACCEPTED" if body.action == "ACCEPT" else "DISMISSED"
        await conn.execute(
            "UPDATE decision_proposals SET status = %s, decided_by = %s, decided_note = %s WHERE id = %s",
            (new_status, user["id"], body.note, proposal_id))
        await log_step(conn, proposal["run_id"], "STAFF", "decide_proposal",
                       {"proposalId": proposal_id, "action": body.action}, outcome,
                       reason=body.note, approver=user["id"])
        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, entity_id, detail) VALUES (%s, %s, 'proposal', %s, %s)",
            (user["id"], "AGENT_PROPOSAL_" + new_status, proposal_id, body.note))
    return {"proposalId": proposal_id, "status": new_status, "claim": outcome}


@router.get("/messages")
async def messages(user=Depends(get_current_user)):
    # What the agents sent to customers (staff view).
    staff_only(user)
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT id, kind, claim_id, policy_id, body, created_at, customer_id FROM agent_messages"
            " ORDER BY id DESC LIMIT 30")
        rows = await cur.fetchall()
    return [{"id": m["id"], "kind": m["kind"], "body": m["body"], "customerId": m["customer_id"],
             "sentAt": m["created_at"]} for m in rows]


@router.get("/my-messages")
async def my_messages(user=Depends(get_current_user)):
    # A customer sees only the messages sent to them.
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT id, kind, body, created_at FROM agent_messages WHERE customer_id = %s"
            " ORDER BY id DESC LIMIT 20", (user["id"],))
        rows = await cur.fetchall()
    return [{"id": m["id"], "kind": m["kind"], "body": m["body"], "sentAt": m["created_at"]} for m in rows]
