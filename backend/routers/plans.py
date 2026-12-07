"""Plan list with premiums, search, filters, compare (owner: Vaibhav). PS 3.5 module B, SS-B1..B5.

Public: a visitor sees exact prices before giving any personal data (PS 3.4).
Every premium comes from backend/premium.py; this file never multiplies rates itself.

Fast search (team target: under 300 ms): every filter and the sort run inside ONE SQL query,
so the database does the work on 4 small, indexed tables and only matching rows come back.
The search box in Plans.tsx waits 300 ms after the last key press before calling us.
"""
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from backend.db import connect
from backend.premium import PREMIUM_SQL, NotRatedError, money, plan_premium, rating_factors

router = APIRouter(tags=["plans"])

MAX_COMPARE = 3   # SS-B3: compare up to three plans

# Sort options -> fixed ORDER BY text. Only these strings ever reach the SQL (no injection).
# Plans not offered at the cover (no premium) always go last.
SORTS = {
    "premium": "premium ASC NULLS LAST, p.id",
    "premium_desc": "premium DESC NULLS LAST, p.id",
    "wait": "p.ped_wait_months ASC, premium ASC NULLS LAST, p.id",
    "hospitals": "p.cashless_hospitals DESC, premium ASC NULLS LAST, p.id",
    "claims": "p.claim_settlement_pct DESC, premium ASC NULLS LAST, p.id",
}
SortOption = Literal["premium", "premium_desc", "wait", "hospitals", "claims"]


def parse_members(members):
    """'35,33,6' -> [35, 33, 6]. Anything else -> 422 with a readable message."""
    try:
        ages = [int(part) for part in members.split(",") if part.strip()]
    except ValueError:
        raise HTTPException(422, "members must be ages separated by commas, e.g. 35,33,6")
    if not ages:
        raise HTTPException(422, "members must list at least one age, e.g. 35,33,6")
    return ages


def like_pattern(text):
    """User text -> safe ILIKE pattern: % and _ typed by the user match themselves."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def plan_card(row, premium):
    # camelCase JSON, same names as the PS contracts (e.g. annualPremium).
    # premium is None when the plan is not offered at the chosen cover (compare page).
    return {
        "planId": row["id"],
        "insurer": row["insurer"],
        "planName": row["name"],
        "annualPremium": None if premium is None else money(premium),
        "roomRent": row["room_rent"],
        "copayPct": row["copay_pct"],
        "pedWaitMonths": row["ped_wait_months"],
        "restoration": row["restoration"],
        "hasMaternity": row["has_maternity"],
        "maternityCover": row["maternity_cover"],
        "cashlessHospitals": row["cashless_hospitals"],
        "claimSettlementPct": row["claim_settlement_pct"],
        "popular": row["is_popular"],   # "Popular" label (SS-B5), from the plans table
    }


async def cover_exists(conn, cover):
    cur = await conn.execute("SELECT 1 FROM rating_base WHERE sum_insured = %s LIMIT 1", (cover,))
    return await cur.fetchone() is not None


async def covers_message(conn):
    cur = await conn.execute("SELECT DISTINCT sum_insured FROM rating_base ORDER BY 1")
    allowed = ", ".join(f"{r['sum_insured'] // 100000} lakh" for r in await cur.fetchall())
    return f"Cover must be one of: {allowed}"


@router.get("/api/plans")
async def list_plans(
    members: str = Query(description="member ages, comma separated, e.g. 35,33,6"),
    cover: int = Query(gt=0, description="sum insured in rupees, e.g. 1000000 for 10 lakh"),
    q: str | None = Query(None, max_length=50, description="search plan or insurer name"),
    noCopay: bool = Query(False, description="only plans without co-payment"),
    maternity: bool = Query(False, description="only plans that cover maternity"),
    maxPremium: int | None = Query(None, gt=0, description="highest yearly premium in rupees"),
    sort: SortOption = Query("premium", description="premium, premium_desc, wait, hospitals, claims"),
):
    ages = parse_members(members)

    # Build ONE query. Each filter adds a fixed piece of SQL; the user's values only ever
    # travel as parameters (%(name)s), never inside the SQL text.
    where = []
    params = {"cover": cover}
    if q and q.strip():
        where.append("(p.name ILIKE %(q)s OR p.insurer ILIKE %(q)s)")
        params["q"] = like_pattern(q.strip())
    if noCopay:
        where.append("p.copay_pct = 0")
    if maternity:
        where.append("p.has_maternity")

    async with await connect() as conn:
        try:
            factors = await rating_factors(conn, ages)   # once per request, not once per plan
        except NotRatedError as err:                     # includes InvalidMembersError
            raise HTTPException(422, str(err))
        params["family_factor"] = factors["familyFactor"]
        params["age_factor"] = factors["ageFactor"]

        if maxPremium is not None:
            # A plan not offered at this cover has no premium: it stays in the "not offered" list.
            where.append(f"(rb.base_premium IS NULL OR {PREMIUM_SQL} <= %(max_premium)s)")
            params["max_premium"] = maxPremium

        sql = (
            f"SELECT p.*, rb.base_premium, {PREMIUM_SQL} AS premium"
            " FROM plans p"
            " LEFT JOIN rating_base rb ON rb.plan_id = p.id AND rb.sum_insured = %(cover)s"
            + (" WHERE " + " AND ".join(where) if where else "")
            + f" ORDER BY {SORTS[sort]}"
        )
        cur = await conn.execute(sql, params)
        rows = await cur.fetchall()

        # No priced row: either the filters removed everything (fine, empty list)
        # or the cover itself is not sold (422).
        if not any(row["base_premium"] is not None for row in rows) and not await cover_exists(conn, cover):
            raise HTTPException(422, await covers_message(conn))

    plans, not_offered = [], []
    for row in rows:
        if row["base_premium"] is None:
            not_offered.append({"planId": row["id"], "planName": row["name"]})
        else:
            # The displayed value comes from the Python formula; SQL only filtered and sorted.
            premium = plan_premium(row["base_premium"], factors["familyFactor"], factors["ageFactor"])
            plans.append(plan_card(row, premium))

    return {
        "members": ages,
        "cover": cover,
        "familyType": factors["familyType"],
        "ageBand": factors["ageBand"],
        "plans": plans,              # [] when the filters match nothing
        "notOffered": not_offered,   # e.g. Premier Health at 5 lakh
    }


@router.get("/api/plans/compare")
async def compare_plans(
    ids: str = Query(description="plan ids, comma separated, at most 3, e.g. OR-CP,BG-FS,HL-PH"),
    members: str | None = Query(None, description="optional ages, e.g. 35,33,6, to show premiums"),
    cover: int | None = Query(None, gt=0, description="optional sum insured, to show premiums"),
):
    plan_ids = list(dict.fromkeys(part.strip() for part in ids.split(",") if part.strip()))
    if not plan_ids:
        raise HTTPException(422, "Pick at least one plan to compare")
    if len(plan_ids) > MAX_COMPARE:
        raise HTTPException(422, f"You can compare at most {MAX_COMPARE} plans")

    # Premiums are shown only when both members and cover are given.
    ages = parse_members(members) if members is not None and cover is not None else None

    async with await connect() as conn:
        factors = None
        if ages is not None:
            try:
                factors = await rating_factors(conn, ages)
            except NotRatedError as err:
                raise HTTPException(422, str(err))

        cur = await conn.execute(
            "SELECT p.*, rb.base_premium FROM plans p"
            " LEFT JOIN rating_base rb ON rb.plan_id = p.id AND rb.sum_insured = %s"
            " WHERE p.id = ANY(%s)",
            (cover, plan_ids),
        )
        by_id = {row["id"]: row for row in await cur.fetchall()}

    missing = [plan_id for plan_id in plan_ids if plan_id not in by_id]
    if missing:
        raise HTTPException(404, f"Unknown plan: {', '.join(missing)}")

    result = []
    for plan_id in plan_ids:          # keep the order the customer picked
        row = by_id[plan_id]
        premium = None
        if factors is not None and row["base_premium"] is not None:
            premium = plan_premium(row["base_premium"], factors["familyFactor"], factors["ageFactor"])
        result.append(plan_card(row, premium))
    return {
        "members": ages,
        "cover": cover if ages is not None else None,
        "plans": result,   # annualPremium is null without members + cover, or if not offered
    }
