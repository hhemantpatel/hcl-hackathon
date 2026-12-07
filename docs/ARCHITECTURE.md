# SecureShield — Architecture Overview

## 1. Architectural Style: Modular Monolith
SecureShield is structured as a **Spring Boot 3 Modular Monolith** (Java 21) paired with a **React 19 + Vite + TypeScript + Tailwind CSS** SPA frontend and **PostgreSQL 16 + pgvector** database.

Each business domain is isolated into its own package under `com.secureshield.modules.<module>` with strict layering:
- `controller` — REST endpoints, request/response mapping, Bean Validation (`@Valid`)
- `service` — Business logic, transaction boundaries (`@Transactional`), deterministic rules
- `repository` — Spring Data JPA interfaces
- `entity` — JPA entities mapped to Flyway-managed PostgreSQL tables
- `dto` — Immutable request/response records
- `validation` — Custom domain validators

## 2. Core Modules
1. **auth** — Registration, JWT + BCrypt authentication, KYC verification
2. **catalogue** — Health insurance plans, benefits, coverage limits, versioned policy wordings
3. **comparison** — Side-by-side plan comparison
4. **rating** — Deterministic `BigDecimal` premium calculation engine (age, family size, sum insured, riders, loading)
5. **quote** — Quote creation, persistence, and expiry
6. **proposal** — Health declarations, underwriting rules, referral/approval workflow
7. **payment** — Sandbox payment simulation & idempotency
8. **policy** — Policy issuance, schedule generation, endorsements/renewals
9. **claims** — Claim intake, document tracking, status workflow
10. **ai.advisor (AI-A)** — Intelligent Plan Advisor (extracts needs, calls `rating` service for exact `BigDecimal` premiums, returns structured JSON)
11. **ai.rag (AI-B)** — Version-Aware RAG Knowledge Assistant (retrieves from `pgvector` filtered by policy wording version, cites sources)
12. **ai.agents (AI-C, Optional)** — Operations Agents (claims intake/eligibility/renewal) with mandatory human-in-the-loop approval
13. **audit** — Security guardrails, prompt/response audit logging, and compliance trails

## 3. Non-Negotiable Guardrails
- **Financial Precision:** All monetary values and premium calculations use `java.math.BigDecimal` with explicit rounding (`RoundingMode.HALF_UP`).
- **AI Boundaries:** AI never calculates premiums (always delegates to `rating`) and never independently approves claims or underwriting referrals.
- **Data Safety:** 100% synthetic data; sandboxed payments only; no hardcoded secrets.
