# InfoWest Vetro Integrations & Team Workflows

How InfoWest actually uses Vetro, what integrations exist or are wanted, and the proven code patterns to reuse. Sourced from a team-wide workflow review (2026-07) and InfoWest's working Laravel reporting integration (the internal app that runs nightly Vetro exports; ask NetOps/DevOps for repo access). Read this when building anything that connects Vetro to iw-sdi, n8n, Sonar, ClickUp, or an internal map/dashboard.

## Contents
1. [Who uses Vetro and for what](#who-uses-vetro-and-for-what)
2. [Proven integration: the Laravel reporting app](#proven-integration-the-laravel-reporting-app)
3. [Fiber availability via Z-Manager zones](#fiber-availability-via-z-manager-zones)
4. [Target integrations (iw-sdi, n8n MCP)](#target-integrations)
5. [Team pain points to design around](#team-pain-points-to-design-around)
6. [Format bridging & CRS](#format-bridging--crs)

## Who uses Vetro and for what

Org consensus: **Vetro is the source of truth for fiber routes/geometry** — ClickUp and Sonar are not trusted for geometry; everything reconciles *to* Vetro.

| Who | Usage |
|-----|-------|
| OSP Engineer | Power user. Wants programmatic OSP reads (plans, features, splice, spatial queries) — drafted a read-only Vetro MCP tool set (`Vetro_Plan_Search`, `Vetro_Feature_Search`, `Vetro_Spatial_Query`, …) to be n8n-hosted like the SDI/CallData MCPs. BSL↔project-area spatial joins, CAD→QGIS→Vetro imports, audit-log analysis. |
| Fiber Strategy | Reporting consumer: footage, passings, BSL coverage, build status → exec summaries for Boston Omaha. "Vetro ID" is the join key in the PM cost-tracking sheet. |
| Permitting/BEAD ops | Export consumers: shapefile route maps + FiberMap CIRCUIT PDFs for city permit packets; `share.vetro.io/view/{id}` links stored in ClickUp `VETRO LINK` custom fields. |
| DevOps / sales eng | Outage impact mapping, MDU serviceability cross-checks (SDI vs Vetro drop counts), build-cost estimating ("walk the route in Vetro"). |

Recurring join keys across systems: `vetro_id`, address, lat/lon, FCC BSL `location_id`, `upfa_id`, Sonar account ID, SDI location_id.

## Proven integration: the Laravel reporting app

InfoWest's internal reporting app (Laravel 10) has run nightly Vetro exports in production for years. File paths below are relative to that repo. Patterns worth copying (full rebuild-level detail, including the geochecker service and selfservice portal it chains to, lives in [legacy-apps.md](legacy-apps.md)):

### Nightly GeoJSON layer export (`vetro:layer {id}`)

`app/Console/Commands/getVetroLayer.php` + schedule in `app/Console/Kernel.php`:

| Layer ID | Name | Nightly at (MT) |
|----------|------|-----------------|
| 17 | drops | 01:00 |
| 44 | zones (Z-Manager) | 02:30 |
| 9 | cross_connects | 06:00 |
| 14 | backbone | 04:00 |
| 101 | distribution | 23:00 |

Flow (config: `services.vetro.host` = `https://api.vetro.io/v3`, token in `VETRO_TOKEN` env):

1. `GET {host}/export/layer/{id}` with `token` header → response JSON contains `download_url` **directly** (no export-id polling for layer-sized exports; the app just `sleep(10)` before fetching).
2. `GET download_url` → **ZIP** containing one GeoJSON file.
3. Unzip, rename inner file to `{layer}.geojson`, store under `storage/layers/`.

Notes: exports are staggered hours apart (rate-limit courtesy on the `low`-limit export endpoints); the ZIP's inner filename is Vetro-generated, so rename on extract.

### Downstream consumption (`vetro:collect_fiber_stats`)

`app/Console/Commands/refreshUserProjects.php` (daily): loads `layers/drops.geojson` + `layers/zones.geojson` from disk, then point-in-polygon tests each drop's **first coordinate** against zone polygons filtered by `properties.Status`:

- serviceable: `Status === 'Youve Got Service'`
- unserviceable: `Status !== 'Under Construction'` (note: intentionally broad)

Produces per-project `serviceable_drops` / `unserviceable_drops` counts plus customer gained/lost/moved churn (customers geo-assigned to projects via `POST https://geochecker.infowest.com/api/projects` with lat/lon lists).

### PostGIS mirror of Z-Manager zones

`PopulateFiberElevationsGoogleSheet.php` queries a **`geodata` DB connection, table `vetro_zmanager_zones`** (`id, name, vetro_id, status, area (geometry), placement`) and uses `ST_Contains(area, location_point)` with a spatial index on customer points. So a Vetro→PostGIS sync of zone polygons already exists somewhere in the pipeline — the pattern to replicate for iw-sdi: mirror the layer into PostGIS, do spatial joins in SQL, keep `vetro_id` for traceability.

## Fiber availability via Z-Manager zones

**Layer 44 "Z-Manager Zone"** (Polygon, cat 3 Customers) is the availability layer behind past z-manager exports — it IS available via the API (`/v3/export/layer/44` or `/v3/features/query?layer_ids=44`). Attributes:

| Attribute | Values |
|-----------|--------|
| `Status` | `Youve Got Service` \| `Under Construction` \| `Coming Soon` \| `Available for Commercial` |
| `Z-Manager Status` | `You Have Service` \| `Under Construction` \| `Coming Soon` \| `Available for Commercial` (note wording differs from `Status`) |
| `Name`, `Note`, `CAN ID`, `Cabinet Id`, `Service Location Count`, `Infrastructure Placement` (`Underground`/`Aerial`/`Underground & Aerial`) | |

For address-level availability in iw-sdi: point-in-polygon against Status-filtered zones (exactly what `collect_fiber_stats` does), or go finer-grained with layer 26 Service Location / layer 17 Drop features. See infowest-instance.md for the full polygon-layer catalog (Homes Passed, Parcels Passed, Project Area, county parcels…).

## Target integrations

Context for what this skill is typically asked to build:

- **iw-sdi** — InfoWest's location/serviceability DB (PostGIS). Wants current fiber availability from Vetro (Z-Manager zones and/or Service Location/Drop layers) and already ingests BEAD layers. Pattern: n8n-scheduled pull → PostGIS upsert keyed on `vetro_id`; since 2026-08-22 the nightly syncs page the unmetered `GET /v3/features/query` rather than the metered export API (pain point 3 below).
- **n8n MCP connectors** (the sdi-mcp workflow in the n8n workflows repo, `devops/n8n`, is the reference implementation) — claude.ai reaches internal systems only through n8n-hosted MCPs ("the LLM never directly accesses internal systems"). A Vetro MCP should mirror the sdi-mcp structure; the drafted v1 (from the OSP Engineer) is read-only with a scoped service-account token.
- **Sonar sync** — Service Location attribute hygiene so the Sonar↔Vetro integration behaves; drop/account reconciliation.
- **ClickUp** — footage/passings rollups, `VETRO LINK` propagation, splice-deviation intake.

## Team pain points to design around

1. **Whole-layer GeoJSON is huge** (a backbone pull can blow an LLM context; 22 MB KMZs with 12k placemarks). Prefer `features/query` with `plan_ids`/`layer_ids`/bbox filters over layer exports when a subset will do; never pull a full layer into model context — land it on disk and process with jq/Python.
2. **Layer IDs are instance-specific and can drift** — resolve label→ID via `GET /v3/layers` at call time in anything long-lived; hard-coded IDs (like the Laravel app's map) need a comment and an owner.
3. **Export API is metered and seat-capped** (BoB contract) — treat export calls as scarce; nightly cache + reuse beats on-demand pulls; back off on 429. As of 2026-08-22 the SDI nightly syncs no longer use it: `vetro-sdi-sync-query` (zone, 05:00 MT) and `vetro-plant-sdi-sync-query` (all four plant layers, 05:30 MT) pull via the UNMETERED paged `GET /v3/features/query` instead — see SKILL.md's "features/query as a bulk transport" section for the measured transport quirks (null timestamps, omitted unset properties, per-layer `order` validation, `order=vetro_id:ASC` as the universal paging key). The Laravel `vetro:layer` exports above still use the metered path.
4. **Vetro won't re-import its own KMZ**, and can't ingest DWG — bridge through QGIS/ogr2ogr to GeoJSON/shapefile (see below).
5. **PII/CPNI**: Service Location and category-3 customer layers link to customer records — filter columns before mirroring into other systems or logs.
6. **Writes are change-managed** at InfoWest — anything that mutates Vetro fiber data should surface blast radius and go through a change ticket, not run unattended.
7. **Audit logs are not API-accessible** — they're manual UI exports; don't promise a pull path.
8. **Duplicate BSLs happen** (same `location_id` twice with different coords) — disambiguate by coordinates, don't assume uniqueness.

## Format bridging & CRS

Common conversions around Vetro (users say "shapefile"/"KMZ"/"CAD" — meet them there):

- CSV (lat/lon) → GeoJSON → Vetro import; `vetro_id` and `v_*` fields are assigned **on import**, never fabricate them.
- Vetro GeoJSON export → shapefile for permit submittals: `ogr2ogr -f "ESRI Shapefile" out.shp in.geojson`.
- DWG/DXF conduit designs → QGIS georeference → GeoJSON/shapefile → Vetro. CRS matters: NAD83 Utah South State Plane (US ft) = `EPSG:3677` (default), `EPSG:6627` (NAD83-2011), `EPSG:4326` for GeoJSON. KML coordinate order is `lon,lat,alt`.
- BSL-to-project-area splits: point-in-polygon against layer 771 `Project Area` polygons (9 named areas — permitted values enumerated in infowest-instance.md); snap near-boundary points, force outliers to nearest polygon.
