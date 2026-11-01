# InfoWest Vetro Instance Reference

Discovered live via read-only API calls on **2026-07-11**. This is the production instance — there is no sandbox. Layer/status/phase IDs below are authoritative for InfoWest; re-run the discovery calls at the bottom if this feels stale (layers and lifecycle change rarely; plans change constantly).

- **API base:** `https://api.vetro.io` (US region)
- **Settings:** imperial units, USD
- **Scale:** 34 projects, ~1,600 plans, 141 layers (135 at the 2026-07-11 discovery; re-checked 2026-09-16)

## Projects

Reorganized 2026-12-01: folders are markets, projects inside are numbered stages. Existing
projects were **renamed in place** (same IDs) and 10 empty ones created (89-98). Folders are
created and filled only in the UI (edit mode → Projects & Plans → "New folder", then a project's
"…" → Move to…); the API can't write them, but `GET /v3/plans` returns `folders` (id, label,
area active/archive) and each project's `folder_id`, so membership can be checked.
Folders (2026-12-01): St. George, Hurricane, Cedar City, Richfield, BEAD, Reference, Sandbox,
Transition (being emptied): 54/43/78, and Archived in the archive area (98/99; 99 Alternate
Versions first seen 2026-12-02).
Global (1) is hidden in the UI and stays unfiled.

Market stage projects are named `<Market> (<CODE>) <n> <Stage>`, e.g. `St. George (SGU) 1 Pre-Engineering`
(market first, then the Sage code; the market stays in the name because Vetro's plan dropdowns
don't show the folder). Support projects have plain names; their folder says what they are.

| Folder | IDs | Projects (stages 1-5 for markets) | Was |
|--------|----|------|-----|
| St. George | 45 / 70 / 3 / 89 / 90 | St. George (SGU) 1 Pre-Engineering / 2 Engineered / 3 Built / 4 On Hold / 5 Existing Plant | St. George Pre-Engineering / St. George Engineering / St. George / new / new |
| Hurricane | 75 / 74 / 60 / 91 / 92 | Hurricane (HUR) 1-5, same stages | Hurricane Pre-Engineering / Hurricane Engineered / Hurricane / new / new |
| Cedar City | 63 / 73 / 4 / 93 / 94 | Cedar City (CDC) 1-5, same stages | Cedar City Pre-Engineering / Cedar City Engineered / Cedar City / new / new |
| Richfield | 72 / 71 / 53 / 95 / 96 | Richfield (RCH) 1-5, same stages | Richfield Pre-Engineering / Richfield Engineered / Richfield / new / new |
| BEAD | 84 / 86 / 97 | BEAD / BEAD Project Areas / BEAD Overlays | unchanged / unchanged / new; kept separate, not split per area |
| Reference | 52 / 83 / 58 / 87 / 1 | Imports & Overlays / Passings / Z-Manager / UDOT TIDs / Global | Imports/overlays / Infowest Passings / Z-Manager / UDOT / Global |
| Sandbox | 47 | Mock-ups & Tests | Temporary Mock Up Map |
| Archived | 98 / 99 | Superseded Versions / Alternate Versions | new / new |
| Transition (being emptied) | 54 / 43 / 78 | Archive/On Hold Jobs (to become Dead & Lost Bids) / Unused Infrastructure / Pro Com Jobs | unchanged; 43 is emptied market by market into 5 Existing Plant, 78 into the stage projects |

Pattern: a plan's project is its stage (1 Pre-Engineering → 2 Engineered → 3 Built; 4 On Hold;
5 Existing Plant = shared plant with no ClickUp task of its own: cabinets, head ends, backbone,
unused conduit). "Archive/On Hold Jobs" and "Unused Infrastructure" are still the graveyards
during the transition; exclude them and the On Hold, Archived, Reference and Sandbox projects (by id) from most queries.
Plan labels often carry a short code prefix, e.g. `(SB-CAB) Saddleback Cabinet`, `(FX) Internet Effects Building`.

The API field is `label`, not `name`. Match projects on `id`, never on name: names changed
on 2026-12-01 and some tools that matched on name text broke silently (they matched "Pre-Engineering",
which the new names keep on purpose). `GET /v3/plans` returns `{projects: [...], plans: [...]}` as two flat sibling arrays rather than plans nested under projects — join them on the plan's `project_id`.

## Lifecycle

Feature statuses (`status_id` in `x-vetro`):

| ID | Label |
|----|-------|
| 1 | Planning |
| 2 | Design |
| 3 | Construction |
| 4 | Operational |
| 5 | Unavailable (serviceability) |
| 6 | Available (serviceability) |

Plan phases (`phase_id` on plans): 1 Design, 2 Construction, 3 As-Built (not editable), 5 Existing Infrastructure, 6 Blueprinted, 7 Cabinet, 8 CO/Head End, 9 Open Trench Design, 10 Drill/Trench Plan.

Tags: 1 design, 2 construction, 3 archived, 4 as-built, 5 infrastucture (sic — typo is in the instance).

## Key layers

### Network points (category 5)

| ID | Label | | ID | Label |
|----|-------|-|----|-------|
| 9 | Cross Connect | | 38 | Partner Point |
| 10 | MST | | 41 | Vault |
| 19 | Splice Closure | | 42 | Pedestal |
| 21 | CO (`chief_office`) | | 43 | Cabinet |
| 22 | Junction | | 56 | Tower |
| 26 | Service Location* | | 96 | NID |
| 27 | Manhole | | 122 | Vault with Splice Closure |
| 28 | Flower Pot | | | |

\* Layer 26 (Service Location) is a flat bulk import: no plat, construction-phase, or billing-batch segmentation, and named plats hold no SLs. Verified 2026-07 while chasing per-lot billing phases — the answer is not in Vetro (not in layer 26 attributes, not in phase-named plans, not in layer 693). Per-lot phase lives in plats/redlines/crew reports, outside Vetro.

### Fiber cables (category 6, LineString)

| ID | Label | Notes |
|----|-------|-------|
| 14 | Backbone | |
| 15 | Lateral | |
| 16 | Pigtail | |
| 17 | Drop | |
| 30 | BID Cables | capacities up to 864 |
| 57 | Wireless Link | Fiber Capacity permitted value: 1 only |
| 101 | Distribution | |
| 716 | Bridge Cable | `bridge_cable` feature type |

### Equipment (category 29, null geometry + `parent_vetro_id`)

| ID | Label | Required attribute(s) | Permitted values |
|----|-------|----------------------|------------------|
| 11 | Multiport | Number of Ports | 2, 4, 6, 8, 12, 16, 32 |
| 12 | FTP | Number of Ports | 1, 2, 4, 8, 12, 16, 32 |
| 36 | Splitter | Splitter Configuration | 1:2, 1:4, 1:8, 1:12, 1:16, 1:32 |
| 37 | Patch Panel | Number of Ports | 2–864 (enumerated) |
| 39 | ONT | Number of Ports | 1, 2, 4 |
| 58 | Customer Records | none | see PII note below |
| 94 | Muxer | Number of Common Ports, Number of Channel Ports | free-form |
| 95 | Splice Closure (Equipment) | Number of Splices | free-form |
| 99 | Demuxer | Number of Common Ports, Number of Channel Ports | free-form |
| 705 | OLT Card | Number of Ports | 4, 8, 12, 16 |
| 706 | Splitter Bundle | Number of Split Ports, Number of Common Ports | free-form |

### Polygon layers (all 13 — the "shapefile-type" layers)

| ID | Label | Cat | Key attributes |
|----|-------|-----|----------------|
| 1 | Neighborhood | 3 | Name, Developer, HOA, Number of Homes, Bid Details (Click-up), Estimated Internal Build Range, Estimated Midmile Costs |
| 44 | Z-Manager Zone | 3 | **Status** (`Youve Got Service`\|`Under Construction`\|`Coming Soon`\|`Available for Commercial`), **Z-Manager Status** (same set but `You Have Service`), Name, CAN ID, Cabinet Id, Service Location Count, Infrastructure Placement (`Underground`\|`Aerial`\|`Underground & Aerial`) — **the fiber-availability layer** |
| 231 | Cross Connect Areas | 3 | Cross-Connect Status, Cross_Connect_Area_ID, OLT_Port, P/Split_CanID, 2nd_Splitters, Construction Order, Parcel_Count, Service_Location_Count, Needs_Reviewing. Also accepted as a plan's served / ready-to-serve polygon (iw-pet-qa, 2026-12-14), so served-area reads must take 231 as well as 748 |
| 277 | Washington County Parcels | 1 | TAX_ID, ACCOUNT, OWNER_TYPE, SUB_NAME/SUB_CODE, LOT, PHASE, DEDICATED (ArcGIS-sourced: OBJECTID, GLOBALID, SHAPE.STArea()) |
| 311 | Washington County Boundaries - Municipalities | 19 | NAME, ACRES, Z000_POP |
| 693 | Development Phases | 1 | Development Phases, Name — only contains Brownfield/Aerial polygons; NOT construction/billing phases |
| 695 | Parcels_Sevier_-3569905348528426910 | 1 | Sevier County parcel fields |
| 697 | Parcels Iron County | 1 | PARCEL_ID, PARCEL_ADD/CIT/ZIP, ACCOUNT_NU, OWN_TYPE, FIPS |
| 748 | Homes Passed | 1 | Homes Passed, Commercial, Name, **Primary Construction Method** (`Aerial`\|`Trench`\|`Drill`, added 2026-08/09) — the BEAD Opportunity Passing (OP) polygons. From 2026-11-18 each engineered plan is also meant to carry a served / ready-to-serve polygon here or on Cross Connect Areas (231), either accepted since 2026-12-14 (rule in iw-pet-qa), one more reason to filter by `plan_ids` |
| 749 | Parcels Passed | 1 | Parcels Passed, Name |
| 751 | Adjacent Opportunity Passing | 1 | Homes Passed, Dependency, Estimated Difficulty Level (1\|2\|3), **Primary Construction Method** (`Aerial`\|`Trench`\|`Drill`) — the BEAD AOP polygons |
| 771 | Project Area | 1 | **Name** enumerated: Washington County #1, #2 PineValley, #3 Veyo, #4 Washington Dam RD, #5 Virgin, #6 New Harmony, Iron County #1, #2 Enoch, Sevier County — the BEAD project-area polygons |
| 777 | UDOT TID | 22 | TID, Fiber #, v_project (UDOT trench/conduit IDs; added after 2026-07) |

**BEAD OP/AOP layers span several plans — filter by `plan_ids` or your tallies are wrong (verified 2026-09-02).** Layer 748 holds ~820 polygons across 7 plans, but only plan **1787 "BEAD Passings"** is the BEAD OP set (165 polygons, 100% tagged with Primary Construction Method). Plan 1768 "Existing Passings" (~620 polygons) is the non-BEAD legacy footprint and the only plan where `Homes Passed` is populated; 2229 "Drill Passings 6/26" and the Elsinore–Richfield route variants (1928/1939/1940/1968) are design scratch. Layer 751 is plan **1823 "BEAD Adjacent Opportunity Passings"** (170 polygons, 100% tagged) plus one "Polygon Import Template" junk row in plan 1. On the BEAD-tagged polygons `Homes Passed` is **NULL everywhere** — it is not maintained; passing counts come from iw-sdi (spatial join of the polygon to `locations`), not from this attribute. `Estimated Difficulty Level` is populated on ~6% of AOP rows (an abandoned idea, not a signal). Construction method is the attribute iw-sdi consumes for BEAD cost-per-passing modelling; expect it to appear on other polygon layers over time.

### BEAD / BSL point layers (cat 10 Imports)

| ID | Label | Key attributes |
|----|-------|----------------|
| 714 | fiber-bead-locations | location_id, upfa_id, Area_Name, Unserved, city, lat/lon |
| 717 | Negotiation BSL BEAD List | location_id, upfa_id, BEAD, bsl_flag, unit_count, h3_9, block_geoid, county_geoid, fcc_rel, land_use_code, building_type_code, address_primary, address_confidence_code |
| 719 | Negotiation-Final BSLs to Remove | 5 attrs (removal scratch list) |
| 769 | Final Bead BSLs 5/26 | location_id, upfa_id, project_area, project_name, deployment_status, exclusion_code/date/notes/sub, review_reason, pending_review, address/city/state/zip, lat/lon |

BSL layers key on FCC `location_id` + `upfa_id`; these are what iw-sdi ingests. Duplicate `location_id`s occur — disambiguate by coordinates.

### Other notable layers

Utility (cat 4): 6 Pole, 8 Slack Loop. Infrastructure (cat 2): 40 Duct, 46 Strand, 92 Micro Duct Bundle, 93 Drop Duct, 345 Conduit Stub Up (Point), 768 Construction Labor (Point, Name/Note only). Customers (cat 3): 3 Customer, 4 Business Location, 13 Lead, 24 Premises, 747 Infowest Customer. Notes (cat 14): 114 Note. Full geometry census (2026-09-02): 66 Point, 60 LineString, 13 Polygon, 2 null-geometry layers.

Conduit-map layers (`GET /v3/layers`, 2026-10-27; iw-conduit-map publishes to these):

- **40 Duct** (LineString): `Build` (required, default "Yes"), `Total Length`, `Duct_Bid_Type` (Trench, Drilled, Existing, Open Trench, Micro Trench, Developer Conduit), `DUCT#` (1-4), `Duct_Configuration` (1-10), `Build_Priority` (1-3), `Construction_Status` (only "Installed"), `Color`, plus free-text ID, Name, Note, Depth, Owner, Width, Number, Duct_Color, Material_Type, Inner/Outer Diameter, Offset Spacing.
- **345 Conduit Stub Up** (Point, non-network): `Stub Up Amount`, `Name`, `Note`, `Photo of Conduit`. Nothing required.

## Required attributes — instance-wide rules

Unlike the generic gotchas suggest, InfoWest's layer schemas DO declare `is_required` in `available_attributes`. Enforced patterns:

- **`Build` (Yes/No)** is required on nearly every network point, service location, and cable layer. Default "Yes" (Wireless Link defaults "No"; NID has no default).
- **Cables** additionally require `Sag Factor` (default 2), `Helix Factor` (default 2), and `Fiber Capacity` (enumerated, no default — you must supply it).
- Equipment port counts are enumerated — an off-list value (e.g. Multiport "Number of Ports": 10) will fail.

When building features, read `available_attributes[key].is_required`, `.default_value`, and `.permitted_values` from `GET /v3/layers` rather than guessing.

## PII caution

Layer 58 (Customer Records) and category-3 customer layers contain customer names, addresses, phone numbers, and emails — CPNI/PII. Per InfoWest policy: don't export these to logs, outbound web requests, or examples. Use synthetic placeholders when writing sample payloads.

## Verified working (2026-07-11)

- Token auth via `token` header against `/v3/settings`, `/v3/layers`, `/v3/lifecycle`, `/v3/plans`, `/v3/plans/phases`, `/v3/plans/tags`, `/v3/features/query` — all good.
- Feature query example: `GET /v3/features/query?plan_ids=4&layer_ids=26` returned service locations with `child_vetro_ids` (linked ONTs).
- Not yet verified on this instance: write endpoints, changeset apply permission, parent-child equipment combos, rate-limit ceilings. The Production Gotchas in SKILL.md about those were observed on a *different* Vetro instance (layer IDs mostly coincide because both use Vetro's standard template, but note: layer 28 here is **Flower Pot**, not Handhole, and OLT Card is **705**, not 737). Verify before relying on them here.

## Token permissions & API limitations (discovered in use)

- **Address Genius is 403 on the current token** — it lacks `PUBLIC ADDRESS GENIUS ACCESS` (confirmed 2026-07 in two separate jobs). For address lookups use feature queries instead: `GET /v3/features/query?layer_ids=26&filter=Address~="..."` works fine with partial-match syntax.
- **Raw splice export is blocked, but provisioned strand assignments ARE readable (confirmed 2026-09-08).** `GET /v3/export/plan/{id}?format=vetro` — the only export format carrying connections — returns `400 {"message":"You do not have permission to export connections."}`, and ConnectionChange is write-only. The documented permission catalog has no `PUBLIC EXPORT CONNECTIONS` entry (plan export is gated by `PUBLIC EXPORT PLAN` alone), so that block looks like a general role permission rather than an API scope. **However**, the `/v3/network/*` endpoints all work on this token and do return strand-level data for *provisioned* fiberpaths — see [connectivity.md](connectivity.md#network-endpoints-verified-2026-09-08). What remains unreachable is the raw splice matrix at a closure for fiber with no circuit provisioned on top of it.
- **Export endpoints (`low` tier) rate-limit hard.** Two `GET /v3/export/plan/...` calls roughly a minute apart returned `429 Too many requests, please try again later.` Space export calls out generously and expect to wait between retries. The `medium`-tier reads (`features/query`, `plans`) showed no throttling in the same session.
- **Labor and material templates are readable, not writable (verified 2026-10-26 against `GET /v3/spec` and this token).** Endpoints:
  - `GET /v3/features/templates/labor` → `{labor_templates:[…], total, offset, limit}`, paged with `limit`/`offset` (50 per page; 175 total on 2026-10-26). Keys: `id`, `label`, `layer_id`, `description`, `unit_cost`, `unit_cost_metric`, `fixed_cost`, `collection_ids`, `default_collection_ids`, `created_time`, `updated_time` (null until the first edit after creation).
  - `GET /v3/features/templates/material` → same shape (273 total), plus `part_number`, `manufacturer`/`manufacturer_id`, `vendor`/`vendor_id`, `attribute_value`.
  - `GET /v3/features/templates/labor/{ids}` and `/material/{ids}` fetch specific templates.
  - `GET /v3/features/templates/equipment` and `/duct` list Design Library templates (`id` + `label`); `/{equipment,duct}/build` also exist.
  - There is no editor/user field, so polling `unit_cost`/`updated_time` detects price changes but cannot say who made them.
  - There is still no endpoint to create or update labor/material templates or collections (GET only). Entry is manual in the UI (New Labor Template / New Labor Collection dialogs). Collection naming convention here: "YYYY QX Labor" (e.g. "2026 Q3 Labor"). Don't go hunting for an import endpoint.
  - Also in the spec: `/v3/work_management/tasks` (GET/POST) and `/v3/permission_changes` (GET). There is no webhook path in the spec.
- **Bulk query pattern proven at InfoWest scale:** chunk ~40 `plan_ids` per `features/query` request with `limit=50000`. Used to pull all Drop cables and endpoint structures across the 8 market projects of the 2026-07 scope (~tens of thousands of features) without timeouts or truncation.

## Re-running discovery

```bash
# needs $VETRO_API_TOKEN exported in your shell (SKILL.md, Authentication); never print it
curl -sS 'https://api.vetro.io/v3/layers'    -H "token: $VETRO_API_TOKEN"
curl -sS 'https://api.vetro.io/v3/lifecycle' -H "token: $VETRO_API_TOKEN"
curl -sS 'https://api.vetro.io/v3/plans'     -H "token: $VETRO_API_TOKEN"
```
