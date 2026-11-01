# Change Sets API

Change Sets batch up to 1000 operations: creating, updating, deleting features, modifying geometry, managing fiber connections, and bulk attribute updates.

**Important**: The `?apply=true` parameter requires APPLY CHANGESET permission, which many personal tokens lack. **For bulk data import, prefer `POST /v3/features` instead** (see [features.md](features.md)), which works with standard write permissions and returns `vetro_id` UUIDs directly. Use changesets when you need Connection Changes, Bulk Attribute Changes, or placeholder IDs for intra-batch parent-child references.

---

## Table of Contents

- [POST /v3/changeset](#post-v3changeset)
- [Change Action Types](#change-action-types)
  - [FeatureCreate](#featurecreate)
  - [AttributeChange](#attributechange)
  - [GeometryChange](#geometrychange)
  - [FeatureDelete](#featuredelete)
  - [ConnectionChange](#connectionchange)
  - [BulkAttributeChange](#bulkattributechange)
  - [Instruction](#instruction)
- [Supporting Schemas](#supporting-schemas)
  - [VetroOrPlaceholderId](#vetroorplaceholderid)
  - [CableInterfaceSide](#cableinterfaceside)
  - [EquipmentInterfaceSide](#equipmentinterfaceside)
  - [ConnectionInterfaceSide](#connectioninterfaceside)
  - [Connections](#connections)
- [ChangeRequest (Union Type)](#changerequest-union-type)

---

## POST /v3/changeset

Creates a record of proposed creations, updates, or deletions of Features. Valid changes can be automatically applied if the token has the requisite permissions.

- **Operation ID:** `createChangeset`
- **Tags:** `Write`
- **Rate Limit Tier:** `medium`
- **Required Permissions:** All of: `PUBLIC_WRITE_API_ACCESS`, `PUBLIC CREATE CHANGESET`

### Query Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `apply` | query | `boolean` | No | Set true to apply changes without review. Example: `True` |

### Request Body

Required: Yes

Content-Type: `application/json`

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `package` | `object` | Yes | No |  |

**`package`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `label` | `string` | Yes | No | Name of the changeset |
| `description` | `string` | No | Yes | Summary of the changeset |
| `unit` | `string` | No | Yes | Unit of measurement for length attributes. Enum: `metric`, `imperial` |
| `changes` | `array[ChangeRequest]` | Yes | No | Min items: 1. Max items: 1000 |

### Responses

**201 - Created**

Content-Type: `application/json`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `package_id` | `number` | No | No | The package ID of the new changeset |
| `message` | `string` | No | No |  |

**400 - Bad Request**

Content-Type: `application/json`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `message` | `string` | No | No |  |
| `errors` | `object` | No | No |  |

`errors` properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `path` | `string` | No | No |  |
| `message` | `string` | No | No |  |
| `errorCode` | `string` | No | No |  |

**401 - Unauthorized**

| Property | Type | Description |
|----------|------|-------------|
| `error` | `string` |  |

**403 - Forbidden**

| Property | Type | Description |
|----------|------|-------------|
| `error` | `string` |  |

**404 - Not Found**

| Property | Type | Description |
|----------|------|-------------|
| `error` | `string` |  |

**429 - Too Many Requests**

| Property | Type | Description |
|----------|------|-------------|
| `error` | `string` |  |

### Example Request

```bash
curl -X POST 'https://api.vetro.io/v3/changeset' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "package": {
      "label": "Beacon Lake Import - Batch 1",
      "description": "Access structures and routes for Beacon Lake project",
      "unit": "imperial",
      "changes": [
        {
          "type": "Feature Create",
          "description": "Create a handhole",
          "payload": {
            "type": "Feature",
            "geometry": {
              "type": "Point",
              "coordinates": [-81.425, 30.089]
            },
            "x-vetro": {
              "layer_id": 14,
              "plan_id": 8
            },
            "properties": {
              "name": "HH-001"
            }
          }
        }
      ]
    }
  }'
```

---

## Change Action Types

Each entry in the `changes` array must be one of the following action types. All share the same top-level structure:

```json
{
  "type": "<action type string>",
  "description": "optional description",
  "payload": { ... }
}
```

### FeatureCreate

Creates a new feature in a specified layer and plan.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"Feature Create"` |
| `description` | `string` | No | Yes |  |
| `payload` | `object` | No | No |  |

**`payload`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | Feature type being created. Example: `Feature` |
| `geometry` | `string \| GeoJSON` | Yes | Yes | Geometry of the feature (see variants below) |
| `x-vetro` | `object` | Yes | No | Vetro metadata (layer, plan, templates, parent) |
| `properties` | `object` | Yes | No | Feature attributes (key-value pairs) |

**`geometry`** (oneOf):

| Variant | Type | Description |
|---------|------|-------------|
| 1 | `string` | No geometry (null/empty string) |
| 2 | Point | `{"type": "Point", "coordinates": [lng, lat]}` |
| 3 | LineString | `{"type": "LineString", "coordinates": [[lng, lat], ...]}` |
| 4 | Polygon | `{"type": "Polygon", "coordinates": [[[lng, lat], ...]]}` |
| 5 | MultiPolygon | `{"type": "MultiPolygon", "coordinates": [[[[lng, lat], ...]]]}` |

Coordinate arrays are `[longitude, latitude]` (min 2, max 2 items per coordinate pair).

**`x-vetro`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `layer_id` | `integer` | Yes | No | ID of a VETRO Layer. Example: `14` |
| `plan_id` | `integer` | Yes | No | ID of a VETRO Plan. Example: `8` |
| `material_template_id` | `integer` | No | Yes | ID of a Material Template. Example: `13` |
| `labor_template_id` | `integer` | No | Yes | ID of a Labor Template. Example: `14` |
| `hardware_template_id` | `integer` | No | Yes | ID of a Hardware Template. Example: `21` |
| `status_id` | `number` | No | Yes | ID of the Feature's Status |
| `placeholder_vetro_id` | `string` | No | Yes | A stand-in identifier that can be referenced in a subsequent Feature Create's `parent_vetro_id` field, allowing equipment to be created and assigned to a parent Feature created within the same Change Set |
| `parent_vetro_id` | `string` | No | Yes | Feature VETRO ID (or Placeholder VETRO ID from a Feature Create within the Change Set) |

**Example: Create a point feature with parent reference**

```json
{
  "type": "Feature Create",
  "description": "Create splitter inside handhole",
  "payload": {
    "type": "Feature",
    "geometry": {
      "type": "Point",
      "coordinates": [-81.425, 30.089]
    },
    "x-vetro": {
      "layer_id": 22,
      "plan_id": 8,
      "parent_vetro_id": "placeholder-hh-001"
    },
    "properties": {
      "name": "SPL-001",
      "split_ratio": "1:8"
    }
  }
}
```

---

### AttributeChange

Updates attributes on an existing feature.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"Attribute Change"` |
| `description` | `string` | No | Yes |  |
| `payload` | `object` | No | No |  |

**`payload`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `vetro_id` | `string (uuid)` | No | No | Feature VETRO ID. Example: `1679f385-9d6e-417f-8e04-fd27b62f3fcd` |
| `properties` | `object` | No | No | Key-value pairs of attributes to update |
| `x-vetro` | `object` | No | No |  |

**`x-vetro`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `status_id` | `number` | No | Yes | ID of the Feature's Status |
| `layer_id` | `integer` | No | No | ID of a VETRO Layer. Example: `14` |

**Example:**

```json
{
  "type": "Attribute Change",
  "payload": {
    "vetro_id": "1679f385-9d6e-417f-8e04-fd27b62f3fcd",
    "properties": {
      "name": "Updated Name",
      "fiber_count": 48
    }
  }
}
```

---

### GeometryChange

Updates the geometry (location/path) of an existing feature.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"Geometry Change"` |
| `description` | `string` | No | Yes |  |
| `payload` | `object` | No | No |  |

**`payload`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `vetro_id` | `string (uuid)` | No | No | Feature VETRO ID. Example: `1679f385-9d6e-417f-8e04-fd27b62f3fcd` |
| `geometry` | `GeoJSON` | No | No | New geometry (Point, LineString, or Polygon) |

**`geometry`** (oneOf):

| Variant | Type | Description |
|---------|------|-------------|
| 1 | Point | `{"type": "Point", "coordinates": [lng, lat]}` |
| 2 | LineString | `{"type": "LineString", "coordinates": [[lng, lat], ...]}` |
| 3 | Polygon | `{"type": "Polygon", "coordinates": [[[lng, lat], ...]]}` |

**Example:**

```json
{
  "type": "Geometry Change",
  "payload": {
    "vetro_id": "1679f385-9d6e-417f-8e04-fd27b62f3fcd",
    "geometry": {
      "type": "LineString",
      "coordinates": [
        [-81.425, 30.089],
        [-81.426, 30.090],
        [-81.427, 30.091]
      ]
    }
  }
}
```

---

### FeatureDelete

Deletes an existing feature by VETRO ID.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"Feature Delete"` |
| `description` | `string` | No | Yes |  |
| `payload` | `object` | No | No |  |

**`payload`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `vetro_id` | `string (uuid)` | No | No | Feature VETRO ID. Example: `1679f385-9d6e-417f-8e04-fd27b62f3fcd` |

**Example:**

```json
{
  "type": "Feature Delete",
  "payload": {
    "vetro_id": "1679f385-9d6e-417f-8e04-fd27b62f3fcd"
  }
}
```

---

### ConnectionChange

Creates or deletes fiber strand connections between cables and/or equipment.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"Connection Change"` |
| `description` | `string` | No | Yes |  |
| `payload` | `object` | No | No |  |

**`payload`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `from` | `ConnectionInterfaceSide` | Yes | No | Source side of the connection |
| `to` | `ConnectionInterfaceSide` | Yes | No | Destination side of the connection |
| `connections` | `object` | Yes | No | Connection operations to perform |

**`connections`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `create` | `Connections` | Yes | No | Strand pairs to connect (array of `[from_strand, to_strand]`) |
| `delete` | `Connections` | Yes | No | Strand pairs to disconnect (array of `[from_strand, to_strand]`) |

The `from` and `to` fields each accept a `ConnectionInterfaceSide` (either a cable side or equipment side). See [ConnectionInterfaceSide](#connectioninterfaceside) below.

**Example: Splice fiber strands between two cables at an enclosure**

```json
{
  "type": "Connection Change",
  "payload": {
    "from": {
      "type": "cable",
      "vetro_id": "aaa-bbb-ccc",
      "enclosure_vetro_id": "ddd-eee-fff"
    },
    "to": {
      "type": "cable",
      "vetro_id": "ggg-hhh-iii",
      "enclosure_vetro_id": "ddd-eee-fff"
    },
    "connections": {
      "create": [[1, 1], [2, 2], [3, 3]],
      "delete": []
    }
  }
}
```

**Example: Connect cable strands to equipment port side**

```json
{
  "type": "Connection Change",
  "payload": {
    "from": {
      "type": "cable",
      "vetro_id": "aaa-bbb-ccc",
      "enclosure_vetro_id": "ddd-eee-fff"
    },
    "to": {
      "type": "equipment",
      "vetro_id": "jjj-kkk-lll",
      "side": "a"
    },
    "connections": {
      "create": [[1, 1]],
      "delete": []
    }
  }
}
```

---

### BulkAttributeChange

Updates attributes on all features within a boundary, filtered by layer and plans.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"Bulk Attribute Change"` |
| `description` | `string` | No | Yes |  |
| `payload` | `object` | No | No |  |

**`payload`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `boundary` | `object` | Yes | No | Area to apply changes within (see variants below) |
| `layer_id` | `integer` | Yes | No | ID of a VETRO Layer. Example: `14` |
| `plan_ids` | `array[integer]` | Yes | No | Plan IDs to filter features |
| `properties` | `object` | No | No | Key-value pairs of attributes to update |
| `x-vetro` | `object` | No | No |  |

**`boundary`** (anyOf):

| Variant | Structure | Description |
|---------|-----------|-------------|
| 1 | `{"vetro_id": "uuid"}` | Use an existing feature's geometry as the boundary |
| 2 | `{"geometry": {...}}` | Inline GeoJSON Polygon geometry |

Variant 2 `geometry` properties:

| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `type` | `string` | Yes | `"Polygon"` |
| `coordinates` | `array` | Yes | Polygon coordinate ring(s) |

**`x-vetro`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `status_id` | `number` | No | Yes | ID of the Feature's Status |

**Example:**

```json
{
  "type": "Bulk Attribute Change",
  "payload": {
    "boundary": {
      "geometry": {
        "type": "Polygon",
        "coordinates": [[
          [-81.43, 30.08],
          [-81.42, 30.08],
          [-81.42, 30.09],
          [-81.43, 30.09],
          [-81.43, 30.08]
        ]]
      }
    },
    "layer_id": 14,
    "plan_ids": [8],
    "properties": {
      "status": "as-built"
    }
  }
}
```

---

### Instruction

Attaches a picture or reference to the changeset. Used for annotations, not data operations.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"Instruction"` |
| `description` | `string` | No | No |  |
| `payload` | `object` | No | No |  |

**`payload`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `picture` | `object` | No | Yes |  |
| `reference` | `object` | No | Yes | Either a feature reference or a geometry reference |

**`picture`** properties:

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `key` | `string` | Yes | No | Picture key/identifier |
| `bounds` | `array[array[number]]` | No | No | Bounding box. 4 coordinate pairs, each `[number, number]` |

**`reference`** (anyOf):

| Variant | Structure | Description |
|---------|-----------|-------------|
| 1 | `{"vetro_id": "uuid"}` | Reference an existing feature |
| 2 | `{"geometry": {...}}` | Reference a GeoJSON geometry (Point, LineString, or Polygon) |

---

## Supporting Schemas

### VetroOrPlaceholderId

Feature VETRO ID (or Placeholder VETRO ID from a Feature Create within the Change Set).

Type: `string`

Used in ConnectionChange `from`/`to` fields and FeatureCreate's `parent_vetro_id`. Allows referencing features that don't exist yet by using the `placeholder_vetro_id` assigned in a prior FeatureCreate within the same changeset.

---

### CableInterfaceSide

Identifies a cable at a specific enclosure for connection operations.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"cable"` |
| `vetro_id` | `string` | No | No | VetroOrPlaceholderId of the cable feature |
| `enclosure_vetro_id` | `string` | No | No | VetroOrPlaceholderId of the enclosure (splice closure, etc.) where the connection occurs |

---

### EquipmentInterfaceSide

Identifies a specific side of an equipment feature for connection operations.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | `"equipment"` |
| `vetro_id` | `string` | No | No | VetroOrPlaceholderId of the equipment feature |
| `side` | `string` | No | No | Which side of the equipment. Enum: `a`, `b` |

---

### ConnectionInterfaceSide

Union type representing either side of a fiber connection.

Type: `CableInterfaceSide | EquipmentInterfaceSide`

**Variant 1: Cable**

| Property | Type | Description |
|----------|------|-------------|
| `type` | `string` | `"cable"` |
| `vetro_id` | `string` | VetroOrPlaceholderId of the cable |
| `enclosure_vetro_id` | `string` | VetroOrPlaceholderId of the enclosure |

**Variant 2: Equipment**

| Property | Type | Description |
|----------|------|-------------|
| `type` | `string` | `"equipment"` |
| `vetro_id` | `string` | VetroOrPlaceholderId of the equipment |
| `side` | `string` | `"a"` or `"b"` |

---

### Connections

Strand-level connection mapping between two interface sides.

Type: `array[array[number]]`

Each inner array is a pair `[from_strand_number, to_strand_number]` representing a fiber strand connection.

Example: `[[1, 1], [2, 2], [3, 3], [4, 4]]` connects strands 1-4 on the `from` side to strands 1-4 on the `to` side.

---

## ChangeRequest (Union Type)

The `changes` array in the request body accepts any of the 7 action types defined above. Each entry is discriminated by the `type` field.

Type: `AttributeChange | GeometryChange | FeatureCreate | FeatureDelete | Instruction | ConnectionChange | BulkAttributeChange`

Valid `type` values:

| Type String | Schema | Description |
|-------------|--------|-------------|
| `"Attribute Change"` | [AttributeChange](#attributechange) | Update feature attributes |
| `"Geometry Change"` | [GeometryChange](#geometrychange) | Update feature geometry |
| `"Feature Create"` | [FeatureCreate](#featurecreate) | Create a new feature |
| `"Feature Delete"` | [FeatureDelete](#featuredelete) | Delete an existing feature |
| `"Instruction"` | [Instruction](#instruction) | Attach annotation/picture |
| `"Connection Change"` | [ConnectionChange](#connectionchange) | Modify fiber connections |
| `"Bulk Attribute Change"` | [BulkAttributeChange](#bulkattributechange) | Bulk update within boundary |

A single changeset can mix different action types. Max 1000 changes per request.

**Example: Mixed changeset creating a structure and a cable in one request**

```json
{
  "package": {
    "label": "Beacon Lake - Segment A",
    "unit": "imperial",
    "changes": [
      {
        "type": "Feature Create",
        "description": "Create handhole HH-101",
        "payload": {
          "type": "Feature",
          "geometry": {
            "type": "Point",
            "coordinates": [-81.425, 30.089]
          },
          "x-vetro": {
            "layer_id": 14,
            "plan_id": 8,
            "placeholder_vetro_id": "ph-hh-101"
          },
          "properties": {
            "name": "HH-101"
          }
        }
      },
      {
        "type": "Feature Create",
        "description": "Create fiber cable FC-201",
        "payload": {
          "type": "Feature",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [-81.425, 30.089],
              [-81.430, 30.092]
            ]
          },
          "x-vetro": {
            "layer_id": 18,
            "plan_id": 8
          },
          "properties": {
            "name": "FC-201",
            "fiber_count": 48
          }
        }
      }
    ]
  }
}
```
