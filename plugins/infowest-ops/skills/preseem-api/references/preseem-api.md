# Preseem API — read-only reference

Field-level lookup for the `preseem-api` skill. Base URL `https://api.preseem.com`. Three specs:
Model (`/model/v1`), Metrics (`/metrics/v1`, alpha), Usage (`/job/v1/usage`). Only GET paths and
the non-mutating usage report job are covered here; provisioning writes (PUT/DELETE, scope
`network-metadata-write`) are out of scope for this skill.

Spec status (verified against apidocs.preseem.com, July 2026): all three OpenAPI specs
last-modified 2025-08-18, no v2 of anything. Not in the API despite existing in the Preseem GUI:
OLT/PON scores, subscriber-level QoE scores, latency time-series (Metrics is bytes only),
webhooks. Don't invent these.

## Auth

HTTP Basic: API key = username, password empty. Header `Authorization: Basic base64("<key>:")`
(trailing colon matters). Key comes from `PRESEEM_API_KEY`. Scopes:

| Scope | Grants (read) |
|---|---|
| `network-metadata-read` | Model GETs (inventory + scores) |
| `network-metrics-read` | Metrics bytes, Usage reports |

A missing scope returns `401`.

## Conventions

- **Encoding:** URL-encode all params; ids with `/` use `%2F`. Ids are case-sensitive.
- **Pagination (Model lists):** `page` (default 1), `limit` (default 500, min 100, max 1000).
  Response: `{ "data": [...], "paginator": {page, page_count, limit, total_count} }`. Page past
  `page_count` → empty `data`. The CLI auto-paginates by default.

## Model API — read endpoints

| Subcommand | Endpoint | Notes |
|---|---|---|
| `sites` | `GET /model/v1/sites[/{id}]` | PoP/tower/headend; optional `attachment.network_prefixes[]` |
| `access-points` | `GET /model/v1/access_points[/{id}]` | id, name, tower, ip_address |
| `accounts` | `GET /model/v1/accounts[/{id}]` | id, name (subscriber — PII) |
| `packages` | `GET /model/v1/packages[/{id}]` | id, name, up_speed, down_speed (Kbps) |
| `services` | `GET /model/v1/services[/{id}]` | id, name, account, package, up/down speed, parent_device_id, attachments[] (PII: MAC/IP/username) |
| `routers` | `GET /model/v1/routers[/{id}]` | id, name, site, host |
| `olts` | `GET /model/v1/olts[/{id}]` | id, name, site, host |
| `ap-config` | `GET /model/v1/access_points/{id}/config` | shaper `up_speed`/`down_speed`/`activate` + SNMP community/SNMPv3 creds (CLI redacts creds unless `--show-secrets`) |
| `access-point-scores` | `GET /model/v1/access_point_scores` | list-only (see fields below) |
| `cpe-radio-scores` | `GET /model/v1/cpe_radio_scores` | list-only (see fields below) |

### AP score fields
company_uuid, element_uuid, connections, latency, throughput_tx, throughput_rx, frequency,
channel_width, firmware, name, system_mac_address, management_ip, status
(Invalid/Online/Warning/Offline/Unknown/Error), manufacturer_uuid/name, model_uuid/name,
site_uuid/name, system_name, model_support_level (None/Topology/Test/Full/Basic), element_id,
model_auto_shape, serial_number, source, source_id, slice_condition (Good/Caution/Warning/Drop),
latency_severity, rf_score (+_severity, +_trend), ap_health_score (+_severity, +_trend),
airtime_remaining_tx (severity in airtime_remaining_severity_tx; field names checked live 2026-11-12), subscriber_capacity (+_severity, +_trend).

### CPE radio score fields
company_uuid, element_uuid, ap_uuid, firmware, frequency, channel_width, ap_name, name,
system_mac_address, management_ip, status, manufacturer_uuid/name, model_uuid/name, system_name,
model_support_level, element_id, ap_id, ap_system_name, ap_site_uuid/name, serial_number,
slice_condition, business_value_score (+_severity, +_trend), rf_score (+_severity, +_trend).

**Data quirk — `business_value_score` of exactly `0` is a no-data placeholder, not a literal score.**
The API returns BVS as a high-precision float for radios that have a computed score; the real values
floor out around ~0.36. A handful of radios instead return integer `0`, meaning "no numeric score
available from this endpoint" — the Preseem GUI shows a real low value for these (e.g. ~0.17, which
is *below* the float floor, so they're often the genuinely worst customers). Do NOT treat `0` as a
literal 0.00, and do NOT silently drop these radios. Instead, rank by `business_value_score_severity`
(which is still reliable — typically `Critical` for these) and display the numeric score as
"n/a (API 0)" or "unavailable", flagging it for GUI verification. Corroborate with `rf_score` /
`rf_score_severity` and `slice_condition`. (`rf_score == 0` *can* be genuine — a Critical-RF radio
really does read 0 — so only BVS gets the placeholder treatment.)

**Account linkage:** cpe_radio_scores has no account field. To tie a radio to an account, join its
`system_mac_address` to a service attachment `cpe_mac` in `/model/v1/services`, then read the
service's `account`. The CLI's `cpe-radio-scores --with-account` does this. Matches on MAC only
(management_ip is the radio's mgmt address, not the subscriber prefix, so it does not join);
coverage is ~68% live — the misses are structural at InfoWest: PPPoE, dedicated, and GoFiber
services are synced with no `cpe_mac` attachment at all, so they can never match (see
`infowest-model.md` for which service types carry a MAC).

Shared enums — **severity:** Invalid/Unknown/Critical/Warning/OK/Excellent (the live API returns
`OK` uppercase, though the published spec writes `Ok`). **trend:** Unknown/Up Fast/Up/Stable/Down
Fast/Down. **status:** Online/Warning/Offline/Unknown/Error. **slice_condition:**
Good/Caution/Warning/Drop.

## Metrics API — byte time-series (alpha)

`GET /metrics/v1/access_points/{id}/bytes` and `GET /metrics/v1/accounts/{id}/bytes`.

Params: `start` (req, RFC3339), `end` (req, RFC3339), `interval` (e.g. `15s`/`5m`/`1h`; lowercase
unit s/m/h/d/w), `tz` (optional IANA, default UTC). Response:
`{id, columns:["time","upload","download"], values:[[ts, up, down], ...]}`.

Rules (the CLI checks these before calling): max **500 points** per query; `interval` a multiple of
`10s`; interval > 2h a multiple of `5m`; interval < (end − start).

## Usage API — bulk reports (submit → poll → fetch)

Values in **bytes**. The submit is a POST but non-mutating (generates a read report, expires 24h;
max 10 pending jobs per company → 429).

1. `POST /job/v1/usage/accounts` or `/job/v1/usage/ips` with
   `{start (req, RFC3339), end (optional, defaults now), format ("csv"|"json")}` → `{token}` (202).
2. `GET /job/v1/usage/status/{token}` → status NOT_FOUND/FAILED/IN_PROGRESS/DONE.
3. `GET /job/v1/usage/data/{token}` when DONE.
   - accounts columns: `account, upload, download`
   - ips columns: `ip, account, upload, download` (account always empty, kept for back-compat)

## Data sensitivity

Account names/ids, IPs, MACs, RADIUS usernames, and usage records are customer PII/CPNI. Keep
inside InfoWest systems: no outbound web requests, no writing to logs, no hardcoded keys. Device
inventory and scores (sites, packages, AP/CPE scores) are lower-risk; account/service/usage data
is identity-linked.
