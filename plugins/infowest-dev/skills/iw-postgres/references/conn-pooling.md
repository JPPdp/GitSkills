---
title: Pool Connections with PgBouncer (Self-Hosted)
impact: HIGH
impactDescription: Serve 10-100x more clients on the same server; avoid connection exhaustion
tags: connection-pooling, pgbouncer, transaction-mode, scalability
---

## Pool Connections with PgBouncer (Self-Hosted)

Every Postgres connection is a forked backend process holding 1-2MB+ of private memory, and hundreds of them thrash the CPU on context switches even when idle. Postgres has no built-in pooler, so put PgBouncer in front of it: thousands of app clients multiplex onto a small set of real backends.

**Incorrect (each app instance opens a large direct pool):**

```ini
# 20 app instances, each with a 50-connection pool, straight to Postgres:
# 20 * 50 = 1000 backends against max_connections = 100  ->  "too many clients"
# and even if it fit, 1000 idle backends waste GBs of RAM and CPU
```

```sql
select count(*) from pg_stat_activity;  -- 487, most idle in transaction
```

**Correct (PgBouncer in transaction mode between apps and Postgres):**

```ini
# pgbouncer.ini
[databases]
provisioning = host=127.0.0.1 port=5432 dbname=provisioning

[pgbouncer]
pool_mode = transaction        # backend returned to pool after each transaction
max_client_conn = 2000         # how many app clients may connect to PgBouncer
default_pool_size = 25         # actual backends PER (database,user) to Postgres
reserve_pool_size = 5
auth_type = scram-sha-256
# credentials come from userlist / auth_query, sourced from .env, never inline
```

```sql
-- backends stay bounded regardless of client count
select count(*) from pg_stat_activity;  -- ~25
```

Pool mode tradeoff:

- **transaction** (default choice): a backend is handed out only for the duration of a transaction, so a few backends serve many clients. This is what makes pooling scale.
- **session**: the backend is held for the client's whole connection. Needed only when a feature requires session state; it scales like no pooling at all.

What breaks under transaction mode (because the next statement may land on a different backend):

- Session-level (named) prepared statements and `DEALLOCATE`. See `conn-prepared-statements.md`; use protocol-level/unnamed prepares or disable in the driver.
- Session advisory locks (`pg_advisory_lock`). Use the `_xact_` variants that release at commit.
- `SET`/`set_config` that must persist across statements, and session GUCs.
- `LISTEN`/`NOTIFY`, `WITH HOLD` cursors, temp tables spanning transactions.

Sizing: `default_pool_size` is the number that hits Postgres, so keep the sum of pools across databases/users comfortably under `max_connections` (leave headroom for superuser and replication). A good backend count is small (roughly `2-4x` CPU cores for a mostly-CPU workload), not "one per client." Size app-side pools modestly too; with PgBouncer fronting Postgres, each app instance needs only a handful of connections to PgBouncer, not dozens.

Reference: [PgBouncer Configuration](https://www.pgbouncer.org/config.html)
