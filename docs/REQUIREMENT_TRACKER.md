# SecureShield — Requirement Tracker

## Mandatory (MUST)
- [ ] **Auth & KYC:** User registration, JWT + BCrypt login, synthetic KYC verification
- [ ] **Catalogue & Comparison:** Browse health plans, compare 2–3 plans side-by-side
- [ ] **Rating Engine:** Deterministic `BigDecimal` premium calculation (age, family, sum insured, riders)
- [ ] **Quote & Proposal:** Save quotes, submit health declarations, underwriting rules
- [ ] **Sandbox Payment & Policy Issuance:** Mocked payment flow, policy number generation
- [ ] **Claims & Document Tracking:** Submit claims, attach documents, track status
- [ ] **AI-A Plan Advisor:** Structured JSON recommendations backed by `rating` engine
- [ ] **AI-B RAG Assistant:** Version-aware `pgvector` retrieval with citations
- [ ] **Security & Audit:** Guardrails, no hardcoded secrets, audit logging

## Recommended (SHOULD)
- [ ] **AI-B Version Filtering:** Filter RAG answers by exact policy wording version
- [ ] **Underwriting Referral:** Flag high-risk declarations for staff review
- [ ] **Unit & Integration Tests:** JUnit 5 + Mockito coverage for rating, underwriting, and AI guardrails

## Stretch (COULD)
- [ ] **AI-C Operations Agents:** Claims intake / eligibility / renewal agents with human approval gate
- [ ] **Motor Insurance Extension:** Secondary product line in catalogue
