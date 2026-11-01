# Tarana telemetry in InfluxDB

How InfoWest's Tarana telemetry is stored, and how to query it when `scripts/telemetry.py`
has no command for the question. Verified against the pilot BN on 2026-11-11.

## Where it lives

| | |
|---|---|
| Server | InfluxDB **1.x** (1.13 since 2026-11-17; InfluxQL, not Flux), `TARANA_INFLUX_URL` |
| Database | `tarana` (`TARANA_INFLUX_DB`) |
| Writer | gNMIc (Tarana's fork) in repo `devops/tarana-gnmi`, deployed on host `poller` |
| Dashboards | Grafana in the same repo: folder **Tarana**, dashboards "Tarana BN" and "Tarana RN link" |

Read only. `telemetry.py query` runs one `SELECT` or `SHOW` over `GET /query`; see SKILL.md
for why nothing else is allowed.

## Shape of the data

- **One measurement per BN, named by its serial** (e.g. `S111F1202200226`). `SHOW
  MEASUREMENTS` lists every BN that has ever streamed.
- **Field names are full gNMI paths**: `/system/state/uptime`,
  `/connections/connection/state/dl-snr`. The app note and `telemetry.md` write RN paths as
  `/connection/...`; in the database they are `/connections/connection/...`.
- **RN metrics live in their BN's measurement**, told apart by tags. There is no RN
  measurement; to find an RN, search every BN (`FROM /.*/`).
- Points arrive every collector interval (60 s on the pilot), one timestamp per push. RN
  status changes are also pushed the moment they happen, off that cadence.
- **A dropped RN stops appearing.** Observed on an RN reboot (2026-11-12): one
  event-driven point with status 2 and `last-change-reason` `rn:unknown` (link fields
  absent), then no RN points until it reconnects about 5 minutes later, with status 1,
  `rn:reboot`, and link uptime and SNR at 0 for the first sample. So `last(status)` shows
  DOWN for the whole outage, a time-bucketed status panel shows gaps rather than DOWN, and
  0 SNR samples drag a `mean()` down.
- **Timestamps come back as epoch seconds** (`telemetry.py` asks for `epoch=s`). In a
  `WHERE` clause a bare integer means nanoseconds, so append `s`: `time >= 1700000000s`.

| Tag | On | Meaning |
|---|---|---|
| `connection_device-id` | RN fields | RN serial |
| `connection_id` | RN fields | Link index on the BN |
| `radio_id`, `radio_frequency` | per-carrier fields | Carrier index, centre frequency in **kHz**. An RN's `radio_id` doesn't map to the same frequency as on another RN, so group RN carriers by `radio_frequency` |
| `entry_mac-address`, `entry_vlan` | RN MAC-table fields | A MAC learned behind the RN (lowercase, colon-separated) and its VLAN. CPNI |
| `interface_name` | port counters | `gi1`, `ex1`, `ex2` on a BN; RN Ethernet ports under `/connections/...` |
| `component_name` | temperature, PSU, memory, part/software | `sys`, boards, PSUs |
| `cpu_index` | CPU | Core |
| `bn_hostname` | `/system/state/hostname` points only | BN hostname, added by InfoWest's collector |
| `rn_hostname` | `/connections/connection/system/state/hostname` points only | RN hostname, added by InfoWest's collector |
| `source` | everything | BN management IP (the collector strips the port) |
| `subscription-name` | everything | Collector subscription; ignore |

Hostnames are also plain fields, so the reliable way to map hostname to serial is
`SELECT last("/system/state/hostname") FROM /.*/ WHERE time > now() - 1h` (BNs) or the RN
equivalent `GROUP BY "connection_device-id"`; that's what `telemetry.py` does. A hostname
defaults to the serial until someone sets it, and nothing forces hostnames to be unique.

## Quoting: the mistake that returns nothing

- **Double-quote every field name** (`"/connections/connection/state/dl-snr"`) and every
  tag key with a hyphen (`"connection_device-id"`). Unquoted, the slashes and hyphens break
  the parse, or worse, parse as something else.
- **Single-quote tag values**: `WHERE "connection_device-id" = 'S111F1202200226'`.
- A quoting mistake usually returns **an empty result, not an error**. Before concluding a
  field has no data, check the name against `SHOW FIELD KEYS FROM "<bn serial>"`.
- **Never `GROUP BY *` or `GROUP BY "source"`.** `*` explodes into one series per tag
  combination; `source` changed format once, so old and new points split.

## Units (checked against live values)

| Field (suffix) | Unit | Note |
|---|---|---|
| `counters/dl-rate`, `ul-rate`, `*-peak-rate` | Kbps | Peak = highest in the last 150 s |
| `/connections/global/state/dl-subscriber-rate`, `ul-...` | Kbps | Sector aggregate |
| `sla/state/dl-peak-rate`, `ul-peak-rate` | **Mbps** | The RN's plan, as running. Multiply by 1000 before plotting with the rates |
| `counters/dl-bytes`, `ul-bytes`, interface `in-pkts` etc. | cumulative | Use `non_negative_derivative(last(...), 1s)` for a rate |
| `counters/*-packet-error-rate` | 0–1 | After ARQ |
| `state/uptime`, `system/state/uptime` | s | |
| `state/boot-time` | **epoch seconds** | The app note says nanoseconds; live values are seconds |
| `resource-utilization/avg`, `memory/utilized`, CPU `total/avg` | % | |
| `clock/state/gps/average-snr` | unconfirmed | App note says tenths of a dB; live values (~37) don't fit that |
| `radios/radio/state/potential-capacity/dl/avg`, `ul/avg` (RN, per carrier) | Kbps, assumed | Unit not documented; ~200,000 per 40 MHz carrier fits Kbps |
| `radios/global/state/align-metric/instant` (RN) | dB | Software 4.x+. Below 4.x use `state/alignment-metric/instant`; older RNs send both, and the 4.x field reads ~126 on them |
| `system/install/state/azimuth`, `tilt` (BN and RN) | degrees | As installed, not measured |
| `system/install/state/height-agl` | m | Empty on the pilot BN |
| `system/install/state/latitude`, `longitude` | degrees | Install location. RN coordinates are subscriber locations: CPNI |
| Status fields | enum | Tables in `telemetry.md` |

**Unsigned fields have gaps: nothing before 2026-11-11 20:54 MST, and nothing from
2026-11-17 12:05 to 2026-11-18 00:17 MST.** InfluxDB 1.x rejects unsigned integers, and
both times the collector silently dropped every unsigned field (rates, counters, uptime,
active connections, memory) while signed and float fields kept arriving. An empty
result for one of these fields in either window is missing data, not an idle link.

## Recipes

Replace the serials; `$__interval`-style Grafana macros don't exist outside Grafana.

```sql
-- Latest link metrics for every RN on one BN
SELECT last("/connections/connection/state/status") AS "status",
       last("/connections/connection/state/dl-snr") AS "dl_snr",
       last("/connections/connection/state/counters/dl-rate") AS "dl_kbps"
FROM "S111F1202200226" WHERE time > now() - 15m GROUP BY "connection_device-id"

-- One RN's DL SNR, hourly, last week
SELECT mean("/connections/connection/state/dl-snr") FROM "S111F1202200226"
WHERE "connection_device-id" = 'S111F1202200999' AND time > now() - 7d
GROUP BY time(1h) fill(none)

-- Sector throughput, 5-minute buckets
SELECT mean("/connections/global/state/dl-subscriber-rate") AS "dl",
       mean("/connections/global/state/ul-subscriber-rate") AS "ul"
FROM "S111F1202200226" WHERE time > now() - 24h GROUP BY time(5m) fill(none)

-- RN downlink volume as a rate (bits/s) from the byte counter
SELECT non_negative_derivative(last("/connections/connection/state/counters/dl-bytes"), 1s) * 8
FROM "S111F1202200226" WHERE "connection_device-id" = 'S111F1202200999' AND time > now() - 6h
GROUP BY time(5m) fill(none)

-- How many times an RN's link left UP in the last day (status samples that weren't 1)
SELECT count("last") FROM (SELECT last("/connections/connection/state/status") FROM "S111F1202200226"
  WHERE "connection_device-id" = 'S111F1202200999' AND time > now() - 1d GROUP BY time(1m))
WHERE "last" <> 1

-- Which fields a BN sends
SHOW FIELD KEYS FROM "S111F1202200226"
```

Keep result sets small: a `GROUP BY time()` over days at the raw interval on every RN
returns hundreds of thousands of rows. Bucket to the question (1h for a week, 5m for a day).
