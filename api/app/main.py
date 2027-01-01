from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from app.db import get_conn, init_db
from app.state_machine import (
    InvalidTransitionError,
    TicketStatus,
    allowed_transitions,
    assert_can_transition,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    init_db()
    yield


app = FastAPI(title="Relay API", lifespan=lifespan)

class CreateTicketRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""


class TransitionRequest(BaseModel):
    target_status: TicketStatus


class TicketResponse(BaseModel):
    id: UUID
    title: str
    description: str
    status: TicketStatus
    allowed_transitions: list[TicketStatus]
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None


def to_response(row: dict[str, Any]) -> TicketResponse: 
    status = TicketStatus(row["status"])
    return TicketResponse(
        **row,
        allowed_transitions=allowed_transitions(status),
    )


@app.get("/health")
def health() -> dict[str, str]:
    with get_conn() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok", "db": "connected"}


@app.post("/tickets", status_code=201,response_model=TicketResponse)
def create_ticket(body: CreateTicketRequest) -> TicketResponse: 
    ticket_id = uuid4()
    with get_conn() as conn:
        row = conn.execute(
            """
            INSERT INTO tickets (id, title, description, status)
            VALUES (%s, %s, %s, %s)
            RETURNING *
            """,
            (ticket_id, body.title, body.description, TicketStatus.OPEN.value),
        ).fetchone()
    return to_response(row)


@app.get("/tickets", response_model=list[TicketResponse])
def list_tickets() -> list[TicketResponse]:
    with get_conn() as conn: 
        rows = conn.execute("SELECT * FROM tickets ORDER BY created_at DESC").fetchall()
    return [to_response(row) for row in rows]


@app.post("/tickets/{ticket_id}/transition", response_model=TicketResponse)
def transition_ticket(ticket_id: UUID, body: TransitionRequest) -> TicketResponse:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM tickets WHERE id = %s FOR UPDATE",
            (ticket_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Ticket not found.")

        current = TicketStatus(row["status"])
        try: 
            assert_can_transition(current, body.target_status)
        except InvalidTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        updated = conn.execute(
            """
            UPDATE tickets 
            SET status = %s,
                updated_at = now(),
                resolved_at = CASE WHEN %s = 'resolved' THEN now() ELSE resolved_at END
            WHERE id = %s
            RETURNING *
            """,
            (body.target_status.value, body.target_status.value, ticket_id),
        ).fetchone()
        event_id = uuid4()
        payload = {
            "event_id": str(event_id),
            "event_type": "ticket.transitioned",
            "ticket_id": str(ticket_id),
            "from_status": current.value,
            "to_status": body.target_status.value,
            "occurred_at": updated["updated_at"].isoformat(),
        }
        conn.execute(
            """
            INSERT INTO outbox_events (id, event_type, payload)
            VALUES (%s, %s, %s)
            """,
            (event_id, "ticket.transitioned", Jsonb(payload)),
        )
    return to_response(updated)


@app.get("/outbox")
def list_outbox() -> list[dict[str, Any]]:
    with get_conn() as conn: 
        return conn.execute(
            "SELECT * FROM outbox_events ORDER BY created_at DESC"
        ).fetchall()

@app.post("/outbox/{event_id}/replay")
def replay_outbox_event(event_id: UUID) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, status FROM outbox_events WHERE id = %s FOR UPDATE", (event_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Outbox event not found.")
        if row["status"] != 'dead_letter':
            raise HTTPException(status_code=409, detail=f"Only dead letter events can be replayed (current status: {row['status']}).")
        updated = conn.execute(
            """
            UPDATE outbox_events
            SET status = 'pending', 
                attempts = 0,
                next_attempt_at = now(),
                claimed_at = NULL,
                lease_expires_at = NULL,
                last_error = NULL
            WHERE id = %s
            RETURNING *
            """,
            (event_id,),
        ).fetchone()
        return updated