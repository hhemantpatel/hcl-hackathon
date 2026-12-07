# SecureShield: insurance marketplace with a careful AI

HCLTech AI Commerce hackathon, Use Case 2. Backend: Python 3 + FastAPI (the organisers allowed any stack; the PS suggests Java).

## Run it (from this folder)
```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env                 # then edit the values
# once, as the postgres superuser:
#   CREATE ROLE secureshield LOGIN PASSWORD 'secure123'; CREATE DATABASE secureshield OWNER secureshield;
#   \c secureshield   then   CREATE EXTENSION IF NOT EXISTS vector;
.venv/bin/python -m scripts.reset_db        # tables + demo data
.venv/bin/uvicorn backend.main:app --reload --port 8001
cd frontend && npm install && npm run dev   # http://localhost:5173
```
API docs: http://localhost:8001/docs

## Folder map
| Folder | What |
|---|---|
| `backend/` | FastAPI app: `main.py`, `db.py`, `config.py`, `security.py`, one router per feature in `routers/` |
| `database/` | `schema.sql` (tables), `vector.sql` (AI-B tables, needs pgvector), `seed.sql` (demo data) |
| `scripts/` | `reset_db.py` (one-step reset + seed) |
| `frontend/` | React + TypeScript (Vite): `api.ts` = every backend call, one file per page in `pages/` |
| `docs/kb/` | approved knowledge documents for AI-B |
| `tests/` | pytest |
