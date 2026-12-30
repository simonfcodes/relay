import json
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import httpx

from app.db import get_conn
from app.signing import sign_payload

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]
MAX_ATTEMPTS = 5;
POLL_INTERVAL_SECONDS = 2;
LEASE_SECONDS = 30;


def claim_next_event() -> dict[str, Any] | None:
    """Grab one due pending event atomically without colliding with other workers.
    """
    lease_until = datetime.now(timezone.utc) + timedelta(seconds=LEASE_SECONDS)
    with get_conn() as conn:
        event = conn.execute(
            """
            SELECT *
            FROM outbox_events
            WHERE (status = 'pending'
              AND next_attempt_at <= now())
              OR (status = 'processing' AND lease_expires_at < now())     
            ORDER BY next_attempt_at ASC
            LIMIT 1
            FOR UPDATE SKIP LOCKED
            """
        ).fetchone()
        if event is None:
            return None

        return conn.execute(
            """
            UPDATE outbox_events
            SET status = 'processing', 
            claimed_at = now(),
            lease_expires_at = %s
            WHERE id = %s
            RETURNING *
            """,
            (lease_until, event["id"])
        ).fetchone()


def record_success(event_id: UUID, event_type: str) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE outbox_events
            SET status = 'delivered', 
                attempts = attempts + 1,
                claimed_at = NULL,
                lease_expires_at = NULL,
                delivered_at = now(),
                last_error = NULL
            WHERE id = %s
            """,
            (event_id,)
        )
    print(f"[delivered] {event_id} ({event_type})", flush=True)


def record_failure(event_id: UUID, attempts: int, error: str) -> None:
    with get_conn() as conn:
        if attempts >= MAX_ATTEMPTS:
            conn.execute(
                """
                UPDATE outbox_events
                SET status = 'dead_letter',
                    attempts = %s,
                    claimed_at = NULL,
                    lease_expires_at = null,
                    last_error = %s
                    WHERE id = %s
                """,
                (attempts, error, event_id)
            )
            print(f"[dead_letter] {event_id} after {attempts} attempts: ({error})", flush=True)
        else: 
            delay_seconds = 2 ** attempts
            next_attempt = datetime.now(timezone.utc) + timedelta(seconds=delay_seconds)
            conn.execute(
                """
                UPDATE outbox_events
                SET status = 'pending',
                    attempts = %s,
                    next_attempt_at = %s,
                    claimed_at = NULL,
                    lease_expires_at = NULL,
                    last_error = %s
                WHERE id = %s
                """
                ,
                (attempts, next_attempt, error, event_id)
            )
            print(f"[retry #{attempts}] {event_id} in {delay_seconds} seconds: {error}", flush=True)

def deliver_one() -> bool:
    event = claim_next_event()
    if event is None:
        return False

    raw_body = json.dumps(event["payload"], separators=(",", ":")).encode()
    timestamp = str(int(time.time()))
    signature = sign_payload(WEBHOOK_SECRET, timestamp, raw_body)

    headers = {
        "Content-Type": "application/json",
        "X-Event-Id": str(event["id"]),
        "X-Signature": signature,
        "X-Timestamp": timestamp,
    }

    try: 
        resp = httpx.post(WEBHOOK_URL, content=raw_body, headers=headers, timeout=5.0)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        record_failure(event["id"], event["attempts"] + 1, str(exc))
        return True

    record_success(event["id"], event["event_type"])
    return True

def main() -> None:
    print(f"Relay worker started -> {WEBHOOK_URL}", flush=True)
    while True: 
        if not deliver_one():
            time.sleep(POLL_INTERVAL_SECONDS)

if __name__ == "__main__":
    main()