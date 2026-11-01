---
name: tarana-deploy
description: >-
  Plan, install, bring up and run Tarana fixed wireless (G1/G2 BNs, RNs) at InfoWest. Use for
  site and sector planning, network profiles, frequencies, CBRS/SAS/CPI or 6 GHz AFC, BN
  mounting, power, SPDs, optics, bench config, RN install and alignment, the mobile installer
  app, primary BN, TCS hierarchy and naming, device registration, roles, upgrade policy,
  muting for tower work, VLAN design, RMA and warranty, G1-to-G2 migration. NOT for live status,
  link metrics or telemetry, the TCS API reference, alarms or webhooks (tarana).
---

# Tarana deployment

How InfoWest plans, installs, brings up and runs Tarana fixed wireless. Tarana's docs and the
InfoWest standards decided so far are both in this skill, so a second engineer or a field tech
can do the work without the one person who knows it.

Base nodes (**BNs**) go on towers and remote nodes (**RNs**) go at subscriber premises. Both
are managed in the **TCS** (Tarana Cloud Suite) portal.

## How to work

1. **Read `references/infowest-standards.md` first.** It says what InfoWest has decided and
   what's still pending.
   - Settled items are the standard.
   - For a pending item, give Tarana's constraints and say InfoWest hasn't decided. Don't make
     up a convention.
2. **Answer from the reference for the current phase** (table below). These references were
   condensed from Tarana's install guides, the Admin Guide, app notes and KB articles from
   2023–2026. Many of those docs contradict each other, and each reference ends with a
   conflicts table.
   - Where sources disagree, say so and give the "do this" line.
   - Don't silently pick one source.
3. **Don't make TCS API calls.** The operator's 10,000-calls-a-month quota is shared, so
   Claude doesn't call the API from any skill. Steps here are done in the TCS portal or the
   installer app. For what an endpoint does, or integration code a person will run, use the
   tarana skill's `references/tcs-api.md`; for live status and metrics, its telemetry CLI.
4. **State scope and blast radius before any action that takes service down**, then get
   confirmation. This includes:
   - muting or unmuting a BN;
   - rebooting a BN;
   - BN upgrades;
   - auto-upgrade policy or minimum-version changes (they can upgrade BNs network-wide in the
     next window);
   - changing a sector's carrier mode or frequencies;
   - excluding an in-use frequency;
   - reacquiring spectrum;
   - the BN spectrum analyzer (hitless on 5.0.38+ once TCS supports it, announced for Nov
     2026, not confirmed live as of 2026-11-12);
   - the device hardware diagnostics self-test (900–1200 s outage);
   - switching a sector's AIP to v1 (strands RNs that aren't upgraded to 1.2+);
   - the uplink "High Interference" setting (costs 10 dB of path loss sector-wide);
   - an RMA "Change BN Device" swap;
   - the G1 to G2 cutover;
   - deleting a hierarchy entity (unassigns every device under it).

   Most of these drop all RNs on the sector; auto-upgrade policy changes and deleting a
   cell, site or market can reach many sectors. Name the site, the sector(s) and the RN count.
   Moving an entity to a new parent causes no outage, but it can't be undone and it loses graph
   history, so confirm that too.
5. **Never write device credentials into answers, tickets or scripts.** Point to the guide
   section that has the factory login, and say to change it on first login.

## InfoWest standards (summary)

| Item | Status |
|---|---|
| Site | **Settled:** Name = SiteAdmin alias (`SGU.DVH`); Description = SiteAdmin name without personal names. Look both up in SiteAdmin (ams-db skill, or ask the user if it isn't installed); don't invent them |
| Sector name | **Settled:** `BN1`, `BN2`, `BN3`, `BN4`, one per BN within a cell |
| VLAN plan | Pending. Constraints and decision list in `references/vlans.md` |
| SLA profile ↔ Sonar plan | Pending |
| InfoWest install checklist | Pending. Use the vendor checks in the BN and RN references until it exists |
| Sector numbering order and multi-cell sites, Region/Market/Cell names, BN and RN hostnames, roles, upgrade policy | Pending |

Details, and the unread Tarana KB articles that may change these items, are in
`references/infowest-standards.md`.

## Deployment lifecycle

| Phase | What happens | Read |
|---|---|---|
| Plan | Site and cell design, network profile, band and carrier mix, frequencies, coexistence, RF modeling, Planning IDs from Tarana | `references/planning-and-spectrum.md` |
| Spectrum paperwork | CBRS: CPI users, FCC OR-ID, SAS. 6 GHz: AFC provider. Install parameters on every device | `references/planning-and-spectrum.md` § CBRS / AFC |
| TCS prep | Device registration, Region → Market → Site → Cell → Sector, users and roles | `references/tcs-admin-ops.md` § Hierarchy, Onboarding |
| BN bench config | Hostname, in-band management, data VLAN, cloud URL, install parameters; leave it muted | `references/bn-install.md` § Bench configuration |
| BN install | Power and two SPDs, optics, mounting, azimuth then tilt, ground last | `references/bn-install.md` |
| BN bring-up | Serial blue in TCS, Add BN Device to the sector, GPS lock, unmute | `references/bn-install.md` § Field bring-up |
| Network | Management plane, data VLAN, per-RN VLANs, QinQ, upstream switch, DHCP | `references/vlans.md` |
| RN install | Cabling and grounding, mobile app, alignment ≥10, traffic test | `references/rn-install.md` |
| Commission | SLA within 5 days, data VLAN, hostname, primary BN, baseline speed test | `references/rn-install.md` § Commissioning; TCS portal (endpoint in the tarana skill's `references/tcs-api.md`) |
| Operate | Upgrade policy, muting, auto-mute, BN swap, snapshots, RMA, warranty | `references/tcs-admin-ops.md` |
| Migrate G1 → G2 | 4.021.000+, new multiband cell, G2 muted, repoint primary BN, unmute G2, mute G1 | `references/bn-install.md` § Migration |

## Things that bite at scale

- **New CBRS goes on Federated Wireless.** Google SAS stopped new deployments on 2026-06-10
  and shuts down on 2027-06-10.
  - A CBRS RN or BN without all five install parameters (lat, long, height AGL, azimuth, tilt)
    never gets a grant.
  - An RN without a CPI ID can *look* connected but has no grant (`CPI ID Missing`).
- **Set the SLA at install.** RNs run uncapped for 5 days, then TCS sets anything
  unconfigured to `sla-100`.
- **A cell's band is permanent.** Changing it means deleting the cell, which unassigns every
  device in it.
- **Ask Tarana Support for Planning IDs in a new area.** Duplicate IDs cause slow searches and
  RNs joining the wrong BN.
- **BNs that can hear each other must share a network profile.** At sites shared with CBRS
  LTE, only NP1 and NP2 are compatible.
- **Two SPDs on every BN power run, or the warranty is void for RMA.** Lightning damage is
  never covered. Advance replacement only applies in a BN's first 30 days; after that it's
  repair-and-return (~30 days plus shipping), so keep spares.
- **Check the G2 OCTIS power pinout with a meter.** The G2 guide contradicts itself.
- **Use industrial-temperature SFP+ optics** from the approved list. DATA1/2 only take 10G,
  DATA3 only takes 1G, and only one data port is active at a time.
- **G2's FCC RF exposure distance is 162 cm.** Mute before climbers get near a live G2. Muting
  drops every RN on the sector.
- **Once a device is registered, TCS overwrites its local web UI settings.** Change things in
  TCS.
- **G2 RN cable runs max out at 75 m** (G1: 100 m), RN to PoE injector.
- **The RN is Gigabit only.** A 10/100 customer router won't link, and more than 11 MACs
  behind an RN raises an alarm. Customers need a router.
- **A BN upgrade drops its sector for about 5–10 minutes, up to 12 in the worst case.**
  - The auto-upgrade window uses the single operator time zone.
  - Pilot a release with a sector override.
  - Turn on "Upgrade Alternate and Factory Bank".
- **Tilt sign conventions differ between Tarana docs.** Check the sign the UI or app shows
  before entering tilt; CBRS grants depend on it.

## Data handling

RN hostnames, coordinates and custom attributes can identify a subscriber. Keep subscriber
names, addresses and phone numbers out of hostnames and TCS cell or sector names (Tarana says
the same). Keep them out of anything shared outside InfoWest.
