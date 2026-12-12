create table if not exists dashboard_logins (
    username text primary key,
    last_login_at timestamptz not null
);

create index if not exists messages_direction_created_at_idx
    on messages (direction, created_at desc);
