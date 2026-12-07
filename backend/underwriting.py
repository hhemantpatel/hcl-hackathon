"""Underwriting rules and policy dates (owner: Abhishek). PS 3.12, SS-D2, SS-F3.

Plain rules in code, no AI: the same answers always give the same decision, and every
decision comes with a reason we can show the customer.
"""
from calendar import monthrange
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, Field

ADULT_MIN_AGE = 18
ADULT_MAX_AGE = 65
CHILD_MIN_DAYS = 91           # a baby can be covered from 91 days old
CHILD_MAX_AGE = 25
MEDICAL_TEST_COVER = 2000000  # cover above INR 20 lakh needs medical tests -> REFERRED
LOOKBACK_YEARS = 5            # serious conditions in the last 5 years -> REFERRED
# PS: cancer, heart disease, kidney disease or HIV. The form is free text, so we match word
# stems ("heart attack", "cardiac", "renal failure" also count). A false match only sends the
# proposal to a person (REFERRED); a missed one would wrongly auto-accept, which is worse.
SERIOUS = ["cancer", "tumour", "tumor", "carcinoma", "heart", "cardiac", "coronary",
           "kidney", "renal", "hiv", "aids"]
RELATIONSHIPS = ["SELF", "SPOUSE", "CHILD"]


class Member(BaseModel):
    # One insured person in the proposal form (request body only).
    name: str = Field(min_length=1, max_length=200)
    dob: date
    relationship: str             # SELF, SPOUSE or CHILD (checked in assess)
    condition: str | None = Field(default=None, max_length=200)
    conditionSince: date | None = None


def anniversary(day, years):
    # Same day N years later. 29 Feb in a non-leap year becomes 28 Feb.
    year = day.year + years
    last_day = monthrange(year, day.month)[1]
    return date(year, day.month, min(day.day, last_day))


def age_on(dob, day):
    # Age in whole years on a given day (birthday not reached yet = one year less).
    years = day.year - dob.year
    if anniversary(dob, years) > day:
        years = years - 1
    return years


def assess(members, cover, today):
    """Return (status, reason): ACCEPTED, REFERRED or DECLINED.

    Raises ValueError for a form that cannot be judged (the route turns it into 422).
    """
    reasons = []
    for member in members:
        # 1. The form must make sense before we judge it.
        if member.relationship not in RELATIONSHIPS:
            raise ValueError("Relationship must be SELF, SPOUSE or CHILD")
        if bool(member.condition) != bool(member.conditionSince):
            raise ValueError("Enter both the condition and the date it began")
        if member.dob > today:
            raise ValueError("Check birth and condition onset dates")
        if member.conditionSince and not member.dob <= member.conditionSince <= today:
            raise ValueError("Check birth and condition onset dates")

        # 2. Entry ages: outside them we cannot insure at all -> DECLINED at once.
        age = age_on(member.dob, today)
        if member.relationship == "CHILD":
            if (today - member.dob).days < CHILD_MIN_DAYS or age > CHILD_MAX_AGE:
                return "DECLINED", "Child outside the 91-day to 25-year entry range."
        elif age < ADULT_MIN_AGE or age > ADULT_MAX_AGE:
            return "DECLINED", "Adult outside the 18–65 entry range."

        # 3. A serious condition in the last 5 years -> a person must review it.
        if member.conditionSince and member.conditionSince >= anniversary(today, -LOOKBACK_YEARS):
            condition = member.condition.lower()
            if any(word in condition for word in SERIOUS):
                reason = "Recent serious condition requires underwriting review."
                if reason not in reasons:
                    reasons.append(reason)

    # 4. Very high cover needs medical tests.
    if cover > MEDICAL_TEST_COVER:
        reasons.append("Cover above ₹20 lakh requires medical tests.")

    if reasons:
        return "REFERRED", " ".join(reasons)
    return "ACCEPTED", "Standard waiting period applies. No additional premium."


def period(start, free_look_days):
    # A policy year ends the day before the same date next year (26 Nov -> 25 Nov).
    # Free-look counts the start day as day 1 (30 days: 26 Nov -> 25 Dec).
    end = anniversary(start, 1) - timedelta(days=1)
    free_look_end = start + timedelta(days=free_look_days - 1)
    return end, free_look_end


def refund(paid, start, end, today):
    # Free-look refund: the premium for the days NOT used (start day counts as used).
    days_in_year = (end - start).days + 1
    days_used = (today - start).days + 1
    days_used = max(0, min(days_in_year, days_used))
    amount = paid * (days_in_year - days_used) / days_in_year
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
