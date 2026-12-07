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
python -m venv .venv
# CPU-only PyTorch first (Docling needs it; the default build is several GB larger):
.venv/bin/pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r requirements.txt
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
| admin@secureshield.example | Admin | Staff desk: knowledge documents + AI audit log; sees staff-only documents in AI-B |
| underwriter@secureshield.example | Underwriter | Staff desk: accept or decline REFERRED proposals |
| claims.officer@secureshield.example | Claims officer | Decides claims up to INR 1,00,000 (CL-26-0389, INR 90,000) |
| claims.manager@secureshield.example | Senior claims manager | Decides claims above INR 1,00,000 too (CL-26-0388, INR 1,25,000) |

Staff accounts exist only in `scripts/seed_users.py`; `/register` always creates a customer (PS 3.3).
Sandbox payment: a UPI id ending `@okbank` succeeds, `@fail` is rejected.
Sandbox KYC OTP: `123456` (no SMS is sent). Payment needs KYC Verified; the seeded customers already are.

## Feature -> file map
| Feature (PS) | Backend | Frontend | Owner |
|---|---|---|---|
| Register, login, KYC, PAN mask (A1-A4) | `backend/routers/auth.py`, `security.py`, `pan.py` | `pages/Register.tsx`, `pages/Login.tsx` | Harshita |
| KYC portal: mobile OTP + PAN check, KYC gate on payment (A2, A5) | `backend/routers/auth.py` (`/api/auth/kyc/*`), `payments.py` | `pages/Kyc.tsx` | Hemant |
| Staff desk: underwriter review, claims queue with authority limit, admin view (3.3, G5, I8) | `backend/routers/staff.py` (`/api/staff/*`) | `pages/StaffDesk.tsx` | Hemant |
| Quick quote, plans, search, filters, compare, popular label (B1-B5) | `backend/routers/plans.py` (`/api/plans`, `/api/plans/compare`) | `pages/Home.tsx`, `pages/Plans.tsx`, `pages/Compare.tsx` | Vaibhav |
| Premium engine, breakdown, add-ons, saved quote (C1-C5) | `backend/premium.py`, `backend/routers/quotes.py` (`/api/quotes/preview`, `/api/quotes`, `/api/addons`) | `pages/Breakdown.tsx` | Vaibhav |
| Proposal + underwriting (D1-D3) | `backend/routers/proposals.py` (`/api/proposals`), `backend/underwriting.py` | `pages/Proposal.tsx`, `pages/UwResult.tsx` | Abhishek |
| Payment (idempotent) + policy issue (E1-E3) | `backend/routers/payments.py` (`/api/payments`) | `pages/Pay.tsx` | Abhishek |
| My policies, free-look cancel (F1-F2) | `backend/routers/policies.py` (`/api/policies`) | `pages/MyPolicies.tsx` | Abhishek |
| Claims, tracker, documents (G1-G3) | `backend/routers/claims.py`, `claim_numbers` sequence in `database/schema.sql` | `pages/Claims.tsx`, `pages/ClaimNew.tsx`, `pages/ClaimTracker.tsx` | Harshita |
| AI-A plan advisor (H1-H7) | `backend/routers/advisor.py` (`POST /api/ai/advisor`) | `pages/Advisor.tsx` in the floating panel `FloatingAdvisor.tsx` | Hemant |
| Home sections, alerts bell, phone menu | | `pages/HomeSections.tsx`, `Alerts.tsx`, `App.tsx` | Hemant |
| AI-B knowledge assistant (I1-I7); PDFs read with Docling | `backend/routers/knowledge.py` (`POST /api/ai/knowledge/ask`), `scripts/ingest.py`, `docs/kb/` | `pages/Ask.tsx` | Hemant |
| Model access (one place) | `backend/llm.py` | | Hemant |
| Visitor call limit on AI routes | `backend/limits.py` | | Hemant |
| Settings, rules as numbers | `backend/config.py`, `.env` | `frontend/src/config.ts` | all |

## Premium engine and plan search (Vaibhav)
`backend/premium.py` is the only place a premium is calculated. Plan cards, the breakdown, saved
quotes, proposals, payments and the AI advisor all call `quote_breakdown()`, so every screen shows
the same number (SS-C3). The formula comes from PS 3.12:
- **plan premium** = base (plan, cover) × family factor × age factor of the eldest member, rounded
  half up to the rupee;
- **total** = plan premium − 5% online discount + add-ons + tax.

All rates are seed rows (`rating_base`, `rating_factors`, `addons`); the discount and tax rate are in
`config.py`. No rate is typed into the code (PS 1.6). Money is `Decimal` and `NUMERIC`, never a float,
because a float cannot store 0.1 or 29,947.50 exactly.

Rounding is `ROUND_HALF_UP`: 29,947.50 becomes 29,948. Python's `round()` would round half to even,
which gives the wrong answer for some amounts. The browser never calculates a price; it shows what
the API returns.

Plan search is fast because the search text, every filter (no co-payment, maternity, max premium)
and the sort run inside **one SQL query**. Filtering and sorting by premium needs the formula in SQL,
so `premium.py` also holds it as SQL (`PREMIUM_SQL`); a test proves both give the same premium to
the rupee. The search box waits 300 ms after the last key press before calling the API. Measured on
a laptop with local PostgreSQL: the query itself takes 0.16 ms, and a whole `/api/plans` request
with every filter takes 38 ms median and 160 ms at the 95th percentile, against a 300 ms target
(details in [docs/TEST_EVIDENCE.md](docs/TEST_EVIDENCE.md)).

Everything the customer chooses is kept in the page URL: family, cover, filters, compared plans and
add-ons. So refresh, the back button and the login detour on **Buy this plan** all keep the
selection (SS-B5). A saved quote stores every part of the price and stays valid for 7 days from
`DEMO_TODAY` (SS-C4, SS-C5).

## Folder map
| Folder | What |
|---|---|
| `backend/` | FastAPI app: `main.py`, `db.py`, `config.py`, `security.py`, `pan.py`, `llm.py`, `premium.py`, `underwriting.py`, `limits.py`; one router per feature in `routers/` |
| `database/` | `schema.sql` (tables, constraints), `vector.sql` (AI-B tables, pgvector), `seed.sql` (plans, rating tables, add-ons) |
| `scripts/` | `reset_db.py` (one-step reset), `seed_users.py`, `seed_policies.py`, `ingest.py` (AI-B documents) |
| `frontend/` | React + TypeScript: `src/api.ts` = every backend call, one file per page in `src/pages/` |
| `docs/` | `ARCHITECTURE.md` (diagram, data model, decisions, safety notes), `AI_EVIDENCE.md` (prompts + real samples), `TEST_EVIDENCE.md` (test run, error messages, timings), `DEMO_SCRIPT.md`, `kb/` (approved documents) |
| `tests/` | pytest |

## Tests
```bash
.venv/bin/python -m pytest -q
```
The AI tests (`tests/test_ai.py`, `tests/test_limits.py`) need the seeded database but no model:
they check the AI-A JSON schema, ranking and premiums, clarifying question, fallbacks, "not found",
staff-document hiding, Priya's wording version and the visitor limit. `tests/test_policy_journey.py`
runs when `FEATURE_TEST_DATABASE_URL` points to a PostgreSQL test database (it makes its own schema).
`tests/test_premium.py`, `tests/test_plans.py` and `tests/test_quotes.py` cover the premium engine,
search, compare and saved quotes. The latest full run, error messages and timings are in
[docs/TEST_EVIDENCE.md](docs/TEST_EVIDENCE.md).
`tests/test_staff_kyc.py` checks the staff roles (403 for customers, the INR 1,00,000 authority
limit, no double decision, underwriter accept then payment) and the KYC portal (OTP, PAN mismatch
message, payment blocked until KYC is verified); it puts the demo claims back afterwards.
`tests/test_auth_claims.py` checks registration (masked PAN, duplicate email, PAN/password/age rules),
login by email or mobile with one error message, another customer's claim giving 404, and a claim
from raise to "documents complete". It gives its claim number back, so the demo claim stays CL-26-0390.

## Known limitations
- Payment is a sandbox; KYC and OTP are simulated (fixed OTP 123456, PAN checked against the registration, not the tax department).
- Online quotes cover self, self + spouse, or both with up to two children (the four PS family types); other families are told to call.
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
