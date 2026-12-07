"""Premium engine (owner: Vaibhav). The ONLY place a premium is calculated (PS 3.12, SS-C1..C3).

Callers: routers/plans.py, routers/quotes.py (Vaibhav), proposals/payments (Abhishek),
AI-A advisor (Hemant). Everyone calls:

    breakdown = await quote_breakdown(conn, plan_id, ages, cover, addons)

Formula (PS 3.12):
    plan premium = base(plan, cover) x family factor x age factor of the eldest, rounded half up
    total        = plan premium - online discount + add-ons + taxes

Every rate comes from the seed tables (rating_base, rating_factors, addons) or config.py,
never from numbers in this file (PS 1.6). Money is Decimal, never float.

Returned dict (camelCase, same as the API JSON; money is Decimal in whole rupees):
    planId, planName, insurer, sumInsured, memberAges, familyType ("2A1C"), ageBand ("31-35"),
    basePremium, familyFactor, ageFactor, planPremium, discountRate, discount,
    addons [{code, name, price}], addonsTotal, taxRate, taxes, total, monthlyEquivalent

Errors:
    InvalidMembersError - ages missing, not whole years, or no adult (-> 422; subclass of NotRatedError)
    NotRatedError       - family type or eldest age band not in the rating table, e.g. eldest 55 (-> 422)
    NotOfferedError     - plan not sold at this cover, e.g. Premier Health at 5 lakh (-> 422)
    UnknownPlanError    - no such plan (-> 404)
    UnknownAddonError   - no such add-on code (-> 422)
"""
from decimal import ROUND_HALF_UP, Decimal

from backend.config import ONLINE_DISCOUNT, TAX_RATE

RUPEE = Decimal("1")
ADULT_AGE = 18       # 18+ counts as an adult for the family type (PS 3.12)
MAX_AGE = 120        # sanity limit for input; the rating table decides what is rated
MAX_MEMBERS = 6


class NotRatedError(ValueError):
    """The members cannot be priced from the rating table."""


class InvalidMembersError(NotRatedError):
    """The member list itself is not valid input (a NotRatedError, so callers that only
    catch NotRatedError, like the AI-A advisor, still handle it)."""


class NotOfferedError(ValueError):
    """The plan is not offered at this cover amount."""


class UnknownPlanError(LookupError):
    """No plan with this id."""


class UnknownAddonError(ValueError):
    """No add-on with this code."""


def round_rupee(amount):
    # Half up, to the whole rupee: 29,947.50 -> 29,948 (PS 3.12 worked example).
    # Python's round() would give 29,948 here but rounds 0.5 to EVEN in other cases (banker's rounding).
    return Decimal(amount).quantize(RUPEE, rounding=ROUND_HALF_UP)


def family_type(ages):
    """[35, 33, 6] -> "2A1C" (2 adults, 1 child). Also validates the ages."""
    if not ages:
        raise InvalidMembersError("Add at least one member")
    if len(ages) > MAX_MEMBERS:
        raise InvalidMembersError(f"At most {MAX_MEMBERS} members can be insured on one plan")
    for age in ages:
        if not isinstance(age, int) or isinstance(age, bool) or not 0 <= age <= MAX_AGE:
            raise InvalidMembersError("Each age must be a whole number of years between 0 and 120")
    adults = sum(1 for age in ages if age >= ADULT_AGE)
    if adults == 0:
        raise InvalidMembersError("At least one member must be 18 or older")
    return f"{adults}A{len(ages) - adults}C"


def plan_premium(base, family_factor, age_factor):
    """The one formula (SS-C1). plans.py uses it for every card, quote_breakdown for the breakdown."""
    return round_rupee(Decimal(base) * Decimal(family_factor) * Decimal(age_factor))


# The same formula as SQL, so the plan search can filter (maxPremium) and sort by premium inside
# ONE query. PostgreSQL NUMERIC is exact like Decimal, and ROUND(numeric) rounds halves away
# from zero, which is half up for positive money. tests/test_plans.py checks that this and
# plan_premium() give the same value for every plan and cover (SS-C3).
# Needs the query parameters %(family_factor)s and %(age_factor)s.
PREMIUM_SQL = "ROUND(rb.base_premium * %(family_factor)s * %(age_factor)s, 0)"


async def rating_factors(conn, ages):
    """Family and age factors for these members. The same for every plan, so look them up once.

    Returns {"familyType", "familyFactor", "ageBand", "ageFactor"}.
    """
    family_key = family_type(ages)
    cur = await conn.execute(
        "SELECT value FROM rating_factors WHERE factor_type = 'FAMILY' AND key = %s", (family_key,)
    )
    family_row = await cur.fetchone()
    if family_row is None:
        # The PS rating table has four family types: 1 or 2 adults with no children, and
        # 2 adults with 1 or 2 children (PS SS-B1: "self, spouse, up to two children").
        adults, children = family_key.rstrip("C").split("A")
        raise NotRatedError(
            f"Not rated online: {adults} adult(s) and {children} child(ren). We price self, "
            "self + spouse, or self + spouse + up to two children. Please call us for this family."
        )

    eldest = max(ages)
    # Age-band keys look like '31-35'; the band is the row whose range contains the eldest age.
    cur = await conn.execute(
        "SELECT key, value FROM rating_factors WHERE factor_type = 'AGE'"
        " AND %s BETWEEN split_part(key, '-', 1)::int AND split_part(key, '-', 2)::int",
        (eldest,),
    )
    age_row = await cur.fetchone()
    if age_row is None:
        raise NotRatedError(
            f"Not rated: the eldest member's age ({eldest}) is outside the rating table"
        )

    return {
        "familyType": family_key,
        "familyFactor": family_row["value"],
        "ageBand": age_row["key"],
        "ageFactor": age_row["value"],
    }


async def addon_lines(conn, codes):
    """["OPD", "OPD", "CRITICAL_ILLNESS"] -> [{code, name, price}, ...] (duplicates ignored)."""
    unique_codes = list(dict.fromkeys(codes))  # keeps the order, drops repeats
    if not unique_codes:
        return []
    cur = await conn.execute(
        "SELECT code, name, price FROM addons WHERE code = ANY(%s)", (unique_codes,)
    )
    by_code = {row["code"]: row for row in await cur.fetchall()}
    missing = [code for code in unique_codes if code not in by_code]
    if missing:
        raise UnknownAddonError(f"Unknown add-on: {', '.join(missing)}")
    return [
        {"code": code, "name": by_code[code]["name"], "price": by_code[code]["price"]}
        for code in unique_codes
    ]


async def quote_breakdown(conn, plan_id, ages, cover, addons=()):
    """Full price breakdown for one plan.

    conn   - open async DB connection
    ages   - list of member ages in whole years, e.g. [35, 33, 6]
    cover  - sum insured in rupees, e.g. 1000000 (10 lakh)
    addons - add-on codes, e.g. ["CRITICAL_ILLNESS", "PERSONAL_ACCIDENT"]
    """
    ages = list(ages)
    cover = int(cover)

    cur = await conn.execute(
        "SELECT p.name, p.insurer, rb.base_premium FROM plans p"
        " LEFT JOIN rating_base rb ON rb.plan_id = p.id AND rb.sum_insured = %s"
        " WHERE p.id = %s",
        (cover, plan_id),
    )
    plan = await cur.fetchone()
    if plan is None:
        raise UnknownPlanError(f"No plan with id {plan_id}")
    if plan["base_premium"] is None:
        raise NotOfferedError(f"{plan['name']} is not offered at a cover of INR {cover / 100000:g} lakh")

    factors = await rating_factors(conn, ages)
    premium = plan_premium(plan["base_premium"], factors["familyFactor"], factors["ageFactor"])
    discount = round_rupee(premium * ONLINE_DISCOUNT)

    chosen = await addon_lines(conn, addons)
    addons_total = sum((line["price"] for line in chosen), Decimal("0"))

    taxable = premium - discount + addons_total
    taxes = round_rupee(taxable * TAX_RATE)
    total = round_rupee(taxable + taxes)

    return {
        "planId": plan_id,
        "planName": plan["name"],
        "insurer": plan["insurer"],
        "sumInsured": cover,
        "memberAges": ages,
        "familyType": factors["familyType"],
        "ageBand": factors["ageBand"],
        "basePremium": plan["base_premium"],
        "familyFactor": factors["familyFactor"],
        "ageFactor": factors["ageFactor"],
        "planPremium": premium,
        "discountRate": ONLINE_DISCOUNT,
        "discount": discount,
        "addons": chosen,
        "addonsTotal": addons_total,
        "taxRate": TAX_RATE,
        "taxes": taxes,
        "total": total,
        "monthlyEquivalent": round_rupee(total / 12),
    }


def money(value):
    """Decimal -> int for JSON when it is whole rupees (21417), else float (rare)."""
    value = Decimal(value)
    return int(value) if value == value.to_integral_value() else float(value)


def breakdown_json(breakdown):
    """The breakdown as JSON-ready numbers: money as int rupees, factors and rates as float."""
    result = dict(breakdown)
    for key in ("basePremium", "planPremium", "discount", "addonsTotal", "taxes", "total",
                "monthlyEquivalent"):
        result[key] = money(result[key])
    for key in ("familyFactor", "ageFactor", "discountRate", "taxRate"):
        result[key] = float(result[key])
    result["addons"] = [{**line, "price": money(line["price"])} for line in result["addons"]]
    return result
