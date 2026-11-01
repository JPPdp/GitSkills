---
title: Use EXPLAIN ANALYZE to Diagnose Slow Queries
impact: LOW-MEDIUM
impactDescription: Identify exact bottlenecks in query execution
tags: explain, analyze, diagnostics, query-plan
---

## Use EXPLAIN ANALYZE to Diagnose Slow Queries

EXPLAIN ANALYZE executes the query and shows actual timings, revealing the true performance bottlenecks.

**Incorrect (guessing at performance issues):**

```sql
-- Query is slow, but why?
select * from orders where customer_id = 123 and status = 'pending';
-- "It must be missing an index" - but which one?
```

**Correct (use EXPLAIN ANALYZE):**

```sql
explain (analyze, buffers, format text)
select * from orders where customer_id = 123 and status = 'pending';

-- Output reveals the issue:
-- Seq Scan on orders (cost=0.00..25000.00 rows=50 width=100) (actual time=0.015..450.123 rows=50 loops=1)
--   Filter: ((customer_id = 123) AND (status = 'pending'::text))
--   Rows Removed by Filter: 999950
--   Buffers: shared hit=5000 read=15000
-- Planning Time: 0.150 ms
-- Execution Time: 450.500 ms
```

Key things to look for:

```sql
-- Seq Scan on large tables = missing index
-- Rows Removed by Filter = poor selectivity or missing index
-- Buffers: read >> hit = data not cached, needs more memory
-- Nested Loop with high loops = consider different join strategy
-- Sort Method: external merge = work_mem too low
```

**EXPLAIN ANALYZE runs the statement, writes included.** On an `insert`, `update`, `delete`, or `create table ... as`, the change really happens; only the output is a plan. Before running it, confirm which server the session is connected to: a default `psql` connection, a `PG*` environment variable, or a VPN route can land on production without any visible sign. On production, stick to plain `explain` (estimates only, nothing executed) unless the operator has explicitly approved more.

**Incorrect (measuring a write by running it):**

```sql
explain (analyze, buffers)
delete from orders where status = 'cancelled';
-- The rows are gone. The plan output is the only thing left.
```

**Correct (confirm the target, cap runtime, roll the write back):**

```sql
select current_database(), inet_server_addr(), pg_is_in_recovery();
-- Know which server this is before anything executes

begin;
set local statement_timeout = '30s';  -- a runaway scan cancels instead of hogging the server
explain (analyze, buffers)
delete from orders where status = 'cancelled';
rollback;
```

The rollback undoes the table changes, but not everything outside the transaction: sequence increments from `nextval()`, work done by triggers that call `dblink` or other external systems, and writes through foreign tables whose wrapper isn't transactional (`postgres_fdw` is; many others aren't) all stick. Check `relkind` and the table's triggers before measuring a write you don't fully understand. On large tables, `statement_timeout` matters even for read-only queries: a full scan for timing data competes for I/O with everything else on that server.

Reference: [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
