# Customer support automation

For coding-agent orientation, read [`AGENTS.md`](AGENTS.md), [`context.md`](context.md), and [`skills.md`](skills.md). Claude Code also reads [`CLAUDE.md`](CLAUDE.md), which points to the shared guidance.

## Local PostgreSQL database

This project uses a regular local PostgreSQL server; Install and start PostgreSQL for your operating system, then create the
development database:

```bash
createdb customer_support
```

Copy `.env.example` to `.env`. The example `DATABASE_URL` uses your local system
PostgreSQL user. If your server requires a username or password, update the URL,
for example:

```dotenv
DATABASE_URL=postgresql://YOUR_USER:YOUR_PASSWORD@localhost:5432/customer_support
```

Load the local values into your terminal before running the database command:

```bash
set -a; source .env; set +a
```

For a **new, empty database**, create every application table by running the
bootstrap script from the repository root:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f database/setup.sql
```

The script applies all migrations in order. It creates these tables:

- `events` — processing status and attempts for each Gmail message
- `tickets` — one support ticket per Gmail thread
- `messages` — incoming and outgoing messages linked to tickets
- `knowledge_base` — support policy entries
- `ticket_comments` — private admin comments on tickets
- `dashboard_logins` — last-login timestamps used for new-message notifications

The poller uses each Gmail message ID to avoid processing it twice. The bootstrap
script is for a fresh database; for an existing database, apply only migrations
that have not already run. The individual migration files are the schema source
of truth, and `database/setup.sql` includes each one in order.

## Local dashboard

The dashboard is served by FastAPI and reads and updates the same local
PostgreSQL database configured by `DATABASE_URL`. Set a private dashboard login
in your ignored `.env` file before starting the API:

```dotenv
DASHBOARD_USERNAME=admin
DASHBOARD_PASSWORD=choose-a-long-local-password
```

Install the frontend dependencies once:

```bash
cd dashboard && npm install
```

Run the API and React development server in separate terminals:

```bash
./.venv/bin/fastapi dev app/main.py
```

```bash
cd dashboard && npm run dev
```

Open the Vite URL, usually <http://127.0.0.1:5173>. While the dashboard is open
and you are signed in, it checks Gmail automatically at `POLL_INTERVAL_SECONDS`
(60 seconds by default). The Activity page shows processing events, Tickets
shows saved conversations, Knowledge base edits entries directly in local
PostgreSQL, and New messages highlights customer messages since your previous
login. If the knowledge-base table is empty, load the Markdown files with
`./.venv/bin/python -m scripts.seed_knowledge_base`.
To serve the built React app from FastAPI at <http://127.0.0.1:8000>, run
`cd dashboard && npm run build` first.

Automatic inbox checks contact Gmail and run the normal processing pipeline;
they can send replies to customers. Stop the separate terminal poller when using
the dashboard scheduler. A PostgreSQL advisory lock prevents overlapping poll
runs if another poll request is already active.

Admins can add private comments, send customer emails and set a ticket to
`answered` or `resolved`, resolve without sending an email, and reopen resolved
tickets. Reopened threads remain human-managed. Inbound messages on resolved
threads are saved to the ticket history and skipped by the AI pipeline, so no
automatic follow-up reply is sent.

## Knowledge base

The support policies are stored as Markdown files in `knowledge_base/`. To load
or refresh them in the local database, run:

```bash
./.venv/bin/python -m scripts.seed_knowledge_base
```

The seed script upserts entries by section and title, so rerunning it updates
existing entries instead of creating duplicates.

## Local Langfuse tracing

The project can send Pydantic AI traces to a local Langfuse instance. Add the
project API keys from **Project Settings → API Keys** to the git-ignored `.env`
file, set `LANGFUSE_BASE_URL=http://127.0.0.1:3000`, and enable tracing with
`LANGFUSE_TRACING_ENABLED=true`. The classifier, reply agent, and knowledge-base
tool calls appear under a `support-email-decision` trace. The playground flushes
each trace after a run so it appears promptly.

Traces can contain full email text, model output, and knowledge-base results.
Keep this destination local for now, and use the playground to learn the trace
view before allowing production mailbox traffic to generate traces.

## OpenAI models

Add your API key to the local, git-ignored `.env` file:

```dotenv
OPENAI_API_KEY=your-key
CLASSIFIER_MODEL=openai:gpt-6-luna
AGENT_MODEL=openai:gpt-6-luna
```

The classifier and agent both use GPT-6 Luna to keep model costs low. The agent
reads relevant knowledge-base sections and drafts the response. Python rules
make the final reply-or-escalate decision.

## AI evaluations

The 18 golden cases in `evals/golden_emails.py` check the expected topic and
reply-or-escalate action. Run them with:

```bash
./.venv/bin/python -m evals.run_evals
```

This makes OpenAI API calls for the cases and reads the local knowledge base,
but it does not connect to Gmail or send messages. Importing the eval module
does not run the cases.

## AI playground

Open `playground/try_pipeline.py` in VS Code and run its setup cells in the
Jupyter Interactive Window. Then run `await ask_and_run()` in a new cell to enter
a fresh question, or call `await run_playground("Your question")`. It displays
the classifier output, agent draft (when used), and final Python decision. No
question runs automatically. It calls OpenAI and reads knowledge-base entries
from Postgres, but does not contact Gmail or save tickets/messages.
