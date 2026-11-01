# Exports API

All export endpoints are asynchronous. The workflow is:

1. **Initiate** an export via one of the export endpoints below. You get back an `export_id` and a `download_url`.
2. **Poll** `GET /v3/export/{export_id}` until `status` is `COMPLETE` or `FAILURE`.
3. **Download** the file from the signed S3 `download_url` (only present when status is `COMPLETE`).

The `download_url` returned by the initiation call is the same one that appears in the poll response once the export finishes. It is a pre-signed AWS S3 URL with a limited TTL.

All export endpoints require the `PUBLIC_READ_API_ACCESS` permission plus an endpoint-specific permission. Rate limit tier is `low` for initiation endpoints and `medium` for the poll endpoint.

---

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/v3/export/layer/{layer_id}` | Export a single layer |
| `GET` | `/v3/export/plan/{plan_id}` | Export an entire plan |
| `GET` | `/v3/export/address_genius/{layer_id}` | Export parsed addresses for a point layer |
| `GET` | `/v3/export/address_genius/address_set/{address_set_id}` | Export parsed addresses for an address set |
| `GET` | `/v3/export/{export_id}` | Poll export status / get download URL |

---

## `GET /v3/export/layer/{layer_id}`

Export a single layer. Optionally filter to specific plans.

- **Operation ID:** `exportLayer`
- **Rate Limit Tier:** `low`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC EXPORT LAYER`

### Parameters

| Name | In | Type | Required | Default | Description |
|------|----|------|----------|---------|-------------|
| `layer_id` | path | `integer` | Yes | | ID of the layer to export. Min: 0. |
| `format` | query | `string` | No | `geojson` | Export format. One of: `csv`, `csvgeom`, `dxf`, `shp`, `geojson`, `gpkg`, `kmz`. |
| `unit` | query | `string` | No | `metric` | Unit for length attributes. One of: `metric`, `imperial`. |
| `plan_ids` | query | `array[integer]` | No | | Comma-separated plan IDs to include. Example: `1,2`. |

### Response (200)

Returns an `ExportResponse` object (see [schema below](#exportresponse-schema)).

```json
{
  "download_url": "https://s3.amazonaws.com/...",
  "export_id": "a1b2c3d4-e5f6-..."
}
```

### Example

```bash
# Export layer 42 as GeoJSON, filtered to plans 1 and 2
curl -X GET 'https://api.vetro.io/v3/export/layer/42?format=geojson&plan_ids=1,2' \
  -H 'token: YOUR_API_TOKEN'
```

### Error Responses

| Status | Description |
|--------|-------------|
| 400 | Bad request. Response includes `message` and `errors` object with `path`, `message`, `errorCode`. |
| 401 | Unauthorized. Missing or invalid API token. |
| 403 | Forbidden. Insufficient permissions. |
| 404 | Layer not found. |
| 429 | Rate limit exceeded. |

---

## `GET /v3/export/plan/{plan_id}`

Export all features in a plan. Optionally filter to specific layers.

- **Operation ID:** `exportPlan`
- **Rate Limit Tier:** `low`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC EXPORT PLAN`

### Parameters

| Name | In | Type | Required | Default | Description |
|------|----|------|----------|---------|-------------|
| `plan_id` | path | `integer` | Yes | | ID of the plan to export. Min: 0. |
| `format` | query | `string` | No | `geojson` | Export format. One of: `csv`, `csvgeom`, `dxf`, `shp`, `geojson`, `gpkg`, `kmz`, `vetro`. |
| `append_equipment` | query | `boolean` | No | `false` | Include equipment in the export. Ignored for DXF (not supported), GPKG/CSV/VETRO (already included). |
| `unit` | query | `string` | No | `metric` | Unit for length attributes. One of: `metric`, `imperial`. |
| `layer_ids` | query | `array[integer]` | No | | Comma-separated layer IDs to include. Example: `1,2`. |

Note: Plan export supports the `vetro` format in addition to the formats available on the layer export endpoint.

### Response (200)

Returns an `ExportResponse` object (see [schema below](#exportresponse-schema)).

### Example

```bash
# Export plan 5 as shapefile with equipment, imperial units
curl -X GET 'https://api.vetro.io/v3/export/plan/5?format=shp&append_equipment=true&unit=imperial' \
  -H 'token: YOUR_API_TOKEN'
```

### Error Responses

| Status | Description |
|--------|-------------|
| 400 | Bad request. |
| 401 | Unauthorized. |
| 403 | Forbidden. |
| 404 | Plan not found. |
| 429 | Rate limit exceeded. |

---

## `GET /v3/export/address_genius/{layer_id}`

Export published parsed addresses associated with network point features on the given layer.

- **Operation ID:** `Export published parsed addresses`
- **Rate Limit Tier:** `low`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC ADDRESS GENIUS ACCESS`

### Parameters

| Name | In | Type | Required | Default | Description |
|------|----|------|----------|---------|-------------|
| `layer_id` | path | `integer` | Yes | | ID of the point layer associated with the addresses. Min: 0. |
| `format` | query | `string` | No | `json` | Export format. One of: `json`, `csv`. |

### Response (200)

Returns an `ExportResponse` object (see [schema below](#exportresponse-schema)).

### Example

```bash
curl -X GET 'https://api.vetro.io/v3/export/address_genius/12?format=csv' \
  -H 'token: YOUR_API_TOKEN'
```

### Error Responses

| Status | Description |
|--------|-------------|
| 400 | Bad request. |
| 401 | Unauthorized. |
| 403 | Forbidden. |
| 429 | Rate limit exceeded. |

---

## `GET /v3/export/address_genius/address_set/{address_set_id}`

Export published parsed addresses within a specific Address Set.

- **Operation ID:** `Export published parsed addresses by Address Set id`
- **Rate Limit Tier:** `low`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC ADDRESS GENIUS ACCESS`

### Parameters

| Name | In | Type | Required | Default | Description |
|------|----|------|----------|---------|-------------|
| `address_set_id` | path | `integer` | Yes | | ID of the Address Set to export. Min: 0. |
| `format` | query | `string` | No | `json` | Export format. One of: `json`, `csv`. |

### Response (200)

Returns an `ExportResponse` object (see [schema below](#exportresponse-schema)).

### Example

```bash
curl -X GET 'https://api.vetro.io/v3/export/address_genius/address_set/8?format=json' \
  -H 'token: YOUR_API_TOKEN'
```

### Error Responses

| Status | Description |
|--------|-------------|
| 400 | Bad request. |
| 401 | Unauthorized. |
| 403 | Forbidden. |
| 429 | Rate limit exceeded. |

---

## `GET /v3/export/{export_id}`

Poll the status of a previously initiated export. Use this to check whether the export file is ready for download.

- **Operation ID:** `getExportDetails`
- **Rate Limit Tier:** `medium`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC GET EXPORT DETAILS`

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `export_id` | path | `string (uuid)` | Yes | The export job ID returned by any initiation endpoint. |

### Response (200)

| Property | Type | Nullable | Description |
|----------|------|----------|-------------|
| `status` | `string` | No | One of: `COMPLETE`, `IN PROGRESS`, `FAILURE`. |
| `start_time` | `string (date-time)` | No | When the export job started. Example: `2020-06-09 21:34:35.589432+00`. |
| `end_time` | `string (date-time)` | Yes | When the export job completed. Null while in progress. |
| `download_url` | `string` | Yes | Signed S3 download URL. Only present when `status` is `COMPLETE`. |

### Example

```bash
# Poll until complete
curl -X GET 'https://api.vetro.io/v3/export/a1b2c3d4-e5f6-7890-abcd-ef1234567890' \
  -H 'token: YOUR_API_TOKEN'
```

Response while in progress:
```json
{
  "status": "IN PROGRESS",
  "start_time": "2020-06-09 21:34:35.589432+00",
  "end_time": null,
  "download_url": null
}
```

Response when complete:
```json
{
  "status": "COMPLETE",
  "start_time": "2020-06-09 21:34:35.589432+00",
  "end_time": "2020-06-09 21:35:12.123456+00",
  "download_url": "https://s3.amazonaws.com/..."
}
```

### Error Responses

| Status | Description |
|--------|-------------|
| 400 | Bad request. |
| 401 | Unauthorized. |
| 403 | Forbidden. |
| 404 | Export ID not found. |
| 429 | Rate limit exceeded. |

---

## ExportResponse Schema

The initiation endpoints (`export/layer`, `export/plan`, `export/address_genius`, `export/address_genius/address_set`) all return the same response shape:

| Property | Type | Description |
|----------|------|-------------|
| `download_url` | `string` | A pre-signed AWS S3 URL for downloading the exported data once complete. |
| `export_id` | `string (uuid)` | The ID used to poll export progress via `GET /v3/export/{export_id}`. |

---

## Supported Export Formats

| Format | Value | Layer Export | Plan Export | Address Genius |
|--------|-------|-------------|-------------|----------------|
| GeoJSON | `geojson` | Yes | Yes | No |
| Shapefile | `shp` | Yes | Yes | No |
| CSV (no geometry) | `csv` | Yes | Yes | Yes |
| CSV (with geometry) | `csvgeom` | Yes | Yes | No |
| DXF | `dxf` | Yes | Yes | No |
| GeoPackage | `gpkg` | Yes | Yes | No |
| KMZ | `kmz` | Yes | Yes | No |
| Vetro native | `vetro` | No | Yes | No |
| JSON | `json` | No | No | Yes |

---

## Error Response Shapes

All export endpoints return errors in one of two shapes depending on the status code.

**400 Bad Request:**

```json
{
  "message": "Validation failed",
  "errors": {
    "path": "format",
    "message": "Invalid format specified",
    "errorCode": "INVALID_FORMAT"
  }
}
```

**401, 403, 404, 429:**

```json
{
  "error": "Description of the error"
}
```
