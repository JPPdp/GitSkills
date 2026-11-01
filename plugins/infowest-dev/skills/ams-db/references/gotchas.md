# Gotchas: `authenticate` DB

Everything here was verified in production code or live queries. Ordered by how badly it bites.

## Write safety (this is production)

- `authenticate` is the live, multi-writer production DB (iw-ams web, SiteAdmin, crons, n8n reads, cnMaestro/cnHeat sync). MySQL is Percona **5.6.38**.
- **No transactions anywhere** in the PHP layer, and the legacy "admin lock" functions are no-ops — multi-table mutations are non-atomic by design. Assume any write you make races with the app.
- `authenticate` (and `iwmaps`) enforce FK constraints; every other sibling DB joins by convention only. Check `information_schema.KEY_COLUMN_USAGE` before UPDATE/DELETE — FKs can block or cascade.
- The iw-ams DDEV sandbox seeds with `FOREIGN_KEY_CHECKS=0`, so FK behavior is NOT testable locally — the sandbox accepts violations prod rejects.
- App-code patterns you must not copy: `REPLACE INTO` (deletes + reinserts, silently nulls unnamed columns), unqualified `DELETE`s without LIMIT, string-interpolated SQL through the deprecated `authdb_*` mysql_* gateway (registered SQLi).
- History is not automatic. The app writes `account_changes` (authenticate) + a mirrored row in `accounting` keyed by `accountingGID` — dual log, not transactional, counts already drift. Ad-hoc SQL writes leave no audit trail at all.
- The established write path for bulk fixes: generate sectioned, idempotent one-line `UPDATE`s reviewed and run by an operator via phpMyAdmin (see access-methods.md). n8n's DB user and the CLI user are SELECT-only.

## Sensitive data in the schema

`authenticate` stores cleartext credentials as row data AND as column defaults:

- Row data: `users.clearpasswd`, `service_data_auth.clear_password`, `service_*_aps.admin_pass`, `api_token_cache.token` (live vendor tokens), `ciscos`, `customer_routers`, `service_voip_ata_lines`, `service_other_cpanel_domains`.
- Column defaults: shared device `admin_pass`/`ro_pass`/`snmp_ro` are baked into `COLUMN_DEFAULT` on canopy/ubnt/tachyon/mimosa/mtik equipment tables — so even `SHOW CREATE TABLE` leaks secrets. `ams_query.py` redacts those DEFAULTs in the
  `Create Table` text and in the `Default`/`COLUMN_DEFAULT` cell of DESCRIBE, SHOW COLUMNS and
  `information_schema.COLUMNS` rows, keyed on the column's own name (selecting `COLUMN_DEFAULT` without `COLUMN_NAME`, or aliasing
  either, is not caught); any other client shows them.
- Redact by column-name regex before showing any row dump or DDL:
  `pass|passwd|password|secret|snmp_r[ow]|_key$|^psk$|community|admin_enable|token|pin$|(^|_)ssn$`
  (same regex family iw-ams `seed/generate_schema.py` uses; `ams_query.py` adds the PIN and SSN
  columns: `moonbeam_*` `PIN`/`ACCTACCESSPIN`/`PORTINGWIREPIN`, `iwdata.bamboohr_employee_ids.ssn`).
  It matches the output column name, so an alias (`clearpasswd AS p`) slips past it.
- **Change logs carry old and new credential values.** `service_canopy_aps.history` records
  every SNMP community change as `UPDATE/CHANGE SNMP read-only community from "…" to "…"`.
  `ams_query.py` masks the values on any `UPDATE/CHANGE` line whose label names a credential,
  in every text cell, so aliasing doesn't bypass it; any other client prints them.
- **Columns the regex does NOT catch** (redact by name): `service_fiber_gofiber_devices.config`
  (free-text device config — can embed credentials/community strings), `.mac_table`
  (customer-device MAC blob, CPNI-adjacent), and `.ip` (management address). The iw-sdi
  gofiber staging allowlist (Phase 85, D-16) excludes all three by name for this reason —
  treat that allowlist as the reference set when projecting gofiber columns anywhere.
- Customer PII/CPNI (names, addresses, MACs, IPs, call records) stays inside InfoWest systems — synthetic placeholders in any generated example or outbound query.

## Key/identity traps

- **Dual keys everywhere.** Identity/service tables carry both legacy string keys (`userID`, `accountID`, `contactID`) and newer surrogate ints (`id`, `user_id`, `account_id`), with FKs on both. The app only maintains the string keys — `users.account_id` can be stale relative to `users.accountID`. Prefer string keys; verify before trusting a surrogate join.
- **`user_id` means two different things.** In `service_canopy`/`service_ubnt` it references `users.id`. In the fiber/dedicated sub-tables (`service_fiber_smx.user_id`, `service_fiber_gofiber.user_id`, `service_fiber_nets.user_id`, `service_other_dedicated_nets.user_id`) it references the parent **service row's id**. Same name, different referent.
- `service_tachyon` has no `user_id` at all — string key only.
- `service_fiber_smx.ont_id` is a NON-UNIQUE key — joins fan out one row per assignment (see join-patterns.md for the collapse).
- Naming case is mixed inside one DB: snake_case (site/RF tables) and camelCase (`userID`, `contactID`, `adminID`) coexist; the `radius` DB is SCREAMING_CASE (`RADONLINE.USERNAME`).

## Charset / collation

- 277 of 284 tables are **latin1** (despite the DB default declaring utf8); 6 are utf8; exactly one is utf8mb4 (`cambium_config_options`). None of the legacy apps issue `SET NAMES`.
- Joining latin1 to utf8/utf8mb4 columns throws "Illegal mix of collations" — wrap one side: `CONVERT(col USING utf8mb4)`. Known needed for `sites.alias` string ops.
- Non-ASCII text in latin1 columns is mojibake-prone; don't "fix" encodings in place.

## Data-shape traps

- **Epochs, not DATETIMEs.** Timestamps are unix ints (`install_date`, `contract_date`, `lastStatusChange`, …); `0` or NULL = unset. Use `FROM_UNIXTIME()`; never compare against a date literal. A few newer columns use DATETIME — check per column.
- **Units:** AP `height` and `service_radius` are **feet**; `tilt` is mechanical degrees. Service-level `*_mir_mbits` are Mbps; dedicated `mir` is Kbps.
- **`frequency` vs `active_frequency` semantics are PER-FAMILY OPPOSITES — using the wrong column silently reads fossils** (root-caused 2026-08-20, cnMaestro-verified across 3G/5G/6G):
  - **`service_canopy_aps` (PMP450 3/5 GHz + ePMP 6 GHz rows): `frequency` IS the poller-live value** — the canopy poller (the `canopy_monitor` repo's `scanner.py`, `ap_updates["frequency"] = freq`) writes ONLY `frequency` from live scans. **`active_frequency` is an unmaintained fossil** (human-assigned plan values or pre-CBRS leftovers; 103 of 305 rows stale as of 2026-08-20, incl. 5.7–5.8 GHz garbage on converted 3.6 GHz CBRS sectors and suspiciously-round 6000/6200/6400 on 6 GHz). Canopy reads: `COALESCE(a.frequency, a.active_frequency)` — NEVER prefer active. A backwards COALESCE shipped stale frequencies into cnHeat for ~98 radios (stage-(d) wave 2) before being caught.
  - **`service_ubnt_aps`: the reverse** — `frequency` = assigned/configured, `active_frequency` = in-use (diverges on DFS strikes; the pair exists FOR that comparison — `iw-ams/scripts/ap_pppoe_logins.php` and siteadmin `model.ubiquiti.php` red-flag mismatches). All 779 rows agreed 2026-08-20. For modeling actual RF, prefer `active_frequency` here.
  - Guards still required on whichever column you read: NULL (no poller coverage), transient **0** (cnMaestro reports `radio.frequency: 0` mid-reconfig and pollers can persist it), out-of-band values. Ground-truth a suspect row via cnMaestro `/devices/{mac}/statistics` → nested `radio.frequency` (see cnmaestro-api skill), not by trusting either AMS column.
- DECIMAL columns (`lat`/`lon`) arrive as strings in most clients/n8n.
- ENUM values live only in DDL — discover them via `information_schema.COLUMNS.COLUMN_TYPE`, don't hardcode (the apps parse them at runtime; e.g. `antennas.band`, `sites_ip_nets.net_type`).
- `vendors` rows are purchasing **distributors** (CTI, Winncom, …), not manufacturers. `*_aps.vendor_id` is a distributor reference; derive manufacturer from the technology family.
- `antennas` carries gain/beamwidth/electrical tilt — electrical tilt is on the antenna, not the AP.
- **Adjustable-beamwidth antennas appear as per-configuration rows with near-twin names — the gain spreads are REAL, don't "fix" them.** E.g. UBNT airMAX Titanium: id 55 `AM-V5G-Ti-60` gain 21 vs id 79 `AM-M-V5G-Ti-60` gain 17 — both datasheet-correct (`M`/MidBand is a different product; Titanium gain also varies with configured beamwidth: V5G 21/20/19 @ 60/90/120°, M-V5G 17/16/15). A 2026-08-14 audit initially misread the 4 dB spread as a data error; check the vendor datasheet before touching `antennas.gain`. Corollary: anything keyed on antenna-NAME similarity (mapping tables, majority votes) can conflate the variants — InfoWest's cnHeat antenna map did exactly that.
- Known-dirty data: ~9 `sites` rows have wrong county/state (worked around with per-`sites.id` CASE overrides in sync SQL, deliberately not fixed); sites 93 and 186 are intentionally "mis-"named `UT-ICO-…` — don't fix them. AP `direction` is trustworthy from neither AMS nor cnHeat as a blanket rule.
- `service_ubnt_sus.mac` default `00:00:00:00:00:00` is a schema placeholder, never a real MAC.
- **`dhcp_customer_devices` is not "every MAC seen by DHCP"** despite its ~136k rows — it is the staff-registered MAC list (only the add-customer-MAC API writes it). Live CPE MAC, DHCP IP and Option 82 tags come from `radius.RADONLINE`; `dhcp_client_leases` has no writer in the app. See join-patterns.md "Customer router MAC".
- **`sites.alias` suffixes are not unique.** Of 366 sites, 362 have an alias and 347 are dotted
  with a ≥2-char suffix; those collapse to 316 distinct suffixes because 14 are shared — `TWR`×8,
  `TNK`×6, `WST`×5, `SWT`×4, `EST`/`OFC`×3, and `435 CCT DSP GIL HIL MIN MTN RIM`×2 (2026-09-19).
  A bare "WBH" is unambiguous, a bare "TWR" is eight tanks and towers: match on the full dotted
  alias, or on the suffix only after confirming it is unique. The cross-system `site_directory`
  on IW-VectorDB (n8n `site-directory-builder`) already carries the alias, its bare suffix and
  the AMS/NetBox/Icinga/LibreNMS names per site — for name→site resolution query that (or the
  `Site-Resolver-Tool` sub-workflow) instead of re-deriving it from `sites`.

## Query performance / limits

- MySQL 5.6: no `JSON_ARRAYAGG`/`JSON_OBJECT`, no `REGEXP_SUBSTR`, no CTEs, no window functions. Aggregate JSON with `GROUP_CONCAT` after `SET SESSION group_concat_max_len = 1000000;` (its own statement).
- Biggest tables are audit logs: `search_log` ~2.1M, `account_changes` ~2.0M, `account_views` ~1.9M, `address`/`address_fabric` ~1.35M each. In `radius`: `peap_attempts` ~111M, `DATATRANSMIT` ~60M — never `SELECT *` those.
- `account_changes.changeID` is `mediumint unsigned` (caps at 16.7M, ~2M consumed) — a real future overflow, flag if you see inserts near the cap.
- Function-level caches in the PHP app (`users_get_info`, `accounts_get_account_info`) mean read-after-write inside one app request can be stale — relevant when debugging app behavior, not raw SQL.

## Grants

- The n8n DB user (`'n8n'@…`) and any skill CLI user are SELECT-only, and grants are **per-table**. A query touching a never-before-queried table fails with `ER_TABLEACCESS_DENIED` — that means "ask the operator to add SELECT on that table", not "fix the SQL".
- The iw-ams app user is read-write; there is no read-only app path. Don't borrow app credentials for ad-hoc work.
