# Webhooks

Vetro webhooks deliver real-time notifications via HTTP POST when data changes occur. Instead of polling, register a webhook URL and define rules to receive events for features, change sets, plans, plan tags, and layers.

## Supported Event Types

| Category | Events |
|----------|--------|
| Feature | `feature.created`, `feature.updated`, `feature.deleted` |
| Change Set | `changeSet.created`, `changeSet.updated`, `changeSet.change.completed` |
| Plan | `plan.created`, `plan.updated`, `plan.deleted` |
| Plan Tag | `plan.tag.created`, `plan.tag.deleted` |
| Layer | `layer.created`, `layer.deleted` |

Webhooks can be created manually in the Webhook Tab within the Vetro UI, or programmatically via the API.

## Creating a Webhook

```javascript
const TOKEN = 'TOKEN_FOR_CUSTOMER_X';

async function createWebhook(planId) {
  await fetch('https://api.vetro.io/v3/webhooks', {
    method: 'POST',
    headers: {
      token: TOKEN,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      url: 'http://my-webhook-url.com',
      label: 'Construction Webhook for Customer X',
      rules: [
        {
          event_types: ['feature.created', 'feature.updated', 'feature.deleted'],
          filters: { plan_ids: [planId] },
        },
        {
          event_types: ['changeSet.created', 'changeSet.updated'],
          filters: { plan_ids: [planId] },
        },
      ],
      headers: { someKey: '' },
    }),
  });
}
```

Each rule targets a category of events and can include filters to scope which plans, layers, or tags trigger the webhook.

---

## Schemas

### `id`

The unique identifier for the webhook.

Type: `number`

---

### `url`

The URL that the webhook will send a POST request to.

Type: `string`

---

### `status`

Current status of the webhook.

Type: `string`

Enum values: `running`, `starting`, `destroying`, `updating`

---

### `plan_ids_filter`

A list of plan IDs to filter by.

Type: `array[number]`
Nullable: Yes

---

### `tag_ids_filter`

A list of tag IDs to filter by.

Type: `array[number]`
Nullable: Yes

---

### `layer_ids_filter`

A list of layer IDs to filter by.

Type: `array[number]`
Nullable: Yes

---

### `headers`

The headers that will be sent with the webhook.

Type: `object`

Additional properties type: `string` (arbitrary key-value string pairs).

---

### `created_time`

The date and time the webhook was created.

Type: `string (date-time)`

---

### `last_edited_time`

The date and time the webhook was last updated.

Type: `string (date-time)`

---

### `created_by_user_id`

The user ID of the user who created the webhook.

Type: `number`

---

### `created_by_token_id`

The token ID of the token that created the webhook.

Type: `number`
Nullable: Yes

---

## Rule Types

Rules define which events trigger the webhook and how to filter them. The `rules` array on a webhook accepts any combination of the following rule types.

### `plan_rule`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `event_types` | `array[string]` | No | No | Allowed values: `plan.created`, `plan.deleted`, `plan.updated` |
| `filters` | `object` | No | No | See below |

**`filters`**:

| Property | Type | Nullable | Description |
|----------|------|----------|-------------|
| `plan_ids` | `array[number]` | Yes | Plan IDs to filter by |

---

### `plan_tag_rule`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `event_types` | `array[string]` | No | No | Allowed values: `plan.tag.created`, `plan.tag.deleted` |
| `filters` | `object` | No | No | See below |

**`filters`**:

| Property | Type | Nullable | Description |
|----------|------|----------|-------------|
| `plan_ids` | `array[number]` | Yes | Plan IDs to filter by |
| `tag_ids` | `array[number]` | Yes | Tag IDs to filter by |

---

### `layer_rule`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `event_types` | `array[string]` | No | No | Allowed values: `layer.created`, `layer.deleted` |
| `filters` | `object` | No | No | See below |

**`filters`**:

| Property | Type | Nullable | Description |
|----------|------|----------|-------------|
| `plan_ids` | `array[number]` | Yes | Layer IDs to filter by |

---

### `feature_rule`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `event_types` | `array[string]` | No | No | Allowed values: `feature.created`, `feature.deleted`, `feature.updated` |
| `filters` | `object` | No | No | See below |

**`filters`**:

| Property | Type | Nullable | Description |
|----------|------|----------|-------------|
| `plan_ids` | `array[number]` | Yes | Plan IDs to filter by |
| `layer_ids` | `array[number]` | Yes | Layer IDs to filter by |

---

### `changeset_rule`

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `event_types` | `array[string]` | No | No | Allowed values: `changeSet.created`, `changeSet.updated`, `changeSet.change.completed` |
| `filters` | `object` | No | No | See below |

**`filters`**:

| Property | Type | Nullable | Description |
|----------|------|----------|-------------|
| `plan_ids` | `array[number]` | Yes | Plan IDs to filter by |
| `layer_ids` | `array[number]` | Yes | Layer IDs to filter by |

---

### `rule` (union type)

A single rule is one of the five rule types above (`plan_rule`, `plan_tag_rule`, `layer_rule`, `feature_rule`, `changeset_rule`). The API uses `oneOf` to determine which variant applies based on the `event_types` values provided.

### `rules`

The `rules` property on a webhook is an array of `rule` objects. Each element can be any of the five rule variants. Multiple rules can be combined to listen for different event categories on the same webhook.

---

## Composite Schemas

### `webhook_full`

The complete webhook object returned by the API.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `number` | No | No | Unique identifier |
| `url` | `string` | No | No | POST target URL |
| `status` | `string` | No | No | Enum: `running`, `starting`, `destroying`, `updating` |
| `rules` | `array[rule]` | No | No | Rules defining when the webhook fires |
| `headers` | `object` | No | No | Headers sent with webhook requests |
| `created_time` | `string (date-time)` | No | No | Creation timestamp |
| `last_edited_time` | `string (date-time)` | No | No | Last update timestamp |
| `created_by_user_id` | `number` | No | No | User who created the webhook |
| `created_by_token_id` | `number` | No | Yes | Token that created the webhook |

---

### `webhook_create_payload`

Request body for `POST /v3/webhooks`.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `url` | `string` | No | No | POST target URL |
| `rules` | `array[rule]` | No | No | Rules defining when the webhook fires |
| `headers` | `object` | No | No | Headers sent with webhook requests |
| `label` | `string` | No | No | A label for the webhook |

---

### `webhook_update_payload`

Request body for updating a webhook.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `id` | `number` | No | No | Webhook ID to update |
| `url` | `string` | No | No | POST target URL |
| `rules` | `array[rule]` | No | No | Rules defining when the webhook fires |
| `headers` | `object` | No | No | Headers sent with webhook requests |

---

### `webhook_request_meta`

Metadata about a single webhook delivery attempt.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `identifier` | `string` | No | No | Unique identifier for the request |
| `status` | `number` | No | No | HTTP status code received. `-1` means the request did not reach the server. |
| `time` | `number` | No | No | Time the request was sent (ms since Unix epoch) |

---

### `webhook_request_page`

Paginated list of webhook delivery attempts.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `results` | `array[webhook_request_meta]` | No | No | List of request metadata objects |
| `next` | `string` | No | Yes | Cursor for next page |

---

### `webhook_request_data`

Full details of a webhook delivery.

| Property | Type | Required | Nullable | Description |
|----------|------|----------|----------|-------------|
| `url` | `string` | No | No | The URL the request was delivered to |
| `headers` | `object` | No | No | Headers sent with the request |
| `metadata` | `object` | No | No | Request metadata |
| `body` | `array[object]` | No | No | Array of event payloads |

**`body[]` items**:

| Property | Type | Description |
|----------|------|-------------|
| `meta` | `object` | Event metadata (see below) |
| `data` | `object` | The data associated with the event |

**`meta`** properties:

| Property | Type | Description |
|----------|------|-------------|
| `eventType` | `string` | The event type that triggered this delivery |
| `id` | `string` | UUID assigned to this specific event |
