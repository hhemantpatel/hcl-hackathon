"""Passwords, JWT tokens, and the "who is calling?" checks (owner: Harshita).

401 = "I don't know who you are" (no or bad token).
403 = "I know who you are, but you may not do this" (wrong role).
"""
import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash

from backend.db import connect

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me-use-a-long-random-key-in-real-life")
ALGORITHM = "HS256"
TOKEN_MINUTES = 30  # PS: sessions expire

# We store only a hash of the password (argon2, salt built in), never the password.
password_hash = PasswordHash.recommended()

# auto_error=False: a missing token does not fail here; each check below decides.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def hash_password(plain):
    return password_hash.hash(plain)


def verify_password(plain, hashed):
    return password_hash.verify(plain, hashed)


def create_access_token(user):
    payload = {
        "sub": str(user["id"]),  # "subject" = who the token is about (must be a string)
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


async def user_from_token(token):
    # Returns the user dict, or None if the token is missing, bad or expired.
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
    # Read the user from the DB every time: the DB role is the truth.
    async with await connect() as conn:
        cur = await conn.execute("SELECT id, email, role FROM users WHERE id = %s", (user_id,))
        return await cur.fetchone()


# Depends(get_current_user): the route NEEDS a logged-in user (save quote, pay, claims ...).
async def get_current_user(token: str = Depends(oauth2_scheme)):
    user = await user_from_token(token)
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Please log in again",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


# Depends(get_optional_user): the route works for visitors too (AI-A, AI-B).
# Returns the user if a valid token was sent, otherwise None.
async def get_optional_user(token: str = Depends(oauth2_scheme)):
    return await user_from_token(token)


# Depends(require_admin): admin-only routes (upload knowledge documents).
async def require_admin(user: dict = Depends(get_current_user)):
    if user["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Admin only")
    return user


# Insurer staff roles (PS 3.3). Each staff route checks the exact roles it allows with a plain
# "if user['role'] not in (...)" so the rule is visible right inside the route.
CLAIMS_STAFF = ("CLAIMS_OFFICER", "CLAIMS_MANAGER")

