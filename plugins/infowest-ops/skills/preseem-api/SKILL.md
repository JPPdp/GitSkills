---
name: preseem-api
description: >-
  Pull read-only data from the Preseem QoE platform (api.preseem.com): network inventory (APs,
  CPE radios, routers, OLTs, sites), subscriber accounts/packages, AP and CPE QoE and health/RF
  scores (latency, RF score, airtime remaining, subscriber capacity), per-AP and per-account
  byte time-series, and bulk usage reports. Use whenever the user asks about Preseem data,
  QoE/health/RF scores, AP or subscriber latency, airtime or capacity, which towers are
  congested or need capacity, or wants to query or export anything from Preseem — even without
  saying "API". NOT for Cambium cnMaestro device detail, SDI, Sonar, or direct SNMP polling
  (librenms-api).
---

# Preseem API (read-only)

Query the Preseem QoE platform through a bundled Python CLI. Read-only: inventory, health/QoE
scores, byte metrics, and bulk usage. No provisioning writes.

## Setup

Auth is an API key in `PRESEEM_API_KEY` (HTTP Basic: key is the username, password empty — the CLI
handles the encoding and never prints the key). Set it before running:

```bash
export PRESEEM_API_KEY=...        # or set it in ~/.config/infowest/.env (auto-loaded), or a ./.env in the working dir
```

A `./.env` in the working directory is read for `PRESEEM_API_KEY` only; the CLI ignores any other
name there (a `PRESEEM_BASE_URL` in it gets a warning), so a project's `.env` can't redirect the
key to another host. Override the base URL by export or in the shared env file.

The key needs `network-metadata-read` (inventory + scores) and `network-metrics-read` (metrics +
usage). A 401 from the CLI names the missing scope.

## Usage

Run the CLI by its full path under this skill's base directory (shown when the skill loads), so it
works from any working directory:

```bash
python <skill-dir>/scripts/preseem.py <command> [options]
```

Default output is a readable table; add `--json` for raw JSON to pipe or parse, or `--csv` for a
spreadsheet-ready export (nested values JSON-encoded). List commands auto-paginate the whole result
set unless you pass `--page`.

### Inventory (Model API)
`sites`, `access-points`, `accounts`, `packages`, `services`, `routers`, `olts` — each lists all
objects, or fetches one by id:

```bash
python <skill-dir>/scripts/preseem.py sites
python <skill-dir>/scripts/preseem.py access-points AP1        # one by id (id is URL-encoded for you)
python <skill-dir>/scripts/preseem.py packages --json
```

`ap-config <id>` reads one AP's config sub-resource (shaper up/down speed plus SNMP settings).
SNMP community/v3 credentials come back `<redacted>` unless you pass `--show-secrets` — only do
that when the operator explicitly needs the creds, and keep that output off logs and files.

### Health / QoE scores (the useful part)
`access-point-scores` and `cpe-radio-scores` return rich per-device QoE: status, latency, rf_score,
ap_health_score, airtime_remaining_tx, subscriber_capacity, slice_condition — each with severity and
trend. This is what to reach for when the user asks "which APs are unhealthy / high latency / out of
capacity". AP scores also carry the radio's `frequency` and `channel_width` as Preseem last polled
them (null for some APs; the `access-points` inventory has only id, name, tower and IP), so check
there when AMS records a channel differently.

```bash
python <skill-dir>/scripts/preseem.py access-point-scores --json
```

For a **per-tower view** ("which towers are congested or losing customers", capacity planning,
where to put new gear), `scripts/site_rollup.py` rolls those AP scores up by `site_name`:
subscribers, subscribers on APs with `ap_health_score` < 5, sectors with `subscriber_capacity`
≤ 0 (an AP with no capacity score isn't counted as full), summed capacity headroom (negative =
oversold), latency and band mix, ranked by a churn-risk / blocked-sales / size score. `--site <text>` prints per-AP detail. It covers Ubiquiti as well
as Cambium, which cnMaestro doesn't; for Cambium busy-hour history use cnmaestro-api's
`busy_rate.py`. Scores are Preseem's current values, not a time series.

```bash
python <skill-dir>/scripts/site_rollup.py --min-subs 60 --top 25
python <skill-dir>/scripts/site_rollup.py --site "Webb Hill"
```

For **CPE trouble reports**, include `management_ip` and `system_mac_address` in the output so the
operator can identify the actual radio. Add `--with-account` to also stamp each radio with the
account number it's tied to (joined from `/model/v1/services` on MAC, ~68% coverage — the misses
are structural: PPPoE, dedicated, and GoFiber services carry no `cpe_mac`, so they can never
match; details in `references/infowest-model.md`):

```bash
python <skill-dir>/scripts/preseem.py cpe-radio-scores --with-account --json
```

The `cpe_radio_scores` endpoint carries `business_value_score` (with severity/trend), which APs
don't have. Before ranking or filtering on it: a value of exactly `0` is a no-data placeholder,
not a real score — rank those by `business_value_score_severity` instead of dropping or
literal-sorting them (details in `references/preseem-api.md`). There is no OLT scores endpoint —
Preseem only scores APs and CPE radios, so `olts` returns inventory only (id, name, site, host)
with no health data.

### Byte time-series (Metrics API)
`metrics ap <id>` or `metrics account <id>`, with a required RFC3339 window:

```bash
python <skill-dir>/scripts/preseem.py metrics account 10000000 \
  --start 2026-05-22T00:00:00Z --end 2026-05-23T00:00:00Z --interval 1h
```

Constraints (the CLI checks before calling, so you get a clear message not a raw 400): max 500
points per query; `interval` a multiple of `10s`; intervals over 2h a multiple of `5m`. Buckets
default to UTC — add `--tz America/Denver` when the operator wants local-time days/hours.

### Bulk usage (Usage API, job-based)
`usage accounts` or `usage ips` submits a report job, polls until done, and prints the result. The
submit is non-mutating (it generates a read report that expires in 24h):

```bash
python <skill-dir>/scripts/preseem.py usage accounts --start 2026-05-22T00:00:00Z --format csv > usage.csv
```

`--format json` prints the report as a table (or `--json`/`--csv`); `--json` with the default
`--format csv` is refused before the job is submitted.

If you hit a 429, the company is at its 10-pending-job limit — wait for in-flight jobs to finish.

## Interpreting InfoWest IDs and data provenance

Everything in InfoWest's Preseem was pushed there by two cron sync scripts, and object IDs encode
the source system: `cambium-`/`ubiquiti-`/`cn28-` APs, `cn60-{dn}-{1|2}` (one 60 GHz DN = two
sector APs), `axos-` OLTs, `gofiber-` Cisco devices (modeled as APs), `bng-{n}` shaping parents,
`package-{sonarId}` (mirrored from Sonar), bare-number accounts (AMS accountID), and services
keyed by RADIUS username. Two caveats that change conclusions: the infrastructure sync is
additive-only, so a chronically **Offline AP may be decommissioned gear, not an outage**; and
service IPs are snapshotted from live RADIUS sessions at cron time, so per-account metrics can be
stale right after an IP change. Read `references/infowest-model.md` before decoding IDs, explaining
a missing account join, or judging whether score data reflects reality.

## Field-level detail

For the full endpoint and field catalog (every score field, enum values, response shapes), read
`references/preseem-api.md`.

## Data handling

Account names/ids, IPs, MACs, RADIUS usernames, and usage records returned here are customer
PII/CPNI. Keep them inside InfoWest systems: don't paste them into web searches or external
requests, don't write them to logs, and don't hardcode the API key.

For operational CPE trouble reports, it's expected and fine to include the radio's `management_ip`,
`system_mac_address`, and (via `--with-account`) the account number — the operator needs these to
find the radio and the subscriber. That makes the output CPNI, so keep it internal: in files on this
machine, not in anything outbound. AP scores and plain inventory (sites, packages) carry no
subscriber identity and are lower-risk.
