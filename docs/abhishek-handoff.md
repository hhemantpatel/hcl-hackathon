# Proposal, payment and policy handoff
Abhishek owns scenarios 8–11. At the end of the saved quote flow, link to /proposal?quoteId=<numeric quote ID>. The signed-in customer must own that quote. The server uses the saved premium breakdown and total. Changing the insured ages on an otherwise acceptable proposal requires a new quote.

## Demonstration
1. Use Neha's saved ₹23,296 Family Shield quote. Add Neha (35), Aditya (33) and Aarav (6). Declare Aditya's hypertension since 2023. Confirm both declarations. Show ACCEPTED and the payable total.
2. Submit a separate proposal with recent heart disease to show REFERRED, or a 70-year-old adult to show DECLINED. Payment requires an accepted proposal on the server.
3. Enter a synthetic token ending in @fail. Show the failed attempt, then retry with @okbank. The browser reuses its payment key for uncertain responses. The server locks the proposal, replays previous receipts and commits the successful payment, policy and insured members in one transaction.
4. Open My policies. The first issued policy on a fresh seed runs 26 November 2026 through 25 November 2027. Its free-look ends 25 December. Print the policy and health cards. Cancel to show the prorated refund. The demo counts the start day as one covered day. An existing claim blocks cancellation.

## Integration and evidence
Use the repository setup instructions on a fresh demo database. Run python -m scripts.seed_policies after Harshita's Neha/Priya accounts exist, before seeding claims. It is safe to repeat. The Family Shield wording is fixed at issue based on the start date. Catalogue-only demo versions for Care Basic and Premier Health are labeled demo.1. The renewal link opens a quote; completing renewal depends on the team's plan flow.

Run python -m pytest -q tests/test_policy_journey.py with FEATURE_TEST_DATABASE_URL pointing to a PostgreSQL test database. The test creates and drops its own temporary schema. Twelve tests passed with PostgreSQL 16.2, including concurrent payment requests, rejected-payment retry, ownership, coverage dates, claim blocking and refunds. The TypeScript/Vite production build passed. The upstream quote and login screens were placeholders at the tested revision. The integration test supplies a saved quote and authenticates with the team's JWT code.

## AI usage log contribution
Codex drafted the FastAPI handlers, SQL changes, React forms and tests. Reviewed the team's schema and used its authentication and quote snapshot. Changed money serialization to decimal strings after an integration test exposed float conversion. Verified the result against PostgreSQL. Other contributors should append their own tool use and decisions before submission.
