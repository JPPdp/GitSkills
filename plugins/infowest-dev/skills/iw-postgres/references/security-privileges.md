---
title: Apply Principle of Least Privilege
impact: MEDIUM
impactDescription: Reduced attack surface, better audit trail
tags: privileges, security, roles, permissions
---

## Apply Principle of Least Privilege

Grant only the minimum permissions required. Never use superuser for application queries. Structure roles as NOLOGIN groups plus LOGIN users, with separate roles for app, migrations, and read-only access.

**Incorrect (overly broad permissions):**

```sql
-- Application uses superuser connection
-- Or grants ALL to application role
grant all privileges on all tables in schema public to app_user;
grant all privileges on all sequences in schema public to app_user;

-- Any SQL injection becomes catastrophic
-- drop table customers; cascades to everything
```

**Correct (group roles with minimal, specific grants):**

```sql
-- NOLOGIN group roles hold the privileges
create role app_readonly nologin;
grant usage on schema public to app_readonly;
grant select on public.products, public.categories to app_readonly;

create role app_writer nologin;
grant usage on schema public to app_writer;
grant select, insert, update on public.orders to app_writer;
grant usage on sequence orders_id_seq to app_writer;
-- No DELETE, no DDL

-- Separate migration role owns the schema changes
create role app_migrator nologin;
grant create on schema public to app_migrator;

-- LOGIN roles are members of exactly the groups they need
create role app_user login password 'use-env-not-sql';
grant app_writer to app_user;

create role report_user login password 'use-env-not-sql';
grant app_readonly to report_user;
```

Lock down defaults so new objects and the public schema stay closed:

```sql
-- Remove default public access
revoke all on schema public from public;
revoke all on all tables in schema public from public;

-- Tables created by the migration role are readable automatically
alter default privileges for role app_migrator in schema public
  grant select on tables to app_readonly;
```

Reference: [Privileges](https://www.postgresql.org/docs/current/ddl-priv.html)
