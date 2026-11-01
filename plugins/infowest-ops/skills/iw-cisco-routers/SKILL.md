---
name: iw-cisco-routers
description: >-
  InfoWest Cisco field knowledge: ASR920 IOS-XE (bench, ROMMON, ZTP), ASR901 / Catalyst 2960,
  NCS540 IOS-XR (LNT, install replace, FPD), XR console and EEM scripts, routing conventions
  (AS 11071, OSPF, route reflectors, send-label/6PE, BVI), NETCONF/YANG. Use whenever the user mentions ASR920,
  NCS540, ASR9k, IOS-XE/XR, ROMMON, LNT, install replace, tower router replacement, or wants a
  Cisco config, upgrade plan, cutover runbook or script. Also to check, without SSH, xconnects /
  pseudowires (pw-id, VC ID), which path a tunnel-te takes, OSPF costs and
  adjacencies, or the OSPF path between routers. NOT for Cambium (cnmaestro-api), Calix
  (calix-smx-api), LibreNMS metrics (librenms-api), or NetBox.
---

# InfoWest Cisco routers

Field-proven facts, quirks, and house conventions for the Cisco gear InfoWest runs: ASR920
towers and customer edges (IOS-XE), NCS540 cores and tower replacements (IOS-XR, mostly LNT),
ASR9k BNGs, IOS 7301 route reflectors, and legacy ASR901 / Catalyst 2960 switches.
InfoWest's six border routers (`*-ncs-border*`) are NCS-57B1-5DSE-SYS (NCS 5700 fixed, Jericho2
with eTCAM) on XR 25.x (LibreNMS `iw`, 2026-11-13). Fiber Fast
Homes' border routers are five NCS-55A2 (`*-ncsborder1`, IOS-XR 24.4.2 / 25.4.2, LibreNMS
`ffh`); they run newer XR than InfoWest's cores, so check facts per release. Everything
here was confirmed on a live chassis or read from a production config unless marked otherwise.
`scripts/mpls_verify.py` checks pseudowires, TE tunnels and OSPF links read-only, without SSH.

## How to work

1. **Never assume the hardware.** Read `show inventory`, `show version`, and (XR) the LNT
   indicator before advising. LibreNMS `devices` shows the PID and XR release without SSH.
   PSU modularity, CPU arch, install grammar, and license behavior all hang off the exact PID
   and image. Giving modular-PSU advice on a fixed-PSU chassis has already cost an operator a dozen wasted power cycles. For "is this pseudowire / tunnel
   built" or "why is traffic on that link" questions, run `scripts/mpls_verify.py` before
   asking for SSH output. For "what is configured" questions (a BGP neighbor's policies, an
   RPL, an interface), read the Oxidized backup with librenms-api's
   `librenms.py config <device> --section ... --grep ...`, which masks credentials.
2. **Bench vs production.** Bench work follows the four-phase discovery → plan → implement →
   verify loop with complete, unabridged config blocks. Production changes need scope and blast
   radius stated first; the network engineers approve, Claude drafts. Runbooks and ask-lists are
   the deliverable, not unilateral changes.
3. **Gate on positive signals.** An empty parse result means "could not read", never "nothing
   there". Verify every image with `verify /md5`, keep the old image for rollback, and confirm
   `active == committed` on XR before calling anything done.
4. **Pair v4 and v6.** InfoWest runs OSPFv2 and OSPFv3 on every routed link with identical
   costs. Any tooling or change that touches one without the other is a defect.
5. **Sanitize before saving.** XR `md5 encrypted` and IOS type-7 keys are reversible. Strip
   OSPF/LDP/RADIUS/TACACS keys, usernames, and `nas-identifier account=` values (Sonar account
   numbers are CPNI) before a config lands in any repo or skill.

## Where to look

| Topic | File |
|---|---|
| ASR920 IOS-XE: version policy, ROMMON pairing, autoinstall, 17.6.8 first-boot, bootstrap, console | `references/asr920-ios-xe.md` |
| ASR901 wipe residue, Catalyst 2960-X/XR images, crypto-key/clock, swap checklist | `references/ios-classic.md` |
| NCS540 IOS-XR: variants, LNT vs classic, upgrade paths, install grammar, packages, FPD, USB boot, licensing | `references/ncs540-ios-xr.md` |
| XR EEM Python scripts on a syslog trigger: script repo, checksum on the action, the extra `aaa authorization exec` line, testing with `logmsg` | `references/xr-eem-scripts.md` |
| XR console, pyserial, netmiko, ZTP/pyztp2 behavior, GRUB break-in | `references/xr-console-automation.md` |
| InfoWest routing/config conventions: identity, OSPF, MPLS, BGP/6PE, BVI, DHCP, BNG business customers (finding a customer IP's BNG), cutover method | `references/routing-conventions.md` |
| `mpls_verify.py`: setup, commands, xconnect/te/ospf statuses, `--live` columns, scope | `references/mpls-verify.md` |
| `mpls_verify.py` internals: LibreNMS/Oxidized endpoints, OSPF data model, grammar samples, MIB indexes | `references/mpls-verify-data-sources.md` |
| NETCONF: enabling it safely, host-key and classic-XR (ASR9k BNG) failures, read-only accounts, verified XR YANG paths by release, the empty-reply trap, XE 17.6.8 gaps | `references/netconf.md` |

## Verifying pseudowires, TE tunnels and OSPF (no SSH)

`scripts/mpls_verify.py` compares both ends' configs from the Oxidized backups served by the
`iw` LibreNMS; `--live` adds SNMP pseudowire state and the TE route actually in use. The
`ospf` commands read LibreNMS's OSPF tables (live v2 costs, adjacencies) plus v3 costs from
the configs.

**Read-only, always.** The LibreNMS token belongs to an admin account, because LibreNMS
won't enable API access for a read-only user. The script hard-codes GET. When you query
LibreNMS any other way during this work, also use only `librenms.py` read subcommands or
`raw` (GET). Never run `add-device`, and never send POST/PUT/PATCH/DELETE. Configs stay in
memory; the script prints parsed fields, never config lines.

```bash
S=scripts/mpls_verify.py
python3 $S xconnect crosshollowsasr920          # sysName prefix, mgmt IP, or LibreNMS hostname
python3 $S xconnect tdc-ncs-core2 --live        # + cpwVcOperStatus on both ends
python3 $S xconnect 10.248.1.58 --peer 10.24.12.255
python3 $S te tdc-ncs-core2 --live              # headend tunnels + active path-option + recorded route
python3 $S te tabofficeasr920 --dest 10.250.10.244
python3 $S te 10.32.0.255 --tail --live         # tunnels from any core that END at this tower
python3 $S te --all                             # every TE headend in one run (~12 headends)
python3 $S ospf tdc-ncs-core100-1               # each adjacency: both ends' v2/v3 cost, state, link type
python3 $S ospf --all                           # whole fleet, each link once (~45 s)
python3 $S ospf-path 700sasr920_1 1224sriverrdasr   # OSPF path as configured, and with radios removed
```

Exit `0` = every row passed, `1` = at least one didn't (including unknown live state), `2` =
error, including a LibreNMS table or Oxidized search that came back empty or 404 (could not
read, not "nothing there"). `ospf-path` exits `0` when a configured path exists. Needs
`LIBRENMS_IW_URL` / `LIBRENMS_IW_TOKEN`, plus `CISCO_SNMP_COMMUNITY` and `snmpbulkwalk` for
`--live`. Read `references/mpls-verify.md` for the status meanings and what a PASS does not
prove before reporting results.

## The facts that bite most often

- **TE explicit paths fail silently.** A strict hop not adjacent to the previous hop makes
  the tunnel fall back (usually to `dynamic`) with no alarm; most fleet tunnels have such an
  option. Traffic on a radio despite fiber-favoring OSPF costs: check TE first, with
  `mpls_verify.py te` (`NONADJACENT-HOP`; `--live` shows `NOT primary`).
- **XR console line terminator is `\r` only.** `\r\n` is two Enters and login fails with an
  empty password. XR console is 115200 baud on FTDI `/dev/ttyUSB*`; XE console is 9600 on
  `/dev/ttyACM*`. Both re-enumerate; `ls /dev/tty{USB,ACM}*` first.
- **ASR920 ceiling is 17.6.8.** 17.6.9+ turns on Smart Licensing for the 10G ports.
- **ASR920 ROMMON version is not in `show version`.** Read `show rom-monitor R0` (PRIMARY
  section). 16.9.x pairs with 15.6(31r), 17.6.x with 15.6(48r); a mismatched network boot can
  loop the box forever.
- **LNT-ness follows the image, not the PID.** `N540-28Z4C-SYS-D` and `N540-ACC-SYS` are both
  x64; the first runs LiteXR, the second classic XR. LNT has no `install add`, only
  `install replace ... commit noprompt`.
- **`install apply` is not `install commit`.** An uncommitted apply silently reverts on reload.
  Check `show install active summary` against `show install committed summary`.
- **`dir /harddisk:` on NCS540 was seen reporting kbytes** (unconfirmed, XR normally prints
  bytes; see `ncs540-ios-xr.md`). aarch64 units have a fixed ~3 GB harddisk.
- **USB stick is `disk2:`, `reload bootmedia usb` is one-shot and needs working XR.** Verify
  the stick arch by its `EFI/BOOT/boot*.efi`, never by color.
- **`send-label` on the ASR920 RR sessions is BGP labeled-unicast / 6PE.** On XR that is a
  separate `labeled-unicast` address family plus `allocate-label all`. A plain-unicast port
  comes up Established and forwards nothing.
- **A leftover `loopback external` kills IPv6 ND while OSPFv3 stays FULL.** Carrier turn-up
  loopbacks survive in configs. IPv4, LDP and 6PE work, and only OSPFv3-routed native IPv6
  blackholes (ND `INCMP`/`GLEAN`). `mpls_verify.py ospf` flags `PORT-LOOPBACK`; details in
  `routing-conventions.md`.
- **XR bridges only the sub-interfaces you list.** A ring VLAN's bridge-domain needs both ring
  ports, `rewrite ingress tag pop 1 symmetric`, and the BVI under `router ospf`.
- **Never enable NETCONF with XR MPP.** `control-plane management-plane ... allow NETCONF`
  restarted SSH and left ports 22 and 830 refused. Use `ssh server netconf vrf ... access-list`.
- **An empty XR NETCONF reply proves nothing.** A wrong subtree path returns empty `<data/>`,
  not an error. Build filters from the box's `get-schema` and prove each read against a count.
- **An IW banner MOTD on a bench console means IW production config is present.** All purchased
  gear arrives wiped, so IW prod creds work and the box may be a staged core. Confirm it is
  released before wiping.
