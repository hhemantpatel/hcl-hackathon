"""Entry point. Run from the repo root:  uvicorn backend.main:app --reload --port 8001"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routers import (
    advisor,
    auth,
    claims,
    knowledge,
    payments,
    plans,
    policies,
    proposals,
    quotes,
)

app = FastAPI(title="SecureShield API")

# CORS: the browser blocks the React app on :5173 from calling our API on :8001
# unless the API says "this origin is allowed". Only our own frontend is allowed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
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
app.include_router(advisor.router)    # Hemant (AI-A)
app.include_router(knowledge.router)  # Hemant (AI-B)


@app.get("/health")
async def health():
    return {"status": "ok"}
