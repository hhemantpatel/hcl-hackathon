"""idempotent sandbox payment, issues the policy (owner: Abhishek)."""
from fastapi import APIRouter

router = APIRouter(tags=["payments"])
