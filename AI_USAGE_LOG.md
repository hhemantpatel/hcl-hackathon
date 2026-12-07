# AI usage log (PS deliverable 9)

Every member used an AI assistant. We reviewed, ran and tested what it produced; the table says
what we kept, changed or rejected. Each member adds their own rows.

| Date | Who | Tool | What was asked | Accepted / changed / rejected |
|---|---|---|---|---|
| 2026-12-07 | Harshita | Antigravity | Foundation setup: Spring Boot 3 + React + Docker Compose (pgvector), docs, ER diagram, API contracts, requirement tracker. | Accepted then; the Spring backend and its Java-era docs were later **dropped** when the team chose one FastAPI app. Kept: `docker-compose.yml` (pgvector database), frontend auth and claims components. |
| 2026-12-07 | Abhishek | Codex | FastAPI handlers, SQL changes, React forms and tests for proposal, payment and policy (scenarios 8-11). | Reviewed against the team schema; reused the team's authentication and quote snapshot. **Changed** money serialization to decimal strings after an integration test exposed float conversion. Verified against PostgreSQL. |
| 2026-12-07 | Hemant | Terminal coding agent | Design pack, project skeleton, `llm.py`, AI-A advisor, AI-B knowledge assistant, ingestion, visitor call limit, tests, demo seed users, PAN helper, docs. | **Changed:** the installments table from "next year listed as due" to one row per paid year; tests use stored document vectors after fake embeddings proved useless against real ones. **Rejected:** a duplicate schema folder it started while a teammate's schema already existed; prompt-only fixes for the missing 30-day rule (replaced by a code check). Every prompt and threshold was checked on real questions with the local model. |
| 2026-12-07 | Vaibhav | (to fill in) | Rating engine `backend/premium.py`, plans and quotes. | |
