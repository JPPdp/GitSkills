# Cisco MPLS verify (`scripts/mpls_verify.py`)

`scripts/mpls_verify.py` checks pseudowires, TE tunnels and OSPF links from data that's
already collected, so nobody has to SSH into the routers:
- **Config intent** comes from the Oxidized backups served by the `iw` LibreNMS. It's iw only by design: there is no `--instance` flag (argparse rejects it), and `LIBRENMS_DEFAULT_INSTANCE` is ignored.
- **Live state** (`--live`) comes from read-only SNMP walks of CISCO-IETF-PW-MIB and
  MPLS-TE-STD-MIB.

**Read-only, always.** The LibreNMS token belongs to an admin account, because LibreNMS
won't enable API access for a read-only user. The script hard-codes GET. When you query
LibreNMS any other way during this work, also use only `librenms.py` read subcommands or
`raw` (GET). Never run `add-device`, and never send POST/PUT/PATCH/DELETE. Configs stay in
memory; the script prints parsed fields, never config lines.

## Setup

Auto-loaded from `~/.config/infowest/.env` (exported vars win):

```bash
LIBRENMS_IW_URL=https://librenms.infowest.com
# same token librenms-api uses
LIBRENMS_IW_TOKEN=...
# only for --live; v2c read-only
CISCO_SNMP_COMMUNITY=...
```

With no `LIBRENMS_IW_*` set, the script falls back to the bare `LIBRENMS_URL` /
`LIBRENMS_TOKEN`.

`--live` shells out to net-snmp's `snmpbulkwalk`:
- macOS ships it.
- Linux: install the `snmp` / `net-snmp-utils` package.
- Windows: install Net-SNMP and put it on PATH.
- The router's `snmp_acl` must permit the workstation. One IW workstation was verified on 2026-10-19.

The community is passed on the snmpbulkwalk command line, so other local users can see it in
`ps`. That's acceptable on a single-user workstation, but not on a shared host.

## Commands

```bash
S=scripts/mpls_verify.py
python3 $S xconnect crosshollowsasr920          # sysName prefix, mgmt IP, or LibreNMS hostname
python3 $S xconnect tdc-ncs-core2 --live        # + cpwVcOperStatus on both ends
python3 $S xconnect 10.248.1.58 --peer 10.24.12.255
python3 $S te tdc-ncs-core2 --live              # headend tunnels + active path-option + recorded route
python3 $S te tabofficeasr920 --dest 10.250.10.244
python3 $S te 10.32.0.255 --tail --live            # tunnels from any core that END at this tower
python3 $S te --all --live                      # every TE headend in Oxidized, one run
python3 $S ospf tdc-ncs-core100-1               # this router's OSPF adjacencies
python3 $S ospf --all                           # every OSPF link in the fleet, each once
python3 $S ospf-path 700sasr920_1 1224sriverrdasr   # configured path and radio-free path
```

`te` and `ospf` take a device or `--all`, never both.

Add `--json` for machine output. Exit codes: `0` means every row passed, `1` means at least
one row didn't, `2` means an error. With `--live`, a row also has to be healthy to count as passed. For pseudowires, both
ends must be `up`. For tunnels, the LSP must be `up` on its primary option, and on an explicit path its hops must
match. Unknown live state (`n/a`, `no-response`) also exits `1`, which means "look," not
necessarily "broken." A source that comes back empty or 404 exits `2`, never `0` with
`(no rows)`: any of the LibreNMS tables `ospf` and `ospf-path` read, the Oxidized TE search
behind `te --all` and `--tail`, or an `--all` sweep that built no row at all. A single device
with no pseudowires or tunnels still exits `0`.

The device argument resolves as an exact LibreNMS hostname or mgmt IP first, then any
interface IP such as a Lo0, then an exact `sysName` or its short name (so `tdc-ncs-core1`
isn't ambiguous with `tdc-ncs-core100-1`), then a unique `sysName` prefix. Run `xconnect` on either end. A
core lists every pseudowire it carries; core100-1 has about 720 and takes about 45 s, mostly
fetching far-end configs.

## Reading the results

**xconnect statuses**

| Status | Meaning | Usual cause |
|---|---|---|
| `PASS` | The far end has a pseudowire to our Lo0 with the same VC | Built correctly on both ends |
| `MISSING-FAR` | The far end's config has no pseudowire to our Lo0 with this VC | Half-built, or the far end was already cleaned up and this side is the leftover |
| `ORPHAN-FAR` | The far end points at us with a VC we don't have toward it | One-sided leftover on the far end. It's often after a migration, where we now use that VC toward a different peer |
| `UNRESOLVED` | The peer IP isn't in LibreNMS's IP table | The peer isn't monitored, or it's an off-net or third-party PE |
| `NO-FAR-CONFIG` | The peer resolves, but Oxidized has no config for it | The peer isn't in Oxidized, or its backups fail |

- **Live columns.** `live_local` and `live_far` hold the cpwVcOperStatus values: `up`, `down`,
  `lowerLayerDown` and so on. `absent` means the router has no such VC row. `n/a` means the agent answered but the MIB
  returned nothing, which isn't a failure. `no-response` means snmpbulkwalk failed: the
  agent never answered (ACL, wrong community, host down) or the host didn't resolve. Treat
  that as unknown, not as up.
- **`preferred_path`** names the TE tunnel that a pw-class pins the pseudowire to.
- **ORPHAN-FAR coverage.** It only covers peers this device still has at least one pseudowire toward. For a peer with none left, use `--peer <its Lo0>`, which always fetches that peer, or run from the far side. If the peer can't be fetched, it gets an `UNRESOLVED` or `NO-FAR-CONFIG` row; it is never silently empty.

**te statuses**
- `OK`: every referenced explicit-path is defined and every strict hop is adjacent to the one before it. Adjacency is all it proves. CSPF can still reject the path for TE reasons the config check can't see: a link without TE/RSVP, short RSVP bandwidth, affinity, or a link down since OSPF discovery last ran. Only `--live` (`NOT primary`) catches those. te13 on tdc-ncs-core100-1 was such a case on 2026-10-30.
- `UNDEFINED-PATH <name>`: a path-option references an explicit-path that doesn't exist.
- `NONADJACENT-HOP <pref>:<hop>`: that option's first strict hop that isn't an OSPF neighbour of the previous router (the headend, for hop 1). CSPF rejects the option and the tunnel falls through to the next one with no alarm (see `routing-conventions.md`, MPLS). On the lowest pref, the tunnel is running on its fallback. On a higher pref, it's a dead backup.
- `UNCHECKED-HOP <pref>:<hop>`: adjacency couldn't be decided, because the previous router has no OSPF rows in LibreNMS or a hop resolves to no device. Treat it as unknown, not as a pass.
- `UNPARSED-OPTION <pref>`: a path-option form the parser doesn't know, such as `segment-routing`. That option is listed but not checked.
- `NO-CONFIG` (`te --all` and `--tail`): the headend has no Oxidized backup, so its tunnels weren't checked. Under `--tail`, that headend may or may not have a tunnel ending here.

`te --all` runs every headend that `--tail` would scan and adds a `headend` column. On
2026-10-31 it found 102 tunnels on 12 headends, 70 of them `NONADJACENT-HOP`. With `--live`,
the SNMP prerequisites are checked once before the sweep.

The `--live` column shows, for each tunnel:
- **Oper state:** the tunnel's operational status.
- **Active path-option:** `NOT primary` is added when the active option isn't the lowest-numbered one, which usually means the tunnel failed over.
- **Hop check:** `hops match` or `DIFFER`. Both the explicit path and the live route are collapsed to router names, via LibreNMS's IP table, before comparing. Raw IPs never line up: an ERO lists each next hop's ingress address, while the recorded route logs the egress side or the router ID. The explicit routers must appear in order within the live route. The check is skipped when the active path is undefined, or has no `next-address` hops (`(path undefined)`, `(no next-address hops)`).
- **`live_ok`** (`--json` only): the structured verdict that sets the exit code. It's `true` only when the tunnel is up on its primary option, and on an explicit path the hops were compared and match.
- **Multiple LSPs:** during reoptimization, a tunnel briefly has more than one LSP. The script prefers the `up` one and appends `(N LSPs)`.
- **Route source:** XR gives the `recorded` route (RRO). XE only exposes the `computed` path (CHop), plus PathInUse on the tunnel's config row, so an XE result says what was signaled, not what was recorded.

**What a PASS does not mean.** It is config intent only. Without `--live` it doesn't show the
pseudowire is up, and either side's backup can be stale. LibreNMS doesn't expose Oxidized
backup times, so the script can't flag a stale backup; a fix made by hand on the box doesn't
show until Oxidized's next backup. If a result surprises you, confirm with
`--live`, or with one `show l2vpn` on the box, before acting on it.

**ospf**

One row per adjacency: `near`, `near_if`, `far`, `far_if`, `type`, `v2`, `v3`, `state` (each
`near/far`), `status`. `ospf <device>` shows that router's side of each adjacency. `--all`
merges both routers' records into one row per link, so each fleet link shows once (about 45 s,
about 670 rows on 2026-10-31).
- **v2** is the live outbound cost from LibreNMS (`ospfIfMetricValue`), defaults included.
  **v3** comes from the Oxidized config, since SNMP doesn't carry it. When v3 runs with no
  cost set at any level, the script uses the cost OSPF derives: reference bandwidth / port
  speed, minimum 1. The reference is 100 Mb/s unless `auto-cost reference-bandwidth` is set
  under the v3 process, so on our links an unset v3 cost is effectively 1. Only one router
  overrode the reference on 2026-10-31. `default` means the port speed is unknown, so the cost
  can't be derived and isn't compared. `-` means no config, a non-Cisco end, or an IP not
  found in the config, and v3 isn't checked.
- **type** comes from the interface descriptions: a bracketed mgmt IP that belongs to a radio
  in LibreNMS, then carrier words (lumen, level3, tds), then radio words (siklu, saf, af24,
  airfiber, cnwave, ghz and similar), then `fiber` or a port of 10G or more. Keyword typing is
  the weakest part. A carrier "wave" isn't treated as a radio.

Statuses (comma-joined; anything but `OK` exits 1):
- `ADJ-<state>`: either router sees the other in a state other than `full`, for example `init`.
- `V2-V3-MISMATCH`: on one end, the v3 cost (configured or derived) differs from the v2 cost.
  The common case is a v2 cost set on purpose (1000 on a radio) with v3 left unset, which derives
  1. IPv6 then prefers the link IPv4 avoids.
- `NO-V3`: an end's interface runs OSPFv2 with no OSPFv3. The convention is both.
- `PORT-LOOPBACK`: an end's interface carries a `loopback` command (XR `loopback
  external|internal`; XE `loopback mac|line` or a bare `loopback`, **verify on gear**), usually
  left over from circuit turn-up. A loop on a physical port also flags the IPs it carries
  elsewhere: its `.N` sub-interfaces, its Bundle-Ether/Port-channel, and the BDI of each
  bridge-domain its service instances join (the ASR920 BDI + EVC case). XR BVIs aren't followed.
  OSPF can stay `full` while IPv6 neighbor discovery fails; see routing-conventions.md.
- `ASYMMETRIC`: the two ends' v2 costs differ. Cost is per direction, so traffic takes
  different paths each way.
- `RADIO-LOW-COST`: a radio link with a v2 cost below 1000 (the convention is 1000 and up).
  This is noisy by design: deliberately preferred radios, such as Siklus at 250, show up too.
- `UNPAIRED` / `AMBIGUOUS-PAIR`: LibreNMS names only the far end of an adjacency, so the near
  interface is matched by its true subnet mask or by the far router's reciprocal row. With
  neither, or with the two disagreeing, the row says so instead of guessing, and the cost
  checks are skipped. About 75 of 1,198 adjacency records on 2026-10-31.

**ospf-path**

Dijkstra over the fleet's `full`, paired adjacencies. Each step costs the sending router's own
v2 cost, so an asymmetric link is priced correctly in each direction. It prints two
`scenario`s: `configured`, and `no-radio` with radio links removed. Each has one row per hop:
`router`, `out_if`, `cost`, `type`, running `total`. `ECMP` means equal-cost alternatives
exist and only one is shown. `NO-PATH` means none was found. It exits 0 when the configured
path exists, even if no radio-free path does.

It shows OSPF intent only. TE tunnels can carry traffic elsewhere, which is what happened in
the Siklu case, so check `te` on the headends before concluding. Unpaired adjacencies are left
out, and the count goes to stderr.

**What OSPF results don't prove.** Neighbour rows come from LibreNMS discovery and can be hours
old. v3 comes from the last Oxidized backup. A link LibreNMS doesn't see isn't in the graph.

## Scope

- **Pseudowires:** LDP-signaled only (FEC 128). Grammar covered, verified against the 2026-10-19 fleet:
  - XE: `xconnect` on an interface or service instance, `l2 vfi … manual`, `l2vpn xconnect context` members.
  - XR: `l2vpn xconnect group/p2p`, and bridge-domain `vfi` neighbors.
- **Not in the IW fleet, so not parsed:** EVPN, BGP-AD VPLS, `backup peer` and auto-tunnels. If those appear, the parser silently misses them.
- **TE:** headend tunnels only, both `interface tunnel-te` (XR) and `interface TunnelN` with `tunnel mode mpls traffic-eng` (XE). Explicit paths by `name` or `identifier`. Headends are mostly on the cores, and towers are usually tail ends, so plain `te <tower>` usually shows 0 tunnels. To find which cores tunnel to a tower, use `te <tower> --tail`. It scans every Oxidized node with a TE tunnel (about a dozen), and collapses nodes that Oxidized lists twice, once by mgmt IP and once by Lo0. It adds a `headend` column.

Grammar samples, MIB indexes and the reasoning behind the statuses are in
`references/mpls-verify-data-sources.md`. Read it before changing the parser.
