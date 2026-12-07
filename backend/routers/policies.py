"""My policies + free-look cancel (owner: Abhishek). PS SS-F1..F3, scenarios 10-11.

Every query has "customer_id = %s": a customer only ever sees and cancels their own policies.
Status, renewal days and grace end are worked out from DEMO_TODAY, never stored.
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.config import DEMO_TODAY
from backend.db import connect
from backend.security import get_current_user
from backend.underwriting import refund

router = APIRouter(prefix="/api/policies", tags=["policies"])

GRACE_DAYS = 30   # PS renewal policy: 30-day grace period after expiry, no cover during it


@router.get("")
async def my_policies(page: int = Query(1, ge=1), pageSize: int = Query(10, ge=1, le=50),
                      user=Depends(get_current_user)):
    async with await connect() as conn:
        # We fetch one row more than a page: if it exists, there is a next page.
        cur = await conn.execute(
            "SELECT p.*, pl.name AS plan, pl.insurer, pr.nominee_name, pr.nominee_relationship,"
            "  ARRAY(SELECT pm.name FROM policy_members pm WHERE pm.policy_id = p.id ORDER BY pm.id)"
            "  AS members"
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
