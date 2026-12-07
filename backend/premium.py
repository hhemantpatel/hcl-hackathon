"""Premium engine (owner: Vaibhav). The ONLY place a premium is calculated (PS 3.12, SS-C1..C3).

Callers: routers/plans.py, routers/quotes.py (Vaibhav), proposals/payments (Abhishek),
AI-A advisor (Hemant). Everyone calls:

    breakdown = await quote_breakdown(conn, plan_id, ages, cover, addons)

STUB VERSION: returns the PS 3.12 worked-example numbers so nobody is blocked.
The function signature and the returned keys will NOT change when the real engine
(reading rating_base / rating_factors / addons from the DB) replaces this stub.

Returned dict (camelCase, same as the API JSON; money is Decimal, whole rupees):
    planId, sumInsured, memberAges, familyType ("2A1C"), ageBand ("31-35"),
    basePremium, familyFactor, ageFactor, planPremium, discount,
    addons [{code, name, price}], addonsTotal, taxes, total, monthlyEquivalent

Errors (routers turn them into 422):
    NotRatedError  - age band or family type not in the rating table (e.g. eldest 55)
    NotOfferedError - plan not sold at this cover (e.g. Premier Health at 5 lakh)
"""
from decimal import ROUND_HALF_UP, Decimal

from backend.config import ONLINE_DISCOUNT, TAX_RATE

RUPEE = Decimal("1")


class NotRatedError(ValueError):
    """The members cannot be priced from the rating table."""


class NotOfferedError(ValueError):
    """The plan is not offered at this cover amount."""


def round_rupee(amount):
    # Half up, to the whole rupee: 29,947.50 -> 29,948 (PS 3.12 worked example).
    return Decimal(amount).quantize(RUPEE, rounding=ROUND_HALF_UP)


# ---- STUB DATA: PS 3.12 numbers for Neha's family (2 adults + 1 child, eldest 31-35) ----
# Removed when the real engine reads rating_base / rating_factors / addons from the DB.
_STUB_BASE = {
    ("OR-CB", 500000): Decimal("5600"), ("OR-CB", 1000000): Decimal("8200"),
    ("OR-CB", 2000000): Decimal("11400"),
    ("OR-CP", 500000): Decimal("7400"), ("OR-CP", 1000000): Decimal("10600"),
    ("OR-CP", 2000000): Decimal("14800"),
    ("BG-FS", 500000): Decimal("8300"), ("BG-FS", 1000000): Decimal("11800"),
    ("BG-FS", 2000000): Decimal("16500"),
    ("HL-PH", 1000000): Decimal("15400"), ("HL-PH", 2000000): Decimal("21600"),
}
_STUB_FAMILY_FACTOR = Decimal("1.65")  # 2A1C
_STUB_AGE_FACTOR = Decimal("1.10")     # 31-35
_STUB_ADDONS = {
    "CRITICAL_ILLNESS": ("Critical illness cover", Decimal("2300")),
    "PERSONAL_ACCIDENT": ("Personal accident cover", Decimal("650")),
    "OPD": ("Outpatient (OPD) cover", Decimal("1400")),
}


async def quote_breakdown(conn, plan_id, ages, cover, addons=()):
    """Full price breakdown for one plan.

    conn   - open async DB connection (unused by the stub; the real engine reads rates with it)
    ages   - list of member ages in whole years, e.g. [34, 32, 6]
    cover  - sum insured in rupees, e.g. 1000000 (10 lakh)
    addons - add-on codes, e.g. ["CRITICAL_ILLNESS", "PERSONAL_ACCIDENT"]
    """
    if not ages:
        raise NotRatedError("At least one member is needed")
    if max(ages) > 50:
        raise NotRatedError("Not rated: the eldest member's age is outside the rating table")

    base = _STUB_BASE.get((plan_id, int(cover)))
    if base is None:
        raise NotOfferedError(f"{plan_id} is not offered at a cover of {cover}")

    plan_premium = round_rupee(base * _STUB_FAMILY_FACTOR * _STUB_AGE_FACTOR)
    discount = round_rupee(plan_premium * ONLINE_DISCOUNT)

    chosen = []
    for code in addons:
        if code not in _STUB_ADDONS:
            raise ValueError(f"Unknown add-on: {code}")
        name, price = _STUB_ADDONS[code]
        chosen.append({"code": code, "name": name, "price": price})
    addons_total = sum((a["price"] for a in chosen), Decimal("0"))

    taxable = plan_premium - discount + addons_total
    taxes = round_rupee(taxable * TAX_RATE)
    total = taxable + taxes

    return {
        "planId": plan_id,
        "sumInsured": int(cover),
        "memberAges": list(ages),
        "familyType": "2A1C",
        "ageBand": "31-35",
        "basePremium": base,
        "familyFactor": _STUB_FAMILY_FACTOR,
        "ageFactor": _STUB_AGE_FACTOR,
        "planPremium": plan_premium,
        "discount": discount,
        "addons": chosen,
        "addonsTotal": addons_total,
        "taxes": taxes,
        "total": total,
        "monthlyEquivalent": round_rupee(total / 12),
    }
