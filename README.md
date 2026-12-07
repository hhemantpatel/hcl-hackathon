# SecureShield — AI-Powered Health Insurance Marketplace

Built for the **HCLTech AI Commerce Hackathon (Use Case 2: SecureShield Insurance Marketplace)**.

## Tech Stack
- **Frontend:** React 19, Vite, TypeScript, Tailwind CSS
- **Backend:** Java 21, Spring Boot 3, Maven (`./mvnw`), Spring Security (JWT + BCrypt), Spring Data JPA, Flyway
- **AI:** Spring AI (AI-A Plan Advisor, AI-B Version-Aware RAG Knowledge Assistant, AI-C Operations Agents with human approval)
- **Database:** PostgreSQL 16 + `pgvector` (Docker Compose)

## Architecture
Modular Monolith with strict separation of `controller`, `service`, `repository`, `entity`, `dto`, and `validation` per domain module.
- All financial calculations use `BigDecimal`.
- AI never calculates premiums or independently approves claims.
- Synthetic data only; sandboxed payments only.

## Documentation
- [Architecture Overview](docs/ARCHITECTURE.md)
- [Database ER Diagram](docs/ER_DIAGRAM.md)
- [REST API Contracts](docs/API_CONTRACTS.md)
- [Requirement Tracker](docs/REQUIREMENT_TRACKER.md)
- [AI Usage Log](AI_USAGE_LOG.md)

## Quick Start (Local)
1. Copy `.env.example` to `.env` and fill in local values.
2. Start PostgreSQL + pgvector:
   ```bash
   docker compose up -d
   ```
3. Start Backend:
   ```bash
   cd backend && ./mvnw spring-boot:run
   ```
4. Start Frontend:
   ```bash
   cd frontend && npm run dev
   ```
