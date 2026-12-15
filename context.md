# Project context

## Purpose

Harbor & Pine Customer Support Automation is a local-first support-email workflow. It polls Gmail, classifies customer messages with OpenAI-backed Pydantic AI agents, consults a PostgreSQL knowledge base, decides whether to reply or escalate, and shows ticket history and controls in a React admin dashboard.

## Runtime shape

- **Backend:** Python 3.13, FastAPI, Pydantic AI, psycopg 3, Google Gmail API.
- **Database:** local PostgreSQL configured by `DATABASE_URL`.
- **Frontend:** React 18 + TypeScript + Vite in `dashboard/`.
- **AI:** `CLASSIFIER_MODEL` and `AGENT_MODEL` choose Pydantic AI model identifiers; `.env.example` currently selects `openai:gpt-6-luna` for both. `OPENAI_API_KEY` is read from `.env`/environment.
- **AI traces:** Optional Langfuse instrumentation records a parent decision trace and Pydantic AI model/tool observations. It is controlled by `LANGFUSE_TRACING_ENABLED`; the local instance is separate from application PostgreSQL.
- **Mailbox:** Gmail OAuth refresh-token credentials in `.env`; `credentials.json` is used only by the local OAuth token helper.

## Email-to-ticket flow

1. `app/main.py` exposes authenticated API routes. The dashboard calls `POST /api/poll` on its configured interval while an admin is signed in; `app/poller.py` also supports `uv run python -m app.poller` for standalone polling. A PostgreSQL advisory lock prevents overlapping poll runs.
2. `app/gmail.py` searches inbox messages without the `ai-processed` label (up to 10 per poll) and creates/uses the `ai-processed` and `needs-human` labels.
3. `app/pipeline.py:handle_message` claims each Gmail message in `events` using its unique Gmail message ID. Already handled/in-progress events return no row; failed events can be retried.
4. `process()` skips messages sent by the mailbox, self-sent messages, and automatic/list mail. Otherwise it upserts one ticket per Gmail thread and stores the incoming message in `messages`.
5. If the ticket is resolved or the Gmail thread has `needs-human`, the incoming message stays in history, the event is skipped, and no AI reply is sent.
6. Otherwise `app/ai/decide.py` runs the classifier, then (unless escalation conditions apply) the reply agent. The classifier returns a typed `Classification`; the reply agent reads relevant knowledge-base sections through tools and returns a typed `AgentReply`. Deterministic guards decide whether a drafted response can be sent or must be escalated.
7. For an AI reply, Gmail sends a threaded response and the outbound message is stored. The ticket becomes `answered` or `escalated`; event outcome is recorded.

## Ticket and event model

- One `tickets` row per `gmail_thread_id`; ticket statuses are `open`, `answered`, `escalated`, `resolved`.
- `messages` stores incoming (`in`) and outgoing (`out`) items with a unique Gmail message ID.
- `events` tracks processing by Gmail message ID; statuses are `processing`, `processed`, `skipped`, `failed`, with attempts/error/result metadata.
- Admin actions live in `app/admin.py` and dashboard endpoints in `app/main.py`: private comments, emailed replies with `answered`/`resolved` status, resolve without email, and reopen. A reopened ticket remains human-managed via `needs-human`.
- Dashboard notifications are based on inbound messages after the per-dashboard-user `last_login_at` stored in `dashboard_logins`.

## Database setup state

For a new database, run `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f database/setup.sql`; it includes migrations `001`–`004` in order and creates `events`, `tickets`, `messages`, `knowledge_base`, `ticket_comments`, and `dashboard_logins`. For an existing database, apply only migrations that have not already run. Seed PostgreSQL from `knowledge_base/*.md` using `scripts/seed_knowledge_base.py`. Knowledge-base sections are filename stems such as `paddle-boards` and `returns-and-warranty`.

## Local-only AI tools

- `playground/try_pipeline.py` runs one explicitly supplied question through the classifier/agent/decision stages. It does not connect to Gmail or write ticket/message rows, but it does call the configured model and read PostgreSQL knowledge-base entries.
- `evals/run_evals.py` evaluates the 18 golden email cases without Gmail or ticket writes. It makes model calls and can incur API costs.
- `evals/run_dspy_experiment.py` compares an experimental DSPy classifier with the production Pydantic AI classifier. Golden cases include separate `needs_human` labels because final pipeline escalation can also come from later deterministic/reply-agent rules. DSPy remains outside production.
- `evals/run_dspy_new_benchmark.py` compares both classifiers on 10 new synthetic threads; inputs in `new_benchmark_emails.py` and expected labels/rationales in `new_benchmark_labels.py` are separate. It makes 20 model calls and does not invoke the reply agent or Gmail.
- `evals/run_dspy_unseen_benchmark.py` compares both classifiers on 12 fresh synthetic threads; inputs and answer key are separate, and the answer key is used only for scoring. Its predictions are cached separately under ignored `.local/dspy/`.

See [`skills.md`](skills.md) for clone setup, run commands, and common debugging queries.
