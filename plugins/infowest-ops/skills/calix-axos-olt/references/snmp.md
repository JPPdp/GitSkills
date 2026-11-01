# SNMP on AXOS

For fleet graphs and ONT light history, use LibreNMS (librenms-api), which already polls the
AXOS OLTs. This file covers the OLT side: configuring SNMP and knowing what it carries.

## Configuration (config mode)

```
snmp v2 admin-state enable
snmp v2 community <community> ro          # ro is the only access mode offered
snmp v2 trap-host <ip> ...
snmp v3 admin-state enable
snmp v3 user <name> authentication ...
snmp v3 trap-host <ip> ...
snmp source-interface <if>
snmp cache-timeout <seconds>              # interface data cache used for walks
snmp skip-ont-port <enable|disable>       # drop ONT UNI ports from ifTable/ifXTable
```

- Read-only. No SNMP SET path exists.
- Off by default on a fresh image. Applies immediately, like all AXOS config.
- `show snmp statistics` shows request and bad-community counts.
- `skip-ont-port` matters on a loaded OLT: every ranged ONT's ports appear in ifTable/ifXTable,
  which makes full walks slow.

## What it carries

| Subtree | Content |
|---|---|
| `.1.3.6.1.2.1.1` system | sysDescr `Calix, Inc E7-2 ...`, sysObjectID `.1.3.6.1.4.1.6321.1.2.4.1.1` |
| IF-MIB ifTable / ifXTable | Uplinks, PON ports, and (on a loaded OLT) ONT UNI ports; ifHC counters, ifName, ifAlias |
| `.1.3.6.1.4.1.6321.1.2.4` Calix AXOS | Alarm table, alarm counts by severity, card table, PON port table, system scalars |
| Per-ONT tables | **Present on OLTs with ranged ONTs.** Production LibreNMS reads per-ONT oper/admin state, Rx at ONT, ONT Tx, and OLT-side Rx from AXOS SNMP (production fact from librenms-api's `onts` command, not sandbox-verified). The sandbox walk showed none because nothing was ranged |

ifIndex scheme seen on an XG402: `1100101NN` for the 10G and PON ports on card 1/1,
`1101001NN` for the 100G ports.

For exact OIDs, use the AXOS MIBs from My Calix or LibreNMS's `axos` OS definitions. Don't infer
column meanings from a bare walk; the sandbox could only observe empty or near-empty tables.

## What SNMP doesn't give you

- ONT provisioning (serial, profile, subscriber-id): use NETCONF `get-config` or
  `show running-config ont`.
- PON bandwidth subscription and utilization: NETCONF (`ietf-interfaces` state) or CLI.
- ONT-side MAC tables: no BRIDGE-MIB or Q-BRIDGE-MIB objects appeared in the sandbox walk (inconclusive: the sandbox learns no MACs). NETCONF has them per ONT port.
- Writes of any kind.
