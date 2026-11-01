# NETCONF on AXOS

Port 830, SSH subsystem `netconf`, password auth. Tested with `ncclient` 0.6.x. Snippet in
`automation.md`.

## Capabilities

| Capability | Meaning |
|---|---|
| `writable-running` | No candidate datastore. Every `edit-config` is live immediately |
| `rollback-on-error`, `validate` | A single request can be atomic |
| `notification:1.0`, `interleave:1.0` | Event subscriptions, interleaved with RPCs on one session |
| `xpath:1.0` | XPath filters accepted |
| `with-defaults` (trim) | Defaults omitted unless asked |
| `yang-library`, `ietf-netconf-monitoring` + `get-schema` | Every YANG module (~208 on R26.3) downloads from the OLT itself |
| `url` (ftp, sftp, file) | `copy-config` to/from a URL |

On the sandbox, no RESTCONF listener was observed (80/443 closed), although `ietf-restconf` models are present.

## Data model

- Root containers (module `exa-base`, ns `http://www.calix.com/ns/exa/base`): `/config` (rw),
  `/status` (ro), `/exec`.
- Calix namespaces follow `http://www.calix.com/ns/exa/<module>`.
- Pull the YANG for the exact release you target with `<get-schema>` and render it with
  `pyang -f tree`. The modules are Calix proprietary; keep them out of shared repos.

| Module | Contents |
|---|---|
| `gpon-interface-base` | `/config/system/ont` (provisioning), `/status/system/ont` (status, detail, counters, linkage), `/status/system/ont-summary` |
| `gpon-interface-status-base` | Discovered, unassigned, quarantined ONTs |
| `gpon-interface-exec-base` | ~150 RPCs: counter clears, ONT reboot/reset, optical test, speed test, PM reads |
| `performance-monitoring` | RMON bin types, GOS profiles |
| `alarms-events` | Alarm and event queries by time, address, range |
| `ethernet-interface`, `lag-interface` | Uplink counters and RMON |
| `ipfix-*`, `ipdr` | Streaming export config |

**Port and PON views: use `ietf-interfaces`, not the CLI's xpath.** `show interface pon ...` and
`show interface ont-ethernet ...` render from `gpon-interface-cli`, which NETCONF doesn't serve, so
`| display xpath` on those commands points at paths that return nothing. The data itself is at
`/if:interfaces-state/interface[name]`, augmented by `gpon-interface-std`
(`http://www.calix.com/ns/exa/gpon-interface-std`) and `bridge-std-ont`:

| Interface name | Container | Contents |
|---|---|---|
| `1/1/xp1` | `pon` | `status`, `configuration`, `counters`, `utilization`, `usage`, `bandwidth` (admitted vs max), `ranged-onts`, `discovered-onts`, `subscriber-info`, `qos`, `history`, `module`, `last-top-5-users` / `total-top-5-users`, `rx-power-history` |
| `1100/x1` | `ont-ethernet` | `status` (oper-state, speed, last up/down), `detail` (rate, duplex, MAC), `counters` (up/downstream packets, octets, errors, drops) |
| `5229/G1` | `rg` | Same shape as `ont-ethernet` |
| `1100/x1` | `ont-ethernet/bridge/table` (`bridge-std-ont`) | Learned MACs: `interface`, `vlan`, `cvlan`, `mac` |

```xml
<!-- One ONT port: status, counters, MAC table (get, 0.16 s) -->
<interfaces-state xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces"><interface>
  <name>1100/x1</name>
  <ont-ethernet xmlns="http://www.calix.com/ns/exa/gpon-interface-std">
    <status/><counters/>
    <bridge xmlns="http://www.calix.com/ns/exa/bridge-std-ont"/>
  </ont-ethernet>
</interface></interfaces-state>
```

Always key on `<name>`: the unfiltered `interfaces-state` read is 5.7 s / 146 KB on an empty
sandbox. One PON is 0.5 s / 22 KB with 5 ONTs; name the containers you need. The MAC-table path
was verified to resolve, but the sandbox has no data plane and learns no MACs, so populated
output is unconfirmed. `/status/interface` holds only `summary` (every port's oper-state and
speed, ONT ports under `summary/ont/interface`).

## What `/status/system/ont[ont-id]` returns

One `get` (about 9 KB per ONT) covers almost everything a support or monitoring tool needs:

| Container | Contents |
|---|---|
| `status` | `oper-state`, `linked-pon`, model, CLEI, current/alternate firmware, ONU and MTA MACs, mfg data |
| `linkage` | How it linked (`Serial-Number`) and whether confirmed |
| `detail` | `range-length`, `up-time`, `opt-signal-level` (Rx at the ONT), `tx-opt-level`, `ne-opt-signal-level` (Rx at the OLT), SDBER rates, `latest-restart-reason` |
| `counters/ont-counters` | BIP, FEC corrected/uncorrected, missed bursts, CPU/RAM |
| `module` | The ONT's optic |
| `qos/pon-qos/bandwidth` | **One row per provisioned service**: port, VLAN, CIR/EIR, DBA priority, PON CoS. The services as the OLT built them |

Omit the `<ont-id>` to get every ONT at once; size scales linearly, so on a loaded OLT filter by
ID or use `ont-summary` for the PON-wide view.

## Example filters

```xml
<!-- All ONT provisioning: get-config -->
<config xmlns="http://www.calix.com/ns/exa/base"><system>
  <ont xmlns="http://www.calix.com/ns/exa/gpon-interface-base"/>
</system></config>

<!-- ONT summary for one PON: get -->
<status xmlns="http://www.calix.com/ns/exa/base"><system>
  <ont-summary xmlns="http://www.calix.com/ns/exa/gpon-interface-base">
    <pon><pon-interface>1/1/xp1</pon-interface></pon>
  </ont-summary>
</system></status>

<!-- One ONT's optics and range: get -->
<status xmlns="http://www.calix.com/ns/exa/base"><system>
  <ont xmlns="http://www.calix.com/ns/exa/gpon-interface-base">
    <ont-id>101</ont-id><detail/>
  </ont>
</system></status>
```

To find the path for any CLI output, run the command with `| display xpath` or `| display xml`.
Exception: `show interface pon` and `show interface ont-ethernet` (see "Port and PON views" above).
Use the exact module namespace: a wrong one can fall through to a broad read instead of
returning empty.

## Polling one ONT

Key on `ont-id` and name only the leaves you need. Measured on the sandbox (5 ranged ONTs). These come from a separate run than the Timings table below, so the
same requests differ slightly (0.80 s vs 0.73 s, 0.25 s vs 0.24 s):

| Filter | Time | Reply |
|---|---|---|
| Every ONT, everything | 0.80 s | 45 KB |
| One ONT, everything | 0.25 s | 9 KB |
| One ONT, `<status/><detail/>` | 0.15 s | 2.9 KB |
| One ONT, named health leaves (below) | 0.13 s | 0.7 KB |
| One ONT, `<qos/>` (its services) | 0.13 s | 1 KB |
| One ONT port, interface summary | 0.12 s | 0.6 KB |

```xml
<!-- One ONT's health: get -->
<status xmlns="http://www.calix.com/ns/exa/base"><system>
  <ont xmlns="http://www.calix.com/ns/exa/gpon-interface-base"><ont-id>1100</ont-id>
    <status><oper-state/><model/><curr-version/></status>
    <detail><opt-signal-level/><ne-opt-signal-level/><up-time/><range-length/></detail>
  </ont>
</system></status>

<!-- One ONT port: get (note the <ont> level under summary) -->
<status xmlns="http://www.calix.com/ns/exa/base"><interface><summary><ont>
  <interface><name>1100/x1</name></interface>
</ont></summary></interface></status>

<!-- Serial to ont-id: get-config (serial-number is a sibling of ont-id here) -->
<config xmlns="http://www.calix.com/ns/exa/base"><system>
  <ont xmlns="http://www.calix.com/ns/exa/gpon-interface-base">
    <serial-number>1A0000</serial-number><ont-id/>
  </ont>
</system></config>
```

**Don't filter status by serial.** In `/status/system/ont`, `serial-number` sits inside the
`status` container, so a match there doesn't select the list entry: the reply still includes every
ONT's other requested containers. Resolve serial to `ont-id` with the `get-config` above (0.12 s; it matches the hex part of the serial only and
ignores the vendor-id prefix; leading-zero handling is untested, see SKILL.md),
then query status by `ont-id`. The same rule applies to any non-key leaf that isn't a direct
child of the list entry.

## Timings (sandbox: 3 provisioned ONTs, none ranged; ONT rows from a later run with 5 ranged sim ONTs)

| Request | Time | Size |
|---|---|---|
| `get-config` full running config | 0.8 s | 70 KB |
| `get-config` `/config/system/ont` | 0.13 s | 1 KB |
| `get` `/status/system/ont-summary/pon[...]` | 0.13 s | 2 KB |
| `get` `/status/system/ont[ont-id]` (one ranged ONT) | 0.24 s | 9 KB |
| `get` `/status/system/ont` (5 ranged ONTs) | 0.73 s | 45 KB |
| `get` `/status/interface` | 0.4 s | 18 KB |
| `get` `/status/system/alarm` (whole subtree) | 6.8 s | 560 KB |
| `get` `ietf-interfaces:interfaces-state` | 5.7 s | 146 KB |
| unfiltered `get` | fails in sandbox | |

These scale with ONT count. Time them on one production OLT before scheduling anything.

## RPCs (~420 distinct)

| Family | Examples |
|---|---|
| PM reads | `show-ont-performance-monitoring-rmon-session`, `show-pon-performance-monitoring-rmon-session`, `show-onteth-...`, `show-interface-ethernet-...` |
| Alarm/event queries | `show-alarm-instances-active-*`, `show-alarm-instances-history-timerange`, `show-event-instances-timerange` |
| ONT actions (state-changing) | `perform-ont-reboot-by-ontid`, `perform-ont-reset`, `perform-ont-optical-test`, `perform-ont-speed-test-by-ontua` |
| Counter clears (state-changing) | `clear-ont-counters`, `clear-interface-pon-counters` |
| Config management | `copy-running-startup`, `copy-configuration`, `lock-rpc` |

## Notifications (~790 distinct)

AXOS has two streams (list them with a `get` on `<netconf xmlns="urn:ietf:params:xml:ns:netmod:notification"><streams/></netconf>`):

| Stream | Carries | Replay |
|---|---|---|
| `NETCONF` (default) | Only `netconf-session-start/end` and `netconf-config-change` (who, from where, which paths): a config-audit feed | No |
| `exa-events` | Every alarm and event: ONT arrival/departure, `ont-missing` raise and clear, logins, ... | Yes |

**ONT and alarm events are only on `exa-events`.** A bare `create-subscription()` lands on the
default stream and never sees them; an ONT reboot produced nothing there in testing. Subscribe
with `stream_name="exa-events"`, and pass `start_time` after a reconnect to replay what was
missed.

An ONT reboot on the sandbox produced, in order: `ont-departure` (event 5002), `ont-missing`
MINOR (alarm 5020, `Reason=loss-of-comm`) 2 s later, then `ont-missing` CLEAR and `ont-arrival`
(event 5001, with model and firmware) about 13 s in. Each carries `ont-id`, `serial-number`, and
PON shelf/slot/port. Use `device-sequence-number` to detect gaps and `instance-id` to pair a raise
with its clear.

Every SSH or NETCONF login also emits `user-login` and `user-logout` on `exa-events`. A poller
that opens a session per request floods the stream and the security log; hold one session.

Worth subscribing to: `ont-arrival`, `ont-departure`, `ont-missing`, `ont-dying-gasp`,
`ont-state-change`, `low-rx-opt-pwr-fe`, `low-rx-opt-pwr-ne`, `high-rx-opt-pwr-*`, `loss-of-pon`,
`ont-us-sdber`, `ont-ds-sdber`, `pon-bandwidth-over-subscribed`, `*-rmon-session-tca`,
`interface-up/down`, `user-login`, `running-config-unsaved`.
