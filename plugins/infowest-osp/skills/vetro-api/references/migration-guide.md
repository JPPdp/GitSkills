# Fiber Network Migration into Vetro FiberMap

Guide for migrating fiber network data from any source system into Vetro FiberMap via the REST API. Based on production experience migrating ~51k features across 57 projects into 13 regional projects.

---

## Table of Contents

- [Migration-Critical Endpoints](#migration-critical-endpoints)
- [Pre-Migration Discovery](#pre-migration-discovery)
- [Recommended Architecture: Two-Phase Upload](#recommended-architecture-two-phase-upload)
- [Batch Upload via POST /v3/features](#batch-upload-via-post-v3features)
- [Retry and Rate Limit Strategy](#retry-and-rate-limit-strategy)
- [Equipment Required Fields](#equipment-required-fields)
- [Invalid Parent-Child Layer Combinations](#invalid-parent-child-layer-combinations)
- [Common Layer Mappings](#common-layer-mappings)
- [Geometry Conversion](#geometry-conversion)
- [Connectivity Model](#connectivity-model)
- [Cleanup Procedures](#cleanup-procedures)
- [Post-Migration Validation](#post-migration-validation)
- [OSPInsight-Specific Notes](#ospinsight-specific-notes)

---

## Migration-Critical Endpoints

| Step | Endpoint | Method | Purpose |
|------|----------|--------|---------|
| 1 | `/v3/layers` | GET | Discover layer IDs and attribute schemas |
| 2 | `/v3/lifecycle` | GET | Get status IDs and lifecycle types |
| 3 | `/v3/plans` | GET | List existing projects and plans |
| 4 | `/v3/projects` | POST | Create a project (one per region/market area) |
| 5 | `/v3/plans` | POST | Create a plan within a project (one per subdivision/backbone) |
| 6 | `/v3/features` | POST | Create features (batch array, returns vetro_ids) |
| 7 | `/v3/features/query` | GET | Query features to verify imports |
| 8 | `/v3/plans/{plan_id}/details` | GET | Verify feature counts per layer |

**Avoid** `POST /v3/changeset` for bulk import. It requires the APPLY CHANGESET permission that most personal tokens lack. `POST /v3/features` works with standard write permissions and returns `vetro_id` UUIDs directly.

---

## Pre-Migration Discovery

Before creating features, discover the target Vetro instance's configuration:

```python
# 1. Get all layers and their attribute schemas
layers = client.get("/v3/layers")
layer_map = {l["label"]: l for l in layers["layers"]}

# 2. Get lifecycle statuses
lifecycle = client.get("/v3/lifecycle")
status_map = {s["label"]: s["id"] for s in lifecycle["feature_statuses"]}

# 3. See existing projects/plans
plans = client.get("/v3/plans")
```

Key things to note from layer discovery:
- `available_attributes` defines what property keys the layer accepts
- `mappable` indicates whether the layer renders on the map (equipment is not mappable)
- `feature_type` determines the layer's role (equipment types use null geometry)
- `geom_type` must match your feature geometry type exactly

---

## Recommended Architecture: Two-Phase Upload

For any migration involving equipment (ONTs, splitters, OLTs, patch panels), use a two-phase upload:

### Phase 1: Upload Mappable Features

Upload all features that have their own geometry:
- Network points (handholes, pedestals, vaults, splice closures, cabinets)
- Service locations (buildings/addresses)
- Fiber cables (backbone, lateral, drop)
- Infrastructure (ducts, conduits, poles)

Capture the `vetro_id` from each response. Build an `osp_id -> vetro_id` mapping.

### Phase 2: Upload Equipment

Upload equipment features with `geometry: null` and `parent_vetro_id` resolved from Phase 1:
- ONTs, OLTs, splitters, patch panels, multiports
- Any feature that lives "inside" a network point

```python
# Phase 1: upload mappable features, capture vetro_ids
vetro_id_map = {}
for batch in batched(mappable_features, 100):
    response = client.post("/v3/features", json={
        "features": batch,
        "unit": "imperial",
    })
    # Response order matches request order
    for i, created in enumerate(response):
        osp_id = batch_osp_ids[i]
        vetro_id_map[osp_id] = created["x-vetro"]["vetro_id"]

# Phase 2: upload equipment with resolved parents
for entry in equipment_features:
    parent_ref = entry["housing"]  # source system's parent reference
    if parent_ref in vetro_id_map:
        entry["x-vetro"]["parent_vetro_id"] = vetro_id_map[parent_ref]
        entry["geometry"] = None
```

---

## Batch Upload via POST /v3/features

### Batch Size

**Use 100 features per batch.** Vetro has a ~1MB body size limit (not a feature count limit). LineString geometries with many coordinates are large. 100 is the safe ceiling that works for all geometry types.

### Request Format

```json
{
  "features": [
    {
      "type": "Feature",
      "geometry": {"type": "Point", "coordinates": [-81.5, 30.2]},
      "x-vetro": {"plan_id": 12, "layer_id": 28, "status_id": 2},
      "properties": {"Name": "HH-001", "Build": "Underground"}
    }
  ],
  "unit": "imperial"
}
```

### Response

Returns an array of created `VetroFeature` objects. **Response order matches request order.** Each has `x-vetro.vetro_id` (UUID) assigned by Vetro.

### Property Key Matching

Property keys must exactly match the layer's `available_attributes` (from `GET /v3/layers`). Keys are case-sensitive. Unknown keys are silently dropped.

---

## Retry and Rate Limit Strategy

Vetro's rate limits are aggressive during bulk operations. Production-tested configuration:

```python
MAX_RETRIES = 7
BASE_DELAY = 2.0   # seconds
MAX_DELAY = 60.0   # seconds

for attempt in range(MAX_RETRIES + 1):
    response = session.post(url, json=payload)

    if response.status_code == 429:
        retry_after = float(response.headers.get("Retry-After", BASE_DELAY * (2 ** attempt)))
        jitter = random.uniform(0, 0.5)
        delay = min(retry_after + jitter, MAX_DELAY)
        time.sleep(delay)
        continue

    if response.status_code >= 500:
        delay = min(BASE_DELAY * (2 ** attempt) + random.uniform(0, 0.5), MAX_DELAY)
        time.sleep(delay)
        continue

    if response.status_code == 401:
        raise AuthError("Check token")

    if response.status_code >= 400:
        raise ClientError(response.text)  # Not retryable

    return response.json()
```

Key behaviors:
- Retry on 429 (rate limit) and 5xx (server error)
- Never retry on 401 (auth) or other 4xx (client error)
- Respect `Retry-After` header when present on 429
- Add random jitter (0-0.5s) to prevent thundering herd
- Retry network errors (connection refused, timeout) with same backoff

---

## Equipment Required Fields

Despite Vetro's layer schema reporting all attributes as optional (`is_required: false`), these fields are enforced at upload time and will cause 400 errors if missing:

| Layer | Required Field | API Key | Suggested Default |
|-------|---------------|---------|-------------------|
| ONT | Number of Ports | `Number of Ports` | 1 |
| OLT Card | Number of Ports | `Number of Ports` | 4 |
| Multiport | Number of Ports | `Number of Ports` | 8 |
| Patch Panel | Number of Ports | `Number of Ports` | 12 |
| Splitter | Splitter Configuration | `Splitter Configuration` | "1:8" |
| FTP | Number of Ports | `Number of Ports` | 12 |

Always provide these fields when creating features on these layers, even if the source data doesn't have a value.

---

## Invalid Parent-Child Layer Combinations

Vetro enforces which equipment layers can be children of which network point layers. These combinations are rejected at upload. Pre-filter them during extraction to avoid batch failures.

| Child Layer (Equipment) | Valid Parents (Tested) | Rejected Under |
|------------------------|----------------------|----------------|
| Multiport (11) | Handhole (28), Pedestal (42), Cabinet (43) | Service Location (26), Vault (41), others |
| ONT (39) | Service Location (26), Pedestal (42) | Handhole (28), Cabinet (43), and others |
| Patch Panel (37) | Cabinet (43) and others | Handhole (28) |
| OLT Card (737) | Cabinet (43) and others | Handhole (28) |

**These constraints are configurable**, not hardcoded. They're instance-level defaults set during onboarding. Vetro support (support@vetrofibermap.com) can add associations per their "Adding and Configuring Equipment" docs. If your migration needs a combo that's blocked, file a support ticket rather than working around it.

**Note**: Multiport under Pedestal and Cabinet is not a default association. It was added to the FFH instance by Vetro support on 2026-03-23 after filing a support ticket. New instances will likely need the same request.

**Note**: Layer IDs are instance-specific. Discover your instance's IDs via `GET /v3/layers`. The names above are the standard Vetro layer names.

---

## Common Layer Mappings

Typical mapping from fiber network source data to Vetro layers:

### Network Points (Point geometry, mappable)

| Source Entity | Vetro Layer | Feature Type |
|--------------|-------------|-------------|
| Handhole | Handhole | `network_point` |
| Pedestal | Pedestal | `network_point` |
| Vault | Vault | `network_point` |
| Flower Pot | Flower Pot | `network_point` |
| Splice Closure | Splice Closure | `network_point` |
| FDH / Cabinet | Cabinet or FAT | `network_point` |
| Central Office | Central Office | `chief_office` |
| Building / Address | Service Location | `service_location` |
| Junction | Junction | `junction` |

### Fiber Cables (LineString geometry, mappable)

Classify by fiber count or cable role:

| Cable Type | Vetro Layer | Typical Fiber Count |
|-----------|-------------|-------------------|
| Backbone / Feeder | Backbone | 25+ fibers |
| Lateral / Distribution | Lateral | 5-24 fibers |
| Drop | Drop | 1-4 fibers |
| Pigtail | Pigtail | 1-2 fibers |

### Infrastructure (LineString or Point geometry, mappable)

| Source Entity | Vetro Layer | Feature Type |
|--------------|-------------|-------------|
| Route / Pathway | Duct | `duct` |
| Conduit | Duct or Microduct | `duct` / `micro_duct` |
| Pole | Pole | `pole` |

**Note**: Many source systems have a "Route" entity representing the physical pathway between structures. Map these to **Duct** for the conduit infrastructure. Cables carry their own LineString geometry on the cable layers. **Import both ducts and cables** -- ducts represent the physical containment (conduit pipes), cables represent the optical fiber. Vetro's Line Offsetting feature handles the visual overlap. Importing conduit data provides field teams with visibility into underground infrastructure, enables capacity planning, and captures stub-outs (future connection points) even where no cable is designed yet.

### Equipment (null geometry, needs parent_vetro_id)

| Source Entity | Vetro Layer | Feature Type | Key Required Field |
|--------------|-------------|-------------|-------------------|
| ONT | ONT | `equipment_nxn` | Number of Ports |
| OLT | OLT Card | `equipment_olt` | Number of Ports |
| Splitter | Splitter | `equipment_splitter` | Splitter Configuration |
| Patch Panel | Patch Panel | `equipment_nxn` | Number of Ports |
| Multiport | Multiport | `equipment_nxn` | Number of Ports |

---

## Layer Discipline

Don't mix asset types across layers, even if they share the same physical routing. Keep aerial spans separate from underground conduits. This matters for accurate cost estimation, BOM generation, and construction planning in Vetro.

## Project Organization

Group subdivisions into **regional market-area projects** (e.g., FL-JAX for Florida Jacksonville) with one plan per subdivision. Backbone/fiber feed infrastructure gets dedicated plans within the same regional project. This scales better than one project per subdivision (fewer projects to manage, logical grouping by metro area).

## Naming Conventions

Use `[SubdivAcronym]-[AssetCode]-[OspId]` pattern. Examples: `SRTGA-HH-12345` (Saratoga Handhole), `BCNLK-BB-25633` (Beacon Lake Backbone). Preserve original names in a "Legacy Name" custom attribute for cross-reference.

**Avoid redundant naming**: Don't embed device type in both the name and a prefix. If the asset code already says "MP" (Multiport), don't also prepend "MST". Use a custom attribute (e.g., "Device Type") for form factor metadata. Names should be concise for mobile field use.

## Plan Sizing

Vetro enforces a hard cap on Service Locations per Plan. Exceeding it fails silently. If a project has thousands of service locations, split into multiple Plans (e.g., by phase or geographic sub-area). One Plan per development project works for most residential FTTH builds.

## Geometry Conversion

Vetro accepts standard GeoJSON. Common source format conversions:

### WKB Hex (PostGIS) to GeoJSON

```python
from shapely import wkb
from shapely.validation import make_valid

def wkb_to_geojson(wkb_hex: str) -> dict | None:
    if not wkb_hex:
        return None
    geom = wkb.loads(bytes.fromhex(wkb_hex))
    if not geom.is_valid:
        geom = make_valid(geom)  # Fix self-intersections, etc.
    return geom.__geo_interface__
```

### Shapefile to GeoJSON

```python
import fiona

with fiona.open("network.shp") as src:
    for feature in src:
        geojson = feature["geometry"]  # Already GeoJSON-compatible
```

### Key Geometry Rules

- Coordinate order: `[longitude, latitude]` (GeoJSON standard)
- Vetro expects EPSG:4326 (WGS84)
- Self-intersecting polylines or malformed polygons will be rejected. Pre-validate with Shapely's `make_valid()`
- Equipment features must have `geometry: null` (not missing, not empty string)
- Mappable features must have valid geometry (null geometry on a mappable layer is rejected)

---

## Connectivity Model

Vetro uses a strand-level topological routing model for fiber connectivity. The `Connection Change` action in changesets (`POST /v3/changeset`) creates strand-level connections programmatically. This has been validated in production across all three connection types:

- **Cable-to-cable** (splices at splice closures): Confirmed working, visible in Splice Diagram
- **Equipment-to-cable** (multiport/patch panel to cable): Confirmed working, visible in Equipment Diagram
- **ONT-to-cable** (ONT to drop cable): Confirmed working, visible in Equipment Diagram

See [connectivity.md](connectivity.md) for payload examples of all three types.

**Recommended approach for migrations**: Import physical assets first (structures, cables, equipment), then create connectivity via the ConnectionChange API. Transform source system splice/connection records into ConnectionChange payloads. Changesets land in "Open" state and must be approved in the Vetro UI (Change Management > Apply Selected > Close Change Set).

**Critical prerequisite**: Plans must pass **Validate and Build** in the Vetro UI before splicing or Fiber Manager works. Build splits cable geometry at Network Points to create the topology. See [connectivity.md](connectivity.md#prerequisites-validate-and-build) for details.

**Post-Build cable remapping required**: Build destroys original cable vetro_ids by splitting cables into segments. ConnectionChange payloads must reference the post-Build segment vetro_ids, not the original tracker IDs. Query `GET /v3/features/query` with cable layer_ids after Build to discover the new segments, then build a remap dictionary keyed by destroyed cable vetro_id and enclosure vetro_id. See [connectivity.md](connectivity.md#post-build-cable-segment-remapping) for matching strategy.

**Changeset batch size**: Use ~200 ConnectionChange actions per changeset (not 1,000). The body size limit (~1MB) is the real constraint, same as feature uploads. 476 actions triggered 413 Request Entity Too Large in production.

**Common connectivity fallout categories**:
- `missing_vetro_id`: Source connections referencing assets that were never uploaded (equipment fallout from parent-child constraints, filtered cables, etc.). Not fixable via API, requires manual Vetro data entry.
- `invalid_housing`: Source connections at structures whose housing references don't resolve to a Vetro enclosure vetro_id. Often a data-quality issue in the source system.

Post-import connectivity verification:
- **Count reconciliation** (primary): compare source system connection counts against submitted ConnectionChange counts per project. This is the most reliable automated check.
- **Fiber Manager Shortest Path Trace** (manual, recommended): Use the Vetro UI to trace A-to-Z paths between a Service Location and a Handhole/Cabinet. This verifies physical splices are working end-to-end. Use Shortest (not Connected, which may not persist in the dropdown). Confirmed working after ConnectionChange migration: Saratoga Springs SL-00016655 -> HH-00002261 returned Fiber Paths (1) with full path through drop, flower pot, handhole, backbone, pedestal. Topology breaks appear as "Fiber Paths (0)" -- enable "Partial Paths?" checkbox to see where the break occurs.
- **`POST /v3/network/circuit_details`** (limited): This API only returns *provisioned* circuits (Reserved/Leased Paths from Quick Connect), NOT raw physical splices from ConnectionChange. It will return `[]` for all features after a connectivity migration until circuits are explicitly provisioned. Do not use this endpoint to validate ConnectionChange splices.
- Splice Diagram and Equipment Diagram spot-checks in the UI confirm individual connections were applied.

---

## Cleanup Procedures

To remove a failed import and re-upload:

```python
# 1. Query all features in the plan
features = client.get("/v3/features/query", params={
    "plan_ids": str(plan_id),
    "limit": 50000,
})

# 2. Delete features in small batches (100, not 500)
# The delete endpoint fails the ENTIRE batch if any vetro_id is missing
for i in range(0, len(vetro_ids), 100):
    batch = vetro_ids[i:i+100]
    try:
        client.post("/v3/features/delete", json={"vetro_ids": batch})
    except ApiError as e:
        if e.status_code == 404:
            # Fall back to one-by-one for stale IDs
            for vid in batch:
                try:
                    client.post("/v3/features/delete", json={"vetro_ids": [vid]})
                except ApiError:
                    pass  # Already gone

# 3. Delete the plan
client.delete(f"/v3/plans/{plan_id}")

# 4. Delete the project (prevents orphan in project list)
client.delete(f"/v3/projects/{project_id}")
```

**Critical**: Deleting a plan without deleting the project leaves an orphan in the Vetro project list. Always delete both.

---

## Post-Migration Validation

Five checks to verify a successful import:

### 0. Validate and Build (Required for Connectivity)

Before verifying connectivity, run Validate and Build in the Vetro UI for each plan. This is a prerequisite, not optional. Without it, Splice Diagrams are grayed out and circuit traces return empty. See [connectivity.md](connectivity.md#prerequisites-validate-and-build) for details on validation categories and cross-plan visibility requirements.

### 1. Feature Count Match

```python
details = client.get(f"/v3/plans/{plan_id}/details")
vetro_counts = {fc["layer_id"]: fc["count"] for fc in details["feature_count_by_layer"]}
# Compare against source data counts per layer
```

### 2. Geometry Spot Check

Query features and verify coordinates are within expected bounding box:

```python
features = client.get("/v3/features/query", params={
    "plan_ids": str(plan_id),
    "layer_ids": str(cable_layer_id),
    "limit": 10,
})
for f in features:
    coords = f["geometry"]["coordinates"]
    # Verify within expected geographic bounds
```

### 3. Parent-Child Integrity

Verify equipment features have valid parents:

```python
equipment = client.get("/v3/features/query", params={
    "plan_ids": str(plan_id),
    "layer_ids": ",".join(str(id) for id in equipment_layer_ids),
    "limit": 50000,
})
for f in equipment:
    parent_id = f["x-vetro"]["parent_vetro_id"]
    assert parent_id is not None, f"Orphaned equipment: {f['x-vetro']['vetro_id']}"
```

### 4. Bounding Box Sanity

All features should fall within expected geographic bounds (catches coordinate swap bugs or wrong projections).

---

## OSPInsight-Specific Notes

For migrations from IQGeo OSPInsight:

### Data Sources

- **CDIF exports** (per-project ZIPs) are the cleanest format: CSV data + `.fields` metadata
- **SQL dumps** (pg_dump) work for bulk loading into a local PostgreSQL for querying
- The `delta` schema typically contains the vast majority of the network (design-phase data), not just `data` (as-built)

### Key Field Patterns

- IDs use `table_name/numeric_id` format (e.g., `access_structure/16487`)
- Equipment `housing` field (not `in_structure`) contains the parent reference
- Geometry stored as WKB hex with SRID 4326
- `specification` field determines sub-type (e.g., handhole vs pedestal for `access_structure`)

### Classification

Map `access_structure` to specific Vetro layers by `specification` field:
- Specifications containing "handhole" -> Handhole layer
- Specifications containing "pedestal" -> Pedestal layer
- Specifications containing "flower pot" -> Flower Pot layer
- Specifications containing "vault" -> Vault layer

Classify `fiber_cable` by fiber count:
- <=4 fibers -> Drop
- 5-24 fibers -> Lateral
- 25+ fibers -> Backbone
