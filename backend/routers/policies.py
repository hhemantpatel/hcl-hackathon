"""My policies + free-look cancel (owner: Abhishek). PS SS-F1..F3, scenarios 10-11.

Every query has "customer_id = %s": a customer only ever sees and cancels their own policies.
Status, renewal days and grace end are worked out from DEMO_TODAY, never stored.
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from backend.config import DEMO_TODAY, FREE_LOOK_DAYS
from backend.db import connect
from backend.routers.payments import METHODS, receipt, sandbox_status
from backend.security import get_current_user
from backend.underwriting import period, refund

router = APIRouter(prefix="/api/policies", tags=["policies"])

GRACE_DAYS = 30   # PS renewal policy: 30-day grace period after expiry, no cover during it
# "Renew now" opens 60 days before expiry (the same window as the in-app renewal alert; the
# email reminder goes at 30 days) and closes when the grace period ends.
RENEWAL_OPENS_DAYS = 60


def renewal_window(end_date):
    # (first day, last day) on which this policy may be renewed.
    return end_date - timedelta(days=RENEWAL_OPENS_DAYS), end_date + timedelta(days=GRACE_DAYS)


@router.get("")
async def my_policies(page: int = Query(1, ge=1), pageSize: int = Query(10, ge=1, le=50),
                      user=Depends(get_current_user)):
    async with await connect() as conn:
        # We fetch one row more than a page: if it exists, there is a next page.
        cur = await conn.execute(
            "SELECT p.*, pl.name AS plan, pl.insurer, pr.nominee_name, pr.nominee_relationship,"
            "  ARRAY(SELECT pm.name FROM policy_members pm WHERE pm.policy_id = p.id ORDER BY pm.id)"
            "  AS members,"
            # The last PAID year (installments): a renewal pays the same amount for the next year.
            " (SELECT amount FROM installments i WHERE i.policy_id = p.id"
            "  ORDER BY i.policy_year DESC LIMIT 1) AS last_amount"
            " FROM policies p JOIN plans pl ON pl.id = p.plan_id"
            " LEFT JOIN proposals pr ON pr.id = p.proposal_id"
            " WHERE p.customer_id = %s ORDER BY p.start_date DESC, p.id DESC LIMIT %s OFFSET %s",
            (user["id"], pageSize + 1, (page - 1) * pageSize),
        )
        rows = await cur.fetchall()

    items = []
    for p in rows[:pageSize]:
        if p["status"] == "CANCELLED":
            status = "CANCELLED"
        elif DEMO_TODAY < p["start_date"]:
            status = "UPCOMING"
        elif DEMO_TODAY > p["end_date"]:
            status = "EXPIRED"
        else:
            status = "ACTIVE"
        items.append({
            "id": p["id"],
            "policyNo": p["policy_no"],
            "planId": p["plan_id"],
            "plan": p["plan"],
            "insurer": p["insurer"],
            "sumInsured": p["sum_insured"],
            "premiumPaid": str(p["premium_paid"]),
            "startDate": p["start_date"],
            "endDate": p["end_date"],
            "freeLookEnd": p["free_look_end"],
            "wordingVersion": p["wording_version"],
            "status": status,
            "members": p["members"],
            "nominee": p["nominee_name"],
            "nomineeRelationship": p["nominee_relationship"],
            # Renewal is due the day after the end date: Neha's 13 Jan 2027 end -> 49 days.
            "renewalDays": (p["end_date"] + timedelta(days=1) - DEMO_TODAY).days,
            "graceEnd": p["end_date"] + timedelta(days=GRACE_DAYS),
            "canCancel": status == "ACTIVE" and DEMO_TODAY <= p["free_look_end"],
            "canRenew": (status != "CANCELLED" and p["last_amount"] is not None
                         and renewal_window(p["end_date"])[0] <= DEMO_TODAY <= renewal_window(p["end_date"])[1]),
            "renewalOpens": renewal_window(p["end_date"])[0],
            "renewalAmount": str(p["last_amount"]) if p["last_amount"] is not None else None,
        })
    return {"items": items, "page": page, "hasNext": len(rows) > pageSize}


@router.post("/{policy_id}/cancel")
async def cancel(policy_id: int, user=Depends(get_current_user)):
    async with await connect() as conn:
        # FOR UPDATE: two clicks on Cancel cannot both refund.
        cur = await conn.execute(
            "SELECT * FROM policies WHERE id = %s AND customer_id = %s FOR UPDATE",
            (policy_id, user["id"]),
        )
        p = await cur.fetchone()
        if p is None:
            raise HTTPException(404, "Policy unavailable")
        if p["status"] == "CANCELLED" or not p["start_date"] <= DEMO_TODAY <= p["free_look_end"]:
            raise HTTPException(409, "Policy already cancelled or outside its free-look period")

        # PS: no refund once a claim has been made.
        cur = await conn.execute("SELECT 1 FROM claims WHERE policy_id = %s LIMIT 1", (policy_id,))
        if await cur.fetchone():
            raise HTTPException(409, "A claim exists. Free-look cancellation and refund are unavailable.")

        amount = refund(p["premium_paid"], p["start_date"], p["end_date"], DEMO_TODAY)
        await conn.execute("UPDATE policies SET status = 'CANCELLED' WHERE id = %s", (policy_id,))
        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, entity_id, detail)"
            " VALUES (%s, 'CANCEL', 'policy', %s, %s)",
            (user["id"], policy_id, f"Sandbox refund INR {amount}"),
        )
        return {"policyNo": p["policy_no"], "status": "CANCELLED", "refund": str(amount)}


class RenewalPayment(BaseModel):
    idempotencyKey: str = Field(min_length=1, max_length=64)
    method: str
    sandboxToken: str = Field(min_length=1, max_length=100)


@router.post("/{policy_id}/renew", status_code=201)
async def renew(policy_id: int, body: RenewalPayment, response: Response, user=Depends(get_current_user)):
    """Renew now (PS SS-F3): pay the next policy year. The same guards as buying:

    1. FOR UPDATE on the policy: two tabs renewing at once wait in a line.
    2. The idempotency key: a retry returns the FIRST result, never a second charge.
    3. The renewal window: once a year is paid, the end date moves a year on, so the
       window is closed and a second renewal is refused.
    4. The database: ux_successful_renewal (one SUCCESS per policy year) and
       installments UNIQUE (policy_id, policy_year): a year can never be paid twice.
    """
    if body.method not in METHODS:
        raise HTTPException(422, "Payment method must be UPI, CARD or NETBANKING")

    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT * FROM policies WHERE id = %s AND customer_id = %s FOR UPDATE",
            (policy_id, user["id"]),
        )
        policy = await cur.fetchone()
        if policy is None:
            raise HTTPException(404, "Policy unavailable")

        # The same key sent twice at the same moment: the second request waits here.
        await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (body.idempotencyKey,))
        cur = await conn.execute("SELECT * FROM payments WHERE idempotency_key = %s", (body.idempotencyKey,))
        earlier = await cur.fetchone()
        if earlier:
            if earlier["policy_id"] != policy_id or earlier["method"] != body.method:
                raise HTTPException(409, "Payment key already used for another request")
            response.status_code = 200
            return await receipt(conn, earlier)

        if policy["status"] == "CANCELLED":
            raise HTTPException(409, "A cancelled policy cannot be renewed")
        opens, closes = renewal_window(policy["end_date"])
        if DEMO_TODAY < opens:
            raise HTTPException(409, f"Covered until {policy['end_date']}. Renewal opens on {opens}.")
        if DEMO_TODAY > closes:
            raise HTTPException(409, "The 30-day grace period has ended. Please buy a new policy.")

        # The next year = one more than the last PAID year. Same premium as that year
        # (assumption: re-rating by age band at renewal is out of scope, see README).
        cur = await conn.execute(
            "SELECT policy_year, amount FROM installments WHERE policy_id = %s"
            " ORDER BY policy_year DESC LIMIT 1", (policy_id,))
        last = await cur.fetchone()
        if last is None:
            raise HTTPException(409, "No paid year on record for this policy")
        next_year = last["policy_year"] + 1

        status = sandbox_status(body.sandboxToken)
        cur = await conn.execute(
            "INSERT INTO payments (policy_id, policy_year, idempotency_key, method, amount, status)"
            " VALUES (%s, %s, %s, %s, %s, %s) RETURNING *",
            (policy_id, next_year, body.idempotencyKey, body.method, last["amount"], status),
        )
        payment = await cur.fetchone()
        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, entity_id, detail)"
            " VALUES (%s, 'RENEW_PAY', 'payment', %s, %s)",
            (user["id"], payment["id"], f"{status}, policy year {next_year}"),
        )

        if status == "SUCCESS":
            # Cover goes on without a gap: the new year starts the day after the old end date.
            year_start = policy["end_date"] + timedelta(days=1)
            year_end = period(year_start, FREE_LOOK_DAYS)[0]   # one year minus a day
            await conn.execute(
                "INSERT INTO installments (policy_id, policy_year, year_start, year_end, amount, payment_id)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (policy_id, next_year, year_start, year_end, last["amount"], payment["id"]),
            )
            await conn.execute("UPDATE policies SET end_date = %s WHERE id = %s", (year_end, policy_id))
            await conn.execute(
                "INSERT INTO audit_log (user_id, action, entity, entity_id, detail)"
                " VALUES (%s, 'RENEW', 'policy', %s, %s)",
                (user["id"], policy_id, f"Year {next_year}: {year_start} to {year_end}"),
            )
        return await receipt(conn, payment)

