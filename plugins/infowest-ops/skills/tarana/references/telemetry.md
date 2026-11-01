# Tarana telemetry streaming

The REST API has no metric history. Time series come from **telemetry streaming**: BNs push
gNMI data to a collector you run, at a fixed interval. This file covers what the API
controls and what the collector receives. Source: Telemetry Streaming app note v2.5
(2026-10), the spec, and Tarana's sample `telemetry_cfg.yml`. InfoWest's pilot sector
confirmed the flow, the path list and the units marked below on 2026-11-11. To read the
data, use `scripts/telemetry.py`; storage details are in `influx-data.md`.

## How it flows

```
BN (gNMI dial-out) ──► collector host:port (Tarana's gNMIc fork, `gnmic listen`) ──► outputs
                                                                    (file, stdout, InfluxDB, ...)
```

- **BNs dial out to the collector.** TCS pushes the collector address to the devices; it
  does not relay the data. The collector must be reachable from the BNs' management
  network, so the BNs need a route to it; it doesn't need to be on the internet.
- **RN metrics arrive inside the BN's stream** under the `/connection/...` subtree, one
  entry per connected RN. You don't configure RNs individually.
- Minimum device software 0.997.028.00. IPv6 collector endpoints need 3.207.002.00+.

## Configure it (API or portal)

Portal: Admin → Network Configuration → edit Operator → Telemetry. API equivalent:

| Step | Call |
|---|---|
| Create collector | `POST /v1/network/operators/collectors` `{"name","host","port","intervalSeconds","authMethod","accessKey"}` |
| List / read / replace / delete | `GET /v1/network/operators/collectors[/{name}]`, `PUT`, `DELETE` |
| Operator default | `PATCH /v2/network/operators`: `/telemetryCollectorId` (the collector's `id`), `/telemetryEnabled` |
| Region override | `PATCH /v1/network/regions/{region}`: `/telemetryOverrideEnabled` true, then `/telemetryCollectorId`, `/telemetryEnabled` |
| Sector override | Sector PATCH: `/telemetryOverrideEnabled`, `/telemetryEnabled` only. A sector can switch streaming on or off but can't pick its own collector |

All three are JSON Patch arrays with `op: replace`. Read the current state back from
`GET /v2/network/operators`, the region, or the sector (`telemetryCollector` object).

| Field | Values |
|---|---|
| `intervalSeconds` | 60, 300, 900, 1800, 3600 (portal: 1, 5, 15, 30, 60 min). Default 60 |
| `authMethod` | `1` = NO_TLS ("HTTP mode"), `2` = ONE_WAY_TLS ("Secure mode", TLS 1.3) |
| `accessKey` | Secure mode only. 8–64 alphanumeric. Must match `access-key` in the collector config |

Secure mode prerequisites: device SYS software 2.0+, and the collector presents a
certificate from a public CA. Treat `accessKey` like a password: env var or file, never in
a command line or committed config.

Enabling streaming at the operator level turns it on for **every BN in the network**.
Tell the user that scope before they enable it.

## The collector host

- Linux. Tarana's gNMIc is a private fork (`github.com/TaranaWireless/gnmic`, tag
  `v0.30.0-tw2`, Go 1.19+). Tarana Support grants repo access or supplies a prebuilt
  binary. The prebuilt binary is **Linux x86-64**; it won't run on macOS or ARM.
- Start it:

  ```bash
  chmod +x gnmic
  ./gnmic listen --address <SERVER_IP>:<PORT> --org Tarana --config telemetry_cfg.yaml
  ```

- `telemetry_cfg.yaml` defines `outputs`. Tarana's sample ships `flat`/`string` to stdout
  and commented-out `json` file and `influxdb` outputs. InfluxDB is the only sink Tarana has
  verified; anything else gNMIc supports (Prometheus, Kafka, NATS, ...) is untested by
  Tarana. Secure mode adds `tls-cert`, `tls-key` and `access-key` at the top level.
- The port must be open from the BNs to the collector. If it isn't, BNs raise
  `Dialout Not Reachable` (resource: Streaming Telemetry).

**InfoWest's collector** is the `devops/tarana-gnmi` repo (gNMIc plus Grafana, writing to
InfluxDB 1.x); its README and CLAUDE.md hold the deployment details. Three findings from
it apply to any Tarana gNMIc + InfluxDB 1.x setup:

- Convert unsigned fields to int with an `event-convert` processor that names them.
  InfluxDB 1.x rejects unsigned integers, and gNMIc's own uint64 conversion runs only
  when a health check reports a 1.8 server, so on any other 1.x version every unsigned
  field (rates, counters, uptime) is dropped with nothing in the logs. A new unsigned
  field from a firmware update is dropped the same way until it is added to the list.
- The `source` tag is `ip:port`, and the port changes on every reconnect, multiplying
  series. Strip it with an `event-strings` processor.
- Tarana's build logs the whole output config at startup, InfluxDB token included. Treat
  the collector's logs as holding a credential.

**Sizing:** each update is about 40 KB per BN and 35 KB per RN. Raw volume per day is
`(BNs × 40 KB + RNs × 35 KB) × (86400 / intervalSeconds)`. For example, 20 BNs and 1,000 RNs
at 300 s is about 36 MB per interval, or about 10 GB a day before database compression.
Pick the interval with that in mind.

## What you get

Paths are relative to the BN's root. RN paths sit under `/connection/` in the BN stream;
the full field names as stored are `/connections/connection/...` (`influx-data.md`).
The version column is the minimum device software. The app note has the full list
(~150 paths).

### Worth graphing

| Path | Unit | Meaning |
|---|---|---|
| `/connection/state/status` | enum | RN link state (below) |
| `/connection/state/uptime` | s | RN link uptime |
| `/connection/state/dl-snr`, `ul-snr` | dB | Average SNR while passing traffic |
| `/connection/state/path-loss` | dB | BN↔RN path loss, excluding antenna gains |
| `/connection/state/rf-range` | m | RF path distance |
| `/connection/state/counters/dl-rate`, `ul-rate` | kbps | Latest rate, sampled every 30 s |
| `/connection/sla/state/dl-peak-rate`, `ul-peak-rate` | **Mbps** | Plan rate as running (not kbps like the counters) |
| `/connection/state/counters/dl-peak-rate`, `ul-peak-rate` | kbps | Peak over the last 150 s |
| `/connection/state/counters/dl-bytes`, `ul-bytes` | bytes | Counters |
| `/connection/state/counters/dl-packet-error-rate`, `ul-...` | 0–1 | PER after ARQ |
| `/connection/radios/global/state/align-metric/instant` | dB | Alignment, software 4.x+ (`/connection/state/alignment-metric/instant` below 4.x) |
| `/connection/state/data-vlan`, `sla-profile` | | RN service config as running |
| `/connection/state/last-change-reason[-message]` | | Why the link last changed state |
| `/global/state/active-connections` | count | RNs on the BN |
| `/global/state/dl-subscriber-rate`, `ul-subscriber-rate` | kbps | BN aggregate throughput |
| `/global/state/resource-utilization/avg` | % | BN airtime utilization |
| `/radio/state/rx-signal-level/avg` | dBm | Per carrier |
| `/radio/state/interference-noise-ratio/max` | dB | Max INR over 30 s, per carrier |
| `/radio/state/operating-frequency` | **kHz** | Per carrier |
| `/state/uptime`, `/state/boot-time` | s / s epoch | BN uptime and last boot. The app note says boot-time is in ns; live values are epoch seconds |
| `/cpus/cpu[index=0]/state/total/avg` | % | CPU |
| `/components/component[name=sys]/state/temperature/avg` | °C | Alarm at 95 (G1) / 83 (G2) |
| `/components/component[name=sys]/power-supply/state/output-voltage` | V | Normal 46–56; alarms outside it (see `alarms.md`) |
| `/interface[name=gi1\|ex1\|ex2]/state/counters/*` | | BN data ports: 1G copper, two 10G fiber |

`dl-`/`ul-interference-signal-ratio/avg` are deprecated; use
`interference-noise-ratio/max`. The CPU "instant" path is deprecated in favor of `avg`.

### Enums

| Path | Values |
|---|---|
| RN `/connection/state/status` | 1 UP, 2 DOWN, 3 CONNECTED (waiting for auth/spectrum), 10 UNKNOWN, 11 CONNECTION_ATTEMPT |
| BN `/radio/state/status` | 1 UP, 2 DOWN, 5 CALIBRATING, 11 SPECTRUM_ACQ, 13 WAIT_ALL_CARRIERS, 14 SPECTRUM_SCAN, 15 CAC, 99 UNKNOWN |
| `clock/state/gps/lock-status` | 0 UNKNOWN, 1 UNLOCKED, 2 LOCKED2D, 3 LOCKED3D |
| `clock/state/status` | 0 UNKNOWN, 1 FREERUN, 2 HOLDOVER, 3 LOCKED, 4 GPS3D_LOCKED |
| `software/state/upgrade-status` | 0 IDLE, 1 DOWNLOAD_IN_PROGRESS, 2 DOWNLOAD_FAILED, 3 HASH_CHECK_FAILED, 4 INSTALL_IN_PROGRESS, 5 INSTALL_FAILED, 6 SOFTWARE_UPGRADE_COMPLETE, 7 DOWNLOAD_COMPLETE |

GPS `average-snr`: the app note says tenths of a dB, but live values (~37) don't fit that.
Treat the unit as unconfirmed.

## Short bursts: special metrics mode

The spec has `POST /v1/network/radios/{sn}/start-special-metrics-mode` and
`stop-special-metrics-mode` ("special telemetry mode"), with status at
`GET .../special-metrics-mode-status`. Neither the spec nor the app note says what it changes.
Presumably it's a temporary higher-detail mode for troubleshooting one radio. Confirm with
Tarana Support before relying on it, and stop it when you're done.
