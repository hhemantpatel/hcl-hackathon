"""Sandbox payment + policy issue (owner: Abhishek). PS SS-E1..E4, SS-F1, scenario 10.

Idempotent: the browser sends the same idempotencyKey when it retries, so a double click
or a network retry returns the FIRST result and never charges twice.
On SUCCESS the payment, policy, first policy year and insured members are written in
ONE transaction: either all of them exist or none do.
"""
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from backend.config import DEMO_TODAY, FREE_LOOK_DAYS
from backend.db import connect
from backend.security import get_current_user
from backend.underwriting import period

router = APIRouter(prefix="/api/payments", tags=["payments"])

METHODS = ["UPI", "CARD", "NETBANKING"]


class Payment(BaseModel):
    proposalId: int = Field(gt=0)
    idempotencyKey: str = Field(min_length=1, max_length=64)
    method: str
    sandboxToken: str = Field(min_length=1, max_length=100)


def sandbox_status(token):
    # Sandbox gateway: the token's ending decides the result (PS 3.12 test data).
    # Used for buying (here) and for renewing (policies.py), so both behave the same.
    if token.endswith("@fail"):
        return "FAILED"
    if token.endswith("@okbank"):
        return "SUCCESS"
    raise HTTPException(422, "Use a sandbox token ending in @okbank or @fail")


async def receipt(conn, payment):
    # What the customer sees for a payment, the first time and on every retry.
    policy_no = None
    if payment["status"] == "SUCCESS":
        if payment["policy_id"]:   # a renewal: the policy already existed
            cur = await conn.execute("SELECT policy_no FROM policies WHERE id = %s", (payment["policy_id"],))
        else:                      # buying: the policy was made from this proposal
            cur = await conn.execute(
                "SELECT policy_no FROM policies WHERE proposal_id = %s", (payment["proposal_id"],))
        policy_no = (await cur.fetchone())["policy_no"]
    return {
        "paymentId": payment["id"],
        "status": payment["status"],
        "amount": str(payment["amount"]),
        "policyNo": policy_no,
        "policyYear": payment["policy_year"],   # 1 = bought now, 2+ = a renewal year
    }


@router.post("", status_code=201)
async def pay(body: Payment, response: Response, user=Depends(get_current_user)):
    if body.method not in METHODS:
        raise HTTPException(422, "Payment method must be UPI, CARD or NETBANKING")

    async with await connect() as conn:
        # Lock 1 - FOR UPDATE on the proposal: two tabs paying the same proposal wait in a
        # line instead of both issuing a policy. "q.customer_id" = only my own proposal.
        cur = await conn.execute(
            "SELECT p.status, q.total, q.plan_id, q.sum_insured, q.valid_till"
            " FROM proposals p JOIN quotes q ON q.id = p.quote_id"
            " WHERE p.id = %s AND q.customer_id = %s FOR UPDATE OF p",
            (body.proposalId, user["id"]),
        )
        proposal = await cur.fetchone()
        if proposal is None:
            raise HTTPException(404, "Proposal unavailable")

        # Lock 2 - the same key sent twice at the same moment: the second request waits
        # here until the first one has committed, then finds its row below.
        await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                           (body.idempotencyKey,))

        # Seen this key before? Return the first answer again (status 200, not a new 201).
        cur = await conn.execute("SELECT * FROM payments WHERE idempotency_key = %s",
                                 (body.idempotencyKey,))
        earlier = await cur.fetchone()
        if earlier:
            if earlier["proposal_id"] != body.proposalId or earlier["method"] != body.method:
                raise HTTPException(409, "Payment key already used for another request")
            response.status_code = 200
            return await receipt(conn, earlier)

        # Already paid with another key (e.g. a second tab)? Show that payment, never charge again.
        cur = await conn.execute(
            "SELECT * FROM payments WHERE proposal_id = %s AND status = 'SUCCESS'",
            (body.proposalId,))
        paid = await cur.fetchone()
        if paid:
            response.status_code = 200
            return await receipt(conn, paid)

        if proposal["status"] != "ACCEPTED" or proposal["valid_till"] < DEMO_TODAY:
            raise HTTPException(409, "An accepted proposal with a valid quote is required")

        # PS 3.4: a policy is sold only after KYC (the KYC portal, /kyc, sets VERIFIED).
        cur = await conn.execute("SELECT kyc_status FROM customer_profiles WHERE user_id = %s", (user["id"],))
        profile = await cur.fetchone()
        if profile is None or profile["kyc_status"] != "VERIFIED":
            raise HTTPException(409, "Complete your KYC before paying")

        status = sandbox_status(body.sandboxToken)

        cur = await conn.execute(
            "INSERT INTO payments (proposal_id, idempotency_key, method, amount, status)"
            " VALUES (%s, %s, %s, %s, %s) RETURNING *",
            (body.proposalId, body.idempotencyKey, body.method, proposal["total"], status),
        )
        payment = await cur.fetchone()
        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, entity_id, detail)"
            " VALUES (%s, 'PAY', 'payment', %s, %s)",
            (user["id"], payment["id"], status),
        )

        if status == "SUCCESS":
            await issue_policy(conn, user, body.proposalId, proposal, payment)
        return await receipt(conn, payment)


async def issue_policy(conn, user, proposal_id, proposal, payment):
    # The wording version in force TODAY is stored on the policy and never changes
    # (AI-B later answers from exactly this version).
    cur = await conn.execute(
        "SELECT version FROM policy_wordings WHERE plan_id = %s AND effective_date <= %s"
        " ORDER BY effective_date DESC LIMIT 1",
        (proposal["plan_id"], DEMO_TODAY),
    )
    wording = await cur.fetchone()
    if wording is None:
        raise HTTPException(409, "Missing effective wording for this plan")

    end, free_look_end = period(DEMO_TODAY, FREE_LOOK_DAYS)
    # Policy number POL-HF-<year>-<6 digits> from a database sequence: never repeats.
    cur = await conn.execute(
        "INSERT INTO policies (policy_no, customer_id, plan_id, proposal_id, sum_insured,"
        " start_date, end_date, free_look_end, premium_paid, wording_version)"
        " VALUES ('POL-HF-' || %s || '-' || lpad(nextval('issued_policy_numbers')::text, 6, '0'),"
        " %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (DEMO_TODAY.strftime("%y"), user["id"], proposal["plan_id"], proposal_id,
         proposal["sum_insured"], DEMO_TODAY, end, free_look_end, proposal["total"],
         wording["version"]),
    )
    policy = await cur.fetchone()

    # Year 1 is paid now; renewals add year 2, 3 ... (one row per paid year).
    await conn.execute(
        "INSERT INTO installments (policy_id, policy_year, year_start, year_end, amount, payment_id)"
        " VALUES (%s, 1, %s, %s, %s, %s)",
        (policy["id"], DEMO_TODAY, end, proposal["total"], payment["id"]),
    )
    # The insured people are copied from the proposal (no condition details on the card).
    await conn.execute(
        "INSERT INTO policy_members (policy_id, name, dob, relationship)"
        " SELECT %s, name, dob, relationship FROM proposal_members WHERE proposal_id = %s",
        (policy["id"], proposal_id),
    )
    await conn.execute(
        "INSERT INTO audit_log (user_id, action, entity, entity_id) VALUES (%s, 'ISSUE', 'policy', %s)",
        (user["id"], policy["id"]),
    )
