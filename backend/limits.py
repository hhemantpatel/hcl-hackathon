"""Call limit for visitors on the two public AI routes (owner: Hemant).

Login is optional for AI-A and AI-B, so without a limit anyone could flood the model.
Rule: a visitor (no valid token) may make VISITOR_AI_CALLS calls per hour from one IP address.
The 31st call in the hour gets 429 "Too Many Requests". Logged-in users are not limited.

main.py attaches this check to the advisor and knowledge routers, so FastAPI runs it
before every route in those two files.
"""
import time

from fastapi import Depends, HTTPException, Request

from backend.config import VISITOR_AI_CALLS, VISITOR_AI_WINDOW_SECONDS
from backend.security import get_optional_user

# IP address -> times (in seconds) of that visitor's calls in the last hour.
# Kept in memory: simple and fast, but it empties when the server restarts, and each server
# process has its own copy. With several servers we would move this to Redis (design page 8).
recent_calls = {}


async def limit_visitor_ai_calls(request: Request, user=Depends(get_optional_user)):
    if user is not None:
        return  # logged in: no limit

    ip = request.client.host if request.client else "unknown"
    now = time.time()
    # Keep only the calls that are still inside the window (the last hour).
    calls = [t for t in recent_calls.get(ip, []) if now - t < VISITOR_AI_WINDOW_SECONDS]

    if len(calls) >= VISITOR_AI_CALLS:
        wait = int(VISITOR_AI_WINDOW_SECONDS - (now - calls[0])) + 1  # until the oldest call expires
        raise HTTPException(
            status_code=429,
            detail="Too many questions from this device. Please log in, or try again later.",
            headers={"Retry-After": str(wait)},  # standard header: seconds to wait
        )

    calls.append(now)
    recent_calls[ip] = calls
