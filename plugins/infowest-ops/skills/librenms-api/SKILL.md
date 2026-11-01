---
name: librenms-api
description: >-
  Read-mostly SNMP-monitoring CLI for InfoWest's LibreNMS instances — InfoWest (iw),
  AireBeam (ab), Fiber Fast Homes (ffh): device status, port rates/errors, wireless RF
  (RSSI, SNR, Tx power), MAC/IP-to-port tracing, BGP/OSPF state, PON light levels from
  Calix/Ubiquiti OLTs, plus one confirmed write (add-device). Use whenever the user mentions
  LibreNMS, asks what is down on the iw/ab/ffh network, wants SNMP data for routers, switches,
  radios or OLTs, or which ONTs are down, or "what does monitoring say about X" — even without
  "API". NOT for up/down alert actions (icinga-api), Cambium per-SM detail
  (cnmaestro-api), Calix ONT provisioning/serials (calix-smx-api), or QoE scores
  (preseem-api).
---

# LibreNMS API (read-only, plus one explicit write: `add-device`)

Query the LibreNMS servers InfoWest's NOC monitors through a bundled Python CLI. Read-only by
design: no edits, deletes, alert acks, or rule changes, even though the token would allow them.
The one write is `add-device`, which only runs when the operator has asked for a device to be
monitored and confirmed it (see *Adding a device* below).

## Setup

Per-instance variables, auto-loaded from `~/.config/infowest/.env` (exported vars win; the
loader does not strip inline `#` comments, so keep values bare):

```bash
LIBRENMS_DEFAULT_INSTANCE=iw
LIBRENMS_IW_URL=https://librenms.infowest.com
# LibreNMS > user menu > API Settings > Create API access token
LIBRENMS_IW_TOKEN=...
LIBRENMS_AB_URL=https://librenms.ab.infowest.com
LIBRENMS_AB_TOKEN=...
LIBRENMS_FFH_URL=https://librenms.ffh.infowest.com
LIBRENMS_FFH_TOKEN=...
```

Tokens are per-server: one created on `iw` is useless on `ab`. The older bare
`LIBRENMS_URL` / `LIBRENMS_TOKEN` pair still works and means `iw`. `instances` shows what is
configured (URLs, never tokens).

A LibreNMS token carries **all rights of the user who created it** — there is no read-only
scope. Device rows therefore include SNMP community strings and v3 credentials. The CLI redacts
those fields unless `--show-secrets` is passed; only pass it when the operator needs the
credential, and keep that output off logs and files. See `.env.sample` for token creation.

## Instances

| Slug  | Host                          | Network                                   |
|-------|-------------------------------|-------------------------------------------|
| `iw`  | `librenms.infowest.com`       | InfoWest (default)                        |
| `ab`  | `librenms.ab.infowest.com`    | AireBeam, monitored by InfoWest's NOC     |
| `ffh` | `librenms.ffh.infowest.com`   | Fiber Fast Homes, monitored by the NOC    |

Every command takes `--instance <slug>` (before or after the subcommand). Without it the CLI
uses `LIBRENMS_DEFAULT_INSTANCE`, else `iw`, and prints `instance: <slug> (<host>)` on stderr
so the answer is always attributable. Route on the network the user names: "AireBeam", "AB",
or one of its sites → `--instance ab`; "Fiber Fast Homes" / "FFH" → `--instance ffh`;
anything else → `iw`. Site naming differs per network (InfoWest AMS aliases, AireBeam `ABAP<nn>`
codes, FFH community tokens inside the sysName) — each instance reference's *Naming* section says
how to find a site on that server. There is no federation between servers: a fleet-wide question spanning
networks means one call per instance, reported separately, and a device that isn't found on
one instance may simply live on another. Say which instance answered.

The three instances are different networks, not copies. What carries over: the CLI, the
hostname-is-management-IP convention, and the stale-alert caveat. What does not: device
counts, `os` slugs, group names, alert rule numbers and severities, and which routes work.
The body of this file describes `iw`; before reading `ab` or `ffh` data, open the matching
reference, which holds that instance's fleet, groups, rules, and route quirks:

| | `iw` | `ab` (`references/ab-instance.md`) | `ffh` (`references/ffh-instance.md`) |
|---|---|---|---|
| Devices | ~2,300 | ~940, 70% wireless (airOS, AF60, ePMP, Mimosa), MikroTik, UFiber/Calix OLTs | ~365 fiber-side: MikroTik, Calix/UFiber OLTs, FortiGate, Juniper, UPS/Geist/Cradlepoint; a quarter ping-only |
| Alert rules | 38, group-scoped | 11; general up/down is `warning` and fires twice per device (rules 10 + 19), only `Alerting Group` members alert | 38, mostly `critical`, group-scoped; five "down" rules with one condition, so one device can fire several |
| Fleet `sensors` | works, half the rows stale | works, ~50k rows, ~5 s | **500s** — per-device only |
| `wireless` | Siklu/SAF/Cambium/UBNT | rich: airOS/AF60/ePMP/Mimosa classes | nothing (no radios) |
| PON (`onts` / `olt`) | ~29 Calix OLTs, ~4,600 ONTs | ~20 Calix + ~53 UFiber OLTs | ~30 Calix + ~15 UFiber OLTs |

For a shared automation (n8n, a cron job) don't reuse a person's token: create a dedicated
LibreNMS user at level **Global Read** and issue the token from that user, so read-only is
enforced by LibreNMS instead of by convention. In n8n that is a Header Auth credential with
header name `X-Auth-Token` and the raw token as the value (no `Bearer` prefix).

## Usage

Run the CLI by its full path under this skill's base directory (shown when the skill loads):

```bash
python3 <skill-dir>/scripts/librenms.py [--instance iw|ab|ffh] <command> [options]
python3 <skill-dir>/scripts/librenms.py instances          # what is configured, which is default
```

Default output is a readable table of curated columns; `--all-columns` shows every field,
`--json` gives raw JSON, `--csv` a spreadsheet export. Row counts go to stderr. `--json` emits a
bare list of row objects, never the API's `{"ports": [...]}` envelope, so a wrapper can
`json.load` stdout and iterate directly. A device the instance does not know makes `device`
exit 1 with nothing on stdout, so a wrapper that pipes into `json.load` has to check the exit
code (or that stdout starts with `[`) first.

### Naming devices

Every `<device>` argument accepts a device_id, the LibreNMS hostname (at InfoWest that is
almost always the **management IP**), the exact sysName, or a unique substring of
sysName/display/hostname. Ambiguous substrings list the candidates instead of guessing. An IP
that is no device's hostname is looked up on every device's interfaces (a loopback or link
address that traps, syslog or flows come from), with a stderr note naming the interface:

```bash
python3 scripts/librenms.py device slc-c2960xr          # substring → unique match
python3 scripts/librenms.py device 10.12.0.2            # hostname/IP
python3 scripts/librenms.py device 5761                 # device_id
```

### What's down / alerting (the usual first question)

```bash
python3 scripts/librenms.py alerts --resolve                 # active alerts, worst first, with sysName
python3 scripts/librenms.py alerts --severity critical --rule "up/down"
python3 scripts/librenms.py alerts --state acked             # acknowledged but not cleared
python3 scripts/librenms.py devices --type down              # status=0 devices
python3 scripts/librenms.py devices --type down --group "Cisco-Core"
```

Alert `state`: 1 active, 2 acknowledged, 0 cleared. Alerts carry `rule_id` and rule `name`;
`rules` lists all rules with severity, `rules <id>` shows the SQL/builder for one. Dozens of
"Devices up/down" alerts are **years old**: those devices are gone or unreachable and nobody
cleared them. Sort by `timestamp` and treat anything older than a few days as stale, not an
incident. The reverse also holds: most `--type down` devices have no up/down alert at all
(customer-premises gear the rules don't cover), so a missing alert says nothing about how long
a device has been down — `outages <device>` gives the real `going_down` time. Full rule list
and what each catches: `references/infowest-instance.md`.

To answer "is this already alarmed?", check `--state acked` as well as the default active
list. Long-running hardware problems sit acknowledged for weeks: on 2026-11-18 two dozen
"Power Redundancy Lost" alerts had been acked since 2026-10-07, so a router missing from the
active list may still be alarmed.

### Devices

```bash
python3 scripts/librenms.py devices --os iosxe                    # by LibreNMS os slug
python3 scripts/librenms.py devices --search "cedar city"         # substring over host/sysName/ip/location/hardware
python3 scripts/librenms.py groups                                # 23 device groups (APC UPS, Siklus, Cisco-Core...)
python3 scripts/librenms.py groups "Cambium APs"                  # members of one
python3 scripts/librenms.py outages <device>                      # going_down/up_again with UTC + duration
python3 scripts/librenms.py availability <device>                 # 1d / 7d / 30d / 1y percentages
python3 scripts/librenms.py inventory <device>                    # chassis, PSUs, optics with serials
python3 scripts/librenms.py links <device>                        # CDP/LLDP neighbors (omit device for fleet)
python3 scripts/librenms.py ips <device>; vlans <device>; fdb <device>
python3 scripts/librenms.py devices --os apc --summarize hardware,version   # count per model/firmware combo
```

`--os` and `--location` are server-side filters; `--search` is client-side and covers more
fields. Combine `--type down|up|disabled|ignored` with any of them. Common `os` slugs on this
instance: `iosxe`, `iosxr`, `ios`, `netonix`, `siklu`, `pmp`, `epmp`, `airos`, `airos-af`,
`airos-af-ltu`, `saf-integra-x`, `saf`, `axos`, `cnmatrix`, `ict-pdu`, `ict-mps`, `apc`,
`routeros`, `fxm`, `ceraos` (Ceragon IP-20). `--summarize` answers "what models and firmware
of vendor X do we run" in one call instead of a hand-written Counter script.

`device <ip> --json` is also the fastest source of `serial` and `hardware` for a NetBox record
(LibreNMS already walked the device; NetBox has whatever someone typed). Two things to clean
before writing them to NetBox: on APC gear `hardware` carries a firmware or revision suffix
(`AP7840 B2`, `Smart-UPS RT 6000 RM XL 452.19.W`), so strip the trailing token to get the
device-type model; and APC/Netonix `sysName` often contains spaces or `#`, so it is not usable
as a NetBox device name as-is. More in `references/infowest-instance.md` (*Naming*).

### Ports

```bash
python3 scripts/librenms.py ports <device>                        # curated: status, speed, rates, error deltas
python3 scripts/librenms.py ports <device> --state down --search Gi0/0
python3 scripts/librenms.py ports --search "Enoch"                # fleet-wide (45k ports, ~4 s), by ifName/ifAlias
python3 scripts/librenms.py port-search "18GHz"                   # server-side ifAlias/ifName/ifDescr search
```

Devices with no interface table (ICT PDUs, UPSs, `generic`-os boxes) come back as zero ports —
LibreNMS answers that with a 404 "No ports found", which the CLI treats as an empty list. Only
a 404 with a different message is a real error.

`ifInOctets_rate`/`ifOutOctets_rate` are **bytes per second** from the last poll; multiply by 8
for bps. `if*Errors_delta` is the error count in the last poll interval.

### Sensors (temperature, dBm, voltage, state, fanspeed, current, power...)

```bash
python3 scripts/librenms.py sensors <device>                      # every sensor on one device, with values and limits
python3 scripts/librenms.py sensors <device> --class dbm
python3 scripts/librenms.py sensors --class temperature --alerting   # FLEET-WIDE: ~50 MB, ~10 s
```

Per-device mode walks `health/<class>/<sensor_id>` (one call per sensor, fine for tens of
sensors). Fleet mode pulls `/resources/sensors` once — check `lastupdate` before believing a
value; roughly half the rows on `iw` are from devices no longer polled (none on `ab`). An old
`lastupdate` only means "not polled" for values that drift every poll; a state sensor holding
its value keeps its old one (see `references/librenms-api.md`). On `ffh`
that route 500s, so fleet mode fails there by design and per-device mode is the only option.
Cisco PSU state sensors (`Power Supply Module N`, type `cefcFRUPowerOperStatus`) read 2 for
on and 8 for failed; the power-redundancy rules (77 Cisco-Core, 96 ASR 920) alert on them.
Their `lastupdate` is when the PSU changed state, so it dates the failure.
A steady optic level (dBm to one decimal) holds its old `lastupdate` too; the device's
`last_polled` (`device <ip> --json`) says whether the reading is current.

Per-device mode adds a `port` column for transceiver sensors (Rx/Tx power, bias, voltage,
temperature) that name only a transceiver (ASR 920: `Subslot 0/0 Transceiver 1 Rx Power`),
resolved through the device's ENTITY-MIB containment rather than the slot number. On copper/SFP combo ports running copper the
interface does not sit in that transceiver, so `port` is empty and the optic's reading
(often -40 dBm) says nothing about the port's link. Where the description already names
the interface (IOS-XR), `port` stays empty.

RF values live in a separate table — see the next section.

### Wireless RF (Siklu, SAF, Cambium, Ubiquiti radios)

```bash
python3 scripts/librenms.py wireless overtontank                  # every RF sensor on one radio
python3 scripts/librenms.py wireless <device> --class rssi        # clients, rssi, snr, power, frequency, mse, errors...
```

`wireless` returns the numbers LibreNMS polled from the radio: `sensor_current` with
`sensor_prev` from the previous poll. What you get depends on vendor: Siklu gives RSSI, CINR
(as `snr`), Tx power, frequency; SAF Integra gives per-modem MSE and per-radio frequencies;
Cambium PMP APs give client count, CRC/error counts, SNR; airFiber gives per-chain Rx power,
Tx power, distance; on `ab`, airOS adds `ccq`, `noise-floor`, `utilization`, ePMP APs return
one row set per subscriber, and Mimosa gives `error-ratio` (see `references/ab-instance.md`). RF rows usually have **no limits configured**, so judge them against the
link's engineered values, not against `sensor_limit`. The instance's own yardsticks live in
the alert rules (`rules <id>` shows the SQL): rule 81 warns when a Siklu 8010 RSSI is ≥ -29
dBm (receiver saturation — a *hot* link, with ATPC already backed off, is the usual reason),
and rules 84/86/88 watch `ifSpeed` on Siklu/SAF links for rain-fade capacity drops. `lastupdate` differs per row on the same
radio (frequency is only re-read at discovery) — read it per sensor. LibreNMS gives the AP-side
view only; per-subscriber RF on Cambium is cnmaestro-api.

### Fiber: OLTs and ONTs (Calix AXOS, Ubiquiti UFiber)

```bash
python3 scripts/librenms.py devices --os axos                     # Calix E7-2 OLTs (--os edgeosolt for UFiber)
python3 scripts/librenms.py onts <olt>                            # every ONT: state, ONT rx/tx dBm, OLT-side rx dBm, eth ports, bps
python3 scripts/librenms.py onts <olt> --down                     # not operationally up
python3 scripts/librenms.py onts <olt> --rx-below -27             # weak light at the ONT
python3 scripts/librenms.py onts <olt> --search 4412              # by ONT name fragment (id, Sonar item, lot/street)
python3 scripts/librenms.py onts <olt> --ont 4412                 # one ONT by exact name (exit 1 if not on this OLT); skips the other ONTs' sensors
python3 scripts/librenms.py olt <olt>                             # PON ports: status, optic rx/tx dBm, temp, voltage, bias, bps
python3 scripts/librenms.py port-search Lot_44                    # which OLT holds an ONT (device_id in the result)
```

ONTs are not devices: LibreNMS polls the OLT, and each ONT appears as five sensors on it
(oper/admin state, RX power at the ONT, TX power, and the OLT-side received level for that
ONT) plus its Ethernet ports as interfaces named `<ont>/g1`, `<ont>/x1`. `onts` joins those
into one row per ONT; UFiber ONUs get state and RX/TX only. None of the light-level sensors
have limits or alert rules on any instance, so "is anyone's light bad" is a question for
`onts --rx-below`, not `alerts`. What the ONT name means differs per instance (numeric id on
`iw`, `sonar_item_<id>` on `ab`, lot/street on `ffh`), and on `ab` UFiber OLTs the label is
often the subscriber's name — CPNI. Typical windows, how to read ONT-side vs OLT-side light,
and why a third of `ab`'s ONTs are "down": `references/olt-ont.md`. Provisioning, serials, and
service config stay in calix-smx-api. LibreNMS holds no ONT serials, so a serial (FSAN) finds
nothing here: get the OLT and ONT ID first (calix-smx-api, or on `iw` AMS
`service_fiber_smx_ont.smx_id` via ams-db in the infowest-dev pack), then `onts <olt> --ont <id>`.

### Logs

```bash
python3 scripts/librenms.py eventlog <device> --limit 100 --type interface
python3 scripts/librenms.py eventlog <device> --start 2026-09-01 --type reboot
python3 scripts/librenms.py eventlog --start "2026-10-02 11:00:00" --end "2026-10-02 12:00:00" --asc --limit 5000 --type down
python3 scripts/librenms.py alertlog <device>
```

`datetime` is the server's local time (Mountain), not UTC like the Elasticsearch trap store
(iw-network-logs), so convert before matching a `reboot` event to a `coldStart` trap. A
`reboot` row's message gives the uptime before it ("Device rebooted after 4 hours 59
minutes"), which separates repeated reboots from one long uptime. For why it rebooted, read
the device's own syslog: iw-network-logs `netlogs.py boots <ip>`.

Event types seen: `interface`, `sensor`, `reboot`, `up`, `down`, `discovery`, `poller`, `system`,
and `State` (capital S) for state-sensor changes such as an ONT going dark (`State sensor ONT ...`).
`--type` is an exact, case-sensitive match, so `--type sensor` does not find those.
Rows come newest first. `--type` filters client-side *within* the `--limit` rows the server
returned (the API has no type filter), so for rare types such as `reboot` raise `--limit` into
the hundreds or narrow with `--start`. Interface events on radios are noisy (`ifConnectorPresent`
flips every poll on some Siklu/SAF firmware) — that churn is a poller quirk, not a link flap.

"What happened fleet-wide between X and Y" needs `--start` **and** `--end` (`--start` alone
returns the newest rows, never the window you asked about); event volumes, the background
`down` rate, and the recipe for verifying an incident ("did that carrier outage actually hit
anything?"): `references/infowest-instance.md` (*Eventlog windows*, *Verifying an incident*).

### Where is this MAC / IP? (ARP and FDB)

```bash
python3 scripts/librenms.py mac 00:00:5e:00:53:01                 # switch, port, ifAlias, last_seen + ARP IPs
python3 scripts/librenms.py arp 10.12.0.1                         # who has this IP (every device that ARP'd it)
python3 scripts/librenms.py arp 10.12.0.0/24                      # a subnet's ARP entries
python3 scripts/librenms.py arp --device <device>                 # everything one router has learned
```

`mac` accepts any separator style. A MAC seen on several switches lists each; the port whose
`ifAlias` is *not* an uplink/trunk is where the host actually sits. `last_seen` is relative
("5 hours ago") — anything older than a day is a memory, not a current location.

### Routing

```bash
python3 scripts/librenms.py bgp --down                            # non-established peers that are admin up
python3 scripts/librenms.py bgp <device>
python3 scripts/librenms.py ospf --down --resolve                 # neighbors not FULL, with sysName
python3 scripts/librenms.py ospf <device>
python3 scripts/librenms.py raw routing/vrf                       # VRFs; raw ospf_ports / ospfv3 for more
```

`bgp --down` on this instance returns ~60 of ~2,400 sessions, and almost none of them are
incidents. The `/bgp` row carries no down-since: `bgpPeerFsmEstablishedTime` is seconds
since the session came up and is simply 0 for anything not established, and there is no
last-change timestamp. Read `bgpPeerLastErrorText` instead. Rows with no last error and zero
`bgpPeerInUpdates`/`bgpPeerOutUpdates` are configured neighbors that never came up (stale
iBGP mesh entries on the route reflectors, decommissioned peers); "administrative shutdown"
is the far end's choice; "hold time expired" and "connection rejected" are the ones worth a
look, and even those recur for months. Group by router before reporting -- two route
reflectors carry most of the list. For a peer that dropped *recently*, use the "BGP Session
down/established" alert (`alerts --rule "BGP"`), which has a timestamp; the `/bgp` table
cannot tell a fresh drop from a two-year-old leftover.

Triage `init` rows before calling them problems. LibreNMS on this build retains old
`ospf_nbrs` rows, so an `init` row often sits next to a `full` row for the *same* neighbor IP
on the same router — that pair is a leftover, not a fault. An `init` with no matching `full`
means a genuine one-way hello: either a peer that moved (check whether the router-ID now
belongs to a different box, e.g. after an ASR 920 → NCS 540 cutover) or an auth/area/MTU
mismatch on the far end. `ospf` rows carry `port_id` but not `ifName`, and that `port_id`
is the **neighbor's** port (resolved from its IP), empty when the peer isn't in LibreNMS — map
the local interface with `ips <device>` instead. OSPF comes from the discovery module (every
few hours), not the 5-minute poller, so quote the router's `last_discovered` rather than
"right now". The CLI drops legacy rows (`context_name` NULL, never refreshed) by default,
which is right for "what is down now". It is wrong for "who is adjacent to whom". On `iw`
(2026-09-25) about 100 NULL rows have no `context_name ''` twin. They are all `full` and
sit in an old id range, so they are frozen evidence that an adjacency once existed. Roughly
two thirds still land on an admin-up/oper-up neighbor port, and the rest point at a down or
missing port, meaning dead links. For topology, fetch them with `ospf --include-stale` and keep a NULL-only row only when its
`port_id`'s port is up. When both rows exist for one `(device_id, ospfNbrIpAddr)`, the `''`
row is current: it has the higher `id`, and a NULL `full` must never hide a `''` `init`.

### Device configs (Oxidized backups)

```bash
python3 scripts/librenms.py config den-ncs-border1 --section '^router bgp' --grep 'description Kentik' -C 12
python3 scripts/librenms.py config den-ncs-border1 --section 'route-policy kentik'
python3 scripts/librenms.py config tdc-ncs-border-1 --grep 'flowspec|discard' -C 2
python3 scripts/librenms.py config-search 192.0.2.176             # which devices' configs mention it
```

`config-search <text>` answers "which router has this?" across the whole fleet. It lists the
devices whose backed-up config contains the literal text and never prints config text. Reach for
it when `arp` comes back empty for a customer's public IP: routed blocks and static-IP
subscribers never ARP, but their gateway `/30` or `router static` line is in the BNG's config.
Search the address without a mask (a `/` is refused), then `config <hit> --grep` the address.
Oxidized matches by regex; the CLI escapes the text so it matches literally, and bounds an IPv4
address so `192.0.2.1` doesn't also hit `192.0.2.10`. A device whose Lo0 address sits on more
than one device in LibreNMS stays as its bare IP rather than a guessed name. The search runs on
the unmasked config, so text with a credential keyword (`password`, `secret`, `key`,
`community`, ...) or a hash/blob shape is refused: never use it to test or recover a secret.

`config` prints Oxidized's last backup of a device's running config with credentials masked
(everything after `password`, `secret`, `key`, `md5`, `encrypted`,
`snmp-server community`/`user`, `account=`, `authentication` and similar, plus crypt hashes, `user:pass@` in
URLs, long letter+digit blobs and the body of any `-----BEGIN` block, becomes `<redacted>`; a
block that never closes masks the rest of the config, with a warning). It reads Cisco devices
only (`os` ios, iosxe, iosxr), the syntax the masking was audited against; other platforms are
refused. It needs `--section` (top-level blocks whose header matches, children included),
`--grep` (matching lines, `-C` for context), or `--full`. Both match the masked text, so a
`config` pattern can't test a secret's value (`config-search` can't see masking, hence its refusals). Use it to answer "what is actually configured" (a BGP
neighbor's policies, an RPL, an interface) without asking for SSH output. The backup's age isn't
exposed, so a change made in the last day may not be in it yet. Masking is a keyword denylist:
if a secret ever shows in the clear, stop, don't repeat it, and add the keyword to
`_CONFIG_SECRET` in the script.

### Everything else

```bash
python3 scripts/librenms.py locations --search "cedar"
python3 scripts/librenms.py raw 'devices?type=os&query=axos'      # any GET under /api/v0
python3 scripts/librenms.py raw oxidized                          # devices Oxidized backs up
python3 scripts/librenms.py raw pollers                           # distributed poller health
python3 scripts/librenms.py raw 'ports/search/ifAlias/18GHz'      # search one port column
```

`raw` is the escape hatch for any GET route without a subcommand. It refuses
`devices/<host>/discover` (a GET that queues a rediscovery, so a write in effect),
`oxidized/config/...` (unmasked device configs; use `config` or `config-search`), and any path with `..`, `#`
or an encoded `.`/`/` (`%2e`, `%2f`), and it redacts SNMP credentials at any depth of the
response (alertlog `details` nests full device rows). Start with
`references/endpoint-catalog.md`: every route LibreNMS has, its method, the CLI subcommand
that covers it, a link into the vendored upstream docs (`references/upstream/`), and what it
did when probed on InfoWest's instance. Field notes on response shapes and the routes that
500 or 404 on this version: `references/librenms-api.md`. When the user asks how the LibreNMS
API itself works (parameters, payloads, an endpoint's existence), answer from those files
rather than from memory — the docs lag the code and this instance runs a dev build.

### Adding a device (the one write)

```bash
python3 scripts/librenms.py add-device 10.248.0.40 --community-env SNMP_COMMUNITY --dry-run
python3 scripts/librenms.py add-device 10.248.0.40 --community-env SNMP_COMMUNITY --yes [--snmp-version v2c|v1|v3]
                                      [--display NAME] [--location "..."] [--poller-group N] [--port 161] [--force]
```

`add-device` POSTs `/devices`. It is a monitoring change (a new polled device, new alerts, a
row the NOC sees), so confirm with the operator before running it, and run `--dry-run` first:
it prints the payload with credentials redacted and never needs `--yes`. Without `--dry-run`
the CLI refuses to POST unless `--yes` is given; add it only after the operator has confirmed.
Pass the community (or v3 passphrases) by variable name: `--community-env VAR`,
`--authpass-env VAR`, `--cryptopass-env VAR` read it from the environment (an exported variable
or one in the shared env file), so the secret is neither in the transcript nor in `ps`. If the
operator hasn't set one, ask them to export it in their own shell; a literal, or even
`--community "$VAR"`, still puts the value on the command line. LibreNMS checks SNMP reachability itself and answers `500 ... Could not connect to
<host>` when the device refuses with those credentials — wrong community, SNMP disabled, or an
APC-style NMS access-control list that has to list the poller's IP — which is a device-side fix,
not a CLI problem. `--force` (`force_add`) skips that check and adds a dead device; leave it
alone unless the operator wants a placeholder. Every other subcommand is still GET-only; there
is still no delete, edit, or alert ack.

## Interpreting the iw instance

LibreNMS is InfoWest's SNMP monitor of record for ~2,300 devices: about half are wireless
backhaul and access radios (Netonix switches at towers, Siklu and SAF licensed links, Cambium
PMP/ePMP APs, Ubiquiti airFiber), a third are Cisco routers/switches, and ~290 are power
(ICT DC panels, APC UPSs). Hostnames are management IPs; the human name is `sysName`. Location
strings are free-form and inconsistent (the same site appears under several spellings), so
search locations by substring, never by equality. Details, device groups, and the alert rules
that drive NOC pages: `references/infowest-instance.md`.

## Data handling

Device inventory, IPs, sysNames, and alert data are internal infrastructure detail — fine to
work with, keep inside InfoWest systems. Two things deserve extra care:

- **SNMP credentials**: redacted by default; `--show-secrets` output must not be pasted into
  tickets, chat, or files. Never hardcode an API token; they live in the `LIBRENMS_*_TOKEN` variables only.
- **FDB / ARP data**: `fdb`, `mac`, and `arp` return MAC and IP addresses learned on
  customer-facing ports. Treat them as CPNI-adjacent: use them to trace a port, don't export
  them or paste tables of them into tickets.
- **Device configs**: the `oxidized/config/...` routes return running configurations, with
  SNMP communities, password hashes and keys in free text that field-name redaction can't find.
  `raw` refuses them; `config` masks credential lines before printing, and is the only path to
  config text. `config-search` prints device names only but matches unmasked text, so it
  refuses credential keywords; don't probe secrets with it in any other phrasing either. Even masked, configs are internal infrastructure detail: keep them out of tickets
  and anything external, and scope reads with `--section` / `--grep`. To check pseudowires or
  TE tunnels across both ends, use `iw-cisco-routers` (`scripts/mpls_verify.py`).
