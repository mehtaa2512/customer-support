export type SupportEvent = {
  id: number;
  gmail_message_id: string;
  status: string;
  attempts: number;
  error: string | null;
  result: Record<string, unknown> | null;
  created_at: string;
  processed_at: string | null;
};

export type Ticket = {
  id: number;
  subject: string;
  customer_email: string;
  category: string | null;
  status: string;
  proposed_action: string | null;
  updated_at: string;
  created_at: string;
};

export type Message = {
  id: number;
  direction: "in" | "out";
  from_address: string;
  body: string;
  created_at: string;
};

export type TicketComment = {
  id: number;
  ticket_id: number;
  author: string;
  body: string;
  created_at: string;
};

export type NewMessageNotification = {
  gmail_message_id: string;
  ticket_id: number;
  from_address: string;
  body: string;
  created_at: string;
  subject: string;
  customer_email: string;
};

export type Entry = {
  id: number;
  section: string;
  title: string;
  content: string;
  updated_at: string;
};

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
