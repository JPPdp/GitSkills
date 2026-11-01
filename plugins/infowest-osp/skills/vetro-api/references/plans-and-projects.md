# Plans and Projects API

Base URL: `https://api.vetro.io`

All endpoints require the `token` header for authentication.

## Table of Contents

- [Plans](#plans)
  - [GET /v3/plans](#get-v3plans) -- List projects and plans
  - [POST /v3/plans](#post-v3plans) -- Create plan
  - [PATCH /v3/plans/{plan_id}](#patch-v3plansplan_id) -- Update plan
  - [DELETE /v3/plans/{plan_id}](#delete-v3plansplan_id) -- Delete plan
  - [GET /v3/plans/{plan_id}/details](#get-v3plansplan_iddetails) -- Plan details with feature counts
  - [GET /v3/plans/phases](#get-v3plansphases) -- List all phases
  - [GET /v3/plans/phases/{phase_id}](#get-v3plansphasesphase_id) -- Get phase by ID
  - [GET /v3/plans/tags](#get-v3planstags) -- List all tags
  - [GET /v3/plans/tags/{tag_id}](#get-v3planstagsag_id) -- Get tag by ID
- [Projects](#projects)
  - [POST /v3/projects](#post-v3projects) -- Create project
  - [PATCH /v3/projects/{project_id}](#patch-v3projectsproject_id) -- Rename project
  - [DELETE /v3/projects/{project_id}](#delete-v3projectsproject_id) -- Delete project
- [Schemas](#schemas)

---

## Plans

### `GET /v3/plans`

**Get Projects and Plans**

Returns an array of projects and plans visible to the authenticating token.

- **Operation ID:** `getPlans`
- **Tags:** `Read`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC GET PLANS AND ASSOCIATED PROJECTS`

**Response (200):**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `projects` | `array[object]` | No | No |  |
| `plans` | `array[object]` | No | No |  |

**`projects[]` properties:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No |  |
| `label` | `string` | Yes | No |  |
| `created_time` | `string (date-time)` | Yes | Yes |  |
| `last_edited_time` | `string (date-time)` | No | Yes |  |

**`plans[]` properties:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No | Example: `1` |
| `label` | `string` | Yes | No |  |
| `project_id` | `integer` | Yes | No | Example: `2` |
| `phase_id` | `integer` | Yes | Yes |  |
| `created_time` | `string (date-time)` | Yes | Yes |  |
| `last_edited_time` | `string (date-time)` | No | Yes |  |
| `tags` | `array[object]` | No | Yes | Array of `{id: number, label: string}` |

**Error Responses:** 400, 401, 403, 404, 429 (see [Common Errors](#common-error-responses))

```bash
curl -X GET 'https://api.vetro.io/v3/plans' \
  -H 'token: YOUR_API_TOKEN'
```

---

### `POST /v3/plans`

**Create Plan**

Create a new plan within a project.

- **Operation ID:** `createPlan`
- **Tags:** `Write`
- **Required Permissions:** `PUBLIC_WRITE_API_ACCESS`, `PUBLIC CREATE PLAN`

**Request Body** (required):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `label` | `string` | Yes | No | Example: `Plan 1` |
| `project_id` | `integer` | Yes | No | Example: `2` |

**Response (201):** Returns the created [Plan](#plan) object.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No | Example: `1` |
| `label` | `string` | Yes | No |  |
| `project_id` | `integer` | Yes | No | Example: `2` |
| `phase_id` | `integer` | Yes | Yes |  |
| `created_time` | `string (date-time)` | Yes | Yes |  |
| `last_edited_time` | `string (date-time)` | No | Yes |  |
| `tags` | `array[object]` | No | Yes |  |

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X POST 'https://api.vetro.io/v3/plans' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"label": "Beacon Lake Phase 1", "project_id": 2}'
```

---

### `PATCH /v3/plans/{plan_id}`

**Update Plan**

Update a plan. Only provided fields are changed.

- **Operation ID:** `update`
- **Tags:** `Write`
- **Required Permissions:** `PUBLIC_WRITE_API_ACCESS`, `PUBLIC UPDATE PLAN`

**Parameters:**

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `plan_id` | path | `integer` | Yes | Min: 1. Example: `2` |

**Request Body** (required):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `project_id` | `integer` | No | No | Example: `12` |
| `phase_id` | `integer` | No | Yes | Example: `2` |
| `label` | `string` | No | No | Example: `My new plan label` |

**Response (200):** Returns the updated [Plan](#plan) object.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No | Example: `1` |
| `label` | `string` | Yes | No |  |
| `project_id` | `integer` | Yes | No | Example: `2` |
| `phase_id` | `integer` | Yes | Yes |  |
| `created_time` | `string (date-time)` | Yes | Yes |  |
| `last_edited_time` | `string (date-time)` | No | Yes |  |
| `tags` | `array[object]` | No | Yes |  |

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X PATCH 'https://api.vetro.io/v3/plans/2' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"label": "My new plan label", "phase_id": 3}'
```

---

### `DELETE /v3/plans/{plan_id}`

**Delete Plan**

Delete a plan.

- **Operation ID:** `deletePlan`
- **Tags:** `Write`
- **Required Permissions:** `PUBLIC_WRITE_API_ACCESS`, `PUBLIC DELETE PLAN`

**Parameters:**

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `plan_id` | path | `integer` | Yes | Min: 1. Example: `2` |

**Response (200):** Returns the ID of the deleted plan as a `number`.

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X DELETE 'https://api.vetro.io/v3/plans/2' \
  -H 'token: YOUR_API_TOKEN'
```

---

### `GET /v3/plans/{plan_id}/details`

**Get Plan Details**

Returns a plan with its project, phase, and feature count per layer.

- **Operation ID:** `getPlanDetails`
- **Tags:** `Read`
- **Rate Limit Tier:** `medium`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC GET PLAN DETAILS`

**Parameters:**

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `plan_id` | path | `integer` | Yes | Example: `3` |

**Response (200):**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `plan` | [Plan](#plan) | No | No |  |
| `project` | [Project](#project) | No | No |  |
| `phase` | [Phase](#phase) or `object` | No | No | Example: `{"id": 1, "label": "Phase 1", "editable": true, "lifecycle_type_id": 1}` |
| `feature_count_by_layer` | `array[object]` | No | No |  |

**`feature_count_by_layer[]` properties:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `layer_id` | `number` | Yes | No |  |
| `count` | `number` | Yes | No |  |

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X GET 'https://api.vetro.io/v3/plans/3/details' \
  -H 'token: YOUR_API_TOKEN'
```

---

### `GET /v3/plans/phases`

**Get All Plan Phases**

Returns all plan phases.

- **Operation ID:** `getAllPlanPhases`
- **Tags:** `Read`
- **Rate Limit Tier:** `medium`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC GET PLAN DETAILS`

**Response (200):** Array of [Phase](#phase) objects.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No |  |
| `label` | `string` | Yes | No |  |
| `editable` | `boolean` | Yes | No |  |
| `lifecycle_type_id` | `integer` | Yes | No |  |

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X GET 'https://api.vetro.io/v3/plans/phases' \
  -H 'token: YOUR_API_TOKEN'
```

---

### `GET /v3/plans/phases/{phase_id}`

**Get Plan Phase by ID**

Returns a single phase by its ID.

- **Operation ID:** `getPlanPhaseById`
- **Tags:** `Read`
- **Rate Limit Tier:** `medium`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC GET PLAN DETAILS`

**Parameters:**

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `phase_id` | path | `number` | Yes | Example: `123` |

**Response (200):** A [Phase](#phase) object.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No |  |
| `label` | `string` | Yes | No |  |
| `editable` | `boolean` | Yes | No |  |
| `lifecycle_type_id` | `integer` | Yes | No |  |

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X GET 'https://api.vetro.io/v3/plans/phases/123' \
  -H 'token: YOUR_API_TOKEN'
```

---

### `GET /v3/plans/tags`

**Get All Plan Tags**

Returns all plan tags.

- **Operation ID:** `getAllPlanTags`
- **Tags:** `Read`
- **Rate Limit Tier:** `medium`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC GET PLAN DETAILS`

**Response (200):** Array of tag objects.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `number` | Yes | No |  |
| `label` | `string` | Yes | No |  |

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X GET 'https://api.vetro.io/v3/plans/tags' \
  -H 'token: YOUR_API_TOKEN'
```

---

### `GET /v3/plans/tags/{tag_id}`

**Get Plan Tag by ID**

Returns a single plan tag by its ID.

- **Operation ID:** `getPlanTagById`
- **Tags:** `Read`
- **Rate Limit Tier:** `medium`
- **Required Permissions:** `PUBLIC_READ_API_ACCESS`, `PUBLIC GET PLAN DETAILS`

**Parameters:**

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `tag_id` | path | `number` | Yes | Example: `123` |

**Response (200):**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `number` | Yes | No |  |
| `label` | `string` | Yes | No |  |

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X GET 'https://api.vetro.io/v3/plans/tags/123' \
  -H 'token: YOUR_API_TOKEN'
```

---

## Projects

### `POST /v3/projects`

**Create Project**

Create a new project.

- **Operation ID:** `createProject`
- **Tags:** `Write`
- **Required Permissions:** `PUBLIC_WRITE_API_ACCESS`, `PUBLIC CREATE PROJECT`

**Request Body** (required):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `label` | `string` | Yes | No | Example: `Project 1` |

**Response (201):** Returns the created [Project](#project) object.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No |  |
| `label` | `string` | Yes | No |  |
| `created_time` | `string (date-time)` | Yes | Yes |  |
| `last_edited_time` | `string (date-time)` | No | Yes |  |

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X POST 'https://api.vetro.io/v3/projects' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"label": "Beacon Lake"}'
```

---

### `PATCH /v3/projects/{project_id}`

**Rename Project**

Rename a project.

- **Operation ID:** `renameProject`
- **Tags:** `Write`
- **Required Permissions:** `PUBLIC_WRITE_API_ACCESS`, `PUBLIC UPDATE PROJECT`

**Parameters:**

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | `integer` | Yes | Min: 1. Example: `2` |

**Request Body** (required):

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `label` | `string` | Yes | No | Example: `Project 1` |

**Response (200):** Returns the updated [Project](#project) object.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No |  |
| `label` | `string` | Yes | No |  |
| `created_time` | `string (date-time)` | Yes | Yes |  |
| `last_edited_time` | `string (date-time)` | No | Yes |  |

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X PATCH 'https://api.vetro.io/v3/projects/2' \
  -H 'token: YOUR_API_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"label": "Beacon Lake Renamed"}'
```

---

### `DELETE /v3/projects/{project_id}`

**Delete Project**

Delete a project.

- **Operation ID:** `deleteProject`
- **Tags:** `Write`
- **Required Permissions:** `PUBLIC_WRITE_API_ACCESS`, `PUBLIC DELETE PROJECT`

**Parameters:**

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | `integer` | Yes | Min: 1. Example: `2` |

**Response (200):** Returns the ID of the deleted project as a `number`.

**Error Responses:** 400, 401, 403, 404, 429

```bash
curl -X DELETE 'https://api.vetro.io/v3/projects/2' \
  -H 'token: YOUR_API_TOKEN'
```

---

## Schemas

### Project

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No |  |
| `label` | `string` | Yes | No |  |
| `created_time` | `string (date-time)` | Yes | Yes |  |
| `last_edited_time` | `string (date-time)` | No | Yes |  |

---

### Plan

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No | Example: `1` |
| `label` | `string` | Yes | No |  |
| `project_id` | `integer` | Yes | No | Example: `2` |
| `phase_id` | `integer` | Yes | Yes |  |
| `created_time` | `string (date-time)` | Yes | Yes |  |
| `last_edited_time` | `string (date-time)` | No | Yes |  |
| `tags` | `array[object]` | No | Yes |  |

**`tags[]` properties:**

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `number` | Yes | No |  |
| `label` | `string` | Yes | No |  |

---

### Phase

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `integer` | Yes | No |  |
| `label` | `string` | Yes | No |  |
| `editable` | `boolean` | Yes | No |  |
| `lifecycle_type_id` | `integer` | Yes | No |  |

---

### NullGeom

No geometry. Used when a feature has no spatial representation.

Type: `string` (nullable)

---

### Point

GeoJSON point geometry.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | Yes | No | Must be `"Point"` |
| `coordinates` | `array[number]` | Yes | No | `[lng, lat]`. Min/max items: 2. Example: `[-157.140204, 37.2516]` |

```json
{
  "type": "Point",
  "coordinates": [-81.5158, 30.1025]
}
```

---

### LineString

GeoJSON linestring geometry.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | Yes | No | Must be `"LineString"` |
| `coordinates` | `array[array[number]]` | Yes | No | Array of `[lng, lat]` pairs |

```json
{
  "type": "LineString",
  "coordinates": [
    [-81.5158, 30.1025],
    [-81.5162, 30.1030],
    [-81.5170, 30.1028]
  ]
}
```

---

### MultiPolygon

GeoJSON multi-polygon geometry.

Type: `object`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `type` | `string` | No | No | Must be `"MultiPolygon"` |
| `coordinates` | `array[array[array[array[number]]]]` | No | No | Nested coordinate rings |

---

### LayerId

ID of a Vetro layer.

Type: `integer`
Example: `14`

---

### PlanId

ID of a Vetro plan.

Type: `integer`
Example: `8`

---

## Common Error Responses

All endpoints return these standard error shapes:

**400 Bad Request:**

```json
{
  "message": "string",
  "errors": {
    "path": "string",
    "message": "string",
    "errorCode": "string"
  }
}
```

**401 Unauthorized / 403 Forbidden / 404 Not Found / 429 Too Many Requests:**

```json
{
  "error": "string"
}
```
