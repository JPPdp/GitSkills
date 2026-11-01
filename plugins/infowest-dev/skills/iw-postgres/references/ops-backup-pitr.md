---
title: Back Up with Physical Base Backups + WAL Archiving for PITR
impact: CRITICAL
impactDescription: The difference between minutes of data loss and a total loss
tags: backup, pitr, wal-archiving, pgbackrest, disaster-recovery
---

## Back Up with Physical Base Backups + WAL Archiving for PITR

`pg_dump` is a logical export, not a backup strategy for a production database. It has no point-in-time recovery, takes a long time to restore on large data, holds a long transaction that blocks vacuum while it runs, and gives you only the single moment it started. For anything customer-facing, run physical base backups plus continuous WAL archiving so you can restore to any second.

**Incorrect (nightly pg_dump as the only backup):**

```bash
# 02:00 cron. On a 500GB database this restore takes hours, and a failure
# at 01:59 loses ~24h. No PITR, no incremental, and it competed with vacuum all night.
pg_dump -Fc provisioning > /backups/prov_$(date +%F).dump
```

**Correct (base backup + archived WAL = restore to any point in time):**

```conf
# postgresql.conf: stream WAL to the archive as it fills
wal_level = replica
archive_mode = on
archive_command = 'pgbackrest --stanza=prov archive-push %p'
```

```bash
# credentials live in pgbackrest.conf / .env, never on the command line
pgbackrest --stanza=prov --type=full backup     # weekly
pgbackrest --stanza=prov --type=incr backup      # nightly, only changed blocks
pgbackrest --stanza=prov --repo1-retention-full=4 expire   # keep 4 full sets

# plain-Postgres equivalent: pg_basebackup + the archive_command above
pg_basebackup -D /backups/base -Ft -z -X stream
```

Point-in-time recovery example (roll forward to just before a bad deploy):

```conf
# on the restore target's postgresql.conf
restore_command = 'pgbackrest --stanza=prov archive-get %f %p'
recovery_target_time = '2026-07-08 14:32:00-06'
recovery_target_action = 'promote'
# touch recovery.signal, then start Postgres; it replays WAL up to that instant
```

```bash
# pgBackRest does the same in one command
pgbackrest --stanza=prov --type=time \
  --target='2026-07-08 14:32:00-06' restore
```

The cardinal rule: an untested restore is not a backup. Schedule periodic restores to a scratch host, bring the cluster up, and verify row counts and `pg_controldata`. A backup you have never restored is a hope, not a recovery plan.

Blast radius note: `archive_command` failures silently stop WAL cleanup, so `pg_wal` grows until the disk fills and the primary halts. Monitor `pg_stat_archiver.last_failed_time` and the archive lag.

Reference: [pgBackRest](https://pgbackrest.org/) / [Continuous Archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html)
