"""Demo accounts from PS 3.12 (owner: Hemant, integration). Run by scripts/reset_db.py
BEFORE scripts/seed_policies.py, because a policy needs its customer to exist.

Users are added from Python, not seed.sql: the password hash (argon2) and the
PAN encryption are made by our own code (backend/security.py, backend/pan.py).
"""
import asyncio

from backend.db import connect
from backend.pan import encrypt_pan, mask_pan
from backend.security import hash_password

# The PS gives every demo account the password Demo@1234 (public test data); we still store
# only its hash. Mobile numbers, PANs, Priya's PIN and date of birth are invented (synthetic).
DEMO_PASSWORD = "Demo@1234"
DEMO_USERS = [
    # email, mobile, role, profile = (full name, date of birth, PIN code, PAN) or None
    ("neha.kulkarni@example.com", "9876543210", "CUSTOMER",
     ("Neha Kulkarni", "1991-03-14", "411013", "ABCDE1234F")),
    ("priya.nair@example.com", "9876543211", "CUSTOMER",
     ("Priya Nair", "1990-01-15", "411001", "PQRSN5678T")),
    ("admin@secureshield.example", "9876543212", "ADMIN", None),
    # Insurer staff (PS 3.3). Staff have no customer profile and can only be made here.
    ("underwriter@secureshield.example", "9876543213", "UNDERWRITER", None),
    ("claims.officer@secureshield.example", "9876543214", "CLAIMS_OFFICER", None),
    ("claims.manager@secureshield.example", "9876543215", "CLAIMS_MANAGER", None),
]


async def seed():
    async with await connect() as conn:  # one transaction: all users or none
        for email, mobile, role, profile in DEMO_USERS:
            cur = await conn.execute(
                "INSERT INTO users (email, mobile, password_hash, role) VALUES (%s, %s, %s, %s)"
                " ON CONFLICT (email) DO NOTHING RETURNING id",
                (email, mobile, hash_password(DEMO_PASSWORD), role),
            )
            row = await cur.fetchone()
            if row is None or profile is None:
                continue  # already there (safe to run twice), or staff (no customer profile)
            name, dob, pin, pan = profile
            await conn.execute(
                "INSERT INTO customer_profiles (user_id, full_name, dob, pin_code, pan_encrypted,"
                " pan_masked, kyc_status, mobile_verified, consent_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, 'VERIFIED', TRUE, now())",
                (row["id"], name, dob, pin, encrypt_pan(pan), mask_pan(pan)),
            )
    print("demo users ready")


if __name__ == "__main__":
    asyncio.run(seed())
