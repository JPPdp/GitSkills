# IOS classic: ASR901 and Catalyst 2960-X / 2960-XR

## ASR901 (IOS 15.x) — resale wipe

- `write erase` + reload is **not** a clean wipe. Survivors: `nvram:private-config` (type-6
  master key, RSA keys), `nvram:vlan.dat`, `nvram:ifIndex-table`, flash `*.cfg/*.bak`,
  `archive-*`, `crashinfo_*`, the `crashinfo:` partition, and deleted-but-recoverable sectors.
  Reclaim with `squeeze flash:`; reset the boot var and `config-register 0x2102`. Keep the
  license archive. This is commercial-resale clean, not NIST 800-88 purge.
- `squeeze flash:` on a full flash ran ~32 min; on already-reclaimed flash 4–5 min. Wait on
  console idle, not a fixed timeout.
- IOS 15.4 on ASR901 has neither `show boot` nor `show bootvar`; the config-register is in
  `show version`.
- Different enable secret from the login password: `% Access denied` at `enable` is the
  signature; keep a separate enable password in the env.
- Unknown creds: send a true serial BREAK within ~60 s of power-on → ROMMON → `confreg 0x2142`
  → `reset` → wipe → restore `0x2102`. Some USB-FTDI cables drop BREAK; a Cisco blue rollover
  is more reliable.
- `terminal length 0` after every reload or `--More--` eats the first character of the next
  command.
- **Before condemning a chassis:** a periodic ~10-minute reboot that stops on the other PSU,
  with `Last reload reason: power-on` and no crashinfo files, is a PSU/feed fault, not
  software. Read the reload reason before wiping (the wipe deletes crashinfo).

## Catalyst 2960-X / 2960-XR

- **2960-XR is classic IOS 15.2(7)E**, not IOS-XR, despite the name.
- FlexStack: a bare `.bin` copy updates only the local switch. Use the `.tar` with
  `archive download-sw /overwrite /reload`; run `show switch` first.
- `show boot` is the authority for the boot path; the `boot-start-marker` block in
  running-config can stay empty on this train. `boot system` appends, so `no boot system`
  first. The old tar-extracted directory is the rollback: Ctrl+Break to `switch:` then
  `boot flash:<dir>/<image>.bin`.
- **`crypto key generate rsa` is refused while the clock is unset** (1934 date) and the error
  does not say so. Order: `clock set` → hostname + `ip domain-name` →
  `crypto key generate rsa modulus 2048` → `write memory`. The key is named
  `<hostname>.<domain>`, so renaming the host or domain orphans it and SSH silently stops.
- Pre-swap checks for a 1:1 replacement: `show vtp status` first (a server-mode switch with a
  higher revision rewrites VLANs domain-wide), STP priority, NTP ACLs 96/98 + `ntp source`
  SVI, mgmt SVI + gateway, and anything upstream keyed on the base MAC (snooping, 802.1X).
- The RPS/PSU amber LED follows the module when swapped between chassis; `show env power`
  distinguishes `no input power` from `faulty`.

## Not Cisco, but on the same bench

Cambium cnMatrix has a Cisco-style CLI; factory reset is `boot default` (not
`erase startup-config`, which leaves the hostname), then set the admin password,
`copy running-config startup-config`, reload.
