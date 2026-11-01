---
name: ams-db
description: >-
  InfoWest's legacy AMS MySQL database (`authenticate`) — accounts, contacts, users, services,
  sites/towers, APs, radios, ONTs, service levels — plus its sibling DBs (radius, accounting,
  rwhois, iwdata). Use when the user mentions AMS, the authenticate DB, $AUTHDB, accountID/userID,
  the service_* tables, RADONLINE or BNG/PPPoE sessions, or wants SQL against this data: "which
  account owns this radio", "are this AP's subscribers back online". Consult it even for trivial
  queries; the schema is full of traps. NOT for Sonar billing (sonar-api), NetBox IPAM (netbox-api), Postgres
  (iw-postgres), live device status (calix-smx-api, cnmaestro-api), or how AMS code behaves
  (iw-research).
---

# ams-db: the InfoWest `authenticate` database

The `authenticate` DB (aka "AMS DB", `$AUTHDB` in iw-ams) is the legacy source of truth for InfoWest customers and RF plant: 284 InnoDB tables with enforced FKs on Percona MySQL 5.6.38. It is live, multi-writer production shared by iw-ams (the AMS web app), SiteAdmin, crons, and n8n syncs. Everything else on the host joins to it.

## One host, many databases

All of these live on the same MySQL server, so qualified cross-DB joins (`radius.RADONLINE`, `rwhois.networks`) are normal and used in production:

| DB | Contents | FKs |
|---|---|---|
| `authenticate` | accounts/contacts/users, all `service_*` families, sites, APs, radios, ONTs, service levels, Sonar caches, audit logs | enforced |
| `radius` | RADONLINE (live sessions), DATATRANSMIT (~60M rows), peap_attempts (~111M) | none |
| `accounting` | AAS dual-log (`accountingGID` mirror of `account_changes`) | none |
| `iwmailsystem` | virtmailbox/virtaliases | none |
| `iwdata` / `iwmaps` | Sonar transaction mirrors / mapping data | iwmaps only |
| `rwhois` | "IP-Admin": the authoritative IPv4 registry. Block tree (`networks` → `accountID`) and per-address assignments (`ips`: servers, VMs, core gear, statics) with change history. NetBox mirrors only the blocks. | none |
| `sites` | SiteAdmin's app DB (details, powermeter, ups_*, backhaul, circuits). **A database, distinct from the `authenticate.sites` table — qualify both in cross-DB SQL.** | none |
| `intranet`, `sessions` | legacy grab-bag; AMS SSO sessions | none |

## Core model (memorize this much)

- **contact** (`contactID` = `'cid-NNNNN'` varchar) → **account** (`accountID` int, **identical to the Sonar account ID**; <1 = InfoWest internal) → **user** (`userID` = `'user@realm'` login) → **service** (one row per user per `service_<type>` table).
- Wireless families all repeat one four-tier chain: `service_X → subscriber radio → AP/DN → location (physical tower) → sites`. Table names are inconsistent per family — look them up in references/join-patterns.md, don't guess.
- `statusID`: 1 Active, 0 Not-Active, -1 Non Payment, -2 Vacation, -3 Customer Request, -4 See Notes. Suspended = `<= -1`.
- Dual keys everywhere: legacy string keys (`userID`/`accountID`/`contactID`) are the ones the app maintains; surrogate ints (`id`/`user_id`/`account_id`) exist but can be stale — and `user_id` means `users.id` in wireless tables but the parent **service row id** in fiber sub-tables. When in doubt, string keys.
- Timestamps are unix-epoch ints (0/NULL = unset); heights and service radii are feet; service-level `*_mir_mbits` are Mbps but dedicated `mir` is Kbps.

## Reference files — read before writing SQL

| File | Read when |
|---|---|
| `references/schema-authenticate.md` | Any query. Full 284-table inventory, identity core, all service families, conventions. (Bundled copy of iw-ams `docs/database-schema.md`; upstream wins on conflict.) |
| `references/join-patterns.md` | Writing joins: canonical account/service/RF walks, fiber ONT collapse, cross-DB joins, who's online on an AP or tower (outage recovery), an AP's past channels (`history` change log), external-ID crosswalk (Sonar/NetBox/SMx/cnMaestro/cnHeat), unit traps. |
| `references/gotchas.md` | Before any non-trivial query and ALWAYS before writes: write safety, sensitive columns + redaction regex, key traps, collations, MySQL 5.6 limits, grants. |
| `references/access-methods.md` | Choosing how to run a query: local CLI, the n8n-held credential via `n8n-api`'s `probe sql`, DDEV sandbox, operator-gated write pattern. |
| `references/schema-rwhois.md` | Any "what is this IP / who owns this block" question, especially InfoWest's own space (servers, VMs, core). Also the source of what the n8n NetBox sync sends. |
| `references/schema-radius.md`, `-accounting.md`, `-iwmailsystem.md`, `-iwdata-iwmaps.md`, `-intranet.md` | Queries touching that sibling DB. (Bundled copies of iw-ams `docs/database-schema-*.md`.) |

## How to run queries

Summary — details and hard rules in `references/access-methods.md`:

1. **Local CLI**: `python3 scripts/ams_query.py "SELECT ..."` — SELECT-only (refuses `INTO`, row locks, `/*! */` comments and backslash commands; see access-methods.md), redacts credential columns by output column name (an alias like `clearpasswd AS p` is NOT redacted) and their DEFAULTs in SHOW CREATE TABLE / DESCRIBE output, and masks credential changes inside `history` change logs under any alias, credentials from AMS_DB_* env vars, set in `~/.config/infowest/.env` (auto-loaded; exported vars win; requires a provisioned read-only DB user; see `.env.example`).
   - **Churn by tower:** `python3 scripts/churn_by_site.py [--since YYYY-MM-DD]` (window starts at midnight America/Denver; default one year back) — cancelled wireless customers per site from the `account_changes` audit trail plus live Sonar status and cancel reason (needs `SONAR_URL`/`SONAR_TOKEN` too). Recipe and why the service tables can't answer it: references/join-patterns.md "Churn by tower".
2. **Through n8n** — when no direct access: the `n8n-api` skill's `n8n.py probe sql --credential "Authenticate Connection"` runs a read-only statement through n8n's SELECT-only mySql credential and cleans up after itself. Don't hand-build a throwaway workflow for this. The mySql node has silent-failure traps (SQL comments return zero rows; multi-line queries weld tokens; positional binding misbinds) that matter when you write a real workflow — access-methods.md lists them.
3. **DDEV sandbox** (iw-ams `ddev-local-env`) for experiments — scrubbed data, FKs disabled, no perf conclusions.
4. **Writes**: never automated. Generate sectioned idempotent one-line UPDATEs, state scope and blast radius, hand to an operator for phpMyAdmin. This DB has no transactions in its app layer and no undo.

## Non-negotiables

- This is production customer data: PII/CPNI stays inside InfoWest systems; use synthetic placeholders in examples; redact credential-bearing columns (`pass|passwd|password|secret|snmp_r[ow]|_key$|^psk$|community|admin_enable|token|pin$|(^|_)ssn$`) in any row or DDL output — column DEFAULTs contain secrets too.
- `ER_TABLEACCESS_DENIED` means a missing per-table grant — ask the operator, don't rewrite the query.
- MySQL 5.6: no CTEs, window functions, or JSON aggregates. `GROUP_CONCAT` + `SET SESSION group_concat_max_len = 1000000;` is the idiom.

## Related skills and sources

- Running a query through n8n, or debugging a workflow that reads AMS: `n8n-api`. Sonar/GraphQL side: `sonar-api`. Fiber gear: `calix-smx-api`. Wireless fleet: `cnmaestro-api`. Coverage: `cnheat-api`. IPAM: `netbox-api`.
- Upstream truth (in InfoWest GitLab checkouts; paths shown relative to each repo): the **iw-ams** repo's `docs/` (schema docs, library-reference, ddev docs) and `seed/schema.sql` (full DDL); the **n8n workflows** repo's `workflows-main/cnheat-site-deployment/AP-NAMING-SPEC.md` (AP/site naming grammar). If a bundled schema copy disagrees with iw-ams docs, iw-ams wins — re-copy.
