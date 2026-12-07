"""Database connection. PostgreSQL only, plain SQL with %s placeholders, no ORM.

The tables themselves are in database/schema.sql (run scripts/reset_db.py).
"""
import psycopg
from psycopg.rows import dict_row

from backend.config import DATABASE_URL


def connect():
    # dict_row = every row comes back as a dict, like row["name"].
    # Use it as:  async with await connect() as conn:
    # The "async with" block is ONE transaction: it commits at the end,
    # or rolls back everything if an error happens inside.
    return psycopg.AsyncConnection.connect(DATABASE_URL, row_factory=dict_row)
