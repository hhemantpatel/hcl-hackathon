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
| admin@secureshield.example | Admin | Staff desk: knowledge documents + AI audit log; sees staff-only documents in AI-B; runs and pauses the AI agents but never decides a claim |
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
| AI-C agents (stretch, 3.9): orchestrator + intake, eligibility and renewal agents, guardrails G1-G8, approval queue, audit trail, kill switch | `backend/agents.py` (the gate `call_tool`, the tools, the agents), `backend/routers/agents.py` (`/api/agents/*`), `database/agents.sql`, `scripts/seed_agents.py`; an accepted proposal goes through `apply_decision` in `routers/staff.py` | `pages/Agents.tsx` | Hemant |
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
| `database/` | `schema.sql` (tables, constraints), `vector.sql` (AI-B tables, pgvector), `seed.sql` (plans, rating tables, add-ons), `agents.sql` (AI-C tables, append-only agent log) |
| `scripts/` | `reset_db.py` (one-step reset), `seed_users.py`, `seed_policies.py`, `seed_agents.py` (bills for the agent demo), `ingest.py` (AI-B documents) |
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

`tests/test_agents.py` checks AI-C: scenario 21 (proposal of INR 1,12,500 for the senior manager,
claim still open), scenario 22 (an agent that tries to approve is blocked by G4), the other guardrails
(G1 allow-list, G3 step limit and forbidden tools, G8 kill switch, the log that cannot be edited), who may
accept a proposal, and the intake and renewal agents. The agent log is append-only on purpose, so test
runs leave extra rows in it until the next `reset_db`.

## AI-C agents: how to demo scenarios 21 and 22
Sign in as `claims.manager@secureshield.example`, open **AI agents**, claim `CL-26-0388`:
1. **Eligibility: review claim** puts a proposal in the approval queue: pay INR 1,12,500 (INR 1,25,000
   minus INR 12,500 consumables), with reasons, the wording version it read, a confidence, and the
   note that the senior claims manager must decide. The claim is still open: nothing is paid.
2. **Accept** (as the manager) decides the claim through the same function as the staff desk and logs
   who decided. The claims officer sees the proposal but cannot accept it (403).
3. **Guardrail test: agent tries to approve** is blocked, logged with G4 and shown in the timeline.
The agents are fixed Python steps, not a free-running model: every tool call goes through one gate
(`call_tool`) that checks the kill switch, the forbidden tools, the allow-list and the step limit.
AI-B's search is the only knowledge source. Confidence is the similarity of the weakest passage the
proposal relied on (facts straight from the database count as 1.00), so it is not the PS example's 0.92.

## Known limitations
- Payment is a sandbox; KYC and OTP are simulated (fixed OTP 123456, PAN checked against the registration, not the tax department).
- Online quotes cover one or two adults with up to 5 / 4 children (6 members at most). A parent on their own (for example after a death) needs no spouse age. The PS lists only four family types; the family factors for the other types (1A1C to 1A5C, 2A3C, 2A4C) are our assumption: +0.10 per child, as in the PS rows. Three or more adults are told to call.
- The visitor call limit is kept in memory (one server process; resets on restart).
- Local 3B model: answers are short and literal; numbers are checked in code.
- Not built: motor insurance (SS-B6), monthly payment (SS-C6), the optional AI-C service agent and the PS median-bill referral example (CL-26-0392).
- Eligibility agent checks policy status, the pre-existing waiting period, consumables and the sum insured. Other wording rules (for example an initial 30-day wait) are left to the person who decides.
- If the knowledge base has no passage for a rule, the agent writes "no proposal" and a person reviews the claim; it never guesses.

## Assumptions
DEMO_TODAY = 26 Nov 2026 (so dates match the PS); a child is under 18 for the family factor;
free-look = 30 days counting the start day; premiums are paid yearly (one `installments` row per
paid policy year); demo mobile numbers, PANs and Priya's date of birth are invented. For the agents, the bill lines of CL-26-0388 and CL-26-0389 (only the INR 1,25,000 total and the INR 12,500 consumables come from the PS), the diagnoses, and Priya's knee condition as a declared pre-existing condition are synthetic (`scripts/seed_agents.py`); a claim from the claim form has no diagnosis, so the eligibility agent asks a person to review it.

## Sources
All plans, rates, people and documents are the synthetic test data of the PS (section 3.12); the
knowledge documents in `docs/kb/` were written from it. Report: [REPORT.md](REPORT.md).
AI use: [AI_USAGE_LOG.md](AI_USAGE_LOG.md).
