"""Run after the team's synthetic customer seed. Safe to repeat."""

import asyncio
from datetime import date, timedelta
from backend.db import connect
from backend.config import FREE_LOOK_DAYS


async def seed():
    async with await connect() as conn:
        for email, number, plan, start, end, version, name, dob in [
            (
                "neha.kulkarni@example.com",
                "POL-HF-25-001207",
                "OR-CP",
                "2026-01-14",
                "2027-01-13",
                "2025.1",
                "Neha Kulkarni",
                "1991-03-14",
            ),
            (
                "priya.nair@example.com",
                "POL-HF-25-003108",
                "BG-FS",
                "2025-10-22",
                "2026-10-21",
                "2025.2",
                "Priya Nair",
                "1990-01-15",
            ),
        ]:
            owner = await (
                await conn.execute("SELECT id FROM users WHERE email=%s", (email,))
            ).fetchone()
            if not owner:
                continue
            # The old-policy paid amounts and Priya's DOB are synthetic fixture values.
            p = await (
                await conn.execute(
                    """INSERT INTO policies(policy_no,customer_id,plan_id,sum_insured,
                start_date,end_date,free_look_end,premium_paid,wording_version)
                VALUES (%s,%s,%s,1000000,%s,%s,%s,%s,%s) ON CONFLICT(policy_no) DO NOTHING RETURNING id""",
                    (
                        number,
                        owner["id"],
                        plan,
                        date.fromisoformat(start),
                        date.fromisoformat(end),
                        date.fromisoformat(start) + timedelta(days=FREE_LOOK_DAYS - 1),
                        10600 if plan == "OR-CP" else 11800,
                        version,
                    ),
                )
            ).fetchone()
            if p:
                await conn.execute(
                    "INSERT INTO policy_members(policy_id,name,dob,relationship) VALUES (%s,%s,%s,'SELF')",
                    (p["id"], name, date.fromisoformat(dob)),
                )


if __name__ == "__main__":
    asyncio.run(seed())
