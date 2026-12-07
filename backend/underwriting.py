"""Deterministic rules for the fictional health products in PS 3.12."""

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

ADULT_RANGE = (18, 65)
MIN_CHILD_DAYS = 91
MAX_CHILD_YEARS = 25
MEDICAL_TEST_COVER = 2_000_000
LOOKBACK_YEARS = 5
SERIOUS = ("cancer", "heart disease", "kidney disease", "hiv")


def anniversary(day: date, years: int) -> date:
    year = day.year + years
    return date(year, day.month, min(day.day, monthrange(year, day.month)[1]))


def age_on(dob: date, day: date) -> int:
    years = day.year - dob.year
    return years - int(anniversary(dob, years) > day)


class Member(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=200)
    dob: date
    relationship: Literal["SELF", "SPOUSE", "CHILD"]
    condition: str | None = Field(None, max_length=200)
    conditionSince: date | None = None

    @model_validator(mode="after")
    def declaration_complete(self):
        if bool(self.condition) != bool(self.conditionSince):
            raise ValueError("Enter both the condition and the date it began")
        return self


def assess(members: list[Member], cover: int, today: date) -> tuple[str, str]:
    referral = []
    for member in members:
        if member.dob > today or (
            member.conditionSince and not member.dob <= member.conditionSince <= today
        ):
            raise ValueError("Check birth and condition onset dates")
        years = age_on(member.dob, today)
        if member.relationship == "CHILD":
            if (today - member.dob).days < MIN_CHILD_DAYS or years > MAX_CHILD_YEARS:
                return "DECLINED", "Child outside the 91-day to 25-year entry range."
        elif not ADULT_RANGE[0] <= years <= ADULT_RANGE[1]:
            return "DECLINED", "Adult outside the 18–65 entry range."
        recent = member.conditionSince and member.conditionSince >= anniversary(
            today, -LOOKBACK_YEARS
        )
        if recent and any(term in member.condition.casefold() for term in SERIOUS):
            referral.append("Recent serious condition requires underwriting review.")
    if cover > MEDICAL_TEST_COVER:
        referral.append("Cover above ₹20 lakh requires medical tests.")
    if referral:
        return "REFERRED", " ".join(dict.fromkeys(referral))
    return "ACCEPTED", "Standard waiting period applies. No additional premium."


def period(start: date, free_days: int):
    return anniversary(start, 1) - timedelta(days=1), start + timedelta(
        days=free_days - 1
    )


def refund(paid: Decimal, start: date, end: date, today: date) -> Decimal:
    days = (end - start).days + 1
    used = max(0, min(days, (today - start).days + 1))
    return (paid * (days - used) / days).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
