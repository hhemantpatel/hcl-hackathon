from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import ai, auth, claims, plans, policies, rating

app = FastAPI(title="SecureShield FastAPI", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "UP"}

app.include_router(auth.router, prefix="/api")
app.include_router(claims.router, prefix="/api")
app.include_router(plans.router, prefix="/api")
app.include_router(policies.router, prefix="/api")
app.include_router(rating.router, prefix="/api")
app.include_router(ai.router, prefix="/api")
