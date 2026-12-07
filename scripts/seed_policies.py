"""Seed the two existing PS 3.12 policies (owner: Abhishek). Run after scripts/seed_users.py.

Safe to repeat: ON CONFLICT (policy_no) DO NOTHING skips a policy that already exists.
Both policies are on their SECOND policy year on DEMO_TODAY (26 Nov 2026):
  - Neha:  Care Plus, customer since 14 Jan 2025, current year to 13 Jan 2027
           -> renewal due in 49 days (scenario 11); her claim CL-26-0388 is on day 679.
  - Priya: Family Shield, started 22 Oct 2025 (before 1 Apr 2026) -> wording 2025.2
           (scenario 17); renewed once, current year to 21 Oct 2027.
Premiums are the rating engine's values (base x age factor, minus the 5% online discount):
  Neha  (alone, age 33 -> band 31-35):          10,600 x 1.10 = 11,660 - 583 = 11,077 both years
  Priya (alone, 35 at start -> band 31-35):     11,800 x 1.10 = 12,980 - 649 = 12,331 in year 1
        (36 at renewal -> band 36-40):          11,800 x 1.25 = 14,750 - 738 = 14,012 in year 2
"""
import asyncio
from datetime import date, timedelta

from backend.config import FREE_LOOK_DAYS
from backend.db import connect

# email, policy no, plan, wording, member name, dob, policy years (start, end, amount, paid on)
POLICIES = [
    ("neha.kulkarni@example.com", "POL-HF-25-001207", "OR-CP", "2025.1",
     "Neha Kulkarni", "1991-03-14", [
         ("2025-01-14", "2026-01-13", 11077, "2025-01-14"),
         ("2026-01-14", "2027-01-13", 11077, "2026-01-10"),
     ]),
    ("priya.nair@example.com", "POL-HF-25-003108", "BG-FS", "2025.2",
     "Priya Nair", "1990-01-15", [
         ("2025-10-22", "2026-10-21", 12331, "2025-10-22"),
         ("2026-10-22", "2027-10-21", 14012, "2026-10-18"),
     ]),
]


async def seed():
    async with await connect() as conn:
        for email, number, plan, wording, name, dob, years in POLICIES:
            cur = await conn.execute("SELECT id FROM users WHERE email = %s", (email,))
            owner = await cur.fetchone()
            if owner is None:
                print("skipped", number, "(demo user missing: run scripts.seed_users first)")
                continue

            start = date.fromisoformat(years[0][0])        # the very first day of cover
            end = date.fromisoformat(years[-1][1])         # end of the CURRENT policy year
            amount_now = years[-1][2]                      # premium of the current year
            # start_date never moves at renewal: waiting periods and the wording count from it.
            cur = await conn.execute(
                "INSERT INTO policies (policy_no, customer_id, plan_id, sum_insured, start_date,"
                " end_date, free_look_end, premium_paid, wording_version)"
                " VALUES (%s, %s, %s, 1000000, %s, %s, %s, %s, %s)"
                " ON CONFLICT (policy_no) DO NOTHING RETURNING id",
                (number, owner["id"], plan, start, end,
                 start + timedelta(days=FREE_LOOK_DAYS - 1), amount_now, wording),
            )
            policy = await cur.fetchone()
            if policy is None:
                continue   # already seeded earlier

            await conn.execute(
                "INSERT INTO policy_members (policy_id, name, dob, relationship)"
                " VALUES (%s, %s, %s, 'SELF')",
                (policy["id"], name, date.fromisoformat(dob)),
            )
            # One row per PAID year. payment_id is NULL: paid before our system existed.
            for number_of_year, (year_start, year_end, amount, paid_on) in enumerate(years, start=1):
                await conn.execute(
                    "INSERT INTO installments (policy_id, policy_year, year_start, year_end,"
                    " amount, paid_at) VALUES (%s, %s, %s, %s, %s, %s)",
                    (policy["id"], number_of_year, year_start, year_end, amount, paid_on),
                )
            print("seeded", number)


if __name__ == "__main__":
    asyncio.run(seed())
