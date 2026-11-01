# Data sources and parser notes

Verified live on 2026-10-19 against the iw LibreNMS instance and against tdc-ncs-core2 (NCS-55A1, XR 7.4.1), tdc-ncs-core100-1, and two ASR920s on XE 17.6.

## LibreNMS / Oxidized (GET only)

| Endpoint | Returns | Notes |
|---|---|---|
| `/oxidized` | `[{hostname, os, ip}]` | Every node handed to Oxidized (about 2,300). **No backup timestamps or status.** |
| `/oxidized/config/search/<s>` | `{status, count, nodes: [{node, full_name, dev_id}]}` | Node names only, so it's safe for discovery. Some routers appear twice, once under the mgmt IP and once under the Lo0, and the Lo0 node has `dev_id: null`. `te --tail` resolves both to the same device |
| `/oxidized/config/<hostname>` | `{status, count, config: [lines]}` | The config is a **list of lines**, each ending in `\n` |
| `/resources/ip/addresses` | `{ip_addresses: [{ipv4_address, ipv4_prefixlen, port_id, …}]}` | About 7,800 rows. Fetched once per run |
| `/ports/<id>` | `{port: [{device_id, …}]}` | |
| `/devices` | `{devices: [...]}` | Records include the SNMP community. The script never prints device records |
| `/ospf` | `{ospf_neighbours: [{device_id, ospfNbrIpAddr, ospfNbrRtrId, ospfNbrState, context_name, …}]}` | About 1,440 rows, fetched once per `te` run for the hop-adjacency check. It comes from discovery, so it's a few hours old. Rows with a `None` context are stale leftovers of current `''` rows, and they're kept. |
| `/ospf_ports` | `{ospf_ports: [{device_id, port_id, ospfIfIpAddress, ospfIfMetricValue, ospfIfType, context_name, …}]}` | About 1,800 rows (1,355 deduped). `port_id` is the **local** port. `ospfIfMetricValue` is the live v2 outbound cost. Used by `ospf` and `ospf-path` |
| `/ports?columns=port_id,device_id,ifName,ifAlias,ifSpeed,ifOperStatus` | `{ports: [...]}` | Every port in one call (about 46k rows). Without `columns`, only `port_id` and `ifName` come back. `get()` leaves `?=&,` unencoded so the query string survives; before 2026-10-31 it encoded `?` and the call 404'd |

**Hop adjacency (verified 2026-10-30).** The check walks each explicit path from the headend. A strict hop passes if it is an interface IP or router-id among the previous router's `full` neighbours, or if its router and the previous one list each other as neighbours from either side. Loose hops move the walk on without a check. Every leniency goes toward "adjacent", so a working tunnel is never flagged. That also means a stale neighbour row can hide a real problem. Some link IPs, mostly on XR, have no `ipv4_network_id` and some aren't in the IP table at all. In those cases a hop is resolved through the neighbour row's router-id. That's why pairing links by subnet from the IP table was rejected. On tdc-ncs-core100-1 the check flagged 11 of 16 tunnels, and both routers' rows agreed on every flagged pair. The rule is the one from the OSPF audit design (ims-test !389). The prototype code wasn't available, so this is a reimplementation of that rule. It has not yet been cross-checked against `--live` path-in-use.

**OSPF data model (probed 2026-10-31).**
- **`/ospf` `port_id` is the far end's port.** LibreNMS resolves it from `ospfNbrIpAddr`, so it is on another device for 1,313 of the 1,317 rows that have one. 123 rows have none, and 26 have the string `"0"`. Nothing on a neighbour row names the local interface.
- **Both OSPF tables carry stale `None`-context duplicates** of current `''` rows (343 of 1,440 neighbour rows, 491 of 1,806 interface rows). `ospf` and `ospf-path` keep the `''` row per (device, IP); after that, `/ospf` has 1,198 adjacency records. `te` keeps the stale rows on purpose (see above).
- **Near-interface pairing.** The near interface is the near router's OSPF IP whose true mask (from the IP table) contains the far IP, or the IP that the far router's own neighbour row points back at. Where they disagree, the result is `AMBIGUOUS-PAIR`; where neither works, `UNPAIRED`. On 2026-10-31: 1,123 paired, 12 ambiguous, 63 unpaired. Guessing by /31-/29 proximity was rejected: 14 records could only be paired that way, with nothing to confirm them. A reciprocal must also match devices at both ends, because 8 IP pairs are claimed by a third, stale router in LibreNMS.
- **Path costs are directed.** An edge A→B costs A's own `ospfIfMetricValue`. Using the far end's cost reverses every asymmetric link.
- **v3 has no SNMP source**, so it is parsed from the configs (grammar below). On 2026-10-31, 573 paired ends ran v3 with no cost at any level. For those, the script derives the cost OSPF itself uses: `auto-cost reference-bandwidth` from the v3 process (default 100 Mb/s) divided by the port's `ifSpeed`, minimum 1. That's 1 on every 100M+ port. Only 1 of 358 configs set a reference bandwidth (1,000,000, on both v2 and v3). With derived costs compared, `V2-V3-MISMATCH` rose from 13 to 26 rows. The new ones are mostly a v2 cost set above 1 (up to 1000 and 10000) with v3 left unset, which derives 1. `default` remains only where the port speed is unknown (28 ends).

**Pseudowire peers are Lo0 addresses** (for example `10.250.10.x` on cores), and **LibreNMS hostnames are management IPs** (for example `10.248.1.58`). Peers therefore resolve through the IP table (IP → port → device). An exact hostname match is the fallback, because tower ASR920s use Lo0 as the management address (`.255`).

Fleet counts on 2026-10-19, from search: xconnect 325, vfi 113, l2vpn 106, explicit-path 13, tunnel-te 8, interface Tunnel 8. None of these matched anything: `l2vpn vfi context`, `member pseudowire`, `backup peer`, `autodiscovery`, `evpn`, `auto-tunnel`.

## Grammar

IOS-XE samples (synthetic values):

```
interface GigabitEthernet0/0/0
 service instance 214 ethernet
  encapsulation dot1q 214
  xconnect 192.0.2.15 3507 encapsulation mpls      ! VC is often != service-instance number
!
l2 vfi 3592-example manual
 vpn id 3592                                        ! default VC for every neighbor
 bridge-domain 3592
 neighbor 192.0.2.15 encapsulation mpls
!
l2vpn xconnect context example
 member 192.0.2.24 1337 encapsulation mpls group 1337 priority 1
 member BDI1337
!
pseudowire-class EXAMPLE
 encapsulation mpls
 preferred-path interface Tunnel1
!
interface Tunnel1
 tunnel mode mpls traffic-eng
 tunnel destination 192.0.2.244
 tunnel mpls traffic-eng path-option 1 explicit name EXAMPLE-PATH
 tunnel mpls traffic-eng path-option 2 dynamic
!
ip explicit-path name EXAMPLE-PATH enable
 index 1 next-address 198.51.100.197
```

IOS-XR samples (synthetic values):

```
explicit-path name EXAMPLE_PATH
 index 10 next-address strict ipv4 unicast 198.51.100.238
!
interface tunnel-te85
 destination 192.0.2.255
 path-option 3 explicit name EXAMPLE_PATH
 path-option 20 dynamic
!
l2vpn
 pw-class EXAMPLE
  encapsulation mpls
   preferred-path interface tunnel-te 85
 xconnect group IW
  p2p 4401-example                     ! p2p/vfi names often carry customer names; keep them out of fixtures
   interface TenGigE0/0/0/15.200
   neighbor ipv4 192.0.2.122 pw-id 4401
    pw-class EXAMPLE
 bridge group EXAMPLE
  bridge-domain 207-example
   vfi 207-example
    neighbor 192.0.2.254 pw-id 207
```

The XR `l2vpn` block is parsed by indentation depth: the context path is the stack of `xconnect group` / `p2p` / `bridge group` / `bridge-domain` / `vfi` lines above each neighbor.

OSPFv3 cost samples (synthetic). XE puts it on the interface:

```
interface BDI210
 ip address 192.0.2.1 255.255.255.254
 ipv6 ospf 11071 area 0
 ipv6 ospf cost 1000
```

XR sets it under `router ospfv3`. The most specific level wins (interface over area over process), and it's joined to the interface's `ipv4 address`:

```
router ospfv3 11071
 cost 3
 area 0
  interface HundredGigE0/0/0/19
   cost 2
```

An XE/IOS interface with only `ip ospf` lines is `NO-V3`. On 2026-10-31, no XE interface used the `ospfv3` interface form.

## SNMP

Walks use `-On -Oq -Ox -Oe`, so OIDs, strings (as hex) and enums all come back numeric whether or not Cisco MIBs are installed locally. An object the agent lacks exits 0 with "No Such Object", so a nonzero snmpbulkwalk exit is always treated as `no-response`.

CISCO-IETF-PW-MIB `cpwVcEntry` = `1.3.6.1.4.1.9.10.106.1.2.1`. The index is an arbitrary `cpwVcIndex`, so the script joins columns by index. Column numbers below come from the MIB file in `github.com/cisco/cisco-mibs`, not from memory; a reviewer model got them wrong once.

| Col | Object | Format |
|---|---|---|
| 8 | cpwVcPeerAddrType | 1 = ipv4 |
| 9 | cpwVcPeerAddr | 4 hex octets |
| 10 | cpwVcID | integer |
| 26 | cpwVcOperStatus | 1 up, 2 down, 3 testing, 4 unknown, 5 dormant, 6 notPresent, 7 lowerLayerDown (CISCO-IETF-PW-TC-MIB) |

The PW MIB is populated on both XE and XR: 3 rows on a tower, 19 on core2, 721 on core100-1, each matching the config count.

MPLS-TE-STD-MIB (RFC 3812) `mplsTunnelEntry` = `1.3.6.1.2.1.10.166.3.2.2.1`, indexed by `tunnelIndex.instance.ingressLSRId.egressLSRId`. The LSR IDs are integers: `184158734` = `10.250.10.14`.

- **Instance 0 is the configured row; any other instance is a signaled LSP.** The table also lists transit and tail LSPs, so the script keeps only rows where ingress = our Lo0 and instance ≠ 0.
- **Columns:** 3 IngressLSRId, 4 EgressLSRId, 5 Name, 10 Role (1 head, 2 transit, 3 tail), 21 PathInUse (equals the path-option number), 22 ARHopTableIndex, 35 OperStatus (1 up).
- **`mplsTunnelARHopTable`** = `.166.3.2.7.1`, indexed by `listIndex.hopIndex`. Column 4 (IpAddr) is the hop as hex octets.
- **XR (NCS 7.4.1) populates the Tunnel, ARHop and CHop tables.** The reviewers' assumption that XR SNMP is empty was wrong on this platform.
- **XE (ASR920 17.6) has no ARHop table** ("No Such Object"). On the live LSP row, PathInUse and ARHopTableIndex are both 0. PathInUse is only on the instance-0 config row; CHopTableIndex (col 23) points to `.166.3.2.8.1.4` (computed hops). The script falls back to both.
- **Hop comparison is by device, not IP.** Each hop IP resolves through the IP table to a router, and repeats are collapsed. Example: te85's ERO `10.36.0.238, 10.32.216.207, 10.32.224.187, 10.32.224.190` and its RRO `10.250.10.13, 10.36.0.238, 10.32.216.255, 10.32.216.207, 10.32.224.254, 10.32.224.255` share only two IPs, but both resolve to the same four routers.

## Known gaps

- **Backup age is unknown.** LibreNMS doesn't expose Oxidized node status. If Oxidized's own REST API (`/nodes.json`) becomes reachable, add a freshness check.
- **SNMP is v2c only.** Add v3 if the routers move to it.
- **Offline tests cover only the OSPF/path logic.** `scripts/test_mpls_verify.py` (`python3 -m unittest test_mpls_verify` from `scripts/`) tests pairing, the v3 parser, link status, Dijkstra and the CLI contract on synthetic data. The pseudowire and TE parsers are still verified against live configs only. Fixtures must stay synthetic (RFC 5737 addresses, no customer names).
