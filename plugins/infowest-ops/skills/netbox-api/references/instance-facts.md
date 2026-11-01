# InfoWest production NetBox — instance facts

Live instance: **NetBox 4.6.0** at `https://netbox.infowest.com` (containerized
netbox-docker stack on `docker.infowest.net`, Traefik-fronted, real LE cert), running
the custom image `netbox:v4.6.0-wisp-1.0.1`. Facts below verified against the
production API **2026-09-08**, counts and the D3C section re-verified **2026-10-09**.
Counts drift daily (n8n writer) — treat as order-of-magnitude, re-query when
precision matters.

## Access

| Item | Value |
|---|---|
| Base URL | `https://netbox.infowest.com/api/` |
| Auth | Token required for EVERYTHING — `LOGIN_REQUIRED=True`, so even `/api/status/` returns **403 without a token** (a bare `curl` "to check if it's up" will always 403; that's auth, not an outage) |
| Token header | v2 `Authorization: Bearer nbt_...` (tokens minted on 4.5+); legacy v1 `Authorization: Token <t>` |
| GraphQL | `https://netbox.infowest.com/graphql/` (same token auth) |
| Plugins | **`netbox_wisp_plugin` 1.0.1** (in-house, beta — see wisp-plugin.md). netbox-attachments / netbox-bgp still only planned |
| Time zone | UTC |
| SSH to host | `ssh netbox-docker`, deploy dir `/data/docker/netbox/`; staging stack at `/data/docker/netbox-staging/` |
| DB shell (read-only inspection) | `ssh netbox-docker 'cd /data/docker/netbox && docker compose exec -T postgres psql -U netbox -d netbox'` |
| Stack control | `ssh netbox-docker 'sudo systemctl <start\|stop\|restart\|status> netbox'` |

Tokens: set `NETBOX_TOKEN` in `~/.config/infowest/.env` for the bundled CLI. Personal
tokens are provisioned in the UI (user → API Tokens). Do not reuse the `iwapi` token
(n8n's identity) or the `svc-icinga` / `svc-baseline` service tokens. Nine tokens
exist across humans and service accounts.

## Object counts (2026-10-09)

| Model | Count | Notes |
|---|---|---|
| Sites | 373 | was 242 at cutover; +~130 tower sites created by the WISP import |
| Tenants | 326 | growing slowly via n8n |
| Devices | 130 | 108 at D3C (racks R1–R6 built from the 2026-10 audit, see below); was 77 in September |
| Device types / manufacturers / roles | 46 / 20 / 6 | roles are legacy names (below) |
| Contacts / groups / roles / assignments | 4 / 1 / 1 / 10 | first use 2026-10-09: colo/CDN equipment owners (below) |
| Prefixes | 3,364 | ~3,165 tagged `synced-from-ipadmin`, ~200 manual |
| Aggregates | 32 | |
| IP addresses | 19 | barely used |
| VLANs / VRFs | 0 / 0 | unmodeled |
| Regions | 6 | `CDC`, `CORE`, `DEN`, `OVR`, `RCH`, `SGU` — flat legacy codes; `DEN` added 2026-08 for the out-of-state Customer Premises site |
| Site groups | 2 | `Tower Site` (129 sites, from the WISP import) and `Customer Premises` (2 sites) |
| Circuits / providers / circuit types | 10 / 5 / 5 | |
| Racks / cables | 9 / 22 | D3C work |
| WISP plugin objects | 1,355 sectors, 718 subscriber attachments, 364 power meters… | full table in wisp-plugin.md |
| Users | 24 active | |

## Vocabulary that exists today (vs the plan's canonical names)

| Model | Live values | Plan says |
|---|---|---|
| Device roles | `Servers - IW`, `Servers - CoLo`, `Core - Power`, `Core - Network - Active`, `Core - Network - Passive`, `Core Supplemental` | Core Router, Edge Router, OLT, PMP Sector AP, PTP Backhaul Radio, Terragraph-DN/CN, 5G-NR-BTS/CPE, Customer Edge Router |
| Circuit types | `Customer Circuit`, `DataCenter CC`, `IW Inside Plant Circuit`, `IW Outside Plant Circuit`, `Third Party Circuit` | Internet Transit, Private Peering, Fiber Backhaul, Dedicated Wireless Access, Private Line |
| Site groups | `Tower Site`, `Customer Premises` | + Data Center, POP, Fiber Hut |
| Regions | 6 flat codes | State → County → City tree |
| Tags | `synced-from-ipadmin` only | one tag per writer, consumer scoping tags |

Don't "correct" these to plan names ad hoc — reconciliation is a gated Phase 1
project with dry-runs. When *creating* something new, use the plan name.

## Customer Premises sites (the first Private Line customer)

Two sites in group `Customer Premises`, both assigned to the tenant for
a dedicated business customer (managed P2P to an out-of-state far end):
one site in region SGU and one in region DEN (slugs follow `<tenant>-<city>-<state>`, e.g.
`example-business-stgeorge-ut`). This is the live example of the plan's 2026-08-19 circuit pattern; the
plan's `Private Line` circuit type and `Customer Edge Router` role were **not** created
for it — the circuit uses the existing `Customer Circuit` type.

## Custom fields (39, counted live 2026-11-12)

**Legacy ip-admin set (11)** — all on `tenancy.tenant` except `ams_id` (on `dcim.site`):

| Name | Type | On | Required |
|---|---|---|---|
| `accountID` | integer | tenant | **yes** |
| `account_type` | text | tenant | |
| `street_address`, `city`, `state`, `postal_code`, `country_code` | text | tenant | |
| `email` | text | tenant | |
| `phone`, `fax` | integer | tenant | |
| `ams_id` | integer | site | **yes** |

The two required fields are the only ones instance-wide
(`/api/extras/custom-fields/?required=true` lists them — check it before a POST to a
model you haven't created before). A tenant POST without `accountID` fails with
`400 {"__all__":["Invalid value for custom field 'accountID': Required field cannot be
empty."]}`. Don't invent a value to get past it: `accountID` is the Sonar/AMS account
number and the n8n sync keys on it, so a made-up number is either a collision waiting
to happen or a tenant the sync can never reconcile. An organization that owns hardware
here but has no account (CDN caches, colo partners) is therefore not a tenant at all —
model it as a **Contact**: contact group `Colo / CDN Partners`, contact role
`Equipment Owner`, and a `/api/tenancy/contact-assignments/` row per device
(`object_type: "dcim.device"`, `priority: "primary"`). This pattern is live for the D3C
colo gear (4 contacts, 10 assignments).

**WISP import identity set (28)** — `siteadmin_*` integer fields on plugin models,
`dcim.site`, `dcim.device`, and `extras.journalentry`; full table in wisp-plugin.md.
They are the import's ownership marker; never set them by hand.

Filter via API with `cf_<name>`, e.g. `/api/tenancy/tenants/?cf_accountID=12345`.
Note: `accountID` (camelCase, from ip-admin) is NOT the plan's proposed
`sonar_account_id` tenant field — that custom field still doesn't exist; creating
it and backfilling is Phase 1 work. (The WISP plugin's subscriber attachments have a
*native* `sonar_account_id` column — different object.) Don't confuse the three.

## Tags

One tag exists: **`synced-from-ipadmin`** — marks **prefixes** owned by the n8n
IP-admin sync (~3,165 of them). Objects carrying it belong to the automation; humans
and other scripts should not edit them (the next sync run may clobber or orphan the
change). **Tenants are not tagged** (0 of 326 carry it) even though n8n creates
most of them — so you can't tell an n8n-made tenant from a hand-made one by tag,
and the sync's tag-gated delete never removes tenants.

## Writers (critical before any write)

Two automations write to production today:

**1. n8n "Netbox-IPadmin-Sync"** (id `NKNzbU2Wmt39971G`, source in
`workflows-main/netbox-ipadmin-sync/` of the `devops/n8n` repo) runs **daily at 04:00
America/Denver** (= 10:00/11:00 UTC depending on DST) as the `iwapi` token identity.
One-way: **ip-admin → NetBox**. "ip-admin" is the `rwhois.networks` table joined to
`authenticate.accounts`/`contacts` on the AMS MySQL host (see the `ams-db` skill) —
that is the authoritative allocator; NetBox mirrors it. Since the 2026-07-14 rebuild
it uses core `httpRequest` nodes and stamps `changelog_message: "n8n ipadmin-sync"`
on every write — filter `/api/core/object-changes/` by it to see what the sync touched.

What it does per object class (from the workflow's Code nodes). It never syncs individual
addresses: `rwhois.ips` (servers, VMs, core gear) stays in ip-admin, and NetBox held only 19
hand-entered IP addresses in total as of 2026-10. The source SQL and `rwhois` layout are in the
`ams-db` skill's `references/schema-rwhois.md`.

- **Prefixes** — create / update / delete, keyed by prefix string.
  - Create: `prefix, status=active, tenant, description, role, tags=[synced-from-ipadmin]`.
  - Update fires when tenant, description, or tag differs, or NetBox has no role. It
    **overwrites tenant and description**, sets role only if NetBox has none (existing
    roles are never changed), preserves status, and **merges** the sync tag into
    existing tags (other tags survive).
  - **Adoption trap**: an *untagged* NetBox prefix whose CIDR also exists in ip-admin
    is treated as "needs update" (`!isTagged`) — the next run tags it and overwrites
    its tenant/description. Don't hand-create a prefix that ip-admin also knows.
  - Delete only if the object carries the sync tag; untagged prefixes are left alone.
  - Role mapping: non-InfoWest tenants → `Customer-Assignments`; InfoWest's own space
    maps by ip-admin network type with RFC-1918 splits (ISP-Backbone / Site-Allocation
    / Infrastructure-Services). Hardcoded to role ids 1–4 and tag id 1.
- **Tenants** — create / update only, **never deleted, never tagged**. Matched by
  integer `accountID` custom field first, then by name. Update fires on any diff in
  name / slug / `accountID` / the legacy custom fields (address, phone, email…) and
  **overwrites them from ip-admin** — so hand edits to an n8n-created tenant's name
  or address revert next morning. Slug is generated from the name (duplicate names
  get an `(accountID)` suffix), **not** the plan's `sonar-<accountID>` form — a
  hand-set `sonar-…` slug on a tenant ip-admin knows will be rewritten.
- **Aggregates** — create / update only, tagged, never deleted. RIR by address space
  (RFC-1918 → `rfc1918` id 2, 100.64/10 → `rfc6598` id 3, else `arin` id 1);
  aggregates created before 2026-07-14 may be `arin` even for private space.

Implications:

- Data drifts daily. Snapshot counts before/after bulk work.
- Bulk edits to prefixes must respect writer ownership: check the tag before
  touching. The plan's writer contract (one tag per writer) is not yet formalized —
  until it is, treat `synced-from-ipadmin` objects as read-only.
- For tenants the tag tells you nothing; check whether the `accountID` exists in
  ip-admin/`authenticate`. If it does, the sync owns name/slug/custom fields.
- If a bulk operation must touch synced objects, coordinate with the n8n
  workflow (pause it, or make the change upstream in ip-admin).
- Write failures throw at the end of the run (`Sync Summary`) and page via the
  global error handler; reads that fail abort the run before any write.

**2. WISP `import_siteadmin`** — manual, unscheduled, runs inside the NetBox container
against the legacy siteadmin MySQL DB; owns everything carrying a `siteadmin_*` custom
field (plugin objects, ~130 tower sites, some devices, imported journal entries). Writes
go through the ORM, so no `changelog_message`/`X-Request-ID`; audit via object changelogs
by user. Idempotent upsert — hand edits to owned objects can be reverted on the next
run. Details in wisp-plugin.md.

## Current-state vs plan divergences (reconciliation targets)

The live data predates the v3 data-model plan. Known divergences the Phase 1
reconciliation will address — useful when a query returns "unexpected" data:

- **Regions** are 6 flat legacy codes, not the planned State → County → City
  hierarchy.
- **Site groups**: only `Tower Site` and `Customer Premises` exist; Data Center /
  POP / Fiber Hut don't. ~240 non-tower sites have no group.
- **Device roles** are legacy names (table above), not the plan's canonical ISP
  roles.
- **Circuit types** are the legacy set; `Private Line` doesn't exist.
- **Custom fields**: `sonar_account_id` on tenant is planned but absent; `agl_ft`
  absent (the WISP `Sector.height` field covers sector height instead).
- **Prefix roles / statuses** largely unaudited against the plan's role table. All
  ~356 `Customer-Assignments` prefixes are `synced-from-ipadmin`: ip-admin is the
  real allocator for that space and NetBox's free-space view of those blocks is
  not trustworthy (a /24 can show 100% free with zero children). The only
  NetBox-native business-static pools are five untagged legacy GoFiber /24
  containers holding hand-made tenant-assigned /29s and /30s.
- **129 sites have no region** — the WISP import created tower sites without one,
  including real St. George towers. `?region=sgu` undercounts; match on the
  `SGU ` name prefix as well.
- **WISP data** is a point-in-time import, not synced — see wisp-plugin.md.

## Operational safety

- **Backups run nightly** (`netbox-backup.timer`, ~02:10 America/Denver: `pg_dump -Fc`
  + env/media tar with sha256 to `/data/docker/netbox/backups/`). The restore path was
  exercised into the staging stack during the WISP cutover rehearsal (2026-07).
  Off-host copy status: not verified here — check before relying on it.
- **Staging stack exists** at `/data/docker/netbox-staging/` (own project/volumes/
  hostname; scripts under the repo's `deploy/netbox/staging/`). It is torn down
  between rehearsals — rebuild from a prod backup with `restore-staging-db.sh` before
  rehearsing a bulk transform.
- **Monitoring**: Icinga checks (`svc-icinga` token, `/api/status/` + container health)
  exist in the repo; an autoheal sidecar restarts unhealthy containers after the June
  2026 silent 5-day web-tier wedge. If the API stops responding, check
  `ssh netbox-docker 'cd /data/docker/netbox && docker compose ps'`.
- **Baseline snapshots**: `baseline-snapshot.sh` (`svc-baseline` token) writes object
  count manifests to the repo's `deploy/netbox/baseline/`; latest 2026-07-29.
- Phase 0 is therefore *substantially* met, but Phase 1 data mutation has not begun:
  still dry-run + small batches, still rehearse in staging first.

## D3C (Dixie Drive Data Center) as modeled 2026-10-09

Site `SGU InfoWest Dixie Drive Data Center (D3C)` (id 355, slug `SGU_D3C`) has racks
`D3C-R1`..`D3C-R7` (42U, 19", no facility/role/type). **R1–R6 are populated (108 devices)
from the verified 2026-09/10 audit**: R1–R3 were reconciled to the audit sheet (renames,
serials, type fixes, stale placeholders deleted), R4–R6 were built from empty. **R7 is still
empty.** Still missing everywhere: tenants (colo gear uses Contacts instead, see Custom
fields), primary IPs / IP address objects, interfaces and cables beyond the original 22,
and all power feeds / outlets / power ports. IPAM has the D3C prefixes
(`10.248.0.0/24 sgu-d3c-mgmtnet-1`, `10.32.0.0/26 sgu-d3c-mgmtnet-2`, link nets under
`10.32.0.0/23`) but no IP address objects in any D3C range and no VLANs, so IPAM cannot be
used to resolve D3C hostnames. The remaining rack/power/cabling work is tracked in ClickUp
(D3C Audit, task 86ak7u2rc); the audit spreadsheet's `Devices` tab is the import source.

Conventions the build established (reuse them for R7 and for other sites):

- **Device names**: the LibreNMS sysName with the domain dropped where one exists
  (`d3c6807`, `d3casr920`, `d3c2960grack1`), else the bezel / sheet name. sysNames
  containing spaces or `#` were normalized to `d3c-rackN-top` / `d3c-rackN-bottom` (UPSs),
  `d3c-rackN-inside` / `-outside` (PDUs), `d3c-netonix-4`.
- **Roles** are the legacy six: colo caches and their switches → `Servers - CoLo`, our
  servers → `Servers - IW`, switches/routers → `Core - Network - Active`, PDUs/UPSs →
  `Core - Power`. Most role assignments were not reviewed by the operator.
- **Device types added** (all under existing or new manufacturers): APC `AP7840`,
  `AP7932`, `AP8941` (0U PDUs), Netonix `WS-26-400-AC`, Server Technology
  `Sentry Fail-Safe Transfer Switch`, FS `S5850-48B8C-PE` and `CWDM Mux 1U (model TBD)`
  (rename when the part number is read), Dell `PowerEdge R610/R630/R710`, Cisco `NCS-5011`
  and `WS-C2960XR-48TD-I`, Generic `1U-Generic-Server (short depth)` (`is_full_depth`
  false, for boxes that share a U with rear-mounted gear). The three 2960Gs were retyped
  to 48TC per SNMP. Unidentified boxes slated for removal are named by rack and U
  (`supermicro-r5-u20`) with status `decommissioning`.
- **Live defect**: the pre-existing device type `AP8932` (id 15) has `u_height` **42**;
  it should be 0U like the other PDU types. Three PDUs (R2 and R5-outer) still use it. Fix
  the type, not the devices (`PATCH /api/dcim/device-types/15/ {"u_height": 0}`), after
  confirming nothing else depends on the height. That PATCH 400s while any instance is
  racked with a position, so clear those devices' `position`/`face` first.

Convention trap when importing rack elevations: NetBox `position` is the *lowest* U a
device occupies; operator sheets usually record the *top* U. Convert with
`position = top_u - (u_height - 1)`. More elevation gotchas (front/rear depth clashes,
reservations, between-U chassis, 0U PDUs, type images) are in `rack-modeling.md`; the
plan-driven applier `scripts/nb_plan_apply.py` is what the R1–R6 builds converged on.
