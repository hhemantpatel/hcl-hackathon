"""Reset the database to the demo state in one step (PS 3.10: a seed script resets demo data).

Run from the repo root:  python -m scripts.reset_db
It drops and recreates every table, loads the seed data, then the AI-B documents.
"""
import asyncio
from pathlib import Path

from backend.db import connect
from scripts import ingest
from scripts.seed_agents import seed as seed_agents
from scripts.seed_demo import seed as seed_demo
from scripts.seed_policies import seed as seed_policies
from scripts.seed_users import seed as seed_users

DATABASE_DIR = Path(__file__).resolve().parent.parent / "database"


async def run_sql_file(name):
    sql = (DATABASE_DIR / name).read_text()
    async with await connect() as conn:
        await conn.execute(sql)
    print("ran", name)


async def main():
    await run_sql_file("schema.sql")
    try:
        await run_sql_file("vector.sql")
        has_vectors = True
    except Exception as err:
        # A teammate without pgvector can still run the journey; only AI-B needs it.
        print("SKIPPED vector.sql (is the pgvector extension installed?):", err)
        has_vectors = False
    await run_sql_file("agents.sql")   # AI-C agents (needs no pgvector)
    await run_sql_file("seed.sql")
    await seed_users()      # demo accounts first: a policy needs its customer
    await seed_policies()
    await seed_demo()       # Neha's saved quote + claims CL-26-0388 / 0389 (PS 3.12)
    await seed_agents()     # their bills and diagnoses, for the AI-C agents (scenarios 21, 22)
    if has_vectors:
        try:
            await ingest.main()   # AI-B documents (with LLM_PROVIDER=fake no model is needed)
        except Exception as err:
            print("SKIPPED documents (is Ollama running? or set LLM_PROVIDER=fake):", err)
    print("database ready")


if __name__ == "__main__":
    # SelectorEventLoop: psycopg's async mode cannot run on Windows' default (Proactor) loop.
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
