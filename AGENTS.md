# Repository guidance for coding agents

Before changing code, read [`context.md`](context.md) for the architecture and [`skills.md`](skills.md) for setup and operating commands. `README.md` is the human-facing setup guide. These files are intentionally short and should be updated when behavior or setup changes.

## Project rules

- Python 3.13+, dependencies managed with `uv` from `pyproject.toml` and `uv.lock`.
- PostgreSQL is the application database. Keep SQL parameterized through psycopg; do not add Supabase dependencies.
- Every schema change needs a new, numbered SQL migration in `migrations/`. Do not rewrite migrations that may already have been applied. Update setup docs when adding one.
- Keep React dashboard changes in `dashboard/src/`; `dashboard/dist/` is generated and ignored. Build it with `npm run build` only when needed to serve the UI from FastAPI.
- Never commit `.env`, `credentials.json`, OAuth refresh tokens, API keys, or real customer email contents. `.env` and `credentials.json` are git-ignored; keep them ignored.
- Treat Gmail behavior as externally visible: `/api/poll` and the dashboard's automatic polling read Gmail, modify labels, and can send customer replies through the AI pipeline. Do not trigger live polling just to inspect code.
- Preserve escalation and resolved-ticket safeguards. Human-owned threads must not receive another automatic AI reply. Inbound email history is stored before those checks.
- The classifier and reply writer use Pydantic AI agents with structured Pydantic outputs. The reply agent reads policy from the PostgreSQL `knowledge_base`; deterministic rules in `app/ai/rules.py` and `_build_trace` in `app/ai/decide.py` can force escalation.
- Optional Langfuse tracing is configured in `app/observability.py` and enabled with `LANGFUSE_TRACING_ENABLED`. Traces can contain prompt text, customer messages, tool results, and generated replies. Keep local traces local unless data handling is explicitly reviewed; never commit Langfuse keys or trace content.
- Keep local-only paths (playground and evals) isolated from Gmail and ticket writes. Evals make model calls and can incur API costs.
- DSPy is an offline classifier experiment under `evals/`; do not route production traffic through it without a measured evaluation and an explicit implementation change. DSPy optimization makes additional model calls.
- New synthetic DSPy benchmark emails and their answer key are stored separately; never include labels/rationales in classifier input. Its comparison runner calls only the two classifiers, not the reply agent or Gmail.

## Useful entry points

- API/dashboard: `app/main.py`
- Poll coordination: `app/poller.py`
- Per-message processing: `app/pipeline.py`
- Gmail integration and MIME/thread helpers: `app/gmail.py`
- Ticket/event/knowledge-base persistence: `app/db.py`
- Admin-authored email/comment/status actions: `app/admin.py`
- AI decision flow: `app/ai/decide.py`, `classifier.py`, `agent.py`, `rules.py`, `schemas.py`
- Dashboard polling/session state: `dashboard/src/App.tsx`
- Support policies: `knowledge_base/*.md`
