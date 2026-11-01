# Legacy Vetro-Consuming Apps (Rebuild Reference)

Three internal InfoWest Laravel apps consume Vetro data today: the **reporting app** (nightly layer exports + fiber stats), **geochecker** (serviceability API at `geochecker.infowest.com`), and the **selfservice portal** (signup funnel that consumes geochecker). They are being re-implemented into **iw-sdi**. This file captures their Vetro-pertinent logic at rebuild level so the knowledge doesn't depend on access to the original repos. File paths below are relative to each app's repo. (A fourth app, "fibergraph," was audited and contains no Vetro logic — it only renders an install-stats PNG.)

## Contents

1. [System map](#system-map)
2. [Reporting app](#reporting-app)
3. [Geochecker](#geochecker)
4. [Selfservice portal](#selfservice-portal)
5. [Contracts an SDI re-implementation must honor (or deliberately replace)](#contracts-an-sdi-re-implementation-must-honor-or-deliberately-replace)
6. [Known defects — do not carry forward](#known-defects--do-not-carry-forward)

## System map

```
Vetro v3 export API ──nightly──▶ reporting app  storage/app/layers/*.geojson
                                     │  vetro:collect_fiber_stats (daily)
                                     ├──▶ POST geochecker/api/projects (user_id,lat,lon → project name)
                                     └──▶ iwdata.fiber_customers_by_project (time series)
                                          iwdata.fiber_users (daily snapshot)

Vetro v2 features/query ──nightly──▶ geochecker  resources/coverage/*.geojson
                                     │            geodata.vetro_zmanager_zones (MySQL spatial)
                                     ├──▶ GET  /api/check/{lat}/{lon}   ◀── selfservice signup funnel
                                     ├──▶ POST /api/projects            ◀── reporting app
                                     └──▶ Sonar address custom_field 252 ("fiber project")

Vetro Z-Manager webhook ──▶ geochecker (Status → 'Youve Got Service' zone events)
```

Everything downstream keys on Vetro **layer 44** (Z-Manager zones) and **layer 17** (drops), plus the exact `Status` strings. The reporting app uses the v3 export API; geochecker still uses the **v2** `features/query` API — a rebuild should consolidate on v3 (`GET /v3/features/query` or exports).

## Reporting app

Laravel 10. Config `services.vetro`: `VETRO_HOST` (default `https://api.vetro.io/v3`), `VETRO_TOKEN`, auth header literally named `token`.

### Nightly layer export (`vetro:layer {id}`, `app/Console/Commands/getVetroLayer.php`)

1. `GET {host}/export/layer/{id}` with `token` header → reads `download_url` directly from the initiate response.
2. Fixed `sleep(10)` (no polling, no retry), then plain `GET download_url` (presigned, no token).
3. Body is a ZIP with one Vetro-named GeoJSON inside → extract, rename to `{layer_name}.geojson` under `storage/app/layers/`.

Hardcoded layer map + schedule (America/Denver):

| Layer ID | File | Nightly at |
|----------|------|------------|
| 17 | drops.geojson (~18 MB) | 01:00 |
| 44 | zones.geojson (Z-Manager) | 02:30 |
| 14 | backbone.geojson | 04:00 |
| 9 | cross_connects.geojson | 06:00 |
| 101 | distribution.geojson | 23:00 |

`vetro:collect_fiber_stats` runs at default midnight — **before** the 01:00/02:30 pulls, so it consumes the previous day's files.

### `vetro:collect_fiber_stats` (`app/Console/Commands/refreshUserProjects.php`)

Daily fiber-stats pipeline (1200 s execution/HTTP timeouts):

1. **Customers**: from `authenticate` DB — `service_fiber` joined through `users` to `accounts`, selecting `userID as user_id, lat, lon, accounts.accountType`, where lat/lon not null.
2. **Project assignment**: `POST https://geochecker.infowest.com/api/projects` with the array of `{user_id, lat, lon, accountType}`. Response is a map `user_id → project name`; sentinel `"undefined"` = not in any project polygon. (Internal traffic, but it carries account IDs + coordinates — keep it inside InfoWest infra and out of external logs.)
3. **Churn vs yesterday**: `iwdata.fiber_users` (`userID`, `project`) holds yesterday's mapping. Per user: no prior project → `gained`; same → stayed; different → `moved_away` (old) + `moved_here` (new). Per project, `lost = yesterday_count - (residential+business) - moved_away + moved_here + gained`; projects present yesterday and absent today count fully as lost.
4. **Passings (point-in-polygon)**: loads `drops.geojson` + `zones.geojson`. Serviceable zones: `properties.Status === 'Youve Got Service'` (exact, no apostrophe). "Unserviceable" zones: `Status !== 'Under Construction'` (NOT the complement — includes serviceable zones too; see defects). Each drop is tested by its **first coordinate only** (`geometry.coordinates[0]`, lon/lat order) via a PHP ray-casting `Polygon::contains()` (`app/Libraries/Geo/`). First matching zone's `properties.Name` gets the count.
5. **Persist**: insert per-project rows into `iwdata.fiber_customers_by_project` (`project, residential_count, business_count, gained, lost, serviceable_drops, unserviceable_drops`); then truncate + reinsert `fiber_users` with today's snapshot.

Dashboard route `GET /fiber_by_project` charts this table: `serviceable_drops` is labeled **"Active passings"**, `unserviceable_drops` **"Future passings"**.

### ONT status map (`GET /ont_statuses`)

Renders layer files filtered by construction status, joined with ONT light levels from InfluxDB (`scorecard` db, `calix_ont_light`; online = seen within 15 min; `-30` = dark):

- backbone/distribution: `properties.Construction_Status === 'Installed'`
- cross_connects: `properties['Construction Status'] === 'Installed'` — **space, not underscore**, unlike the other layers
- drops: `Construction_Status === 'Ready to Install'`

### Elevation Google-Sheet commands (SQL spatial pattern)

`app:populate-fiber-elevations-google-sheet` / `...fiber-wave-elevations-spreadsheet` (manual/external cron, not scheduled): pull wireless-customer coords from `authenticate` (`service_cnwave`, `service_cnwave28`, `service_ubnt`, `service_canopy`), truncate + batch-insert (1000/batch) into `geodata.temp_customer_locations` as `ST_GeomFromText('POINT(lon lat)', 4326)` (spatial index), then per zone `SELECT ... WHERE ST_Contains(area, location_point)` against `geodata.vetro_zmanager_zones WHERE status='active'` (or `cnwave_zones WHERE type='residential'`). Matches are enriched via Sonar and appended to a Google Sheet ("Fiber Elevations" / "FiberWave Elevations" tabs, data from row 3) for drill/conversion planning. **Known workaround**: the `authenticate` DB's `lat`/`lon` columns are swapped, and the code intentionally inverts them.

### DB connections/tables (all externally provisioned; no migrations in-repo)

| Connection | Table | Role |
|------------|-------|------|
| `iwdata` | `fiber_customers_by_project` | daily per-project stats time series |
| `iwdata` | `fiber_users` | yesterday's user→project snapshot (churn state) |
| `geodata` | `vetro_zmanager_zones` | `id, name, vetro_id, status, area (POLYGON 4326), placement` |
| `geodata` | `cnwave_zones` | `id, area, type` |
| `geodata` | `temp_customer_locations` | scratch: `account_id, location_point` (spatial index) |
| `authenticate` | `service_fiber`, `service_cnwave*`, `service_ubnt`, `service_canopy` | customer coordinates |

## Geochecker

Laravel 10, serves `geochecker.infowest.com`. Holds coverage polygons twice: ~18 GeoJSON files (~27 MB) under `resources/coverage/` (a `coverage` storage disk) used by the HTTP API via PHP ray-casting, and MySQL spatial rows in the `geodata` DB (`GEODATA_*` env vars) used by console commands and the webhook. All of it originates from Vetro.

### Vetro pulls (still v2!)

Base: `GET https://fibermap.vetro.io/v2/features/query`, token as a **query param** (`VETRO_KEY` env), `limit=50000`.

- `app/Libraries/Vetro.php::getFiberMaps($filter,$file)` — `layer_ids=44`, `filter='"Status"="<filter>"'`; called with `Youve Got Service` → `fiber.geojson` and `Under Construction` → `fiberConstruction.geojson`.
- `Vetro::updateDrops()` — `layer_ids=17`; splits results by `Construction_Status` (`Installed`/`Ready to Install`) × `Placement` (`Aerial`/`Underground`) into `installed_aerial/installed_underground/uninstalled_aerial/uninstalled_underground.geojson`.
- `refresh_vetro_zmanger_areas` command (name misspelled in-repo) — `layer_ids=44`, TRUNCATE + reinsert `geodata.vetro_zmanager_zones`. Status mapping: `Youve Got Service`→`active`, `Under Construction`→`engineered`, else `planned`. Placement: `Aerial`→`aerial`, `Underground`→`underground`, `Underground & Aerial`→`both`, else `unknown`.

Schedule: daily 20:00 — getFiberMaps ×2, updateDrops, refresh zones, then push zone names into Sonar address `custom_field_id: 252` ("fiber project", skipping `undefined`).

### HTTP API (rate limit 180/min, CORS `*`)

**`GET /api/check/{lat}/{lon}`** — tests the point against every coverage file EXCEPT the four `installed_*`/`uninstalled_*` drop files. Response:

```json
{"data":{"counts":{"success":N,"failure":M},
         "filenames":{"success":["fiber","iw_wireless"],"failure":[...]}}}
```

Coverage names = filenames minus `.geojson`: `aerial, cnwave28, comesoon, commercial, fiberConstruction, fiber, fiber-wave-biz, fiber-wave-res, iw_wireless, pre_wired_1g, providence, underground, underline, utopia` (+ the four excluded drop files).

**`POST /api/projects`** — body is a raw JSON array of `{user_id, lat, lon}`. Tests each point against `fiber.geojson` only; response is a flat map `{ "<user_id>": "<polygon Name>" }` (e.g. `"SGU.SNRVR"`). Points in no polygon are **omitted** from the map (the reporting app's `"undefined"` sentinel comes from its own default, not this response); multiple matches → last polygon wins. Re-parses the 27 MB file per location (see defects).

**`GET /api/geojson/{filename}`** — serves raw coverage files.

**Vetro webhook** (`POST` on an obscure URL path that is the only "auth" — rotate and add real signature verification in any rebuild): consumes Z-Manager change events; acts when `meta.eventType` ∈ {`feature.created`,`feature.updated`}, `meta.propertyChanges` includes `Status`, and `data.properties.Status === 'Youve Got Service'`. Converts the polygon to WKT and finds newly serviceable points via `ST_Within(location, ST_GeomFromText(?, 4326))` against `geodata.temp_service_locations`; accumulates results to a local file for the (currently broken) Slack notifier.

### Spatial details

- MySQL side is SRID 4326 throughout; **WKT is built lat-lon reversed** (`array_reverse` on GeoJSON coords) — internally consistent because inserts and queries share the convention, but do not mix with standard lon-lat WKT.
- PHP `Point` is `new Point($lon, $lat)`; GeoJSON order is `[lon, lat]`.
- Only `Point`/`Polygon` GeoJSON types are handled; no `MultiPolygon` (multi-ring arrays are treated as multipolygon inside `Polygon`).
- Coordinate range checks use `assert()` — disabled in production, so bad coords pass silently.
- No spatial indexes on `vetro_zmanager_zones.area` / `temp_service_locations.location`; no migrations exist for the geodata tables.

## Selfservice portal

Customer signup funnel (Sonar/AMS provisioning). **No direct Vetro integration** — serviceability is a live call to geochecker on every address check; there is no cached Vetro data (only an append-only `address_checks` audit log on the `ssportal` connection).

Flow (`app/Http/Controllers/AddressSearchController.php`, route `GET checkservicesforaddress`):

1. Geocode: Utah state geocoder `api.mapserv.utah.gov` (`UT_DB_KEY`, accepts score ≥ 85) → fallback Google Maps Geocoding (`GOOGLE_MAPS_API_KEY`).
2. `GET https://geochecker.infowest.com/api/check/{lat}/{lon}` (URL hardcoded, no env var) → uses `data.filenames.success`.
3. Layer-name → service mapping: `fiber` → 1/Fiber (checked last, **wins ties**), `fiber-wave-res` → 2/FiberWave, `iw_wireless` → 3/Wireless, `utopia` → 4/Utopia; `fiberConstruction` present → `fiber_near = true`, returned as the key `fiber_consruction_near` (**misspelled, no "t" — it's part of the contract**). No Z-Manager "Coming Soon" handling exists.
4. Local overrides via `config/serviceability-rules.php`: rules with polygon `area` vertices or `cities` lists that can suppress/replace Sonar package offerings (e.g. a "landlord says no installs" polygon that zeroes out wireless). Ray-casting again, in `app/Libraries/serviceRules.php`.

If geocoding or geochecker fails, the response is empty `data` with `fiber_consruction_near: false` — indistinguishable from "not serviceable" (see defects).

## Contracts an SDI re-implementation must honor (or deliberately replace)

1. **`GET /api/check/{lat}/{lon}`** response shape (`data.counts` + `data.filenames.success[]` with the coverage names above) — selfservice matches those exact strings, including `fiberConstruction`.
2. **`POST /api/projects`** request/response shape — the reporting app (and its successor) depends on the `user_id → Name` map and treats missing keys as `undefined`.
3. **Sonar address `custom_field_id: 252`** receives the zone name daily.
4. **`iwdata.fiber_customers_by_project`** column meanings — dashboards chart `serviceable_drops` as "Active passings" and `unserviceable_drops` as "Future passings".
5. **Exact Vetro strings**: zone `Status` values (`Youve Got Service`, `Under Construction`, `Coming Soon`, `Available for Commercial`), drop `Construction_Status` (`Installed`, `Ready to Install`), `Placement` values, and the cross-connects `Construction Status` (space) key quirk.
6. **Layer IDs** 17/44/9/14/101 as currently mapped (resolve label→ID via `GET /v3/layers` at runtime instead of trusting these).
7. The misspelled selfservice keys (`fiber_consruction_near`, `avalible_packages`, `service_type_availible`) until selfservice itself is updated.

## Known defects — do not carry forward

- **"Future passings" over-counts**: the unserviceable filter is `Status !== 'Under Construction'`, which includes serviceable zones — not the complement of the serviceable set. Decide the intended semantics before porting.
- **v2 API + token-in-query-param** (geochecker): migrate to v3 with the `token` header.
- **Fixed `sleep(10)`** instead of export polling; no retry/backoff anywhere in either app.
- **27 MB GeoJSON re-parsed per point** in geochecker's hot paths; no caching. Replace with PostGIS + spatial indexes (the pattern already proven by the elevation commands).
- **TRUNCATE-then-insert without a transaction** on `vetro_zmanager_zones` and `fiber_users` — mid-refresh readers see an empty table.
- **First-coordinate-only drop containment**; multi-segment drops may be misattributed.
- **Swallowed exceptions** in the serviceable-zone containment loop; malformed geometries silently skip.
- **`accountType` vs `account_type`** alias mismatch in the reporting app's undefined-project branch.
- **Webhook has no signature verification** (obscure URL only) and the downstream Slack notifier is dead (a leftover `dd()` halts it).
- **Geochecker outage reads as "not serviceable"** in selfservice — a rebuild should distinguish errors from no-coverage.
- **Swapped lat/lon columns** in the `authenticate` DB service tables — any consumer must keep inverting them (or fix the data).
- `assert()`-based validation (no-op in production), `unserialize()` file storage, path-traversal check ordering in `/api/geojson`, and hardcoded internal webhook URLs — all flagged for replacement, not reuse.
