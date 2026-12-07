"""Demo data for the AI-C agents (PS scenarios 21 and 22). Owner: Hemant.

Run after scripts/seed_demo.py (reset_db does this). Safe to repeat.
The PS gives only the claim's total (INR 1,25,000) and "INR 12,500 of it is consumables"; the other
bill lines are synthetic and listed in the README assumptions.

  CL-26-0388  Neha, Care Plus: appendicitis (not pre-existing). Bill 1,25,000 with 12,500 consumables
              -> the eligibility agent proposes INR 1,12,500 and sends it to the senior claims manager.
  CL-26-0389  Priya, Family Shield: knee replacement for a condition declared at purchase. Policy
              started 22 Oct 2025, admission 25 Nov 2026 = 399 days, but the wording says 36 months
              -> the eligibility agent proposes to REJECT, for a claims officer to decide.
"""
import asyncio

from backend.db import connect

DETAILS = {
    "CL-26-0388": ("Acute appendicitis", False, [
        ("Private room, 3 days", "ROOM", 45000),
        ("Surgeon and operation theatre", "PROCEDURE", 40000),
        ("Medicines", "MEDICINE", 18500),
        ("Blood tests and scans", "INVESTIGATION", 9000),
        ("Gloves, masks and disposable items", "CONSUMABLE", 12500),
    ]),
    "CL-26-0389": ("Knee replacement (declared knee condition)", True, [
        ("Knee implant and surgery", "PROCEDURE", 50000),
        ("Room, 4 days", "ROOM", 20000),
        ("Medicines", "MEDICINE", 12000),
        ("Disposable items", "CONSUMABLE", 8000),
    ]),
}


async def seed():
    async with await connect() as conn:
        for claim_no, (diagnosis, pre_existing, items) in DETAILS.items():
            cur = await conn.execute("SELECT id FROM claims WHERE claim_no = %s", (claim_no,))
            claim = await cur.fetchone()
            if claim is None:
                print("skipped", claim_no, "(run scripts.seed_demo first)")
                continue
            await conn.execute(
                "INSERT INTO claim_details (claim_id, diagnosis, pre_existing) VALUES (%s, %s, %s)"
                " ON CONFLICT (claim_id) DO NOTHING", (claim["id"], diagnosis, pre_existing))
            cur = await conn.execute("SELECT COUNT(*) AS n FROM claim_bill_items WHERE claim_id = %s", (claim["id"],))
            if (await cur.fetchone())["n"] == 0:
                for item, category, amount in items:
                    await conn.execute(
                        "INSERT INTO claim_bill_items (claim_id, item, category, amount) VALUES (%s, %s, %s, %s)",
                        (claim["id"], item, category, amount))
    print("agent demo data ready")


if __name__ == "__main__":
    asyncio.run(seed(), loop_factory=asyncio.SelectorEventLoop)
