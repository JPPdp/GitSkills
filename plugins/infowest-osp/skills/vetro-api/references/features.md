# Features API

Base URL: `https://api.vetro.io`

Authentication: Pass your API token via the `token` header on every request.

---

## Table of Contents

- [POST /v3/features](#post-v3features) -- Create features
- [PATCH /v3/features](#patch-v3features) -- Update features
- [POST /v3/features/delete](#post-v3featuresdelete) -- Delete features
- [GET /v3/features/query](#get-v3featuresquery) -- Query features
- [Schemas](#schemas)

---

## POST /v3/features

Create new features. **This is the recommended endpoint for bulk data import** (preferred over changesets, which require the APPLY CHANGESET permission most tokens lack).

- **Operation ID:** `createFeatures`
- **Tags:** `Write`
- **Required Permissions:** `PUBLIC_WRITE_API_ACCESS`, `PUBLIC CREATE FEATURES`

**Production notes:**
- Body size limit is ~1MB (not a feature count limit). Batch at **100 features** per request for safety, especially with LineString geometries.
- Response is an array of created features. **Response order matches request order**, so you can map source IDs to vetro_ids by index.
- Equipment layers enforce undocumented required fields (e.g., ONT requires "Number of Ports", Splitter requires "Splitter Configuration"). See [migration-guide.md](migration-guide.md#equipment-required-fields) for the full list.

### Request Body

Required. Content-Type: `application/json`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `features` | `array[PostRequestFeature]` | Yes | No | Array of features to create |
| `unit` | `string` | No | Yes | Unit of measurement for length attributes. Enum: `metric`, `imperial` |

#### features[] item properties

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | Feature type. Example: `Feature` |
| `geometry` | [Geometry](#geometry) | Yes | No | GeoJSON geometry of the feature |
| `x-vetro` | `object` | Yes | No | Vetro-specific properties |
| `properties` | `object` | Yes | No | Feature attributes (layer-specific key/value pairs) |

#### x-vetro properties (create)

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `layer_id` | `integer` | Yes | No | ID of the target Vetro Layer. Example: `14` |
| `plan_id` | `integer` | Yes | No | ID of the target Vetro Plan. Example: `8` |
| `parent_vetro_id` | `string (uuid)` | No | Yes | UUID of a parent feature. Example: `1679f385-9d6e-417f-8e04-fd27b62f3fcd` |
| `material_template_id` | `integer` | No | Yes | Material Template ID. Example: `13` |
| `labor_template_id` | `integer` | No | Yes | Labor Template ID. Example: `14` |
| `hardware_template_id` | `integer` | No | Yes | Hardware Template ID. Example: `21` |
| `child` | [PostRequestFeatureChild](#postrequestfeaturechild) | No | No | Child feature to create with this parent |
| `status_id` | `number` | No | Yes | Feature status ID |

### Response 200

Array of created features. Content-Type: `application/json`

Type: `array[VetroFeature]`

Each item contains:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | Yes | No | Always `Feature` |
| `x-vetro` | `object` | Yes | No | Vetro metadata (see [VetroFeature x-vetro](#vetrofeature-x-vetro)) |
| `properties` | `object` | Yes | No | Feature attributes |
| `geometry` | [Geometry](#geometry) | Yes | No | Must be null if `parent_vetro_id` is not null |

### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ "message": "...", "errors": { "path": "...", "message": "...", "errorCode": "..." } }` |
| 401 | Unauthorized | `{ "error": "..." }` |
| 403 | Forbidden | `{ "error": "..." }` |
| 404 | Not Found | `{ "error": "..." }` |
| 429 | Too Many Requests | `{ "error": "..." }` |

### Example: Create a point feature

```bash
curl -X POST 'https://api.vetro.io/v3/features' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "features": [
      {
        "type": "Feature",
        "geometry": {
          "type": "Point",
          "coordinates": [-81.5158, 30.1532]
        },
        "x-vetro": {
          "layer_id": 14,
          "plan_id": 8
        },
        "properties": {
          "Name": "HH-A001",
          "Description": "Handhole at Main & 3rd"
        }
      }
    ],
    "unit": "imperial"
  }'
```

### Example: Create a linestring feature

```bash
curl -X POST 'https://api.vetro.io/v3/features' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "features": [
      {
        "type": "Feature",
        "geometry": {
          "type": "LineString",
          "coordinates": [
            [-81.5158, 30.1532],
            [-81.5162, 30.1538],
            [-81.5170, 30.1545]
          ]
        },
        "x-vetro": {
          "layer_id": 22,
          "plan_id": 8
        },
        "properties": {
          "Name": "RT-001",
          "Fiber Count": 48
        }
      }
    ]
  }'
```

### Example: Create a feature with a child

```bash
curl -X POST 'https://api.vetro.io/v3/features' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "features": [
      {
        "type": "Feature",
        "geometry": {
          "type": "Point",
          "coordinates": [-81.5158, 30.1532]
        },
        "x-vetro": {
          "layer_id": 14,
          "plan_id": 8,
          "child": {
            "type": "Feature",
            "x-vetro": {
              "layer_id": 30,
              "plan_id": 8
            },
            "properties": {
              "Name": "EQ-001"
            }
          }
        },
        "properties": {
          "Name": "Junction-A1"
        }
      }
    ]
  }'
```

---

## PATCH /v3/features

Update existing features.

- **Operation ID:** `updateFeatures`
- **Tags:** `Write`
- **Required Permissions:** `PUBLIC_WRITE_API_ACCESS`, `PUBLIC UPDATE FEATURES`

### Request Body

Required. Content-Type: `application/json`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `features` | `array[PatchRequestFeature]` | Yes | No | Array of features to update |
| `unit` | `string` | No | Yes | Unit of measurement for length attributes. Enum: `metric`, `imperial` |

#### features[] item properties

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | Feature type. Example: `Feature` |
| `geometry` | [Geometry](#geometry) | No | No | Updated GeoJSON geometry |
| `x-vetro` | `object` | Yes | No | Vetro-specific properties (must include `vetro_id`) |
| `properties` | `object` | No | No | Updated feature attributes |

#### x-vetro properties (update)

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `vetro_id` | `string (uuid)` | **Yes** | No | UUID of the feature to update. Example: `1679f385-9d6e-417f-8e04-fd27b62f3fcd` |
| `layer_id` | `integer` | No | No | Move feature to a different layer. Example: `14` |
| `plan_id` | `integer` | No | No | Move feature to a different plan. Example: `8` |
| `parent_vetro_id` | `string (uuid)` | No | Yes | Set or change parent feature |
| `material_template_id` | `integer` | No | Yes | Material Template ID |
| `labor_template_id` | `integer` | No | Yes | Labor Template ID |
| `hardware_template_id` | `integer` | No | Yes | Hardware Template ID |
| `status_id` | `number` | No | Yes | Feature status ID |

Key difference from POST: `vetro_id` is **required** (identifies which feature to update). `layer_id` and `plan_id` are optional (only needed if moving the feature).

### Response 200

Array of updated features. Same structure as [POST response](#response-200).

### Error Responses

Same as [POST error responses](#error-responses).

### Example: Update feature attributes

```bash
curl -X PATCH 'https://api.vetro.io/v3/features' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "features": [
      {
        "x-vetro": {
          "vetro_id": "1679f385-9d6e-417f-8e04-fd27b62f3fcd"
        },
        "properties": {
          "Name": "HH-A001-Updated",
          "Status": "Constructed"
        }
      }
    ]
  }'
```

### Example: Update geometry and attributes

```bash
curl -X PATCH 'https://api.vetro.io/v3/features' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "features": [
      {
        "geometry": {
          "type": "Point",
          "coordinates": [-81.5160, 30.1534]
        },
        "x-vetro": {
          "vetro_id": "1679f385-9d6e-417f-8e04-fd27b62f3fcd",
          "status_id": 3
        },
        "properties": {
          "Name": "HH-A001-Relocated"
        }
      }
    ]
  }'
```

---

## POST /v3/features/delete

Delete features by Vetro ID. Note: This uses POST (not DELETE) with a JSON body.

- **Operation ID:** `deleteFeatures`
- **Tags:** `Write`
- **Required Permissions:** `PUBLIC_WRITE_API_ACCESS`, `PUBLIC DELETE FEATURES`

**Production note:** This endpoint fails the **entire batch** if any `vetro_id` is not found (404). Use small batches (100) and fall back to one-by-one deletion on 404 errors. See [migration-guide.md](migration-guide.md#cleanup-procedures) for the cleanup pattern.

### Request Body

Required. Content-Type: `application/json`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `vetro_ids` | `array[string (uuid)]` | Yes | No | UUIDs of features to delete. Min: 1, Max: 500. |

### Response 200

Array of deleted Vetro IDs.

Type: `array[string]`

### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ "message": "...", "errors": { "path": "...", "message": "...", "errorCode": "..." } }` |
| 401 | Unauthorized | `{ "error": "..." }` |
| 403 | Forbidden | `{ "error": "..." }` |
| 404 | Not Found | `{ "error": "..." }` |
| 429 | Too Many Requests | `{ "error": "..." }` |

### Example: Delete features

```bash
curl -X POST 'https://api.vetro.io/v3/features/delete' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "vetro_ids": [
      "1679f385-9d6e-417f-8e04-fd27b62f3fcd",
      "a1b4f3cd-8e9a-49f6-b2e6-7d583c4a2c45"
    ]
  }'
```

---

## GET /v3/features/query

Search for features matching given criteria.

- **Operation ID:** `queryFeatures`
- **Tags:** `Read`
- **Rate Limit Tier:** `medium`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC QUERY FEATURES`

### Query Parameters

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `offset` | `integer` | No | `0` | Number of records to skip. Min: 0 |
| `limit` | `integer` | No | `100` | Max results to return. Min: 1, Max: 50000 |
| `order` | `string` | No | -- | Sort order. Format: `attribute:ASC\|DESC`, comma-separated. Example: `plan:ASC,name:DESC,id:DESC` |
| `plan_ids` | `array[integer]` | No | -- | Filter by plan IDs. Example: `1,2` |
| `layer_ids` | `array[integer]` | No | -- | Filter by layer IDs. Example: `1,2` |
| `filter` | `string` | No | -- | Query filter expression (see [Filter Syntax](#filter-syntax)) |
| `included_vetro_ids` | `array[string (uuid)]` | No | -- | Limit results to specific Vetro IDs |
| `unit` | `string` | No | -- | Unit for length attributes. Enum: `metric`, `imperial` |

### Filter Syntax

The `filter` parameter accepts a SQL-like expression. Available properties: `material`, `layer`, `plan`, and any feature attribute name.

Operators:
- `=` exact match
- `~=` partial/fuzzy match

Combine with `AND`:

```
layer="Backbone" AND ID="BB-12345" AND plan="fiber-land" AND material~="Flex-Span"
```

### Response 200

Array of matching features. Content-Type: `application/json`

Type: `array[VetroFeature]`

Same structure as [POST response](#response-200), with the full [VetroFeature x-vetro](#vetrofeature-x-vetro) properties.

### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ "message": "...", "errors": { "path": "...", "message": "...", "errorCode": "..." } }` |
| 401 | Unauthorized | `{ "error": "..." }` |
| 403 | Forbidden | `{ "error": "..." }` |
| 429 | Too Many Requests | `{ "error": "..." }` |

Note: Query does not return 404. An empty array is returned when no features match.

### Example: Query all features in a plan

```bash
curl -X GET 'https://api.vetro.io/v3/features/query?plan_ids=8&limit=500' \
  -H 'token: YOUR_API_TOKEN'
```

### Example: Query with layer filter and pagination

```bash
curl -X GET 'https://api.vetro.io/v3/features/query?layer_ids=14,22&offset=100&limit=50&order=name:ASC' \
  -H 'token: YOUR_API_TOKEN'
```

### Example: Query with filter expression

```bash
curl -X GET 'https://api.vetro.io/v3/features/query?filter=layer%3D%22Backbone%22%20AND%20plan%3D%22Beacon%20Lake%22' \
  -H 'token: YOUR_API_TOKEN'
```

Unencoded filter value: `layer="Backbone" AND plan="Beacon Lake"`

### Example: Query specific features by Vetro ID

```bash
curl -X GET 'https://api.vetro.io/v3/features/query?included_vetro_ids=c837c019-5f62-4e1e-8a3d-9f7b2d8aebd3,a1b4f3cd-8e9a-49f6-b2e6-7d583c4a2c45' \
  -H 'token: YOUR_API_TOKEN'
```

---

## Schemas

### Geometry

All geometry follows GeoJSON. One of the following:

**No geometry** (string, for child/equipment features):

```json
""
```

**Point:**

```json
{
  "type": "Point",
  "coordinates": [-81.5158, 30.1532]
}
```

Coordinates: `[longitude, latitude]`. Exactly 2 values.

**LineString:**

```json
{
  "type": "LineString",
  "coordinates": [
    [-81.5158, 30.1532],
    [-81.5162, 30.1538],
    [-81.5170, 30.1545]
  ]
}
```

Each coordinate pair: `[longitude, latitude]`.

**Polygon:**

```json
{
  "type": "Polygon",
  "coordinates": [
    [
      [-81.5158, 30.1532],
      [-81.5162, 30.1538],
      [-81.5170, 30.1545],
      [-81.5158, 30.1532]
    ]
  ]
}
```

**MultiPolygon:**

```json
{
  "type": "MultiPolygon",
  "coordinates": [
    [
      [
        [-81.5158, 30.1532],
        [-81.5162, 30.1538],
        [-81.5170, 30.1545],
        [-81.5158, 30.1532]
      ]
    ]
  ]
}
```

---

### VetroFeature x-vetro

The `x-vetro` object on response features. Present on all feature responses (create, update, query).

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `layer_id` | `integer` | Yes | No | Layer ID. Example: `14` |
| `vetro_id` | `string (uuid)` | Yes | No | Feature UUID. Example: `1679f385-9d6e-417f-8e04-fd27b62f3fcd` |
| `plan_id` | `integer` | Yes | No | Plan ID. Example: `19` |
| `child_vetro_ids` | `array[string (uuid)]` | Yes | No | UUIDs of child features (e.g., equipment on a junction) |
| `feature_type` | `string` | Yes | Yes | Vetro feature categorization. See [VetroFeatureTypes](#vetrofeaturetypes) |
| `parent_vetro_id` | `string (uuid)` | Yes | Yes | Parent UUID, or null. Must be null if geometry is not null |
| `created_time` | `string (date-time)` | No | Yes | ISO 8601 creation timestamp |
| `last_edited_time` | `string (date-time)` | No | Yes | ISO 8601 last edit timestamp |
| `status_id` | `number` | Yes | Yes | Feature status ID |

---

### VetroFeatureTypes

Feature categorization within Vetro. Nullable.

Type: `string`

Valid values:

| Value | Category |
|-------|----------|
| `None` | No type assigned |
| `network_point` | Generic network point |
| `chief_office` | Central office |
| `junction` | Network junction |
| `service_location` | Customer service location |
| `network_line` | Network line segment |
| `nonnetwork_line` | Non-network line |
| `nonnetwork_point` | Non-network point |
| `nonnetwork_polygon` | Non-network polygon |
| `fiber_cable` | Fiber cable |
| `duct` | Duct/conduit |
| `micro_duct` | Micro duct |
| `micro_duct_bundle` | Micro duct bundle |
| `slack_loop` | Slack loop |
| `equipment_muxer` | Muxer equipment |
| `equipment_splitter` | Splitter equipment |
| `equipment_nxn` | NxN equipment |
| `equipment_mxn` | MxN equipment |
| `equipment_olt` | OLT equipment |
| `equipment_splice_closure` | Splice closure equipment |
| `hardware` | Hardware |
| `pole` | Pole |
| `record` | Record |
| `note` | Note/annotation |
| `path` | Path |
| `bridge_cable` | Bridge cable |

---

### VetroId

Feature identifier.

Type: `string (uuid)`
Example: `1679f385-9d6e-417f-8e04-fd27b62f3fcd`

---

### NullableVetroId

Same as VetroId but nullable. Used for `parent_vetro_id` and similar optional references.

Type: `string (uuid)`
Nullable: Yes

---

### NullableStatusId

Feature status identifier.

Type: `number`
Nullable: Yes

---

### NullableMaterialTemplateId

Material template reference.

Type: `integer`
Nullable: Yes
Example: `13`

---

### NullableLaborTemplateId

Labor template reference.

Type: `integer`
Nullable: Yes
Example: `14`

---

### NullableHardwareTemplateId

Hardware template reference.

Type: `integer`
Nullable: Yes
Example: `21`

---

### Unit

Length measurement unit.

Type: `string`
Nullable: Yes
Enum: `metric`, `imperial`

---

### PostRequestFeature

Feature object for POST /v3/features requests.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `Feature` |
| `geometry` | [Geometry](#geometry) | Yes | No | GeoJSON geometry |
| `x-vetro` | `object` | Yes | No | Must include `layer_id`, `plan_id`. See [x-vetro (create)](#x-vetro-properties-create) |
| `properties` | `object` | Yes | No | Feature attributes |

---

### PostRequestFeatureChild

Child feature attached to a parent during creation.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `Feature` |
| `x-vetro` | `object` | Yes | No | Must include `layer_id`, `plan_id` |
| `properties` | `object` | No | No | Child feature attributes |

x-vetro properties for child:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `layer_id` | `integer` | Yes | No | Layer ID |
| `plan_id` | `integer` | Yes | No | Plan ID |
| `parent_vetro_id` | `string (uuid)` | No | Yes | Explicit parent UUID (auto-set if omitted) |
| `material_template_id` | `integer` | No | Yes | Material Template ID |
| `labor_template_id` | `integer` | No | Yes | Labor Template ID |
| `hardware_template_id` | `integer` | No | Yes | Hardware Template ID |

Child features inherit geometry from their parent and should not specify their own.

---

### PostRequestFeatures

Array type wrapping `PostRequestFeature` items. Used as the `features` property in the POST request body.

Type: `array[PostRequestFeature]`

---

### PatchRequestFeature

Feature object for PATCH /v3/features requests.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `Feature` |
| `geometry` | [Geometry](#geometry) | No | No | Updated geometry (omit to keep current) |
| `x-vetro` | `object` | Yes | No | Must include `vetro_id`. See [x-vetro (update)](#x-vetro-properties-update) |
| `properties` | `object` | No | No | Updated attributes (omit to keep current) |

---

### PatchRequestFeatures

Array type wrapping `PatchRequestFeature` items. Used as the `features` property in the PATCH request body.

Type: `array[PatchRequestFeature]`

---

### VetroFeatureGeneric

Base feature object without geometry. Contains `type`, `x-vetro`, and `properties`.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | Yes | No | `Feature` |
| `x-vetro` | `object` | Yes | No | See [VetroFeature x-vetro](#vetrofeature-x-vetro) |
| `properties` | `object` | Yes | No | Feature attributes |

---

### VetroFeature

Full feature with geometry. Extends VetroFeatureGeneric by adding a `geometry` property. This is the shape returned by all feature endpoints.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | Yes | No | `Feature` |
| `x-vetro` | `object` | Yes | No | See [VetroFeature x-vetro](#vetrofeature-x-vetro) |
| `properties` | `object` | Yes | No | Feature attributes |
| `geometry` | [Geometry](#geometry) | Yes | No | Must be null if `parent_vetro_id` is not null |

---

### LifecycleData

Lifecycle configuration for the organization.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `lifecycle_types` | `array[object]` | Yes | No | Available lifecycle types |
| `feature_statuses` | `array[object]` | Yes | No | Available feature statuses |
| `plan_phases` | `array[object]` | Yes | No | Available plan phases |

**lifecycle_types[] item:**

| Property | Type | Description |
|----------|------|-------------|
| `id` | `integer` | Lifecycle type ID |
| `label` | `string` | Display label |

**feature_statuses[] item:**

| Property | Type | Description |
|----------|------|-------------|
| `id` | `integer` | Status ID (use this as `status_id` on features) |
| `label` | `string` | Display label |
| `display_order` | `integer` | Sort order |
| `lifecycle_type_id` | `integer` | FK to lifecycle_types |

**plan_phases[] item:**

| Property | Type | Description |
|----------|------|-------------|
| `id` | `integer` | Phase ID |
| `label` | `string` | Display label |
| `display_order` | `integer` | Sort order |
