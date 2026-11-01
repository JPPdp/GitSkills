# Planned data model (IW Netbox Plan v3)

Distilled from the IW NetBox Plan v3 document (revised 2026-07-09;
appendix notes through 2026-08-19; this distillation refreshed 2026-09-08). This is
the **target** model — production only partially matches it (see instance-facts.md
for what actually exists). Use this when a task should conform to where the data
model is *going*, and to avoid building things the plan explicitly rejected. For
full rationale, read the plan doc itself.

The plan has a body (§1–§6) plus dated appendix notes at the top. Notes amend the
body inline; where they conflict with an older sentence in the body, the note wins.
Two things the plan body does **not** yet reflect: the WISP plugin that shipped
2026-07-29 (see wisp-plugin.md) and the fact that the body's §5.1 "first plugins"
list predates it.

## Phase gate (ordering rules)

- **Phase 0 before any data mutation**: tested backups, staging compose stack,
  availability alerting, fresh baseline snapshot. Substantially delivered during
  the WISP-plugin cutover (2026-07) — see instance-facts.md for what to verify.
- **No plugin installs overlapping the M5 external-PostgreSQL move.**
- Phase 1 = standards + reconciliation + first plugins (attachments, bgp).
  Phase 2 = ops expansion (qrcode, Oxidized, OSP). Phase 3 = automation
  (discovery, Sonar tenant sync, Icinga, Vetro integration, write automation,
  config contexts). The write-automation *vehicle* is deliberately undecided:
  the IW-Orchestrator platform (NETCONF push, MVP proven) vs Ansible playbooks
  — decided at Phase 3 start, not before. Don't build turn-up logic in both.

## Tenancy

- Primary internal tenant **"InfoWest"** owns all company hardware. Customer
  tenancy attaches at the logical-service level (interface, IP, VLAN, circuit),
  not the device. **One bounded exception** (2026-08-19 note): a premises router
  deployed specifically for one dedicated customer's managed service is assigned
  to that customer's Tenant, so a disconnect sweep of the Tenant surfaces it.
- **On-demand tenancy**: create a tenant only when a customer has a real NetBox
  object to own. NOT one tenant per Sonar account (rejected: ~20k dead rows).
  Expect low thousands. Live corollary: `accountID` is required on tenants, so
  an organization with no account (CDN cache, colo partner) is modeled as a
  Contact assigned to its devices, never as a tenant with an invented id.
- No auto-delete: tag candidate-stale, review via reference-count report.
- Planned custom field on tenant: `sonar_account_id` (integer, label "Sonar
  Account ID"). Uniqueness enforced only AFTER backfill/dedupe of the existing
  tenants. Slug convention: `sonar-<accountID>` — **not yet implemented**: the live
  n8n sync generates name-based slugs and will rewrite a `sonar-…` slug on any
  tenant ip-admin knows, so adopting this convention requires changing the sync's
  `extract_tenants` code first. (The WISP plugin's
  `SubscriberAttachment` model already carries a native `sonar_account_id`
  column — same identifier, different object; the tenant custom field still
  doesn't exist.)
- Sonar sync will be an n8n workflow, coordinated with the existing IP-admin
  sync via a writer contract: **one tag per writer**, match on
  `sonar_account_id`. Writer identities named by the plan: n8n IP-admin sync,
  Sonar sync, humans, the **orchestrator platform** (reserved — read-only
  today), and, if it ever writes, **IMS** (see boundary note below). Any new
  automated writer must join this contract, not bypass it. In practice the
  WISP plugin's `import_siteadmin` command is a fifth writer today, identified
  by `siteadmin_*` custom fields rather than a tag — see wisp-plugin.md.
- RADIUS usernames stay out of NetBox.

## System boundaries (IMS note, 2026-07-20 — direction, not current state)

The IMS project (Laravel API + Vue frontend meant to consolidate Site Admin /
AMS / Hermes over the `authenticate` and `radius` MySQL DBs) is **not a live
project yet**. Today Site Admin and AMS still manage that data directly (see the
`ams-db` skill). The plan's intended split, once IMS exists:

- **NetBox** = infrastructure/inventory source of truth: sites, towers, sectors,
  subscriber attachments (via the WISP plugin), IPAM, devices.
- **IMS** = the `authenticate` domain: accounts, contacts, services, provisioning
  workflow, RADIUS/DHCP.
- Boundary is by data ownership, not API technology. The WISP plugin exposes its
  models through NetBox's own REST/GraphQL at `/api/plugins/wisp/` — no standalone
  plugin API, no Laravel wrapper around NetBox.
- Cross-system key is the Sonar ID (`sonar_account_id` on tenants and subscriber
  attachments; legacy SM rows carry `sonar_inventory_id`).
- IMS would consume NetBox REST server-side, one-way, only when a real screen
  needs it. If IMS ever writes to NetBox it gets its own writer identity (token +
  tag) under the Phase 1 contract.

## Physical hierarchy

- **Regions**: State → County → City (e.g., Utah > Washington County >
  St. George). Extend beyond Utah as needed — first out-of-state branch is
  Colorado > Douglas County > Parker (2026-08-19). Replaces the flat legacy
  region codes.
- **Site groups** (functional, **5**): `Data Center`, `POP`, `Tower Site`,
  `Fiber Hut`, and `Customer Premises` (added 2026-08-19).
  - **Customer Premises** is a deliberate, bounded exception to the
    infrastructure-only Sites rule: a Site exists here *only because a
    NetBox-tracked Device (InfoWest-managed) lives at it*, never for
    serviceability or account metadata. Assign the Site to the customer's
    Tenant; the Sonar account ID lives on the Tenant, not the Site. Expect
    dozens, not thousands — §5.3.1's rejection of per-address Sites stands.
- **Site slugs**: hierarchical pattern `ut-wco-sgu-sgdc` (state-county-city-site).
- **Locations** within sites: MDUs → building parent / unit children; towers →
  `Tower-Structure` + `Equipment-Cabinet` (parent per tower on multi-tower sites).
- Property owners are **Contacts** (with groups + roles), not tenants. Lease
  PDFs need the netbox-attachments plugin.

## IPAM

- Custom RIRs for private space, named for RFCs: `RFC1918` (10/8), `RFC6598`
  (100.64/10 CGNAT), `RFC4193` (ULA fd00::/8) — all marked private. RFC1918 and
  RFC6598 already exist in production (RIR ids 2/3) and the n8n sync auto-assigns
  them on new aggregates; RFC4193 is not created yet.
- IPv6 ULA hierarchy: county /32 → site /48 → VLAN /64, FIPS-derived
  (e.g., `fd94:3135:20d8:200::/64` = Washington Co / Webb Hill / VLAN 200).
- Canonical prefix roles: `Site-Allocation`, `ISP-Backbone`,
  `ISP-Infrastructure`, `Management`, `Terragraph-BGP-Handoff`,
  `Terragraph-Mesh-Seed`, `Customer-Backhaul-PTP`, `Customer-Assignments`,
  `Customer-Static-Business`, `Customer-DHCP-Fiber`, `Customer-DHCP-Wireless`.
- Business provisioning flow: tenant → "next available prefix" from
  Customer-Assignments pool → role Customer-Static-Business → assign tenant →
  VRF only for MPLS L3VPN services.

## Devices

- Canonical device roles (use verbatim, slug = lowercase): `Core Router`,
  `Edge Router`, `OLT (Optical Line Terminal)`, `PMP Sector AP`,
  `PTP Backhaul Radio`, `Terragraph-DN`, `Terragraph-CN`, `5G-NR-BTS`,
  `5G-NR-CPE` (dedicated business CPE only), and `Customer Edge Router`
  (added 2026-08-19: InfoWest-managed router at a dedicated customer's
  premises, typically terminating a Private Line circuit; not subscriber CPE).
- **Deliberately no generic "CPE" role** — per-subscriber CPE lives in Sonar
  inventory, not NetBox. Same for subscriber ONTs. NetBox models network
  fabric + dedicated business gear only. (The WISP plugin's subscriber
  attachments record *which sector a subscriber radio hangs off*, keyed by
  Sonar IDs — they are not a CPE inventory and don't create Devices.)
- Device types: import from the community devicetype-library, don't hand-create.
- Custom field `agl_ft` (integer, dcim.device) planned for tower-mount height.
- **Automation read contract**: any device consumed by automation (orchestrator
  inventory sync, Oxidized, Ansible inventory, monitoring imports) must have
  Status, Platform (correct slug — the orchestrator sync defaults missing
  platform to `iosxr`), Primary IPv4, and a per-consumer scoping tag (e.g.,
  `orchestrator-managed`, `config-backup-enabled`). Consumers filter on their
  tag — never `devices.all()`. Applies to Customer Edge Routers too.
- Disconnect flow for fabric gear: device status Active → **Inventory**
  (stays at site, InfoWest tenant), reused on re-provision. Reclaimed customer
  premises routers flip to Inventory the same way.

## Circuits

- Provider per external org; custom Circuit Types by function: Internet
  Transit, Private Peering, Fiber Backhaul, Dedicated Wireless Access, and
  **Private Line** (added 2026-08-19). Production currently has a different,
  older type set — see instance-facts.md.
- **Dedicated customer circuits (Private Line)** — e.g., a carrier P2P between
  two customer campuses with InfoWest-managed routers at each end:
  - Assign the Circuit (and its prefixes/IPs) to the customer's Tenant.
  - Where InfoWest manages gear at the premises, terminate at that end's
    **Customer Premises** Site and cable to the Customer Edge Router's WAN
    interface. Where the far end disappears into a carrier cloud or an
    unmanaged premises, terminate on the carrier's **Provider Network**; record
    unmodeled far-end details in comments or a custom field — **never a fake
    Site**.
  - First real instance: a dedicated business customer's managed P2P to an out-of-state far end.

## WISP / GPON modeling

- WiFi-based PMP (Ubiquiti/ePMP): plan says native WirelessLAN per sector SSID.
  In practice the WISP plugin's `Sector` model now carries this (technology,
  azimuth, band, color code…) — prefer the plugin object over inventing
  WirelessLANs; see wisp-plugin.md.
- PMP 450: plan proposed a `pmp_color_code` custom field on dcim.interface;
  the plugin's `Sector.color_code` supersedes it.
- Terragraph: roles + netbox-bgp plugin for the fd94::/64 BGP handoffs.
  Scope note: netbox-bgp holds *intended/documented* routing design only —
  live session/topology state is the orchestrator platform's job (BGP-LS).
- 28 GHz 5G-NR: BTS↔CPE association via Tags (no SSID concept) — or via the
  plugin's cnwave28 sector/attachment pair.
- GPON: splitters as Device Types with FrontPort→RearPort mappings (native
  tracing works). Logical service layer (ONU-ID, service profile) deferred to
  the netbox-custom-objects plugin ONLY after 4.6-compat verification in
  staging — it's young; don't assume it.

## Scope boundaries (things the plan REJECTED — don't build these)

- ❌ Tenant per Sonar account (on-demand only)
- ❌ Per-address serviceability Sites (SDI/Vetro own serviceability). Customer
  Premises is not a loophole — hardware on site or no Site.
- ❌ Per-subscriber CPE/ONT inventory in NetBox (Sonar owns it)
- ❌ RADIUS usernames in NetBox
- ❌ Eager plugin installs (each = custom docker image + upgrade drag;
  plan body says start with netbox-attachments + netbox-bgp only — the WISP
  plugin was added outside that list as an in-house build)
- ❌ netbox-topology-views (likely drop, not just deferred — the orchestrator
  frontend already renders live topology from BGP-LS)

## Integrations (planned)

| System | Direction | Notes |
|---|---|---|
| n8n IP-admin sync | writes daily (LIVE today) | tag `synced-from-ipadmin`, `changelog_message: "n8n ipadmin-sync"` |
| Site Admin / AMS (`authenticate` MySQL) | → NetBox WISP plugin via manual `import_siteadmin` (LIVE, beta, not scheduled) | identity via `siteadmin_*` custom fields; see wisp-plugin.md |
| IMS | planned owner of the `authenticate` domain; would read NetBox one-way | not a live project |
| Sonar | → NetBox tenants at provisioning (Phase 3, via n8n) | GraphQL on Sonar side |
| Vetro Fibermap | → NetBox circuits on as-built (Phase 3) | Vetro stays OSP SoT |
| Oxidized | ← NetBox device list (Phase 2) | http source, filter by status/tag |
| LibreNMS / Icinga | ← NetBox inventory (Phase 3) | librenms plugin / Icinga Director |
| Ansible | ← NetBox dynamic inventory (Phase 2 read-only) | Phase 3 write role contested — see phase-gate note |
| IW-Orchestrator platform | ← NetBox device inventory (LIVE in its MVP, lab instance) | Reads primary IPv4 + platform slug; reserved writer identity for future provisioned-state write-back |
