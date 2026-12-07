"""Plan list with premiums, search, compare (owner: Vaibhav). PS 3.5 module B, SS-B1..B5.

Public: a visitor sees exact prices before giving any personal data (PS 3.4).
Every premium comes from backend/premium.py; this file never multiplies rates itself.
"""
from fastapi import APIRouter, HTTPException, Query

from backend.db import connect
from backend.premium import NotRatedError, money, plan_premium, rating_factors

router = APIRouter(tags=["plans"])


def parse_members(members):
    """'35,33,6' -> [35, 33, 6]. Anything else -> 422 with a readable message."""
    try:
        ages = [int(part) for part in members.split(",") if part.strip()]
    except ValueError:
        raise HTTPException(422, "members must be ages separated by commas, e.g. 35,33,6")
    if not ages:
        raise HTTPException(422, "members must list at least one age, e.g. 35,33,6")
    return ages


def plan_card(row, premium):
    # camelCase JSON, same names as the PS contracts (e.g. annualPremium)
    return {
        "planId": row["id"],
        "insurer": row["insurer"],
        "planName": row["name"],
        "annualPremium": money(premium),
        "roomRent": row["room_rent"],
        "copayPct": row["copay_pct"],
        "pedWaitMonths": row["ped_wait_months"],
        "restoration": row["restoration"],
        "hasMaternity": row["has_maternity"],
        "maternityCover": row["maternity_cover"],
        "cashlessHospitals": row["cashless_hospitals"],
        "claimSettlementPct": row["claim_settlement_pct"],
    }


# One query: every plan, with its base premium at this cover (NULL = not offered at this cover).
# Sorted in SQL by base premium: the family and age factors are the same for every plan in one
# request, so this is also the order of the final premiums.
PLANS_SQL = """
SELECT p.*, rb.base_premium
FROM plans p
LEFT JOIN rating_base rb ON rb.plan_id = p.id AND rb.sum_insured = %(cover)s
ORDER BY rb.base_premium NULLS LAST, p.id
"""


@router.get("/api/plans")
async def list_plans(
    members: str = Query(description="member ages, comma separated, e.g. 35,33,6"),
    cover: int = Query(gt=0, description="sum insured in rupees, e.g. 1000000 for 10 lakh"),
):
    ages = parse_members(members)

    async with await connect() as conn:
        try:
            factors = await rating_factors(conn, ages)   # once per request, not once per plan
        except NotRatedError as err:                     # includes InvalidMembersError
            raise HTTPException(422, str(err))

        cur = await conn.execute(PLANS_SQL, {"cover": cover})
        rows = await cur.fetchall()

        if all(row["base_premium"] is None for row in rows):
            cur = await conn.execute("SELECT DISTINCT sum_insured FROM rating_base ORDER BY 1")
            allowed = ", ".join(f"{r['sum_insured'] // 100000} lakh" for r in await cur.fetchall())
            raise HTTPException(422, f"Cover must be one of: {allowed}")

    plans, not_offered = [], []
    for row in rows:
        if row["base_premium"] is None:
            not_offered.append({"planId": row["id"], "planName": row["name"]})
        else:
            premium = plan_premium(row["base_premium"], factors["familyFactor"], factors["ageFactor"])
            plans.append(plan_card(row, premium))

    return {
        "members": ages,
        "cover": cover,
        "familyType": factors["familyType"],
        "ageBand": factors["ageBand"],
        "plans": plans,
        "notOffered": not_offered,   # e.g. Premier Health at 5 lakh
    }
