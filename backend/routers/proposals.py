from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from backend.config import DEMO_TODAY
from backend.db import connect
from backend.security import get_current_user
from backend.underwriting import Member, age_on, assess

router = APIRouter(prefix="/api/proposals", tags=["proposals"])


class Proposal(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    quoteId: int = Field(gt=0)
    members: Annotated[list[Member], Field(min_length=1, max_length=4)]
    nomineeName: str = Field(min_length=1, max_length=200)
    nomineeRelationship: str = Field(min_length=1, max_length=50)
    nomineeShare: Literal[100]
    address: str = Field(min_length=1, max_length=1000)
    declarationAccepted: Literal[True]
    wordingRead: Literal[True]


@router.post("", status_code=201)
async def submit(body: Proposal, user=Depends(get_current_user)):
    async with await connect() as conn:
        quote = await (
            await conn.execute(
                "SELECT * FROM quotes WHERE id=%s AND customer_id=%s FOR SHARE",
                (body.quoteId, user["id"]),
            )
        ).fetchone()
        if not quote:
            raise HTTPException(404, "Quote unavailable")
        if quote["valid_till"] < DEMO_TODAY:
            raise HTTPException(409, "Quote has expired")
        try:
            status, reason = assess(body.members, quote["sum_insured"], DEMO_TODAY)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        ages = sorted(age_on(m.dob, DEMO_TODAY) for m in body.members)
        if status == "ACCEPTED" and ages != sorted(quote["member_ages"]):
            raise HTTPException(
                409, "Members changed. Save a new quote with their current ages."
            )
        row = await (
            await conn.execute(
                """
            INSERT INTO proposals (quote_id,status,uw_reason,nominee_name,nominee_relationship,
                nominee_share,address,declaration_accepted,wording_read)
            VALUES (%s,%s,%s,%s,%s,%s,%s,true,true) RETURNING id
        """,
                (
                    body.quoteId,
                    status,
                    reason,
                    body.nomineeName,
                    body.nomineeRelationship,
                    body.nomineeShare,
                    body.address,
                ),
            )
        ).fetchone()
        for m in body.members:
            await conn.execute(
                """INSERT INTO proposal_members
                (proposal_id,name,dob,relationship,condition,condition_since)
                VALUES (%s,%s,%s,%s,%s,%s)""",
                (
                    row["id"],
                    m.name,
                    m.dob,
                    m.relationship,
                    m.condition,
                    m.conditionSince,
                ),
            )
        await conn.execute(
            "INSERT INTO audit_log(user_id,action,entity,entity_id,detail) VALUES (%s,'SUBMIT','proposal',%s,%s)",
            (user["id"], row["id"], status),
        )
        return {
            "proposalId": row["id"],
            "status": status,
            "reason": reason,
            "total": str(quote["total"]),
        }
