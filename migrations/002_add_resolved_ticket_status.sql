begin;

alter table tickets
    drop constraint if exists tickets_status_check;

alter table tickets
    add constraint tickets_status_check
    check (status in ('open', 'answered', 'escalated', 'resolved'));

commit;
