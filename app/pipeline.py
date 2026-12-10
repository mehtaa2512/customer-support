import logging
from email.utils import parseaddr

from app import db
from app.gmail import PROCESSED_LABEL, Gmail, get_body, get_headers

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


def handle_message(gmail: Gmail, message_id: str) -> None:
    event = db.start_event(message_id)
    if event is None:
        gmail.add_label(message_id, PROCESSED_LABEL)
        return

    try:
        message = gmail.get_message(message_id)
        headers = get_headers(message)
        sender = parseaddr(headers.get("from", ""))[1]
        subject = headers.get("subject", "")
        ticket_id = db.upsert_ticket(message["threadId"], sender, subject)
        db.save_message(ticket_id, message_id, "in", sender, get_body(message))

        gmail.add_label(message_id, PROCESSED_LABEL)
        result = {"action": "saved"}
        db.finish_event(event["id"], "processed", result)
        logger.info("Saved message %s from %s: %s", message_id, sender, subject)
    except Exception as error:
        db.fail_event(event["id"], str(error))
        if event["attempts"] >= MAX_ATTEMPTS:
            # Stop retrying messages that have failed repeatedly.
            gmail.add_label(message_id, PROCESSED_LABEL)
        raise
