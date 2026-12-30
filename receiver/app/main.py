import hashlib
import hmac
import os
import random
import time

from fastapi import FastAPI, Header, HTTPException, Request

app = FastAPI(title="Relay Mock Receiver")

WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]
FAIL_RATE = float(os.environ.get("FAIL_RATE", "0.0"))
MAX_AGE_SECONDS = 300

seen_event_ids: set[str] = set()
received_events: list[dict] = []

def verify_signature(timestamp: str, raw_body: bytes, provided: str) -> bool:
    message = f"{timestamp}.".encode() + raw_body
    expected = hmac.new(WEBHOOK_SECRET.encode(), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, provided)

@app.post("/webhook")
async def receive_webhook(
    request: Request,
    x_event_id: str = Header(),
    x_timestamp: str = Header(),
    x_signature: str = Header(),
) -> dict[str, str]:
    try: 
        age = abs(time.time() - int(x_timestamp))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid timestamp.") from exc
    if age > MAX_AGE_SECONDS:
        raise HTTPException(status_code=401, detail="Timestamp too old.")

    raw_body = await request.body()
    if not verify_signature(x_timestamp, raw_body, x_signature):
        raise HTTPException(status_code=401, detail="Invalid signature.")

    if random.random() < FAIL_RATE:
        raise HTTPException(status_code=500, detail="Simulated downstream failure")

    if x_event_id in seen_event_ids:
        return {"status": "duplicate_ignore", "event_id": x_event_id}

    seen_event_ids.add(x_event_id)
    received_events.append(
        {"event_id": x_event_id, "body": raw_body.decode(), "received_at": time.time()}
    )
    return {"status": "accepted", "event_id": x_event_id}

@app.get("/events")
def list_received() -> list[dict]:
    return received_events
    