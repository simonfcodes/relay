export type TicketStatus = "open" | "in_progress" | "waiting" | "resolved" | "closed"

export interface Ticket {
    id: string
    title: string
    description: string
    status: TicketStatus
    allowed_transitions: TicketStatus[]
    created_at: string
    updated_at: string
    resolved_at: string | null
}

export interface OutboxEvent {
    id: string
    event_type: string
    status: "pending" | "processing" | "delivered" | "dead_letter"
    attempts: number
    last_error: string | null
    created_at: string
    delivered_at: string | null
}

export interface ReceivedEvent {
    event_id: string
    body: string
    received_at: number
}