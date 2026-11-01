# Trap catalog: what the common traps mean on InfoWest's network

Read this before calling a trap type a problem or calling it noise. Volumes are from the
`iw` cluster, 7 days to 2026-11-18; recheck with `traps.py top` before quoting them.

## Noise that hides real events

| Trap (`trap_oid`) | What it is | How to read it |
|---|---|---|
| `SNMPv2-MIB::authenticationFailure` | A request with a wrong community. About 2.6M a week from ~500 devices, the largest type. | The trap carries no source. Routers that forward syslog as traps (`snmp-server traps syslog`) also send `SNMP-SNMP AUTH_FAIL` with the source IP; use `traps.py authfail`. Config detail: iw-cisco-routers, `references/routing-conventions.md`. |
| `CISCO-SMI::ciscoMgmt.305.1.3.5.0.2` | Text in `ciscoMgmt.305.1.3.6`: "Dying Gasp - Shutdown due to power loss". ~42 ASR920s send one every ~35 s around the clock. | On 2026-11-18, 5 of 6 sampled senders reported both PSUs on in LibreNMS, so a steady stream is not a power loss; cause unverified. A real dying gasp is a short burst followed by silence and later a `coldStart`. |
| `CISCO-BGP4-MIB::cbgpPeer2BackwardTransition` and siblings, `BGP4-MIB::bgpBackwardTransition` | A BGP peer dropping a state. | Mostly peers cycling idle↔active that never establish. One ASR920 with iBGP to both route reflectors, never established since at least July 2026, sends ~850k a week by itself. Read the peer address and `LastErrorTxt` from `varbinds`; "hold time expired" is worth a look, empty errors usually mean a stale neighbor. |
| `SNMPv2-SMI::enterprises.2076.79.3.0.12` | BRIDGE-MIB spanning-tree port-state change from cnMatrix switches (`varbinds` has `dot1dStpPortState.<port>`). | One switch with a port cycling into `learning` can send thousands an hour (`fossilridge-cmx`, ~3,500/h on 2026-11-18). A loop or a flapping port, not a trap problem. |
| `SNMPv2-SMI::enterprises.6321.1.2.4.2.1.1.2.*` | Calix AXOS event log: `dhcp-lease-termination`, `user-login`. | Normal. |
| `CISCO-CONFIG-MAN-MIB::ciscoConfigManEvent` + `CISCO-SMI::cisco.0.1` | The hourly Oxidized backup logging in and reading the running config. | Normal, and useful: it is a heartbeat (`traps.py silent`). |

## Cisco syslog carried as traps

`CISCO-SYSLOG-MIB::clogMessageGenerated` is the router's own syslog. `traps.py syslog`
decodes facility, severity, message name and text. Names that matter:

| Facility / name | Meaning |
|---|---|
| `CMRP_ENVMON TEMP_PSU_SHUTDOWN_NOW`, `IOSXE_PEM TEMPERATURE_RAISE`, `ENVIRONMENTAL ALERT` | A power-supply temperature sensor is in its shutdown range. One PSU only, with `pmbus` i2c write failures (`IOSXE PLATFORM`), points at the PSU itself. LibreNMS's 5-minute poll often misses the spikes. |
| `IOSXE_PEM FANFAIL`, `FAN_FAIL_SHUTDOWN`, `CMRP FAN_FAILURE_SYS_SHUTDOWN` | Fan failure; two or more failed fans shut the ASR920 down. |
| `IOSXE_PEM PEMFAIL`, `IOSXE_RP_ALARM PEM` | PSU failed or lost input. Many routers asserting and clearing "Alpha On Battery" external alarm contacts within seconds is a regional power blip, not a trap-pipeline replay. |
| `SFF8472 THRESHOLD_VIOLATION` | Optic DOM threshold. Tx −40 dBm usually means an optic in a shut port; low Rx alarms (not warnings) on an up port are real. Use `traps.py optics`, which leaves out the −40 dBm readings that otherwise bury the real ones. On 2026-12-02, four up 10G/1G links sat 0.3–3.5 dB below their alarm threshold all week with no LibreNMS alert; the one whose reading swung 2 dB between messages pointed at a connector. |
| `SNMP-SNMP AUTH_FAIL` | "Received snmp request on unknown community from <ip>". |
| `SNMP RESPONSE_DELAYED`, `INPUT_QFULL_ERR` | The device's SNMP agent is overloaded (seen on the D3C core switch). |
| `IP DUPADDR` | "Duplicate address <ip> on <BDI>, sourced by <mac>". A steady stream (one every 30 s for weeks at Sunset, ~2,860 a day) means another device still answers on that address; on 2026-12-02 it was an old ASR901 left on the router's IP. Look up the MAC with librenms-api (`mac`). |
| `ROUTING-BGP MAXPFXEXCEED` | A peer sent more prefixes than its `maximum-prefix` and the router tore the session down; LibreNMS shows "BGP Session down" with last error "maximum number of prefixes reached". On 2026-12-02 an exchange peer sent 51 IPv6 prefixes against a limit of 50 about 95 times a day for 10 days; raising the limit brought it back. If a session stays idle after the raise, clear that neighbor. |
| `ROUTING-FIB RETRYDB_NONEMPTY` | IOS-XR: routes that have sat in the FIB retry queue for a day or more were never programmed into hardware. Seen on several NCS routers at once; check `show cef ipv4 retry` (or ipv6) on the router. |
| `PLATFORM-DPA RX_FAULT` + `PKT_INFRA-LINK UPDOWN` | NCS port "Detected Local Fault": a few-second drop. Once is an event; d3c-ncs-border-1 HundredGigE0/0/0/7 logged it 10 times in a week up to 2026-12-02, which points at an optic or connector. |
| `CRYPTO_ENGINE CSDL_COMPLIANCE_RSA_WEAK_KEYS` | The SSH RSA key is under 2048 bits. About once a day per router; harmless now, but future IOS-XE releases reject the key. Fix: iw-cisco-routers `references/asr920-ios-xe.md`, "Weak RSA key". |
| `SSH NO_MATCH` | "No matching hostkey algorithm": a client asking only for ECDSA host keys against a router that offers RSA. A client-side setting, not a router fault. |

## Flapping links and neighbor churn

`traps.py flaps` and `traps.py churn` cover these. Volumes here are a condition, not noise:
the flapping link and the OSPFv3 adjacency below raised no LibreNMS alert.

| Trap | How to read it |
|---|---|
| `IF-MIB::linkDown` / `linkUp` hundreds of times a day on one port | A link that drops about once a minute. On 2026-12-02 was-shs-ncs-core TenGigE0/0/0/2 (10G Siklu to Grape Vine) had done ~1,430 a day for over a week with healthy optic light, so the radio or its port was the cause; each drop also logs `ospfIfStateChange`, `ospfOriginateLsa` and `ospfMaxAgeLsa`. Some senders' `linkDown` carries only `ifIndex`, so `flaps` shows `ifIndex N`; match it in librenms-api `ports`. |
| `OSPFV3-MIB::ospfv3NbrStateChange` cycling down → init → twoWay, never `full`, IPv4 OSPF stable on the same link | Usually an **MTU mismatch** (confirmed 2026-12-02 between stonecliffnorth and rht-asr920: ~1,400 changes a day for a week, fixed by matching the MTU; it reached full within a minute). IPv6 OSPF stops at twoWay/exstart when the two ends' interface IPv6 MTUs differ. `churn` shows it as `pct_full` near 0. Fix steps: iw-cisco-routers `references/routing-conventions.md`, "OSPFv3 adjacency stuck". |
| `OSPF-TRAP-MIB::ospfNbrStateChange` with `pct_full` around 30–50% | The neighbor comes up and drops; follow the link (`flaps`) or the neighbor router. |
| `OSPF-TRAP-MIB::ospfIfAuthFailure` | A neighbor with a mismatched OSPF key or auth type; `ospfPacketSrc` in `varbinds` names it. Repeats until fixed. |

## Down/up pairs

`traps.py pairs` covers these. The "up" half is not always sent, so a missing recovery is
a lead, not a state:

| Pair | Caveat |
|---|---|
| `CISCO-IETF-PW-MIB::cpwVcDown` / `cpwVcUp` | Index in `varbinds` (`cpwVcOperStatus.<vc index>`) separates pseudowires on one router. Confirm with iw-cisco-routers `mpls_verify.py`. |
| `MPLS-LDP-STD-MIB::mplsLdpSessionDown` / `Up` | Usually follows a neighbor router going down; find that router first. |
| `IF-MIB::linkDown` / `linkUp` | Radios flap ports on firmware quirks; check LibreNMS ports. A port that drops over and over shows here as one "down without a later up"; use `flaps` instead. |
| `WHISP-APS-MIB::whispGPSOutSync` / `whispGPSInSync` | Cambium often skips InSync, especially after a reboot. On 2026-11-18 four APs flagged this way were all in sync. Check cnMaestro. |
| `RADIO-BRIDGE-MIB::trapLowestModulation` / `trapNoLowestModulation` | Siklu rain fade; both often arrive within a second. |
| `CISCO-ENTITY-ALARM-MIB::ceAlarmAsserted` / `Cleared` | The alarm text is in `ceAlarmDescrText`; decode via the matching syslog message instead. |

## Other vendors

| Trap | Where the text is |
|---|---|
| `SNMPv2-SMI::enterprises.2281.0.2000` (Ceragon IP-20) | `2281.10.3.1.2.1.9`, e.g. "Radio signal degrade". |
| `Argus-Power-System-MIB::upsAlarmTrap` | `upsExtraStringValue` ("Batt Low Warning", "Battery Test"); `upsExtraIntegerValue` 1 = asserted, 0 = cleared. Recurring low-battery warnings during brief power dips mean weak batteries. |
| `RADIO-BRIDGE-MIB::*` | Siklu EtherHaul. `trapCurrentAlarm` is broad; correlate with `coldStart` from both ends of a link. |
| `SNMPv2-MIB::coldStart` | Reboot. Both ends of a radio link rebooting together repeatedly points at power or PoE. A Cambium PMP AP sends `WHISP-SM-MIB::enterSpectrumAnalysis` a second before it (its boot-time scan) and `whispGPSInSync` ~90 s after; the AP's own syslog (`netlogs.py boots <ip>`) shows whether anything preceded the reboot. |
