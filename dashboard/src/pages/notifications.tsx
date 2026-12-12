import { Button, PageHeader } from "@/components/ui";
import { formatDate, type NewMessageNotification } from "@/lib/types";

export function NotificationsPage({
  messages,
  onOpenTicket,
}: {
  messages: NewMessageNotification[];
  onOpenTicket: (ticketId: number) => void;
}) {
  return (
    <>
      <PageHeader
        eyebrow="INBOX UPDATES"
        title="New messages"
        description="Customer messages received since your previous login and during this session."
      />
      {messages.length ? (
        <div className="notification-list">
          {messages.map((message) => (
            <article className="notification-card" key={message.gmail_message_id}>
              <div className="notification-heading">
                <div><span className="new-message-tag">NEW</span><strong>{message.subject || "(no subject)"}</strong></div>
                <time>{formatDate(message.created_at)}</time>
              </div>
              <p className="notification-sender">{message.from_address}</p>
              <p className="notification-body">{message.body}</p>
              <div className="notification-footer">
                <span>Ticket #{message.ticket_id}</span>
                <Button variant="primary" onClick={() => onOpenTicket(message.ticket_id)}>Open ticket →</Button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <section className="panel notification-empty">
          <div className="empty-state">No new customer messages since your previous login.</div>
        </section>
      )}
    </>
  );
}
