# ASR920 (IOS-XE)

Tower and customer-edge platform. Verified SKUs: 12CZ-A / 12CZ-D (Gi0/0/0-11 combo pairs,
Te0/0/12-13 uplinks; same layout, AC vs DC), 4SZ-A / 4SZ-D (Gi0/0/0-1 combo, Te0/0/2-5).
1G SFPs work in the 10G SFP+ slots. Always read the live port layout; an AC/DC suffix does not
guarantee identical ports across other SKUs.

## Version and license policy

- **Ceiling 17.6.8.** 17.6.9+ activates Smart Licensing on the 10G ports.
- Ship state: 17.6.8, ROMMON 15.6(48r), `config-register 0x2102`,
  `license boot level advancedmetroipaccess`, `no license smart enable`. A box at 0x2101 or
  `metroipaccess` is a defect to fix, not a variant.
- Licensing gates features: VRF-aware protocols and Y.1731/CFM need `advancedmetroipaccess`.
  A "missing" command usually means a missing license level, and an upgrade can reset the
  active level. Watch `show license` for eval-expiry on bench units.
- `Communications Failure With Cisco Licensing Cloud` on an isolated bench is cosmetic.

## ROMMON

- **Not in `show version`** (that prints only `ROM: IOS-XE ROMMON`). Use `show rom-monitor R0`
  (bare `show rom-monitor` is `% Incomplete command`) or the `show platform` Firmware column.
  A `^ROM:\s+(\S+)` regex captures the literal `IOS-XE` and makes gates fail open.
- 17.6.x prints PRIMARY and SECONDARY sections; parse PRIMARY. SECONDARY lags one reload.
- **Image ↔ ROMMON pairing:** 16.9.x bundles 15.6(31r), 17.6.x bundles 15.6(48r). Booting an
  image whose bundled ROMMON is newer than the box triggers an auto-upgrade before IOS; if that
  apply fails (`invalid package type 1000` → `Maximum upgrade attempts exceeded`) the box loops
  forever. Rescue by TFTP-booting an image whose ROMMON matches the box.
- Upgrade ROMMON deliberately from healthy IOS with `upgrade rom-monitor` (burns the inactive
  bank) and activate with a **physical power pull** (AC cord, or DC feed on `-D` SKUs). A soft
  reload does not persist it.
- ROMMON env vars can reset to defaults across failed boots. `set` to verify and `sync` before
  every `boot`; set `TFTP_FILE` explicitly (stale values kill `boot tftp:` at Stage2).
- Reliable recovery anchor: TFTP-boot to IOS → `copy tftp: bootflash:` → `verify /md5` →
  `boot system` → reload. Never delete the old image before the new one verifies.
- Long silence after "Stage2 Bootldr" can be IOS fsck'ing a dirty bootflash (4–5 min).

## First boot on 17.6.8 (bench-critical)

- **Self-reload ~2 min after SSH comes up** (`Last reload reason: BootRomUpgrade`), even when
  ROMMON was already current. The built-in USB console drops off the bus during it, so pyserial
  gets `OSError [Errno 5]` mid-write and TCP/22 disappears and returns. Wait for stable uptime
  and `show platform` IM `0/0 ok` before pushing config; reopen the console via
  `/dev/serial/by-path/`.
- `sdm prefer default` prompts `Save config and Reload? [yes/no]` even when already default.
  Answer **no**; yes schedules a 2-minute reload and swallows the rest of a pasted baseline.
- Gi0 lands in `vrf forwarding Mgmt-intf` after wipe/autoinstall: bare `ping` fails, use
  `ping vrf Mgmt-intf` without `source`; `copy tftp:` works via
  `ip tftp source-interface GigabitEthernet0`.

## Autoinstall / ZTP AI on a wiped box

- After `terminate autoinstall? yes` the ZTP AI process keeps running 5–6 min on Gi0. It replaces
  the static Gi0 address with its own DHCP lease, then exits with
  `%SYS-3-HARIKARI: Process ZTP AI Start top-level routine exited` and leaves Gi0 unassigned
  in running-config (startup keeps it). Any in-flight SCP dies. Wait for the exit and re-verify
  the mgmt address before transferring images.
- A saved startup-config suppresses PnP/autoinstall entirely (`%PNP-6-PNP_DISCOVERY_STOPPED`).

## Bootstrap and console

- On one 16.9.x box, `crypto key generate rsa` was config-mode only, rejected inline
  `modulus`, and offered a 512-bit default, too small for SSHv2. That isn't documented 16.9
  behaviour (inline `modulus 2048` is normally accepted and the default is 1024/2048), so it
  may be build-specific: **verify on gear** and record the build. The interactive sequence
  works either way: `conf t` → `crypto key generate rsa` → answer `2048` → `end`.
- **Weak RSA key.** A key under 2048 bits logs `CRYPTO_ENGINE-4-CSDL_COMPLIANCE_RSA_WEAK_KEYS`
  ("RSA keypair <label> is in violation of Cisco security compliance guidelines") about once
  a day, and later IOS-XE releases reject it. 24 ASR920s on 17.6.x logged it in the week to
  2026-12-02 (iw-network-logs: `traps.py syslog --all --min-severity warning --days 7`). The message
  names the key label; `show crypto key mypubkey rsa` shows it and its size, and
  `ip ssh rsa keypair-name` in the config, if set, says which key SSH uses. Regenerate under
  the same label in config mode: `crypto key generate rsa modulus 4096 label <label>`, or the
  interactive sequence above if the build rejects inline `modulus` (2048
  also clears the warning; the 2026-12-02 regeneration used 4096, which takes noticeably
  longer to generate on the ASR920 CPU). Open SSH sessions may drop. Afterwards check that
  Oxidized still backs the router up: its hourly `ciscoConfigManEvent` trap should keep
  coming (iw-network-logs `traps.py host <ip> --hours 3`); a stored host key that no longer matches
  stops the backup.
- The IW baseline template ends with `end`; anything sent after it lands at exec. Re-enter
  config for `no username cisco` and verify the bootstrap user is gone before ship-ready.
- Device clock on a wiped box is ~80 min off; do not correlate device syslog to external logs
  by wall clock (one reload can look like two).
- Console adapter is Cisco cdc_acm (`/dev/ttyACM*`, 9600 baud). It re-enumerates on
  power-cycle; reopen by-path. Console reads at 9600 overflow past ~4 KB unless continuously
  drained, so a big `show run` silently truncates.
- Sending `\r\n` on an XE console is also a double Enter (it broke banner pastes).
- SCP of a ~475 MB image ends with `Socket is closed` from the device even on success; check
  the file landed rather than trusting the exception.
- `ip tftp blocksize 8192` before any in-IOS `copy tftp:` (~16x faster than the 512 default).
- Console AAA on production-configured ASR920/901s rejects bench creds. The cause is
  unconfirmed: the 2026-11-08 survey found no TACACS+ on ASR920s (some use `local group
  radius`); see `routing-conventions.md`. SSH with ops creds still works.
- MGMT port sits next to the ToD jack; a cable in ToD looks like "no carrier".

## Config and protocol quirks

- 1G vs 10G ports may need different models (BDI vs plain L3) on the same box.
- Two local L3 interfaces cannot share a subnet regardless of mask; workaround is one in a VRF.
- Default CoPP on a fresh device can drop OSPF DBDs and block adjacency formation.
- `show ip ospf neighbor vrf` is broken on 17.6.x; use `show ip ospf <pid> neighbor`.
- Tcl: `exec` may not change config (use `ios_config`); pasting into `tclsh` corrupts; prefer
  `copy terminal: bootflash:file.tcl`.
- Ansible `ios_config` with `interface X` inside a looped `lines:` wedges the device in
  `config-if`; build the full command list and send it in one call.

## What "ready" means (bench test suite)

Version at target, ROMMON at pair, config-register 0x2102, license level correct, bootstrap
user gone, ops user + pubkeys present, interfaces match the SKU, OSPFv2+v3 and forwarding tests
pass, and a timestamped report is written. Console AAA on a prod-configured unit will reject
bench creds; that is expected, not a failure.

## NETCONF

On 17.6.8 NETCONF gives no optics, OSPF neighbors/interfaces or BGP neighbors, needs priv 15,
and a priv-15 NETCONF user can write. See `netconf.md`.
