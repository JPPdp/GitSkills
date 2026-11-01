# Address Genius API

Base URL: `https://api.vetro.io`

All endpoints require these permissions: `PUBLIC_READ_API_ACCESS`, `PUBLIC ADDRESS GENIUS ACCESS`

Authentication: Pass your API token via the `token` header.

Rate limit tier: `medium` (all endpoints)

---

## Table of Contents

- [POST /v3/address_genius/published_addresses](#post-v3address_geniuspublished_addresses)
- [POST /v3/address_genius/published_addresses_by_polygon](#post-v3address_geniuspublished_addresses_by_polygon)
- [POST /v3/address_genius/search/published](#post-v3address_geniussearchpublished)
- [GET /v3/address_genius/address_set/all](#get-v3address_geniusaddress_setall)
- [Schemas](#schemas)

---

## `POST /v3/address_genius/published_addresses`

Get published addresses by genius_id.

- **Operation ID:** `Published Addresses`
- **Tags:** `Read`

### Request Body

Required: Yes

Content-Type: `application/json`

| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `genius_ids` | `array[string (uuid)]` | Yes | List of genius IDs to look up. Max 1000 items. |

### Responses

#### 200 - Published addresses from address genius

Content-Type: `application/json`

| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `published_addresses` | `array[published_genius_address]` | Yes | See [published_genius_address](#published_genius_address) schema. |

#### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ message, errors: { path, message, errorCode } }` |
| 401 | Unauthorized | `{ error }` |
| 403 | Forbidden | `{ error }` |
| 404 | Not Found | `{ error }` |
| 429 | Too Many Requests | `{ error }` |

### Example

```bash
curl -X POST 'https://api.vetro.io/v3/address_genius/published_addresses' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "genius_ids": [
      "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "b2c3d4e5-f6a7-8901-bcde-f12345678901"
    ]
  }'
```

---

## `POST /v3/address_genius/published_addresses_by_polygon`

Get published addresses within one or more polygon boundaries.

- **Operation ID:** `Published Addresses By Polygon`
- **Tags:** `Read`

### Request Body

Required: Yes

Content-Type: `application/json`

| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `polygons` | `array[Polygon]` | Yes | Array of GeoJSON polygon objects. See [Polygon](#polygon) schema. |

Each polygon object:

| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `type` | `string` | Yes | Must be `"Polygon"`. |
| `coordinates` | `array[array[Point2D]]` | Yes | List of polygon coordinate rings. Each point is `[lng, lat]`. |

### Responses

#### 200 - Published addresses from address genius

Content-Type: `application/json`

| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `published_addresses` | `array[published_genius_address]` | Yes | See [published_genius_address](#published_genius_address) schema. |

#### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ message, errors: { path, message, errorCode } }` |
| 401 | Unauthorized | `{ error }` |
| 403 | Forbidden | `{ error }` |
| 404 | Not Found | `{ error }` |
| 429 | Too Many Requests | `{ error }` |

### Example

```bash
curl -X POST 'https://api.vetro.io/v3/address_genius/published_addresses_by_polygon' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "polygons": [
      {
        "type": "Polygon",
        "coordinates": [[
          [-81.65, 30.30],
          [-81.64, 30.30],
          [-81.64, 30.31],
          [-81.65, 30.31],
          [-81.65, 30.30]
        ]]
      }
    ]
  }'
```

---

## `POST /v3/address_genius/search/published`

Search published addresses by partial or full address string.

- **Operation ID:** `Search Published Addresses`
- **Tags:** `Read`

### Request Body

Required: Yes

Content-Type: `application/json`

| Property | Type | Required | Default | Description |
|----------|------|----------|---------|-------------|
| `full_address` | `string` | Yes | - | Partial or full address string to search for. |
| `limit` | `integer` | No | `5` | Max results to return. Min: 1, Max: 100. |

### Responses

#### 200 - Published addresses matching the search criteria

Content-Type: `application/json`

Returns a top-level array (not wrapped in an object) of `published_genius_address` items. See [published_genius_address](#published_genius_address) schema.

#### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ message, errors: { path, message, errorCode } }` |
| 401 | Unauthorized | `{ error }` |
| 403 | Forbidden | `{ error }` |
| 404 | Not Found | `{ error }` |
| 429 | Too Many Requests | `{ error }` |

### Example

```bash
curl -X POST 'https://api.vetro.io/v3/address_genius/search/published' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "full_address": "123 Main St",
    "limit": 10
  }'
```

---

## `GET /v3/address_genius/address_set/all`

Get metadata for all Address Sets.

- **Operation ID:** `V2 Address Sets Metadata`
- **Tags:** `Read`

### Request Body

None. This is a GET request.

### Responses

#### 200 - Returns Address Sets metadata

Content-Type: `application/json`

Returns a top-level array of `address_genius_v2_address_set` items. See [address_genius_v2_address_set](#address_genius_v2_address_set) schema.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `number` | Yes | No | Address set ID. |
| `label` | `string` | Yes | No | Display label. |
| `description` | `string` | Yes | Yes | Optional description. |

#### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ message, errors: { path, message, errorCode } }` |
| 401 | Unauthorized | `{ error }` |
| 403 | Forbidden | `{ error }` |
| 404 | Not Found | `{ error }` |
| 429 | Too Many Requests | `{ error }` |

### Example

```bash
curl -X GET 'https://api.vetro.io/v3/address_genius/address_set/all' \
  -H 'token: YOUR_API_TOKEN'
```

---

## Schemas

### `published_genius_address`

Represents a single published address from Address Genius.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `genius_id` | `string (uuid)` | Yes | No | Unique identifier for this address in Address Genius. |
| `vetro_id` | `string (uuid)` | No | Yes | Vetro ID for the associated network point feature. |
| `parent_mdu_genius_id` | `string (uuid)` | No | Yes | Genius ID for the multi-dwelling unit group parent. |
| `address` | `string` | No | No | Full formatted address string. |
| `house_number` | `string` | No | Yes | House/building number. |
| `street_name` | `string` | No | Yes | Street name. |
| `unit` | `string` | No | Yes | Unit/apartment number. |
| `city` | `string` | No | Yes | City name. |
| `state` | `string` | No | Yes | State/province. |
| `postal_code` | `string` | No | Yes | ZIP/postal code. |
| `country` | `string` | No | Yes | Country. |
| `address_set_ids` | `array[number]` | No | No | IDs of address sets this address belongs to. |
| `mailing` | `object` | No | No | Mailing validation data. See below. |

#### `mailing` sub-object

| Property | Type | Description |
|----------|------|-------------|
| `validation` | `string` | One of: `DELIVERABLE`, `UNDELIVERABLE`, `UNVERIFIED` |
| `usps_address_lines` | `array[string]` | USPS-formatted address lines. |

---

### `Point2D`

Coordinates of a point as `[longitude, latitude]`.

Type: `array[number]`, exactly 2 elements.

```json
[-157.140204, 37.2516]
```

---

### `Polygon`

GeoJSON polygon geometry.

Type: `object`

| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `type` | `string` | Yes | Must be `"Polygon"`. |
| `coordinates` | `array[array[Point2D]]` | Yes | List of linear rings. Each ring is an array of `[lng, lat]` points. The first and last point in each ring must be identical (closed ring). |

---

### `address_genius_v2_address_set`

Metadata for an Address Genius address set.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `number` | Yes | No | Unique address set ID. |
| `label` | `string` | Yes | No | Display label for the address set. |
| `description` | `string` | Yes | Yes | Optional description of the address set. |
