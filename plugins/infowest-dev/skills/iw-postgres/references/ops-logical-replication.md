---
title: Use Logical Replication for Selective and Cross-Version Copies
impact: MEDIUM-HIGH
impactDescription: Table-level replication across versions without a full physical standby
tags: replication, logical, publication, subscription, migration
---

## Use Logical Replication for Selective and Cross-Version Copies

Logical replication ships row changes (not raw WAL) per table, so it can feed a subset of tables, cross major versions, and land on a differently-configured server. Reach for it when a physical standby is too coarse: selective replication of a few tables, a near-zero-downtime major upgrade, or feeding a downstream reporting/analytics system.

**Incorrect (expecting physical-standby behavior from logical):**

```sql
-- Assuming DDL and sequences just replicate. They do not.
create publication pub_provisioning for all tables;
-- Later on the publisher:
alter table circuits add column vlan_id integer;   -- NOT replicated
-- subscriber schema drifts, and nextval() on the subscriber lags the publisher
```

**Correct (explicit tables, REPLICA IDENTITY set, DDL applied by hand):**

```sql
-- publisher: wal_level = logical required (needs restart)
alter table circuits replica identity full;   -- or a unique-index identity
-- a table with no PK and no replica identity blocks updates/deletes

create publication pub_provisioning
  for table circuits, service_locations, ont_devices;
```

```sql
-- subscriber: create matching schema FIRST (DDL is not replicated), then:
create subscription sub_provisioning
  connection 'host=publisher1 dbname=prov user=logrepl passfile=/var/lib/postgresql/.pgpass'
  publication pub_provisioning;
-- initial data copy runs automatically, then streams changes
```

Limitations to plan around:

- No DDL replication. Apply schema changes on both sides (subscriber first for adds).
- Sequences are not replicated. Advance them manually before promoting a subscriber to primary (`setval`).
- Every replicated table needs a `REPLICA IDENTITY` (a PK, a unique index, or `FULL`) or updates and deletes fail.
- Large objects and truncate cascades have caveats; test them.

Near-zero-downtime upgrade pattern: stand up the new-version server as a subscriber, let it catch up, verify row counts, fix sequences, then cut the app over. See `ops-major-upgrades.md`.

Monitor subscriber health:

```sql
-- on the subscriber
select subname, pid, received_lsn, latest_end_lsn,
       latest_end_time
from pg_stat_subscription;

-- watch for stuck workers or growing lag between received and latest_end
```

Reference: [Logical Replication](https://www.postgresql.org/docs/current/logical-replication.html)
