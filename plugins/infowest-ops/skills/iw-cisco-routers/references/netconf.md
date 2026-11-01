# NETCONF on InfoWest Cisco routers

Read-only NETCONF (SSH, TCP 830) for troubleshooting reads. Verified 2026-11-06 to 2026-11-16
on the lab NCS540, the lab ASR920 (XE 17.6.8), tdc-ncs-core2 (NCS-55A1, XR 7.4.1), tdc-ncs-core1
(XR 6.6.25) and two FFH borders (NCS-55A2: JAX on XR 24.4.2, CLT on 25.4.2). Classic-XR ASR9k
BNGs don't work (see below). The working client is the `iwnc` prototype in `devops/netconf-mcp`
(Python + ncclient; `check` runs every read against a box, `schema` fetches YANG plus its
submodules). Its reads were ported into the iw-mcp Cisco routers server's NETCONF Backend
(`netconf-backend/` in devops/iw-mcp, #130 and #131).

## Enabling it

**XR**, applied with `commit confirmed 300` from a second session:

```
ipv4 access-list netconf_in
 10 permit ipv4 <client or management subnet> any
!
netconf-yang agent
 ssh
!
ssh server netconf vrf default ipv4 access-list netconf_in
```

- **Never use MPP for this.** `control-plane management-plane inband interface ... allow
  NETCONF peer address ...` restarted the SSH server on commit and left ports 22 and 830 both
  refused on the lab NCS. Recovery needed console access. The ACL above restricts NETCONF
  without touching SSH.
- If management lives in a VRF, the `ssh server netconf vrf` line names that VRF.
- The first session after enabling took about 3 s; later ones take under 1 s.
- Roll back to a commit ID (`show configuration commit list`), never by count. A rollback is
  itself a commit, so counts shift.
- **Host key.** A box with only an RSA host key offers `ssh-rsa` (SHA-1) alone, and paramiko
  5.x refuses it: "Incompatible ssh peer (no acceptable host key)". tdc-ncs-core1 did this. Fix
  on the router with `crypto key generate ecdsa nistp256` (exec mode, no commit, the RSA key and
  open sessions stay). OpenSSH users of `[host]:830` then get a one-time new-key prompt.
  `ssh -vvv -p 830 HOST 2>&1 | grep -A1 'peer server KEXINIT'` shows what the box offers.
- **Classic XR (32-bit, ASR9k BNGs on 6.7.3 and 6.9.2): don't.** With `asr9k-mgbl-px` active and
  `netconf-yang agent ssh` configured, the `netconf` process crash-loops (`show processes
  netconf`: respawn count climbing, "last exit due to SIGIOT"); `show netconf-yang status` prints
  nothing, and clients log in, then the session closes at the hello. Remove the config rather
  than retrying. 64-bit XR 6.6.25 on an NCS was fine.
- Per-session cost varies by box. One full sweep of every read used about 120 s of netconf CPU
  on tdc-ncs-core1, and its syslog read took 34 s. Ask for one topic, not everything.

**XE (ASR920)**: `netconf-yang`, plus `netconf-yang ssh ipv4 access-list name <acl>`. The VTY
`access-class` does not apply to NETCONF.
- After `netconf-yang`, the box needs about 4.5 min to reach `%DMI-5-SYNC_COMPLETE`, and
  refuses connections until then.
- The initial sync holds one CPU core at about 92% for a few minutes and adds about 190 MB of
  memory. Enable it fleet-wide in a window.

## Accounts and authorization

- **XR:** a read-only account is task group `read-only-tg`, either local (`username ...
  group read-only-tg`) or from TACACS+. `edit-config` on the candidate datastore is then
  refused with `access-denied`.
- **TACACS+ first means the local account is only a fallback.** With `aaa authentication
  login default group <TACACS group> local`, a TACACS+ server's accept or reject is final
  whenever one answers; the local account is tried only when no TACACS+ server answers. A service
  account on both needs the same password in both, or it fails exactly when TACACS+ is down.
- **XE:** NETCONF requires priv 15. A lower-privilege user fails as "Authentication failed"
  even with a good password.
- **On XE a priv-15 NETCONF user can write.** NETCONF bypasses command authorization. So a
  "read-only" XE NETCONF account is read-only only if the client sends nothing but `<get>`,
  `<get-config>` and `<get-schema>`, or NACM rules restrict it.

## The empty-reply trap (XR)

A subtree filter with a wrong path returns an empty `<data/>`, exactly like a real "none".
It does **not** return an error. On the core, OSPFv3 neighbors read through
`default-vrf/neighbors` came back empty while the router had 11 neighbors; the right container
is `neighbor-process-table`.

- Build filters from the box's own YANG (`get-schema`, including the `-subN` submodules that
  hold the leaf names), not from GitHub copies. Leaf names drift between releases.
- Prove each read once against a positive signal: a summary count from the same model, the
  CLI, or a box known to have the feature. After that, treat no rows as "could not read"
  unless that read is one where empty is normal (alarms, a protocol not configured).
- **Leaf names drift by release.** XR 6.6 names the OSPF summary counts `sa-num-nbrs`,
  `sa-num-intf`; 7.x renamed them `num-nbrs`, `num-interfaces`. Keep the YANG per router
  (`iwnc` saves `get-schema` output under `yang/HOST/`); a module cached from one box says
  nothing about another release.
- **A missing list key can be an error, not an empty reply.** Asking BGP oper for a VRF that
  isn't under `router bgp` returns `operation-failed`. Check the CLI before suspecting the path.
- Matching rows by element name needs care. A list's key leaf can share the list's name (XR
  commit `<commit>` inside each `<commit>` entry), and a module root can share a list's name
  (`<reboot-history>`). Select list entries that have children, and skip wrappers.

## XR read paths verified on the core

| Read | Subtree | Notes |
|---|---|---|
| OSPFv2 neighbors | `Cisco-IOS-XR-ipv4-ospf-oper` `ospf/processes/process/default-vrf/adjacency-information/neighbors` | `neighbor-id`, `neighbor-ip-address`, `neighbor-interface-name`, `neighbor-state`, `neighbor-up-time` (seconds). No area leaf |
| OSPFv2 interface costs | `.../default-vrf/interface-information/interface-briefs` | Not `default-vrf/interface-briefs` (that only exists per area). `interface-link-cost`, `ospf-interface-state` (`mgmt-ospf-ifs-...`) |
| OSPFv2 summary | `.../default-vrf/ospf-summary` | `num-interfaces(-up)`, `num-nbrs(-up)` (6.6: `sa-num-intf(-up)`, `sa-num-nbrs(-up)`): the positive signal for the reads above |
| OSPF v2/v3 in a VRF | `.../process/vrfs/vrf[vrf-name]/...` | Same tables as `default-vrf`, one level down. Confirmed on the FFH JAX border (OSPF runs in VRF `FFH-LAN`) |
| OSPFv3 neighbors / costs | `Cisco-IOS-XR-ipv6-ospfv3-oper` `.../default-vrf/neighbor-process-table`, `.../interface-brief-process-table` | Neighbor ID is the list key `neighbor-address`. Brief: `interface-link-cost`, `interface-neighbors` |
| OSPFv3 summary | `.../default-vrf/summary/aggregate-statistics` | `interface-number`, `neighbor-number` |
| LDP neighbors | `Cisco-IOS-XR-mpls-ldp-oper` `mpls-ldp/nodes/node/default-vrf/neighbor-briefs` | Counts are under `nbr-br-af-info` (`num-of-nbr-discovery`, `-addresses`, `-lbl`), one per address family. **Positive signal:** add `<summary/>` beside `<neighbor-briefs/>` in the same `default-vrf`; `summary/common/number-of-neighbors` makes an empty table a real none only when it is 0. Checked on the lab NCS540 (25.2.2) |
| TE heads | `Cisco-IOS-XR-mpls-te-oper` `mpls-te/p2p-p2mp-tunnel/tunnel-heads` | **Active path option:** `tunnel-current-lsp/s2l/active-path-option/option-index`, `path-option-type`, `explicit-path-name`. That shows the silent strict-hop fallback directly. The bag-level `uptime` is a Unix timestamp, despite "seconds since" in the model. Takes about 5 s. From the YANG only, not yet read on a router: the config's path options are in oper `destination/path-option-entry` (`path-option-index`, `path-option-type` `explicit`/`dynamic`; lowest index = first option), and `mpls-te/tunnels/summary` counts `p2p-head-tunnels`, `p2p-mid-point-s2-ls`, `p2p-tail-s2-ls` for a positive signal. The active option's type is `path-option-explicit-name`/`-explicit-id`/`-dynamic`, the entries' `explicit`/`dynamic`, so normalise before comparing |
| TE mid/tail LSPs | `.../p2p-p2mp-tunnel/tunnel-remote-briefs` | `signaled-name` starts with the head-end hostname; `s2l/role`, `s2l/ingress-interface`, `s2l/egress-interface` |
| Route lookup | `Cisco-IOS-XR-ip-rib-ipv4-oper` `rib/vrfs/vrf/afs/af/safs/saf/ip-rib-route-table-names/ip-rib-route-table-name/destination-kw/dest-next-hop-routes/dest-next-hop-route[address]` | Longest match (`show route resolving-next-hop`). **Not `dest-best-routes`**, which is "best local" and returned the router's own interface /32. IPv6: `ipv6-rib`, same shape |
| Commit history | `Cisco-IOS-XR-config-cfgmgr-exec-oper` `config-manager/global/config-commit/commits` | `commit-id`, `timestamp` (the router's local clock, no zone), `user-id`, `line`, `client-name`: `CLI`, `YANG Framework` (presumably NETCONF or gNMI) or `Rollback`, not `NETCONF`. About 100 kept; sent oldest first. `label` and `comment` are YANG leaves that came back on none of the lab NCS540's 100 commits. Checked on the lab NCS540 (25.2.2) |
| Syslog | `Cisco-IOS-XR-infra-syslog-oper` `syslog/messages` | The filtered fetch is an RPC (`get-syslog`). A get-only client reads the whole buffer (3,675 lines on the core, about 3 s) and trims it locally. **Select leaves** inside `<message>` (`<message-id/><time-stamp/><severity/><category/><group/><message-name/><text/>`): every message still comes back, and the lab NCS540's 1,318 shrank from 824 KB to 554 KB. `time-stamp` is epoch milliseconds; `time-of-day` is a local-time string. `text` carries the mnemonic (`proc[pid]: %PKT_INFRA-LINK-3-UPDOWN : ...`). A router's buffer is rarely empty, so treat an empty one as could-not-read |
| Environment | `openconfig-platform` `components/component` (`name`, `state`, `power-supply`, `fan`) | `state/temperature/instant`, `alarm-status`. PSU `output-power` / `input-voltage` are openconfig `ieeefloat32`, sent base64 (`QvoAAA==` = 125.0 W). Some PHY sensors read 0/0, meaning they don't report. A PSU can carry no `power-supply` readings at all: on the lab NCS540 neither DC PSU did, the faulted one being `oper-status` `INACTIVE` (CLI `OFFLINE`). Pick PSUs by `state/type` `POWER_SUPPLY`, never by having a reading, or a dead one drops out. About 6 s |
| Inventory | same `components` tree | The `CHASSIS` component (`Rack 0`) has PID and serial but no `software-version`; XR puts the version on the route processor (`CONTROLLER_CARD`, `0/RP0/CPU0`). Checked on the lab NCS540 (25.2.2) |
| Active alarms | `Cisco-IOS-XR-alarmgr-server-oper` `alarms/detail/detail-system/active/alarm-info` | `set-time`, `severity`, `group`, `description`. An optics alarm's port is in `module` (with a leading space, e.g. ` Optics0/0/0/29`), which the CLI prints ahead of the description; `location` is only the RP that raised it, and `interface` reads `N/A`. Checked on the lab NCS540 (25.2.2) |
| Interfaces | `Cisco-IOS-XR-pfi-im-cmd-oper` `interfaces/interface-xr/interface[interface-name]` | **Flaps are `state-transition-count`**, on the interface entry, so sub-interfaces have it too: `show interfaces`' "Interface state transitions", which NetOps calls flaps; `last-state-transition-time` (ns since the epoch, 0 = never) is "Last link flapped". `carrier-transitions` ("N carrier transitions") is in `interface-statistics/full-interface-stats`, physical ports and bundles only, and can run higher: carrier delay keeps short bounces from changing the state (11 vs 15 on one port). `data-rates/input-data-rate` is kbps despite the YANG's `bit/s`. Sub-interfaces carry `interface-statistics/basic-interface-stats` only (no CRC, carrier or rates), and BVIs and loopbacks no counters at all, so a missing counter means not reported, not 0. Checked against the CLI on the lab NCS540 (25.2.2) |
| Optics | `Cisco-IOS-XR-controller-optics-oper` `optics-oper/optics-ports/optics-port[name]/optics-info` | Keyed by the controller (`Optics0/0/0/29`), not the interface. 13 to 20 s for 54 ports, so ask for one. Power 0.01 dBm, but rx/tx thresholds 0.1 dBm (`rx-low-threshold`, `rx-low-warning-threshold`...); temperature and its thresholds 0.01 C, voltage and its thresholds 0.01 V, bias (`lane-data/laser-bias-current-milli-amps`) 0.01 mA. Bias thresholds (`lbc-th-*`, e.g. 13000) are in an unconfirmed unit. One `lane-data` per lane, `lane-index` from 0. **Alarm flags are in `optics-alarm-info/*/is-detected`**, with lanes counted from 1: `low-rx1-power` is the alarm manager's LANE-0, while `lane-data/lane-alarm-info` stayed all false. `alarm-detected` is the port's flag. Warnings have no flag, only thresholds; the alarm manager raises both. An empty cage is `optics-present false` with every reading and threshold 0, and an unknown name is an empty `<data/>`. Checked on the lab NCS540 (25.2.2) |
| LLDP neighbors | `Cisco-IOS-XR-ethernet-lldp-oper` `lldp/nodes/node/neighbors/details/detail/lldp-neighbor` | `detail` has no key, so it's read whole. Leaves: `receiving-interface-name`, `chassis-id`, `port-id-detail`, then a second, nested `detail` with `system-name`, `port-description`, `system-description`, `enabled-capabilities`, `network-addresses/lldp-addr-entry/address/ipv4-address`. **Positive signal:** add `<global-lldp/>` to the same filter; `global-lldp/lldp-info` (chassis ID, timers) comes back whenever LLDP is on, even with no neighbors. Without it, an empty result can also mean LLDP is off (seen on tdc-ncs-core1). A port description with spaces comes in literal quotes, like interface descriptions. Checked on the lab NCS540 (25.2.2) |
| ARP | `Cisco-IOS-XR-ipv4-arp-oper` `arp/nodes/node/entries/entry` | Keyed by `address` and `interface-name`. A content match on `<address>` or `<hardware-address>` alone works. The MAC must be written as XR stores it, lowercase `aa:bb:cc:dd:ee:ff`; any other form is a silent miss. **Positive signal:** select `<node-name/>` beside `<entries>`; the node comes back even when no entry matches, so a miss is a real "not in the table". `state` is `state-dynamic`, `-interface`, `-incomplete`, `-deleted`...; `age` is seconds. Checked on the lab NCS540 (25.2.2) |
| Bundles | `Cisco-IOS-XR-bundlemgr-oper` `bundles/bundles/bundle` | `data/bundle-status`, member `member-mux-data/member-state` (`bmd-mbr-state-active`), `mux-state`, reason in `member-mux-state-reason` (`bm-mbr-state-reason-partner-not-agg`...). `data/available-bandwidth` and member `bandwidth` are kbps. 13 KB whole for two bundles. **Positive signal:** `lacp-data/global/system-id/system-mac-address` (a separate get); seen on the lab NCS540, which has bundles, so that a bundle-less router answers it is unconfirmed |
| RSVP | `Cisco-IOS-XR-ip-rsvp-oper` `rsvp/interface-briefs/interface-brief` | `allocated-bit-rate`, `max-bandwidth`, `max-flow-bandwidth` under `bandwidth-information/pre-standard-dste-interface` (the DS-TE mode's container), in bits/s: a 10G port reads `10000000000`. **Positive signal:** `rsvp/summary/database-counters/interfaces` in the same filter. Checked on the lab NCS540 (25.2.2) |
| L2VPN xconnects | `Cisco-IOS-XR-l2vpn-oper` `l2vpnv2/active/xconnects/xconnect` | Find the AC and PW by `segment1`/`segment2`'s `segment-type` (`l2vpn-segment-type-ac`/`-pw`/`-unresolved`), not by position: an unresolved AC can leave the PW in `segment1`. AC: `attachment-circuit/interface/name`, `attachment-circuit/state`. PW: `pseudo-wire/peer-id/ipv4-peer-id`, `pseudo-wire-id`, `state` (segment state), `pseudo-wire-state` (`l2vpn-pw-state-provisioned` = the far end never answered). The whole entry carries statistics; select leaves. **Positive signal:** `active/xconnect-summary/number-xconnects` in the same filter; 0 is a real none (seen on FFH CLT, 25.4.2). Checked on the lab NCS540 (25.2.2) |
| L2VPN bridge domains | `.../l2vpnv2/active/bridge-domains/bridge-domain` | **Select leaves:** whole was 1.6 MB and 2.3 s for 26 bridge domains on the lab box, 35 KB selected. `bridge-domain-group-name`, `bridge-domain-name`, `bridge-domain-info/{bridge-state,number-a-cs,number-a-cs-up,number-pseudowires,bridge-mtu}`, `bridge-acs/bridge-ac/{interface-name,attachment-circuit/state}`. **Positive signal:** `active/bridge-summary/number-bridge-domains`. Checked on the lab NCS540 (25.2.2) |
| QoS | `Cisco-IOS-XR-qos-ma-oper` `qos/interface-table/interface/{input,output}/service-policy-names/service-policy-instance/statistics/class-stats` | Policer exceed/violate, match/transmit/drop rates. Confirmed on tdc-ncs-core1 (one input policer); core2 and the FFH borders have no policies. **Positive signal:** select `qos/nodes/node/node-name` beside `<interface-table>`; it comes back on a router with no policies, whole or with one `interface-name` key, while `interface-table` alone is an empty `<data/>`. With one interface named, the node list doesn't prove that interface exists. Checked on the lab NCS540 (25.2.2) |
| BFD | `Cisco-IOS-XR-ip-bfd-oper` `bfd/session-briefs/session-brief` | **Positive signal:** `<summary/>` in the same filter; `summary/session-state/total-count` (with `up-`, `down-`, `unknown-count`) answers 0 on a router with no BFD, where `session-briefs` alone is an empty `<data/>`. Checked on the lab NCS540 (25.2.2), which runs no BFD, so the session-brief leaves are unconfirmed |
| NTP | `Cisco-IOS-XR-ip-ntp-oper` `ntp/nodes/node/{status,associations}` | Both in one get. `status/is-ntp-enabled` is the positive signal (false is a real answer). Peers are `associations/peer-summary-info/peer-info-common` (`address`, `stratum`, `status` `ntp-ctl-pst-sel-sys-peer`, `is-sys-peer`, `delay`/`offset`/`dispersion` in ms). `reachability` is decimal (255), where `show ntp associations` prints the same register in octal (377). Checked on the lab NCS540 (25.2.2) |
| TACACS+ | `Cisco-IOS-XR-aaa-locald-oper` `aaa` + `Cisco-IOS-XR-aaa-tacacs-oper` `tacacs/servers/server` | `addr-buf`, `port`, `up`, `conn-up`, `opens`, `errors`, `aborts`, `connection-timeout`, `connection-failure`. The tree also holds `details`, `counters` (authen/author/account per server) and `interfaces`; select `<servers/><server-groups/>`. **Positive signal (unverified without servers):** `tacacs/server-groups/server-group` answers `global_default` on the lab NCS540, which has a server configured; whether a router with no TACACS+ servers answers it is unknown, so treat no group as could-not-read |

Cores run no BGP. The BGP neighbor read (`Cisco-IOS-XR-ipv4-bgp-oper`
`bgp/instances/instance/instance-active/default-vrf/neighbors`) is confirmed on the lab NCS and
the FFH JAX border (iBGP, transit, Kentik). A VRF is `instance-active/vrfs/vrf[vrf-name]/neighbors`
(checked against the 24.4.2 YANG; no box with BGP in a VRF has been tested).

## FFH borders

Local AAA only: a separate local account in `read-only-tg` on each border, kept in its own
credentials file (`iwnc --env-file .env.ffh`) so IW and FFH logins never cross. NETCONF
approved for the FFH borders on 2026-11-11.

## XE 17.6.8 on the ASR920: what NETCONF doesn't give you

- No optics: `Cisco-IOS-XE-transceiver-oper` isn't advertised. Use LibreNMS DOM sensors.
- OSPF: `ospf-oper-data` has instances and areas but no interfaces or neighbors. Configured
  costs can be read from running config instead (native `interface/*/ip/router-ospf/ospf/cost`
  and the IPv6/OSPFv3 equivalent). Neighbors come from LibreNMS.
- BGP: `bgp-state-data` has routes per VRF/AF but no neighbors.
- What works: device-hardware (version, boot time, inventory), CPU, memory, environment
  sensors, interfaces-oper, LLDP, ARP.
- On 2026-11-09 the lab ASR920 refused NETCONF on Loopback0 (it answered only on the
  default-route BDI), even with no NETCONF ACL. On 2026-11-10 it answered on Loopback0. The
  cause is unknown, so test Lo0 reachability before relying on it.
