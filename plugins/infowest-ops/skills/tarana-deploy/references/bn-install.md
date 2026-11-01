# BN installation and bring-up (G1 and G2)

Sources:
- **Install guides:** G1 and G2 BN Installation Guides (18-0034 and 18-0035, 2026-09-17).
  Their covers say Rev 1.2 but every footer says Rev 1.15.
- **Migrating from G1 to G2:** undated.
- **IPv6 Management Plane app note:** 2025-02.

Diagrams didn't survive text extraction. The PDFs are the only source for these:
- BN dimensions;
- the RN/BN compatibility matrix;
- the G2 LED table;
- torque-sequence figures.

Contents: 1 Hardware · 2 Power and surge · 3 Ports and optics · 4 Bench configuration ·
5 Mounting and aiming · 6 Field bring-up · 7 Good-install checks · 8 Network rules ·
9 G1 → G2 migration · 10 Source conflicts

## 1. Hardware

| | G1 | G2 |
|---|---|---|
| Models | BN-3 `G1-BN3ASI001` (CBRS), BN-5 `G1-BN5ASI002`, BN-6 `G1BN6ASI002` | BN-3+6 `G2BNF356900` |
| Weight | 19.1 kg (42.0 lb) | 22.1 kg (48.6 lb) |
| Connectors | Harting push-pull (molded factory cables) | OCTIS (plug kits assembled in the field) |
| Fan | none | Fan assembly attached at the factory. It must be connected "where required"; the guide doesn't say when |
| FCC RF exposure distance | 20 cm (BN-5), 26 cm (BN-6), 96 cm (BN-3) | **162 cm** |
| Electrical downtilt | BN-3: −3.5° | none |

- **In the box:** BN, pole mount kit and grounding kit. The ground lug and two M6 screws are
  in a bag taped to the radome.
- **Tools:**
  - 13 mm wrench;
  - 13 mm torque wrench, 6–15 N·m;
  - T30 Torx driver;
  - 6 AWG crimper;
  - a digital level accurate to better than 0.2°;
  - an azimuth tool (a phone compass is "adequate").
- **Customer supplies:**
  - outdoor power cable sized for the run;
  - 4–6 AWG ground wire;
  - one shielded Cat5e/6 cable for bench setup;
  - a laptop;
  - a TCS login with admin rights.
- **Operating range:** −40 to 55 °C ambient. Mount it so air flows vertically through the
  fins. Never put a BN in a closed or multi-unit rack.
- **Professional installation is required for every BN.**
- **RF exposure:** for G2, keep people at least 162 cm from the radome (FCC). That matters for
  climbers working near live BNs, so mute the BN before tower work (see `tcs-admin-ops.md` §
  Muting).

## 2. Power and surge protection

| | G1 | G2 |
|---|---|---|
| Supply | −48 VDC (the site plant, or a Tarana or Mean Well 54 V outdoor PSU). Never exceed 60 VDC | same |
| Draw | ~270 W typical, ~330 W at high load | ~420 W typical (data sheet, at 55 °C) |
| PoE | none; DC only | none |
| Power connector | 4-pin Harting: pin 4 = −48 VDC (red), pin 1 = radio reference ground (black), pin 3 = chassis ground (braid) | 2-pin OCTIS: pin 1 = −48 VDC, pin 2 = reference ground (see conflicts) |

- **Every BN needs two SPDs on its power circuit:** one near the BN and one at the cabinet,
  both grounded. **A BN without them is not eligible for warranty RMA** [§ Surge Protectors].
  - Fiber doesn't need an SPD.
  - Keep the SPD-to-BN cable 30–100 cm long.
- **Approved SPDs:**
  - Citel DC230S-48DC;
  - Phoenix Contact VAL-US-48;
  - Transtector I2R-T2DC-48T-TT;
  - viaPhoton THORe2 FW-SPD-IL-50;
  - Transtector DC Defender 48-5 (G1 only).

  On G1, most of these also need the Harting **coordination power cable** (33-0050-001).
  G2 doesn't need it.
- **Outdoor hybrid enclosures** carry power, fiber and surge protection for 2–9 BNs: Raycap
  RTRDC series and viaPhoton OHE-12/OHE-24 series. Part numbers are in the guides.
- **Pre-assemble and test the power run in the shop.** Order from the BN back to the plant:
  1. BN connector;
  2. 30–100 cm cable;
  3. primary SPD;
  4. ~3 m intermediate cable (e.g. Belden 5240F1 shielded);
  5. secondary SPD;
  6. main run;
  7. SPD at the cabinet;
  8. supply.

  Ground the enclosure (6 AWG) before you plug in power.
- **Wiring the supply:** red to −48 VDC; black and the shield to ground. If the BN doesn't
  power up, check polarity. The BN needs at least **40 VDC** to boot and may reboot below
  40 V, so work out the voltage drop on long runs [Admin Guide § BN troubleshooting].
- **Direct PSU-to-BN without SPDs is for the lab only.**

## 3. Ports and optics

| Port | Type | Notes |
|---|---|---|
| DATA1 | SFP+ | **10 Gbps only. Enabled by default** |
| DATA2 | SFP+ | 10 Gbps only |
| DATA3 | RJ-45 | 1 Gbps only. Won't come up against a device that isn't Gigabit Ethernet |
| MGMT | RJ-45 | 1 Gbps, out-of-band (OOB). Default 192.168.10.2/24, untagged |
| Power, ground, LEDs, reset | | Don't use the reset button |

- **Only one data port is active at a time.** The BN reaches TCS only through a data port,
  never through MGMT.
- **Never plug a standard RJ-45 patch cable into a BN port.** It can damage the port when you
  pull it out. Use Harting (G1) or OCTIS (G2) terminated cables.
- **Optics must be industrial temperature (−40 to +85 °C).** Approved 10G list (same for G1
  and G2):

  | Vendor | Part |
  |---|---|
  | ADDON | FTLX1471D3BTL |
  | Apex-9 | APX-SFP-IND-10G |
  | Cyclone | CYG-SFPP-10GLRI |
  | Finisar | FTLX8574D3BTL (850 nm MM), FTLX1471D3BTL, FTLX1475D3BTL |
  | Jabil | SP10LRLCI000L13 |
  | ProLabs | SFP-10GBASE-LR-I-C, SFP10GBXD20I-PLV / SFP10GBXU20I-PLV (BiDi) |
  | Winncom | SFP-10G-LR-I-WIN |

  Software 5.0.38 adds support for Addon/Cox COX-SFPPLR31-10, Cisco SFP-10G-LR-X-DLO,
  Integra Optics 3HE12111AB-IO and Nokia RTXM228-465-C82 / RTXM228-466-C82. A BN on older
  software may not take these.

  Tarana also sells LR (73-0031-001) and SR (73-0032-001) pairs.
- **A permanent copper data connection** raises surge risk and caps the BN at 1 Gbps.

## 4. Bench configuration (before mounting)

Tarana recommends powering the BN and configuring it on the bench before it goes up the tower.

1. Power it from a lab PSU, laptop on MGMT. Set the laptop to `192.168.10.10/24` with no
   gateway and browse to `https://192.168.10.2` in Chrome.
   - The factory default login is in the install guide, "Connect to the Management Port"
     step 4. Don't put it in tickets or scripts.
   - Change it on first login; the TCS API's `set-password-pass-through` does this in
     bulk (see the tarana skill's `references/tcs-api.md`; a person runs it).
2. In the local web UI, set:
   - **Hostname:**
     - 1–63 characters from `a-z A-Z 0-9 - _`;
     - no leading or trailing hyphen, and no `--`;
     - no periods;
     - case-sensitive.

     InfoWest's convention is still pending (`infowest-standards.md`).
   - **In-band management:** a static IP in the gateway's subnet, or DHCP (off by default).
     The management gateway must be in the same subnet.
   - **Data VLAN:** default 2000. Recommended, not required (`vlans.md`).
   - **Cloud URL:** `registration.tcs.taranawireless.com:443`.
   - **NTP:** the default pool is fine. The field can't be blank, but the BN uses GPS for time.
   - **Install parameters:** tilt, height above ground, height uncertainty, and azimuth (true
     north, clockwise). A professional installer or the operator must enter and verify the
     height. CBRS won't get a grant without these.
3. Confirm the BN reaches TCS: **the hostname turns green** at the top of the local UI.
4. Leave the radio **muted** until the BN is mounted. Radios ship muted.
5. In the lab the BN won't transmit without GPS lock. Put it near a window, or ask Tarana
   Support for a workaround.

## 5. Mounting and aiming

- **Pole size:** 60.3–101.6 mm (2⅜–4 in) uses the 80 mm bolts; 101.6–127 mm (4–5 in)
  uses the 120 mm bolts.
- **Torque every bolt set in three passes:** 6 N·m, then 10, then 15 N·m (11 lbf·ft).
  - Pole bolts in sequence 1-2-3-4.
  - BN-to-bracket bolts (M8 × 25) the same way.
  - Wedge-lock washers go on the outside of the bracket, never between the BN and the bracket.
- **Orientation:** radome facing down, fins up, ports toward you. Use the lifting eye (max
  45 kg / 100 lb).
- **Set azimuth before tilt.** Doing tilt first makes the tilt torque inaccurate, and the
  mount can creep after thermal cycling, which means another climb.
  - Azimuth range is 60°.
  - Tilt range is ±20°, set with a digital level accurate to better than 0.2°.
  - Torque the three M8 × 180 bolts clockwise, 6 → 10 → 15 N·m.
- Take tilt from the RF plan. Remember the G1 BN-3's −3.5° electrical tilt.
- **Ground last**, after aiming and the final torque:
  - use the supplied lug and two M6 screws at 6 N·m;
  - use 6 AWG wire;
  - route the wire clear of the adjustment hardware.

## 6. Field bring-up

1. Mount, aim, connect the data port, connect the pre-built power run, then ground.
2. **Boot takes 5–7 minutes**, and the LEDs cycle through boot.
3. In TCS (`https://portal.tcs.taranawireless.com`), go to Devices → BN. An online BN shows its
   **serial in blue**.
   - **If it isn't listed, check Admin → Network Configuration → "BN Devices: Unassigned".** An
     unassigned online BN doesn't appear in Devices.
   - If it isn't there either, check DNS on the BN and the firewall (§ 8).
   - If it's a brand-new serial, it may not be registered yet (`tcs-admin-ops.md` § Onboarding).
4. **Assign it to a sector:** Sector → Add BN Device, pick the serial, set the hostname, Radio
   Tx = Mute. This needs OP Admin. RNs can't attach until the BN is in a sector.
5. Enter or confirm the install parameters on the BN device page (Configuration → Install
   Configuration). Sectors have no azimuth field.
6. **Unmute:** device page → Configuration → Configure Network Parameters → Radio Tx =
   Transmit. This needs NOC Operator or OP Admin.
7. **After registration, change settings in TCS only.** TCS overwrites anything changed in the
   local web UI and raises a `Configuration Mismatch` alarm.

## 7. Good-install checks

| Check | Pass |
|---|---|
| Power | Power LED solid green |
| GPS | Link LED no longer red-blinking ("waiting for GPS lock / spectrum") |
| TCS connection | Hostname green in the local UI; serial blue in TCS |
| Sector | BN no longer under "BN Devices: Unassigned" |
| Install parameters | Lat, long, height AGL, azimuth and tilt all filled in |
| Transmitting | Unmuted; Link LED blinking green (no RNs yet) or solid green (RNs connected) |
| Config | No `Configuration Mismatch` alarm |
| Alarms | None of the "sector about to drop" alarms (the tarana skill's `references/alarms.md`) |

**G1 LED states** (Power / Link / Status):

| State | Power | Link | Status |
|---|---|---|---|
| Starting up (if it lasts more than ~1 min, suspect hardware) | red blink | off | off |
| Boot loader | amber | amber | amber |
| Linux booting | green blink | off | off |
| Radio initializing | green | amber blink | green |
| Waiting for GPS or spectrum | green | red blink | green |
| Calibrating | green | amber | green |
| Up, no RNs | green | green blink | green |
| Up, RNs connected | green | green | green |
| Muted | green | red solid | any |
| Factory reset | amber blink | amber blink | amber blink |

The G2 LED table exists only as an image in the PDF.

## 8. Network rules (G1 guide; assume they apply to G2)

| Rule | Value |
|---|---|
| Firewall, BN → TCS | **443/TCP, 53/UDP, 123/UDP**, plus the TCS hostnames on the allowlist. Software 5.0.38+ also needs `mgmt.tcs.taranawireless.com` (device audit logging) |
| Reserved VLANs (not usable anywhere in the network) | 4092, 4093, 4094 |
| Reserved subnets | 172.27.0.0/18, 10.240.0.0/12 |
| In-band management vs data | Different VLANs and different subnets |
| OOB (MGMT) | Optional, its own subnet, can't be tagged |
| DHCP | In-band or OOB, never both |
| In-band default | 192.168.11.2, data VLAN 2000 |

- **IPv6 management:** needs software 3.2xx+, and dual stack works. The tunnel to TCS stays on
  whichever address family brought it up.
- **Switch the BN between IPv4 and IPv6 locally, through the BN's own web UI.** Doing it
  through the TCS proxy can drop the tunnel and strand the BN.

## 9. G1 → G2 migration

Prerequisite: **every RN and G1 BN on 4.021.000 or later, upgrading the RNs first.** The
current GA, **5.0.38** (2026-10), is one release for G1 BNs, G2 BNs and all RNs, and every G1/G2
BN and RN version from 4.0 up interoperates with it, so upgrade to 5.0.38 rather than 4.021. The
portal's own 4.021 page calls that release "not recommended for G1"; see § 10.

1. In TCS, create a new cell under the same site with Band = **Multiband**, then a new
   sector in it.
2. Add the G2 BN to that sector, **muted**.
3. Set its carriers:
   - **CBRS:** C0 and C1, with the same preferred frequencies as the old sector.
   - **5 GHz:** U-NII-3.
   - **6 GHz:** AFC, matching the old preferred frequencies.
4. Install the G2. Once it connects with GPS, TCS assigns its Planning ID.
5. Point each RN's primary BN at the G2. Set it in TCS (API equivalent
   `PATCH /v3/network/radios/{sn}` with `primaryBn`; the migration doc shows v2). Or wait 8 hours for automatic primary-BN
   assignment, if that's enabled.
6. **Unmute the G2, then mute the G1.** Confirm every RN moved.

The docs give no downtime figure. RNs drop between the G1 mute and joining the G2, so
schedule a window. G1 5 GHz RNs only connect if the G2 has U-NII-3 carriers. Check the
compatibility matrix in the G2 PDF before you migrate a 5 GHz sector.

### From another vendor (Cambium, Ubiquiti)

Tarana's sequence for moving a sector off other gear [Migrating to a Tarana Network, 2022]:
spectrum-scan at the BN's exact mount position; install the BN on spare frequencies (a BN's
carriers needn't be adjacent); swap each subscriber's CPE for an RN, which means new power
(the Tarana PoE injector) and possibly new cabling at every house; retire the old AP once its
subscribers are moved; then optionally move the BN onto the old AP's frequencies. Keep the BN
2–3 m from other transmitters both vertically and horizontally (horizontal helps more), and
don't point it the same way as nearby same-band radios. ABIC cancels interferers up to about
10 dB stronger than the wanted signal, but not ones in line with the link.

## 10. Source conflicts

| Topic | Conflict | Do this |
|---|---|---|
| **G2 power pinout** | The pin table says pin 1 = −48 VDC; the lab diagram says pin 2. The pin description assumes "radome facing upward", but the mount is radome down. The G2 Local BN Power Supply Guide (2025-12-19) agrees with the lab diagram: −54 VDC on pin 2, radio reference ground on pin 1 | **Meter the connector before you energize it**; expect −V on pin 2 |
| G1 power pins | The install guides: pin 4 = −48 VDC, pin 1 = reference ground. The portal's BN/RN Installation Checklist (Jan 2026): pin 1 = line, pin 4 = return | Follow the Harting cable colors and meter it; the BN has reverse-polarity protection, so a swap won't damage it but won't power it either |
| G1 wire colors | The diagram's PSU lead colors (−54 V on black) vs the Harting cable (−48 V on red) | Follow the Harting cable colors at the BN; meter the PSU side |
| Supply voltage | "−48 VDC required" vs "nominal −54 VDC" vs a 54 V PSU | Any of these is fine; the hard limit is 60 VDC max and 40 VDC min to boot |
| SPD count | "Two SPDs required" vs a three-SPD pre-assembly list | Two is the warranty minimum |
| Ground wire | 6 AWG (13 mm²) vs 6 AWG (16 mm²) vs "4–6 AWG" | 6 AWG or heavier |
| Network rules | Reserved VLANs, subnets and firewall ports appear only in the G1 guide | Apply them to G2 |
| Minimum software | G2 guide: 4.0+. Migration doc: 4.021.000+. The 4.021 portal page: "required for G2 BNs and RNs only, not recommended for G1" | Use 5.0.38 (G1 and G2 both) for migrations |
| Downgrades | — | Upgrade and downgrade through TCS only, which enforces compatibility. A G1 BN-3 (30-0141-001 rev 6.0+) downgraded below 4.0xx from its own web UI fails to boot. A G2 BN refuses to go below 4.34x [5.0.38 notes] |
