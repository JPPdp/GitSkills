# Layers, Lifecycle, and Settings API

Read-only endpoints for retrieving layer definitions, lifecycle metadata, and organization unit settings.

All endpoints require `PUBLIC_READ_API_ACCESS` permission plus an endpoint-specific permission. Rate limit tier: `medium`.

---

## Table of Contents

- [GET /v3/lifecycle](#get-v3lifecycle)
- [GET /v3/settings](#get-v3settings)
- [GET /v3/layers](#get-v3layers)
- [Schemas](#schemas)
  - [layer](#layer)
  - [category](#category)
  - [Style](#style)
  - [symbol](#symbol)
  - [label_style](#label_style)
  - [zoom_scaling_bounds](#zoom_scaling_bounds)
  - [UnitSettings](#unitsettings)
  - [ExportResponse](#exportresponse)
  - [Style Property Reference](#style-property-reference)

---

## `GET /v3/lifecycle`

Returns lifecycle types, feature statuses, and plan phases.

- **Operation ID:** `getLifecycleData`
- **Tags:** `Read`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC GET ALL LIFECYCLE DATA`

### Request

```bash
curl -X GET 'https://api.vetro.io/v3/lifecycle' \
  -H 'token: YOUR_API_TOKEN'
```

### Response (200 OK)

Content-Type: `application/json`

| Property | Type | Required | Nullable |
|----------|------|----------|----------|
| `lifecycle_types` | `array[object]` | Yes | No |
| `feature_statuses` | `array[object]` | Yes | No |
| `plan_phases` | `array[object]` | Yes | No |

**`lifecycle_types[]` items:**

| Property | Type | Required | Nullable |
|----------|------|----------|----------|
| `id` | `integer` | No | No |
| `label` | `string` | No | No |

**`feature_statuses[]` items:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | No | No | |
| `label` | `string` | No | No | |
| `display_order` | `integer` | No | No | |
| `lifecycle_type_id` | `integer` | No | No | |

**`plan_phases[]` items:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | No | No | |
| `label` | `string` | No | No | |
| `display_order` | `integer` | No | No | |
| `lifecycle_type_id` | `integer` | No | No | |

### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ "message": string, "errors": { "path": string, "message": string, "errorCode": string } }` |
| 401 | Unauthorized | `{ "error": string }` |
| 403 | Forbidden | `{ "error": string }` |
| 404 | Not Found | `{ "error": string }` |
| 429 | Too Many Requests | `{ "error": string }` |

---

## `GET /v3/settings`

Returns the organization's currency and unit preferences.

- **Operation ID:** `getUnitSettings`
- **Tags:** `Read`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC GET ORGANIZATION SETTINGS`

### Request

```bash
curl -X GET 'https://api.vetro.io/v3/settings' \
  -H 'token: YOUR_API_TOKEN'
```

### Response (200 OK)

Content-Type: `application/json`

| Property | Type | Required | Nullable |
|----------|------|----------|----------|
| `preferred_currency` | `string` | No | No |
| `preferred_unit` | `string` | No | No |

### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ "message": string, "errors": { "path": string, "message": string, "errorCode": string } }` |
| 401 | Unauthorized | `{ "error": string }` |
| 403 | Forbidden | `{ "error": string }` |
| 404 | Not Found | `{ "error": string }` |
| 429 | Too Many Requests | `{ "error": string }` |

---

## `GET /v3/layers`

Returns layers and categories visible to the authenticating token. This is the primary endpoint for discovering layer IDs, feature types, geometry types, available attributes, and styling configuration.

- **Operation ID:** `getLayers`
- **Tags:** `Read`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC RETRIEVE LAYERS AND METADATA`

### Request

```bash
curl -X GET 'https://api.vetro.io/v3/layers' \
  -H 'token: YOUR_API_TOKEN'
```

### Response (200 OK)

Content-Type: `application/json`

| Property | Type | Required | Nullable |
|----------|------|----------|----------|
| `layers` | `array[layer]` | No | No |
| `categories` | `array[category]` | No | No |

See the [layer](#layer) and [category](#category) schemas below for item structure.

### Error Responses

| Status | Description | Body |
|--------|-------------|------|
| 400 | Bad request | `{ "message": string, "errors": { "path": string, "message": string, "errorCode": string } }` |
| 401 | Unauthorized | `{ "error": string }` |
| 403 | Forbidden | `{ "error": string }` |
| 404 | Not Found | `{ "error": string }` |
| 429 | Too Many Requests | `{ "error": string }` |

---

## Schemas

### `layer`

Represents a single layer definition returned by `GET /v3/layers`.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No | |
| `category_id` | `integer` | Yes | Yes | |
| `label` | `string` | Yes | No | Name of layer |
| `mappable` | `boolean` | Yes | No | Whether the layer should be shown on the map. Equipment, for example, is not mappable. |
| `created_time` | `string (date-time)` | Yes | Yes | |
| `last_modified_time` | `string` | Yes | Yes | |
| `feature_type` | `string` | Yes | Yes | See [feature_type enum](#feature_type-enum) below |
| `geom_type` | `string` | Yes | Yes | One of: `Point`, `LineString`, `Polygon`, `MultiPolygon`, `None` |
| `available_attributes` | `object` | No | No | |
| `description` | `string` | No | Yes | Description of layer |
| `style` | [Style](#style) | Yes | No | Layer styling configuration |

#### `feature_type` enum

```
None
network_point
chief_office
junction
service_location
network_line
nonnetwork_line
nonnetwork_point
nonnetwork_polygon
fiber_cable
duct
micro_duct
micro_duct_bundle
slack_loop
equipment_muxer
equipment_splitter
equipment_nxn
equipment_mxn
equipment_olt
equipment_splice_closure
hardware
pole
record
note
path
bridge_cable
```

---

### `category`

Layer categories group related layers together.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No | Min: 1. Example: `42` |
| `label` | `string` | Yes | No | |
| `description` | `string` | No | Yes | A description of the layer category |

---

### `Style`

Defines the visual presentation of a layer on the map.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `layer_id` | `integer` | Yes | No | |
| `symbols` | `object` | Yes | No | Keys are category values (or `"default"`). Values are [symbol](#symbol) objects. |
| `categorized_attribute_label` | `string` | Yes | Yes | Name of the attribute the style is categorized by. Null if not categorized. |
| `labels_enabled` | `boolean` | Yes | No | Whether labels are displayed on the map. |
| `labels` | `array[string]` | Yes | No | Up to 2 attribute names to display as labels on the map. Max items: 2. |
| `style_theme_id` | `integer` | Yes | No | |
| `is_offsetting` | `boolean` | Yes | Yes | Whether the layer should be offset on the map. |
| `hide_label_prefix` | `boolean` | No | Yes | Whether the attribute name prefix on labels should be hidden. |
| `label_style` | [label_style](#label_style) | No | Yes | Label text styling configuration. |
| `auto_interpolate` | `boolean` | No | Yes | If true, override symbol properties (e.g. fillOpacity) with linearly scaled, zoom-based values. Default: `false`. |
| `circle_at_low_zoom` | `boolean` | No | Yes | If true, point layers render as circles at low zoom for better performance. Has no effect on line/polygon layers. Default: `false`. |
| `transparency_at_low_zoom` | `boolean` | No | Yes | If true, circles get slight transparency at low zoom. Increases discernibility for high-density datasets. No effect on line/polygon layers. Default: `false`. |
| `simplify_geom` | `boolean` | No | Yes | If false, geometry will not be simplified, degrading performance. Not recommended to set to false in most cases. Default: `true`. |
| `zoom_scaling_bounds` | [zoom_scaling_bounds](#zoom_scaling_bounds) | No | Yes | Min/max zoom levels for symbol scaling. |
| `hide_categorized_attributes` | `boolean` | No | Yes | If true, categorized attributes are hidden in the layer list in Fibermap and Shared Views. Default: `false`. |

---

### `symbol`

Defines the visual properties of a feature icon, line, or polygon fill/stroke.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `fill_color` | `string` | No | No | Color for points and polygon interiors. Hex format. Pattern: `^#(?:[0-9a-fA-F]{3}){1,2}$` |
| `fill_opacity` | `number` | No | No | Transparency for points and polygon interiors. Min: 0, Max: 1. |
| `icon_class` | `string` | No | No | Point icon shape. See [icon_class enum](#icon_class-enum) below. |
| `icon_size` | `integer` | No | No | Point icon size in pixels. Min: 5, Max: 50. |
| `min_icon_size` | `integer` | No | Yes | Point icon size at minimum zoom, in pixels. Min: 5, Max: 50. |
| `stroke_color` | `string` | No | No | Color for lines and polygon borders. Polygons default to fill_color if not provided. Hex format. Pattern: `^#(?:[0-9a-fA-F]{3}){1,2}$` |
| `stroke_dasharray` | `string` | No | Yes | Dash pattern for lines. Pattern: `^[0-9]+,[0-9]+$` |
| `stroke_opacity` | `number` | No | No | Transparency for lines and polygon borders. Polygons default to fill_opacity if not provided. Min: 0, Max: 1. |
| `stroke_weight` | `number` | No | No | Width of lines and polygon borders. Min: 1, Max: 15. |
| `min_stroke_weight` | `number` | No | Yes | Width of lines/polygon borders at minimum zoom. Min: 1, Max: 15. |
| `display_order` | `number` | No | No | Order in which item is displayed in layer list. |

#### `icon_class` enum

```
vetro        loop         office       tower-b      tower
line-dotted  line         house        house-o      star
star-o       octagon      octagon-o    hexagon      hexagon-o
hexagon-b    hexagon-o-b  pentagon     pentagon-o   diamond
diamond-o    square       square-o     triangle     triangle-o
circle       circle-o     triangle-b   triangle-c   triangle-o-b
triangle-o-c coil         bowtie       infinity     infinity-b
note
```

---

### `label_style`

Controls the appearance of map labels for a layer.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `text_color` | `string` | No | Yes | Label text color. Defaults to `#000000` if null. Pattern: `^#(?:[0-9a-fA-F]{3}){1,2}$` |
| `text_halo_color` | `string` | No | Yes | Label halo color. Defaults to transparent if null. Pattern: `^#(?:[0-9a-fA-F]{3}){1,2}$` |
| `halo_match_feature_color` | `boolean` | No | No | Whether the label halo color should match the feature color. |
| `text_size` | `number` | No | Yes | Label font size. Defaults to 12 if null. Allowed values: 12, 14, 16, 18, 20, 22, 24. |
| `text_font` | `string` | No | Yes | Label font style. Defaults to `Regular` if null. One of: `Regular`, `Bold`, `Italic`. |
| `layer_zoom_levels` | `array[any]` | No | Yes | Min and max zoom levels for label display. Max items: 2. |

---

### `zoom_scaling_bounds`

Defines the zoom range over which symbol scaling is applied.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `min` | `number` | Yes | No | Zoom level at which the symbol reaches its minimum scale. |
| `max` | `number` | Yes | No | Zoom level at which the symbol reaches its maximum scale. |

---

### `UnitSettings`

Organization-level currency and measurement preferences.

| Property | Type | Required | Nullable |
|----------|------|----------|----------|
| `preferred_currency` | `string` | No | No |
| `preferred_unit` | `string` | No | No |

---

### `ExportResponse`

Returned when initiating a data export.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `download_url` | `string` | No | No | Signed AWS S3 URL for downloading the exported data once complete. |
| `export_id` | `string (uuid)` | No | No | ID used to track export progress. |

---

### Style Property Reference

Standalone schema definitions for individual style properties. These appear as fields within the [Style](#style) object.

#### `categorized_attribute_label`

Name of the attribute the layer style is categorized by. Null if style is not categorized.

- Type: `string`
- Nullable: Yes

#### `labels_enabled`

Whether labels should be displayed on the map.

- Type: `boolean`

#### `labels`

The attribute names to display as labels on the map.

- Type: `array[string]`, max 2 items

#### `is_offsetting`

Whether the layer should be offset on the map.

- Type: `boolean`
- Nullable: Yes

#### `hide_label_prefix`

Whether the attribute name prefixing the label should be hidden.

- Type: `boolean`
- Nullable: Yes

#### `auto_interpolate`

If true, overrides symbol properties (e.g. fillOpacity) with linearly scaled, zoom-based values.

- Type: `boolean`
- Nullable: Yes

#### `circle_at_low_zoom`

If true, point layers render as circles at low zooms for better performance. Setting this on line/polygon layers has no effect.

- Type: `boolean`
- Nullable: Yes

#### `transparency_at_low_zoom`

If true, circles get slight transparency at low zooms. Increases discernibility for high-density datasets. Setting this on line/polygon layers has no effect.

- Type: `boolean`
- Nullable: Yes

#### `simplify_geom`

If false, geometry will not be simplified, which degrades performance. Not recommended to set to false.

- Type: `boolean`
- Nullable: Yes

#### `hide_categorized_attributes`

If true, categorized attributes are hidden in the layer list within Fibermap and Shared Views.

- Type: `boolean`
- Nullable: Yes
