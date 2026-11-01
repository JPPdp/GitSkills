# InfoWest's LibreNMS: what is in it and how it is organized

Describes the `iw` instance (librenms.infowest.com) only; nothing here has been checked on `ab` or `ffh`.

Snapshot 2026-09-03. Counts drift; the shape doesn't.

## Fleet composition (~2,300 devices)

| LibreNMS `type` | ~count | What |
|---|---|---|
| wireless | 1,190 | tower switches and radios |
| network | 800 | routers, switches, OLTs |
| power | 290 | DC plants, UPSs |
| server / appliance / management | 40 | misc |

By `os` slug, largest first: `netonix` (313, tower PoE switches), `siklu` (289, mmWave
backhaul), `iosxe` (238, ASR 920/901, Catalyst), `pmp` (232, Cambium PMP 450 APs), `airos-af`
(167, Ubiquiti airFiber), `saf-integra-x` (142) + `saf-integra-w`/`saf`/`saf-integra-b`
(~100, SAF licensed links), `ict-mps` (139) + `ict-pdu` (81, ICT DC power), `airos` (104,
Ubiquiti), `iosxr` (100, ASR 9k / NCS), `airos-af-ltu` (63), `ios` (55), `epmp` (53), `fxm`
(45), `axos` (29, Calix E7 OLTs), `cnmatrix` (28), `apc` (22), `routeros` (20).

Roughly 90 devices are down at any time and ~15 are disabled. Many down devices are
decommissioned gear never removed, so "down" ≠ "outage" until you check `last_polled`,
the alert timestamp, and whether it has a dependency parent that is also down.

## Naming

- `hostname` = management IP (10.x.x.x). Always resolve to `sysName` for humans.
- `sysName` conventions vary by era and vendor: `<site>-<role><n>` (`mnv-tvtwr-netonix1`),
  `<site>-<device>.infowest.net` (`slc-c2960xr.infowest.net`), dotted monitoring names
  (`mon.tbn-2-mon.fir`), or vendor defaults never changed. Substring search, don't assume.
  APC PDU/UPS cards and Netonix switches often carry spaces or `#` in `sysName`
  (`rack1 inside pdu #2`), so a sysName cannot go straight into a NetBox device name.
- **Serial and hardware for NetBox** (D3C audit, 2026-10). `device <ip> --json` gives `serial`
  and `hardware` as SNMP reports them, which is the quickest way to fill a NetBox record. On
  APC gear `hardware` ends in a firmware/revision token (`AP7840 B2`, `Smart-UPS RT 6000 RM XL
  452.19.W`): strip the last token for the device-type model. A device not in LibreNMS makes
  `device` exit 1 with empty stdout, so a wrapper has to test that before `json.load`.
- **Finding a PDU's management IP** when only its rack position is known: the rack switch's
  `fdb <switch>` gives the MAC on the PDU's switch port (the port `ifAlias` usually names the
  PDU), and `mac <mac>` or `arp --device <router>` on the rack's routers turns that MAC into
  an IP. The same join works for any unlabeled management-only device at a site.
- `location` is free text from sysLocation or manual entry: the same city appears as
  "St. George, UT", "St George", "Tonaquint Datacenter, St. George, UT", etc. ~150 devices are
  "No Site Location" and ~90 null. Use `locations --search` and `devices --search`.
- Cisco device groups are the reliable way to get "the core": `Cisco-Core`, `Cisco NCS 540`,
  `ASR 920`, `ASR 901`, `Cisco 2960 Switches`.
- **Backbone routers** (verified 2026-09-25). Core sysNames: `tdc-ncs-border-1`,
  `tdc-ncs-core1`, `tdc-ncs-core2`, `tdc-ncs-core100-1` (Tonaquint Data Center), and
  `d3c-ncs-border-1`, `d3c-ncs-core1`, `d3c-ncs-core2` (Dixie Drive). Out-of-area PoPs:
  `slc-ncs-border1`, `la2-ncs-border1`, `sjc-ncs-border1`, `den-ncs-border1`. All six borders
  are NCS-57B1-5DSE-SYS on XR 25.x (re-checked 2026-11-13). Their port `ifAlias` values name the far end, the carrier
  and the circuit ID (`100G to LA2-NCS-BORDER1 [...] via Lumen [Lumen CID:...]`,
  `CenturyLink 100G to 444S-NCS-CORE1 ...`, `TDS 10G Wave to Utah Hill Upper`), so
  `ports <core>` with `--all-columns` is the fastest way to answer "which carrier / which
  backbone reaches site X" and "does this circuit ride through TDC or D3C". Filter on
  `ifAlias` and skip subinterfaces (`.` in `ifName`), or the output runs to hundreds of rows.
  Ports on migrating-off Zayo circuits show down by design until their descriptions are updated.
- **Building topology in bulk** (verified 2026-09-25):
  - `raw resources/ip/addresses` returns IPv4 and IPv6 rows mixed (about 7,850 rows; the IPv6
    rows use `ipv6_*` keys and have no `ipv4_network_id`). Rows carry `port_id` but **no
    `device_id`**, so join through `raw 'ports?columns=port_id,device_id,ifName,ifAlias,ifAdminStatus,ifOperStatus'`
    (about 46k rows, ~7 MB, ~3 s).
  - An OSPF row's local interface is the local device's IPv4 address in the neighbor IP's
    `ipv4_network_id`. That resolves about 85% of adjacencies, and never ambiguously.
  - The n8n repo already maintains this as `site_links` on IW-VectorDB (site-directory-builder
    v2.1+, one directional row per adjacency, with carrier and site keys). Reuse it for "how
    do site X and site Y connect".
  - Core routers poll on management IPs (`10.248.x`) that differ from the loopbacks Icinga
    checks (`10.250.10.x`), so joining LibreNMS to Icinga on IP misses them. Border routers
    happen to share one address.
- There is no site key. Of ~1,750 locations only a few hundred are InfoWest tower/POP sites;
  the rest are customer premises. For "everything at site X" questions the n8n repo already
  maintains a cross-system site directory (`site_directory` + `librenms_location_sites` on the
  IW-VectorDB Postgres, built daily by `workflows-main/site-directory-builder` from AMS, NetBox,
  Icinga and LibreNMS locations, ~740 devices sited) — reuse it rather than re-deriving a
  location→site map from sysName prefixes, which cross city names and eras.

## Device groups (all dynamic except Lab Devices)

APC UPS · ASR 901 · ASR 920 · ASR 920s on IOS 16.x (Need 17.x) · Calix E7s · Cambium APs ·
Cambium cnMatrix · Cisco 2960 Switches · Cisco ASR 901s · Cisco NCS 540 · Cisco-Core ·
ICT Distribution Series · ICT Modular Power Series · Lab Devices (static) · Luminas ·
Netonix Switches · SAF Integra X · SAF-X-11-A · SAF-X-11-B · SAF-X-18 · SAF-X-30 · Siklus ·
Wireless Devices

## Alert rules that drive NOC attention (38 rules)

Critical: Devices up/down · Device rebooted (pmp / non-pmp) · BGP Session down/established ·
Port status up/down · Port utilisation over threshold · Sensor over/under limit (Cisco and
non-Cisco variants) · Wireless Sensor over/under limit · Cisco Core interface error rate >100 ·
/jffs ≥90% · Cisco temperature over limit · <15% free memory (generic and Netonix) · IOS 16.x
uptime >2 yrs · Siklu long uptime · SAF Integra-X port up/down · ICT UPS module alarm ·
APC battery needs replacement · Cisco-Core / ASR 920 power redundancy lost · Radio Capacity
Severely Degraded.

Warning: /jffs 60–90% · Wireless receive signal dropped 10% · Cisco temperature high ·
<25% free memory · Siklu 8010 RSSI too high · Siklu Wireless Speed Degraded · Radio Capacity
Degraded · Port status change up→down · ICT firmware needs updating.

"Radio Capacity Degraded/Severely Degraded/Unset" (rules 84/86/88) watch `ifSpeed` on
Siklu/SAF links dropping below the link's configured capacity — a warning there is a rain-fade
or alignment story, not a Cisco one.

## Eventlog windows

"What happened fleet-wide between X and Y" needs both bounds. The `iw` instance logs on the
order of 1,500–2,000 events an hour across the fleet (mostly `interface` and `State`), so
`--start <date> --limit N` on its own returns the N *newest* rows, which is the last hour or so
and never the window you asked about: that is how a session once reported "0 device-down
events" for an outage that had dozens. Give `--end` too and size `--limit` to the window
(a few thousand rows per hour), or walk it with `--asc` and the API's `start` row offset via
`raw`. The raw form is `raw 'logs/eventlog?from=2026-10-02%2011:00:00&to=2026-10-02%2012:00:00&limit=5000'`
(the space is URL-encoded, the default order without `sortorder` is oldest-first). The `total`
on stderr is the server's count for the window, so compare it against `--limit`: a `total`
above the limit means rows were cut off (the printed row count can be lower still when `--type`
filters client-side, so it says nothing about truncation). The normal background on `iw` is
roughly 10–18 `down` events an hour (CPE radios, flapping tower gear), so a real incident shows
as a spike over that, not as any non-zero count.

## Verifying an incident ("did that carrier outage actually hit anything?")

String the CLI's primitives together rather than trusting a ticket's narrative:

1. `port-search <circuit id>` — carrier circuit IDs live in the border routers' `ifAlias`
   (`... via Lumen [Lumen CID: 555-ABC-1234]`), so this finds the border-router port and the
   far-end router named in the description. Backbone router names are under *Naming* above.
2. `outages <far-end router>` — the real `going_down_utc` / `up_again_utc` window. The alert
   timestamp is not it (most down devices have no alert; see SKILL.md, *What's down*).
3. `bgp <border>` — whether sessions over that circuit dropped (`bgpPeerLastErrorText`), and
   `alerts --rule BGP` for a timestamped drop.
4. `eventlog --start <window start> --end <window end> --asc --limit <enough>`, filtered to
   `--type down` (then `up`), bucketed by hour, against the 10–18/hour background. A customer
   router behind the circuit shows as one `down` with a matching `up` at recovery; a transit
   outage that customers never saw leaves the buckets at background.

Report the window in UTC with the source for each number, and say which instance answered.

## What LibreNMS is *not* the source for

- Cambium SM/CPE RF, per-subscriber RSSI/SNR, AP busy rate → cnmaestro-api.
- Calix ONT provisioning, serials, and service config → calix-smx-api. ONT state and light
  levels *are* in LibreNMS as sensors on the E7 (`onts <olt>`; see `references/olt-ont.md`).
- Subscriber QoE / latency → preseem-api.
- Intended inventory, rack/site truth → netbox-api (LibreNMS is what SNMP *sees*). It *is*,
  however, the fastest source of a device's serial and hardware string when populating NetBox
  (see *Naming* above).
- Customer identity: nothing here maps to an account. FDB MACs are the closest and are CPNI.
