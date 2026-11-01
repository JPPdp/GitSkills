# VLANs, management plane and upstream switching

These are the vendor constraints any InfoWest Tarana VLAN plan has to meet. **InfoWest
hasn't settled its VLAN plan yet** (`infowest-standards.md`). Use the open-decisions list at
the end to frame that work; don't present any one design as the standard.

Sources:
- **VLANs app note:** written for G1, footers dated 2023-12.
- **Switch VLAN Configuration for Mixed Single-Tag and VLAN-Stacked Traffic:** 2026-03.
- **IPv6 Management app note:** 2025-02.
- **BN install guides:** 2026-09.
- **TCS Admin Guide:** v1.15.
- **Integration Framework:** 2024-04.

The VLAN-specific docs cover G1 only. G2 isn't documented separately, so assume the same
behavior until Tarana confirms otherwise.

## 1. Management plane

| Item | Fact |
|---|---|
| Path to TCS | Through a data port only (DATA1/2/3). MGMT is for bench setup and optional on-site OOB |
| In-band management | Default 192.168.11.2. Untagged by default; turn on "Tagged Mgmt" to set a management VLAN |
| OOB (MGMT port) | Default 192.168.10.2/24. **Can't be tagged.** Optional; if used, it needs its own subnet |
| Addressing | Static or DHCP, but **DHCP on in-band or OOB, never both** |
| Separation | The management VLAN must differ from the data VLAN, and the management subnet must differ from the data subnet |
| **Untagged data and untagged management together** | Only one data port can work; the others are unusable |
| Reserved | VLANs 4092–4094; subnets 172.27.0.0/18 and 10.240.0.0/12 (G1 guide; assume they apply to G2) |
| Firewall | BN → TCS on 443/TCP, 53/UDP, 123/UDP. DNS must resolve the TCS hostnames, or the BN never appears |
| IPv6 | Needs software 3.2xx+; dual stack works. The TCS tunnel stays on whichever address family brought it up. **Change families locally on the BN, not through the TCS proxy**, or the BN can be stranded |
| RN management | The docs give RNs no management IP. TCS shows management IPs for BNs only. RN management appears to ride the RF link through the BN (inferred, not stated) |

**After a device registers, TCS settings overwrite local web UI settings.** Make VLAN changes
in TCS.

## 2. Data plane

- **BN data VLAN:**
  - Default **2000** (valid 2–4091).
  - The BN tags data toward the router with it and **expects frames from the router tagged the
    same way**.
  - With the BN's data VLAN turned off, traffic must be untagged in both directions.
- **"Data flows in only one direction"** is the documented symptom of a tag mismatch on the
  BN uplink.
- **Per-RN `dataVlan`:**
  - Replaces the BN's data VLAN for that RN's traffic on the BN uplink.
  - **The RN never tags or untags.**
  - If RNs on one BN have different VLANs, the BN uplink has to be a trunk.
  - Set it in TCS or in the RN web UI.
- **TPID:** Tarana stacks tags with **0x8100 on both** the outer and inner tag; G1 doesn't use
  802.1ad. A switch expecting 0x88a8 on the outer tag will drop the traffic. This is
  unconfirmed for G2.
- **MTU:** at least **1526** on the BN-facing switch port (double-tagged) and **1522** on the
  router-facing port. Errors or drops on the BN-facing port usually mean MTU. Tarana's
  over-the-air maximum frame size isn't documented.
- **One DHCP pool upstream per subscriber VLAN.**

### What the BN uplink carries

| BN data VLAN | RN `dataVlan` | Frame from the subscriber | On the BN uplink |
|---|---|---|---|
| off | unset | untagged | untagged |
| off | a | untagged | tag a |
| off | a | tagged b | outer a, inner b |
| on (2000) | unset | untagged | tag 2000 |
| on (2000) | unset | tagged b | **Not clearly documented.** Probably outer 2000, inner b. To pass subscriber tags, set the RN's `dataVlan` explicitly |
| on | a | tagged b | outer a, inner b (a replaces the BN tag) |
| off | unset | tagged b | b passed through unchanged (software 1.202.009+) |
| — | unset | already double-tagged | Passed through unchanged (software 3.0+). Behavior with the BN tag on isn't documented |

### Subscriber-state VLANs (Integration Framework)

Account states are handled by changing the RN's SLA and VLAN together. The
`dataVlan`/`slaProfile` values for each state are in the tarana skill's `references/tcs-api.md`
§ Subscriber lifecycle.

| Account state | SLA | VLAN |
|---|---|---|
| Delinquent | `sla-min` | captive-portal VLAN |
| Decommissioned | `sla-min` | an unrouted VLAN |

Each of those VLANs has to be trunked to every BN uplink and terminated upstream.

## 3. DHCP relay and QoS

- **DHCP relay:** the BN relays DHCP with Option 82. The RN needs no configuration.
  - Option 82 is set per sector, or on the operator or region with inherit/override.
  - **Agent Circuit ID = the RN, Agent Remote ID = the BN.** One setting picks serial number
    or MAC.
  - **Values are lower case.**
  - **A MikroTik DHCP server only works with the serial-number identifier.**
- **DHCPv6:** relay options 18 and 37 **can't be used together with Downstream ARP** on the
  same sector.
- **Multicast Control** (software 2.0+) forwards SLAAC and DHCPv6 multicast.
- **QoS:** each sector classifies on 802.1p or DSCP into 8 BN queues and 4 RN queues. Tarana
  carries the markings but doesn't otherwise enforce QoS; full queues tail-drop.

## 4. Upstream switch pattern (BN tags data; some RNs carry stacked traffic)

From the 2026-03 switch note, which has Juniper EX/QFX and MikroTik RouterOS v7 examples:

| Element | Pattern |
|---|---|
| BN-facing port | Accepts single and double tags (both 0x8100), MTU 1526 |
| Per stacked RN | One match per (outer = RN `dataVlan`, inner = subscriber VLAN) pair |
| Per single-tag RN | One match per VLAN |
| Bridging | One L2 domain per subscriber VLAN, joining the BN side to a single-tagged subinterface on the router side; the outer tag is dropped |
| Router-facing port | 802.1Q trunk of the subscriber VLANs, MTU 1522 |

The config grows linearly with RNs × subscriber VLANs. The note's example uses 8 bridge
domains for 5 RNs.

- **Juniper:** the BN port needs both `flexible-vlan-tagging` and
  `encapsulation flexible-ethernet-services`.
- **MikroTik:** stacked VLAN interfaces default to 0x8100, and each bridge should have exactly
  2 ports.
- **Don't copy the note's RN4/RN5 example as written.** It shows RNs with no `dataVlan`
  getting different uplink tags, which contradicts the note's own rule.

## 5. Open decisions for the InfoWest VLAN plan

**Management**

1. In-band only, or OOB too (and how does OOB reach the tower top)?
2. Tagged management VLAN? Which ID? (Must differ from data; 1–4091; not 4092–4094.)
3. Static or DHCP management addressing, and on which interface?
4. Management subnet per site or per BN? (Avoid 172.27.0.0/18 and 10.240.0.0/12.)
5. IPv4, IPv6 or dual stack to TCS? Which family comes up first?
6. DNS and NTP servers, and firewall permits for TCS.
7. Which BN data port (DATA1/2 at 10G SFP+, or DATA3 at 1G copper), and which approved optic?

**Data**

8. BN data VLAN on or off? If on, keep 2000, or use a per-site or per-BN ID?
9. Per-RN `dataVlan`: none, per service class, per customer, or per account state?
10. Captive-portal and unrouted VLAN IDs, and whether Sonar automation will switch `dataVlan`
    through the API.
11. Will any subscriber pass their own tags (business, VoIP, MDU)? If so, where is QinQ
    terminated: an aggregation switch or the router/BNG?
12. MTU on the BN-facing and upstream ports; jumbo frames end to end?
13. DHCP: a pool per subscriber VLAN; Option 82 on or off; serial or MAC identifier?
14. DHCPv6 relay (options 18/37) versus Downstream ARP, per sector.
15. QoS: 802.1p or DSCP, and does the upstream network mark traffic?
16. VLAN ID allocation that doesn't overlap existing InfoWest VLANs.
17. G2: confirm with Tarana that TPID 0x8100 and the reserved VLANs and subnets apply.

**Not documented anywhere (ask Tarana):**
- the RN's local IP;
- native VLAN handling on the BN uplink;
- the maximum frame size over the air;
- MDU design guidance;
- a BN with tagging on receiving double-tagged subscriber frames;
- a configurable per-RN C-tag (telemetry hints at software 4.3+).
