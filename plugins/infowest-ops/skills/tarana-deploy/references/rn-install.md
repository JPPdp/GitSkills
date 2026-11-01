# RN installation, alignment and commissioning

Sources:
- **RN Install Guide** (18-0027-001): the cover says Rev 1.9 (2026-08-07); the footers say
  Rev 1.15.
- **Mobile Installation App Guide:** v2.4, 2026-02.
- **KB articles:** Primary BN, Pre-Provisioning, Configure RN SLA Profiles (2026-02), KPI
  Reference (2025-12), MAC-Table alarm.

Contents: 1 Hardware and power · 2 Cabling and grounding · 3 Mounting and placement ·
4 Mobile app setup · 5 Install workflow · 6 Alignment · 7 Primary BN · 8 Commissioning
(SLA, VLAN, pre-provisioning) · 9 Troubleshooting · 10 Source conflicts

## 1. Hardware and power

| Model | Part number(s) | Band | FCC RF exposure distance | FCC requires professional install |
|---|---|---|---|---|
| RNm-3+6 | GXRN8356900 | 3 + 6 GHz | 66 cm | yes |
| RNv-6 | G1RN6AHI042 | 6 GHz, **15° azimuth beam** | 58 cm | no |
| RN-6 | G1RN6AHB012 | 6 GHz | 44 cm | no |
| RN-5 | G1-RN5ASI002 / G1RN5ASI012 / G1RN5AHB012 | 5 GHz | 46 / 95 / 63 cm | yes / yes / no |
| RN-3 | G1-RN3ASI001 / G1RN3AHB012 | 3 GHz CBRS | 63 / 80 cm | yes (CBRS also needs a CPI) |

- **In the box:**
  - RN;
  - PoE injector (40–60 VDC, 1.5 A, indoor −10 to +40 °C);
  - cord grip.

  The mounting kit comes separately: bracket, 4 × M5 screws, 2 worm-gear clamps.
- **Use only Tarana-approved PoE injectors:**
  - 44-0016-001 (Comlii GO566-500-120);
  - 44-0027-001 (Phihong POE60U-1BTE);
  - 44-0037-001 (Phihong POE60U-BTA), **for RNv-6 and RNm-3+6 only**.

  A local power cord may be needed.
- **The RN is Gigabit only and won't negotiate down.** The injector's LAN port has to connect
  to a Gigabit device. A 10/100 router or port will not link.
- **Router, not switch:** TCS raises an informational `MAC Table Threshold Exceeded` alarm
  when more than **11** MAC addresses are behind one RN. A customer with a flat switched
  network will trip it, so put a router behind the RN.
- **Boot:** 3–5 minutes after power-up.

## 2. Cabling and grounding

| Item | Requirement |
|---|---|
| Cable | Shielded, outdoor-rated, with shielded RJ-45s end to end. Cat5e/6 for runs under 30 m outside; **Cat6 above 30 m** |
| Max run | **G1 RNs: 100 m (328 ft). G2 RNs (RNm-3+6): 75 m (246 ft)**, RN to injector. This is the only limit on where the RN can go [Installation Checklist KB, Jan 2026] |
| Test | Terminate, then test with a PoE tester before connecting |
| Surge protection | Two SPDs (≥8000 V, shielded, bonded to ground): one at the RN, one at the building entry |
| Ground wire | ≥12 AWG solid on short runs, **≥10 AWG solid** on long runs (the diagram says ≥10 AWG everywhere). Run it to the building ground electrode (rod or water pipe); total resistance **<0.3 Ω** |
| Torque | Ground ring 6 N·m. Cord grip body 4.5–5.1 N·m, sealing nut 5.6–6.2 N·m |
| Entry | Strain relief, minimum bend radius, IP65/67 sealant, drip loop |

- **Lightning damage isn't covered by warranty.** In lightning-prone areas, mount the RN below
  the roofline, not on a mast above it.
- The ground wire and the cable shield form two parallel ground paths, which is why the cable
  must be shielded.
- Install guide references: NEC/NFPA 70 Articles 250 and 810.

## 3. Mounting and placement

- **Wall:** use fasteners rated for **23 kg (50 lb)**, at the bracket corners. Don't enlarge
  the holes.
- **Pole:** 38.1–63.5 mm (1.5–2.5 in). Worm-gear clamps at **4.5–5.1 N·m; don't exceed
  that**.
- **Clear view:** nothing significant in front of the radome.
- **RF exposure:** keep people outside the exposure distance (§ 1).
- **If the signal is weak, try these before committing** (no fixed order):
  1. Raise the RN. On long links small angle changes do little; height gets the path over
     obstructions.
  2. Move it somewhere else on the building, staying within the cable limit (100 m G1, 75 m G2).
  3. Increase tilt to catch a diffracted signal (within the FCC limit).
  4. Swing azimuth to catch a reflection off a building or terrain.
- Tarana's definitions: LoS = innermost Fresnel zone clear; nLoS = partly blocked; NLoS =
  fully blocked. Tarana supports nLoS and NLoS links.

## 4. Mobile app setup

| Need | Detail |
|---|---|
| TCS role | **Radio Installer**, added by an OP Admin. It can only install RNs and see nearby BNs |
| Login | MFA (TOTP), SSO, or a legacy username and password |
| Phone | iOS 14+ / Android 7+, screen ≥6 in, **must accept a static IP** on Wi-Fi or Ethernet |
| Phone IP | **169.254.100.10/24** (link-local). On Android you may need to turn mobile data off before you can set it |
| Wired kit | USB-C or Lightning to Gigabit Ethernet (USB 3.0 throughout), an 802.3bt PoE source, two outdoor Cat5e cables with the boot removed at the RN end |
| Wireless kit | A battery PoE kit such as LinkTech PowerLINK bt/bt+, pre-configured for the RN's native subnet |
| Minimum software | RN and BN 1.2+ |

**Before leaving the office** (needs good Wi-Fi):
1. Update the app.
2. **Download the RN software images (100+ MB)**, because RNs often ship with old software.
3. **Save the map** for the install area: a 100 × 100 mi tile, 150–200 MB.

## 5. Install workflow (app)

1. Connect the phone to the RN, wired or through the kit's Wi-Fi, and tap **Install RN**. The
   RF LED lights when the app reaches the RN.
2. **Edit Config.** Hold the phone against the RN for the angle readings.

   | Field | Notes |
   |---|---|
   | Hostname | **No subscriber PII** (no names or phone numbers). Defaults to the serial. InfoWest's convention is pending |
   | Operator ID | Filled in automatically. An RN only joins BNs with the same Operator ID |
   | Primary BN | The **Planning ID** of the target BN, from the TCS device list. The app adds that BN's frequencies to Preferred Frequencies |
   | Lat/long | From the phone's GPS. Not needed for 6 GHz (the RN has its own GPS) |
   | Azimuth / tilt | Phone against the back of the RN for azimuth, against its face for tilt |
   | CPI ID | Filled in for CPI users. Anyone else types `ENTER CPI-ID from TCS` and the NOC completes it |
   | Height uncertainty | 6 GHz only |

3. Pick a primary BN, or use **Restart BN Search**. Results are ordered by Search Metric.
4. States go **Searching → Calibrating → Acquire Spectrum → Connected**.
   - Acquire Spectrum is the SAS grant on 3 GHz; 5 GHz skips it.
   - **Don't touch the RN while it's calibrating.**
   - The alignment score only appears once it's Connected.
5. **Get the alignment score as high as possible (≥10 minimum), then run the traffic test.**
   The docs give no pass/fail speed. InfoWest's threshold is part of the pending install
   checklist.
6. **Finish Install.** Swap the install kit for the customer's injector, then connect the
   injector LAN to the customer's router.
7. **Confirm in TCS**, from a connection that isn't through the RN: Devices → List → RN shows
   the serial with a **blue dot**.
8. **Commission it** (§ 8) and record a speed-test baseline. The Admin Guide calls a baseline
   on every new RN best practice ("Mark New Result as Baseline").

## 6. Alignment

- **Alignment score:** a 0–30 dial. Below 10 is unsuitable, **10 is the minimum
  recommended**, and **20+ is the target** [RN Setup KB]. The RN performance KB calls 12 or
  below a poor install, so a 10–12 link is a candidate for a revisit. On 5.0.38+ the app and
  device UI also show an estimated downlink throughput range for the current position, from
  the RN's reported path loss; it's a guide, not a guarantee.
- **Software 5.x:** the RN device UI redirects HTTP to HTTPS (port 443) and the option to
  disable port 80 is gone. Update the mobile install app to a version that supports HTTPS
  before upgrading RNs to 5.x, or the app can't reach them.
- **Tilt matters more than azimuth.** The RN beamforms only horizontally, so vertical
  alignment is physical.
  - Typical 3 dB beams: 58–66° horizontal, 12–18° vertical.
  - **RNv-6 exception:** its horizontal beam is only ~15°, so azimuth is critical too.
- **FCC tilt limit:** +12° up to −5° down. Measure it **with a digital level on the RN**,
  never off the pole or wall.
- **RN-6 / RNv-6 alignment LEDs** (on the bottom, by the Ethernet port):
  - score 4–9: one amber LED walking across;
  - **10: LED1 steady amber**;
  - 11: LED1 green;
  - then about one LED step per 2 points;
  - 28–30: all six green.
- **RNm:** the score uses the 6 GHz antenna (the narrower beam).
- Link metrics (path loss, SINR, RSSI per carrier, RF range vs LoS distance) have **no numeric
  targets in Tarana's RN docs.** `planning-and-spectrum.md` § Validation thresholds gives the
  only figures: SINR ≥20 dB, INR ≤40 dB, PER ≤1%.

## 7. Primary BN

| Behavior | Detail |
|---|---|
| Default | **Off.** Enabled on the operator or per sector (OP Admin) |
| Auto-assign | Once enabled, TCS makes the current BN primary after **8 hours** connected |
| Search | The RN tries its primary first; if it can't find it, it does a full search |
| Hold-off before re-searching | Connect immediately, or wait 5/10/**15 (recommended)**/20 min, or never. **Set it above 12 min** so RNs ride through a BN upgrade (up to 12 min) |
| Auto reboot | An RN that's been disconnected for 30 min reboots itself |
| Removing it | Comes straight back while auto-assign is on. Turn the feature off for that sector to stop it |
| Software | RN 0.980+ (older RNs ignore it) |
| Off-primary indicator | Yellow circle next to the sector BN in the device list |

- **Change one RN:** device page → More → Configure Primary BN → the BN's AZ0 serial or
  hostname → then More → Connect to Primary BN. In bulk, select the RNs in the list view.
- **A full re-search affects service:** Reconnect To Network, or Search for BNs in the RN web
  UI.

## 8. Commissioning

- **SLA:**
  - **Set it at install.** A new RN runs uncapped for **5 days**; if nobody has set an SLA by
    then, TCS sets it to **`sla-100`** (event text: "Device updated through NB API. SLA
    Profile: sla-100").
  - The operator can opt out or choose a different post-install SLA: Support Portal → Assets
    & Licenses → License Dashboard → Manage RN SLA.
  - InfoWest's SLA ↔ Sonar plan mapping is pending (`infowest-standards.md`).
- **Built-in SLAs:** Min SLA (1 Mbps), `sla-<Mbps>` (symmetric), Max SLA (unlimited).
  Changes apply immediately, with no reboot.
- **Speed above 100 Mbps:** an RN set above 100 Mbps needs a Speed Unlock Key (perpetual and
  transferable). Source: the 2023 licensing guide; confirm the current terms with Tarana.
- **Custom SLAs:** DL 10–1000 Mbps, UL 10–550 Mbps, software 3.0+. Network Administrator or
  OP Admin creates them. The real ceiling is the sector's network profile.
- **Data VLAN:** an optional per-RN VLAN that replaces the BN's data VLAN for that RN on the
  BN uplink. The RN itself never tags or untags. See `vlans.md`.
- **Pre-provisioning (zero-touch):** set hostname, SLA and VLAN by API before the install.
  - The RN applies them 2–5 minutes after it first reaches TCS.
  - The serial must already be in TCS inventory.
  - API equivalent: `PATCH /v3/network/radios/{sn}` (the tarana skill's `references/tcs-api.md`).
    The KB article's v2 call and `device-status` endpoint are out of date.

## 9. Troubleshooting (as documented)

| Symptom | Cause / action |
|---|---|
| Can't log in to the app | Wrong credentials, or missing the Radio Installer role |
| No link to the customer's router | Router port isn't Gigabit |
| CBRS RN stuck at Acquiring Spectrum | Missing lat, long, height AGL, azimuth or tilt; or no CPI ID |
| Slow search, wrong BN, calibration problems | Duplicate Planning IDs nearby (Tarana Support), or a wrong primary BN (15-min hold-off) |
| RN never shows in TCS | Operator ID mismatch (check the RN web UI → Setup); or the BN hasn't heard a heartbeat yet (sent every 30 s) |
| Speed dropped to 100 Mbps about 5 days after install | Post-install SLA |
| CBRS RN registers in a loop, never gets a grant | Longitude entered without its minus sign puts the RN in China and the SAS rejects it every time [CBRS Configuration KB] |
| RN can't join; "Network Entry Failure" alarm | The sector is at its RN limit (5.0.38+ names capacity as the reason) |
| `quad-to-dual-switchover` alarm | The RN fell back from 4 carriers to 2, halving its rate |
| TCS speed test well above a customer's TCP test | TCS uses UDP and ignores retransmits. A large gap points at packet errors: plot DL/UL PER (0–1% is fine) [RN performance KB] |
| Slow on PPPoE only | MTU; 1492 is the usual PPPoE value |
| Low throughput, link looks fine | Work the RN performance KB order: connected BN, RN/BN coordinates and azimuth, SLA, network profile across the market, 3 GHz frame offset, path-loss swings >3 dB over a week (LOS), INR >40 dB / SINR <20 dB, carrier config, then CPE and QoS |
| `MAC Table Threshold Exceeded` | More than 11 devices behind the RN; informational |
| Alignment score jumps around | Someone adjusted the RN during calibration |
| PER above 10% | RF, interference or alignment |
| Boot plus connect takes a while | 5–7 min is normal (search, select, calibrate) |

## 10. Source conflicts

| Topic | Conflict | Do this |
|---|---|---|
| `sla-min` rate | 1 Mbps (SLA KB 2026-02, Admin Guide) vs 0.5 Mbps (Integration Framework, 2024) | Read the real list in the TCS portal |
| PoE injector for RN-5 | The RN-5 table lists 44-0017-001, which isn't on the approved list. The 2026 data sheet and Installation Checklist resolve it: 44-0017-001 (Comli 48 V) is for G1-RN5ASI012 and for RNs with serials starting S128, S142 or S150; RNs starting S170, S160, S197 or S152 take 44-0027-001 (and also power up on 44-0017-001) | Match the injector to the serial prefix |
| Ground gauge | 12 AWG on short runs vs "≥10 AWG" in the diagram | Use 10 AWG |
| Primary BN identifier | App: Planning ID. Portal: AZ0 serial or hostname | Use whichever the screen in front of you asks for |
| Tilt sign | Install guide and RN Setup KB (Dec 2025): up = + (1.0 = 1° up, −2.0 = 2° down). The KPI KB uses the opposite sign for some BNs | Up = + on RNs; still check the sign the app shows, since CBRS grants depend on it |
| RF LED | "Stable link to BN" (install guide) vs "the app can reach the RN" (app guide) | Don't treat RF green alone as proof of a link |
| Custom SLA count | 20 (app note) vs 200 (Admin Guide v1.15) | Check the live limit |
