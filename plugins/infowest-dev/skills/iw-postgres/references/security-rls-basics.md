---
title: Enable Row Level Security for Multi-Tenant Data
impact: CRITICAL
impactDescription: Database-enforced tenant isolation, prevent data leaks
tags: rls, row-level-security, multi-tenant, security
---

## Enable Row Level Security for Multi-Tenant Data

Row Level Security (RLS) enforces data access at the database level, ensuring users only see their own data.

**Incorrect (application-level filtering only):**

```sql
-- Relying only on application to filter
select * from orders where tenant_id = $current_tenant_id;

-- Bug or bypass means all data is exposed!
select * from orders;  -- Returns ALL orders
```

**Correct (database-enforced RLS):**

```sql
-- Enable RLS on the table
alter table orders enable row level security;

-- Policy: tenant context set per transaction by the application
-- (missing_ok = true, so an unset value returns null and matches nothing)
create policy orders_tenant_policy on orders
  for all
  using (tenant_id = current_setting('app.tenant_id', true)::bigint)
  with check (tenant_id = current_setting('app.tenant_id', true)::bigint);

-- Force RLS even for the table owner
alter table orders force row level security;

-- Application sets tenant context, then queries, all in one transaction
begin;
set local app.tenant_id = '42';  -- or: select set_config('app.tenant_id', '42', true);
select * from orders;  -- Only returns orders for tenant 42
commit;
```

Set the context with `set local` / `set_config(..., true)` inside the transaction, not a session-level `set`. Under PgBouncer transaction pooling (the default in `conn-pooling.md`), a session-level `set` stays on the backend and the next client on that backend inherits tenant 42, while this client's later statements may land on a backend with no setting and see nothing. Transaction-scoped settings are discarded at commit/rollback.

Policy tied to the database role instead of a session variable:

```sql
-- One database role per user or service; policy matches on session_user
create policy orders_role_policy on orders
  for select
  to app_users
  using (owner_role = session_user);
```

Reference: [Row Level Security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
