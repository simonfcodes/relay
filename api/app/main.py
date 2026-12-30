import os

import psycopg
from fastapi import FastAPI

app = FastAPI(title="Relay API")
DATABASE_URL = os.environ["DATABASE_URL"]

@app.get("/health")
def health() -> dict[str, str]:
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("SELECT 1")
    return {"status": "ok", "db": "connected"}