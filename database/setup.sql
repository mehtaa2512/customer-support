-- Bootstrap a new, empty customer_support database with the complete schema.
-- Run from any directory with:
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f database/setup.sql
--
-- Keep this as an ordered index of migrations rather than duplicating schema
-- definitions here. Existing databases should apply only unapplied migrations.
\set ON_ERROR_STOP on
\ir ../migrations/001_create_tables.sql
\ir ../migrations/002_add_resolved_ticket_status.sql
\ir ../migrations/003_create_ticket_comments.sql
\ir ../migrations/004_track_dashboard_logins.sql
