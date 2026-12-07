"""Staff desk: underwriter, claims officer, senior claims manager and admin (PS 3.3).

Owner: Hemant (stretch roles, added 7 Dec).
  - Underwriter: review a REFERRED proposal, then accept or decline it.
  - Claims officer / senior claims manager: claims queue with an authority limit (SS-G5).
  - Admin: knowledge documents with their versions (SS-I8) and the AI audit log (read only).

Every route checks the role itself with a plain "if": 401 = not logged in, 403 = logged in
but the wrong role. Staff accounts are made only by scripts/seed_users.py, never by /register.
"""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.config import DEMO_TODAY
from backend.db import connect
from backend.security import CLAIMS_STAFF, get_current_user
from backend.underwriting import age_on

router = APIRouter(prefix="/api/staff", tags=["staff"])

# Claims Approval Authority Matrix 2026.1 (docs/kb): "A claims officer decides claims up to
# INR 1,00,000. A senior claims manager decides claims above INR 1,00,000."
# The limit applies to the amount claimed (the estimate), so exactly 1,00,000 is the officer's.
OFFICER_LIMIT = Decimal("100000")

# A decision needs a complete file: ID card, doctor's advice and cost estimate received.
READY_FOR_DECISION = ("DOCUMENTS_COMPLETE", "ELIGIBILITY_CHECK")


class Review(BaseModel):
    decision: str = Field(pattern="^(ACCEPT|DECLINE)$")
    note: str = Field(min_length=5, max_length=500)   # every staff decision gives a reason


class ClaimDecision(BaseModel):
    decision: str = Field(pattern="^(APPROVE|REJECT)$")
    # Leave empty to approve the full estimate; a lower figure approves part of the claim.
    approvedAmount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    note: str = Field(min_length=5, max_length=500)


# ---------- Underwriter ----------

@router.get("/proposals")
async def referred_proposals(user=Depends(get_current_user)):
    if user["role"] != "UNDERWRITER":
        raise HTTPException(403, "Underwriters only")
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT pr.id, pr.uw_reason, pr.created_at, pl.name AS plan, q.sum_insured, q.total,"
            " cp.full_name AS customer"
            " FROM proposals pr JOIN quotes q ON q.id = pr.quote_id JOIN plans pl ON pl.id = q.plan_id"
            " LEFT JOIN customer_profiles cp ON cp.user_id = q.customer_id"
            " WHERE pr.status = 'REFERRED' ORDER BY pr.created_at"
        )
        proposals = await cur.fetchall()
        result = []
        for p in proposals:
            cur = await conn.execute(
                "SELECT name, relationship, dob, condition, condition_since FROM proposal_members"
                " WHERE proposal_id = %s ORDER BY id", (p["id"],))
            members = [{"name": m["name"], "relationship": m["relationship"],
                        "age": age_on(m["dob"], DEMO_TODAY), "condition": m["condition"],
                        "conditionSince": m["condition_since"]} for m in await cur.fetchall()]
            result.append({"proposalId": p["id"], "customer": p["customer"], "plan": p["plan"],
                           "cover": p["sum_insured"], "total": str(p["total"]),
                           "reason": p["uw_reason"], "submittedOn": p["created_at"].date(),
                           "members": members})
    return result


@router.post("/proposals/{proposal_id}/review")
async def review_proposal(proposal_id: int, body: Review, user=Depends(get_current_user)):
    if user["role"] != "UNDERWRITER":
        raise HTTPException(403, "Underwriters only")
    async with await connect() as conn:
        # FOR UPDATE: two underwriters clicking at once cannot both decide.
        cur = await conn.execute(
            "SELECT pr.status, q.member_ages FROM proposals pr JOIN quotes q ON q.id = pr.quote_id"
            " WHERE pr.id = %s FOR UPDATE OF pr", (proposal_id,))
        proposal = await cur.fetchone()
        if proposal is None:
            raise HTTPException(404, "Proposal not found")
        if proposal["status"] != "REFERRED":
            raise HTTPException(409, f"Only a referred proposal can be reviewed (this one is {proposal['status']})")

        if body.decision == "ACCEPT":
            # Same rule as an automatic accept: the price was worked out for the quote's ages.
            cur = await conn.execute("SELECT dob FROM proposal_members WHERE proposal_id = %s", (proposal_id,))
            ages = sorted(age_on(m["dob"], DEMO_TODAY) for m in await cur.fetchall())
            if ages != sorted(proposal["member_ages"]):
                raise HTTPException(409, "The members differ from the quote. The customer must save a new quote.")

        status = "ACCEPTED" if body.decision == "ACCEPT" else "DECLINED"
        await conn.execute(
            "UPDATE proposals SET status = %s, reviewed_by = %s, review_note = %s WHERE id = %s",
            (status, user["id"], body.note, proposal_id))
        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, entity_id, detail)"
            " VALUES (%s, %s, 'proposal', %s, %s)",
            (user["id"], "UW_" + body.decision, proposal_id, body.note))
    # ACCEPTED: the customer can now pay for it (payments.py only takes ACCEPTED proposals).
    return {"proposalId": proposal_id, "status": status}


# ---------- Claims officer and senior claims manager ----------

@router.get("/claims")
async def claims_queue(user=Depends(get_current_user)):
    if user["role"] not in CLAIMS_STAFF:
        raise HTTPException(403, "Claims staff only")
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT c.claim_no, c.hospital, c.admission_date, c.mode, c.estimate, c.status,"
            " c.decision, c.approved_amount, c.decision_note, c.decided_on,"
            " p.policy_no, p.sum_insured, pl.name AS plan, m.name AS member,"
            " (SELECT COUNT(*) FROM claim_documents d WHERE d.claim_id = c.id AND d.status = 'DUE'"
            "   AND d.doc_type IN ('ID_CARD', 'DOCTOR_ADVICE', 'COST_ESTIMATE')) AS docs_due"
            " FROM claims c JOIN policies p ON p.id = c.policy_id JOIN plans pl ON pl.id = p.plan_id"
            " JOIN policy_members m ON m.id = c.member_id"
            " ORDER BY c.status = 'DECIDED', c.created_at"   # open claims first, oldest first
        )
        rows = await cur.fetchall()
    queue = []
    for c in rows:
        needs_manager = c["estimate"] > OFFICER_LIMIT
        within_my_authority = user["role"] == "CLAIMS_MANAGER" or not needs_manager
        queue.append({
            "claimNo": c["claim_no"], "policyNo": c["policy_no"], "plan": c["plan"],
            "member": c["member"], "hospital": c["hospital"], "admissionDate": c["admission_date"],
            "mode": c["mode"], "estimate": str(c["estimate"]), "sumInsured": c["sum_insured"],
            "status": c["status"], "documentsDue": c["docs_due"],
            "decidedBy": "Senior claims manager" if needs_manager else "Claims officer",
            "canDecide": c["status"] in READY_FOR_DECISION and within_my_authority,
            "decision": c["decision"], "decisionNote": c["decision_note"], "decidedOn": c["decided_on"],
            "approvedAmount": str(c["approved_amount"]) if c["approved_amount"] else None,
        })
    return queue


@router.post("/claims/{claim_no}/decision")
async def decide_claim(claim_no: str, body: ClaimDecision, user=Depends(get_current_user)):
    async with await connect() as conn:
        return await apply_decision(conn, user, claim_no, body.decision, body.approvedAmount, body.note)


async def apply_decision(conn, user, claim_no, decision, approved_amount, note):
    # The ONE place where a claim becomes APPROVED or REJECTED, with every authority rule.
    # The staff desk calls it directly; the AI-C approval queue (routers/agents.py) calls it too,
    # so an accepted agent proposal passes exactly the same checks as a person's own decision.
    # It runs inside the caller's transaction (conn), so the caller can do more work atomically.
    if user["role"] not in CLAIMS_STAFF:
        raise HTTPException(403, "Claims staff only")
    # FOR UPDATE: the claim cannot be decided twice, or change while we decide.
    cur = await conn.execute(
        "SELECT c.id, c.status, c.estimate, p.sum_insured FROM claims c"
        " JOIN policies p ON p.id = c.policy_id WHERE c.claim_no = %s FOR UPDATE OF c",
        (claim_no,))
    claim = await cur.fetchone()
    if claim is None:
        raise HTTPException(404, "Claim not found")
    if claim["status"] == "DECIDED":
        raise HTTPException(409, "This claim is already decided")
    if claim["status"] not in READY_FOR_DECISION:
        raise HTTPException(409, "The file is not complete: documents are still due")
    # The authority rule lives here on the server; the hidden button on the page is only UX.
    if user["role"] == "CLAIMS_OFFICER" and claim["estimate"] > OFFICER_LIMIT:
        raise HTTPException(403, "Above your authority of INR 1,00,000: a senior claims manager must decide")

    amount = None
    if decision == "APPROVE":
        amount = approved_amount or claim["estimate"]
        if amount > claim["estimate"]:
            raise HTTPException(422, "The approved amount cannot be more than the amount claimed")
        if amount > claim["sum_insured"]:
            raise HTTPException(422, "The approved amount cannot be more than the sum insured")

    result = "APPROVED" if decision == "APPROVE" else "REJECTED"
    await conn.execute(
        "UPDATE claims SET status = 'DECIDED', decision = %s, approved_amount = %s,"
        " decision_note = %s, decided_by = %s, decided_on = %s WHERE id = %s",
        (result, amount, note, user["id"], DEMO_TODAY, claim["id"]))
    await conn.execute(
        "INSERT INTO audit_log (user_id, action, entity, entity_id, detail)"
        " VALUES (%s, %s, 'claim', %s, %s)",
        (user["id"], "CLAIM_" + result, claim["id"], note))
    return {"claimNo": claim_no, "status": "DECIDED", "decision": result,
            "approvedAmount": f"{amount:.2f}" if amount else None}   # money as a string, 2 decimals


# ---------- Admin (read only) ----------

@router.get("/documents")
async def knowledge_documents(user=Depends(get_current_user)):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Admin only")
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT d.title, d.doc_type, d.plan_id, d.version, d.effective_date, d.superseded_on,"
            " d.audience, d.source_file, d.extracted_with, COUNT(k.id) AS chunks"
            " FROM kb_documents d LEFT JOIN kb_chunks k ON k.document_id = d.id"
            " GROUP BY d.id ORDER BY d.title, d.effective_date"
        )
        rows = await cur.fetchall()
    # "Indexed" = the ingest script stored at least one chunk with its embedding.
    return [{"title": r["title"], "type": r["doc_type"], "planId": r["plan_id"],
             "version": r["version"], "effectiveDate": r["effective_date"],
             "supersededOn": r["superseded_on"], "audience": r["audience"],
             "sourceFile": r["source_file"], "extractedWith": r["extracted_with"], "chunks": r["chunks"],
             "indexed": r["chunks"] > 0} for r in rows]


@router.get("/ai-logs")
async def ai_logs(user=Depends(get_current_user)):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Admin only")
    async with await connect() as conn:
        # Inputs were masked before they were stored (llm.mask_personal_data), so no PAN here.
        cur = await conn.execute(
            "SELECT l.id, l.module, l.masked_input, l.sources, l.confidence, l.status, l.latency_ms,"
            " l.created_at, u.email FROM ai_logs l LEFT JOIN users u ON u.id = l.user_id"
            " ORDER BY l.id DESC LIMIT 50"
        )
        rows = await cur.fetchall()
    return [{"id": r["id"], "module": r["module"], "input": r["masked_input"],
             "sources": r["sources"], "confidence": r["confidence"], "status": r["status"],
             "latencyMs": r["latency_ms"], "at": r["created_at"], "user": r["email"] or "visitor"}
            for r in rows]
