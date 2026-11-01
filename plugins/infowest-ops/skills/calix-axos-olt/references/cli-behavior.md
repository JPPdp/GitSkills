# AXOS CLI behavior

ConfD/Tail-f based, Cisco-flavored. Reached over SSH (port 22) or the serial console. Prompt is
`<hostname>#` in exec mode and `<hostname>(config)#` in config mode. Verified on R26.3.

## Behavior

| Item | Detail |
|---|---|
| Help | `?` anywhere lists completions. `show X ?` lists sub-paths; at a leaf it shows the value type and range |
| Paging | On by default (`screen-length 24`). Per session: `paginate false`. Per command: `\| nomore`. SSH exec (no PTY) doesn't page |
| Idle timeout | 1800 s default. `idle-timeout 0` for the session |
| Config apply | Immediate on Enter. `commit` is an unknown command |
| Atomicity | A multi-leaf line can partially apply, then error. Check state after any error |
| Saving | `copy running-config startup-config`. Until then a reboot reverts, and alarm `running-config-unsaved` is active |
| Leaf prompting | On (`leaf-prompting true`). A missing mandatory leaf makes the CLI prompt and wait. Supply every key in scripts |
| Navigation | `configure` enters config; `end` or Ctrl-Z leaves; `top` returns to the config root; `do <cmd>` runs an exec command from config |
| `clear` | Real command family (counters, logs, sessions, PM). Not a screen clear |
| Exit | `exit`, `quit`, or `logout` |

## Output formats (pipe modifiers)

`| ?` offers: `append, begin, count, csv, de-select, display, exclude, icount, include, linnum,
more, nomore, notab, save, select, sort-by, tab, until`.

`| display ?` offers: `curly-braces, json, keypath, local-time, restconf, universal-time, xml,
xpath` (plus `prefixes` on running-config).

| Format | Example | Use |
|---|---|---|
| JSON | `show running-config ont \| display json` | Parse directly in n8n/Python; valid JSON over SSH exec |
| XML | `show ont 1 \| display xml` | Same tree NETCONF returns |
| xpath / keypath | `show ont-summary pon 1/1/xp1 \| display xpath` | Find the NETCONF path for any CLI output |
| CSV | `show card \| csv`, `show ont-summary pon 1/1/xp1 \| csv` | Table output as flat rows |
| Filters | `\| include`, `\| exclude`, `\| count`, `\| select`, `\| sort-by` | Trim on the OLT before it crosses the wire |

## SSH exec (non-interactive)

```bash
ssh "$AXOS_USER@$AXOS_HOST" "show ont-summary pon 1/1/xp1 | display json"
```

No PTY, no paging, clean output. About 2 s per call including login in the sandbox. This is the
n8n SSH-node pattern. Password or keyboard-interactive auth only, so a non-interactive caller
needs a password-capable client (paramiko, the n8n SSH node, `sshpass`); see
`automation.md` for a Python snippet.

## Exec-mode commands and whether a script may run them

| Command | Purpose | Safe for read-only tooling |
|---|---|---|
| `show ...` | Everything in `show-commands.md` | Yes |
| `ping`, `ping6`, `traceroute`, `ssh`, `telnet` | Reachability from the OLT | Yes, lightly |
| `paginate`, `idle-timeout`, `terminal`, `timestamp`, `leaf-prompting`, `session` | Session settings only | Yes |
| `clear ...` | Counters, logs, ARP, DHCP, sessions, ONT counters, PM bins | **No**: destroys data others use |
| `perform ont {reboot,reset,optical-test,power-inquiry,self-test,speed-test,unlink,...}` | ONT actions | **No**: customer-impacting |
| `perform {backup,restore,estop-recovery,mac-table-flush,pon,channel-termination,...}` | System and PON actions | **No** |
| `configure` | Config mode | **No** |
| `copy running-config startup-config`, `copy config ...` | Save or copy config | **No** |
| `upload file`, `download file`, `generate techlog` | File transfer | No |
| `upgrade`, `reload`, `redundancy`, `install`, `uninstall` | Software and reboots | **Never** from automation |
| `manual acknowledge / shelve / un-shelve` | Alarm presentation | No |
| `customer-support {show,verify,reapply}` | Support tooling; `reapply` re-pushes services | No |
| `start / stop {diagnostic,meg,vca,interface}` | Tests and analyzers | No |
| `lock`, `unlock` | Datastore lock | No |
| `devtools`, `debug`, `tcpdump` | Debug tooling | No |

The sandbox survey documented these from `?` help only; none of the state-changing ones were
executed.

## Config-mode top-level nodes worth knowing

| Node | What it holds |
|---|---|
| `ont <id>` | ONT provisioning (see `provisioning-and-pm.md`) |
| `interface {pon,ethernet,lag,ont-ethernet,ont-ua,pots,rg,full-bridge,...}` | Ports, including ONT UNIs as `<ont>/<port>` |
| `vlan`, `policy-map`, `class-map`, `transport-service-profile` | Service definitions |
| `ont-profile`, `system-ont-profile` | ONT model port maps (100+ built-ins) |
| `gpon-behavior` | PON-wide behaviors: auto-quarantine, BER monitors, MIB audit |
| `grade-of-service` | Threshold profiles for PM TCAs |
| `snmp`, `logging`, `ipfix`, `ipdr`, `streaming` | Export and monitoring |
| `aaa`, `rbac`, `ssh`, `netconf`, `cli` | Access control and session settings |
| `auto-prov`, `call-home` | Zero-touch discovery toward SMx |
| `quarantine-ont` | ONTs barred from ranging |
| `ip`, `ipv6`, `router {bgp,isis,ospf,pim,rip}` | L3 |

Every config path maps 1:1 to the YANG; for deeper structure pull the module with `get-schema`
(see `netconf.md`) rather than crawling `?` help.
