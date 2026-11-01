# Vetro FiberMap Developer Guides

Source: https://app.vetro.io/integrations/list/guides

## Authentication

- **Method**: API key in request header
- **Header name**: `token`
- **Base URL**: `https://api.vetro.io`

```bash
curl --request GET \
  --url https://api.vetro.io/v3/features/query \
  --header 'token: YOUR_TOKEN'
```

### Token Types

#### Personal Tokens

- Created via Developer Portal > Tokens tab > "Generate New Token"
- Tied to the creating user's identity and permissions
- Actions performed with a personal token are attributed to the creator
- Subject to more stringent rate limits than automation tokens
- **NOT** suitable for frequent API calls or heavy workflows
- Token stops working if the user's account is deactivated or deleted
- Best practice: create a unique, clearly labeled token for each workflow

#### Automation Tokens (Integration Tokens)

- Primarily for VETRO Partners acting on behalf of VETRO Customers
- Only a **customer** can create an automation token
- Only a **partner** can use that token
- Requires purchasing an automation package from VETRO Support
- Created via Tokens tab > "Generate New Token" in Automation Tokens section
- Customer assigns token to specific VETRO Partner
- Customer can curate which plans and layers the partner can access via "Edit Permissions"

### Token Policy

- Tokens must NOT be shared with unauthorized third parties
- Tokens are restricted to APIs listed in the Developer Portal only
- API calls are subject to usage limits and throttling
- Reverse engineering of APIs is prohibited
- Violations result in token revocation and potential legal action

---

## Rate Limits

API calls are subject to rate limit tiers (visible per-endpoint in the API spec as `x-rate-limit`):
- Tiers observed: `medium`, `heavy`
- Exceeding thresholds triggers request throttling
- Persistent overuse may result in temporary suspension or permanent revocation

---

## Examples

### 1. Exporting a Plan (Async Process)

Exporting is asynchronous with three steps:

1. **Request Export**: POST to initiate the export
2. **Poll**: GET the export status until `status === 'COMPLETE'`
3. **Download**: Fetch the file from the returned `download_url`

```javascript
const TOKEN = 'YOUR_TOKEN';
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function main(planId) {
  const exportId = await initiateExport(planId);
  let downloadUrl = null;
  while (!downloadUrl) {
    await sleep(1000);
    downloadUrl = await getDownloadUrlIfComplete(exportId);
  }
  const response = await fetch(downloadUrl);
  const blob = await response.blob();
  return blob;
}

async function initiateExport(planId) {
  const response = await fetch(`https://api.vetro.io/v3/export/plan/${planId}`, {
    headers: { token: TOKEN },
  });
  const json = await response.json();
  return json.export_id;
}

async function getDownloadUrlIfComplete(exportId) {
  const response = await fetch(`https://api.vetro.io/v3/export/${exportId}`, {
    headers: { token: TOKEN },
  });
  const json = await response.json();
  return json.status === 'COMPLETE' ? json.download_url : null;
}
```

### 2. Keeping Data Synced (Webhooks)

Create webhooks to listen for change events instead of polling.

Supported events:
- `feature.created`
- `feature.updated`
- `feature.deleted`
- `changeSet.created`
- `changeSet.updated`

Webhooks can be created manually in the Webhook Tab or via the API.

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

### 3. Pushing Data via Change Sets

VETRO accepts data from third-party systems as **Change Sets** (packages of proposed changes).

Key points:
- Submitting a Change Set does NOT automatically apply changes
- To auto-apply: set `?apply=true` query parameter (requires `APPLY CHANGESET` permission)
- If apply succeeds: Change Set status = "Closed", message = "Changeset package {id} applied"
- If apply fails: Change Set status = "Open", message = "Changeset package {id} created but not applied due to errors."
- In both cases: Change Set is created, response status code = 201
- Features reference plan, layer, and status by their IDs (not labels)

#### Mapping Status Labels to IDs

```javascript
const TOKEN = 'TOKEN_FOR_CUSTOMER_X';

async function getStatusLabelToIdMap() {
  const response = await fetch('https://api.vetro.io/v3/lifecycle', {
    headers: { token: TOKEN },
  });
  const data = await response.json();
  const statuses = data.features_statuses;
  return Object.fromEntries(statuses.map((status) => [status.label, status.id]));
}
```

#### Creating a Feature via Change Set

This example creates a Splitter at a Network Point and sets statuses to "Constructed":

```javascript
const TOKEN = 'TOKEN_FOR_CUSTOMER_X';

async function createSplitterAndSetStatusToConstructed(
  planId,
  parentFeatureVetroId,
  statusLabelToIdMap,
  layerLabelToIdMap
) {
  const splitter = {
    type: 'Feature',
    'x-vetro': {
      plan_id: planId,
      parent_vetro_id: parentFeatureVetroId,
      layer_id: layerLabelToIdMap['Splitter'],
      status_id: statusLabelToIdMap['Constructed'],
    },
    properties: {
      'Splitter Configuration': '1:8',
    },
    geometry: null,
  };

  const createAction = {
    type: 'Feature Create',
    description: 'Create the splitter',
    payload: splitter,
  };

  const updateStatusAction = {
    type: 'Attribute Change',
    description: 'Set parent status to Constructed',
    payload: {
      vetro_id: parentFeatureVetroId,
      'x-vetro': {
        status_id: statusLabelToIdMap['Constructed'],
      },
    },
  };

  const response = await fetch('https://api.vetro.io/v3/changeset?apply=true', {
    method: 'POST',
    headers: {
      token: TOKEN,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      package: {
        label: 'Sample Change Set',
        description: 'Create Splitter and set status to Constructed',
        changes: [createAction, updateStatusAction],
      },
    }),
  });

  const data = await response.json();
  return data.package_id;
}
```

---

## Automations & Partner Guidelines

### "Preferred" Partner Status

Partners achieving "Preferred" status must follow all general guidelines AND implement each workflow of their automation integration.

### Integration Guidelines

1. **Data Synchronization**: Keep critical data synced across systems. No data lag exceeding 24 hours.
2. **Webhooks Usage**: Use webhooks instead of polling to minimize server load.
3. **Changeset Integration**: Return all modifications (especially as-builts) to VETRO using Change Sets.
4. **Using Widgets**: Use VETRO's specialized widgets for complex operations (e.g., splicing).
5. **Token Policy Compliance**: Follow VETRO's token policies for secure access.
6. **Endpoint Use**: Only use published/documented endpoints.
7. **Status Communication**: Use VETRO's predefined attributes for status updates.

---

## Change Set Action Types

Based on the API spec, valid Change Set action types include:

| Action Type | Description |
|---|---|
| `Feature Create` | Create a new feature |
| `Feature Delete` | Delete an existing feature |
| `Attribute Change` | Update attributes on a feature |
| `Geometry Change` | Update geometry of a feature |
| `Connection Change` | Modify connections between features |
| `Bulk Attribute Change` | Update attributes on multiple features |
