# SecureShield: report

## 1. Summary of the approach
An online health-insurance marketplace (PS Use Case 2): quote, compare, propose, pay, policy and
claims, plus two careful AI features. AI-A turns a customer's sentence into a ranked shortlist;
AI-B answers policy questions only from approved, versioned documents, with sources. Premiums,
underwriting, access and versions are decided in code; the model only reads and writes text,
and every output is validated. Stretch AI-C agents only propose; a person decides.

## 2. Tools, models and key libraries
React + TypeScript (Vite), FastAPI, psycopg 3 (raw SQL), PostgreSQL + pgvector, Ollama with
llama3.2 and nomic-embed-text, pwdlib (argon2), PyJWT, cryptography (Fernet), pytest.

## 3. Constraints
One day, four people, no paid API keys. The PS asks for Java; the organisers
allowed any stack.

## 4. Assumptions
Health insurance only; DEMO_TODAY = 26 Nov 2026; a child is under 18 for the family factor;
sandbox UPI ids ending `@okbank` succeed and `@fail` are rejected; invented mobile numbers, PANs and
Priya's date of birth; premiums are paid yearly (one installment row per policy year).

## 5. Top 5 design decisions
1. Rules in code, never in the model.
2. Filters (audience, plan, wording version) inside the SQL vector search.
3. The wording version is copied onto the policy at issue.
4. Idempotency key + UNIQUE constraints against double payment.
5. One `llm.py` behind a provider switch (local models; a fake provider for tests).

## 6. AI-assistant support used
Each member used an AI coding assistant (Antigravity, Codex and a terminal coding agent) to draft
code, SQL, tests and documents. We reviewed, ran and changed every part; see AI_USAGE_LOG.md.

## 7. Prior work referred to
Our own practice shop (FastAPI + PostgreSQL + React), the FastAPI, psycopg and pgvector
documentation.

## 8. Failed attempts
A Spring Boot scaffold and a second SQLAlchemy app were dropped for one FastAPI app. The small
model left out the 30-day initial wait; prompt changes alone did not fix it, so code now adds
missing numbers back from the cited text. Fake embeddings did not match the real vectors, so the
tests reuse the stored vectors.
