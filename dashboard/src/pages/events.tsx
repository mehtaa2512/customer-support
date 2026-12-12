import { useCallback, useEffect, useState } from "react";
import { StatusBadge } from "@/components/status-badge";
import { Button, ErrorMessage, Loading, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, type SupportEvent, type Ticket } from "@/lib/types";

export function EventsPage() {
  const [events, setEvents] = useState<SupportEvent[]>([]);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const [eventRows, ticketRows] = await Promise.all([
        api<SupportEvent[]>("/events"),
        api<Ticket[]>("/tickets"),
      ]);
      setEvents(eventRows);
      setTickets(ticketRows);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load events.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const refreshAfterPoll = () => { void load(); };
    window.addEventListener("dashboard-poll-complete", refreshAfterPoll);
    return () => window.removeEventListener("dashboard-poll-complete", refreshAfterPoll);
  }, [load]);

  const failed = events.filter((event) => event.status === "failed").length;
  const escalated = tickets.filter((ticket) => ticket.status === "escalated").length;

  return (
    <>
      <PageHeader
        eyebrow="INBOX OPERATIONS"
        title="Activity"
        description="Recent email processing. Inbox checks run automatically while you’re signed in."
      />
      <ErrorMessage message={error} />
      <div className="stats-grid">
        <StatCard label="Events shown" value={loading ? "—" : events.length} foot="Most recent 100 records" />
        <StatCard label="Needs attention" value={loading ? "—" : failed} foot="Failed processing events" />
        <StatCard label="Escalated tickets" value={loading ? "—" : escalated} foot="Waiting for a colleague" />
      </div>
      <section className="panel">
        <div className="panel-heading"><h2>Recent events</h2><Button onClick={() => void load()}>Refresh</Button></div>
        {loading ? <Loading label="Loading activity…" /> : (
          <div className="table-scroll">
            <table>
              <thead><tr><th>Message ID</th><th>Status</th><th>Attempts</th><th>Error</th><th>Created</th></tr></thead>
              <tbody>
                {events.length ? events.map((event) => (
                  <tr key={event.id}>
                    <td className="message-id">{event.gmail_message_id}</td>
                    <td><StatusBadge status={event.status} /></td>
                    <td>{event.attempts}</td>
                    <td className="error-cell">{event.error || "—"}</td>
                    <td className="nowrap">{formatDate(event.created_at)}</td>
                  </tr>
                )) : <tr><td className="empty-cell" colSpan={5}>No events yet. New email activity will appear here.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function StatCard({ label, value, foot }: { label: string; value: string | number; foot: string }) {
  return <article className="stat-card"><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="stat-foot">{foot}</div></article>;
}
