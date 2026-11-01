# NCS540 (IOS-XR)

## Hardware and variants

- Two CPU arches. **x64** (Atom): `N540-12Z20G-SYS-D`, `N540-28Z4C-SYS-D`, `N540-ACC-SYS`.
  **aarch64**: `N540X-6Z18G-SYS-D`, `N540-6Z18G-SYS-D`, `N540X-4Z14G2Q-D`. GRUB 2.00 (F2, 2 s
  countdown), netmiko `cisco_xr`.
- **LNT-ness follows the running IMAGE, not the PID.** `N540-28Z4C-SYS-D` and `N540-ACC-SYS`
  are both x64; the first runs LiteXR (`IOS XR 25.2.2 LNT`), the second classic XR. Gate on the
  live `show version` LNT indicator. Image naming: `ncs540l-x64-*.iso` = LNT,
  `NCS540-iosxr-k9-*.tar` = classic.
- Factory `N540-ACC-SYS` ships at 25.2.2 and is modular (RP + LC nodes, separate package lists).
- `dir /harddisk:` reports **kbytes**, not bytes (**verify on gear** — XR `dir` normally prints
  bytes; if build-specific, note which release). aarch64 ships a fixed ~3.14 GB harddisk (a
  3 GB free-space floor can never pass); x64 has 60 GB+.
- `N540-PSU-FIXED-D` supplies are built in: a `0/PM1` fault can never mean "empty bay", only no
  feed or a dying section. `show environment power` per-module `OK`/`OFFLINE` is the
  discriminator. One unit that passed with allowlisted power alarms later died of a real fault.
- PSU FPD names vary by vendor (`SDG-*` Delta, `LIT-*` Lite-On; `-ACFW`/`-DCFW`).
  `show hw-module fpd` has an ATR column (`B`/`S`/`BS`) between name and status.
- Chassis clocks on shelf units can be hours off; a unit shipped ~4 h behind produced wrong
  field syslog timestamps. Check the clock at ship time.

## Upgrade paths (target 25.2.2)

| Arch / flavor | From | Path |
|---|---|---|
| x64 LNT | ≥ 7.11.21 | single `install replace` |
| x64 LNT | 7.7.2 – 7.11.x | bridge via 7.11.21 (matrix rejects 7.7.2→25.2.2 ~90 s in with `not listed as permitted`; device auto-recovers) |
| x64 LNT | < 7.7.2 | USB boot |
| aarch64 LNT | ≥ 7.9.2 | single `install replace` |
| aarch64 LNT | < 7.9.2 | USB boot (no bridge exists) |
| classic XR | 7.9.2 | `install replace` proven end to end |

- `install replace` from sub-floor versions can fail at veto with "Missing bridging RPMs"
  pointing at source-version SMUs that are separate CCO downloads.
- A startup-config inconsistency can make the first `install replace` reload and come back on
  the old version; clear it in pre-checks.
- **SIA eval-expired blocks major upgrades.** Alarm `SW Upgrade will be blocked as SIA Grace
  Period has expired` / `%LICENSE-PLAT_CLIENT-2-SIA_EVAL_EXPIRED` on an UNREGISTERED chassis.
  SMUs and RPMs still install. Only fixes are a CSSM token or offline reservation. Never roll
  the clock back, never allowlist the alarm, never register unilaterally.
- `install replace` sets the box to exactly the ISO content; optional packages must be
  re-added after any image replace (relevant to the future 26.x wave).

## Install-plane grammar

- **LNT has no `install add`.** `install ?` = `apply/attach/commit/label/package/rollback/
  source/replace`. Full upgrade: `install replace harddisk:/<iso> commit noprompt` (async,
  10–25 min including reload).
- **Classic XR**: `install add source harddisk:/ <file>` (two tokens) → `install prepare`
  (new op id) → `install activate noprompt` (async) → `install commit` (async).
- `install source <tar>` has no `commit` keyword (it parses `commit` as a package name).
- **`install apply` ≠ `install commit`.** Uncommitted apply reverts silently on reload. Verify
  `show install active summary` == `show install committed summary`.
- `show install request` traps: `Next activity: Await user input` appears while `State:` is
  still `In progress`; `State: Success` coexists with `Await user input` for staged-not-applied.
  Idle = `No install operation in progress` (post-commit) or `Current activity: Await user
  input`. Read `Least impactful apply method: install apply restart|reload` instead of assuming.
- `/install_repo` fills after staged upgrades; `install remove inactive` before re-adding.
- `show md5 file /harddisk:/<2 GB file>` can hang; skip on-device MD5 when size matches and
  the source was verified.

## Optional xr-* packages (LNT only)

- Fleet standard = **every** package in the variant's Cisco optional-RPM tar, telnet included
  (some field configs still lack SSH). x64 = 9: `xr-cdp xr-eigrp xr-k9sec xr-lictrl
  xr-pon-ctlr xr-rip xr-serg xr-telnet xr-tftp`; aarch64 = 8 (no `xr-pon-ctlr`). `xr-k9sec`
  ships in its own tar.
- Command: `install package add source http://<host>/<tar> <pkg>...` (HTTP works, SCP does
  not) → `install apply restart` → `install commit`. All nine were restart-appliable; no reload.
- Package names come from the tar's directory names (`optional-rpms/<name>/` → `xr-<name>`).
  Each has a `-pid-<hash>` companion RPM (and `xr-pon-ctlr` one without the marker); companions
  are not installable names.
- The 25.2.2 ISO itself carries 13 optional packages (bgp, ipsla, is-is, lldp, mcast, mpls-oam,
  ncs540l-mcast, ncs540l-netflow, netflow, ospf, perf-meas, perfmgmt, track). LDP and TE/RSVP
  are in the base image; there is no `xr-mpls` optional package.
- **Classic XR carries its own `ncs540-*` optional set** (k9sec, lictrl, mpls, mcast,
  mpls-te-rsvp, li, ospf, eigrp, mgbl, pon-ctlr, isis) plus CDP/RIP/TFTP/telnet in base. The
  `NCS540l-*` bundles do not apply and `install package add` is invalid syntax there.
- Feature-presence probe: `% Invalid input` = absent; `% Incomplete command`,
  `% No such configuration item(s)`, or `% CDP is not enabled` = present but unconfigured.

## FPD, reload, first boot

- CSCws23426: landing 25.2.2 with `fpd auto-upgrade enable` leaves FPDs at `RLOAD REQ`.
  `reload location all noprompt` is invalid on 25.2.2, and plain `reload location all` restarts
  only the XR VM (FPGA power stays up). Deterministic fix is a **physical AC pull at PM0**.
- Plain `reload` on a single-RP NCS540 restarts only the RP VM. `reload location all` has two
  `[confirm]` prompts and XR consumes one character each; send a single `y`, not `yes\r`.
- Factory 25.2.2 bring-up: first-boot dialog (3–4 min), set root user, then MgmtEth
  `ipv4 address dhcp` + `no shut`, `ssh server v2`, `ssh server vrf Mgmt-intf`, `cdp`,
  `fpd auto-upgrade enable`, commit (triggers RP FPD upgrades), then AC pull. RSA regenerate
  prompt order is `replace? yes` **then** bit size.
- The 25.2.2 first-boot dialog can arrive ~15 min after the install-complete marker on x64 LNT;
  aarch64 USB boot skips the dialog and ZTP applies config.

## USB boot

- aarch64 and some x64 builds deprecate `admin` mode and `hw-module ... bootmedia usb reload`;
  use `reload bootmedia usb noprompt` from XR exec. **One-shot** (consumed on the first attempt
  regardless of outcome) and requires working XR. The manual U-Boot "Boot 2. USB" menu hands
  GRUB an empty device list and halts on Secure Boot.
- Stick enumerates as `disk2:` (`show media`). Must be MBR + bootable FAT32. Verify arch by
  `blkid` label (`DSU` = x64, `AARCH64USB` = aarch64) and `EFI/BOOT/bootx64.efi` vs
  `bootaarch64.efi`, never by color. A wrong-arch stick silently falls back to eMMC.
- Chassis xHCI is stricter than a PC: a stick that reads fine elsewhere can loop
  `error -71/-110` on the chassis; swap sticks. Never hot-pull mid-install; 30–60 s of console
  silence is normal.

## Alarms and console logging

- `show alarms brief` repeats each active alarm in three sections and lists cleared History
  rows (years old). Count with section awareness and dedupe; match allowlists
  case-insensitively (`Redundancy` vs `redundancy`).
- Single-PSU bench alarms (`PM_GENERIC_FAULT`, `PM_I2C_ACCESS_ERROR`, `Power Group redundancy
  lost`) are benign only when the slot is truly unpowered and the SKU has removable PSUs.
- `logging console` is needed on for burn-in (syslog reaches the console only if enabled) and
  off for ship. `no logging console` + `commit` must be the last committed action after the
  final reload; `show running-config logging` → `% No such configuration item(s)` confirms off.
- Chassis serial for labels: `show inventory` Rack 0 SN, fall back to 0/RP0.
