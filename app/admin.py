from email.utils import parseaddr

from app import db
from app.gmail import ESCALATED_LABEL, Gmail, get_headers


class TicketNotFoundError(Exception):
    pass


class TicketResolvedError(Exception):
    pass


class CustomerMessageNotFoundError(Exception):
    pass


class TicketNotResolvedError(Exception):
    pass


def _latest_customer_message(thread: dict, own_address: str) -> dict | None:
    messages = sorted(
        thread.get("messages", []),
        key=lambda message: int(message.get("internalDate", 0)),
    )
    for message in reversed(messages):
        sender = parseaddr(get_headers(message).get("from", ""))[1]
        if sender and sender.casefold() != own_address.casefold():
            return message
    return None


def send_customer_reply(ticket_id: int, body: str, new_status: str) -> dict:
    """Send a human-authored reply and apply its selected active-ticket status."""
    ticket = db.get_ticket(ticket_id)
    if ticket is None:
        raise TicketNotFoundError
    previous_status = ticket["status"]
    if previous_status == "resolved":
        raise TicketResolvedError

    text = body.strip()
    if not text:
        raise ValueError("Reply text cannot be empty")

    gmail = Gmail()
    thread = gmail.get_thread(ticket["gmail_thread_id"])
    customer_message = _latest_customer_message(thread, gmail.address)
    if customer_message is None:
        raise CustomerMessageNotFoundError

    # Commit the selected status before sending. A database/schema error must
    # stop here, before Gmail sends anything.
    updated = db.set_admin_reply_status(ticket_id, new_status)
    if updated is None:
        raise TicketResolvedError

    try:
        # Keep manually handled threads out of the automatic reply path.
        gmail.add_label(customer_message["id"], ESCALATED_LABEL)
        sent = gmail.send_reply(customer_message, text)
    except Exception:
        db.restore_ticket_status(ticket_id, previous_status, new_status)
        raise

    db.save_message(ticket_id, sent["id"], "out", gmail.address, text)
    return db.get_ticket(ticket_id) or updated


def resolve_without_reply(ticket_id: int) -> dict:
    """Resolve a ticket without contacting the customer."""
    ticket = db.resolve_ticket(ticket_id)
    if ticket is None:
        raise TicketNotFoundError
    return ticket


def reopen_ticket(ticket_id: int) -> dict:
    """Reopen a resolved ticket for admin follow-up without re-enabling AI replies."""
    ticket = db.get_ticket(ticket_id)
    if ticket is None:
        raise TicketNotFoundError
    if ticket["status"] != "resolved":
        raise TicketNotResolvedError

    gmail = Gmail()
    thread = gmail.get_thread(ticket["gmail_thread_id"])
    messages = sorted(
        thread.get("messages", []),
        key=lambda message: int(message.get("internalDate", 0)),
    )
    if not messages:
        raise CustomerMessageNotFoundError

    # Marking the thread human-owned before reopening prevents the poller from
    # sending an automatic reply to its next customer message.
    gmail.add_label(messages[-1]["id"], ESCALATED_LABEL)
    updated = db.reopen_ticket(ticket_id)
    if updated is None:
        raise TicketNotResolvedError
    return updated
