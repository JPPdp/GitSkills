# XR console and automation quirks

## Serial console

- **Line terminator is `\r` only.** `\r\n` is two Enter keystrokes: login submits an empty
  password and fails. Applies to pyserial writers and pasted configs.
- **115200 baud on FTDI `/dev/ttyUSB*`** (XE is 9600 on `/dev/ttyACM*`). Devices re-enumerate;
  prefer `/dev/serial/by-id/` or `by-path/` over `ttyUSBn`, which flips on re-plug.
- Never run two readers on one console port; they steal each other's bytes and corrupt runs.
- Zero console bytes after power-cycle with a stable FTDI means the chassis is not booting or
  the router-end cable is unseated, not a host problem. A booting NCS540 emits U-Boot/GRUB text
  within ~60 s.
- `cmd ?\r` prints help **and** re-submits the partial command (on `reload` that opens a real
  reload prompt). Send `?` without CR, then Ctrl-C.
- `[confirm]` prompts read one character; buffered extras (`es\r`) answer the next prompt and
  default it to cancel.
- Hidden prompts after `commit`: concurrency-check `[no]:` and uncommitted-changes `[cancel]:`.
- XR does not run exec commands from config mode without `do`. Nothing typed in config mode is
  live until `commit`.
- `commit replace` over SSH removes `ssh server` and drops the session instantly; do it from
  console.
- `crypto key generate rsa noprompt`: 25.2.2 treats `noprompt` as a flag, 7.9.2 LNT treats it
  as the key **name** and still prompts for modulus, jamming a scripted session. Safe form:
  bare `crypto key generate rsa`, then an empty CR.
- Ops user `secret 0` is auto-hashed to `secret 10` (SHA-512).

## netmiko / SSH

- Long-lived netmiko SSH to XR hangs after several commands; open a fresh session per
  install-plane command.
- netmiko 4.2.0 vs XR 25.2.2 (OpenSSH 8.0 FIPS): pass `disable_sha2_fix=False`, drop
  `global_delay_factor` / `fast_cli=False`, or you get `Error reading SSH protocol banner`.
- **Bare TCP/22 probes trigger XR anti-abuse** and block SSH from that source for ~60 s. Probe
  with a real authenticated connect.
- `show install active|committed summary` starts printing >2 s late; `send_command_timing(
  last_read=2)` returns empty and shifts the output under the next command. Use prompt-based
  `send_command(read_timeout=30..60)` for show batches. netmiko inventory parser key is
  `chassis_pid`.

## ZTP (pyztp2)

- DHCP user-class spelling varies: XR 7.2.2 sends `exr-config`, 25.2.2 sends `xr-config`.
  Scope both. Option 67 must be a full URL; pyztp2 (7.8.1 and 25.2.2) fetches over **HTTP with
  curl**, never TFTP. Sequence: HEAD then GET within the same second.
- Content lands at `/disk0:/ztp/customer/config.candidate`. Magic bytes: `!! IOS XR` = config,
  `#!` = script. Non-zero exit → rollback and retry every ~6–10 min. `ztp terminate` from inside
  the script rolls back everything applied; **exit 0 is the success signal**.
- On success pyztp2 persists the leased mgmt address as **static**; put MgmtEth back to
  `ipv4 address dhcp` before ship. pyztp2 owns `ipv4-ma` on MgmtEth during ZTP; do not
  configure it in the script.
- A configured `username` aborts ZTP at boot (`ZTP will abort as username is configured`). To
  kick a configured unit: console `configure` → `commit replace` → `yes` → `end` →
  `ztp initiate noprompt`. On LNT x64 with empty startup, ZTP fires at boot with no root-system
  dialog.
- On-box `logger` markers from a ZTP script do not reach the console; the HTTP server's access
  log is the reliable progress signal, and an authenticated SSH connect is completion.
- Logs: `/var/log/ztp.log`, `/var/log/ztp_user_script.log`. `xrapply_string` is a bash
  function in `/pkg/bin/ztp_helper.sh`, not a binary.
- Any file in `/etc/dnsmasq.d/` is loaded, including a "backup" copy. Truncate the leases file
  and restart dnsmasq between bench device swaps.

## GRUB break-in (lost credentials)

F2 at the 2 s countdown → `e` → append ` single` to the linux line → Ctrl+X. Secure Boot blocks
`c` command mode. From single-user Linux delete the startup cfg under `/harddisk/` and reboot.
This is a config wipe only; image, packages, and licenses stay intact. Designed and reviewed;
not yet bench-run at InfoWest.
