import { type SubmitEvent, useCallback, useEffect, useState} from 'react'
import type { OutboxEvent, ReceivedEvent, Ticket, TicketStatus } from './types'

function formatJson(raw: string): string {
    try {
        return JSON.stringify(JSON.parse(raw), null, 2)
    } catch {
        return raw
    }
}
export default function App() {
    
    const [tickets, setTickets] = useState<Ticket[]>([])
    const [outbox, setOutbox] = useState<OutboxEvent[]>([])
    const [received, setReceived] = useState<ReceivedEvent[]>([])
    const [failRate, setFailRate] = useState<number>(0)
    const [title, setTitle] = useState("")
    const [error, setError] = useState<string | null>(null)

    const refreshAll = useCallback(async () => {
        try {
            const [tRes, oRes, rRes, cRes] = await Promise.all([
                fetch("/api/tickets"),
                fetch("/api/outbox"),
                fetch("/receiver/events"),
                fetch("/receiver/config")
            ])
            if (!tRes.ok || !oRes.ok || !rRes.ok || !cRes.ok) throw new Error("Failed to fetch data")
            setTickets(await tRes.json())
            setOutbox(await oRes.json())
            setReceived(await rRes.json())
            const cfg: { fail_rate: number } = await cRes.json()
            setFailRate(cfg.fail_rate)            
            setError(null)

        } catch (err) {
            setError(err instanceof Error ? err.message : "Unknown error")
        }
    }, [])

    useEffect(() => {
        refreshAll()
        const id = setInterval(refreshAll, 2000)
        return () => clearInterval(id)
    }, [refreshAll])

    async function createTicket(e: SubmitEvent) {
        e.preventDefault()
        if (!title.trim()) return
        const res = await fetch("/api/tickets", {
            method: "POST", 
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ title: title.trim(), description: "" })            
        })
        if (!res.ok) {
            setError("Could not create ticket")
            return
        } 
        setTitle("")
        await refreshAll()
    }
    
    async function setReceiverFailRate(rate: number) {
        const res = await fetch("/receiver/config", {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ fail_rate: rate })
        })
        if (!res.ok) {
            setError(`Could not update fail rate (${res.status})`)
            return
        }
        setFailRate(rate)
    }

    async function transitionTicket(ticketId: string, target: TicketStatus) {
        const res = await fetch(`/api/tickets/${ticketId}/transition`, {
            method: "POST", 
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ target_status: target })
        })
        if (!res.ok) {
            const body = await res.json().catch(() => ({}))
            setError(body.detail ?? `Transition failed (${res.status})`)
            return
        }
        await refreshAll()
    }

    async function replayEvent(eventId: string) {
        const res = await fetch(`/api/outbox/${eventId}/replay`, { method: "POST" })
        if (!res.ok) {
            const body = await res.json().catch(() => ({}))
            setError(body.detail ?? `Replay failed (${res.status})`)
            return
        }
        await refreshAll()
    }

    return (
        <main style={{ maxWidth: 1100, margin: "0 auto", padding: "1.5rem", fontFamily: "system-ui"}}>
            <h1>Relay</h1>
            {error && <p style={{ color: "crimson" }}>{error}</p>}
            <form onSubmit={createTicket} style={{ display: "flex", gap: "0.5rem", marginBottom: "1.5rem" }}>
                <input
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="New ticket title..."
                    style={{ flex: 1, padding: "0.5rem" }}
                />
                <button type="submit">Create ticket</button>
            </form>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: "1rem", alignItems: "start" }}>
                <section>
                    <h2>Tickets ({tickets.length})</h2>
                    {tickets.map((t) => (
                        <div key={t.id} style={{ border: "1px solid #ccc", padding: "0.75rem", marginBottom: "0.5rem", borderRadius: 6 }}>
                            <strong>{t.title}</strong>
                            <div>Status: <code>{t.status}</code></div>
                            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.25rem", marginTop: "0.5rem" }}>
                                {t.allowed_transitions.map((next) => (
                                    <button key={next} onClick={() => transitionTicket(t.id, next)}>
                                        → {next}
                                    </button>
                                ))}
                            </div>
                        </div>
                    ))}
                </section>
                <section>
                    <h2>Outbox ({outbox.length})</h2>
                    {outbox.map((ev) => (
                        <div key={ev.id} style={{ border: "1px solid #ccc", padding: "0.75rem", marginBottom: "0.5rem", borderRadius: 6 }}>
                            <div><strong>{ev.status}</strong> · attempts: {ev.attempts}</div>
                            <div style={{ fontSize: "0.8rem", wordBreak: "break-all" }}>
                                {ev.id}
                            </div>
                            {ev.last_error && <div style={{ color: "crimson", fontSize: "0.8rem" }}>{ev.last_error}</div>}
                            {ev.status === "dead_letter" && (
                                <button style={{ marginTop: "0.5rem" }} onClick={() => replayEvent(ev.id)}>
                                    Replay
                                </button>
                            )}
                        </div>
                    ))}
                </section>

                <section>
                    <h2>Receiver ({received.length})</h2>
                    <div style={{ display: "flex", gap: "0.25rem", marginBottom: "0.5rem" }}>
                        {[0, 0.5, 1].map((rate) => (
                            <button key={rate} onClick={() => setReceiverFailRate(rate)} style={{ fontWeight: failRate === rate ? "bold" : "normal" }}>
                                Fail {rate * 100}%
                            </button>
                        ))}
                    </div>
                    {received.map((ev) => (
                        <div key={ev.event_id} style={{ border: "1px solid #ccc", padding: "0.75rem", marginBottom: "0.5rem", borderRadius: 6 }}>
                            <div style={{ fontSize: "0.8rem", wordBreak: "break-all" }}>{ev.event_id}</div>
                            <pre style={{ fontSize: "0.75rem", overflowX: "auto", margin: "0.25rem 0 0" }}>
                                {formatJson(ev.body)}
                            </pre>
                        </div>
                    ))}
                </section>
            </div>
        </main>
    )
}