"""MySQL access for the D5 front end. Every statement is parameterized: SQL text plus a params tuple, never built strings."""
import os

import pymysql
from dotenv import load_dotenv

load_dotenv()  # reads .env from the repo root (flask run also does this; the smoke test needs it)


def get_connection():
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ.get("DB_USER", "root"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "shpe_cmt"),
        cursorclass=pymysql.cursors.DictCursor,
    )


def query(sql, params=()):
    """Run one SELECT with %s placeholders and return its rows as dicts."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()
