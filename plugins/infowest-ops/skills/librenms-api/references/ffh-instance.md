# Fiber Fast Homes' LibreNMS (`--instance ffh`): what is in it and how it is organized

Snapshot 2026-09-19 from `librenms.ffh.infowest.com` (26.9.0-dev). Counts drift; the shape
doesn't. Fiber Fast Homes (FFH) is a fiber operator whose network InfoWest's NOC monitors; this
instance is theirs. There are **no wireless access radios** — RF questions here mean Cradlepoint
LTE signal, nothing else.

## Fleet composition (~365 devices, ~95% up)

| LibreNMS `os` | ~count | What |
|---|---|---|
| `ping` | 90 | ICMP-only hosts: no SNMP, no hardware/sysName, mostly no location. A quarter of the instance. |
| `poweralert` | 65 | Tripp Lite UPS / ATS (SMART1500CRMXL) |
| `routeros` | 50 | MikroTik CRS317 switches, CCR1036 / CCR2116 routers |
| `geist-watchdog` | 36 | Geist environmental sensors (temperature, humidity) |
| `wipipe` | 36 | Cradlepoint IBR600C LTE out-of-band routers |
| `axos` | 32 | Calix E7-2 OLTs |
| `fortigate` | 16 | FortiGate 200F firewalls |
| `edgeosolt` | 15 | Ubiquiti UFiber OLTs |
| `junos` | 9 | Juniper EX4100 / QFX5120 switches |
| `eatonupsm2` | 7 | Eaton 9PX UPS |
| `iosxr` | 5 | Cisco NCS-55A2 core |
| `linux`, `generic` | 3 | |

By `type`: network ~150, power ~70, environment ~36, firewall 16, and ~90 untyped (the ping
hosts). SNMP v2c almost everywhere, three v3 devices. Two pollers.

## Naming

Same convention as `iw`: **hostname is the management IP** on every device; the human name is
`sysName` (empty on 12, mostly ping hosts). Locations are sparse — only ~65 distinct strings,
~150 devices with none, and only 5 of 73 location rows carry coordinates — so `--location`
filters miss a lot; search by `sysName` substring or use the regional groups instead.

**Site identity is in the sysName, not the location.** Locations are cities and states
(`Jacksonville, FL`, `Leesburg, VA`); the community — the unit a NOC ticket names — is the third
token of the sysName convention `<state>-<market>-<community>-<role>[-<ip tail>]`:
`va-cptl-etqt-rtr-16-20-17`, `fl-jksvl-beaconlake-olt1`. Markets seen: `fl-jksvl`, `fl-orl`,
`va-cptl`, `nc-wil`, `tx-dal`, `ca-la`, `ga-sav`, `co-den`, `nc-mre`, `tx-aus`, `ca-sdo`. Most
communities appear under two spellings — an abbreviation on the router/switch/OLT/UPS rows and
the full slug on the Cradlepoint and ping WAN hosts (`etqt` / `eastquarter`, `wht` /
`whitsonwoods`, `lah` / `lakesideathamlin`) — and the state/market tokens do not always agree
with the ticket or the doc (`nc-mre-moorefarm` vs `NC-WIL-MOOREFARM`), so match on the community
token alone and expect both forms. The authoritative code-to-name list (`East Quarter` ↔
`VA-CPTL-ETQT`, with address and coordinates) is the NOC's ClickUp *Repository* doc, not
LibreNMS — see the `iw-clickup` skill, `references/noc-space.md`. The n8n
`site_directory` is InfoWest-only as of 2026-09-19, so `site_filter`-style resolution does not
cover FFH yet.

## Device groups (18)

`Calix OLTs`, `CradlePoint`, `Cradlepoint IN-Band Management`, `Datacenter Fortigate`,
`eaton-ups`, `Fortinet Firewalls`, `Geist Temp Sensors`, `Jacksonville OLT`,
`Jacksonville ONT db`, `Juniper Switches`, `Lab Gear`, `Mikrotik Router`, `Mikrotik Switch`,
`ping-only-hosts`, `tripplite-ats`, `tripplite-ups`, `UBNT OLTs`, `Virginia Sites`.

Groups are how alert rules are scoped here (below), and two of them are regional
(`Jacksonville *`, `Virginia Sites`) — FFH spans markets, so "which market" is a group question.

## Alert rules (38, five disabled)

Unlike `iw` and `ab`, this instance alerts mostly at `critical` and scopes every rule to device
groups. The patterns to know:

- **Five "down" rules share one condition** (`macros.device_down` + `status_reason contains
  icmp`) and differ only by group: 1 *Device Down!* (ping hosts, OLTs, Cradlepoints, MikroTik
  switches, lab), 49 *Router Down!* (MikroTik routers, ping hosts), 99 *Switch/OLT Down!*
  (OLTs, MikroTik switches), 103 *Lab Device Down!*, 105 *Device Down!* (a single device, 60 s
  delay). A device in two groups fires two of them — count devices, not alerts. Rule 3 covers
  the SNMP-only failure (`status_reason contains snmp`, 30 min interval).
- **Power and environment are alerted**: 51/53 UPS Power Issue (warning/critical, Tripp Lite
  and Eaton groups), 87 Geist humidity > 90%, 91 / 111 Geist temperature > 40 °C / > 50 °C,
  13/17 generic sensor over/under limit, 35 State Sensor Critical (the most common active
  alert), 67/75/83 the same for UBNT OLTs.
- **Access-specific**: 93 CradlePoint LTE Modem Down and 107 CradlePoint DOWN, 101 FortiGate
  session count < 15k (a dead firewall still answers SNMP), 109 Juniper DHCP pool, 57/59
  MikroTik port rules, 11/95 port utilisation 85% / 95%, 115 processor > 85%.
- **Disabled, so silent**: 55 *10+ UBNT ONUs offline*, 97 *10+ Calix ONTs offline*, 63/69
  UBNT ONU RX level / offline, 81 UBNT OLT port state. Subscriber-side PON health is therefore
  not alerted from LibreNMS; ONT detail is calix-smx-api territory anyway.

Alerts are fresher than on `iw`: at snapshot time about half of the ~32 active alerts were
under 30 days old and a handful under a day. Still sort by `timestamp` before calling anything
an incident.

## PON

~30 Calix E7-2 (`axos`, ~200 ONTs each) and ~15 UFiber (`edgeosolt`, ~65 ONUs each) OLTs;
ONTs are named by lot and street (`Lot_<n>_<n>_<Street>`). Fleet `sensors` 500s here, but
`onts <olt>` and `olt <olt>` walk the per-device routes and work, but slowly: one call per
sensor, so 1-45 s per OLT, scaling with ONT count. A sweep of every live OLT (45 of them,
~6,100 ONTs) took ~8 min sequentially in October 2026. That is too long for anything with a
request timeout, such as an n8n agent tool; cache the sweep on a schedule instead. Of the
~410 ONTs that sweep found not up, all but about a dozen had a `lastupdate` weeks or months
old, so most were long-standing (see `olt-ont.md`, *Reading the numbers*).
Subscriber-side PON rules (55, 63, 69, 97) are disabled, so ONT light and offline state are
never alerted; `onts --down` / `--rx-below` is the check. Model and thresholds in `olt-ont.md`.

## What works and what it costs

- **Fleet sensor mode is broken**: `/resources/sensors` returns 500 on this build, so
  `sensors --class ... --alerting` without a device fails (the CLI says so). Per-device
  `sensors <device>` works and is the way to read a UPS (`charge`, `runtime`, `load`,
  `voltage`, `current`, `frequency`, `temperature`, `state`), a Geist (`temperature`,
  `humidity`), a Calix OLT (hundreds of `state` rows plus `dbm`, `temperature`, `voltage`),
  or a Cradlepoint (`dbm` signal strength and `state` modem status per SIM). For "what is out
  of limits right now", `alerts --rule Sensor` is the fleet view.
- Cradlepoint sensor descriptions embed the SIM's subscriber number; treat that output like
  the FDB/ARP data (fine to read, don't paste into tickets).
- `wireless` returns nothing useful on any device here.
- `ports` fleet-wide is ~17.5k rows and **73% are down** — OLT PON/ONT ports and unused switch
  ports — so `ports --state down` without a device is not a fault list. Ping hosts and UPSs
  return the "No ports found" 404 the CLI treats as empty.
- Routing is real: ~110 BGP sessions (`bgp --down` had 10: five admin shutdown, five hold time
  expired), ~95 OSPF neighbors, 14 VRFs.
- `links` is tiny (~150 rows); LLDP discovery is not broadly enabled.
- `eventlog` fleet-wide is ~85% `interface` events (OLT port churn); narrow with a device or
  `--type`.
- `port_groups` 404s (none defined). `oxidized` answers.
- No `iw` facts carry over: `os` slugs, rule numbers, group names and counts in `SKILL.md` and
  `infowest-instance.md` describe a different network.
