# SecureShield — REST API Contracts (v1)

Base URL: `/api/v1`

| Module | Method | Endpoint | Description |
|--------|--------|----------|-------------|
| **Auth & KYC** | `POST` | `/auth/register` | Register a new customer account |
| | `POST` | `/auth/login` | Authenticate and return JWT |
| | `POST` | `/kyc/verify` | Submit synthetic KYC details |
| **Catalogue** | `GET` | `/plans` | List active health insurance plans |
| | `GET` | `/plans/{id}` | Get plan details & wording version |
| **Comparison** | `POST` | `/plans/compare` | Compare 2–3 plans side-by-side |
| **Rating** | `POST` | `/rating/calculate` | Deterministic `BigDecimal` premium calculation |
| **Quote** | `POST` | `/quotes` | Save a generated quote |
| | `GET` | `/quotes/{id}` | Retrieve quote details |
| **Proposal** | `POST` | `/proposals` | Submit health declaration & underwriting check |
| | `GET` | `/proposals/{id}` | Get proposal & underwriting status |
| **Payment** | `POST` | `/payments/sandbox` | Execute sandboxed payment for approved proposal |
| **Policy** | `POST` | `/policies/issue` | Issue policy after successful payment |
| | `GET` | `/policies` | List user's policies |
| | `GET` | `/policies/{id}` | Get policy details & wording version |
| **Claims** | `POST` | `/claims` | Submit a new claim |
| | `POST` | `/claims/{id}/documents` | Upload/attach claim document metadata |
| | `GET` | `/claims/{id}` | Track claim status |
| **AI-A Advisor** | `POST` | `/ai/advisor/recommend` | Natural-language needs → ranked plans + `rating` premiums |
| **AI-B RAG** | `POST` | `/ai/rag/ask` | Version-aware policy Q&A with citations |
| **AI-C Agents** | `POST` | `/ai/agents/claims-intake` | Draft claim intake (requires human approval) |
| | `POST` | `/ai/agents/tasks/{id}/approve` | Human approval/rejection of agent action |
| **Audit** | `GET` | `/audit/logs` | View AI & security audit trail (admin/staff) |
