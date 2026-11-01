# AXOS sandbox (lab)

A Calix AXOS Sandbox VM for trying commands and config without touching production.

| | |
|---|---|
| Image | AXOS Sandbox R26.3.0 OVA (Calix evaluation EULA: internal use, Calix confidential) |
| Location | Lab VM — ask NetOps for the sandbox host |
| Personality | E7-2 with an XG402 in 1/1 (4 × XGS-PON `xp1-4`, 4 × 10G `x1-4`, 4 × 100G `q1-4`) |
| Access | AXOS CLI on 22, NETCONF on 830, SNMP on 161 (NAT'd to the virtual E7), serial console from the host shell. Ask NetOps for credentials |
| Rollback | Proxmox snapshot `pre-exploration` (`qm rollback 122 pre-exploration`) is the clean baseline. Unsaved config also reverts on a reboot of the virtual E7 |

## What it can't do

| Limit | Effect |
|---|---|
| No data plane on E7 modules | All traffic counters stay zero |
| No ranged ONTs out of the box | Per-ONT status, optics, counters, PON top-users, `rx-power-history` are empty. Field names and paths are real; values aren't |
| ONT simulator RPCs (`ont-simulation-*`) | Present in YANG but `access-denied` for `sysadmin`. Use `ontsim` on the sandbox host instead (below) |
| PON optic `module-status absent` | PON oper-state stays down until `ontsim simgts forcesfp` (below); `module-status` still reads `absent` after |
| `show post`, unfiltered NETCONF `<get>` | Fail with a `DCLI ... post` error; sandbox-only |
| Ports 80/443 closed | No web UI or RESTCONF |

The host shell is a vendor-locked lshell; drive the E7 itself (CLI, NETCONF, SNMP), not the host,
except for `ontsim`.

## Simulated ONTs (`ontsim`)

From the Calix app note "Using the AXOS Sandbox". Run one-shot at the host shell
(`sysadmin@vX...:~$`), not in `ontsim`'s interactive mode. **It prints nothing on success or
failure**; verify on the E7 with `show discovered-onts`.

| Step | Command |
|---|---|
| Light the PON (port is zero-based: `xp1` = 0) | `ontsim simgts forcesfp 0 is`, then `interface pon 1/1/xp1` / `no shutdown` on the E7 |
| Boot one ONT (gone on reboot) | `ontsim simgts -- boot -type GP1100X -force 0 0 CXNKFF001100` (`<port> <ont-index> <full 12-char FSAN>`) |
| Boot one that survives reboot | `ontsim simgts -- persist -type GP1100X -force 0 0 CXNKFF001100`, then `ontsim simgts -- persist save myOntSim`; appears after the next boot |
| Bulk | `ontsim simgts -- persist -forcepon <hexmap> -ponmap <hexmap> -onustart 0 -onuend 3 -sntmpl ...` |
| Other card | `ontsim -s 1/2 simgts ...` |
| Erase persisted ONTs | `dcli ponmgrd -- simgts persist erase myOntSim`, then reboot |

- `-type` takes any built-in `ont-profile` name (`GP1100X`, `GS2128XG`, `GS5229XG`, ...).
- **Re-using an `<ont-index>` changes the serial but keeps the old model.** Use a fresh index for
  each model.
- Provision with the hex part only: `serial-number FF001100`, `vendor-id CXNK`.
- Simulated ONTs range, report optics and counters, carry services, and raise real
  arrival/departure/`ont-missing` events (`perform ont reboot ont-id <id>` exercises them). There
  is still no data plane, so traffic counters stay zero.
- An idle CLI console session times out (1800 s) and drops to `login:`; a script that keeps typing
  into it sends commands as usernames. Prefer SSH exec for scripted work.

## Default accounts

The image ships `sysadmin`, `networkadmin`, `calixsupport`, `support`, and `monitor` with Calix
default passwords. `show aaa local-users-with-default-passwords` lists any still on defaults; run
it on production OLTs too.

## Good habits

- Snapshot before a big experiment; roll back rather than unpicking config by hand.
- Note what you changed and whether it was saved to startup.
- Keep anything learned about production behavior out of the sandbox notes unless it was
  verified on production.
