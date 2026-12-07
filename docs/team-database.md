# Set up the SecureShield demo database
Hemant, Harshita, Vaibhav and Abhishek each run PostgreSQL locally. Using the same Git commit and seed steps gives everyone the same baseline. Purchases, proposals and claims created afterward stay on the laptop where they were entered.

## First setup
From the repository root, switch to the merged team version:
```bash
git switch main
git pull --ff-only
```
Follow the README to install the Python requirements in your virtual environment. Copy .env.example to .env and set DATABASE_URL to your local demo database. Follow the example's instructions for SECRET_KEY and PAN_KEY. Keep .env private.

Run these commands once as a PostgreSQL administrator. Use your own local password in place of YOUR_LOCAL_PASSWORD and put the matching value in DATABASE_URL.
```bash
psql -U postgres -c "CREATE ROLE secureshield LOGIN PASSWORD 'YOUR_LOCAL_PASSWORD';"
psql -U postgres -c "CREATE DATABASE secureshield OWNER secureshield;"
```
If pgvector is installed, enable it in this database:
```bash
psql -U postgres -d secureshield -c "CREATE EXTENSION IF NOT EXISTS vector;"
```
Without pgvector, the reset script skips vector tables and continues with the core journey. For a laptop without Ollama, set LLM_PROVIDER=fake in .env. Model selection and knowledge-document ingestion are separate steps.

## After a schema or seed change
**Resetting drops and recreates the configured application's tables. Save any demo records you need and verify DATABASE_URL points to your own local demo database before running it.**

Pull the merged change, activate your virtual environment, and run:
```bash
git switch main
git pull --ff-only
python -m scripts.reset_db
```
Abhishek's proposal and policy changes become available through these main-branch commands after his feature patch is merged. His policy seed uses the existing synthetic Neha and Priya accounts. If your team seeds those accounts separately after the reset, then run:
```bash
python -m scripts.seed_policies
```

## Team rule
Edit your assigned section of database/schema.sql and update the relevant seed script in Git. After the change is merged, tell teammates which commit to pull and whether a reset is needed. To diagnose mismatched data, compare git rev-parse --short HEAD first.
