# AireBeam's LibreNMS (`--instance ab`): what is in it and how it is organized

Snapshot 2026-09-19 from `librenms.ab.infowest.com` (26.9.0-dev). Counts drift; the shape
doesn't. AireBeam is a fixed-wireless operator whose network InfoWest's NOC monitors; this
instance is theirs, so InfoWest devices are not in it and vice versa.

## Fleet composition (~940 devices, ~98% up)

| LibreNMS `os` | ~count | What |
|---|---|---|
| `airos` | 440 | Ubiquiti airMAX: Rocket Prism / PrismStation 5AC APs, PowerBeam / LiteBeam / NanoStation CPE. Almost half the instance. |
| `routeros` | 135 | MikroTik RB450Gx4 site routers, CCR2004 aggregation |
| `airos-af60` | 85 | Ubiquiti AF60-LR 60 GHz backhaul |
| `edgeosolt` | 55 | Ubiquiti UFiber OLTs (PON) |
| `epmp` | 50 | Cambium ePMP APs |
| `mimosa` | 25 | Mimosa B5 backhaul |
| `axos` | 20 | Calix E7-2 OLTs |
| `swos` | 17 | MikroTik CSS610 switches |
| `ping` | 16 | ICMP-only hosts, no SNMP |
| `airos-af` / `airos-af-ltu` | 15 / 11 | Ubiquiti airFiber and LTU |
| `netgear` | 14 | Netgear switches |
| `iosxr` | 13 | Cisco core routers |
| `siklu`, `pmp`, `aviat-wtm`, `junos`, `arista_eos`, `flexbng`, `pfsense`, `panos`, `geist-watchdog`, `fs-gbn` | a handful each | |

Roughly 70% of devices are `type=wireless`. SNMP v1 on ~60% (the airOS radios), v2c on the
rest, no v3. All devices are in `poller_group` 0 across 3 pollers.

## Naming

Same convention as `iw`: **hostname is the management IP** on 935 of 936 devices, and the
human name is `sysName` (empty on only 2). About 230 distinct free-form location strings;
~55 devices have no location. `/resources/locations` has ~310 entries, half with coordinates.

**Sites are `ABAP<nn>` codes, carried in the sysName.** About 690 of the 936 sysNames start with
`abap<nn>` followed by the device role (`-mt` MikroTik router, `-sec-e` / `-omni-1` sectors,
`-apswitch`, `-camsec-*`, `-medusasec-*`), and backhaul radios read `abap<a>bh:<b>` — the link
from site *a* toward site *b*. That yields ~116 site codes; ~110 of them also exist as a
location string `ABAP<nn>` carrying the site's coordinates. Town-named locations (`Casa Grande`,
`Florence`, `Eloy, AZ`, `Coolidge`) are where subscriber CPE radios are parked, not sites, and
`MBR<id>` locations are individual premises (the subscriber id) — treat both like customer data,
and never resolve a town name to a single site. Named non-ABAP infrastructure uses whatever
string someone typed (`ely-co` / `elyco` / `core.ely` = Eloy CO; `flo-co`, `stn-co`, `gb-noc` /
`gbcore`, `azc-*`, `811` = the Phoenix data center). The NOC's ClickUp *Site Repository* doc groups
every host by market (`AZC`, `ELY`, `FLO`, `GB`, `STN`, `TPH`, `811`) — see the `iw-clickup`
skill, `references/noc-space.md`. The n8n `site_directory` is InfoWest-only as of 2026-09-19.

## Device groups (16)

`AF60 Radios`, `Alerting Group`, `Calix E7-2`, `Cambium Devices`, `Cambium ePMP APs`,
`Cambium Medusa APs`, `City of Eloy Monitoring`, `Environmental Monitor`, `Everything`,
`IW PagerDuty High Priority`, `Lumen Circuits`, `Mikrotik RTRs`, `Ports 100M or Less`,
`Siklu EH-8010`, `UBNT PON`, `Wireless Backhaul Group`.

`Alerting Group` is the one that matters: it is the scope for every general up/down rule, so a
device outside it can be down for weeks with no alert at all (14 down devices, 4 alerting, at
snapshot time). `groups "Alerting Group"` lists the members.

## Alert rules (11, one disabled)

Only three rules fire on ordinary devices, and they are near-duplicates of each other:

| id | name | severity | scope | what it is |
|---|---|---|---|---|
| 10 | NOC-PagerDuty | warning | `Alerting Group` | `macros.device_down`, 5 min delay — the page |
| 19 | Device up/down | warning | `Alerting Group` | same macro, same delay — fires alongside 10 |
| 2 | Device rebooted | warning | `Alerting Group` | uptime reset |
| 7 | Lumen Circuits up/down | critical | `Lumen Circuits` | device down, 15 min delay (upstream carrier handoffs) |
| 31 | Port status up/down | critical | `City of Eloy Monitoring` | one specific port on one device |
| 32 / 34 / 36 | Eloy CO high temp, BGP Session down/established | warning | single device each | |
| 29 | Fiber Circuit High Usage (80%) | warning, **disabled** | | |

Consequences: a down device in `Alerting Group` produces **two** active alerts (rules 10 and
19) — count devices, not alerts. Everything general is `warning`; `--severity critical` only
ever returns Lumen circuit or Eloy port alerts. There are no sensor, wireless, port-utilization,
or BGP rules with fleet scope, so RF degradation and link saturation are not alerted here; ask
`wireless` / `ports` directly.

Stale alerts are the norm, as on `iw`: at snapshot time every active alert was older than 30
days. Sort by `timestamp`; `outages <device>` gives the real `going_down`.

## PON

~20 Calix E7-2 (`axos`) and ~53 UFiber (`edgeosolt`) OLTs; ONTs are named `sonar_item_<id>`
on Calix and `MBR # <id> - <label>` on UFiber, where the label is frequently the subscriber's
name (CPNI). About a third of ONTs/ONUs are oper-down because they are provisioned but not yet
lit — not an outage. `onts <olt>` / `olt <olt>`; model and thresholds in `olt-ont.md`.

## What works and what it costs

- `wireless <device>` is rich here because of the vendor mix. Per radio: airOS gives `rssi`
  (per chain), `ccq`, `noise-floor`, `capacity`, `clients`, `distance`, `frequency`, `power`,
  `quality`, `rate`, `utilization`; AF60 gives `rssi`, `snr`, `rate`, `distance`, `frequency`;
  ePMP APs give per-subscriber rows (`rssi`, `snr`, `mcs`, `capacity`, `distance`, `quality`
  per SM, so tens of rows per AP); Mimosa gives `snr`, `power`, `rate`, `error-ratio`,
  `noise-floor`, `frequency`.
- Fleet sensor mode works: `/resources/sensors` is ~50k rows (27k `dbm`, 18k `state`) in
  about 5 s, and none are marked deleted.
- `links` returns ~12,800 rows for ~940 devices, nearly all LLDP — airOS radios report every
  neighbor they hear. Filter by device rather than reading the fleet list.
- `ports --search` fleet-wide is ~15k ports, under 2 s.
- Routing is small: ~40 BGP sessions, 4 OSPF neighbors, 4 VRFs. `bgp --down` was empty.
- `eventlog` fleet-wide is dominated by `State` sensor-state events from radios (about 80% of
  rows); use `--type interface` / `--type reboot` and a large `--limit`.
- No `iw` facts carry over: `os` slugs, rule numbers, group names and counts in `SKILL.md` and
  `infowest-instance.md` describe a different network.
