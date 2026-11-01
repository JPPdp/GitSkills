---
title: Use Advisory Locks for Application-Level Locking
impact: MEDIUM
impactDescription: Efficient coordination without row-level lock overhead
tags: advisory-locks, coordination, application-locks
---

## Use Advisory Locks for Application-Level Locking

Advisory locks provide application-level coordination without requiring database rows to lock.

**Incorrect (creating rows just for locking):**

```sql
-- Creating dummy rows to lock on
create table resource_locks (
  resource_name text primary key
);

insert into resource_locks values ('report_generator');

-- Lock by selecting the row
select * from resource_locks where resource_name = 'report_generator' for update;
```

**Correct (advisory locks):**

```sql
-- Transaction-level lock (released on commit/rollback); safe behind PgBouncer
begin;
select pg_advisory_xact_lock(hashtext('daily_report'));
-- ... do work ...
commit;  -- Lock automatically released

-- Session-level advisory lock (released on disconnect or unlock).
-- Session-mode or direct connections only: under PgBouncer transaction pooling
-- the unlock can land on a different backend and the lock is orphaned until
-- that server connection closes (see conn-pooling.md).
select pg_advisory_lock(hashtext('report_generator'));
-- ... do exclusive work ...
select pg_advisory_unlock(hashtext('report_generator'));
```

Try-lock for non-blocking operations:

```sql
-- Returns immediately with true/false instead of waiting
begin;
select pg_try_advisory_xact_lock(hashtext('resource_name'));

-- Use in application
if (acquired) {
  -- Do work
  commit;  -- lock released here
} else {
  -- Skip or retry later
  rollback;
}
```

`pg_try_advisory_lock` is the session-level form; the same pooling caveat applies.

Reference: [Advisory Locks](https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS)
