---
name: tarana
description: >-
  Tarana fixed wireless (BNs, RNs): read live status, link health and history from
  InfoWest's telemetry in InfluxDB (scripts/telemetry.py, read-only). Use for which RNs are
  down, SNR, path loss, PER, throughput, uptime, GPS/clock state, worst links, trends for a
  BN, RN or sector, which RN a CPE MAC is behind, and what a Tarana alarm means. Also holds
  the TCS API reference (endpoints, webhooks, subscriber lifecycle) for questions and
  integration code, but makes no API calls. NOT for planning, install, alignment or
  tower-work muting (tarana-deploy), Cambium (cnmaestro-api), coverage (cnheat-api), or QoE
  scores (preseem-api).
---

# Tarana: telemetry for reads, TCS API as reference

BNs stream their own metrics and every connected RN's link metrics to InfoWest's gNMIc
collector (repo `devops/tarana-gnmi` on git.infowest.dev), which writes them to InfluxDB.
That telemetry is how this skill answers questions about the network. Reading it costs
nothing.

**The Tarana Cloud Suite (TCS) API is documentation only.** The whole operator shares
10,000 API calls a month, and running out locks out every integration, so Claude doesn't
call it: no client is bundled and no key is configured. `references/tcs-api.md` keeps the
endpoint knowledge for questions, integration code a person will run, and blast-radius
advice. Anything that needs a call, including every change, is for the user to do in the
TCS portal.

**Status of this skill:** the telemetry side was verified against InfoWest's pilot BN
(one sector) on 2026-11-11. The API reference comes from the vendor OpenAPI spec (v1.5.3)
and has not been verified against a live tenant. When a live result contradicts this file,
trust the live result and record the finding here with a date.

## Where the answer comes from

| Question | Source |
|---|---|
| Is an RN or BN up; what's down right now | `telemetry.py down`, `rns`, `rn`, `bn` |
| SNR, path loss, PER, Rx level, INR, alignment, temperature, CPU, memory | `telemetry.py rn`/`bn`, `history` |
| Throughput: per RN, per sector; plan (SLA) rate as running | `telemetry.py rn`/`bn`, `history` |
| GPS lock and clock state on a BN | `telemetry.py bn` |
| Trends, before/after a change, worst links in the fleet | `telemetry.py history`, `worst` |
| A device that isn't streaming telemetry (exit code 4) | TCS portal (the user looks) |
| Which site or sector a radio is in; everything at a site | TCS portal. Telemetry has serials and hostnames, not the hierarchy; given the BN, `telemetry.py rns` lists its RNs |
| Alarms on a device | TCS portal or alert webhooks; `references/alarms.md` for what each means |
| Which RN a subscriber CPE MAC is behind; the MACs behind an RN | `telemetry.py mac` |
| Any change: config, SLA, VLAN, reboot, upgrade, speed test, mute | The user, in the TCS portal. Give the blast radius from `references/tcs-api.md` first |

All paths below are relative to this skill's directory.

## What's bundled

- **`scripts/telemetry.py`**: stdlib-only, read-only InfluxDB CLI (see the next section).
- **`references/influx-data.md`**: how the telemetry is stored (measurement per BN, field
  names, tags), InfluxQL quoting rules, verified units, and query recipes. Read it before
  writing a raw `query` or any Grafana panel.
- **`references/alarms.md`**: every documented alarm, grouped by what to do next, with
  thresholds and the BN alarms that mean a sector is about to drop.
- **`references/telemetry.md`**: telemetry streaming: how it's configured in TCS
  (collector, interval, which sectors stream), sizing, and the metric paths and enums.
- **`references/tcs-api.md`**: the TCS API reference: quota, data model, current endpoint
  versions, async operations, config changes, subscriber lifecycle, blast radius, alert
  webhooks, gotchas. It points to `endpoints-cheatsheet.md`, `overview.md` and the vendor
  spec `openapi.json` (search it rather than reading it whole).
- **`.env.sample`**: env var documentation.

## Telemetry (InfluxDB): the default for reads

Set `TARANA_INFLUX_USER` and `TARANA_INFLUX_PASSWORD` in `~/.config/infowest/.env`
(`TARANA_INFLUX_URL` and `TARANA_INFLUX_DB` default to InfoWest's server and the `tarana`
database). If they're missing, point the user at `.env.sample`; don't ask for the password
in chat.

**Never write to this database.** The credentials currently in use can write, and the
telemetry is the only history there is: a stray `DROP`, `DELETE` or `SELECT ... INTO`
loses or corrupts data nobody can re-collect. `telemetry.py` only sends `GET /query`
(InfluxDB 1.x refuses writes over GET) and its `query` command rejects anything but a
single `SELECT` or `SHOW` without `INTO` (it refuses `;` and the word `into` anywhere,
even inside a name or string). Use it rather than `curl` or another client, and
don't build a workaround if it refuses a statement.

```bash
python3 scripts/telemetry.py bns                      # BNs streaming, hostname <-> serial
python3 scripts/telemetry.py rns BN-EXAMPLE-PEAK-1    # RNs on a BN: status, SNR, PER, rate, uptime
python3 scripts/telemetry.py rn RN-EXAMPLE-1001       # one link: status, SLA, per-carrier RF, aim, capacity
python3 scripts/telemetry.py bn S111F1202200226       # carriers, GPS/clock, sector throughput, PSU
python3 scripts/telemetry.py history RN-EXAMPLE-1001 dl-snr --since 7d --every 1h [--csv]
python3 scripts/telemetry.py worst dl-snr --n 10      # lowest mean DL SNR across all RNs
python3 scripts/telemetry.py down                     # RNs not UP, devices that stopped reporting
python3 scripts/telemetry.py mac 00:00:5e:00:53:01    # which RN a CPE MAC is behind (or give an RN)
python3 scripts/telemetry.py metrics                  # metric names, units, field paths
python3 scripts/telemetry.py query 'SHOW MEASUREMENTS'
```

Devices are given by serial or hostname, whole or in part: an exact match wins, otherwise
every word typed must appear in the hostname or serial, ignoring case, spacing and
punctuation, so an account number or any other part of the hostname is enough. A number
matches only a whole number (`1002` doesn't find `100234`). A partial match prints
`matched '<hostname>' (<serial>) by partial name` on stderr; check it is the device the user
meant before reporting. Several matches exit 2 with the candidates listed; ask the user
which one rather than picking. Every command except `query` (always JSON) and `metrics`
takes `--since`; every command except `query` takes `--json`.

- **Coverage is partial.** Telemetry is switched on per sector or region in TCS, so a
  device that isn't streaming exits with code 4 ("not in telemetry"). Say telemetry
  doesn't cover it yet and point the user to the TCS portal. On 2026-11-11 one pilot
  sector streamed; `worst` and `down` have only run against that one BN.
- **`down` checks two things:** an RN whose latest status isn't UP, and any device with no
  points for `--stale` (default 10 min). A dropped RN (reboot observed 2026-11-12) gets one
  event-driven DOWN point, reason `rn:unknown` rather than the cause, then **no points at
  all** until it reconnects, so its latest status stays DOWN; an RN reboot took about 5 min.
  The first point after reconnecting has link uptime and SNR at 0; skip it when averaging.
- **`rns` lists only RNs still on that BN** (an RN that moved to another BN is left out)
  and marks an RN `(stale)` (`stopped_reporting` in `--json`) when it has sent nothing for
  `--stale` (default 10 min). A stale row's values are the last it sent, not current, so
  leave it out of "right now" answers and say it stopped reporting.
- **For a weak link, start with `rn`.** `excess_path_loss_db` is path loss above free space
  at the RF range: a few dB is a clear path, 20+ dB means something blocks it (terrain,
  structure, trees) however close the RN is. `aim_error_deg` (RN azimuth vs its bearing to
  the BN) and `bn_offboresight_deg` separate pointing from obstruction, and a carrier with
  high `inr_max` that other RNs on the same frequency don't see is interference local to
  that RN. Fewer carriers or low `potential_dl_kbps` against the SLA shows what the plan
  can't reach. Carriers the RN stopped reporting within `--since` are left out, with a
  note on stderr. These come from install coordinates, which the CLI doesn't print, but
  azimuth, aim error and distance from the BN still locate the subscriber to within
  metres, so `rn` output is CPNI (see Data handling). A terrain profile needs the
  coordinates themselves, so query them only when the user asks.
- **The alignment metric moved in software 4.x.** `rn` and `history … align-metric` read
  the field that matches the RN's software; RNs below 4.x also send the 4.x field with
  unrelated values (~126 seen), so don't query it raw for them. `history` warns when the
  window spans a 3.x→4.x upgrade (the earlier points use the other field) or when the
  version is unknown (it falls back to the 4.x field).
- **`mac` takes a MAC or prefix of at least the OUI** (any separator) and finds the RN it's
  behind, or takes an RN and lists the MACs behind it, from the RN's bridge table (one
  entry per MAC and VLAN, refreshed every collector interval). An exact RN hostname or
  serial is tried first, since some hostnames are MAC-shaped; then the MAC; then a partial
  RN name. A 6–12 digit account number therefore reads as a MAC prefix: run `rn <account>`
  first and pass the serial it prints. `type` is the raw `entry-type` enum, undocumented;
  `1` is all that's been seen (pilot, 2026-11-13). **No match (exit 0) means no streaming
  RN learned the MAC in `--since`**, not that it isn't on Tarana: telemetry covers only
  streaming sectors, so point the user to the TCS portal's MAC search.
- **Report units as the CLI prints them.** Rates are Kbps (divide by 1000 for Mbps), PER
  is 0–1, uptime is a duration. `history` prints a min/max/last summary; use `--csv` when
  the user wants the points or a chart.
- Recent data only goes back as far as the collector has run, and unsigned fields
  (rates, counters, uptime) only from 2026-11-11 20:54 MST, with a gap from 2026-11-17
  12:05 to 2026-11-18 00:17 MST (see `references/influx-data.md`).

## Alarms

Telemetry carries no alarms; the user reads them in the TCS portal or gets them by alert
webhook. When they bring one, quote its `recommendedAction` if they have it, then use
`references/alarms.md` for context. **On a BN, GPS Lock Lost, Reference Clock Unlocked or
GPS Satellites Low means the BN will mute itself after 30 minutes of holdover, dropping
every RN on the sector.** Escalate these as an imminent outage, not a warning, and check
the BN's `gps_lock` and `clock` in `telemetry.py bn`.

## Data handling

Subscriber CPE MACs, RN hostnames, coordinates and custom attributes can identify
customers, so treat them as CPNI. The same goes for the telemetry database, which carries
RN hostnames and serials for every subscriber. Keep them in internal tools and local files; don't put
them in web searches, external requests or anything customer-facing.
