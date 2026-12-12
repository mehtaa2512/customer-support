create table if not exists ticket_comments (
    id bigint generated always as identity primary key,
    ticket_id bigint not null references tickets (id) on delete cascade,
    author text not null,
    body text not null,
    created_at timestamptz not null default now()
);

create index if not exists ticket_comments_ticket_id_idx
    on ticket_comments (ticket_id, id);
