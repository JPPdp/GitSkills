---
title: Tune the Handful of Settings That Matter on Dedicated Hardware
impact: HIGH
impactDescription: 2-10x throughput vs stock config; avoids work_mem OOM crashes
tags: configuration, tuning, shared_buffers, work_mem, autovacuum
---

## Tune the Handful of Settings That Matter on Dedicated Hardware

The stock `postgresql.conf` is tuned to boot on a tiny VM, not to use a dedicated server. On owned hardware a few settings account for most of the win. The trap is `work_mem`: it is per-operation, so it multiplies by concurrency and sorts within a query, and setting it high enough to help one report can OOM the whole box under load.

**Incorrect (default config on a 64GB dedicated server):**

```conf
shared_buffers = 128MB          # using 0.2% of RAM for cache
effective_cache_size = 4GB      # planner thinks little is cached, avoids index scans
work_mem = 4MB                  # big sorts spill to disk every time
random_page_cost = 4.0          # assumes spinning disks; penalizes index scans on SSD
# autovacuum left at defaults: a 200M-row table waits for 40M dead rows before vacuum
```

**Correct (64GB, SSD, dedicated to Postgres):**

```conf
shared_buffers = 16GB               # ~25% of RAM
effective_cache_size = 48GB         # ~75% of RAM; tells planner most data is cached
maintenance_work_mem = 2GB          # faster CREATE INDEX, VACUUM, bulk loads
random_page_cost = 1.1              # SSD: random reads nearly as cheap as sequential
effective_io_concurrency = 200      # SSD can service many concurrent reads

# WAL sizing: fewer, larger checkpoints under write load
max_wal_size = 8GB
min_wal_size = 2GB
checkpoint_completion_target = 0.9

# work_mem is PER sort/hash node PER connection. Budget it against peak concurrency:
#   worst case ~= max_connections * work_mem * (nodes per query)
# With pooling capping backends near 40, 64MB is safe headroom, not 4GB.
work_mem = 64MB
```

Autovacuum on large tables: the default `autovacuum_vacuum_scale_factor = 0.2` means a table is not vacuumed until 20% of its rows are dead. On a 200M-row provisioning or CDR-style table that is 40M dead tuples of bloat before anything happens. Override per hot table:

```sql
alter table call_detail_records set (
  autovacuum_vacuum_scale_factor = 0.02,   -- vacuum at 2% dead rows
  autovacuum_vacuum_cost_limit = 2000       -- let autovacuum work faster
);
```

After any change to `shared_buffers`, `max_connections`, `wal_level`, or other restart-only settings, a restart is required; `work_mem`, `random_page_cost`, `max_wal_size`, and autovacuum knobs take a `reload`. Confirm with `select name, setting, pending_restart from pg_settings where pending_restart;`.

Reference: [Resource Consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html)
