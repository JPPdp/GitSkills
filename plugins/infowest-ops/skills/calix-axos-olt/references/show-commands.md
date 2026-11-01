# Show commands worth knowing

Append `| display json` (scripts) or `| csv` (tables) to any of these. Port naming on an E7-2 /
XG402: PON `1/1/xp1-4`, 10G `1/1/x1-4`, 100G `1/1/q1-4` (shelf/slot/port). ONT UNIs are
`<ont-id>/<port>` (`1/x1`, `3/g1`).

## ONTs

| Command | What you get |
|---|---|
| `show ont-summary pon <p>` / `card 1/1` | One row per ONT: vendor, serial, PON, ONT ID, oper-state, range, Rx at ONT, Rx at OLT, US/DS BIP, US/DS FEC uncorrected, SDBER, uptime. The best single poll |
| `show ont <id> status` | Model, versions, MACs, oper-state, linked PON, manufacturing info |
| `show ont <id> detail` | `opt-signal-level` (Rx at ONT), `tx-opt-level`, `ne-opt-signal-level` (Rx at OLT), `range-length`, `up-time`, BER/SDBER rates, restart reason |
| `show ont <id> counters` | US/DS BIP errors, missed bursts, GEM HEC, FEC corrected/uncorrected, CPU %, RAM/flash |
| `show ont <id> {module,qos,utilization-counters,performance-monitoring}` | Optic module, QoS, usage, PM bins |
| `show ont serial-number <hex>` | Find an ONT by serial |
| `show running-config ont [<id>]` | Provisioning record (config, not status) |
| `show discovered-onts`, `show unassigned-onts` | Seen on a PON but not matched to provisioning |
| `show quarantined-ont` | Barred from ranging |
| `show ont-linkages` | Which serial is linked to which provisioned ONT |
| `show ont-upgrade {status,ont-failures,ont-info-summary}` | ONT firmware rollout state |
| `show ont-speed-test ont <id>` | Result of a speed test (running one is `perform`, customer-visible) |

## PON ports (also in NETCONF under `ietf-interfaces`; see `netconf.md`)

`show interface pon <p> <view>`:

| View | Content |
|---|---|
| `status` | Admin/oper state, optic module presence, Tx power |
| `module` | SFP/XFP details |
| `counters` | Port traffic counters |
| `bandwidth` | Admitted vs max per CoS (guaranteed and best effort): how full the PON is from a provisioning standpoint |
| `utilization` | Current utilization |
| `total-top-5-users`, `last-onu-usage` | Heaviest ONTs |
| `rx-power-history` | Upstream Rx per ONT over time |
| `ranged-onts`, `impaired-onts`, `discovered-onts`, `subscriber-info` | ONT lists from the PON's point of view |
| `history` | Port history |
| `performance-monitoring rmon-session ...` | PM bins (see `provisioning-and-pm.md`) |

## Chassis, health, alarms

| Command | Content |
|---|---|
| `show version` | Release, schema, image. Run it first on any unfamiliar OLT |
| `show card`, `show inventory`, `show sensors`, `show info`, `show health` | Cards, serials, temps, fans, disk, CPU/RAM, uptime |
| `show system processes` | `top`-style CPU/RAM per daemon |
| `show interface summary` | Rate, utilization, and PPS for every Ethernet port, plus admin/role/MTU/speed |
| `show alarm active` | Active alarms. `show alarm {history,archive,acknowledged,shelved,suppressed}` for the rest; `definitions` is huge |
| `show event` | Event log for the current boot (grows fast) |
| `show user-sessions` | Who is logged in, over what |
| `show disc-status` | Auto-provisioning / call-home state toward SMx |
| `show aaa local-users-with-default-passwords` | Default-password audit; worth running on every OLT |
| `show rbac-status` | Custom role state |
| `show snmp statistics` | SNMP request and bad-community counts |
| `show netconf-state sessions` | Open NETCONF sessions |
| `show l3-hosts`, `show dhcp`, `show bridge table` | Leases, hosts, MAC table |
| `show vlan`, `show running-config {vlan,policy-map,class-map,transport-service-profile}` | Service definitions |
| `show system-ont-profile` | Built-in ONT model port maps (~2,900 lines; filter it) |

Commands that errored only because the sandbox is virtual: `show post`, `show control-plane-trap`,
and a bare `show interface`. Expect them to work on hardware.
