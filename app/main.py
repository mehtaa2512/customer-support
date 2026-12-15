import secrets
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import db
from app import admin as admin_actions
from app.config import settings
from app.poller import poll_once
from app.observability import flush_langfuse


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    flush_langfuse()


app = FastAPI(title="AI customer support", lifespan=lifespan)
logger = logging.getLogger(__name__)
security = HTTPBasic(auto_error=False)


def require_login(
    credentials: HTTPBasicCredentials | None = Depends(security),
) -> None:
    valid = (
        credentials is not None
        and bool(settings.dashboard_password)
        and secrets.compare_digest(
            credentials.username.encode(), settings.dashboard_username.encode()
        )
        and secrets.compare_digest(
            credentials.password.encode(), settings.dashboard_password.encode()
        )
    )
    if not valid:
        raise HTTPException(status_code=401, detail="Wrong username or password")


class EntryUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)


class AdminReply(BaseModel):
    body: str = Field(min_length=1, max_length=50_000)
    status: Literal["answered", "resolved"] = "answered"


class AdminComment(BaseModel):
    body: str = Field(min_length=1, max_length=20_000)


api = APIRouter(prefix="/api", dependencies=[Depends(require_login)])


@api.get("/login")
def login() -> dict[str, bool]:
    return {"ok": True}


@api.post("/login")
def record_login() -> dict:
    return db.record_dashboard_login(settings.dashboard_username)


@api.get("/dashboard-config")
def dashboard_config() -> dict[str, int]:
    return {"poll_interval_seconds": max(10, settings.poll_interval_seconds)}


@api.get("/notifications")
def notifications(since: datetime) -> list[dict]:
    return db.list_inbound_messages_since(since)


@api.get("/events")
def events(limit: int = Query(default=100, ge=1, le=500)) -> list[dict]:
    return db.list_events(limit)


@api.get("/tickets")
def tickets(limit: int = Query(default=100, ge=1, le=500)) -> list[dict]:
    return db.list_tickets(limit)


@api.get("/tickets/{ticket_id}/messages")
def ticket_messages(ticket_id: int) -> list[dict]:
    return db.list_messages(ticket_id)


@api.get("/tickets/{ticket_id}/comments")
def ticket_comments(ticket_id: int) -> list[dict]:
    if db.get_ticket(ticket_id) is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return db.list_ticket_comments(ticket_id)


@api.post("/tickets/{ticket_id}/comments")
def add_ticket_comment(ticket_id: int, comment: AdminComment) -> dict:
    body = comment.body.strip()
    if not body:
        raise HTTPException(status_code=422, detail="Comment cannot be empty")
    ticket = db.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if ticket["status"] == "resolved":
        raise HTTPException(status_code=409, detail="Reopen the ticket before adding a comment")
    saved = db.add_ticket_comment(ticket_id, settings.dashboard_username, body)
    if saved is None:
        raise HTTPException(status_code=409, detail="Ticket is resolved")
    return saved


@api.post("/tickets/{ticket_id}/reply")
def admin_reply(ticket_id: int, reply: AdminReply) -> dict:
    if not reply.body.strip():
        raise HTTPException(status_code=422, detail="Reply text cannot be empty")
    try:
        return admin_actions.send_customer_reply(ticket_id, reply.body, reply.status)
    except admin_actions.TicketNotFoundError:
        raise HTTPException(status_code=404, detail="Ticket not found") from None
    except admin_actions.TicketResolvedError:
        raise HTTPException(
            status_code=409, detail="Reopen the ticket before replying"
        ) from None
    except admin_actions.CustomerMessageNotFoundError:
        raise HTTPException(
            status_code=409, detail="Could not find a customer message to reply to"
        ) from None
    except Exception as error:
        logger.exception("Admin reply failed for ticket %s", ticket_id)
        raise HTTPException(
            status_code=502,
            detail=(
                "Could not complete the reply. Check Gmail and the ticket history "
                "before trying again."
            ),
        ) from error


@api.post("/tickets/{ticket_id}/reply-and-resolve")
def admin_reply_and_resolve(ticket_id: int, reply: AdminReply) -> dict:
    """Keep the old dashboard endpoint working for clients that still call it."""
    try:
        return admin_actions.send_customer_reply(ticket_id, reply.body, "resolved")
    except admin_actions.TicketNotFoundError:
        raise HTTPException(status_code=404, detail="Ticket not found") from None
    except admin_actions.TicketResolvedError:
        raise HTTPException(status_code=409, detail="Reopen the ticket before replying") from None
    except admin_actions.CustomerMessageNotFoundError:
        raise HTTPException(status_code=409, detail="Could not find a customer message to reply to") from None
    except Exception as error:
        logger.exception("Admin reply failed for ticket %s", ticket_id)
        raise HTTPException(status_code=502, detail="Could not complete the reply. Check Gmail and the ticket history before trying again.") from error


@api.post("/tickets/{ticket_id}/resolve")
def resolve_ticket(ticket_id: int) -> dict:
    try:
        return admin_actions.resolve_without_reply(ticket_id)
    except admin_actions.TicketNotFoundError:
        raise HTTPException(status_code=404, detail="Ticket not found") from None


@api.post("/tickets/{ticket_id}/reopen")
def reopen_ticket(ticket_id: int) -> dict:
    try:
        return admin_actions.reopen_ticket(ticket_id)
    except admin_actions.TicketNotFoundError:
        raise HTTPException(status_code=404, detail="Ticket not found") from None
    except admin_actions.TicketNotResolvedError:
        raise HTTPException(status_code=409, detail="Only resolved tickets can be reopened") from None
    except admin_actions.CustomerMessageNotFoundError:
        raise HTTPException(status_code=409, detail="Could not find a Gmail message to label") from None
    except Exception as error:
        logger.exception("Ticket reopen failed for ticket %s", ticket_id)
        raise HTTPException(status_code=502, detail="Could not reopen the ticket in Gmail and Postgres") from error


@api.get("/knowledge-base")
def knowledge_base() -> list[dict]:
    return db.list_knowledge_base()


@api.put("/knowledge-base/{entry_id}")
def update_entry(entry_id: int, update: EntryUpdate) -> dict:
    title = update.title.strip()
    content = update.content.strip()
    if not title or not content:
        raise HTTPException(status_code=422, detail="Title and content are required")
    entry = db.update_knowledge_base_entry(entry_id, title, content)
    if entry is None:
        raise HTTPException(status_code=404, detail="Knowledge-base entry not found")
    return entry


@api.post("/poll")
def poll() -> dict[str, int | bool]:
    messages = poll_once()
    return {
        "messages": messages or 0,
        "already_running": messages is None,
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(api)

# Serve the dashboard after registering API routes so it cannot shadow them.
dashboard = Path(__file__).resolve().parent.parent / "dashboard" / "dist"
if dashboard.exists():
    app.mount("/", StaticFiles(directory=dashboard, html=True), name="dashboard")
