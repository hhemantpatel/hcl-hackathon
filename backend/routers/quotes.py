"""Quote preview, add-ons and saved quotes (owner: Vaibhav). PS 3.5 module C, SS-C1..C5.

POST /api/quotes/preview is public: the full breakdown before any login (PS 3.4).
The browser never calculates a price; every change on the breakdown page calls preview again.
POST /api/quotes needs a login: it creates a personal record that the proposal (Abhishek) uses.
"""
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.config import DEMO_TODAY, QUOTE_VALID_DAYS
from backend.db import connect
from backend.premium import (
    NotOfferedError,
    NotRatedError,
    UnknownAddonError,
    UnknownPlanError,
    breakdown_json,
    money,
    quote_breakdown,
)
from backend.security import get_current_user

router = APIRouter(tags=["quotes"])


class QuoteRequest(BaseModel):
    planId: str = Field(min_length=1, max_length=10)
    members: list[int] = Field(min_length=1, max_length=6, description="ages, e.g. [35, 33, 6]")
    cover: int = Field(gt=0, description="sum insured in rupees, e.g. 1000000")
    addons: list[str] = Field(default=[], max_length=10, description="add-on codes")


async def price(conn, body):
    # Engine errors -> HTTP errors with the engine's own readable message.
    try:
        return await quote_breakdown(conn, body.planId, body.members, body.cover, body.addons)
    except UnknownPlanError as err:
        raise HTTPException(404, str(err))
    except (NotRatedError, NotOfferedError, UnknownAddonError) as err:
        raise HTTPException(422, str(err))


def quote_ref(plan_id, cover, quote_id):
    """BG-FS, 10 lakh, id 1125 -> 'FS-10L-2026-1125' (plan code, cover, year, number)."""
    plan_code = plan_id.split("-")[-1]
    return f"{plan_code}-{cover // 100000}L-{DEMO_TODAY.year}-{quote_id:04d}"


@router.get("/api/addons")
async def list_addons():
    # Public: the optional covers with their yearly price (rows of the addons table, PS 1.6).
    async with await connect() as conn:
        cur = await conn.execute("SELECT code, name, price FROM addons ORDER BY price DESC")
        return [{**row, "price": money(row["price"])} for row in await cur.fetchall()]


@router.post("/api/quotes/preview")
async def preview_quote(body: QuoteRequest):
    async with await connect() as conn:
        return breakdown_json(await price(conn, body))


@router.post("/api/quotes", status_code=201)
async def save_quote(body: QuoteRequest, user=Depends(get_current_user)):
    # The price is worked out again here by the engine: we never store a price the browser sent.
    async with await connect() as conn:   # one transaction: the INSERT and the ref UPDATE together
        breakdown = await price(conn, body)
        valid_till = DEMO_TODAY + timedelta(days=QUOTE_VALID_DAYS)   # SS-C5: valid 7 days

        # Every part of the breakdown is stored (SS-C4), so the price stays fixed for 7 days
        # even if the rating tables change. The ref needs the new id, so insert, then set it.
        cur = await conn.execute(
            "INSERT INTO quotes (quote_ref, customer_id, plan_id, sum_insured, member_ages,"
            " base_premium, family_factor, age_factor, plan_premium, discount, addon_codes,"
            " addons_total, taxes, total, valid_till)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
            " RETURNING id",
            (
                secrets.token_hex(12),   # unique placeholder (24 chars), replaced just below
                user["id"], breakdown["planId"], breakdown["sumInsured"], breakdown["memberAges"],
                breakdown["basePremium"], breakdown["familyFactor"], breakdown["ageFactor"],
                breakdown["planPremium"], breakdown["discount"],
                [line["code"] for line in breakdown["addons"]],
                breakdown["addonsTotal"], breakdown["taxes"], breakdown["total"], valid_till,
            ),
        )
        quote_id = (await cur.fetchone())["id"]
        ref = quote_ref(breakdown["planId"], breakdown["sumInsured"], quote_id)
        await conn.execute("UPDATE quotes SET quote_ref = %s WHERE id = %s", (ref, quote_id))

    return {
        "quoteId": quote_id,          # Abhishek's proposal page opens /proposal?quoteId=<this>
        "quoteRef": ref,
        "validTill": valid_till.isoformat(),
        **breakdown_json(breakdown),
    }
