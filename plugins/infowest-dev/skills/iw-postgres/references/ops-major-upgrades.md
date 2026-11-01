---
title: Plan Major Version Upgrades with pg_upgrade or Logical Replication
impact: MEDIUM-HIGH
impactDescription: Minutes of downtime instead of hours, without stats or extension surprises
tags: upgrade, pg_upgrade, logical-replication, postgis, extensions
---

## Plan Major Version Upgrades with pg_upgrade or Logical Replication

Major versions (16 to 17) change the on-disk catalog, so you cannot just start the new binary on the old data directory. Two paths: `pg_upgrade --link` for a fast in-place cutover, or logical replication for near-zero downtime. Both share two traps: optimizer statistics do not carry over, and extensions (PostGIS above all) must be upgraded in the right order.

**Incorrect (--link with no backup, then discovering you cannot go back):**

```bash
# --link hard-links files into the new cluster. It is fast, but the moment
# the new cluster starts and writes, the OLD data dir is unusable.
pg_upgrade --link -b /usr/lib/postgresql/16/bin -B /usr/lib/postgresql/17/bin \
  -d /var/lib/postgresql/16/main -D /var/lib/postgresql/17/main
# no backup taken; a mid-upgrade failure now means restoring from... nothing
```

**Correct (backup first, --check, then --link, then ANALYZE):**

```bash
# 1. take (and verify) a backup: see ops-backup-pitr.md. --link has no undo.
# 2. dry run catches extension/version mismatches before touching data
pg_upgrade --check --link \
  -b /usr/lib/postgresql/16/bin -B /usr/lib/postgresql/17/bin \
  -d /var/lib/postgresql/16/main -D /var/lib/postgresql/17/main

# 3. real run (cluster stopped; downtime is seconds-to-minutes with --link)
pg_upgrade --link -b ... -B ... -d ... -D ...
```

```sql
-- 4. pg_upgrade does NOT copy planner statistics. Until you analyze,
--    every query plans off empty stats and may seq-scan huge tables.
--    (PG18 can carry stats; on 17 and below you must run this.)
```

```bash
vacuumdb --all --analyze-in-stages   # fast rough stats first, then full
```

Extension order (PostGIS is the sharp edge): install the matching PostGIS package for the new major version *before* starting the upgraded cluster, then bump the extension inside each database:

```sql
alter extension postgis update;
select postgis_extensions_upgrade();   -- upgrades postgis_raster, topology, etc.
select postgis_full_version();          -- confirm lib and installed versions match
```

Near-zero-downtime alternative: stand up the new version as a logical-replication subscriber (`ops-logical-replication.md`), let it catch up, fix sequences, then cut the app over in one short window. This also works across a version gap too wide for a comfortable `pg_upgrade` maintenance window.

Blast radius: `pg_upgrade` requires the cluster down for the whole run. Physical standbys must be rebuilt or upgraded with `rsync --hard-links` per the docs; they do not follow a `pg_upgrade` automatically.

Reference: [pg_upgrade](https://www.postgresql.org/docs/current/pgupgrade.html)
