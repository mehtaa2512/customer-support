# Project workflows

This is a repository workflow guide for coding agents and maintainers. It is not a vendor-specific Claude Skill package.

## Fresh local setup

1. Install Python 3.13, `uv`, Node.js/npm, and PostgreSQL. From the repository root:

   ```bash
   uv sync --all-groups
   cp .env.example .env
   createdb customer_support
   ```

2. Fill `.env` with the local `DATABASE_URL`, `OPENAI_API_KEY`, and a non-empty `DASHBOARD_PASSWORD`. For Gmail OAuth, obtain a Google OAuth desktop client, put its downloaded file at local `credentials.json`, and run:

   ```bash
   uv run python scripts/get_refresh_token.py
   ```

   Copy the printed client ID, client secret, and refresh token into the matching `GOOGLE_*` entries in `.env`. Never paste those values into source files or commit them.

3. Load `.env` into the terminal and apply the complete schema with the one-shot bootstrap script, then seed support policies:

   ```bash
   set -a; source .env; set +a
   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f database/setup.sql
   uv run python -m scripts.seed_knowledge_base
   ```

   This is for a new, empty database and creates all six tables: `events`, `tickets`, `messages`, `knowledge_base`, `ticket_comments`, and `dashboard_logins`. For an existing database, apply only migrations that have not already run.

4. Install and start the dashboard/API in separate terminals:

   ```bash
   cd dashboard && npm ci && npm run dev
   ```

   ```bash
   uv run fastapi dev app/main.py
   ```

   Open the Vite URL (normally `http://127.0.0.1:5173`). To serve a production frontend from FastAPI instead, run `cd dashboard && npm run build`, then start FastAPI and open `http://127.0.0.1:8000`.

## Run and inspect

- **Dashboard-managed polling:** sign in to the dashboard. Poll interval comes from `POLL_INTERVAL_SECONDS` (60 seconds in Python if unset; `.env.example` sets 30). Polling accesses Gmail, updates labels, invokes the AI flow, and may send email.
- **Standalone poller:** `uv run python -m app.poller`. Avoid running it alongside the UI unless you intentionally want both; the database advisory lock prevents simultaneous poll runs.
- **Health:** `GET http://127.0.0.1:8000/health` does not require dashboard login.
- **Database:** inspect `tickets`, `messages`, `events`, `knowledge_base`, `ticket_comments`, and `dashboard_logins` with `psql "$DATABASE_URL"` or a PostgreSQL GUI.
- **Check an email:** find its row in `events` by `gmail_message_id`; inspect `result`/`error`, then look for the matching `messages` row and its `ticket_id`. `skipped` means no automatic response was sent; the incoming message may still be saved, especially for escalated/resolved threads.

## Playground and evaluations

- In VS Code Jupyter, open `playground/try_pipeline.py`, run setup cells, then call `await ask_and_run()` for a fresh prompt or `await run_playground("...question...")`. No question is submitted automatically. This uses OpenAI and local PostgreSQL knowledge-base reads, but never Gmail or ticket/message writes.
- Run `uv run python -m evals.run_evals` to evaluate the 18 golden cases. This uses model API calls, not Gmail. Avoid repeated runs unless needed because they may cost money.
- Run `uv run python -m evals.run_dspy_experiment` to compare current and DSPy classifier outputs on the labeled golden cases. `uv run python -m evals.run_dspy_experiment --optimize` compiles DSPy on 12 cases and evaluates on a fixed 6-case holdout; it makes extra model calls and saves the compiled state under ignored `.local/dspy/`. This is experimental and does not change production behavior.
- Run `uv run python -m evals.run_dspy_new_benchmark` to compare both classifiers on 10 newly created synthetic threads. It makes 20 model calls. The email text and answer key are separate, and only email text is passed to the classifiers. It does not call the reply agent or access Gmail/PostgreSQL.
- Run `uv run python -m evals.run_dspy_unseen_benchmark` to compare both classifiers on 12 fresh synthetic threads not used for optimization. It makes up to 24 model calls, keeps the answer key separate, and caches predictions under ignored `.local/dspy/`. It does not access Gmail or PostgreSQL.

## Local Langfuse tracing

- The self-hosted dashboard is at `http://127.0.0.1:3000`; its data is stored in Docker volumes, separate from the support database. The local Compose checkout/config lives under git-ignored `.local/langfuse/`.
- Add the project public/secret keys and `LANGFUSE_BASE_URL=http://127.0.0.1:3000` to `.env`, then set `LANGFUSE_TRACING_ENABLED=true`. Never commit these keys.
- Start the local stack from `.local/langfuse/` with `docker-compose up -d langfuse-web langfuse-worker postgres clickhouse redis minio`; stop it with `docker-compose down` (this keeps volumes/data).
- Run one question through the playground to create a trace named `support-email-decision`. The Pydantic AI agents and KB tool calls appear in that trace; production Gmail runs group traces by internal ticket ID. Traces can include complete prompts, messages, KB results, and replies. The current base URL is localhost, but review masking and retention before using any external Langfuse deployment.

## Change checklist

- Database change: add the next numbered migration; update `context.md`, `README.md`, and setup commands as needed.
- Gmail/polling behavior: inspect `app/gmail.py`, `app/poller.py`, `app/pipeline.py`, and `app/guards.py`. Avoid live poll runs during development unless explicitly intended.
- AI behavior: inspect `app/ai/classifier.py`, `agent.py`, `decide.py`, `rules.py`, and `schemas.py`; update or add golden cases if expected classification/decision behavior changes.
- API/dashboard behavior: check `app/main.py` and matching `dashboard/src` API/types/page code. The Vite dev server proxies `/api` to FastAPI on port 8000.
- Before commit, review `git status` and `git diff`; verify no `.env`, `credentials.json`, tokens, API keys, or customer email content is staged.
