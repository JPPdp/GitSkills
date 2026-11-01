# Database schema — `accounting` (`$AASDB`)

> Bundled copy of iw-ams `docs/database-schema-accounting.md`. The other docs it cites (`account-history.md`) live in iw-ams `docs/` and aren't bundled.

The AAS (Accounting Administration System) database: the *accounting-side half* of AMS's dual change
log. Every service change recorded in `authenticate.account_changes` (see `account-history.md`) gets
a parallel record here, joined by a shared **`accountingGID`**, so the accounting team can review,
sign off, and annotate changes independently of the AMS-side audit log.

- **Connection:** global `$AASDB` (`library/aasdb.inc:39`, DBUtil), config `$iwaas['database']` →
  db `accounting` on `$AMS_DB_SERVER`. Table/column names are themselves config-driven via
  `$iwaas['table'][...]` (config.inc ~1010–1048). Domain logic lives in **`library/aas.inc`**;
  legacy wrappers `aasdb_execute_sql()` / `aasdb_fetch_*()` still in use.
- **Schema verified live** June 2026 via `information_schema` (`raw/TABLES(1).csv` etc.).
  All InnoDB, **no FK constraints** — `accountingGID` joins are by convention.
- Epoch-int timestamps; `userID`/`accountID`/`adminID` reference `authenticate` identities.

## How the dual-log works (the GID)

1. A service change starts; `aas_get_new_gid()` (`aas.inc:58`) INSERTs into **`acc_changes_gid`**
   producing the auto-increment `accountingGID` (userID + adminID + timestamp). `aas_grab_gid()`
   reuses a GID created in the last ~3 minutes for the same user/admin, so one admin session's
   changes group under one GID.
2. `aas_record_change()` (`aas.inc:176`) writes **`acc_changes`** keyed by that GID with the AMS
   admin, completion epoch, and reason; per-service detail rows go to **`acc_changes_service`**
   via `aas_changes_service_new()` (`aas.inc:773`).
3. The same flow calls `account_changes_add()` (`library/account_changes.inc`) to write the
   AMS-side `authenticate.account_changes` row — that's the dual log.
4. Accounting staff later sign off in the AAS screens (`web/newmail/aas_include/display_*.lib.php`):
   `aas_changes_acc_completion()` stamps `accAdmin`/`accCompletion`; notes accumulate in
   **`acc_changes_notes`**.

## Tables

### `acc_changes` — master change record (~752k rows)
PK `accountingGID`; indexes `userID(+accountID)`, `accountID`.

| column | notes |
|--------|-------|
| `accountingGID` | shared GID (PK, = `acc_changes_gid.accountingGID`) |
| `userID`, `accountID` | who the change applies to |
| `accountChangeTypeID` | → `acc_changes_types` |
| `amsAdmin`, `amsCompletion`, `amsReason` | AMS side: who did it, when (epoch), why |
| `accAdmin`, `accCompletion` | accounting sign-off (NULL until reviewed) |
| `deletion`, `delAdmin`, `delTime` | soft-delete with audit |

Readers: `aas_grab_gid_record()`, `aas_grab_non_complete_records()` (the accounting review queue),
`aas_grab_search_records()` (date-range search), AAS display pages.

### `acc_changes_gid` — GID allocator / session grouping (~816k rows)
PK `accountingGID` auto-inc; `userID`, `adminID`, `timestamp`; indexes on `userID`, `adminID`.
More GIDs than `acc_changes` rows — GIDs are allocated even when no master record follows.

### `acc_changes_incomplete` — scheduled/pending changes (~23k rows)
Future-dated work queue (e.g. "enable service on date X"), separate from the GID flow.
PK `accountChangeID` auto-inc; `changeRequest` free text, `submitAdmin`/`submitDate`,
`activateDate` (when it should happen), `completeAdmin`/`completeDate`, soft-delete trio.
Functions: `aas_changes_incomplete_add()` / `_complete()` / `_pull_changes_for_day()` etc.
(`aas.inc:803–1171`). The "changes for day" pullers drive the daily to-do list.

### `acc_changes_notes` — notes on either log (~2.5M rows)
PK `notesID`; `noteType` enum('GID','INCOMPLETE') discriminates whether `accountingGID` or
`accountChangeID` is the parent (both columns exist; only one is meaningful per row).
`note` is a mediumblob. Writer `aas_changes_store_notes()` (`aas.inc:424`), reader
`aas_grab_notes_records()`.

### `acc_changes_service` — per-service detail (~809k rows)
PK `accountChangeID` auto-inc; `accountingGID` (indexed), `serviceName`, `serviceChangeType`,
`completion` epoch. Written by `aas_changes_service_new()`; no reader found in current code —
write-only detail kept for audit.

### `acc_changes_types` — change-type enum (12 rows)
PK `accountChangeTypeID`; `accountChangeType` name. Looked up *by name* everywhere via
`aas_grab_change_id('Enable'|'Disable'|'Modify'|…)` (`aas.inc:286`) — called from 30+
`service_*.inc` modules. Types observed in code: Enable (3), Disable (2), Modify (9), plus
CREATE USERID, DELETE USERID, CID, MODIFICATION, PASSWORD, NEW ACCOUNTID. New types are
auto-insertable via `aas_changes_types_new()`.

## Caveats

- The AMS-side log (`authenticate.account_changes`) and this DB are written in the same code path
  but **not transactionally** — counts drift (752k acc_changes vs 816k GIDs); don't assume 1:1.
- `aas_grab_gid()`'s 3-minute reuse window means a GID is a *session* of changes, not one change.
- No FKs: orphaned notes/service rows are possible and present.
- Row counts are InnoDB estimates, June 2026.
