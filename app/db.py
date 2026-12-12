from contextlib import contextmanager
from datetime import datetime
from collections.abc import Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.config import settings

POLL_ADVISORY_LOCK_ID = 0x4353504F4C4C


def connect() -> psycopg.Connection:
    return psycopg.connect(
        settings.database_url, autocommit=True, row_factory=dict_row
    )


@contextmanager
def acquire_poll_lock() -> Iterator[bool]:
    """Prevent overlapping UI/poller runs across processes using this database."""
    conn = connect()
    acquired = False
    try:
        acquired = conn.execute(
            "select pg_try_advisory_lock(%s) as acquired", (POLL_ADVISORY_LOCK_ID,)
        ).fetchone()["acquired"]
        yield acquired
    finally:
        if acquired:
            conn.execute(
                "select pg_advisory_unlock(%s)", (POLL_ADVISORY_LOCK_ID,)
            )
        conn.close()


def start_event(gmail_message_id: str) -> dict | None:
    """Claim a message, or return None if it was already handled/in progress."""
    with connect() as conn:
        return conn.execute(
            """
            insert into events (gmail_message_id) values (%s)
            on conflict (gmail_message_id) do update
              set attempts = events.attempts + 1, status = 'processing', error = null
              where events.status = 'failed'
            returning id, attempts
            """,
            (gmail_message_id,),
        ).fetchone()


def finish_event(event_id: int, status: str, result: dict) -> None:
    with connect() as conn:
        conn.execute(
            """
            update events
            set status = %s, result = %s, processed_at = now()
            where id = %s
            """,
            (status, Jsonb(result), event_id),
        )


def fail_event(event_id: int, error: str) -> None:
    with connect() as conn:
        conn.execute(
            "update events set status = 'failed', error = %s where id = %s",
            (error, event_id),
        )


def upsert_ticket(gmail_thread_id: str, customer_email: str, subject: str) -> int:
    with connect() as conn:
        row = conn.execute(
            """
            insert into tickets (gmail_thread_id, customer_email, subject)
            values (%s, %s, %s)
            on conflict (gmail_thread_id) do update set updated_at = now()
            returning id
            """,
            (gmail_thread_id, customer_email, subject),
        ).fetchone()
        return row["id"]


def update_ticket(
    ticket_id: int,
    status: str,
    category: str | None = None,
    proposed_action: str | None = None,
) -> None:
    with connect() as conn:
        conn.execute(
            """
            update tickets
            set status = %s, category = coalesce(%s, category),
                proposed_action = %s, updated_at = now()
            where id = %s
            """,
            (status, category, proposed_action, ticket_id),
        )


def save_message(
    ticket_id: int,
    gmail_message_id: str,
    direction: str,
    from_address: str,
    body: str,
) -> None:
    with connect() as conn:
        conn.execute(
            """
            insert into messages (ticket_id, gmail_message_id, direction, from_address, body)
            values (%s, %s, %s, %s, %s)
            on conflict (gmail_message_id) do nothing
            """,
            (ticket_id, gmail_message_id, direction, from_address, body),
        )


def list_sections() -> list[str]:
    with connect() as conn:
        rows = conn.execute(
            "select distinct section from knowledge_base order by section"
        ).fetchall()
        return [row["section"] for row in rows]


def get_section(section: str) -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """
            select title, content
            from knowledge_base
            where section = %s
            order by id
            """,
            (section,),
        ).fetchall()


def list_events(limit: int = 100) -> list[dict]:
    limit = max(1, min(limit, 500))
    with connect() as conn:
        return conn.execute(
            "select * from events order by id desc limit %s", (limit,)
        ).fetchall()


def list_tickets(limit: int = 100) -> list[dict]:
    limit = max(1, min(limit, 500))
    with connect() as conn:
        return conn.execute(
            "select * from tickets order by updated_at desc, id desc limit %s",
            (limit,),
        ).fetchall()


def get_ticket(ticket_id: int) -> dict | None:
    with connect() as conn:
        return conn.execute(
            "select * from tickets where id = %s", (ticket_id,)
        ).fetchone()


def list_messages(ticket_id: int) -> list[dict]:
    with connect() as conn:
        return conn.execute(
            "select * from messages where ticket_id = %s order by id", (ticket_id,)
        ).fetchall()


def list_knowledge_base() -> list[dict]:
    with connect() as conn:
        return conn.execute(
            "select * from knowledge_base order by section, id"
        ).fetchall()


def update_knowledge_base_entry(
    entry_id: int, title: str, content: str
) -> dict | None:
    with connect() as conn:
        return conn.execute(
            """
            update knowledge_base
            set title = %s, content = %s, updated_at = now()
            where id = %s
            returning *
            """,
            (title, content, entry_id),
        ).fetchone()


def resolve_ticket(ticket_id: int) -> dict | None:
    with connect() as conn:
        return conn.execute(
            """
            update tickets
            set status = 'resolved', updated_at = now()
            where id = %s
            returning *
            """,
            (ticket_id,),
        ).fetchone()


def set_admin_reply_status(ticket_id: int, status: str) -> dict | None:
    """Persist the chosen status before sending an admin reply."""
    with connect() as conn:
        return conn.execute(
            """
            update tickets set status = %s, updated_at = now()
            where id = %s and status <> 'resolved'
            returning *
            """,
            (status, ticket_id),
        ).fetchone()


def restore_ticket_status(
    ticket_id: int, previous_status: str, attempted_status: str
) -> None:
    """Restore status if Gmail rejects a reply after the chosen status was saved."""
    with connect() as conn:
        conn.execute(
            """
            update tickets set status = %s, updated_at = now()
            where id = %s and status = %s
            """,
            (previous_status, ticket_id, attempted_status),
        )


def reopen_ticket(ticket_id: int) -> dict | None:
    with connect() as conn:
        return conn.execute(
            """
            update tickets set status = 'open', updated_at = now()
            where id = %s and status = 'resolved'
            returning *
            """,
            (ticket_id,),
        ).fetchone()


def list_ticket_comments(ticket_id: int) -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """
            select id, ticket_id, author, body, created_at
            from ticket_comments
            where ticket_id = %s
            order by id
            """,
            (ticket_id,),
        ).fetchall()


def record_dashboard_login(username: str) -> dict:
    """Return inbound messages since the previous login, then advance the marker."""
    with connect() as conn:
        with conn.transaction():
            previous = conn.execute(
                "select last_login_at from dashboard_logins where username = %s for update",
                (username,),
            ).fetchone()
            now = conn.execute("select now() as current_time").fetchone()["current_time"]
            new_messages = []
            if previous is not None:
                new_messages = conn.execute(
                    """
                    select m.gmail_message_id, m.ticket_id, m.from_address,
                           m.body, m.created_at, t.subject, t.customer_email
                    from messages m
                    join tickets t on t.id = m.ticket_id
                    where m.direction = 'in'
                      and m.created_at > %s
                      and m.created_at <= %s
                    order by m.created_at desc, m.id desc
                    """,
                    (previous["last_login_at"], now),
                ).fetchall()
            conn.execute(
                """
                insert into dashboard_logins (username, last_login_at)
                values (%s, %s)
                on conflict (username) do update
                  set last_login_at = excluded.last_login_at
                """,
                (username, now),
            )
            return {
                "previous_login_at": previous["last_login_at"] if previous else None,
                "logged_in_at": now,
                "new_messages": new_messages,
            }


def list_inbound_messages_since(since: datetime) -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """
            select m.gmail_message_id, m.ticket_id, m.from_address,
                   m.body, m.created_at, t.subject, t.customer_email
            from messages m
            join tickets t on t.id = m.ticket_id
            where m.direction = 'in' and m.created_at >= %s
            order by m.created_at desc, m.id desc
            """,
            (since,),
        ).fetchall()


def add_ticket_comment(ticket_id: int, author: str, body: str) -> dict | None:
    with connect() as conn:
        return conn.execute(
            """
            insert into ticket_comments (ticket_id, author, body)
            select id, %s, %s from tickets
            where id = %s and status <> 'resolved'
            returning id, ticket_id, author, body, created_at
            """,
            (author, body, ticket_id),
        ).fetchone()
