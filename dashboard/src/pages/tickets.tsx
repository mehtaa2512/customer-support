import { useCallback, useEffect, useState } from "react";
import { StatusBadge } from "@/components/status-badge";
import { Button, ErrorMessage, Loading, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, type Message, type Ticket, type TicketComment } from "@/lib/types";

type ComposerMode = "email" | "comment";
type ReplyStatus = "answered" | "resolved";

export function TicketsPage({
  initialTicketId = null,
  onTicketSelected,
}: {
  initialTicketId?: number | null;
  onTicketSelected?: () => void;
}) {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(initialTicketId);
  const [messages, setMessages] = useState<Message[]>([]);
  const [comments, setComments] = useState<TicketComment[]>([]);
  const [loading, setLoading] = useState(true);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [messageRefresh, setMessageRefresh] = useState(0);
  const [mode, setMode] = useState<ComposerMode>("email");
  const [replyStatus, setReplyStatus] = useState<ReplyStatus>("answered");
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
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
    const refreshAfterPoll = () => {
      void loadTickets();
      setMessageRefresh((value) => value + 1);
    };
    window.addEventListener("dashboard-poll-complete", refreshAfterPoll);
    return () => window.removeEventListener("dashboard-poll-complete", refreshAfterPoll);
  }, [loadTickets]);

  useEffect(() => {
    if (initialTicketId !== null) setSelectedId(initialTicketId);
  }, [initialTicketId]);

  useEffect(() => {
    if (selectedId === null) {
      setMessages([]);
      setComments([]);
      return;
    }
    let active = true;
    setMessagesLoading(true);
    Promise.all([
      api<Message[]>(`/tickets/${selectedId}/messages`),
      api<TicketComment[]>(`/tickets/${selectedId}/comments`),
    ])
      .then(([messageRows, commentRows]) => {
        if (active) {
          setMessages(messageRows);
          setComments(commentRows);
        }
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Could not load the ticket history.");
      })
      .finally(() => { if (active) setMessagesLoading(false); });
    return () => { active = false; };
  }, [selectedId, messageRefresh]);

  const selected = tickets.find((ticket) => ticket.id === selectedId) ?? null;

  async function sendEmail() {
    if (!selected || !draft.trim()) return;
    const targetStatus = replyStatus;
    const statusText = targetStatus === "resolved" ? "resolved" : "answered";
    if (!window.confirm(`Send this email to ${selected.customer_email} and set the ticket to ${statusText}?`)) return;
    setBusy(true);
    setError("");
    try {
      const updated = await api<Ticket>(`/tickets/${selected.id}/reply`, {
        method: "POST",
        body: JSON.stringify({ body: draft.trim(), status: targetStatus }),
      });
      setTickets((current) => current.map((ticket) => ticket.id === updated.id ? updated : ticket));
      setDraft("");
      setMessageRefresh((value) => value + 1);
      window.dispatchEvent(new CustomEvent("dashboard-toast", {
        detail: `Email sent. Ticket marked ${statusText}.`,
      }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not send the email.");
    } finally {
      setBusy(false);
    }
  }

  async function addComment() {
    if (!selected || !draft.trim()) return;
    setBusy(true);
    setError("");
    try {
      const comment = await api<TicketComment>(`/tickets/${selected.id}/comments`, {
        method: "POST",
        body: JSON.stringify({ body: draft.trim() }),
      });
      setComments((current) => [...current, comment]);
      setDraft("");
      window.dispatchEvent(new CustomEvent("dashboard-toast", {
        detail: "Internal comment saved. No email was sent.",
      }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save the comment.");
    } finally {
      setBusy(false);
    }
  }

  async function resolveWithoutReply() {
    if (!selected) return;
    if (!window.confirm("Mark this ticket resolved without sending an email?")) return;
    setBusy(true);
    setError("");
    try {
      const updated = await api<Ticket>(`/tickets/${selected.id}/resolve`, { method: "POST" });
      setTickets((current) => current.map((ticket) => ticket.id === updated.id ? updated : ticket));
      window.dispatchEvent(new CustomEvent("dashboard-toast", {
        detail: "Ticket marked resolved. No email was sent.",
      }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not resolve this ticket.");
    } finally {
      setBusy(false);
    }
  }

  async function reopenTicket() {
    if (!selected) return;
    if (!window.confirm("Reopen this ticket for admin follow-up? The automatic email responder will remain disabled for this thread.")) return;
    setBusy(true);
    setError("");
    try {
      const updated = await api<Ticket>(`/tickets/${selected.id}/reopen`, { method: "POST" });
      setTickets((current) => current.map((ticket) => ticket.id === updated.id ? updated : ticket));
      setMode("email");
      setReplyStatus("answered");
      setMessageRefresh((value) => value + 1);
      window.dispatchEvent(new CustomEvent("dashboard-toast", { detail: "Ticket reopened for admin follow-up." }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not reopen the ticket.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="CUSTOMER CONVERSATIONS"
        title="Tickets"
        description="Read conversations, add internal comments, and manage ticket status."
        actions={<Button onClick={() => { void loadTickets(); setMessageRefresh((value) => value + 1); }}>Refresh list</Button>}
      />
      <ErrorMessage message={error} />
      {loading ? <Loading label="Loading tickets…" /> : (
        <div className="tickets-layout">
          <section className="ticket-list" aria-label="Tickets">
            {tickets.length ? tickets.map((ticket) => (
              <button
                key={ticket.id}
                className={`ticket-row ${ticket.id === selectedId ? "selected" : ""}`}
                onClick={() => {
                  setSelectedId(ticket.id);
                  onTicketSelected?.();
                  setDraft("");
                  setMode("email");
                  setReplyStatus("answered");
                  setError("");
                }}
              >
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
                  <div className="conversation-heading-row"><h2>{selected.subject || "(no subject)"}</h2><StatusBadge status={selected.status} /></div>
                  <p>{selected.customer_email} · {selected.category || "Uncategorized"} · Updated {formatDate(selected.updated_at)}</p>
                  {selected.proposed_action && <div className="proposed-action"><strong>Proposed action:</strong> {selected.proposed_action}</div>}
                </header>

                {messagesLoading ? <Loading label="Loading conversation…" /> : messages.length ? messages.map((message) => (
                  <article key={message.id} className={`message-bubble ${message.direction === "out" ? "outgoing" : "incoming"}`}>
                    <div className="message-header">{message.from_address} <span>· {formatDate(message.created_at)}</span></div>
                    <div className="message-body">{message.body}</div>
                  </article>
                )) : <div className="empty-state">No messages are stored for this ticket.</div>}

                <section className="internal-comments">
                  <div className="comments-heading"><h3>Internal comments</h3><span>Visible to admins only</span></div>
                  {comments.length ? comments.map((comment) => (
                    <article className="comment-card" key={comment.id}>
                      <div className="comment-meta"><strong>{comment.author}</strong><span>{formatDate(comment.created_at)}</span></div>
                      <p>{comment.body}</p>
                    </article>
                  )) : <p className="no-comments">No internal comments yet.</p>}
                </section>

                {selected.status === "resolved" ? (
                  <section className="resolved-note">
                    <div><strong>Resolved</strong><p>This ticket is closed. New messages stay in its history and won’t get an automatic reply.</p></div>
                    <Button variant="primary" disabled={busy} onClick={reopenTicket}>{busy ? "Reopening…" : "Reopen ticket"}</Button>
                  </section>
                ) : (
                  <section className="admin-resolution">
                    <div className="composer-tabs" role="tablist" aria-label="Admin action">
                      <button type="button" role="tab" aria-selected={mode === "email"} className={mode === "email" ? "active" : ""} onClick={() => setMode("email")}>Email customer</button>
                      <button type="button" role="tab" aria-selected={mode === "comment"} className={mode === "comment" ? "active" : ""} onClick={() => setMode("comment")}>Internal comment</button>
                    </div>
                    <label htmlFor="admin-draft">{mode === "email" ? `Email to ${selected.customer_email}` : "Comment for admins"}</label>
                    <textarea
                      id="admin-draft"
                      value={draft}
                      maxLength={50000}
                      placeholder={mode === "email" ? "Write your reply…" : "Add an internal note…"}
                      onChange={(event) => setDraft(event.target.value)}
                    />
                    <div className="admin-actions">
                      {mode === "email" ? (
                        <>
                          <label className="status-select-label" htmlFor="reply-status">After sending</label>
                          <select id="reply-status" value={replyStatus} onChange={(event) => setReplyStatus(event.target.value as ReplyStatus)}>
                            <option value="answered">Answered — keep active</option>
                            <option value="resolved">Resolved — close ticket</option>
                          </select>
                          <Button variant="primary" disabled={busy || !draft.trim()} onClick={sendEmail}>{busy ? "Sending…" : "Send email"}</Button>
                        </>
                      ) : (
                        <Button variant="primary" disabled={busy || !draft.trim()} onClick={addComment}>{busy ? "Saving…" : "Add internal comment"}</Button>
                      )}
                      <Button disabled={busy} onClick={resolveWithoutReply}>Resolve without email</Button>
                    </div>
                    <p className="admin-action-hint">Internal comments are never emailed. Sending an email keeps this thread under admin control.</p>
                  </section>
                )}
              </>
            ) : <div className="empty-state">Select a ticket to read its conversation.</div>}
          </section>
        </div>
      )}
    </>
  );
}
