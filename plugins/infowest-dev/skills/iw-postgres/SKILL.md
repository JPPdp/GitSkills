---
name: iw-postgres
description: PostgreSQL best practices for InfoWest's self-hosted Postgres deployments. Use this skill when writing, reviewing, or optimizing Postgres queries, schema designs, RLS policies, PostGIS/spatial queries, or database configurations, and when planning replication, backups/PITR, connection pooling (PgBouncer), or major-version upgrades.
license: MIT
metadata:
  author: InfoWest NetOps/DevOps
  version: "1.0.0"
  date: November 2026
  derived-from: supabase-postgres-best-practices v1.1.1 (MIT, Supabase), adapted for self-hosted Postgres
  abstract: Postgres performance and operations guide for InfoWest's self-hosted deployments. Rules across 9 categories, prioritized by impact from critical (query performance, connection management) to incremental (advanced features). Each rule includes explanations and incorrect vs. correct SQL examples, with query plan analysis where relevant.
---

# InfoWest Postgres Best Practices

Performance and operations guide for self-hosted PostgreSQL at InfoWest. Derived from Supabase's MIT-licensed best-practices corpus, stripped of managed-cloud assumptions and extended with self-hosted operations rules.

## Environment assumptions

- All Postgres is self-hosted on InfoWest infrastructure. No RDS, no Supabase, no managed poolers. We own pooling (PgBouncer), backups, replication, and upgrades.
- Databases commonly hold customer PII/CPNI, RADIUS, VoIP, and network data. Never put real customer data in example queries, fixtures, or logs; use synthetic placeholders. Credentials come from .env or a secrets store, never hardcoded.
- PostGIS is a first-class workload here (fiber OSP, location data).
- Before running anything against a live server, confirm which database and host the session is actually connected to. A default connection, a `PG*` env var, or a VPN route can quietly point at production. `EXPLAIN ANALYZE` executes the statement, so for writes, wrap it in `BEGIN ... ROLLBACK` on a non-production server, and on production use plain `EXPLAIN`. See `references/monitor-explain-analyze.md`.

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Query Performance | CRITICAL | `query-` |
| 2 | Connection Management | CRITICAL | `conn-` |
| 3 | Security & RLS | CRITICAL | `security-` |
| 4 | Schema Design | HIGH | `schema-` |
| 5 | Operations (replication, backups, upgrades, config) | HIGH | `ops-` |
| 6 | Concurrency & Locking | MEDIUM-HIGH | `lock-` |
| 7 | Data Access Patterns | MEDIUM | `data-` |
| 8 | Monitoring & Diagnostics | LOW-MEDIUM | `monitor-` |
| 9 | Advanced Features (JSONB, FTS, PostGIS) | LOW | `advanced-` |

## How to Use

Read individual rule files for detailed explanations and SQL examples:

```
references/query-missing-indexes.md
references/ops-backup-pitr.md
references/_sections.md   (category index)
```

Each rule file contains:
- Brief explanation of why it matters
- Incorrect SQL example with explanation
- Correct SQL example with explanation
- Optional EXPLAIN output or metrics
- Additional context and references

## References

- https://www.postgresql.org/docs/current/
- https://wiki.postgresql.org/wiki/Performance_Optimization
- https://www.pgbouncer.org/
- https://pgbackrest.org/
- https://postgis.net/documentation/
