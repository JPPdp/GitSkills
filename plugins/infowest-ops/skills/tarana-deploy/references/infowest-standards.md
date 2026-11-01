# InfoWest Tarana standards

The InfoWest decisions for a Tarana deployment, separate from the vendor facts in the other
references. Each item is either **settled** (follow it) or **pending** (no decision yet).

For a pending item, give the vendor constraints from the relevant reference and say that
InfoWest hasn't decided. Don't invent a convention and present it as the standard. Once a
pending item is decided, move it to Settled with the date.

## Settled

| Item | Standard | Since |
|---|---|---|
| TCS Site name | The SiteAdmin site **alias** (`authenticate.sites.alias`), e.g. `SGU.DVH` | 2026-10-14 |
| TCS Site description | The SiteAdmin site **name**, without personal names (see notes), e.g. `SGU Diamond Valley Hill` | 2026-10-14 |
| TCS Sector name | `BN1`, `BN2`, `BN3`, `BN4`: one sector per BN, numbered within the cell | 2026-10-14 |

Notes on the settled items:

- **TCS allows one Site per vertical asset** (one tower or structure, one lat/long). "Do not
  cluster multiple vertical assets as a single site" (Admin Guide). If an InfoWest site has
  more than one structure, ask how to split it before creating anything.
- **`BN1`…`BN4` meets the TCS sector name rules**: 1–64 characters, `a-z A-Z 0-9 - _`, no
  spaces or periods. A cell holds at most 4 sectors, so `BN4` is the highest number in a cell.
- **TCS addresses a sector by its full path** (region/market/site/cell/sector). `BN1` only
  means something together with its site and cell. Reports, alerts and tickets should name
  the site and the sector, never just "BN1".

- **Look up the alias and name; don't derive them.** SiteAdmin's AMS table is
  `authenticate.sites` (`id`, `name`, `alias`); query it with the ams-db skill. ams-db ships in the infowest-dev pack; if it isn't
  available, look the alias up in SiteAdmin or ask the user.
  - Aliases are a town code, a period, and a three-letter site code: `SGU.DVH`, `CDC.LHL`,
    `ROC.RVT`.
  - **If a site has no alias, get one added in SiteAdmin first.** Don't invent one in TCS.
  - If the site isn't in SiteAdmin at all, ask the user.
- **Periods are unverified.** TCS doesn't document site-name rules, and it rejects periods in
  sector names and hostnames. The first time a site is created, confirm `SGU.DVH` saves. If it
  doesn't, use a hyphen (`SGU-DVH`) and record that here.
- **Remove personal names from the description.** Some SiteAdmin names include a property
  owner in parentheses, e.g. `(… house)`.
  - Keep landmark notes such as `(Billboard)` or `(Tank)`.
  - Drop personal names: TCS descriptions are visible to every TCS user and to Tarana
    Support.

## Pending

| Item | Why it matters | Vendor constraints (where to look) |
|---|---|---|
| **VLAN plan**: data, management, captive-portal and unrouted VLANs; whether the BN tags data; per-RN `dataVlan` use; where QinQ is terminated | Every BN uplink and upstream switch config depends on it | `vlans.md` (has the open-decisions list) |
| **SLA profiles ↔ Sonar plans**: which TCS SLA profile each Sonar package maps to; which custom SLAs to create | Commissioning sets the SLA. RNs left without one drop to `sla-100` after 5 days | `rn-install.md` § SLA; the tarana skill's `references/tcs-api.md` § Subscriber lifecycle |
| **InfoWest install checklist** (BN and RN) | Field techs need one list that covers InfoWest's own steps (Sonar, documentation, photos) | `bn-install.md` § Good-install checks, `rn-install.md` § Install workflow |
| Sector numbering order within a cell (clockwise from north? order of install?) | Two techs naming the same cell differently creates duplicate or swapped sectors | none; Tarana suggests "cell info plus cardinal direction" for sector names |
| Sector names when a site has more than one cell (does the second cell restart at `BN1` or continue at `BN5`?) | Up to 4 cells per site, each with up to 4 sectors | `tcs-admin-ops.md` § Hierarchy |
| Region, Market and Cell names | Needed before the first site goes in | `tcs-admin-ops.md` § Hierarchy. Region sets the regulatory domain; Market and Cell set the network profile; Cell sets the band and can't be changed afterwards |
| BN hostname convention (one candidate is the alias with the period replaced, plus the sector: `SGU-DVH-BN1`) | Hostnames show up in alerts, webhooks and the device list; the default is the serial number | 1–63 characters, `a-z A-Z 0-9 - _`, case-sensitive, **no periods** |
| RN hostname and custom attributes (e.g. Sonar account ID) | Commissioning writes `hostname` and `customAttributes` | The RN hostname must not contain subscriber PII (no names or phone numbers) |
| Who holds TCS roles (OP Admin, Radio Installer, CPI users) and who owns the API key's user | One login per person. A CPI user is needed for every CBRS registration | `tcs-admin-ops.md` § Users and roles |
| Auto-upgrade policy (window, minimum versions, pilot sectors) | A BN upgrade takes its sector down for 5–10 minutes | `tcs-admin-ops.md` § Software upgrades |
| Telemetry collector for the network-wide rollout: host and interval | A pilot collector (`devops/tarana-gnmi` on host `poller`, 60 s interval) streams one pilot sector (verified 2026-11-11); the network-wide setup is needed before streaming is enabled everywhere | the tarana skill's `references/telemetry.md` and `references/influx-data.md` |

## Tarana material not yet read

The KB list read on 2026-10-27 (installation checklist, BN preparation and bring-up, RN
setup, RN performance troubleshooting, CBRS configuration, AFC provider change, migrating to
Tarana, BN Auto Mute app note) plus the ngFWA Data Sheet and the 5.0.38 release notes are now
in the references. Still unread, all PDF-only on the support portal:

- the G1 Security white paper (`G1-Platform-Security`);
- the 2024 6 GHz overview (`getting-started-with-tarana-6GHz`), likely superseded;
- the 4.305.011 release notes.

`RN-Troubleshooting-Guide` is an interactive decision tree with no text to condense. The
portal's Tarana Installation Checklist covers the vendor checks the pending InfoWest
checklist would start from.
