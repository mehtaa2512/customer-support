"""Optional Langfuse instrumentation for the AI decision pipeline."""

import logging
import os
from contextlib import nullcontext

from app.config import settings

logger = logging.getLogger(__name__)
_langfuse_client = None


def configure_langfuse() -> None:
    """Instrument Pydantic AI agents when local Langfuse tracing is enabled."""
    global _langfuse_client

    if not settings.langfuse_tracing_enabled:
        return
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        raise RuntimeError(
            "LANGFUSE_TRACING_ENABLED is true but Langfuse API keys are missing"
        )

    from langfuse import get_client
    from pydantic_ai import Agent

    os.environ.setdefault("LANGFUSE_BASE_URL", settings.langfuse_base_url)
    os.environ.setdefault(
        "LANGFUSE_TRACING_ENVIRONMENT", settings.langfuse_tracing_environment
    )
    _langfuse_client = get_client()
    Agent.instrument_all()
    logger.info("Langfuse tracing enabled for %s", settings.langfuse_base_url)


def trace_workflow(name: str):
    """Decorate a workflow as a trace only when Langfuse is enabled."""

    def decorate(function):
        if not settings.langfuse_tracing_enabled:
            return function
        from langfuse import observe

        return observe(name=name)(function)

    return decorate


def trace_session(session_id: str):
    """Group related decision traces under a ticket without identifying a customer."""
    if not settings.langfuse_tracing_enabled:
        return nullcontext()

    from langfuse import propagate_attributes

    return propagate_attributes(
        session_id=session_id,
        tags=["customer-support"],
        environment=settings.langfuse_tracing_environment,
    )


def flush_langfuse() -> None:
    """Flush background trace export for short-lived runs and API shutdown."""
    if _langfuse_client is not None:
        try:
            _langfuse_client.flush()
        except Exception:
            logger.exception("Could not flush Langfuse traces")
