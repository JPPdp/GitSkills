---
name: bequant-api
description: >-
  Read-only CLI for Bequant BQN, the inline traffic optimizer and QoE box: subscribers by IP
  or ID with rate policy, groups and quota; rate policies; per-subscriber, per-group and
  whole-node time series (bandwidth, access and Internet latency, retransmission, congestion,
  traffic at max speed, flows, volume, DPI app mix); bulk QoE and DPI for every subscriber or
  group at once. Use whenever the user mentions Bequant or BQN, subscriber or tower latency or
  congestion from the optimizer, or which apps a subscriber uses. NOT the Bequant crypto
  exchange, and NOT Preseem (preseem-api).
---

# Bequant BQN API (read-only)

Query a Bequant BQN through `scripts/bqn.py`. The BQN sits inline with subscriber traffic and
measures it per subscriber IP. It sees TCP latency on the access side (BQN to customer) and the
Internet side, retransmissions, congestion, and the DPI app mix. The CLI sends GET requests only
and refuses any other method. It can't change a rate policy, block a subscriber, or edit a group.
Those writes change what customers get, so make them in the BQN GUI, and only after the
production-change check (scope and blast radius, then confirmation).

`api.bequant.io` is a crypto exchange that shares the name. The BQN's API reference is
https://bqn-api-rest.readme.io.

## Setup

InfoWest's BQN (`bqn-tdc.infowest.com`) is built in, so `~/.config/infowest/.env` only needs the
credentials:

```bash
BQN_USER=
BQN_PASSWORD=
```

Get the login from NetOps through Bitwarden. **It can write:** a BQN can't scope a REST user to
read-only, so this password can change policies and subscribers, and only the CLI's GET-only rule stands
in the way. Don't use it with curl or other clients, and keep it out of chat. REST users and the client
IPs allowed to connect are set in the BQN GUI under External Systems > REST API.

`BQN_URL` overrides the address. For another BQN set `BQN_<SLUG>_URL` / `_USER` / `_PASSWORD` and pass
`--instance <slug>`.

For this BQN only, the CLI accepts Bequant's factory certificate by fingerprint, so no TLS setting is
needed. That is better than no check, but weak: Bequant probably ships the same certificate and key on
other BQNs. Once the BQN has its own certificate, take it out of `FACTORY_CERT_INSTANCES` in `bqn.py`.
Setting `BQN_CA_BUNDLE` (for a private CA) turns the exception off too.

## Usage

Run the CLI by its full path under this skill's base directory:

```bash
python <skill-dir>/scripts/bqn.py <command> [options]
```

The default output is a table. Add `--json` for the API's own JSON or `--csv` for a spreadsheet.
`--json` still hides single-customer groups (see `--kind` below), and `bulk-dpi --json` carries the
BQN's sampled volumes, not the corrected ones in the table. The API has no pagination.

### Who is this subscriber, and what are they on

```bash
python <skill-dir>/scripts/bqn.py subscriber --ip 100.64.1.10
python <skill-dir>/scripts/bqn.py subscriber --id 1000000@example.net
python <skill-dir>/scripts/bqn.py subscribers --group 540 --policy silver21_res-U-silver21_res-D
python <skill-dir>/scripts/bqn.py subscribers --blocked
python <skill-dir>/scripts/bqn.py policies                 # every rate policy, in Kbps
python <skill-dir>/scripts/bqn.py groups                   # sites and BNGs, with member counts
python <skill-dir>/scripts/bqn.py groups 540               # one site
```

`subscriber` shows `policyRate` and `policyAssignedBy` (rest, radius, billing or rules), which
tell you where the plan came from. It also shows the RADIUS fields (`userName`,
`callingStationId`, `nasId`, `nasIpAddress`), `subscriberBlock` and the groups. Blocking can come
from REST, billing, a quota or a rate policy.

### Time series: one subscriber, one group, or the whole node

```bash
python <skill-dir>/scripts/bqn.py series latency --ip 100.64.1.10 --period 48
python <skill-dir>/scripts/bqn.py series bandwidth --id 1000000@example.net --interval 15 --period 6
python <skill-dir>/scripts/bqn.py series congestion --group 540 --summary
python <skill-dir>/scripts/bqn.py series dpi-down --ip 100.64.1.10 --top 10
python <skill-dir>/scripts/bqn.py series volume --node --period 168 --interval 60 --summary
```

The metrics are `bandwidth`, `latency`, `retransmission`, `congestion`, `max-speed`, `flows`,
`volume`, `dpi-down` and `dpi-up`. Groups don't have bandwidth or DPI (use `bulk-dpi groups`), and
the node doesn't have bandwidth. `--interval` is minutes per point and `--period` is hours back (up
to 2232, about 3 months). The last point is the interval still in progress, so its volume is
partial. `--summary` prints min, average and max, plus totals for volume and flows created. Blank
means the BQN had no data.

### Bulk: rank every site, group or subscriber at once

```bash
python <skill-dir>/scripts/bqn.py bulk-metrics groups --kind site --from 2026-12-10T19:00-07:00 \
  --duration 240 --sort accessCongestion --min-mb 10000 --top 20
python <skill-dir>/scripts/bqn.py bulk-metrics subscribers --from 2026-12-10T19:00-07:00 --duration 120 \
  --metrics accessRttP80,accessRtx,dnVolume --sort accessRtx --min-mb 500 --top 50
python <skill-dir>/scripts/bqn.py bulk-dpi groups --kind site --from 2026-12-10T19:00-07:00 --duration 240
```

`bulk-metrics` covers `accessRttMin`, `accessRttMed` and `accessRttP80` (ms, BQN to customer),
`inetRttMin` (ms), `accessRtx` and `inetRtx` (% loss), `accessCongestion` (%), and `dnVolume` and
`upVolume` (MB). Sites ranked by access latency or congestion at busy hour point to oversold
towers. Use `--min-mb` on any ranking, or nearly idle entries with one bad sample float to the top.

`bulk-dpi` lists each item's volume and its top apps by share of that volume. Most subscribers have
no app data over a short window; those show `(no app data)`. `(not sampled)` is traffic from hours with
no app sample, and `(other/unclassified)` is traffic outside the named apps.

Limits, measured 2026-12-16:

- The BQN abandons a bulk query after 10 seconds (`Transaction expired`). Two days is the
  most that worked for `bulk-metrics`, one day for `bulk-dpi`. Split anything longer.
- Bulk data goes back about 30 days. Use `series` for older data (about 3 months).
- `series dpi-down` and `dpi-up` hit the same 10-second limit: `--period 168` worked for the node, 336
  didn't. The other series worked over the full 3 months.
- `--from` with no time zone means the BQN's clock, which is Mountain time. Add `-07:00` (MST),
  `-06:00` (MDT) or `Z` anyway.

### Anything else

`raw <path> [--query k=v]` GETs any `/api/v1` path (it refuses `..`, `//`, encoded slashes and full
URLs). `references/bqn-api.md` documents every endpoint, including the writes the CLI leaves out,
and where the BQN departs from Bequant's docs. Read it before using `raw` output or writing an
integration.

## How InfoWest's data maps (verified 2026-12-16, R5.4.1)

- **Groups come from the RADIUS NAS-ID.** There are no tower, sector or OLT groups.

  | Kind | Name on the BQN | What it is |
  |---|---|---|
  | `site` | `"site=540"`, quotes included | AMS site 540, a whole tower or POP |
  | `bng` | `tdcASR9k1-BNG-2` | sessions with no site, per BNG |
  | `account` | `"account=…"` | one AMS account |
  | `dual-stack` | `DS-<login>` | one login's IPv4 and IPv6 together |

  The CLI takes `540` or `site=540` and adds the quotes. Listings hide `account` and `dual-stack`,
  which are one customer each (over 95% of groups). `--kind any` shows them.
- **Site names** are in AMS: `SELECT id, name FROM sites WHERE id IN (540, 380)` in the
  `authenticate` DB (`ams-db` skill). Without AMS access, report the site number. To go the other
  way, from a tower name to its number, use `WHERE name LIKE '%<name>%'` in the same table.
  Without AMS, Icinga's `hosts --match "*<name>*"` (icinga-api) shows each host's `site_id`; the
  glob checks host and display names, which are often the site alias (`SGU.CRK-…`), not the
  tower name. Read it off the tower's APs: a backhaul host there can carry its far end's site
  number instead.
- **`subscriberId` is the PPPoE/RADIUS login**, the same as AMS `users.userID`, realm included. It is
  not a Sonar account number. Dual-stack customers have one ID and two IPs, so prefer `--id`.
- **About 45% of entries have no RADIUS data.** Their `subscriberId` is their own IP and they sit on
  `rate-default`, which has no limit. So `rate-default` doesn't mean a customer lost their plan, and
  a site group covers only the RADIUS subscribers there.
- **Policy names are up-down**: `100M_CIR-200M_CIR` is 100 Mbps up and 200 down. CIR is the committed
  rate and MIR the burst ceiling. Check with `policies <name>`.
- **Other BQNs aren't reachable here yet.** Fiber Fast Homes has several, one per location, some on
  private addresses. They and the D3C box (in front of the vBNG test) have no REST user.

## Reading the numbers

- **Access vs Internet:** "access" (latency `dataDownlink`, `accessRtt*`, `accessRtx`) is the leg
  from the BQN to the customer, which is our network: radio, PON or the drop. "Internet"
  (`dataUplink`, `inetRtt*`, `inetRtx`) is the leg from the BQN out to the far server. High access
  latency or retransmission with a normal Internet side points at our plant.
- **Units:** bandwidth in Mbps, rate policies in Kbps, volumes in MB per interval, quotas in kB.
- **Congestion** is the share of traffic the BQN saw under congestion. **max-speed** is the share
  of traffic close to the subscriber's plan speed. A high max-speed with low congestion means the
  plan is the limit, not the network.
- **App shares are estimates.** They look sampled: one subscriber's hour often lands entirely on one
  app. Trust them for a site or a day, not for one customer's hour.

## Data handling

Subscriber IPs, IDs, RADIUS usernames and calling-station IDs, per-subscriber usage, and DPI app
history are customer PII and CPNI. So are `account` and `dual-stack` group names, which carry an
account number or a login. Keep them in InfoWest systems. Don't paste them into web searches or
outside tools, and don't write them to logs. Site, BNG and node metrics carry no subscriber identity. Never print `BQN_PASSWORD`.
