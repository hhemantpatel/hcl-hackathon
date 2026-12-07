"""All settings in one place. Values come from .env, with safe defaults for local work.

PS 1.6: rates, limits and rules must live in configuration or seed data,
not be scattered as numbers across the code. So every fixed number is here.
"""
import os
from datetime import date
from decimal import Decimal

from dotenv import load_dotenv

load_dotenv()  # reads the .env file in the folder we start from (the repo root)

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://secureshield:secure123@localhost:5432/secureshield"
)

# The PS numbers assume "today" is 26 Nov 2026 (policy 26 Nov 2026 to 25 Nov 2027,
# renewal due in 49 days). Every date rule uses DEMO_TODAY, never date.today().
DEMO_TODAY = date.fromisoformat(os.getenv("DEMO_TODAY", "2026-11-26"))

# Money rules (PS 3.12). Decimal, never float: floats cannot store money exactly.
ONLINE_DISCOUNT = Decimal("0.05")   # 5% of the plan premium
TAX_RATE = Decimal(os.getenv("TAX_RATE", "0"))  # 0% in the demo data
QUOTE_VALID_DAYS = 7
FREE_LOOK_DAYS = 30

# AI settings (PS 3.9 confidence guide; we tune them on our golden set)
TOP_K = 4                 # how many document chunks AI-B reads
HIGH_CONFIDENCE = 0.80    # best similarity at or above this = HIGH
MIN_SIMILARITY = 0.65     # below this = "not found", no LLM call
AI_TIMEOUT_SECONDS = 15   # never let the demo hang on a slow model

# Visitors (not logged in) may use AI-A and AI-B, so we cap their calls per IP address:
# one person cannot flood the model. Logged-in users are not capped (their calls carry their id).
VISITOR_AI_CALLS = int(os.getenv("VISITOR_AI_CALLS", "30"))   # calls allowed ...
VISITOR_AI_WINDOW_SECONDS = 3600                                # ... per hour

# AI-C agents (PS 3.9, guardrail G3): hard limits so an agent can never run away.
AGENT_MAX_STEPS = 6            # tool calls per run (G3)
AGENT_TIMEOUT_SECONDS = 20     # a whole run must finish within this time (G3)
RENEWAL_REMINDER_DAYS = 30     # the renewal agent reminds policies that expire within 30 days
