---
title: Optimize RLS Policies for Performance
impact: HIGH
impactDescription: 5-10x faster RLS queries with proper patterns
tags: rls, performance, security, optimization
---

## Optimize RLS Policies for Performance

Poorly written RLS policies can cause severe performance issues. Use scalar subqueries, indexes, and role targeting strategically.

**Incorrect (function called for every row):**

```sql
create policy orders_policy on orders
  using (current_setting('app.tenant_id', true)::bigint = tenant_id);
  -- current_setting() evaluated per row

-- With 1M rows, the function is called 1M times
```

**Correct (wrap stable functions in a scalar subquery):**

```sql
create policy orders_policy on orders
  using ((select current_setting('app.tenant_id', true)::bigint) = tenant_id);
  -- Evaluated once per statement as an initplan, result reused

-- 100x+ faster on large tables
```

Use security definer helper functions for complex checks, marked stable:

```sql
-- Runs as definer (bypasses RLS on team_members); stable lets the planner optimize it
-- within a statement, but it still evaluates per row since it takes team_id
create or replace function is_team_member(p_team_id bigint)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.team_members
    where team_id = p_team_id
      and member_id = current_setting('app.user_id', true)::bigint
  );
$$;

-- Use in policy (a per-row call, so index team_members(team_id, member_id) to keep it cheap)
create policy team_orders_policy on orders
  using ((select is_team_member(team_id)));
```

Always index the columns policies filter on, and target roles with `to` so other roles skip the policy check entirely:

```sql
create index orders_tenant_id_idx on orders (tenant_id);

create policy orders_app_policy on orders
  to app_user  -- Not evaluated for other roles
  using ((select current_setting('app.tenant_id', true)::bigint) = tenant_id);
```

Reference: [CREATE POLICY](https://www.postgresql.org/docs/current/sql-createpolicy.html)
