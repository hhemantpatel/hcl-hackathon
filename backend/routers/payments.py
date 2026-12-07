from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from backend.config import DEMO_TODAY, FREE_LOOK_DAYS
from backend.db import connect
from backend.security import get_current_user
from backend.underwriting import period

router = APIRouter(prefix="/api/payments", tags=["payments"])


class Payment(BaseModel):
    proposalId: int = Field(gt=0)
    idempotencyKey: str = Field(min_length=1, max_length=64)
    method: Literal["UPI", "CARD", "NETBANKING"]
    sandboxToken: str = Field(min_length=1, max_length=100)


async def receipt(conn, payment):
    policy = (
        await (
            await conn.execute(
                "SELECT policy_no FROM policies WHERE proposal_id=%s",
                (payment["proposal_id"],),
            )
        ).fetchone()
        if payment["status"] == "SUCCESS"
        else None
    )
    return {
        "paymentId": payment["id"],
        "status": payment["status"],
        "amount": str(payment["amount"]),
        "policyNo": policy["policy_no"] if policy else None,
    }


@router.post("", status_code=201)
async def pay(body: Payment, response: Response, user=Depends(get_current_user)):
    async with await connect() as conn:
        # Serialize all attempts for a proposal, including different keys from two tabs.
        q = await (
            await conn.execute(
                """SELECT p.status,q.total,q.plan_id,q.sum_insured,q.valid_till
            FROM proposals p JOIN quotes q ON q.id=p.quote_id WHERE p.id=%s AND q.customer_id=%s
            FOR UPDATE OF p""",
                (body.proposalId, user["id"]),
            )
        ).fetchone()
        if not q:
            raise HTTPException(404, "Proposal unavailable")
        await conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            (body.idempotencyKey,),
        )
        prior = await (
            await conn.execute(
                "SELECT * FROM payments WHERE idempotency_key=%s",
                (body.idempotencyKey,),
            )
        ).fetchone()
        if prior:
            if (
                prior["proposal_id"] != body.proposalId
                or prior["method"] != body.method
            ):
                raise HTTPException(409, "Payment key already used for another request")
            response.status_code = 200
            return await receipt(conn, prior)
        success = await (
            await conn.execute(
                "SELECT * FROM payments WHERE proposal_id=%s AND status='SUCCESS'",
                (body.proposalId,),
            )
        ).fetchone()
        if success:
            response.status_code = 200
            return await receipt(conn, success)
        if q["status"] != "ACCEPTED" or q["valid_till"] < DEMO_TODAY:
            raise HTTPException(
                409, "An accepted proposal with a valid quote is required"
            )
        if body.sandboxToken.endswith("@fail"):
            status = "FAILED"
        elif body.sandboxToken.endswith("@okbank"):
            status = "SUCCESS"
        else:
            raise HTTPException(422, "Use a sandbox token ending in @okbank or @fail")
        payment = await (
            await conn.execute(
                """INSERT INTO payments(proposal_id,idempotency_key,method,amount,status)
            VALUES (%s,%s,%s,%s,%s) RETURNING *""",
                (body.proposalId, body.idempotencyKey, body.method, q["total"], status),
            )
        ).fetchone()
        await conn.execute(
            "INSERT INTO audit_log(user_id,action,entity,entity_id,detail) VALUES (%s,'PAY','payment',%s,%s)",
            (user["id"], payment["id"], status),
        )
        if status == "SUCCESS":
            wording = await (
                await conn.execute(
                    """SELECT version FROM policy_wordings WHERE plan_id=%s
                AND effective_date<=%s ORDER BY effective_date DESC LIMIT 1""",
                    (q["plan_id"], DEMO_TODAY),
                )
            ).fetchone()
            if not wording:
                raise HTTPException(409, "Missing effective wording for this plan")
            end, free_end = period(DEMO_TODAY, FREE_LOOK_DAYS)
            policy = await (
                await conn.execute(
                    """INSERT INTO policies(policy_no,customer_id,plan_id,proposal_id,
                sum_insured,start_date,end_date,free_look_end,premium_paid,wording_version)
                VALUES ('POL-HF-'||%s||'-'||lpad(nextval('issued_policy_numbers')::text,6,'0'),
                %s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (
                        DEMO_TODAY.strftime("%y"),
                        user["id"],
                        q["plan_id"],
                        body.proposalId,
                        q["sum_insured"],
                        DEMO_TODAY,
                        end,
                        free_end,
                        q["total"],
                        wording["version"],
                    ),
                )
            ).fetchone()
            await conn.execute(
                """INSERT INTO installments(policy_id,policy_year,year_start,year_end,amount,payment_id)
                   VALUES (%s,1,%s,%s,%s,%s)""",
                (policy["id"], DEMO_TODAY, end, q["total"], payment["id"]),
            )
            await conn.execute(
                """INSERT INTO policy_members(policy_id,name,dob,relationship)
                SELECT %s,name,dob,relationship FROM proposal_members WHERE proposal_id=%s""",
                (policy["id"], body.proposalId),
            )
            await conn.execute(
                "INSERT INTO audit_log(user_id,action,entity,entity_id) VALUES (%s,'ISSUE','policy',%s)",
                (user["id"], policy["id"]),
            )
        return await receipt(conn, payment)
