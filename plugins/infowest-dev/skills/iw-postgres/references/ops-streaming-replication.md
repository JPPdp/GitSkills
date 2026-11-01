---
title: Run Physical Streaming Replication for Standbys
impact: HIGH
impactDescription: Read scaling and fast failover; slot misuse can fill the primary's disk
tags: replication, streaming, standby, high-availability, wal
---

## Run Physical Streaming Replication for Standbys

A physical standby replays the primary's WAL byte-for-byte, giving you a hot read replica and a failover target. The two hazards are running out of WAL before a standby catches up, and the opposite: a replication slot pinning WAL forever when a standby disappears.

**Incorrect (relying on wal_keep_size alone, standby falls behind and breaks):**

```conf
# primary postgresql.conf
wal_level = replica
max_wal_senders = 10
wal_keep_size = 1GB   # fixed cushion; a slow/offline standby past 1GB of WAL
                      # gets "requested WAL segment already removed" and must rebuild
```

**Correct (replication slot guarantees WAL retention, with a bound):**

```conf
# primary postgresql.conf
wal_level = replica
max_wal_senders = 10
max_replication_slots = 10
max_slot_wal_keep_size = 50GB   # cap so a dead standby cannot fill pg_wal (PG13+)
```

```sql
-- on the primary: create a slot for each standby
select pg_create_physical_replication_slot('standby_stg1');
```

```conf
# standby: primary_conninfo password comes from .env / .pgpass, never inline
primary_conninfo = 'host=primary1 user=replicator passfile=/var/lib/postgresql/.pgpass'
primary_slot_name = 'standby_stg1'
hot_standby = on   # allow read queries on the standby
```

Slot bloat danger: a slot that no standby is consuming holds WAL indefinitely. If you decommission a standby, drop its slot (`pg_drop_replication_slot`) or `pg_wal` grows until the primary's disk fills and it stops accepting writes. `max_slot_wal_keep_size` bounds this but invalidates the slot when exceeded (standby must rebuild).

Synchronous vs asynchronous:

```conf
# async (default): commits return before standby confirms; small data-loss window on failover
# synchronous: commit waits for standby fsync; zero loss, but a stalled standby stalls writes
synchronous_standby_names = 'ANY 1 (standby_stg1, standby_stg2)'
synchronous_commit = on
```

`hot_standby_feedback = on` on the standby stops the primary from vacuuming rows the standby still needs (kills "canceling statement due to conflict with recovery" errors), but it lets long standby queries cause bloat on the primary. Turn it on when read queries matter more than primary bloat.

Monitor lag from the primary:

```sql
select application_name, state, sync_state,
       pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn) as replay_lag_bytes,
       write_lag, flush_lag, replay_lag
from pg_stat_replication;
```

Reference: [Streaming Replication](https://www.postgresql.org/docs/current/warm-standby.html#STREAMING-REPLICATION)
