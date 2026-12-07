"""Quote preview and saved quotes (owner: Vaibhav). PS 3.5 module C, SS-C1..C5.

POST /api/quotes/preview is public: the full breakdown before any login (PS 3.4).
The browser never calculates a price; every change on the breakdown page calls this again.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.db import connect
from backend.premium import (
    NotOfferedError,
    NotRatedError,
    UnknownAddonError,
    UnknownPlanError,
    breakdown_json,
    quote_breakdown,
)

router = APIRouter(tags=["quotes"])


class QuoteRequest(BaseModel):
    planId: str = Field(min_length=1, max_length=10)
    members: list[int] = Field(min_length=1, max_length=6, description="ages, e.g. [35, 33, 6]")
    cover: int = Field(gt=0, description="sum insured in rupees, e.g. 1000000")
    addons: list[str] = Field(default=[], max_length=10, description="add-on codes")


async def price(body):
    # Engine errors -> HTTP errors with the engine's own readable message.
    async with await connect() as conn:
        try:
            return await quote_breakdown(conn, body.planId, body.members, body.cover, body.addons)
        except UnknownPlanError as err:
            raise HTTPException(404, str(err))
        except (NotRatedError, NotOfferedError, UnknownAddonError) as err:
            raise HTTPException(422, str(err))


@router.post("/api/quotes/preview")
async def preview_quote(body: QuoteRequest):
    return breakdown_json(await price(body))
