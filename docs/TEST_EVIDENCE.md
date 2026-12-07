# Tests and validation proof (PS deliverable 10)

Compiled by Vaibhav, who runs every team test before the freeze.

## How it was run
- 7 Dec 2026, Windows 11, Python 3.14, PostgreSQL 19, freshly reset with `python -m scripts.reset_db`.
- `LLM_PROVIDER=fake`, so no model is needed.
- `FEATURE_TEST_DATABASE_URL` points to a separate empty database, so the policy-journey test runs.
- **pgvector was not installed** on this machine, so `reset_db` skipped `database/vector.sql` (the AI-B
  document tables). The 3 AI-B tests below need those tables. Run them on a machine with pgvector.

```bash
python -m scripts.reset_db
python -m pytest -q
```

## Result: 84 passed, 3 failed (all 3 need pgvector)

| Test file | Owner | What it proves | Result |
|---|---|---|---|
| `tests/test_premium.py` | Vaibhav | Premium engine: PS 3.12 numbers 14,883 / 19,239 / 21,417 / 27,951; 20 lakh = 29,948 (half up); two add-ons = 23,296; eldest 55 not rated; Premier Health not offered at 5 lakh; plan card = breakdown (SS-C3) | 33 passed |
| `tests/test_plans.py` | Vaibhav | Search, filters, sort in one SQL query; "no co-payment" removes Care Basic; SQL filter and displayed premium agree to the rupee; "Popular" label; compare up to 3 (4 → 422, unknown → 404) | 24 passed |
| `tests/test_quotes.py` | Vaibhav | Add-ons from the table; save quote needs login (401); every part stored; ref like `FS-10L-2026-0001`; valid till 3 Dec 2026; the server prices the quote itself; errors store nothing | 9 passed |
| `tests/test_policy_journey.py` | Abhishek | Underwriting Accepted / Referred / Declined, idempotent payment, policy only after payment, free-look and renewal | 12 passed |
| `tests/test_ai.py` | Hemant | AI-A JSON schema, ranking and premiums, clarifying question, fallback; AI-B answers | 5 passed, 3 failed (no pgvector) |
| `tests/test_limits.py` | Hemant | Visitor call limit on the public AI routes | 1 passed |

The 3 failures all stop at `relation "kb_chunks" does not exist`. That table is created by
`vector.sql`, which needs pgvector:
- `test_knowledge_not_found_does_not_call_the_model`
- `test_staff_document_hidden_from_customers`
- `test_priya_gets_wording_in_force_at_her_start_date`

## Error messages (plans and quotes)
These are the messages the API returns; the pages show the same text.

| Request | Status | Message |
|---|---|---|
| `GET /api/plans?members=55,50&cover=1000000` | 422 | Not rated: the eldest member's age (55) is outside the rating table |
| `GET /api/plans?members=6&cover=1000000` | 422 | At least one member must be 18 or older |
| `GET /api/plans?members=abc&cover=1000000` | 422 | members must be ages separated by commas, e.g. 35,33,6 |
| `GET /api/plans?members=35,33,6&cover=123` | 422 | Cover must be one of: 5 lakh, 10 lakh, 20 lakh |
| `GET /api/plans/compare?ids=OR-CB,OR-CP,BG-FS,HL-PH` | 422 | You can compare at most 3 plans |
| `GET /api/plans/compare?ids=OR-CP,NOPE` | 404 | Unknown plan: NOPE |
| `POST /api/quotes/preview` Premier Health at 5 lakh | 422 | Premier Health is not offered at a cover of INR 5 lakh |
| `POST /api/quotes/preview` add-on `GOLD_CARD` | 422 | Unknown add-on: GOLD_CARD |
| `POST /api/quotes` without a login | 401 | Please log in again |

## Search speed (team target: under 300 ms)
50 calls per route after one warm-up call, in-process (FastAPI TestClient), against local
PostgreSQL 19 on the same laptop. So there is no network time; it includes validation, the
database connection, the query and JSON.

| Route | Median | 95th percentile |
|---|---|---|
| `GET /api/plans` (no filters) | 43.4 ms | 166.1 ms |
| `GET /api/plans` (search + all filters + sort) | 38.2 ms | 159.7 ms |
| `GET /api/plans/compare` (3 plans with premiums) | 41.8 ms | 168.2 ms |
| `POST /api/quotes/preview` (2 add-ons) | 39.2 ms | 168.8 ms |

The search query itself (`EXPLAIN ANALYZE`, every filter on): 0.16 ms to execute, 3.1 ms to plan.
Most of each request's time is opening a new database connection: `db.py` opens one per request
and does not reuse them. A connection pool would be the next speed-up.
