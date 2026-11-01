# SNMP traps: fields, traps.py detail, reading and sweeping

The trap half of iw-network-logs. SKILL.md has the setup, the quick reference and the
reboot reading; this file has the trap-specific depth. `trap-catalog.md` says which trap
types are noise and which matter.

## Trap fields

Data stream `logs-infowest.snmptraps-default`:

- `host.name`: the sender's **management IP as a string**. The trap stream has no `host.ip`;
  syslog does. In Discover, pick the SNMP traps data view and search `host.name:"<ip>"`.
- `trap_oid`: the trap type, MIB-translated (`IF-MIB::linkDown`) where the receiver knows the
  MIB, numeric (`SNMPv2-SMI::enterprises.2281.0.2000`) where it doesn't.
- `varbinds`: the trap's variables as **JSON stored as text**. Use `DISSECT` or `LIKE` on it;
  it is not parsed into fields. Each OID also appears as its own field, which is why mappings
  are huge; ignore those.
- `@timestamp`: when the receiver got it, UTC. InfoWest is Mountain: UTC−7 (MST) in winter,
  UTC−6 (MDT) in summer.

To find which device an IP is, use librenms-api (`device <ip>`; hostnames are management IPs).
Some routers send traps from another address than the one LibreNMS polls, often Loopback0
(mspasr920 traps from its Lo0 10.40.128.252 and is polled as 10.40.128.11). `device` then
matches the address on the router's interfaces and prints which one, so a trap source missing
from the device list is not necessarily an unmonitored router. Only when `device` finds
nothing run `traps.py routerid <ip>`: it reads the OSPF router ID the router reports in its
own traps.

## traps.py details

All take `--dry-run` (print the ES|QL), `--format tsv|csv|txt|json` and `--context` (or
`ELASTIC_CONTEXT`). All but `esql` take `--limit` (default 100 for `host`, 50 elsewhere); put
a `LIMIT` in an `esql` query yourself. `pairs` prints its per-kind headers on stderr, so
json/csv output stays parseable. `syslog` rows the decoder can't split show the raw
`varbinds` in `txt` with an empty severity. `authenticationFailure` is excluded from `host`
unless `--include-authfail`, because it drowns everything else.

- `flaps` counts `linkDown`/`linkUp` per interface (`ifDescr`, else `ifIndex N`) and lists
  those with at least 20 downs (`--min-downs`). `last_state` `down?` is a lead, like `pairs`.
  Use it instead of `pairs --kind link` for a flapping port: `pairs` shows a port that drops
  once a minute as a single "down without a later up".
- `churn` counts OSPF and OSPFv3 neighbor state changes per router and neighbor, with
  `pct_full`, the share of changes that reached `full`. A neighbor that comes up and drops
  reaches full roughly 30–50% of the time; **near 0% with hundreds of changes a day is an
  adjacency that never forms** (MTU mismatch, auth, or filtering; see the trap catalog).
  For OSPFv3 the `neighbor` column is the `ospfv3NbrState` key's index
  (`<ifIndex>.<instance>.<neighbor router ID>`, router ID dotted, e.g. `55.0.192.0.2.1`).
  Most senders leave the index out (about 99% of OSPFv3 traps in the week to 2026-12-03),
  so `neighbor` is usually empty and that row sums **all** of the router's OSPFv3
  neighbors. Find the other end by matching another router's churn timestamps to the
  second, or the IPv4 `ospf` rows for the same router.
- `downs_per_day` and `changes_per_day` count from the first event in the window to now, so
  a port that flapped hard once and went quiet ranks low.
- `optics` decodes `SFF8472 THRESHOLD_VIOLATION` per port: low/high reading, swing,
  threshold, count. Readings at or below −39 dBm (unlit or shut ports) are left out unless
  `--include-dark`. Alarms sort before warnings. A large `swing` on a low reading (2 dB or
  more) points at a dirty or loose connector rather than a long or lossy path.

## Reading trap results

Read `trap-catalog.md` before calling a trap type a problem or noise: it covers
the high-volume noise (a constant false "Dying Gasp" from ~42 ASR920s, BGP peers that never
establish, auth failures), which syslog names matter, and how to read vendor OIDs.

- **A down trap without a later up trap is a lead, not a state.** Vendors skip the recovery
  trap (Cambium's GPS InSync often never comes after a reboot), and per-host pairing merges
  different pseudowires or ports. Verify live before reporting: cnMaestro for APs,
  iw-cisco-routers `mpls_verify.py` for pseudowires, LibreNMS ports for links.
- **"Is it alarmed?" means active *and* acknowledged.** `librenms.py alerts` lists active
  alerts only; run `alerts --state acked` too. Long-running problems (PSU redundancy lost) are
  usually acknowledged, not missing. Icinga answers only over the VPN (icinga-api).
- **Silent routers.** Most Cisco routers send `ciscoConfigManEvent` every hour when Oxidized
  logs in to back up the config. `traps.py silent` lists routers that had at least 8 beats in
  the last 14 days (`--baseline-days`, `--min-beats`) and none in the last 150 minutes, which
  catches a router that died without an up/down alert.
- **Auth-failure sources** exist only for routers that forward syslog as traps
  (`snmp-server traps syslog`); the `authenticationFailure` trap itself carries no source,
  and routers without `traps snmp authentication` don't send even that. `authfail` matches
  both the IOS-XR text ("unknown community from <ip>") and the IOS-XE one ("Authentication
  failure for SNMP req from host <ip>"). With no rows, check the router's own log
  (`show logging | include SNMP`). Map internal sources to a device or port with
  librenms-api (ARP / MAC trace). An `snmp_acl` on the community does not stop these
  requests; see iw-cisco-routers `references/routing-conventions.md`.
- **Steady rates beat bursts.** A message every N seconds for days is a condition or a bug;
  a burst then silence is an event. Group by day or hour before judging.

## Finding what isn't alarmed

The usual sweep, each step a lead to confirm:

1. `traps.py syslog --all --min-severity error --days 7` for environment, power and fan
   messages; rerun with `--min-severity warning` (duplicate addresses, BGP max-prefix,
   routing retry queues log at warning). It groups by message, so one example per message
   hides which ports and peers are involved: follow up per host with `syslog <ip>`.
   Then the same from the syslog stream, which some routers send instead of traps:
   `netlogs.py cisco --min-severity error --days 7`.
2. `traps.py flaps`, `traps.py churn` and `traps.py optics` for links that keep dropping,
   neighbors that never come up, and low light. None of these reliably raise a LibreNMS
   alert.
3. `traps.py pairs` and `traps.py silent` for things that went down and stayed down.
4. `traps.py top`, then decode unfamiliar numeric OIDs by sampling `varbinds`
   (`esql` with `STATS sample = MV_FIRST(VALUES(varbinds)) BY host.name`).
5. Map each IP to a device with librenms-api (`routerid` when `device` finds nothing); check
   its active and acknowledged alerts, the port's `ifAlias` (`ports <ip>`), and its sensors
   (`sensors <ip> --class state` for PSUs, `--class dbm` for optic light).
6. Report per device: what the traps show, since when (Mountain time), whether
   LibreNMS/Icinga already alarm it (and if it is acked), and what is unverified.

## ES|QL notes for traps

- Strings take double quotes. In `DISSECT` patterns, escape the quotes in `varbinds`
  (`\"`); `traps.py` already does.
- Filter on `host.name` and `trap_oid` first. A `LIKE` over `message` across every
  `logs-infowest.*` stream scans billions of rows and times out.
- Cisco syslog varbind keys end in the router's log-history index (`clogHistMsgText.168362`),
  which changes per message and is only sometimes `.0`. Match it with `%{?i}` in `DISSECT`;
  a pattern with a literal `.0\"` silently returns nothing.
- IPv6 peer addresses in `CISCO-BGP4-MIB` trap keys are written as hex bytes
  (`cbgpPeer2State.ipv6."20:01:0d:b8:00:00:00:00:00:00:00:00:00:00:00:01"` is
  2001:db8::1). Search for a distinctive byte pair (`LIKE "*0d:b8*"`), not the text form.
- OSPFv3 traps give the router ID as a 32-bit integer (`ospfv3RouterId: "170446079"` is
  10.40.204.255), or, from some senders, dotted behind snmptrapd's
  `Wrong Type (should be Gauge32 or Unsigned32): ` prefix; `routerid` handles both.
- Numbers in syslog text can be space-padded (`Operating value:   0.71 dBm`); trim before
  `TO_DOUBLE`.
