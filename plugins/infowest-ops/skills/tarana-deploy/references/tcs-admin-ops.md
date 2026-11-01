# TCS portal administration and day-2 operations

Covers the portal side of a deployment: building the hierarchy, onboarding devices, users
and roles, software upgrades, muting, support, RMA and warranty. The API equivalents are
documented in the tarana skill's `references/tcs-api.md`; Claude doesn't call them.

Sources:
- **TCS Admin Guide:** v1.15, 2026-08-07.
- **Support and Warranty Program Guide:** ©2023, written for G1, so it may be out of date.
- **KB articles:** onboarding, upgrades (2025-01), scheduled upgrades, shared logins,
  hierarchy (2026-02), retailers (2025-01), muting, snapshots (2025-12).
- **Release notes:** TCS to 2026-10-20; device software 5.0.38 (2026-10).
- **App notes:** BN Auto Mute (2024-10).

Contents: 1 Hierarchy · 2 Onboarding devices · 3 Users and roles · 4 Software upgrades ·
5 Muting · 6 Licensing · 7 Support, RMA and warranty · 8 New-site TCS checklist ·
9 Source conflicts

## 1. Hierarchy

Operator → Region → Market → Site → Cell → Sector. There is also a "BN Devices: Unassigned"
folder under the operator.

| Level | Required fields | Notes |
|---|---|---|
| Operator | Name, Operator ID, time zone | **The time zone is used only for the auto-upgrade window, and it's one zone for the whole network.** Also holds the CBRS OR-ID and SAS, the AFC provider, DHCP relay, primary BN, auto-mute, upgrade policy, telemetry, and support access |
| Region | Name, **regulatory domain and country** | Limits the frequency and power choices for every sector under it |
| Market | Name, **network profile** | At least one Market is required |
| Site | Name; lat/long in decimal (marked optional on the form) | **One vertical asset per site** |
| Cell | Name, **band** (Multiband/3/5/6 GHz), network profile, frame offset (CBRS: 2775) | **The band can't be changed after the cell is created.** Max 4 per site. No PII in the name |
| Sector | Name, carrier mode and frequencies, Tx power (leave it at 30 dBm), UL target RSL (leave it on Standard) | Max 4 per cell. One BN per sector. No PII in the name |

- **Name rules:**
  - **Sector:** 1–64 characters from `a-z A-Z 0-9 - _`; no leading or trailing `-`, no `--`;
    no spaces or periods.
  - **Other levels:** the docs don't give rules. The API examples show spaces in Region,
    Market and Site names.
  - InfoWest names are in `infowest-standards.md`.
- **Overrides:**
  - Region can override DHCP relay, CBRS OR-ID (only on its own while the region has no
    devices) and telemetry.
  - Sector can override DHCP relay, primary BN and auto-mute, upgrade policy, multicast, and
    turning telemetry on or off.
  - A device can override port access.
- **Moving a market, site or cell to a new parent** is only possible through the
  API (`change-parent`) and needs OP Admin. There's no downtime, but **its graph history is
  lost**.
- **Deleting an entity unassigns every device under it.** TCS asks for confirmation.
- **Every config change is logged** as an event with the user's email.
- **Display limits:** the Map won't draw an entity with more than 2048 devices, and the device
  list stops at 5000.

## 2. Onboarding devices

1. **Getting serials into TCS:**
   - Normally the distributor's point-of-sale report puts serials in TCS automatically.
   - If the devices arrive first, use **Support Portal → Assets & Licenses → Device
     Registration**: type serials or upload a CSV.
   - **BNs show up under "BN Devices: Unassigned" within 15 minutes.**
   - This only works for stock from an authorized distributor; anything else goes through
     Tarana Support.
2. **Planning IDs:** for a new area, open a Tarana Support ticket. Duplicate Planning IDs
   cause RN search and calibration problems.
3. **Assign the BN:** Sector → **Add BN Device**, pick the serial, set the hostname, Radio Tx
   = Mute. This needs OP Admin.
4. **RNs choose their own BN.** There's no step to assign one; see primary BN in
   `rn-install.md`. An RN must have the same Operator ID as the BN.
5. **Replacing a BN (RMA swap):**
   - Sector → **Change BN Device** → new serial, "Preserve Current BN Config" = Yes, then
     choose Transmit or Mute.
   - The new BN keeps the sector's Planning ID, so RNs that had the old one as primary follow
     it.
6. **Moving or re-using an RN** (TCS 2026-10-20): **Delete RN** (UI, or the northbound API's
   new reset-RN-configuration call, which is newer than the tarana skill's bundled spec
   v1.5.3) clears its config and its **Activation Date**. The date is set again when the RN
   reconnects at its new subscriber, and the "New Device Installed" webhook now fires on that
   change rather than on First Seen Date, which never changes.

Other TCS changes from 2026-08 to 2026-10 worth knowing: BN RF utilization per carrier on
the Performance page; 14-day performance range and per-KPI CSV export; RN list columns for
24-hour peak DL/UL rate and Region through Sector; link-line coverage view on Maps (legacy
Maps removed 2026-10-20); saved event filters; "Toggle Port" renamed "Reset Port".

**Changing the AFC provider** (6 GHz; OP Admin): Network Configuration → Edit → AFC
Configuration → pick the provider → Save. Download the device list and confirm EIRP is on for
every carrier first. Devices re-register at their own interval within 24 hours, not at once;
no outage is expected if devices don't move and both providers use the same incumbent
database. Check per-carrier EIRP and logs after the 24 hours [AFC provider KB, Dec 2025].

## 3. Users and roles

| Action | NOC L1 | NOC Operator | Network Manager | Network Administrator | OP Admin |
|---|---|---|---|---|---|
| View, speed test, DNS lookup | Y | Y | Y | Y | Y |
| Upgrade, snapshot, reboot, set install/network params, primary BN, mute/unmute | | Y | Y | Y | Y |
| Create and configure the network hierarchy and policies | | | Y | Y | Y |
| Custom SLA, software inventory | | | | Y | Y |
| Webhooks, users and roles | | | | | Y |

Plus: **Radio Installer** (mobile app only; sees nearby BNs) and three retailer roles for
wholesale.

- **One login per person.** Tarana's KB is explicit:
  - shared logins overwrite each other's changes;
  - they erase the audit trail;
  - they make it hard to revoke access.
- **Hierarchy profiles** limit a user to particular sites (down to site level), with up to 5
  per user.
  - A Network Manager or Network Administrator restricted to "RNs only" **can still change
    sector settings**, which affects the BN.
  - OP Admin can't be restricted.
- **Security:**
  - Passwords are 8–40 characters and rotate every 6 months.
  - Accounts **inactive for 90 days are disabled** (an OP Admin re-enables them).
  - MFA (TOTP) is one switch for every user.
  - The idle timeout is configurable from 5 to 60 minutes.
- **SSO:** OIDC, set up under Admin → Access Management → Identity Provider. IdP groups map
  to TCS roles. A hierarchy-profile name that doesn't match **blocks the login**.
- **Things you can't do:**
  - change a user's email (delete and re-add the user instead);
  - delete a user whose email has an API key registered.
- **Deleting a CPI user** keeps existing CBRS grants, but new registrations need another CPI.
- **Support access** is set on the operator:
  - **Basic:** Tarana Support can change config.
  - **Advanced:** SSH; off by default.

## 4. Software upgrades

- **Banks:** each device has two active banks plus a factory bank. An upgrade writes the
  standby bank and reboots into it; the old bank is kept as the fallback.
- **Turn on "Upgrade Alternate and Factory Bank"** (Tarana recommends it, release
  2026-07-14). RNs that fell back to an old factory image couldn't rejoin 4.0+ BNs
  (TCC-25621). Upgrading the alternate and factory banks doesn't interrupt service.
- **Impact:**
  - **A BN upgrade drops every RN on it for about 5–10 minutes.** The Primary BN note says up
    to 12 minutes.
  - An RN upgrade only affects that RN.
  - Changing a sector between 2 and 4 carriers also resets the BN radio.
- **Auto-upgrade policy** (Operator → Edit; OP Admin):

  | Setting | Values |
  |---|---|
  | Schedule | Daily or weekly; start time **in the operator's time zone**; duration 0–1440 min |
  | Minimum versions | Separate for G1 BN, G2 BN and RN. Devices below the minimum are upgraded in the window |
  | Email | **8 hours before** (sectors due) and after (results). Also available as webhooks |
  | Sector override | Different minimums for a sector, or auto-upgrade off. **Use this to pilot a release on one sector** |

- **Manual upgrade:** Devices → List → select the devices → Software Install. Or from the
  device page: Install Software. Watch progress under Device Operations. Some versions need an
  intermediate upgrade; check the release notes.
- **Switch Boot Bank:** one device at a time. If a device is running from its factory bank,
  open a Support case.
- The docs don't prescribe a BN-first or RN-first order or a batch size. The exception is
  migrations and AIP v1, which want **RNs first**.
- **Current GA: 5.0.38** (release notes 2026-10). One release covers G1 BNs (`SYS.A3.B10`),
  G2 BNs (`SYS.A4.B10`) and all RNs (`SYS.A3.R10`); every G1/G2 BN and RN version from 4.0 up
  interoperates with it. From 5.0 the version format is Major.Minor.Patch. Support for 3.2xx
  and older ended 2026-09-30. The portal's "Tarana Device Software Latest Update" article
  always holds the current GA notes and binaries.
- **Upgrade and downgrade through TCS**, which enforces compatibility. Hardware floors: G2 BNs
  refuse to go below 4.34x; a G1 BN-3 (30-0141-001 rev 6.0+) downgraded below 4.0xx from its
  own web UI fails to boot. Deprecated versions upgrade through the mobile app or RN web UI
  (path in the release notes appendix).
- **What 5.0.38 changes for operations:**
  - **Hitless spectrum analyzer:** BNs and RNs scan without dropping traffic. TCS support
    was announced for Nov 2026 (not confirmed live as of 2026-11-12); until then the TCS
    analyzer still takes the sector down.
  - **Preferred band per RN**, to move RNs off a crowded carrier pair (usually 3 GHz) onto
    6 GHz; the RN falls back to metric-based selection if that band can't hold a link. TCS
    controls were announced for Nov 2026 (UI and API since TCS 2026-10-20; not confirmed
    live as of 2026-11-12).
  - Per-flow queueing on G1 and G2 BNs, so heavy flows don't starve voice and gaming.
  - SSO login to BN/RN web UIs and the app through TCS roles (devices must be TCS-connected).
  - Link encryption goes AES-128 → AES-256 in the US domain once both BN and RN run 5.0+.
  - Device UI audit logs stream to TCS: allowlist **`mgmt.tcs.taranawireless.com`** (TCS side
    announced for Nov 2026, not confirmed live as of 2026-11-12).
  - **Hardware diagnostics self-test** from the device UI: **900–1200 s of service impact**,
    so run it in a window and reboot the device afterwards.
  - A full sector raises a **"Network Entry Failure"** alarm naming capacity as the reason an
    RN couldn't join. G1 BNs take 256 connections (was 209); G1 BN max MTU drops to 1,792.
  - The TCS proxy device UI is read-only; change config in TCS itself.

## 5. Muting

- **To mute:** BN device page → Configuration → Configure Network Parameters → Radio Tx =
  Mute. Unmute the same way. Needs NOC Operator or above.
- **Muting turns the radio off and immediately disconnects every RN on the sector.** Before
  muting, state the site, the sector and how many RNs are on it, and get confirmation. The
  tarana skill's `references/tcs-api.md` § Blast radius covers the API path.
- Muted time doesn't count against availability, MTTR or MTBD.
- **Muting before tower work:** the docs don't say when to mute for a climb. G2's FCC RF
  exposure distance is 162 cm, so plan on muting any G2 a climber will get close to.
- **Auto-mute:**
  - A BN mutes itself when it **loses GPS lock** (after about 30 minutes of holdover).
  - Optionally it also mutes when **its data port goes down** (any of Data1–3), after a delay.
    The portal offers 5–25 minutes (Admin Guide) or 5–30 minutes (BN Auto Mute app note,
    2024-10); the API accepts 300–1800 s. It's set on the operator, with a sector override,
    by an OP Admin. **Off by default, and it only works with Primary BN enabled**: the toggle
    appears under the Primary BN toggle. When the port comes back the radio unmutes and RNs
    return per the "When Primary-BN comes back online" setting.
  - Either way the sector goes down. Data-port auto-mute is deliberate: it pushes RNs to
    another BN.

## 6. Licensing

- **SMS (Software, Management and Support)** credit is used up each month for each active RN.
  Track it on the Support Portal License Dashboard.
- **Speed Unlock Key:** needed for any RN set above 100 Mbps. Perpetual, and can be moved
  between RNs. Source: the 2023 licensing guide (G1 era); confirm the current terms with
  Tarana.
- **Remaining Capacity** on a BN is how many connections are left before it goes over its
  licence; a negative number means it's already over.
- **Default SLA for new RNs:** Max SLA. Only Tarana Support can change it. This is separate
  from the 5-day post-install SLA, which (unless you opt out) drops RNs with no SLA set to
  `sla-100` (`rn-install.md` § 8).

## 7. Support, RMA and warranty

- **Cases:** use the Support Portal (`support.taranawireless.com`). The 24×7 urgent line is
  +1 800-728-4482.
  - **One issue per case.**
  - Include the model, serial and software version.
  - A case can be reopened within 30 business days.
- **Snapshots:** capture one as soon as possible after the problem, because logs age out.
  - **Online:** device page → More → Capture Snapshot (NOC Operator+), then quote the serial
    and time in the ticket.
  - **Offline:** use the local web UI camera icon. It takes 1–3 minutes and produces a
    `.tgz`; attach it to the ticket.
- **Severity:**

  | Severity | Response | Restore |
  |---|---|---|
  | Urgent | 30 min | 4 h |
  | High | 1 h | 2 business days |
  | Normal | 8 business hours | 5 business days |

  Business hours are 05:00–17:00 Pacific.
- **RMA:** request it in the portal with:
  - the serial;
  - the failure mode;
  - environmental conditions;
  - the diagnostics already done.

  Out of warranty, you pay first. No Fault Found costs **$300**.
- **Warranty:**
  - **BN:** 3 years from first activation or 4 years from shipment, whichever comes first.
  - **RN:** 1 year from activation or 2 years from shipment.
  - Extensions go up to 5 years from activation or 6 from shipment.
  - **Not covered:** lightning, power, ESD, alterations. A BN installed without the two SPDs
    is not eligible.
- **Advance replacement only covers a BN that fails within 30 days of first activation**,
  and the request has to be approved by 3 pm Pacific. Everything else is repair-and-return:
  - a replacement within 30 days of Tarana receiving the unit;
  - the customer pays inbound freight;
  - the customer does the removal and reinstall.

  Keep spare BNs.

## 8. New-site TCS checklist

1. The BN serials are in "BN Devices: Unassigned". If not, use Device Registration (wait up
   to 15 min).
2. Region (correct regulatory domain/country) and Market (network profile from the plan)
   exist.
3. Create the **Site**: Name = the SiteAdmin alias, Description = the SiteAdmin name
   (`infowest-standards.md`), plus its lat/long.
4. Create the **Cell**: band (permanent), network profile (must match overlapping cells), and
   frame offset 2775 if it's CBRS.
5. Create the **Sectors** `BN1`…`BN4`: carrier mode and frequencies, Tx power 30 dBm, UL RSL
   Standard.
6. **Add BN Device** to each sector, muted, with its hostname. Fill in the install
   configuration on each BN's device page.
7. Ask Tarana Support for Planning IDs if this is a new area.
8. For CBRS, check the OR-ID, SAS (Federated Wireless) and CPI coverage.
9. Unmute once the BN is mounted, has GPS lock and shows no alarms.
10. Record a baseline speed test on each new RN.

## 9. Source conflicts

| Topic | Conflict | Do this |
|---|---|---|
| Upgrading the factory bank | Upgrade KB (2025-01): read-only, can't be upgraded. Admin Guide (2026-08) and release notes: an option exists and Tarana recommends it | Follow the newer docs: enable it |
| Retailer Admin and user management | Admin Guide: can't manage users. Retailer KB: can | Check in the tenant |
| Role list | Admin Guide roles table: 5 roles. Add User page: 3. "Admin actions need OP Admin" in older wording | Trust the roles table, and check in the portal |
| Site lat/long | "Sites are defined by" lat/long vs "(optional)" on the form | Always enter it |
| Custom SLA count | Admin Guide: 200. App note: 20 | Check the live limit |
| Warranty terms | The guide is from 2023 and covers G1 only | Confirm current terms with Tarana before relying on them for G2 |
