# LibreNMS API reference (as observed on the `iw` instance, librenms.infowest.com, 26.9.0-dev)

This file is the *field notes*: what the routes the CLI uses actually return here, and which
routes break. For the complete route list with methods and links into the vendored upstream
docs, read `endpoint-catalog.md`; for parameters and sample bodies, `upstream/<Page>.md`.

Base: `https://librenms.infowest.com/api/v0`. Header: `X-Auth-Token: <token>`. Every response is
JSON with `status: ok|error`; list responses put the rows under a resource-specific key
(`devices`, `ports`, `alerts`, `graphs`, `logs`, `sensors`, ...) plus `count`. Errors come back
as `{"status":"error","message":...}` with 400/404, or as a bare `{"message":"Server Error"}`
with 500. Upstream docs: https://docs.librenms.org/API/ (this file records what actually works
here, which differs in places).

## Device addressing

URL `{hostname}` segments accept the **device_id** or the exact **hostname** column. sysName
does *not* work in URLs (404 "Device X does not exist"). At InfoWest the hostname is the
management IP, so `/devices/10.12.0.2` works and `/devices/slc-c2960xr.infowest.net` does not.
The CLI resolves names client-side from the full device list.

`/devices?type=<t>&query=<q>` filters (`type` values that work): `all`, `up`, `down`,
`disabled`, `ignored`, `os` (exact slug), `location` (substring), `hostname` (substring),
`ipv4` (exact), `sysName` (**exact match only** — a substring returns 0), `display`,
`mac`, `device_id`. `&columns=a,b,c` is ignored on `/devices` (full rows come back) but honored
on `/ports` and `/devices/{id}/ports`.

## Endpoints that work

| Path | Returns | Notes |
|---|---|---|
| `/system` | version, schema, PHP/DB versions | |
| `/devices?type=all` | ~2,300 full rows | ~4 MB; includes `community`, `authpass`, `cryptopass` |
| `/devices/{id}` | one device | |
| `/devices/{id}/ports?columns=...` | ports | without `columns` you get only `ifName`; **404 "No ports found"** when the device has no interface table (ICT PDUs, UPSs, `generic` os) |
| `/ports?columns=...` | all ~45k ports | ~4 s; always pass `columns` |
| `/ports/search/{text}` | ports matching ifAlias/ifName/ifDescr | server-side |
| `/devices/{id}/health` | sensor classes present, as `graphs[].name` = `device_<class>` | |
| `/devices/{id}/health/{class}` | `sensor_id` + `desc` per sensor | |
| `/devices/{id}/health/{class}/{sensor_id}` | full sensor row incl. `sensor_current`, limits | this is how you get a value per device |
| `/resources/sensors` | every sensor row (~79k, ~50 MB, ~10 s) | no server-side filter; `?class=` ignored |
| `/devices/{id}/wireless` | wireless graph *types* only | for numbers use `wireless-sensors` |
| `/devices/{id}/wireless-sensors?class=&columns=` | numeric RF rows: `rssi`, `snr`, `power`, `frequency`, `mse`, `clients`, `errors`, `distance`, `capacity`... | **new in 26.9**; 404 "No wireless sensors found" when the device has none; `class` and `columns` are honored |
| `/devices/{id}/transceivers`, `/ports/{id}/transceiver` | optic vendor/model/serial per port | `ddm` is null here — no light levels; use the `dbm` sensor class |
| `/devices/{id}/components` | components keyed by id (NTP peers on Cisco) | dict, not list |
| `/devices/{id}/groups`, `/devices/{id}/port_stack`, `/devices/{id}/maintenance` | groups the device is in; ifStack; `is_under_maintenance` | |
| `/ports/{id}`, `/ports/{id}/description`, `/ports/{id}/fdb`, `/ports/{id}/ip` | one port and its sub-resources | fdb/ip 404 when empty |
| `/ports/search/{field}/{text}` | ports where one column (`ifAlias`, `ifName`, `ifDescr`, `portName`...) contains text | narrower than `/ports/search/{text}` |
| `/ports/mac/{mac}?filter=first` | ports that have seen a MAC | |
| `/alerts?state=0|1|2` | cleared / active / acked alerts | `severity`, `name` (rule), `rule_id`, `timestamp`, `note` |
| `/alerts/{id}` | one alert | |
| `/rules`, `/rules/{id}` | alert rules with SQL `query` and `builder` | |
| `/devicegroups` | groups with dynamic rules | |
| `/devicegroups/{name}` | `devices[].device_id` members | URL-encode spaces |
| `/devices/{id}/outages` | `going_down`/`up_again` epoch pairs | |
| `/devices/{id}/availability` | 1d/7d/30d/1y percentages | |
| `/logs/eventlog[/{hostname}]?limit=&from=&to=&sortorder=&start=` | events; `total` = server count for the bounds given | `from` / `to` are ISO datetime bounds (`YYYY-MM-DD HH:MM:SS`, space URL-encoded as `%20`); **`start` is a row offset** for paging, not a date (a date there returns 0 rows). Default order is oldest-first; `sortorder=DESC` for newest-first. `iw` writes roughly 1,500–2,000 rows an hour fleet-wide, so a one-sided `from` with a `limit` under that only ever shows the newest hour — bound both ends for a window (verified 2026-10-09) |
| `/logs/alertlog[/{hostname}]?limit=` | alert transitions | `details` embeds full device rows **with SNMP creds** — the CLI strips it |
| `/logs/syslog` | empty here (syslog not ingested) | |
| `/resources/links`, `/devices/{id}/links` | CDP/LLDP neighbors | `remote_device_id` 0 = neighbor not in LibreNMS |
| `/devices/{id}/ip` | IPv4 addresses on the device | `/resources/ip/addresses` for all |
| `/devices/{id}/vlans`, `/resources/vlans` | VLANs | |
| `/devices/{id}/fdb`, `/resources/fdb` | MAC table | CPNI-adjacent; `vlan_id` is LibreNMS's internal vlans-row id, not the 802.1Q tag — the tag is `ifVlan` on the port row or `vlan_vlan` in `vlans` |
| `/resources/fdb/{mac}`, `/resources/fdb/{mac}/detail` | where a MAC was learned; `detail` adds `hostname`, `sysName`, `ifName`, `ifAlias`, `last_seen` | MAC as 12 hex chars, no separators |
| `/resources/ip/arp/{ip}`, `/resources/ip/arp/{net}/{prefix}`, `/resources/ip/arp/{mac}`, `/resources/ip/arp/all?device={id}` | ARP entries (~58k total, 1.5 s for `all`) | CIDR goes in as two path segments; a MAC must be **separated** (`aa:bb:..` or `aa-bb-..`) — bare hex silently returns `[]`, the opposite of the FDB routes |
| `/resources/ip/networks/ipv4` | ~6k subnets seen on interfaces | |
| `/ospf`, `/ospf_ports`, `/ospfv3`, `/ospfv3_ports` | OSPF neighbors (`ospfNbrState`: `full` / `init` / ...), OSPF interfaces | ~1,400 v2 and ~1,000 v3 neighbors; `?hostname=` filters |
| `/routing/vrf` | VRFs per device (mostly `Mgmt-intf`) | |
| `/pollers`, `/pollers/log`, `/poller_group` | distributed pollers (4 + master), last-poll time per device, poller groups | `pollers/log` ignores `limit` |
| `/logs/authlog?limit=` | LibreNMS UI logins (user, source IP, result) | |
| `/alert_templates` | transport templates and the rules bound to them | |
| `/bgp` | all BGP sessions (~2,400) | `bgpPeerState`, `bgpPeerAdminStatus`, `bgpPeerLastErrorText`; no down-since field (`bgpPeerFsmEstablishedTime` is 0 whenever not established) |
| `/routing/bgp/cbgp` | per-AFI prefix counters | |
| `/inventory/{hostname}/all` | entPhysical tree (serials, PSUs, optics) | `/inventory/{hostname}` = top level only |
| `/resources/locations` | ~1,700 locations with lat/lng | free-form names |
| `/oxidized` | devices handed to Oxidized for config backup | |
| `/` | route map of every endpoint, including the write ones | |

## Empty is a 404 here, not an empty list

Several per-device routes answer an empty collection with `404 {"status":"error","message":"No X
found"}`: `/devices/{id}/ports` ("No ports found" — every ICT PDU, UPS and `generic`-os device),
`/devices/{id}/wireless-sensors` ("No wireless sensors found"), `/ports/{id}/fdb`, `/ports/{id}/ip`,
`/port_groups`. Match the message before treating a 404 as a failure. This matters most for
anything that fans out over a site's devices: one PDU in the set otherwise turns the whole answer
into "monitoring unavailable" (that is exactly how the iwbot LibreNMS tool first shipped). A 404
with any *other* message ("Device X does not exist", "route doesn't exist") is a real miss.

## Telling an API outage from a broken route

The per-route 500s listed below are stable and reproducible. An API-wide outage looks different:
every authenticated GET — `/system` included — returns the bare `{"message":"Server Error"}` 500,
the same URL without a token still returns 401, and the web UI loads normally (seen 2026-09-17 for
several hours). So when a route that normally works 500s, hit `/system` (`librenms.py system`)
before debugging the query: if that fails too, the API layer is down and the fix is on the
LibreNMS server, not in the request. Consumers should report "monitoring unavailable" for the
duration rather than an empty result.

## Endpoints that fail on this version

- `/devices/{id}/eventlog`, `/devices/{id}/arp`, `/devices/{id}/parents` → 500. These are not
  GET routes at all (eventlog/parents are POST/DELETE; there is no per-device ARP route), so
  Laravel throws. Use `/logs/eventlog/{hostname}`, `/resources/ip/arp/all?device={id}`, and
  the device row's `dependency_parent_id` / `dependency_parent_hostname` instead.
- `/devices/{id}/services` → 500; `/services` returns one empty entry (no Nagios-style services).
- `/locations`, `/inventory`, `/alertlog` (without `/logs/`) → 404 "route doesn't exist". The
  singular `/location/{id_or_name}` exists; the list lives at `/resources/locations`.
- `/port_groups` → 404 "No port groups found" (none defined); `/portgroups/...` → route missing.
- `/resources/nac`, `/routing/mpls/*` → 404 "does not exist" (no NAC or MPLS data collected).
- Any `.../graphs/...` route returns a PNG, not JSON.
- `/devices/{id}/discover` is a GET but queues a rediscovery — a write in effect. Don't.
- `/oxidized/config/{name}` returns `{status, count, config: [lines]}` with the running config
  (works, 2026-11-13). Credentials sit in the text, so `raw` refuses both it and
  `/oxidized/config/search/{text}`; `config <device>` fetches it by the device's LibreNMS
  hostname and masks them. The search route returns `{status, count, nodes: [{node,
  full_name}]}` (2026-12-02), where `node` is the mgmt IP or, for some routers, the Lo0, so one
  router can appear twice. `config-search` maps both to the device and reads nothing but `node`.
  The search text is a Ruby regex matched against the unmasked config (`tunnel.te` matches
  `tunnel-te`; an invalid pattern such as `x(` returns the same 404 as no match; a bare
  `10.248.1.5` matched 402 nodes, the bounded form 1; 2026-12-02), so `config-search` escapes it
  and bounds IPv4 addresses.

## Field notes

- Device `status`: 1 up, 0 down. Also check `disabled` and `ignore` (both 0/1); "down" for
  alerting purposes is `status=0 AND disabled=0 AND ignore=0`.
- Most `type=down` devices have **no** matching "Devices up/down" alert (one check: 81 of 83 down
  devices had none — mostly customer-premises radios and switches the alert rules don't cover),
  so the alert `timestamp` cannot serve as the outage start for the fleet. Use
  `/devices/{id}/outages` (`going_down`, UTC epoch) for when a device actually went down;
  `last_polled` is only when LibreNMS last tried.
- Device `uptime` and `agent_uptime` are seconds. `last_polled` and `last_discovered` are ISO UTC
  (`2026-11-18T20:35:33.000000Z`), on `/devices/{id}` and the list route alike. Sensor `lastupdate`
  and eventlog `datetime` are server local wall time with no zone (`2026-11-18 13:37:46`; UTC-7 on
  `iw`, `ab` and `ffh` on 2026-11-18, DST behavior not observed), so comparing the two raw is
  hours off.
- A sensor id that does not exist (`/devices/{id}/health/{class}/{sensor_id}`) returns 200 with
  `graphs: []` and `count: 0`, not a 404. Treat an empty list as "sensor gone".
- Port `ifInOctets_rate` / `ifOutOctets_rate`: bytes/s. `ifSpeed`: bits/s.
- Sensor `sensor_alert` 0 means the sensor is excluded from alerting even if out of limits.
  `sensor_deleted` 1 = gone. `lastupdate` moves when the value changes, so an old one means
  "not polled" only for values that drift every poll (light levels, temperatures). A state
  sensor that holds its value, such as a dark ONT's Oper Status, keeps its old `lastupdate`
  while being polled normally (see `olt-ont.md`).
- Wireless sensors: `lastupdate` varies *per row* on the same radio. RSSI/SNR/MSE refresh every
  poll, but `frequency` and some Cambium rows show a months-old `lastupdate` (only re-read on
  discovery). Judge staleness row by row, not per device. Most RF rows have no limits set, so
  `--alerting`-style filtering doesn't apply; compare against the link's engineered values.
- OSPF `ospfNbrState` should be `full`. `/ospf` returns two generations of rows: ~350 legacy
  rows with `context_name` NULL that never refresh, and current rows with `context_name` "".
  Drop the NULL ones first. Even then a neighbor can appear twice (an old `init` next to a
  live `full`); de-duplicate on (device_id, ospfNbrIpAddr) and prefer `full`. `port_id` is
  the *neighbor's* port. Data is from discovery, not polling — check `last_discovered`.
- BGP: `bgpPeerState != established AND bgpPeerAdminStatus == start` is the "down" predicate,
  but the table has no timestamp for the drop. `bgpPeerFsmEstablishedTime` counts seconds since
  establishment and reads 0 for every non-established peer, so it cannot age a failure. Zero
  `bgpPeerInUpdates` and `bgpPeerOutUpdates` with an empty `bgpPeerLastErrorText` = a neighbor that
  never came up. One check on this instance: 60 non-established peers over 29 routers -- 26 no
  error, 25 "hold time expired", 4 "connection rejected", 4 "administrative shutdown".
- Alert `state`: 0 cleared, 1 active, 2 acknowledged. `alerted` 1 = a transport fired.
- Outage epochs are UTC seconds.
- The token has write rights (`/` lists `add_device`, `del_device`, `ack_alert`, ...). The
  bundled CLI issues GET everywhere except `add-device` (POST `/devices`, operator-confirmed);
  do not `curl -X POST/PUT/DELETE` with it.
- `POST /devices` validates SNMP before inserting: a device that refuses the given credentials
  (wrong community, SNMP off, APC NMS access list without the poller's IP) comes back as
  `500 ... Could not connect to <host>`, and nothing is added. `force_add: true` skips the check.
