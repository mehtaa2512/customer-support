# Customer support automation

## Local PostgreSQL database

This project uses a regular local PostgreSQL server; Supabase and its CLI are not
required. Install and start PostgreSQL for your operating system, then create the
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

Apply the schema from the repository root:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/001_create_tables.sql
```

The migration creates `events`, `tickets`, `messages`, and `knowledge_base`. The
poller records each incoming Gmail message and uses the Gmail message ID to avoid
processing it twice.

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

Open the Vite URL, usually <http://127.0.0.1:5173>. The Activity page shows
processing events, Tickets shows saved conversations, and Knowledge base edits
entries directly in local PostgreSQL. If the knowledge-base table is empty, load
the Markdown files with `./.venv/bin/python -m scripts.seed_knowledge_base`.
To serve the built React app from FastAPI at <http://127.0.0.1:8000>, run
`cd dashboard && npm run build` first.

The **Check inbox now** button contacts Gmail and runs the normal processing
pipeline; it can send replies to customers. The dashboard itself does not send
email merely by viewing activity, tickets, or knowledge-base entries.

## Knowledge base

The support policies are stored as Markdown files in `knowledge_base/`. To load
or refresh them in the local database, run:

```bash
./.venv/bin/python -m scripts.seed_knowledge_base
```

The seed script upserts entries by section and title, so rerunning it updates
existing entries instead of creating duplicates.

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
