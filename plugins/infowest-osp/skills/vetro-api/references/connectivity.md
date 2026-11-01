# Network Connectivity API

Vetro FiberMap endpoints and schemas for querying and creating fiber connections.

## Table of Contents

- [Prerequisites: Validate and Build](#prerequisites-validate-and-build)
- [Creating Connections (ConnectionChange)](#creating-connections-connectionchange)
- [Connection Types and UI Visibility](#connection-types-and-ui-visibility)
- [Network endpoints (verified 2026-09-08)](#network-endpoints-verified-2026-09-08)
- [POST /v3/network/circuit\_details](#post-v3networkcircuit_details)
- [CableConnection Schema](#cableconnection)
- [EquipmentConnection Schema](#equipmentconnection)
- [ProvisioningInfo Schema](#provisioninginfo)

---

## Prerequisites: Validate and Build

Plans must pass **Validation and Build** in the Vetro UI before splicing or Fiber Manager works. This is not an API call, it's a UI workflow.

**Validation checks** (3 categories):
- **Missing Endpoints**: Fiber Cables must have Network Points on both ends
- **Stray Junctions**: Junctions can't connect cables with different IDs
- **Stacked Network Points**: Network Points at same geolocation (warning, not error; can continue to Build but may cause connectivity issues)

**Build process**: Splits Fiber Cable geometry at Network Points (when both have Build=Yes). This creates the topology that enables splicing. Two cables with different IDs at a Network Point show as "cut lines" in the Splice Diagram.

**Cross-plan visibility**: Validation includes all visible Plans as "Supporting Plans." If a cable endpoint references a Network Point in another Plan, that Plan must be toggled visible, or you get "Missing Endpoint" errors. Relevant for backbone/fiber feed projects that link between developments.

Without Build, Splice Diagram buttons are grayed out, circuit traces return empty results, and ConnectionChange actions have no visible effect in the UI.

### Post-Build Cable Segment Remapping

**Critical**: Build splits cable geometry at Network Points, creating new cable segment features with new vetro_ids. The original cable vetro_ids are destroyed. Any ConnectionChange payloads referencing pre-Build cable vetro_ids will fail with "cable not found at enclosure" or similar errors.

**Solution**: After Build, query post-Build cable segments from `GET /v3/features/query` (by plan_id, layer_ids 14/15/17) and build a remap dictionary: `{destroyed_cable_vetro_id: {enclosure_vetro_id: replacement_segment_vetro_id}}`.

**Matching strategy**: Name-first matching (post-Build segments retain the original cable's Name attribute), with geometry proximity as a disambiguator when multiple segments share the same name (which they always do, since they're splits of the same cable). Find the segment whose start or end coordinate is within tolerance (~11m in WGS84) of the target enclosure.

**Stacked network points**: Co-located network points (e.g., splice closure + handhole at same coordinate) require finding ALL enclosures within tolerance, not just the nearest. A single-nearest approach misses the second point and causes remap gaps.

**Scope**: The remap must cover ALL plans globally (not just the current project), because backbone cables are shared across subdivisions. Per-plan API queries are fine for rate-limit safety, but merge results across all plans before remapping.

---

## Creating Connections (ConnectionChange)

Strand-level fiber connections are created via the `Connection Change` action type within changesets (`POST /v3/changeset`). This is the **only API mechanism** for creating fiber connectivity. Confirmed working 2026-03-19. Three connection types are supported: cable-to-cable (splices), equipment-to-cable, and ONT-to-cable.

### ConnectionChange Payload

```json
{
  "type": "Connection Change",
  "description": "Optional description",
  "payload": {
    "from": { "type": "cable", "vetro_id": "uuid", "enclosure_vetro_id": "uuid" },
    "to":   { "type": "cable", "vetro_id": "uuid", "enclosure_vetro_id": "uuid" },
    "connections": {
      "create": [[1, 1], [2, 2], [3, 3]],
      "delete": []
    }
  }
}
```

### Interface Types for `from` and `to`

**CableInterfaceSide** (for fiber cables at an enclosure):

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `type` | `string` | Yes | Always `"cable"` |
| `vetro_id` | `string (uuid)` | Yes | Cable feature VETRO ID |
| `enclosure_vetro_id` | `string (uuid)` | Yes | Enclosure (splice closure, handhole, etc.) where the splice occurs |

**EquipmentInterfaceSide** (for splitters, ONTs, OLTs, patch panels):

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `type` | `string` | Yes | Always `"equipment"` |
| `vetro_id` | `string (uuid)` | Yes | Equipment feature VETRO ID |
| `side` | `string` | Yes | `"a"` or `"b"` |

### Connection Pairs

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `connections.create` | `array[array[int, int]]` | Yes | Pairs of `[from_strand, to_strand]` to create |
| `connections.delete` | `array[array[int, int]]` | Yes | Pairs to delete (use `[]` if not deleting) |

### Key Behaviors

- Changesets land in "Open" state (APPLY CHANGESET permission required for auto-apply, most tokens lack it)
- Approve changesets in the UI via Change Management > "Select All Changes" > "Apply Selected" > confirm "Apply" > "Close Change Set"
- Max ~200 ConnectionChange actions per changeset (body size limit, not action count -- 476 actions hit 413 Request Entity Too Large)
- Rate limit: Personal 10/10s, Integration 200/10s
- Vetro auto-infers fiber paths from splices (no manual circuit creation needed)
- Cable endpoints must spatially snap to network points for splice diagram to show in UI (confirmed: OSPInsight data snaps within 1cm)
- **"Unresolved changes" warning**: After applying, some changesets show a yellow alert with warning triangles on individual connections. This means Vetro's validator flagged some actions (cable not found at enclosure, port conflicts, etc.). Connections are still applied (green checkmarks) but flagged for optional review. Does NOT block Fiber Manager tracing. In production, 22 of 118 changesets (19%) had this warning. Can review by filtering Closed changesets and reopening flagged ones.

### Connection Type Examples

Three connection types are supported. All use the same ConnectionChange action but with different `from`/`to` interface types.

**Cable-to-cable (splice at a splice closure):**

```json
{
  "type": "Connection Change",
  "description": "Splice backbone to lateral at SC-00023111",
  "payload": {
    "from": {"type": "cable", "vetro_id": "backbone-cable-uuid", "enclosure_vetro_id": "splice-closure-uuid"},
    "to":   {"type": "cable", "vetro_id": "lateral-cable-uuid", "enclosure_vetro_id": "splice-closure-uuid"},
    "connections": {"create": [[1, 1], [2, 2], [3, 3]], "delete": []}
  }
}
```

**Equipment-to-cable (multiport/patch panel to cable):**

```json
{
  "type": "Connection Change",
  "description": "Connect MST port 3 to lateral strand 1",
  "payload": {
    "from": {"type": "equipment", "vetro_id": "multiport-uuid", "side": "a"},
    "to":   {"type": "cable", "vetro_id": "lateral-cable-uuid", "enclosure_vetro_id": "handhole-uuid"},
    "connections": {"create": [[3, 1]], "delete": []}
  }
}
```

**ONT-to-cable (ONT to drop cable):**

```json
{
  "type": "Connection Change",
  "description": "Connect ONT port 1 to drop strand 1",
  "payload": {
    "from": {"type": "equipment", "vetro_id": "ont-uuid", "side": "a"},
    "to":   {"type": "cable", "vetro_id": "drop-cable-uuid", "enclosure_vetro_id": "service-location-uuid"},
    "connections": {"create": [[1, 1]], "delete": []}
  }
}
```

---

## Connection Types and UI Visibility

Different connection types appear in different Vetro UI diagrams. This matters for spot-checking and troubleshooting.

| Connection Type | UI Location | Visual |
|----------------|-------------|--------|
| Cable-to-cable (splices) | **Splice Diagram** | Fiber strand lines between cables |
| Equipment-to-cable (multiport, patch panel) | **Equipment Diagram** | Yellow multiport icon with ports |
| ONT-to-cable | **Equipment Diagram** | ONT icon with port connections |

Don't expect to see equipment connections in the Splice Diagram, or cable splices in the Equipment Diagram. They're separate views.

**Fiber Manager** is the primary tool for end-to-end connectivity tracing, and the correct way to validate ConnectionChange splices (not circuit_details API, which only returns provisioned circuits):
- **Shortest Path Trace**: Finds path with fewest features (default). Use this to validate post-migration connectivity -- confirmed working for ConnectionChange splices in production (Saratoga Springs: SL -> drop -> flower pot -> handhole -> backbone -> pedestal, Fiber Paths (1) returned).
- **Connected Path Trace**: Finds fully spliced fiber paths. Returns "No path exists" error if chain is broken. Note: the "Connected" option in the Path Type dropdown may not persist in all sessions; Shortest still validates topology.
- **Terminal Path Finder**: From a starting location, finds all possible termination points
- **Strand Inspector**: Arrow icon in Splice Diagram, shows Circuit/Reserved/Leased paths per fiber

---

## Network endpoints (verified 2026-09-08)

The live spec is served at **`GET /v3/spec`** (OpenAPI 3.0.1, Integrations API **3.1.0**, 53 paths / 67 operations). It is authoritative and newer than the endpoint tables elsewhere in this skill — check it before concluding an endpoint does not exist. Four `/v3/network/*` operations exist:

| Method | Path | Summary | Permissions |
|--------|------|---------|-------------|
| `POST` | `/v3/network/circuit_details` | Get Circuits by Feature | `PUBLIC_READ_API_ACCESS`, `PUBLIC RETRIEVE CIRCUIT DETAILS` |
| `POST` | `/v3/network/circuit_data` | Get Circuit Data | same |
| `POST` | `/v3/network/terminals` | Bulk network terminals | same |
| `GET` | `/v3/network/provisioning/{vetro_id}` | Get Provisioning Details | `PUBLIC_WRITE_API_ACCESS`, `PUBLIC GET PROVISIONING DATA`, `ENHANCED_NETWORK_GRAPH_ORG` |

The first three share one permission set and are **confirmed working on the InfoWest token**. `provisioning` requires a write scope plus the `ENHANCED_NETWORK_GRAPH_ORG` org entitlement — untested.

### The two-step strand lookup

`circuit_details` takes `vetro_ids` and returns `fiberpath_id`s; `circuit_data` takes those `fiberpath_ids` and returns the strand detail. This is the closest thing to an API-readable splice assignment.

```bash
curl -sS -X POST 'https://api.vetro.io/v3/network/circuit_details' -H "token: $VETRO_API_TOKEN" -H 'Content-Type: application/json' -d '{"vetro_ids":["38533ccd-f93a-4f15-81c0-301ab0c03526"]}'

curl -sS -X POST 'https://api.vetro.io/v3/network/circuit_data' -H "token: $VETRO_API_TOKEN" -H 'Content-Type: application/json' -d '{"fiberpath_ids":[1757,1758]}'
```

`circuit_data` returns per fiberpath: `type`, `attributes` (circuit `ID`, `Note`, `A-Location`, `Z-Location`), plus `start_data` and `end_data` each carrying `vetro_id`, `ID` (cable), `mappable_point_vetro_id`, `mappable_point_ID` (the A/Z structure), `type`, **`fiber_number`**, and `side`.

Verified on plan 1178 (Strawberry Fields Phase 1&2, `Hurricane (HUR) 2 Engineered`): 6 `reserved` fiberpaths, all TW-00000667 → SL-\* on fiber 1→1, e.g. `GO-SHW036(TBD-1)` start `J-TOWER-P/SHW031` → end `DR-00020141`.

**Scope caveat carried over from `circuit_details`:** these return *provisioned* paths (reserved/leased/Quick Connect). Features with physical splices but no circuit return `"fiberpaths":[]` — in the 1178 test the closure, backbone and distribution cables each returned 6, while a drop cable and a service location returned 0. So a `[]` means "no circuit provisioned", **not** "not spliced".

### `POST /v3/network/terminals` gotchas

- **Point geometry only.** Passing a cable returns `400 {"message":"Feature with vetroId ... has unsupported geometry type LineString"}`. Filter to point features before calling, or one bad id fails the whole batch.
- Response is a **map** keyed by source `vetro_id` → array of `{parent, equipment}` descriptors. `equipment` is frequently `null` (5 of 64 populated on the 1178 closure).
- Proxied from FiberMap v2. Useful for "what terminals are reachable from here" — the closure returned 64 descriptors (NAP-\*, splitter IDs); a single service location returned 1 (`NAP-00001321`).

---

## `POST /v3/network/circuit_details`

Return circuit information for all fiberpaths that intersect the given features.

**IMPORTANT**: This endpoint returns *provisioned* circuits (Reserved Paths, Leased Paths, circuits created via Quick Connect), NOT raw physical splices from ConnectionChange. After a connectivity migration using ConnectionChange, this endpoint will return `[]` for all features until circuits are explicitly provisioned on top of the physical splices. Use **Fiber Manager Connected Path Trace** in the UI to verify physical splice connectivity.

- **Operation ID:** `getCircuitDetails`
- **Tags:** `Read`
- **Rate Limit Tier:** `medium`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC RETRIEVE CIRCUIT DETAILS`

### Request Body

The Vetro IDs of the features to retrieve circuits by.

Content-Type: `application/json`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `vetro_ids` | `array[string (uuid)]` | Yes | No | Feature VETRO IDs |

### Responses

#### 200 - OK

Content-Type: `application/json`

Type: `array[object]`

**Array item properties:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `vetro_id` | `string` | Yes | No |  |
| `fiberpaths` | `array[object]` | Yes | No |  |

**`fiberpaths[]` item properties:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `fiberpath_id` | `number` | No | No |  |
| `type` | `string` | No | No |  |
| `ID` | `string` | No | No |  |
| `attributes` | `object` | No | No |  |

#### 400 - Bad Request

Content-Type: `application/json`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `message` | `string` | No | No |  |
| `errors` | `object` | No | No |  |

**`errors` properties:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `path` | `string` | No | No |  |
| `message` | `string` | No | No |  |
| `errorCode` | `string` | No | No |  |

#### 401 - Unauthorized

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `error` | `string` | No | No |  |

#### 403 - Forbidden

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `error` | `string` | No | No |  |

#### 404 - Not Found

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `error` | `string` | No | No |  |

#### 415 - Unsupported Media Type

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `message` | `string` | No | No |  |
| `errors` | `object` | No | No |  |

**`errors` properties:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `path` | `string` | No | No |  |
| `message` | `string` | No | No |  |
| `errorCode` | `string` | No | No |  |

### Example Request

```bash
curl -X POST 'https://api.vetro.io/v3/network/circuit_details' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "vetro_ids": [
      "12345678-1234-1234-1234-123456789012"
    ]
  }'
```

---

## `CableConnection`

Represents a connection to a specific fiber within a cable feature.

Type: `object` | Nullable: Yes

```json
{
  "type": "cable",
  "ID": "FAT-000001",
  "vetro_id": "12345678-1234-1234-1234-123456789012",
  "fiber_number": 1,
  "layer_id": 2
}
```

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | Always `"cable"` |
| `ID` | `string` | No | No | Feature ID |
| `vetro_id` | `string` | No | No | Feature VETRO UUID |
| `layer_id` | `integer` | No | No | Layer the cable belongs to |
| `fiber_number` | `number` | No | No | Fiber strand number within the cable |

---

## `EquipmentConnection`

Represents a connection to a specific port on an equipment feature.

Type: `object` | Nullable: Yes

```json
{
  "type": "equipment",
  "ID": "EQT-000001",
  "vetro_id": "12345678-1234-1234-1234-123456789012",
  "port_side": "a",
  "port_number": 1,
  "layer_id": 15
}
```

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | Always `"equipment"` |
| `ID` | `string` | No | No | Feature ID |
| `vetro_id` | `string` | No | No | Feature VETRO UUID |
| `layer_id` | `integer` | No | No | Layer the equipment belongs to |
| `port_side` | `string` | No | No | Side of the port (e.g. `"a"`) |
| `port_number` | `number` | No | No | Port number on the equipment |

---

## `ProvisioningInfo`

Full provisioning chain from service location through drop cable and upstream equipment connections. This schema models the connectivity path from a subscriber location back toward the headend.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `service_location` | `object` | No | No | The subscriber/service location |
| `drop_cable` | `object` | No | No | Drop cable connecting the service location |
| `equipment_connections` | `array[object]` | No | No | Equipment along the path |

### `service_location`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `vetro_id` | `string` | No | No | Example: `12345678-1234-1234-1234-123456789012` |
| `ID` | `string` | No | Yes | Example: `SL-000001` |
| `status` | `string` | No | Yes | Example: `available` |
| `lifecycle_group` | `string` | No | Yes | Example: `available` |
| `address` | `string` | No | No | Example: `123 Main St` |
| `upstream_connection` | `object` | No | Yes | Connection toward the network |

#### `service_location.upstream_connection`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `ID` | `string` | No | No | Example: `DR-000002` |
| `vetro_id` | `string` | No | No | Example: `12345678-1234-1234-1234-123456789012` |
| `status` | `string` | No | Yes | Example: `constructed` |
| `connection` | `object` | No | No | Port/fiber connection details |

#### `service_location.upstream_connection.connection`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `port_number` | `number` | No | No | Example: `1` |
| `connects_to` | `CableConnection \| EquipmentConnection` | No | No | What this port connects to (oneOf) |

**`connects_to` (oneOf):**

Variant 1, [CableConnection](#cableconnection):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"cable"` |
| `ID` | `string` | No | No |  |
| `vetro_id` | `string` | No | No |  |
| `layer_id` | `integer` | No | No |  |
| `fiber_number` | `number` | No | No |  |

Variant 2, [EquipmentConnection](#equipmentconnection):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"equipment"` |
| `ID` | `string` | No | No |  |
| `vetro_id` | `string` | No | No |  |
| `layer_id` | `integer` | No | No |  |
| `port_side` | `string` | No | No |  |
| `port_number` | `number` | No | No |  |

---

### `drop_cable`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `ID` | `string` | No | No | Example: `DR-000001` |
| `vetro_id` | `string` | No | No | Example: `12345678-1234-1234-1234-123456789012` |
| `status` | `string` | No | Yes | Example: `constructed` |
| `length` | `string` | No | No | Example: `1000 ft` |
| `upstream_connection` | `object` | No | Yes | What this drop cable connects to upstream |

#### `drop_cable.upstream_connection`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `parent_vetro_id` | `string` | No | No | Example: `12345678-1234-1234-1234-123456789012` |
| `parent_ID` | `string` | No | No | Example: `FAT-000001` |
| `layer_id` | `integer` | No | No |  |
| `connection` | `object` | No | No | Fiber/port connection details |

#### `drop_cable.upstream_connection.connection`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `fiber_number` | `number` | No | No | Example: `1` |
| `connects_to` | `CableConnection \| EquipmentConnection` | No | No | What this fiber connects to (oneOf) |

**`connects_to` (oneOf):**

Variant 1, [CableConnection](#cableconnection):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"cable"` |
| `ID` | `string` | No | No |  |
| `vetro_id` | `string` | No | No |  |
| `layer_id` | `integer` | No | No |  |
| `fiber_number` | `number` | No | No |  |

Variant 2, [EquipmentConnection](#equipmentconnection):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"equipment"` |
| `ID` | `string` | No | No |  |
| `vetro_id` | `string` | No | No |  |
| `layer_id` | `integer` | No | No |  |
| `port_side` | `string` | No | No |  |
| `port_number` | `number` | No | No |  |

---

### `equipment_connections[]`

Each item represents an equipment feature along the connectivity path.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `parent_vetro_id` | `string` | No | No | VETRO ID of the parent feature |
| `parent_ID` | `string` | No | Yes | ID of the parent feature |
| `layer_id` | `integer` | No | No | Layer of the parent feature |
| `equipment` | `array[object]` | No | No | Equipment items at this location |

#### `equipment_connections[].equipment[]`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `vetro_id` | `string` | No | No | Equipment VETRO UUID |
| `layer_id` | `integer` | No | No | Layer the equipment belongs to |
| `ID` | `string` | No | Yes | Equipment feature ID |
| `connections` | `object` | No | No | Downstream and upstream connections |

#### `equipment_connections[].equipment[].connections`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `down_stream` | `object` | No | Yes | Connection toward the subscriber |
| `up_stream` | `object` | No | Yes | Connection toward the headend |

Both `down_stream` and `up_stream` share the same structure:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `port_side` | `string` | No | No | Side of the port |
| `port_number` | `number` | No | No | Port number |
| `connects_to` | `CableConnection \| EquipmentConnection` | No | No | What this port connects to (oneOf) |

**`connects_to` (oneOf):**

Variant 1, [CableConnection](#cableconnection):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"cable"` |
| `ID` | `string` | No | No |  |
| `vetro_id` | `string` | No | No |  |
| `layer_id` | `integer` | No | No |  |
| `fiber_number` | `number` | No | No |  |

Variant 2, [EquipmentConnection](#equipmentconnection):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"equipment"` |
| `ID` | `string` | No | No |  |
| `vetro_id` | `string` | No | No |  |
| `layer_id` | `integer` | No | No |  |
| `port_side` | `string` | No | No |  |
| `port_number` | `number` | No | No |  |
