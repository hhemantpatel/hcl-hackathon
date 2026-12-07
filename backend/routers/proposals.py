"""Proposal with health declaration + underwriting decision (owner: Abhishek). PS SS-D1..D4, scenario 8-9.

Flow: load MY saved quote -> check it is still valid -> run the underwriting rules
-> store proposal + members -> audit -> return ACCEPTED / REFERRED / DECLINED with the reason.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.config import DEMO_TODAY
from backend.db import connect
from backend.security import get_current_user
from backend.underwriting import Member, age_on, assess

router = APIRouter(prefix="/api/proposals", tags=["proposals"])


class Proposal(BaseModel):
    quoteId: int = Field(gt=0)
    members: list[Member] = Field(min_length=1, max_length=4)
    nomineeName: str = Field(min_length=1, max_length=200)
    nomineeRelationship: str = Field(min_length=1, max_length=50)
    nomineeShare: int = 100
    address: str = Field(min_length=1, max_length=1000)
    declarationAccepted: bool
    wordingRead: bool


@router.post("", status_code=201)
async def submit(body: Proposal, user=Depends(get_current_user)):
    # The two ticks and the 100% nominee share are legal must-haves (PS SS-D1).
    if not body.declarationAccepted or not body.wordingRead:
        raise HTTPException(422, "Please confirm the declaration and that you read the wording")
    if body.nomineeShare != 100:
        raise HTTPException(422, "The nominee must get a 100% share")

    async with await connect() as conn:
        # "AND customer_id" = nobody can use someone else's quote (owner check).
        # FOR SHARE = the quote cannot change while we read it.
        cur = await conn.execute(
            "SELECT * FROM quotes WHERE id = %s AND customer_id = %s FOR SHARE",
            (body.quoteId, user["id"]),
        )
        quote = await cur.fetchone()
        if quote is None:
            raise HTTPException(404, "Quote unavailable")
        if quote["valid_till"] < DEMO_TODAY:
            raise HTTPException(409, "Quote has expired")
        # One quote buys one policy: going back and submitting again must not lead to a
        # second paid policy for the same family (PS SS-E3).
        cur = await conn.execute(
            "SELECT 1 FROM policies p JOIN proposals pr ON pr.id = p.proposal_id"
            " WHERE pr.quote_id = %s LIMIT 1", (quote["id"],))
        if await cur.fetchone():
            raise HTTPException(409, "This quote already has a policy. Save a new quote to buy again.")

        try:
            status, reason = assess(body.members, quote["sum_insured"], DEMO_TODAY)
        except ValueError as err:
            raise HTTPException(422, str(err))

        # The price was worked out for certain ages: different people need a new quote.
        ages = sorted(age_on(m.dob, DEMO_TODAY) for m in body.members)
        if status == "ACCEPTED" and ages != sorted(quote["member_ages"]):
            # Say both age lists, so the customer sees which date of birth does not fit.
            quoted = ", ".join(str(a) for a in sorted(quote["member_ages"]))
            entered = ", ".join(str(a) for a in ages)
            raise HTTPException(
                409, f"This quote is priced for age(s) {quoted}, but the members you entered are"
                     f" {entered} (ages on {DEMO_TODAY}). Fix the dates of birth, or save a new quote"
                     " with these members.")

        cur = await conn.execute(
            "INSERT INTO proposals (quote_id, status, uw_reason, nominee_name, nominee_relationship,"
            " nominee_share, address, declaration_accepted, wording_read)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, true, true) RETURNING id",
            (body.quoteId, status, reason, body.nomineeName, body.nomineeRelationship,
             body.nomineeShare, body.address),
        )
        proposal = await cur.fetchone()

        for m in body.members:
            await conn.execute(
                "INSERT INTO proposal_members (proposal_id, name, dob, relationship, condition,"
                " condition_since) VALUES (%s, %s, %s, %s, %s, %s)",
                (proposal["id"], m.name, m.dob, m.relationship, m.condition, m.conditionSince),
            )

        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, entity_id, detail)"
            " VALUES (%s, 'SUBMIT', 'proposal', %s, %s)",
            (user["id"], proposal["id"], status),
        )
        return {
            "proposalId": proposal["id"],
            "status": status,
            "reason": reason,
            "total": str(quote["total"]),   # string: money stays exact in JSON
        }
