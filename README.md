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
