# Database schema — `iwdata` (`$IWDATADB`) & `iwmaps` (`$IWMAPSDB`)

> Bundled copy of iw-ams `docs/database-schema-iwdata-iwmaps.md`. The other docs it cites (`security-notes.md`, `sonar-graphql.md`) live in iw-ams `docs/` and aren't bundled.

Two reporting/sidecar databases, documented inventory-style (table → purpose → code), not
column-by-column like `authenticate`. Both live on `$AMS_DB_SERVER`; schema verified live June 2026
(`raw/TABLES(1).csv` etc.). All InnoDB. `iwmaps` is the **only sibling DB with real FK constraints**
(5, listed below); `iwdata` has none.

---

## `iwdata` — metrics, Sonar mirrors, report rollups (45 tables)

Connection: global `$IWDATADB` (`global.inc:68`, config `iwlib['iwdatadb']`). Mostly cron-written,
dashboard-read. Groups:

### Metric-collection framework (`queries`, `data`, `databases`)
A generic poller: `queries` stores SQL snippets + which DB to run them against (`database_id`:
1=AUTHDB, 3=RTDB, 5=WIRELESSDB, 7=IWDATADB, 9=PLATDB) and an optional `reference_name`/`reference_id`
(per-site / per-AP counters); the hourly cron `scripts/iw_data/iw_data_script.php` executes active
queries and appends `(query_id, value, timestamp, date)` rows to `data` (~5.3M rows). Per-AP/site
query rows are seeded by `scripts/iw_data/*counter.php`. Read by the `web/iwdata/` dashboards
(`functions.php`) for trends/capacity. `databases` (5 rows) is the DB-id lookup, barely referenced.

### Sonar transaction mirrors (`sonar_*`, `gofiber_sonar_*`)
Local cache of Sonar billing transactions for fast reporting (the GraphQL API is slow for bulk —
see `sonar-graphql.md`). `sonar_accounts` / `sonar_credits` (~1.2M) / `sonar_debits` (~1.8M) /
`sonar_discounts` (~84k) + the parallel `gofiber_sonar_*` set for the GoFiber tenant. Populated by
`scripts/sonar/transactions_report/transaction_dump_*.php` (+ `gofiber/` variants); unique on
`credit_id`/`debit_id`, indexed by `accountID` and `year`. Precomputed `year-month`/`year-quarter`
varchar columns. `sonar_accounts`/`gofiber_sonar_accounts` are per-account yearly rollups
(debits/credits/discounts per year columns — 2017–2022; stale-by-design snapshot).
`sonar_data_by_city` (~7.8k): city-level ARPU/count/leads/lost time series.

### Report rollups (`report_*`)
| table | writer | reader |
|-------|--------|--------|
| `report_monthly_fiber_revenue_per_olt` (+`_account_services`) | `scripts/sonarv2/revenue_reports/runners/run_fiber_*.php` (monthly cron). Since Oct 2026 the pipeline also writes **`olt_name`** on the rollup and **`olt_id`** on `_account_services`. These two columns are not in the June 2026 live check, so run `SHOW COLUMNS` before relying on them | revenue dashboards; `check_revenue_tables.php` plus read-only `revenue_reports/scripts/check_*.php` diagnostics (ARPU dupes, MDU billing, OLT backfill, revenue attribution/formula) |
| `report_monthly_wireless_revenue_per_site` (+`_account_services`) | `run_wireless_*.php` | same |
| `report_sonar_voip_transactions` (+`_taxes`) | `scripts/sonar/transaction_search_voip.php`, `sonarv2/transaction_search_voip/` | VoIP revenue/tax reporting |
| `report_iw_permissions_systems/users/access` | `scripts/bamboohr/update_iw_permissions_tables.php` (rebuilds) | `web/newmail/reports/iw_permissions_report.php` — cross-system access audit (Sonar, BambooHR, Authentik, AMS, …) |
| `office_customer_totals` | `scripts/sonar*/customer_totals_per_office_cron.php` | `web/iwdata/office_churn.php` — per-office (St George/Cedar/Richfield/Overton) customer counts |

### Moonbeam legacy import (`moonbeam_*`, 11 tables)
One-time bulk import of the legacy **Moonbeam cable-billing system** (subscribers, packages,
services, phones, payment methods incl. masked CC/ACH, transaction history, VoIP numbers), used to
migrate/reconcile into Sonar — rows carry `sonar_accountID` / `sonar_address_id` /
`sonar_payment_id` linkage columns. Read by `scripts/sonarv2/moonbeam/*.php` (address_import,
service_import, contact_fix, billing_parameters_import, no_services_check). Historical reference;
not part of live operations. Note `moonbeam_sub_ach_eft_cc` holds banking detail (masked, but
treat as sensitive).

### Program / integration tables
- `acp_current_customers` + `temp_july_2023_acp_services`/`_snapshot` — ACP (FCC Affordable
  Connectivity Program) enrollment tracking/audit; `scripts/acp/sonar_acp_audit.php`,
  `data_transparency_subscribers.php`. ACP ended 2024 → compliance archive.
- `bamboohr_employee_ids` — BambooHR↔IW employee map incl. cap rates;
  `scripts/bamboohr/update_employee_ids_cron.php`. Contains an `ssn` column — sensitive.
- `temp_birdeye_contacts` — Birdeye (review platform) contact sync scratch; `scripts/birdeye/*.php`.
- `sms_log` — 0 rows, `(id, value)` only; vestigial.

### History tables with NO repo references
`fiber_customers_by_location` / `_by_project` / `_by_providers`, `fiber_customers_history` (~458k),
`fiber_users`, `wireless_customer_history` (~3.1M) — per-day/per-OLT/per-AP customer-count history.
**Zero references anywhere in `data/`** — they're populated and read by something outside this repo
(likely Grafana/BI or a cron on another host). Verify before assuming dead; row counts suggest
ongoing writes.

---

## `iwmaps` — coverage / prequal maps (12 tables)

Connection: global `$IWMAPSDB` (`global.inc:79`, config `iwlib['maps']`), plus the legacy gateway
`library/mapsdb.inc` (`mapsdb_fetch_*()`, 2007). Used by the tech-support coverage map
(`web/techsupport/maps/`), the `/maps` app, and newmail fiber-upsell pages.

**The 5 FK constraints** (only ones in any sibling DB): `aps.service` → `services.name`,
`newCust.service` → `services.name`, `city_aps.city` → `locations.city`, `city_aps.ap` → `aps.id`,
`zipCodes.city` → `locations.city`.

| table | rows | purpose / code |
|-------|------|----------------|
| `locations` | 26 | market/city list with map center (lat/long/zoom); `techsupport/maps/includes/functions.php` |
| `zipCodes` | 31 | ZIP→city service-area lookup (FK to locations) |
| `services` | 5 | service-type enum (FK target for aps/newCust) |
| `aps` | 81 | wireless AP markers (name, lat/long, color, IP, notes); joined to cities via `city_aps` (89) |
| `newCust` | ~16.7k | prospective-customer markers dropped from the maps UI (`techsupport/maps/process1.php` INSERTs; name/addr/zip/platID/service/lat/lon/userID/active) |
| `location_coverage_matches` | ~13.4k | coverage-analysis results: which existing customers (userID/accountID) match new-service coverage — drives fiber-upsell lists (`web/newmail/sites/fiber/iw_wireless_available_upgrades.php`, `annabella_wireless_to_fiber.php`, `show_markers.php`) |
| `addresses` | ~4k | older address registry (same shape as newCust minus status) |
| `customer` | ~2.7k | legacy customer markers; superseded |
| `dsl_prequal` | ~4k | DSL prequal submissions (platID PK, contact info) — DSL-era |
| `dsl_equip` | 592 | DSL wire-center/remote-terminal equipment (wire_center, rt_clli, xboaddr) — DSL-era |
| `kml_overlays` | 5 | stored KML layers for map rendering |

## Caveats

- `iwdata` is a *cache/rollup* DB — when numbers disagree with Sonar, Sonar wins; check the
  populating cron's last run before trusting a report table.
- Sensitive data lives here too: `bamboohr_employee_ids.ssn`, `moonbeam_sub_ach_eft_cc` payment
  rows, Moonbeam PINs. Not just "reporting data" — registered in `security-notes.md`.
- Row counts are InnoDB estimates, June 2026.
