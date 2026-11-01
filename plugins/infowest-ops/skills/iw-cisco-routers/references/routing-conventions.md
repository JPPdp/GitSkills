# InfoWest routing and config conventions

Read from production configs (route reflectors, ASR9k BNG, tower ASR920s and NCS cores) and
the customer ASR920 generator template. Addresses in this file are placeholders; real values
live in NetBox and the device configs.

## Identity and management

- One AS everywhere: **11071**. `router ospf 11071`, `router ospfv3 11071`, `router bgp 11071`.
- **Loopback0** is the device identity: router-id for OSPFv2, OSPFv3, BGP, and LDP
  (`mpls ldp router-id Loopback0`; XR `mpls ldp / router-id`). Set it explicitly; XR otherwise
  picks the highest loopback and can flip when a Lo1 appears. The RRs use Loopback1 for the
  IPv6 iBGP source.
- Site convention: ASR on `.255`, NCS on `.254` of the site block. Renumbering a tower ASR's
  Lo0 is the expensive path because the RRs, pseudowire peers, E7s, and customers key on it.
- Domain `infowest.net`; logging, NTP, SNMP, TFTP, domain lookup all `source-interface
  Loopback0`. Timezone `MST -7` + `MDT recurring` (XR `clock timezone MST US/Mountain`;
  `MST America/Denver` also appears). A handful of boxes carry stray `PST` spellings, which
  are wrong rather than a variant.
- ASR920 `GigabitEthernet0` is `vrf forwarding Mgmt-intf` + `shutdown` in the customer
  template. Production NCS540s put MgmtEth in a per-device mgmt VRF or default with
  `ssh server vrf default ipv4 access-list ssh_in`. On the bench that ACL blocks bench SSH; re-IP
  the bench or wipe first, never edit a prod ACL on a box returning to service.
- ACL names: `ssh_in` / `ssh_in_ipv6`, `snmp_acl`, `ntp_acl`, `deny_all`. NTP: `access-group
  peer ntp_acl / serve deny_all / serve-only deny_all / query-only deny_all`; XE uses standard
  ACLs 96 (deny) / 98 (peers).
- SNMP on XR: `snmp-server community <secret> RO IPv4 snmp_acl`, traps to the trap receiver
  from `trap-source Loopback0`. The community ACL only filters requests that use that
  community. A request with any other community still reaches the agent and fails as
  `%SNMP-SNMP-3-AUTH_FAIL ... unknown community from <ip>`, so customer space can still poll
  the agent. Dropping it before the agent takes management-plane protection
  (`control-plane / management-plane / inband / interface all / allow SNMP peer address ipv4
  ...`) or a UDP 161 filter at the edge (syntax not yet confirmed on an InfoWest chassis).
  Trap lists differ by core: on 2026-11-18 WAS-RCTCAB-NCS-CORE had `snmp-server traps syslog`
  and `traps snmp authentication`, and WEBB-NCS-CORE1 had neither. The auth-fail source IP
  only reaches the trap store (iw-network-logs `traps.py authfail`) from boxes forwarding syslog as traps; the
  authentication trap itself carries no source.
- Baseline AAA on ASR920: `aaa new-model`, login/exec default local. Ops user pubkeys via
  `ip ssh pubkey-chain`. The Oxidized survey of 234 ASR920s (2026-11-08) found none using
  TACACS+; seven use `local group radius`. As of 2026-11, TACACS+ to Radiator is being rolled
  out with `local` first, so local and automation accounts keep working.
- "Authentication expired" on every command mid-session, without a logout, is TACACS+ command
  authorization failing on the server. Radiator keeps a login's context for
  `AuthorizationTimeout` (600 s by default) and rejects authorization after that. It also
  happens after a Radiator restart. Fix it on the server (`AuthorizationTimeout 28800`), not
  the router.
- Lines: XE `line con 0 exec-timeout 15 0 / escape-character 3 / stopbits 1`, `line vty 0 5
  exec-timeout 30 0 / transport input telnet ssh`. XR `line default exec-timeout 60 0 /
  escape-character 0x3 / transport preferred ssh`.
- NCS540 production extras: `fpd auto-upgrade enable`, `call-home ... contact smart-licensing`,
  `install repository csm-managed-repo` (Cisco CSM manages images), `snmp-server chassis-id
  InfoWest NCS540 Router`. ASR920: `service unsupported-transceiver`, `transceiver type all
  monitoring`, `lldp run`, `sdm prefer default`.
- **IW banner MOTD** ("The Internet People") on a console = IW production config is present.
  All purchased gear arrives wiped, so the config is IW's own and prod creds work. A hostname
  like `*-CORE1-NEW` may be a staged core; confirm release before wiping.

## OSPF: always v4 + v6

- Every routed link runs OSPFv2 **and** OSPFv3 on the same interface with the same cost,
  `network point-to-point`, single area 0, `area 0 authentication message-digest` with per-link
  MD5 keys (v4 only). Hello 1 is the norm; dead intervals vary across the fleet (5, 8, 10 and
  6 s most common, some `minimal`), so check both ends before assuming one value. Tooling must emit paired commands (`ip ospf
  cost` + `ipv6 ospf cost` on XE; `router ospf` + `router ospfv3` interface cost on XR) and
  flag divergence.
- `redistribute connected metric 1`. Where a router runs iBGP alongside OSPF, filter it to
  loopbacks (`route-map ospf-permit-loopback` / RPL `bgp-allow-loopback-only`) so OSPF carries
  only Lo0 and iBGP carries the rest. The XR NCS cores run no BGP, so they redistribute
  connected unfiltered by design (all 91 XR OSPF routers, surveyed 2026-10-30). An NCS that
  takes on iBGP, such as a tower replacement, needs the filter. `mpls traffic-eng router-id
  Loopback0` + `area 0`; XR adds `nsf cisco`, `log adjacency changes`.
- Costs encode preference: fiber core links 1, Lumen 10, Cross Hollows 2, radios 1000+,
  parked/unused 6000; customer templates use 100 primary / 1000 / 5000 / 6000 backup. Set costs
  explicitly rather than `no cost`; defaults derive from bandwidth and can differ per interface.
- Cost-move method: raise the old path far above the new link's final value first (nothing
  moves), optionally tie for ECMP as a live test, then set the new link's final cost. Change
  both ends together (cost is per-direction). Verify with `show ip route <anchor>` next-hop
  and forward metric (E2 routes keep the originator's tag; only `via` and forward metric
  change), and confirm a customer site cannot become transit between two cores.
- Default CoPP on a fresh ASR920 can drop OSPF DBDs.

## Interfaces, MTU, EVC

- ASR920 p2p links are **BDI + EVC**: on the physical port `service instance N ethernet /
  encapsulation dot1q N / rewrite ingress tag pop 1 symmetric / bridge-domain N`, then
  `interface BDI N` carries IP, OSPF, MPLS. VLAN = BDI = bridge-domain = service instance. The
  XR far end is a dot1q sub-interface (`TenGigE0/0/0/X.N encapsulation dot1q N`).
- MTU: physical 9216 (XE) / 9646 (XR 100G); `ip mtu 9202` + `ipv6 mtu 9202` on customer BDIs,
  `ipv4 mtu 9214` on NCS sub-ints, 9600 on 100G. An explicit IP MTU on one end against an
  unset default on the other is common and not automatically a fault; compare the effective
  MTU before calling it a mismatch. **OSPFv3 adjacency stuck** is where a mismatch does
  bite: OSPFv3 checks the interface's IPv6 MTU in database exchange, so a link with IPv4
  OSPF `FULL` and the OSPFv3 neighbor cycling down → init → 2WAY (or parked in
  EXSTART/EXCHANGE) is an IPv6 MTU mismatch until proven otherwise. Compare the effective
  IPv6 MTU on both ends (`show ipv6 interface <if> | include MTU` on XE and XR), match them,
  and check `show ospfv3 neighbor` reaches `FULL`. Confirmed 2026-12-02 between
  stonecliffnorth and rht-asr920: about 1,400 OSPFv3 state changes a day for over a week,
  no LibreNMS alert, `FULL` within a minute of fixing the MTU. iw-network-logs `traps.py churn`
  finds these fleet-wide. 100G ports: `carrier-delay up 1000 down 0`,
  `dampening`, `ethernet udld mode normal`. `no ip redirects`, `no ip proxy-arp`, `ipv6 enable`
  on BDIs.
- **A turn-up `loopback external` left on a port breaks IPv6 ND and nothing else visible.**
  Carriers ask for a loopback while testing a circuit, and it can stay in the config. On
  2026-11-23 one survived on a Lumen 100G (XR, NCS core): IPv4, OSPFv2 and OSPFv3 `FULL`,
  LDP and 6PE all worked and traffic counters looked normal, but `show ipv6 neighbors` showed
  the far end's link-local as `INCMP` on one router and `GLEAN` on the other. Only native IPv6
  routed by OSPFv3 (not 6PE) used the link, so it blackholed silently once a cost change moved
  that traffic onto it. The symptom showed up far away: cnWave POPs sourcing from an
  OSPFv3-routed `fd94` prefix dropped out of E2E while nodes on the 6PE-carried `fd60` space
  stayed up. `no loopback external` fixed it immediately (expect a brief port bounce).
  `mpls_verify.py ospf` flags it as `PORT-LOOPBACK`. When IPv6 fails across a link that OSPFv3
  shows healthy, check `show ipv6 neighbors` on both ends and look for an interface-level
  loopback in both configs (`show running-config | include ^ loopback`; a plain grep for
  `loopback` also hits every `interface Loopback0` and route-policy name).

## MPLS: LDP + RSVP-TE on every core link

- XE: `mpls label protocol ldp`, `no mpls ip propagate-ttl forwarded`, `mpls traffic-eng
  tunnels`; per BDI `mpls ip` + `mpls traffic-eng tunnels`, `ip rsvp bandwidth`, recorded here as `99 percent 50` (**verify on gear**: that doesn't match the documented XE grammar `ip rsvp bandwidth percent <n>`, so copy the exact line from a running config before reusing it),
  RSVP hello reroute refresh interval 5000 misses 5, `ip rsvp signalling dscp 30`.
- XR: `mpls ldp / interface X`, `mpls traffic-eng / interface X`, `rsvp / interface X /
  bandwidth <kbps>` (1G 1000000, 10G 10000000, 100G 100000000). LDP + TE/RSVP are in the LNT
  base image.
- RRs use `mpls ldp router-id Loopback0 force` and LDP neighbor passwords; the BNG restricts
  label allocation (`label local allocate for LDP_DONT_ADVERTISE`).
- An OSPF interface without LDP black-holes labeled traffic if it ever carries transit. Any
  interface added to OSPF on a core or tower gets `mpls ip` (XE) / `mpls ldp interface` (XR) in
  the same change.
- **TE explicit paths fail silently.** A strict `next-address` hop that isn't directly
  connected to the previous hop makes CSPF reject that path-option, and the tunnel quietly
  falls through to the next one (usually `dynamic`). It stays up, on a path nobody chose: on
  2026-10-31, 70 of 102 TE tunnels had such an option. When traffic rides a radio although
  OSPF costs prefer fiber, check the headend tunnels' explicit paths before the costs (the
  700 S / 1224 S Siklu case was TE, not a cost tie). `mpls_verify.py te` flags it as
  `NONADJACENT-HOP`, and `--live` shows the tunnel `NOT primary`. `mpls_verify.py ospf-path
  <a> <b>` shows the OSPF path as configured and with radios removed. If OSPF already avoids
  the radio, the cause is TE.
- Customer handoff: untagged `service instance <VC> ethernet / encapsulation untagged /
  xconnect <remote-PE-Lo0> <VC> encapsulation mpls`; by convention the VC ID doubles as the
  service-instance ID on new handoffs, but the fleet often deviates (verified 2026-10-19), so
  match pseudowires on VC, never on the service-instance number.
  Egress shaper `MC_<rate>_PARENT_<rate>` → child `MC_<rate>_CHILD_QL`. The ASR920 1G handoff
  standard is `service-policy output MC_1G_PARENT_1G` (shape 999000000, child
  `MC_1G_CHILD_QL`) plus `hold-queue 4096 out`; it replaces the older `MC_1G_1M`, still on most
  ASR920s. Never put a 1G shaper on a port running at 10G. `platform xconnect
  load-balance-hash-algo mac-ip-instanceid`. Tower ASRs also carry `l2vpn vfi` to the BNG.

## BGP: iBGP to two route reflectors, labeled

- Hub and spoke: ~340 clients peer with **two RRs** (IOS 7301s) from Lo0. RR peer-groups
  `ibgp-peer` (v4) and `ibgp-ipv6-peer` (v6): `remote-as 11071`, `update-source`, and under
  each AF `send-community both`, `route-reflector-client`, **`next-hop-self`**, **`send-label`**.
  AFs ipv4 / ipv6 / vpnv4. Route-map `bgp-enforce-labels` = `set mpls-label`. RR `next-hop-self`
  puts the 7301s in the data path (known, intentional).
- A tower ASR920 today: iBGP-only to both RRs, ~10k prefixes, `send-label` in both AFs, vpnv4,
  originates a site aggregate. No eBGP, no VRFs. Every tower has the same two neighbor lines.
- **`send-label` = BGP labeled-unicast (RFC 3107) / 6PE.** This is the "99% BGP wall" when
  porting to XR. On XR: `address-family ipv6 labeled-unicast` (and/or ipv4 LU) on the neighbor,
  plus `allocate-label all` under the global AF for locally originated prefixes. A faithful port
  to plain `ipv4 unicast` comes up Established with the full table and forwards nothing.
- **Proven XR block** (the BNG's `neighbor-group rr-ibgp-peer`, ~20 lines): `remote-as 11071`,
  `update-source Loopback0`, `address-family ipv4 unicast { route-policy rr-allow-all in;
  route-policy bgp-deny-loopback out; next-hop-self }`, `address-family ipv6 labeled-unicast {
  route-policy rr-allow-all in/out; next-hop-self }`; globals `bgp router-id <Lo0>`,
  `bgp graceful-restart` (restart-time 120, stalepath 360), `bgp log neighbor changes detail`.
  Minus the subscriber redistribution, this is the NCS tower BGP config.
- XR porting traps: RPL is implicit-drop (route-map's implicit permit must become an explicit
  `pass`); no peer-groups (neighbor-group / session-group); explicit `bgp router-id`;
  `allocate-label all`; `nexthop trigger-delay critical` never 0; don't ECMP-mix LDP, BGP-LU,
  and 6PE. Do not carry unicast and labeled-unicast for the same AF on one session without an
  RPL split (the BNG keeps v4 unicast-only and v6 LU-only).
- House RPL/prefix-set names: `rr-allow-all`, `bgp-deny-loopback`, `allow-all`, `drop-all`,
  `allow-all-but-default`, `blackhole-in/-it` (community 66 → drop), `static-to-ospf`;
  `LOOPBACK`, `DEFAULT-ROUTE`, `IPV4-MARTIANS`, `IPV6-MARTIANS`, `AS11071-ROUTES`,
  `DONT-ADVERTISE`, `SUBSCRIBER-<net>-32s`.
- Cisco 25.2 vs 26.x BGP guides differ only in multi-instance BGP, TCP-AO rollover, and
  `oor route-eviction`; LU/6PE config lives in the MPLS guide, not the BGP chapter.
- Low-risk production test for a new NCS: add it as an RR client with `route-policy drop-all
  out` (receives the table, originates nothing), verify LU capability and `show cef` label
  stacks, then originate one test prefix.
- Reading state: BGP `Active` means down (retrying TCP). `show tcp brief` `SYNSENT` from the
  egress address = missing `update-source`; no socket = unreachable. iBGP AD 200 loses to
  OSPF 110 in the RIB. Towers run BFD because a dead far end otherwise waits the 180 s hold.

## L2 on XR: bridge-domain + BVI

- XR has no `interface Vlan`. Equivalent is `l2vpn bridge group / bridge-domain` with the
  member sub-interfaces plus `routed interface BVIx`. **XR bridges only the sub-interfaces
  explicitly listed**: a ring VLAN needs both ring ports as members. Sub-ints need `l2transport`
  and `rewrite ingress tag pop 1 symmetric`; the BVI must be added under `router ospf`
  (defaults to broadcast type); no STP on plain bridge-domains.
- Field failure to remember: an N540X-4Z14G2Q-D as sole gateway with ring VLANs in a
  bridge-domain passed no traffic. Leading cause is a single ring sub-int in the domain.
  InfoWest has zero production BVIs today; lab this pattern before any tower cutover.

## DHCP on XR: relay, don't serve

XR's on-box `dhcp ipv4 server` has no static reservations and minimal options. Use the BNG
pattern: `dhcp ipv4 / profile <name> relay|proxy / helper-address vrf default <server> giaddr
<ip>` bound per interface. Pick first NCS cutover sites without local pools.

## Business customers on the BNGs: static subscribers and DIA routes

Static-IP business customers end on the ASR9k BNGs (`tdcasr9k1-bng-N` at TDC, and
`ovrasr9k1-bng-1`), in one of two shapes. Each BNG uses its own bundle (BE10, BE20, BE30 at TDC),
so the bundle numbers below are examples. Both are invisible to ARP lookups, so `librenms.py arp <customer IP>` returning nothing
says nothing about where the customer lives.

- **Static subscriber**: one sub-interface per customer, the customer's WAN being the other host
  of a `/30`. The access site's NCS core carries the same VLAN at L2 to the BNG, as
  `Bundle-EtherNN.<vlan> l2transport` with the same description.
  ```
  interface Bundle-Ether20.<vlan>
   description "<Customer> [#<account>] - <town> - BNG"
   ipv4 point-to-point
   ipv4 address 192.0.2.177 255.255.255.252
   service-policy type control subscriber STATIC
   encapsulation dot1q <vlan>
   ipsubscriber interface
  ```
- **DIA with a routed block**: a plain `/30` handoff sub-interface (no subscriber policy) plus
  a static route to the customer's firewall, under `router static / address-family ipv4 unicast`:
  `198.51.100.0/24 Bundle-Ether30.<vlan> 192.0.2.90 description <Customer>`.

The BNG redistributes both (`redistribute subscriber`, `redistribute static`), so every other
router sees the prefix as iBGP (AD 200) via the BNG's Lo0, learned from the RRs.

**Finding the BNG for a customer IP**: `librenms.py config-search` (librenms-api) on the address
the config actually contains: the `/30`'s gateway (the first host, one below the customer's WAN
IP) or the routed block's network address, never the mask. The customer's own
IP rarely appears in any config. A customer name or account number from the description also
works. Then `config <bng> --grep` the hit for the interface or static route.

**Subscriber session detail**: on the BNGs, `show subscriber session filter interface <if>
detail` isn't a complete command: append `internal` (seen on bng-2, 2026-12-01). RADIUS-pushed
attributes appear under "User Profile received from AAA" (e.g. `sub-qos-policy-in/-out`). A
per-subscriber ACL pushed from RADIUS shows there too and never appears in the running config.

## Tower ASR920 → NCS540 replacement (design state)

- Target hardware N540X-6Z18G(-SYS-D), aarch64 LNT. A production core of that model already runs
  LDP/TE/RSVP/pseudowires/bridge-domains/OSPFv2+v3/BFD, so LNT unknowns shrink to
  labeled-unicast, BVI, and DHCP relay. **BGP is not the hard part**; the L2 porting mass is
  (BDIs → routed sub-ints + bridge-domain/BVI, EVCs, xconnects, QoS, local pools, EEM applets).
- Test venues: XRv9k (syntax and RPL fluency only; classic XR cannot prove LNT), the IW lab NCS,
  and a spare 6Z18G as an RR listener. XRv9k under WSL2 on AMD is a dead end; use CML.

## Site cutover method (staged spares)

- Stage spares at the new site with all uplinks `shutdown`, pre-light strands, then cut one
  link per step: **old port shut → far-end optic swap → new port no shut**, so a /31 is never up
  twice and OSPF drains on dead-timer. Exposure per step = one reconvergence.
- Hybrid identity: a new NCS gets a new Lo0 (parallel peering); the ASR keeps its Lo0 because
  every L2VPN peer and both RRs key on it, so far ends see a flap, not a new neighbor.
- Set clock/NTP before `crypto key generate`. Verify the boot statement matches bootflash.
  Baseline capture before, a DONE test per step, hold the gate a business day before decom.
  Reused boxes go through the wipe/upgrade bench.
