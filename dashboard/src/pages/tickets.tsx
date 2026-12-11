import { useCallback, useEffect, useState } from "react";
import { StatusBadge } from "@/components/status-badge";
import { Button, ErrorMessage, Loading, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, type Message, type Ticket } from "@/lib/types";

export function TicketsPage() {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [error, setError] = useState("");

  const loadTickets = useCallback(async () => {
    setError("");
    try {
      const rows = await api<Ticket[]>("/tickets");
      setTickets(rows);
      if (selectedId !== null && !rows.some((ticket) => ticket.id === selectedId)) {
        setSelectedId(null);
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load tickets.");
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  useEffect(() => { void loadTickets(); }, [loadTickets]);

  useEffect(() => {
    if (selectedId === null) {
      setMessages([]);
      return;
    }
    let active = true;
    setMessagesLoading(true);
    api<Message[]>(`/tickets/${selectedId}/messages`)
      .then((rows) => { if (active) setMessages(rows); })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Could not load messages.");
      })
      .finally(() => { if (active) setMessagesLoading(false); });
    return () => { active = false; };
  }, [selectedId]);

  const selected = tickets.find((ticket) => ticket.id === selectedId) ?? null;

  return (
    <>
      <PageHeader eyebrow="CUSTOMER CONVERSATIONS" title="Tickets" description="Browse saved customer threads and their current status." actions={<Button onClick={() => void loadTickets()}>Refresh list</Button>} />
      <ErrorMessage message={error} />
      {loading ? <Loading label="Loading tickets…" /> : (
        <div className="tickets-layout">
          <section className="ticket-list" aria-label="Tickets">
            {tickets.length ? tickets.map((ticket) => (
              <button key={ticket.id} className={`ticket-row ${ticket.id === selectedId ? "selected" : ""}`} onClick={() => setSelectedId(ticket.id)}>
                <span className="ticket-row-top"><strong>{ticket.subject || "(no subject)"}</strong><StatusBadge status={ticket.status} /></span>
                <span className="ticket-customer">{ticket.customer_email}</span>
                <span className="ticket-meta"><span>{ticket.category || "Uncategorized"}</span><span>{formatDate(ticket.updated_at)}</span></span>
              </button>
            )) : <div className="empty-state">No tickets have been recorded yet.</div>}
          </section>
          <section className="conversation" aria-label="Ticket conversation">
            {selected ? (
              <>
                <header className="conversation-title">
                  <h2>{selected.subject || "(no subject)"}</h2>
                  <p>{selected.customer_email} · {selected.category || "Uncategorized"} · Updated {formatDate(selected.updated_at)}</p>
                  {selected.proposed_action && <div className="proposed-action"><strong>Proposed action:</strong> {selected.proposed_action}</div>}
                </header>
                {messagesLoading ? <Loading label="Loading conversation…" /> : messages.length ? messages.map((message) => (
                  <article key={message.id} className={`message-bubble ${message.direction === "out" ? "outgoing" : "incoming"}`}>
                    <div className="message-header">{message.from_address} <span>· {formatDate(message.created_at)}</span></div>
                    <div className="message-body">{message.body}</div>
                  </article>
                )) : <div className="empty-state">No messages are stored for this ticket.</div>}
              </>
            ) : <div className="empty-state">Select a ticket to read its conversation.</div>}
          </section>
        </div>
      )}
    </>
  );
}
