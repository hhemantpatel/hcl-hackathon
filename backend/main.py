"""Entry point. Run from the repo root:  uvicorn backend.main:app --reload --port 8001"""
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.limits import limit_visitor_ai_calls
from backend.routers import (
    advisor,
    agents,
    auth,
    claims,
    knowledge,
    payments,
    plans,
    policies,
    proposals,
    quotes,
    staff,
)

app = FastAPI(title="SecureShield API")

# CORS: the browser blocks the React app on :5173 from calling our API on :8001
# unless the API says "this origin is allowed". Only our own frontend is allowed.
app.add_middleware(
    CORSMiddleware,
    # Both names of the same laptop: a browser opened on 127.0.0.1 would otherwise be refused.
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# One router per feature. Every router is already listed here,
# so nobody needs to edit this file when they add routes.
app.include_router(auth.router)       # Harshita
app.include_router(plans.router)      # Vaibhav
app.include_router(quotes.router)     # Vaibhav
app.include_router(proposals.router)  # Abhishek
app.include_router(payments.router)   # Abhishek
app.include_router(policies.router)   # Abhishek
app.include_router(claims.router)     # Harshita
app.include_router(staff.router)      # Hemant (staff roles, stretch)
app.include_router(agents.router)     # Hemant (AI-C agents, stretch)
# The two AI routers also get the visitor call limit (backend/limits.py):
# FastAPI runs limit_visitor_ai_calls before every route in them.
ai_limit = [Depends(limit_visitor_ai_calls)]
app.include_router(advisor.router, dependencies=ai_limit)    # Hemant (AI-A)
app.include_router(knowledge.router, dependencies=ai_limit)  # Hemant (AI-B)


@app.get("/health")
async def health():
    return {"status": "ok"}
