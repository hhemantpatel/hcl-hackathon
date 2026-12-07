"""Shared test setup (pytest reads this file by itself before the tests).

Run from the app/ folder:  python -m pytest -q
Needs the local database with the documents loaded (scripts.reset_db, then scripts.ingest).
No model is needed: LLM_PROVIDER=fake, and a test replaces the model where it needs a reply.
"""
import asyncio
import os

os.environ["LLM_PROVIDER"] = "fake"  # set before the app loads; llm.py reads it on every call

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend import limits, llm
from backend.config import DATABASE_URL
from backend.main import app
from backend.security import create_access_token


@pytest.fixture
def client():
    # TestClient sends requests straight to our app, without starting a server.
    limits.recent_calls.clear()  # every test starts with a fresh visitor allowance
    # SelectorEventLoop: psycopg's async mode cannot run on Windows' default (Proactor) loop.
    # Harmless on Mac/Linux, where it is the default anyway.
    return TestClient(app, backend_options={"loop_factory": asyncio.SelectorEventLoop})


@pytest.fixture
def model_off(monkeypatch):
    # "Turn the AI service off" (PS scenario 20): Ollama's address now points at a port where
    # nothing listens, so every model call fails exactly like a stopped model.
    # monkeypatch undoes both changes when the test ends.
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setattr(llm, "OLLAMA_URL", "http://127.0.0.1:9")


def delete_test_user(conn, email):
    # Removes a test user and the rows the tests made for them (children first: foreign keys).
    conn.execute("DELETE FROM ai_logs WHERE user_id IN (SELECT id FROM users WHERE email = %s)", (email,))
    conn.execute("DELETE FROM policies WHERE customer_id IN (SELECT id FROM users WHERE email = %s)", (email,))
    conn.execute("DELETE FROM users WHERE email = %s", (email,))


@pytest.fixture
def priya_headers():
    # A temporary Priya (PS 3.12): Family Shield policy started 22 Oct 2025, so wording 2025.2.
    # Yields the login header; after the test her rows are deleted again.
    email = "pytest.priya@example.com"
    with psycopg.connect(DATABASE_URL) as conn:  # the "with" block commits at the end
        delete_test_user(conn, email)  # in case a crashed run left her behind
        user_id = conn.execute(
            "INSERT INTO users (email, mobile, password_hash) VALUES (%s, '9999999901', 'not-used')"
            " RETURNING id", (email,)).fetchone()[0]
        conn.execute(
            "INSERT INTO policies (policy_no, customer_id, plan_id, sum_insured, start_date, end_date,"
            " free_look_end, premium_paid, wording_version) VALUES ('POL-PYTEST-PRIYA', %s, 'BG-FS',"
            " 1000000, '2025-10-22', '2027-10-21', '2025-11-20', 12331, '2025.2')", (user_id,))
    yield {"Authorization": "Bearer " + create_access_token({"id": user_id, "role": "CUSTOMER"})}
    with psycopg.connect(DATABASE_URL) as conn:
        delete_test_user(conn, email)


@pytest.fixture
def customer_headers():
    # A logged-in customer who holds no policy yet (sees the current wording versions).
    email = "pytest.customer@example.com"
    with psycopg.connect(DATABASE_URL) as conn:
        delete_test_user(conn, email)
        user_id = conn.execute(
            "INSERT INTO users (email, mobile, password_hash) VALUES (%s, '9999999903', 'not-used')"
            " RETURNING id", (email,)).fetchone()[0]
    yield {"Authorization": "Bearer " + create_access_token({"id": user_id, "role": "CUSTOMER"})}
    with psycopg.connect(DATABASE_URL) as conn:
        delete_test_user(conn, email)


@pytest.fixture
def admin_headers():
    email = "pytest.admin@example.com"
    with psycopg.connect(DATABASE_URL) as conn:
        delete_test_user(conn, email)
        user_id = conn.execute(
            "INSERT INTO users (email, mobile, password_hash, role) VALUES (%s, '9999999902', 'not-used',"
            " 'ADMIN') RETURNING id", (email,)).fetchone()[0]
    yield {"Authorization": "Bearer " + create_access_token({"id": user_id, "role": "ADMIN"})}
    with psycopg.connect(DATABASE_URL) as conn:
        delete_test_user(conn, email)
