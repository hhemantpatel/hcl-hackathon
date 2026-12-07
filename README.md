# SecureShield: health-insurance marketplace with careful AI

HCLTech AI Commerce hackathon, **Use Case 2 (SecureShield)**. Customers compare health plans, see
exactly how the premium is built, buy online with KYC, and manage policies and claims. Two AI
features: **AI-A plan advisor** (a sentence -> a ranked shortlist; premiums from the rating engine,
never from the model) and **AI-B knowledge assistant** (answers only from approved, versioned
documents, with sources).

**Stack:** React + TypeScript (Vite), Python 3 + FastAPI, PostgreSQL 16+ with pgvector, local
models through Ollama. The PS suggests Java; the organisers allowed any stack on the day.

## Prerequisites
Python 3.12+, Node 20+, PostgreSQL 16+ with the pgvector extension (or `docker compose up -d` for a
ready pgvector database), Ollama with two models:
```bash
ollama pull llama3.2 && ollama pull nomic-embed-text
```
No API key is needed. Without Ollama, set `LLM_PROVIDER=fake` in `.env` (the AI features then use a
test stand-in; everything else works).

## Build, seed and run (from this folder)
```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # set SECRET_KEY and PAN_KEY to long random strings
# once, as the postgres superuser:
#   CREATE ROLE secureshield LOGIN PASSWORD 'secure123';
#   CREATE DATABASE secureshield OWNER secureshield;
#   \c secureshield
#   CREATE EXTENSION IF NOT EXISTS vector;
.venv/bin/python -m scripts.reset_db       # tables + plans + demo users + policies + AI-B documents
.venv/bin/uvicorn backend.main:app --reload --port 8001
cd frontend && npm install && npm run dev  # open http://localhost:5173
```
API docs (Swagger): http://localhost:8001/docs. `reset_db` deletes all data first: run it before a demo.

## Demo accounts (password `Demo@1234` for all, PS 3.12)
| Login | Role | Notes |
|---|---|---|
| neha.kulkarni@example.com | Customer | Main demo user, Pune 411013. Holds Care Plus POL-HF-25-001207 (wording 2025.1) |
| priya.nair@example.com | Customer | Holds Family Shield POL-HF-25-003108, started 22 Oct 2025, so wording 2025.2 applies |
| admin@secureshield.example | Admin | Sees staff-only documents in AI-B |

Sandbox payment: a UPI id ending `@okbank` succeeds, `@fail` is rejected.

## Feature -> file map
| Feature (PS) | Backend | Frontend | Owner |
|---|---|---|---|
| Register, login, KYC, PAN mask (A1-A4) | `backend/routers/auth.py`, `security.py`, `pan.py` | `pages/Register.tsx`, `pages/Login.tsx` | Harshita |
| Plans, compare (B1-B3) | `backend/routers/plans.py` | `pages/Plans.tsx`, `pages/Compare.tsx` | Vaibhav |
| Quote + premium breakdown (C1-C3) | `backend/routers/quotes.py`, `backend/premium.py` | `pages/Breakdown.tsx` | Vaibhav |
| Proposal + underwriting (D1-D3) | `backend/routers/proposals.py` (`/api/proposals`), `backend/underwriting.py` | `pages/Proposal.tsx`, `pages/UwResult.tsx` | Abhishek |
| Payment (idempotent) + policy issue (E1-E3) | `backend/routers/payments.py` (`/api/payments`) | `pages/Pay.tsx` | Abhishek |
| My policies, free-look cancel (F1-F2) | `backend/routers/policies.py` (`/api/policies`) | `pages/MyPolicies.tsx` | Abhishek |
| Claims + tracker (G1) | `backend/routers/claims.py` | `pages/ClaimNew.tsx`, `pages/ClaimTracker.tsx` | Harshita |
| AI-A plan advisor (H1-H7) | `backend/routers/advisor.py` (`POST /api/ai/advisor`) | `pages/Advisor.tsx` | Hemant |
| AI-B knowledge assistant (I1-I7) | `backend/routers/knowledge.py` (`POST /api/ai/knowledge/ask`), `scripts/ingest.py`, `docs/kb/` | `pages/Ask.tsx` | Hemant |
| Model access (one place) | `backend/llm.py` | | Hemant |
| Visitor call limit on AI routes | `backend/limits.py` | | Hemant |
| Settings, rules as numbers | `backend/config.py`, `.env` | `frontend/src/config.ts` | all |

## Folder map
| Folder | What |
|---|---|
| `backend/` | FastAPI app: `main.py`, `db.py`, `config.py`, `security.py`, `pan.py`, `llm.py`, `premium.py`, `underwriting.py`, `limits.py`; one router per feature in `routers/` |
| `database/` | `schema.sql` (tables, constraints), `vector.sql` (AI-B tables, pgvector), `seed.sql` (plans, rating tables, add-ons) |
| `scripts/` | `reset_db.py` (one-step reset), `seed_users.py`, `seed_policies.py`, `ingest.py` (AI-B documents) |
| `frontend/` | React + TypeScript: `src/api.ts` = every backend call, one file per page in `src/pages/` |
| `docs/` | `ARCHITECTURE.md` (diagram, data model, decisions, safety notes), `AI_EVIDENCE.md` (prompts + real samples), `DEMO_SCRIPT.md`, `kb/` (approved documents) |
| `tests/` | pytest |

## Tests
```bash
.venv/bin/python -m pytest -q
```
The AI tests (`tests/test_ai.py`, `tests/test_limits.py`) need the seeded database but no model:
they check the AI-A JSON schema, ranking and premiums, clarifying question, fallbacks, "not found",
staff-document hiding, Priya's wording version and the visitor limit. `tests/test_policy_journey.py`
runs when `FEATURE_TEST_DATABASE_URL` points to a PostgreSQL test database (it makes its own schema).

## Known limitations
- Payment is a sandbox; KYC and OTP are simulated.
- The visitor call limit is kept in memory (one server process; resets on restart).
- Local 3B model: answers are short and literal; numbers are checked in code.
- Not built: motor insurance (SS-B6), monthly payment (SS-C6), AI-C agents (stretch).

## Assumptions
DEMO_TODAY = 26 Nov 2026 (so dates match the PS); a child is under 18 for the family factor;
free-look = 30 days counting the start day; premiums are paid yearly (one `installments` row per
paid policy year); demo mobile numbers, PANs and Priya's date of birth are invented.

## Sources
All plans, rates, people and documents are the synthetic test data of the PS (section 3.12); the
knowledge documents in `docs/kb/` were written from it. Report: [REPORT.md](REPORT.md).
AI use: [AI_USAGE_LOG.md](AI_USAGE_LOG.md).
