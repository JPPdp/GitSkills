# ONT provisioning model and performance monitoring

Production ONT provisioning goes through SMx (calix-smx-api). This file is for reading what the
OLT holds, for sandbox practice, and for the rare local change an engineer approves.

## The OLT holds the full provisioning record

Everything SMx pushes ends up in the OLT running-config, so reading it needs no SMx call:

```
show running-config ont | display json          # CLI / SSH exec
<get-config> /config/system/ont                 # NETCONF (module gpon-interface-base)
```

### ONT record (`/config/system/ont[ont-id]`)

| Leaf | Notes |
|---|---|
| `ont-id` | String key; SMx uses numeric IDs |
| `profile-id` | ONT model profile (`GP1100X`, `844GE`, `GS4227`, `803G`, ...). `show system-ont-profile` lists them |
| `serial-number` | Hex vendor-specific part only, 1-8 chars (`1A0000`). `CXNK1A0000` is rejected |
| `vendor-id` | 4 uppercase chars (`CXNK`); defaults from the profile |
| `provisioned-pon` | `1/1/xp1`, or a channel-group |
| `reg-id` | Registration ID, an alternative to serial binding |
| `subscriber-id`, `description`, `location` | Free text; in production these carry Sonar/SMx identifiers (CPNI) |
| `ont-pwr-{ne,fe}-thresh-{high,low}`, `sdber-rate` | Per-ONT optical and BER alarm thresholds |
| `shutdown` | Admin state |
| `rmon-session`, `service-stats-group` | PM and stats grouping |
| `linked/...` | Linkage written by the system |

### Config syntax (sandbox-tested)

Sandbox or approved change only — AXOS applies these immediately, no commit step.

Set leaves one per line; a single long line can partially apply and then fail:

```
configure
ont 101 profile-id GP1100X
ont 101 vendor-id CXNK
ont 101 serial-number 1A0000
ont 101 provisioned-pon 1/1/xp1
ont 101 subscriber-id SBX-0001
interface ont-ethernet 101/x1 vlan 100
end
show running-config ont 101
```

Creating an ONT auto-creates its ports from the profile: `GP1100X` gave `ont-ethernet 101/x1`,
`ont-ua 101/1`, `pots 101/p1`; `844GE` gave `ont-ethernet <id>/g1-g4` (role `rg`), `rg <id>/G1`,
`full-bridge <id>/F1`, `ont-ua`, and two `pots`. Adding a port service before `profile-id` is set
fails with `ont profile-id is not configured`. A real service also needs its policy-map and
related config; mirror an existing production ONT rather than inventing one.

## Runtime state (`/status/system/ont[ont-id]`)

| Container | Fields |
|---|---|
| `status` | vendor, serial-number, oper-state, linked-pon, model, curr/alt version, ONU and MTA MACs, mfg info, speed-test-supported, dying-gasp-enabled |
| `detail` | range-length, up-time, opt-signal-level (Rx at ONT), tx-opt-level, ne-opt-signal-level (Rx at OLT), BIP/pre-FEC/post-FEC BER and SDBER rates, restart reason |
| `counters/ont-counters` | BIP errors and errored seconds, missed bursts, GEM HEC, FEC codewords, CPU %, RAM/flash, software errors |
| `linkage` | status, linked-by |
| `mib-audit-and-resync` | Last audit/resync time and result |

`ont-summary` is the flat per-PON rollup of the important ones.

## Performance monitoring (RMON sessions)

The OLT keeps binned history itself, so one read returns N intervals instead of polling each one.
Enabling a session is a config change: change control on production, and it costs memory/CPU per
object × bin count. Size it before rolling it out to every ONT.

Sandbox or approved change only — AXOS applies these immediately, no commit step.

```
# config mode
interface pon 1/1/xp1 rmon-session fifteen-minutes 96 admin-state enable session-name PON-15M
ont 101 rmon-session fifteen-minutes 96 admin-state enable
```

| Object | Bin durations |
|---|---|
| PON port | one-minute, five-minutes, fifteen-minutes, one-hour, one-day, infinite (count 1..1440) |
| ONT | fifteen-minutes, one-hour, one-day, infinite |
| Also | ont-ethernet, ont-ua, rg, full-bridge, pots, nid, Ethernet/LAG uplinks, IGMP |

Read (both keys required, or the CLI prompts and a script hangs):

```
show interface pon 1/1/xp1 performance-monitoring rmon-session bin-duration fifteen-minutes bin-or-interval bin num-back 0 num-show 4
show ont 101 performance-monitoring rmon-session bin-duration fifteen-minutes bin-or-interval bin num-back 0 num-show 4
```

Each bin has `start-time`, `time-elapsed`, `suspect`/`cause` (partial bin), `is-current`, and the
counters. NETCONF equivalents are the `show-*-performance-monitoring-rmon-session` RPCs. A
`gos-profile-name` from `grade-of-service` adds threshold-crossing alerts
(`*-rmon-session-tca` notifications).

## Streaming export (push)

| Mechanism | Config node | Status |
|---|---|---|
| NETCONF notifications | none | Works; see `netconf.md` |
| SNMP traps | `snmp v2/v3 trap-host` | Configurable, not exercised |
| Syslog | `logging host` | Configurable |
| IPFIX | `ipfix`, `streaming ipfix`, `nid-ipfix-profile` | Configurable, not exercised |
| IPDR | `ipdr` | Configurable, not exercised |
| `pm-pusher` | n/a | Commented out of the YANG; not available |
