"""Demo rows from PS 3.12 that the journey and the claim tracker need (shared, merged by Hemant).

Run after scripts/seed_users.py and scripts/seed_policies.py (reset_db does this).
Safe to repeat: ON CONFLICT on the unique numbers skips rows that already exist.

  - Neha's saved quote FS-10L-2026-1125: Family Shield, INR 10 lakh, ages 35/33/6, critical
    illness + personal accident -> 21,417 - 1,071 + 2,950 = INR 23,296 (PS worked example).
    Abhishek's proposal page opens it with /proposal?quoteId=<id>.
  - Claim CL-26-0388 (Neha, Care Plus, cashless, Sunrise Care Hospital, INR 1,25,000):
    intimated 24 Nov, documents complete 25 Nov, now in the eligibility check;
    the discharge summary is due after discharge (PS scenario 12).
  - Claim CL-26-0389 (Priya, Family Shield, knee condition, admitted 25 Nov 2026).
    Hospital and estimate are not in the PS: synthetic values, listed in the README assumptions.
"""
import asyncio
from datetime import date, datetime

from backend.db import connect

QUOTE = {
    "ref": "FS-10L-2026-1125", "email": "neha.kulkarni@example.com", "plan": "BG-FS",
    "cover": 1000000, "ages": [35, 33, 6], "base": 11800, "family": "1.65", "age": "1.10",
    "plan_premium": 21417, "discount": 1071, "addons": ["CRITICAL_ILLNESS", "PERSONAL_ACCIDENT"],
    "addons_total": 2950, "taxes": 0, "total": 23296,
    "created": "2026-11-25", "valid_till": "2026-12-02",   # 7 days, still valid on 26 Nov
}

# claim no, policy no, hospital, admitted, mode, estimate, status, intimated on,
# documents (type, status, date)
CLAIMS = [
    ("CL-26-0388", "POL-HF-25-001207", "Sunrise Care Hospital, Pune", "2026-11-24", "CASHLESS",
     125000, "ELIGIBILITY_CHECK", "2026-11-24", [
         ("ID_CARD", "RECEIVED", "2026-11-24"),
         ("DOCTOR_ADVICE", "RECEIVED", "2026-11-24"),
         ("COST_ESTIMATE", "RECEIVED", "2026-11-25"),     # file complete on 25 Nov
         ("DISCHARGE_SUMMARY", "DUE", "2026-11-24"),      # follows after discharge
     ]),
    ("CL-26-0389", "POL-HF-25-003108", "Lakeview Hospital, Pune (synthetic)", "2026-11-25",
     "CASHLESS", 90000, "DOCUMENTS_COMPLETE", "2026-11-25", [
         ("ID_CARD", "RECEIVED", "2026-11-25"),
         ("DOCTOR_ADVICE", "RECEIVED", "2026-11-25"),
         ("COST_ESTIMATE", "RECEIVED", "2026-11-25"),
         ("DISCHARGE_SUMMARY", "DUE", "2026-11-25"),
     ]),
]


def at_noon(day):
    # A timestamp for a date (created_at / updated_at are TIMESTAMPTZ).
    return datetime.combine(date.fromisoformat(day), datetime.min.time()).replace(hour=12)


async def seed():
    async with await connect() as conn:   # one transaction: all demo rows, or none
        cur = await conn.execute("SELECT id FROM users WHERE email = %s", (QUOTE["email"],))
        neha = await cur.fetchone()
        if neha is None:
            print("skipped demo data (run scripts.seed_users first)")
            return

        await conn.execute(
            "INSERT INTO quotes (quote_ref, customer_id, plan_id, sum_insured, member_ages,"
            " base_premium, family_factor, age_factor, plan_premium, discount, addon_codes,"
            " addons_total, taxes, total, valid_till, created_at)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
            " ON CONFLICT (quote_ref) DO NOTHING",
            (QUOTE["ref"], neha["id"], QUOTE["plan"], QUOTE["cover"], QUOTE["ages"],
             QUOTE["base"], QUOTE["family"], QUOTE["age"], QUOTE["plan_premium"],
             QUOTE["discount"], QUOTE["addons"], QUOTE["addons_total"], QUOTE["taxes"],
             QUOTE["total"], QUOTE["valid_till"], at_noon(QUOTE["created"])),
        )

        for claim_no, policy_no, hospital, admitted, mode, estimate, status, intimated, docs in CLAIMS:
            # The claim is for the first insured member of that policy (both are individual).
            cur = await conn.execute(
                "SELECT p.id AS policy_id, MIN(m.id) AS member_id FROM policies p"
                " JOIN policy_members m ON m.policy_id = p.id WHERE p.policy_no = %s"
                " GROUP BY p.id",
                (policy_no,),
            )
            policy = await cur.fetchone()
            if policy is None:
                print("skipped", claim_no, "(policy", policy_no, "missing)")
                continue
            cur = await conn.execute(
                "INSERT INTO claims (claim_no, policy_id, member_id, hospital, admission_date, mode,"
                " estimate, status, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (claim_no) DO NOTHING RETURNING id",
                (claim_no, policy["policy_id"], policy["member_id"], hospital, admitted, mode,
                 estimate, status, at_noon(intimated)),
            )
            claim = await cur.fetchone()
            if claim is None:
                continue   # already seeded
            for doc_type, doc_status, day in docs:
                await conn.execute(
                    "INSERT INTO claim_documents (claim_id, doc_type, status, updated_at)"
                    " VALUES (%s, %s, %s, %s)",
                    (claim["id"], doc_type, doc_status, at_noon(day)),
                )
        print("demo quote and claims ready")


if __name__ == "__main__":
    asyncio.run(seed())
