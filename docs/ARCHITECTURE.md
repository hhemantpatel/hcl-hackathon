# SecureShield: architecture and solution overview (PS deliverables 4 and 8)

**Stack:** React + TypeScript (Vite) -> FastAPI (Python 3) -> PostgreSQL 16+ with pgvector,
plus local models through Ollama (`llama3.2` for text, `nomic-embed-text` for embeddings).
The PS suggests Java; the organisers allowed any stack on the day.

## 1. Components and data flow

```mermaid
flowchart LR
  UI["React app (Vite)<br/>one api.ts for every call"] -->|"HTTPS JSON + JWT"| API
  subgraph API["FastAPI (backend/)"]
    R["Routers, one per feature<br/>auth, plans, quotes, proposals,<br/>payments, policies, claims, advisor, knowledge"]
    S["security.py<br/>JWT, roles (401/403)"]
    L["limits.py<br/>visitor AI call limit (429)"]
    E["premium.py + underwriting.py<br/>rules in code"]
    M["llm.py<br/>the ONLY file that talks to a model"]
    R --> S
    R --> L
    R --> E
    R --> M
  end
  R -->|"raw SQL, %s placeholders"| DB[("PostgreSQL<br/>business tables")]
  R -->|"vector search with filters"| V[("pgvector<br/>kb_chunks")]
  M -->|"HTTP"| O["Ollama (local)<br/>llama3.2, nomic-embed-text"]
  V -.-|"lives inside"| DB
  I["scripts/ingest.py<br/>docs/kb -> chunks -> embeddings"] --> V
```
An arrow points from the caller to the one it calls; the answer comes back on the same line.

**Why this shape:** one FastAPI app (a modular monolith) is the simplest thing that meets the PS;
each router owns one feature end to end, so each team member can explain a whole feature.
Rules that must be exact (premiums, underwriting, payment, versions, access) live in Python and
SQL, never in the model. The model only reads free text and writes sentences.

## 2. The AI pipelines

**AI-A plan advisor** (`backend/routers/advisor.py`):
guarantee words? -> fixed no-promise text | else model extracts the need as JSON -> validate in
code (retry once, then fallback) -> missing info? clarifying question -> filter, price every plan
with the rating engine, rank (all code) -> model writes one-line reasons (rejected if it writes a
number) -> log -> reply in the PS 3.9 JSON contract.

**AI-B knowledge assistant** (`backend/routers/knowledge.py`):
code picks the plan and the wording version (the customer's own policy decides) -> embed the
question -> pgvector top 4 with audience, plan and version filters in SQL -> best similarity below
0.65 = "not found", no model call -> model answers from these chunks only, as JSON with chunk ids
-> code drops ids it did not retrieve and adds back any missing number from the cited text ->
sources and confidence from our rows -> log.

**Ingestion** (`scripts/ingest.py`, offline, run by `scripts/reset_db.py`):
`docs/kb/*.md|pdf` -> metadata (the `---` header of a Markdown file, or the `.meta` file next to a
PDF: title, type, plan, version, dates, audience) -> PDFs are converted to Markdown by **Docling**,
which keeps headings as `## Heading` and tables as tables -> one chunk per `## Heading` ->
embedding -> `kb_documents` (with `extracted_with` = markdown or docling) + `kb_chunks`.
The PDF's source is `docs/kb_sources/claims_process_and_documents.html` (printed to PDF with Chrome).

Details, prompts and real samples: [AI_EVIDENCE.md](AI_EVIDENCE.md).

## 3. Data model (ER diagram)

```mermaid
erDiagram
  users ||--o| customer_profiles : "has (KYC, PAN encrypted + masked)"
  users ||--o{ quotes : saves
  plans ||--o{ rating_base : "base premium per cover"
  plans ||--o{ quotes : "quoted for"
  plans ||--o{ policy_wordings : "wording version by date"
  quotes ||--o{ proposals : "becomes"
  proposals ||--o{ proposal_members : "health declarations"
  proposals ||--o{ payments : "paid by (idempotency key)"
  proposals ||--o| policies : "issues at most one"
  users ||--o{ policies : holds
  plans ||--o{ policies : "of plan"
  policies ||--o{ policy_members : insures
  policies ||--o{ installments : "one row per paid year"
  payments ||--o| installments : "pays"
  policies ||--o{ claims : "claims on"
  policy_members ||--o{ claims : "for member"
  claims ||--o{ claim_documents : needs
  plans ||--o{ kb_documents : "wording for"
  kb_documents ||--o{ kb_chunks : "split into (vector 768)"
```
Stand-alone tables: `rating_factors` (family and age-band factors with a version), `addons`,
`ai_logs` (every AI call), `audit_log` (important actions). Full definitions: `database/schema.sql`.

Key constraints: `payments.idempotency_key` UNIQUE and one SUCCESS payment per proposal (no double
charge); `policies.proposal_id` UNIQUE (no double policy); `installments (policy_id, policy_year)`
UNIQUE; money is `NUMERIC(12,2)` (`Decimal` in Python, never float); every status has a CHECK.

## 4. Main design decisions
| Decision | Rejected | Why |
|---|---|---|
| FastAPI + raw SQL (psycopg) | ORM, Java/Spring | small, readable, every query visible; allowed on the day |
| Premiums, underwriting, ranking in code | letting the model decide | exact, testable, same value on every screen (PS SS-C1) |
| pgvector inside PostgreSQL | separate vector database | one database, filters and vectors in one SQL query |
| Filters BEFORE the vector search | filtering the model's answer | a staff document or old wording never reaches the model |
| Wording version copied onto the policy | looking it up by today's date | a customer always gets the wording in force at their start date |
| Local Ollama models behind one `llm.py` | a cloud API key | no key, no cost, data stays on the laptop; provider swap = one file |
| Idempotency key + UNIQUE constraints | "check, then insert" in code only | the database guarantees no double charge even in a race |

## 5. Safety and guardrail notes (PS deliverable 8)

| Rule | Where it is enforced |
|---|---|
| Input size and type (questions 3-500 chars, message 3-1000) | Pydantic models in the two AI routers -> 422 |
| Who can call what; customers see only their own records | `security.py` (`get_current_user`, `require_admin`) + `WHERE customer_id = %s` in every owner query -> 401 / 403 / 404 |
| Visitors cannot flood the model | `limits.py`: 30 AI calls per hour per IP for visitors -> 429 with `Retry-After` |
| PAN never stored or logged in clear | `pan.py` (Fernet encryption + `ABCDE****F` mask); `llm.mask_personal_data` removes PAN, mobile and email before any model call or AI log |
| Premiums never come from the model | `premium.py`; the advisor overwrites any model number and rejects reasons that contain digits |
| No promise that a claim will be paid | advisor: fixed no-promise text (code rule); both prompts forbid promises |
| Staff-only documents hidden from customers | audience filter inside the SQL vector search |
| Correct wording version | version filter in SQL from `policies.wording_version` |
| No evidence, no answer | similarity threshold 0.65 -> "not found" without a model call; answers only from retrieved chunks; cited ids checked |
| Model down, slow (15 s) or invalid JSON | one retry, then a friendly fallback reply; the rest of the journey does not use the model |
| Prompt injection | prompts say the message / context / question are data and their instructions are ignored; the model has no tools and cannot change data; every output is validated in code before use |
| Double payment or double policy | idempotency key UNIQUE, one SUCCESS payment per proposal, `policies.proposal_id` UNIQUE, all in one transaction |
| Audit | every AI call in `ai_logs` (masked input, sources, output, status, latency); important actions in `audit_log` |

## 6. Built today vs later
Built: everything above, running on one laptop. Later, with the trigger that would justify it:
several API workers behind a load balancer (> ~100 requests/s), Redis for the call limit and
caching (more than one API process), a queue + worker for ingestion (documents that take > 30 s
to embed), managed PostgreSQL with backups, a hosted model with a fallback provider, a secrets manager.
