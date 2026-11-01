# Planning and spectrum

Covers site and cell design, network profiles, frequency planning, coexistence, and what each
band requires from a regulatory point of view. Sources are given in brackets.

- **Planning guides** (Network Planning and Deployment Guide, Network Planning Overview,
  5-6 GHz Compatibility): undated and written for G1.
- **6 GHz 4-Carrier app note**: v1.2, 2026-05.
- **TCS Admin Guide**: v1.15, 2026-08.

Contents: 1 Hardware limits · 2 Hierarchy design · 3 Network profiles · 4 Cell and sector
design · 5 Frequencies and carriers · 6 Coexistence · 7 RF modeling · 8 CBRS · 9 6 GHz AFC ·
10 5 GHz · 11 Validation thresholds · 12 Source conflicts

## 1. Hardware limits

| | G1 BN | G2 BN |
|---|---|---|
| Models | BN-3 (CBRS), BN-5, BN-6: one band each | BN-3+6 (`G2BNF356900`): 3 GHz + 6 GHz multiband |
| RNs per BN / per cell | 209 / 836; a G1 BN on 5.0.38+ takes 256 connections | 256 / 1,024 today. The data sheet lists 512 / 2,048 "with future software release"; 5.0.38 doesn't enable it (§ 12) |
| Antennas / spatial streams | 16 / 6 | 32 / 8 |
| Carriers | 2×40 MHz (a G1 6 GHz BN on software 2.0+ can run 4 carriers) | Always 4 carriers |
| Minimum software | — | 4.0; hardware-enforced 4.34x on part numbers 30-0196-001 (rev 8.15 and lower) and 30-0257-001, which refuse to downgrade below it |
| 5 GHz bands | BN-5: U-NII-1, U-NII-3 (and U-NII-4) | U-NII-3 (and U-NII-4) only, no U-NII-1 |
| Power (typical at 55 °C) | 275 W | 420 W |
| Power input | −48 VDC typical, −44 to −58 VDC operating | Same |
| Weight / size (H×W×D) | 42 lb (19 kg); 16.6 × 21.2 × 4.7–5.1 in | 48.6 lb (22 kg); 19 × 24.5 × 6 in (483 × 622 × 152 mm) |
| Max Ethernet MTU | 2,048 bytes, 1,792 on 5.0.38+ | 1,792 bytes |
| Peak aggregate PHY per BN / cell | 2.4 / 9.6 Gbps (3.2 / 12.8 in 6 GHz 4-carrier mode) | 6.4 / 25.6 Gbps |

Source for the rows above: ngFWA Data Sheet (rev 260409) and 5.0.38 release notes (2026-10),
both from the support portal, read 2026-10-27. G2 BN mount takes 2.375–5 in OD pole; it's IP67.

RN models: RN-3 (CBRS), RN-5, RN-6, RNv-6 (value 6 GHz, narrow ~15° azimuth beam),
RNm-3+6 (multiband, `GX-RN8356900`, 50 W, works with every G1 and G2 BN). RN-6 and RNv-6
only use U-NII-3/4 in 5 GHz. Every RN is 2×2 MIMO; aggregate is 800 Mbps on 2 carriers and
1.6 Gbps on 4 [Data Sheet]. The docs give no planning rule of thumb for RNs per BN beyond the hard
limits above.

## 2. Hierarchy design

Operator → Region → Market → Site → Cell → Sector [Admin Guide].

| Level | What it holds | Limits |
|---|---|---|
| Region | Regulatory domain and country. These limit which frequencies and transmit power the sectors under it can use | none |
| Market | Network profile | at least one Market is needed |
| Site | One vertical asset at one lat/long | none |
| Cell | Band (Multiband / 3 / 5 / 6 GHz) and network profile. **The band can't be changed later**: delete and recreate the cell | 4 per site |
| Sector | One BN and its RNs | 4 per cell |

For InfoWest naming see `infowest-standards.md`.

## 3. Network profiles (NP)

Only NP1, NP2, NP5 and NP6 exist [Admin Guide].

| NP | Max range | DL:UL symbols | Peak link rate DL/UL, 2-carrier | 4-carrier |
|---|---|---|---|---|
| 1 | 15 km | 36:8 (4.5:1) | 641 / 143 Mbps | — |
| 2 | **30 km** | 32:8 (4:1) | 570 / 143 | — |
| 5 | 15 km | 32:12 (2.67:1) | 570 / 214 | — |
| 6 | 15 km | 28:16 (1.75:1) | 499 / 285 | 998 / 570 |

Rate source: Custom SLA app note. NP5 and NP6 need device software 0.975+.

- **BNs must share an NP if they can hear each other** on the same or overlapping
  frequencies. This includes every BN in the same band on one tower, even on different
  channels. A sector transmitting while its neighbour receives causes interference that
  beamforming can't cancel [Planning Guide; Admin Guide].
- Use NP6 for 4-carrier mode. The RN's data port is 1 Gbps, so other NPs only lose uplink
  [Custom SLA app note].
- **Co-locating with CBRS LTE:** the standard OnGo LTE TDD frame (type 2, SSF 7) is only
  compatible with NP1 and NP2. At a site shared with CBRS LTE, NP5 and NP6 are out [Planning
  Guide, CBRS].

## 4. Cell and sector design

| Rule | Source |
|---|---|
| A typical cell is 3 or 4 sectors. With frequency reuse k=1 prefer 3 sectors (120° apart); with k=2 use 4 | Planning Guide § Cell Design |
| For coverage planning, assume each sector covers a 90° arc out to the NP's range | Admin Guide § Sector |
| Spread RNs at least **45°** across a BN's field of view. RNs bunched within 15° lose a third of capacity (2 spatial streams); within 30°, about 4 streams | Planning Guide § Azimuthal Diversity |
| Keep cell overlap small. Nested cells aren't recommended; if you need them, use different frequencies or bands | Planning Guide |
| Don't serve closely spaced RNs from different BNs pointing the same way (co-linear beam squint). Rotate the cell so sector edges miss dense RN clusters | Planning Guide |
| Prefer nearer, lower towers to one distant high site (more spatial separation, less interference, especially at 5/6 GHz). Exception: extra height to clear dense foliage | Planning Guide § BN Height |
| More than one cell at a site: put the cells on different bands, and keep them at least **4 m** apart vertically (a 4th cell needs the vertical separation) | Admin Guide § Cell |
| RN uplink tilt is usually +2° to +5°; the RN's field of view is 55° and it only beamforms horizontally | Planning Guide § Azimuth Versus Tilt |

**Planning IDs** (`set.cell.sector`, e.g. `1.3.2`): TCS calculates them and they can't be
edited. There are 576 possible IDs. Duplicate IDs in one area cause slow RN searches,
calibration problems and RNs joining the wrong BN. **Tarana pre-assigns the distribution by
geography; open a Tarana Support ticket** to get proper IDs for a new area [Admin Guide §
Planning Metrics]. A replacement BN in the same sector keeps the original's Planning ID.

## 5. Frequencies and carriers

- k=1 needs 80 MHz for 2 carriers (2×40); k=2 needs 160 MHz. In 4-carrier mode it's 160 MHz
  (k=1) or 320 MHz (k=2). With enough clean spectrum, use k=2, especially between adjacent
  BNs on the same tower [Planning Guide § Bandwidth].
- On 6 GHz, put a BN's carriers in different U-NII bands (e.g. one in U-NII-5, one in
  U-NII-7). Two carriers in the same U-NII band lose about 3 dB of power. Maximum EIRP is
  53 dBm per 40 MHz carrier on CBRS and 36 dBm under AFC [RN performance KB, Nov 2025].
- RNs 60° or more off a BN's boresight lose significant gain; plan sector edges away from
  them [RN performance KB].
- **G2 carrier slots:** CBRS only on carriers C0 and C1, with at most 2 CBRS carriers;
  U-NII-3/5/7 on any carrier. The default is 2 CBRS + 2 × 6 GHz [4-Carrier app note].
- G2 band mix by link type [4-Carrier app note]:

  | Mix | Use when |
  |---|---|
  | 6666 | Mostly line-of-sight, little foliage |
  | 3666 | A few obstructed links |
  | 3366 | Heavier foliage, most links obstructed, or longer links (3 GHz reaches further and penetrates better) |

- 4-carrier mode costs 9–12 dB of system gain on G1 when both ends run it (6 dB if only the
  BN does). G2 has no BN-side loss, and an RNm loses 3 dB. Keep 4-carrier links under about
  **2.5 km** for full gigabit. For coverage at plan speeds like 100/20, 2-carrier can be the
  better choice [4-Carrier app note; Planning Guide § x2].
- When an RN joins in 4-carrier mode, depending on its software [4-Carrier app note]:

  | RN software | Needs |
  |---|---|
  | 2.0 to <4.0 | Search metric ≥13 on any one carrier |
  | 4.0 to <4.3 | ≥17 on all four carriers |
  | 4.3+ | ≥17 on at least three carriers |

  An RNm stays on 4 carriers until its radio is reset.
- Changing a sector between 2 and 4 carriers resets the BN radio, and every RN drops
  [Admin Guide § Sector].
- **US bands:** U-NII-3 (5.725–5.850), U-NII-5 (5.925–6.425) and U-NII-7 (6.525–6.875) are
  allowed. **U-NII-4 and U-NII-6 are not supported for Tarana outdoor use in the US**, even though the 4-carrier note
  lists U-NII-4 as a carrier option. 5 GHz and 6 GHz Tarana gear only interoperates in U-NII-3.
- BN transmit power is 0–30 dBm, default 30. Leave it at 30 [Admin Guide].
- **The spectrum analyzer in the BN web UI mutes the radio and drops every RN.** It can't run
  in 4-carrier mode [Admin Guide § BN Web UI Diagnostics].

## 6. Coexistence

| Situation | Guidance [Planning Guide § Base Node Frequency Selection] |
|---|---|
| Same or overlapping frequency as another vendor's gear on the same tower | Not recommended; the degradation "could be severe" |
| Adjacent channel | Not interference-free: consider power, frequency and timing |
| CBRS next to CBRS LTE or C-band base stations | Sync the frame timing. Set the cell's **Frame Alignment Offset**, starting at **2775 µs** (CBRS only, software 0.977+, set automatically for new operators). Don't share frequencies |
| Unlicensed 5/6 GHz | No common sync. Avoid same-frequency radios on the tower; if you can't, keep their antennas out of the BN's azimuth and maximize separation (horizontal separation helps more than vertical) |
| Interferer co-linear with an RN or the BN | Beamforming can't null it. Change frequency, azimuth or tilt, or the separation |

Before choosing frequencies, survey nearby transmitters at the BN location. Which way an
interferer points matters more than how strong it is.

## 7. RF modeling

- **Margins** [Planning Guide § Heatmap RSSI]:

  | Band | Fade margin | Interference margin (rural / suburban / urban) |
  |---|---|---|
  | CBRS | 3 dB | 2 / 3 / 5 dB |
  | 5 GHz | 3 dB | 3 / 5 / 8 dB |
  | 6 GHz | 3 dB | 1 / 2 / 3 dB |
  | 6 GHz 4-carrier | 4 dB | 2 / 3 / 5 dB |

- Maximum antenna gain for planning tools: 18.5 dB (CBRS), 21.9 dB (5 GHz), 18.9 dB (6 GHz).
- RSSI and path-loss thresholds come from Tarana's "Network Planner Resources" spreadsheet and
  MAPL table. Neither is in the docs here; ask Tarana for the current version.
- **Tools:** Tarana recommends Siradel Bloonet Planner in the US and HTZ internationally. Also
  listed: TowerCoverage, Atoll, PathLoss, EDX, Planet and others.
- **Terrain data resolution:**
  - service-availability predictions need 1–2 m data;
  - network planning needs 10 m;
  - RFP-level work can use 30 m rural.
- TCS accepts a sector heatmap upload as `.kmz` (OP Admin or Network Administrator).

## 8. CBRS (3 GHz, US only)

**Federated Wireless is the SAS for any new CBRS deployment.** Google SAS stopped taking new
customers and deployments on 2026-06-10 and shuts down fully on 2027-06-10. Federated Wireless
is the only other SAS Tarana has validated. Source: Tarana support-portal notice, read 2026-10-13.

- **Account:** the operator opens the Federated Wireless account itself
  (`fw_opstco@federatedwireless.com`).
- **Migration:** Tarana exports any existing Google SAS registrations and re-registers them
  under Federated Wireless through TCS.
- **Stale docs:** the Admin Guide and the BN guides still list "Google or Federated Wireless".

| Step | Who | Where |
|---|---|---|
| 1. The installer is a **CPI** (Certified Professional Installer): CPI ID plus a `.p12` certificate uploaded to their TCS profile. First and last name must match the certificate | Each CPI user | TCS → User Profile → Edit Profile |
| 2. **FCC OR-ID** and SAS provider set on the operator. A Region can override it, but only on your own while the region has no devices; otherwise contact Support | OP Admin | Admin → Network Configuration → Operator → Edit → CBRS |
| 2b. Region-level CPI ID 1 / CPI ID 2 (release 2026-08-17). ID 2 takes over if ID 1 expires; a CPI ID set on the device overrides the region | OP Admin | Region → Edit |
| 3. **Install parameters on every device**: lat, long, height AGL, azimuth (true north), tilt. "The SAS does not grant any spectrum without" them | Installer | BN web UI or mobile app |

- BNs and RNs are **Category B CBSDs** (FCC Part 96). A Category B device must also report
  antenna gain, beamwidth, azimuth, tilt and outdoor-only status.
- **An RN missing any of the five install parameters stays stuck in "Acquiring Spectrum".**
  An RN without a CPI ID can look connected ("constraint mode") but has no grant and raises
  `CPI ID Missing`.
- A tech who isn't a CPI enters `ENTER CPI-ID from TCS`. TCS then holds the device until a
  NOC Operator or OP Admin adds the CPI ID and install parameters.
- CPI certificates expire, and TCS sends a reminder. Deleting a CPI user keeps existing
  grants, but new registrations need a new CPI user.
- A webhook "radio carrier down/up" event means the SAS grant was suspended or restored, not a
  hardware fault. Reacquiring spectrum and removing a device from TCS both affect service:
  removing a device gives up its grant.

## 9. 6 GHz (AFC)

- Required by the FCC. The AFC provider is set on the Operator. These docs don't name the
  providers (KB `Configure-or-Change-the-AFC-Provider-in-TCS` is unread).
- AFC chooses the highest allowed power first, then the lowest frequency. Steer it with
  Preferred and Exclude frequency lists on the sector. Excluding a frequency that's in use
  gives it up, and RNs drop until new frequencies are acquired.
- **Height and height uncertainty must be entered and verified by a professional installer
  or the operator** (BN). 6 GHz RNs get lat/long from their own GPS; the installer enters
  height uncertainty.
- The TCS map's AFC Spectrum Availability widget shows the available EIRP for each frequency
  at a given lat/long/height. Use it before committing to a site.

## 10. 5 GHz

There's no spectrum acquisition step, and RN location fields are optional (they're only used
for the map). In ETSI regions, a carrier going down can mean radar was detected.

**AIP (air interface protocol):** software 1.2+ supports v0 and v1, and v1 isn't backward
compatible. Upgrade the RNs to 1.2+ before moving the BN to v1. Changing it needs OP Admin.

## 11. Validation thresholds (after RNs are on)

| Metric | Target | Source |
|---|---|---|
| INR max per carrier | ≤40 dB | Planning Guide § Interference |
| SINR (with traffic flowing) | ≥20 dB is ideal; ~0 dB is bad | Planning Guide § SINR |
| PER after ARQ | 0–1% OK, 1–10% degraded, >10% detrimental | KPI KB |
| Path loss | Above the free-space value means an obstruction | Planning Guide |
| Sensitivity loss | Any non-zero value at the BN means high interference | Planning Guide |

Low uplink SINR across a sector points to interference at the BN. Low downlink SINR on one RN
is local to that RN, and changing the BN's frequency to fix it may hurt the other RNs.
Check each carrier separately.

**Uplink "High Interference" setting:** use it only when all of the following hold. It costs
10 dB of maximum allowable path loss across the whole sector [Admin Guide].

- most RNs have path loss ≤120 dB;
- uplink on the low-path-loss links is below expectations;
- the BN's INR max is above 35 dB.

## 12. Source conflicts

| Topic | Conflict | Do this |
|---|---|---|
| BN tilt sign | Install guides: down = negative. KPI KB: down = positive | Check the sign the device's UI shows before entering a value; CBRS grants depend on it |
| G1 BN-3 electrical downtilt | −3.5° (install guides) vs 3° (KPI KB) | Use the install guide figure for aiming; confirm with Tarana |
| U-NII-4 | Allowed carrier in the 4-carrier note; not FCC-allowed in the install guides. The 2026 data sheet lists it for BN-5, BN-6, G2 and RNs with "operators need an STA from the FCC" | Don't plan U-NII-4 unless InfoWest holds an FCC STA for it |
| Who sets Set ID / Cell ID | KPI KB: admins can customize them. Admin Guide: calculated, not editable | Ask Tarana Support for Planning IDs |
| SAS providers | Docs: Google or Federated. Tarana notice: Google shutting down | Federated Wireless |
| G2 RN compatibility | The migration doc says every RN works with G2; the G2 guide's matrix has "cannot connect" entries | Check the matrix (PDF only) before moving 5 GHz sectors |
| G2 RNs per BN / per cell | Older docs: 256 / 1,024. G2 launch release (2025-09) and distributor spec pages: 512 / 2,048. Data sheet rev 260409: 256 / 1,024, with 512 / 2,048 "with future software release". 5.0.38 (2026-10) doesn't mention it | Plan on 256 per G2 BN until a release note enables 512 |
