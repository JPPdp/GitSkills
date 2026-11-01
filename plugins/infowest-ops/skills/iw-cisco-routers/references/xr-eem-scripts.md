# IOS-XR EEM Python scripts (syslog-triggered)

Verified 2026-12-10 on NCS 55A2, IOS-XR 24.4.2: `ffh-fl-jax-sba-ncsborder1`
(NCS-55A2-MOD-SE-S, `ncs5500-*-r2442` packages; LibreNMS `ffh`). The use case was restarting
`snmpd` automatically when it hits its memory rlimit. Other XR releases are untested: keyword
placement (e.g. the checksum only on the `event manager action`) may differ, so check
`script ?` and `event manager ?` on the box first.

## Script repo and `script add`

Either of these gets the script into the repo, `/harddisk:/mirror/script-mgmt/eem/`:

- Copy the `.py` straight into that directory.
- Or run `script add eem /harddisk:/<dir> <file>.py`. It needs the source as a `/harddisk:/`
  directory path. Plain `harddisk:` fails with `SCRIPT_ADD_ERROR`.

## Checksum: only on the action

- 24.4.2 has no `script eem <name> checksum ...` (only `auto-update`). The checksum goes in
  the action: `type script script-name <file>.py checksum sha256 <hash>`.
- `show script status` shows `Config Checksum` until the action carries the checksum, then
  `Active`. Re-set the hash after every edit to the file.

## AAA: both authorization lines

```
username eem-svc
 group root-lr
!
aaa authorization eventmanager default local
aaa authorization exec default local
```

Without the `exec` line, `XrcliHelper().xrcli_exec(...)` fails with
`%MGBL-exec-3-XR_CLI_ACC ... taskmap information not available` and the script reports an error.
This is a production AAA change: the line sets the `default` exec method list for every
session, not just EEM. Check `show running-config aaa` first:

- If an `aaa authorization exec default ...` line already exists and ends in `local` (e.g.
  `group <tacacs-group> local`), it may already cover EEM. Don't overwrite it.
- If one exists without `local`, add `local` to the end of that method list. Entering the
  bare `default local` line above replaces it and drops TACACS+ exec authorization.
- Only on a box with no `default` exec line does the line above go in as written.

## Config skeleton

```
event manager event-trigger SNMPD-RLIMIT
 type syslog pattern "Memdbg failure in process snmpd.*Rlimit exceeded"
 occurrence 1
!
event manager action RESTART-SNMPD
 username eem-svc
 type script script-name snmpd_restart.py checksum sha256 <sha256-of-file>
!
event manager policy-map SNMPD-RLIMIT-PM
 trigger event SNMPD-RLIMIT
 action RESTART-SNMPD
```

Rate-limit a restart action, so a recurring error cannot restart the process in a loop. The
skeleton above does not. Check `event manager event-trigger <name> ?` for the rate-limit or
period option this release offers rather than guessing the keyword.

## Python

```python
from cisco.script_mgmt import xrlog
from iosxr.xrcli.xrcli_helper import XrcliHelper

syslog = xrlog.getSysLogger('snmpd_restart')
res = XrcliHelper().xrcli_exec('process restart snmpd')
if res['status'] == 'success':
    syslog.info('EEM: restarted snmpd after rlimit')
else:
    syslog.error('EEM: snmpd restart failed')
```

## Testing without waiting for the real fault

The test runs the real action: on the snmpd example it restarts snmpd on a production router,
so SNMP polling misses a cycle. Run it in a quiet window.

1. Point a temporary trigger at `type syslog pattern "EEMTEST"`.
2. `logmsg severity informational EEMTEST`
3. `show event manager policy-map all`. The trigger count should go up.
4. `show processes snmpd | i "Last started"`. XR `| i` needs an alternation pattern quoted,
   e.g. `| i "Last started|PID"`.
5. Put the real pattern back and re-check `show script status` reads `Active`.
