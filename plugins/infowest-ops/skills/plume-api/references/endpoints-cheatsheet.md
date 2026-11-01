# Plume endpoints cheat sheet (live-verified)

Every call below was run against FFH's Gamma cloud on 2026-11-10 with `plume.py`. Field
lists are what came back, not just what the spec documents. Paths are relative to `/api`.
IDs are placeholders.

## Find a customer

`GET /partners/customers/search/{keyword}?field=<accountId|email|name|locationId>`
(`plume.py find`). The `exactMatch` and `startsWith` options default to true; `limit` and
`skip` page through results (`plume.py find` sends `--limit`, default 20, and warns on stderr
when a search fills it). The keyword `null` is rejected (422). It returns an array, one
element per customer:

`id` (customerId), `accountId`, `name`, `email`, `emailVerified`, `partnerId`,
`locations[] {id}`, `firstKnownLoginTimestamp`, `migrated`, `provisioningSsoAuditTrail`.

- **`accountId` is the Sonar account ID on 45% of FFH customers** (1,770 of 3,905) after a
  verified backfill on 2026-11-10. It added 1,013 customers whose email and name matched
  exactly one Sonar account. Before that, 757 already had it. The rest keep Plume's default
  UUID, or a number still under review, so fall back to email, then name. A Plume name can
  be a secondary Sonar contact, such as the Account Manager.
- **`accountId` rules** (Plume Support, 2026-11-19): it's a string and must be unique within
  FFH; Plume says a duplicate gets a 400 or 422 (not tested, so check with a search before
  writing anyway). Letters, digits, `-` and `_` are fine; avoid `<` and `>`; keep it under
  128 characters.
- **Listing every customer:** `GET /Customers` and `/Customers/count` are admin-only routes
  and return 401 for partner tokens. Plume recommends the Partner Portal CSV export for a
  full roster or count. Paging the search with `skip` works (FFH has about 3,900 customers),
  but Plume says to keep `skip` under 10,000. `GET /Customers/v2/search` also exists and
  requires `searchString` and `searchEntities` parameters.
- **Sonar can't supply a Plume serial.** FFH's Sonar equipment lists only the Calix ONT.

`GET /partners/nodes/{serial}` (`plume.py find --serial`) returns the full inventory record:
- `customerId` and `locationId`, when the node is claimed
- `serialNumber`, `model`, `firmwareVersion`
- `residentialGateway`, `unclaimable`
- the MACs: `radioMac24`, `radioMac50`, `radioMac60`, `ethernetMac`, `ethernet1Mac`,
  `bluetoothMac`
- `packId`, `partnerId`, `shipDate`, `partNumber`, `purchaseOrderNumber`, `createdAt`,
  `updatedAt`, and others

For an unclaimed node it returns no `customerId` or `locationId`. Use
`excludeUnclaimed=true` to skip unclaimed nodes.

## Locations and service level

- `GET /Customers/{id}/locations` returns `id`, `name`, `createdAt`, `customerId`,
  `serviceId` and `accountId`. Most FFH customers have one location.
- `GET /Customers/{id}/locations/{locationId}/serviceLevel` returns
  `{auto, status}`, where `status` is `fullService`, `basicService` or `NoService`.
  `NoService` means home Wi-Fi is off, though Ethernet still works.

## Nodes (gateway and pods)

`GET /Customers/{id}/locations/{locationId}/nodes` returns `{nodes: [...]}`. The key fields:

| Field | Notes |
|---|---|
| `id` / `serialNumber` | node serial |
| `model` | FFH has the PP603X (seen as the gateway in router mode, Ethernet backhaul) and the PP403Z / PP443Z pods |
| `connectionState` | `connected`, `disconnected`, `unknown`, **and `unavailable`**: claimed but never reached Plume's cloud, or pre-provisioned or suspended (Plume Support 2026-11-11). Treat as offline |
| `connectionStateChangeAt` | when it last went up or down |
| `residentialGateway`, `networkMode` | `router` on the gateway; `bridge`, or null when offline, on pods |
| `backhaulType` | `ethernet`, `wifi`, or `unknown` when offline |
| `health` | `{status, score, details}`, e.g. `excellent` / 5 |
| `connectedDeviceCount`, `firmwareVersion`, `publicIp`, `2gChannel`, `5gChannel`, `alerts` | |

`plume.py summary <customerId>` combines locations, service level and these fields.

## Topology and devices

- `GET /Customers/{id}/locations/{locationId}/forceGraph` returns `{vertices, edges}`, the
  pod and client tree. Use it rather than the node's `leafToRoot`.
- `GET /Customers/{id}/locations/{locationId}/devices` returns `{devices: [...]}` with about
  50 fields per client. Useful ones:
  - identity: `mac`, `name`, `nickname`, `hostName`, `ip`, `brand`, `category`, `kind`
  - connection: `connectionState`, `connectionStateChangeAt`, `firstConnectedAt`, `medium`,
    `freqBand`, `channel`, `health`, `leafToRoot`
  - controls: `freeze`, `steering`, `qos`
  - `/devices/{mac}` returns one client.

## Speed test

`GET /Customers/{id}/locations/{locationId}/nodes/{serial}/speedTestResults?granularity=days&limit=7`
returns `{downloadSpeeds[], uploadSpeeds[], statsDateRange}`. Each sample is
`{timestamp, value (Mbps), testType: OOKLA, serverId, serverName}`. Add
`showFailedSpeedTests=true` to include failures. Run it on the gateway's serial.

## App QoE

`GET /Customers/{id}/locations/{locationId}/appqoe/traffic_class_stats`:
- **Required params:** `granularity` (`total`, `1 minute`, `15 minutes`, `1 hour` or
  `1 day`), plus `startTime` and `endTime` (UTC, `yyyy-mm-ddThh:MM:ss.000Z`).
- **Optional:** `macs`, `trafficClasses`, `limit`.
- **Returns:** `{granularity, startTime, devices: [{mac, trafficClasses: [{name, apps,
  stats}]}]}`. `stats` holds per-bucket arrays (`sampleCount`, `lanLatencyAvg`, `good`, …;
  null where there's no traffic). Traffic classes include `av_streaming`, `gaming` and
  `video_conferencing`.

```bash
python3 scripts/plume.py get /Customers/<id>/locations/<loc>/appqoe/traffic_class_stats \
  --params "granularity=1 hour" startTime=2026-01-01T00:00:00.000Z endTime=2026-01-02T00:00:00.000Z
```

**Use only the GET above.** The others fail:
- `POST …/appqoe/AppQoeStatsByTrafficClass` (the call the partner article describes) returns
  401. Plume Support suggested a GET form of it, which returns 404 on Gamma (tested
  2026-11-11). On 2026-11-24 Plume said the POST is meant for its mobile app, and that
  `traffic_class_stats` is the supported call for partner tools.
- Plume Support's 2026-11-19 answer said to use singular paths
  (`/Customer/{id}/location/{locationId}/appqoe/...`) and `/location/{locationId}/...`. Those
  don't exist on Gamma: they return 404 "There is no method to handle GET /Customer/..."
  (tested 2026-11-19), and the spec has no singular `/Customer/` paths. Keep to the plural
  `/Customers/.../locations/...` form. Plume withdrew that advice on 2026-11-24.
- `GET …/flex/qoe` returns 401. It's for WorkPass (Flex) only, so it's off on HomePass.

**App QoE is not enabled for FFH.** On 2026-11-19 the `GET …/capabilities` response for 40
FFH homes had no App QoE entry at all, and `traffic_class_stats` returned `devices: []`.
Plume Support confirmed on 2026-11-24 that this is because App QoE / App Prioritization is
off in FFH's partner configuration on Gamma. Turning it on goes through FFH's Plume TAM and
account executive. As of 2026-11-24, FFH's CSM was checking whether the contract covers it.
Support case 00391639 closed on 2026-12-01 with that still open, so follow up with the CSM,
not Support. It also needs pod firmware that classifies application traffic (6.4 or
later). Once it's on, Plume says an empty result for a capable home just means no
classified app traffic (streaming, gaming, video calls) in that window. Until then, expect
empty results.

## Writes (need `--yes`, confirm first)

None of these were run while building the skill. They come from the spec and Plume's
partner articles:

| Call | Effect |
|---|---|
| `PUT /Customers/{id}/locations/{loc}/nodes/{serial}/reboot`, `PUT …/locations/{loc}/reboot` | reboots one pod, or every pod in the home |
| `PATCH …/serviceLevel` `{status}` | changes HomePass features; `NoService` turns Wi-Fi off |
| `PATCH /Customers/{id}/locations/{loc}` `{serviceId}` | sets the ISP service ID |
| `PATCH /Customers/{id}` `{"accountId": "<Sonar ID>"}` | sets the customer's account ID; its locations follow. This is the record Plume says to update, and the one the 2026-11-10 backfill used. `PATCH /partners/nodes/{serial}` is hardware-inventory metadata only, so don't use it for the account ID |
| `DELETE …/nodes/{serial}` | unclaims a node (RMA) and frees a license |
| `DELETE /Customers/{id}/locations/{loc}` | archives the location and unclaims all its hardware |
| `DELETE /Customers/{id}` | deletes the customer and starts a GDPR erase |

Most Plume writes take form fields (`--form key=value`), not JSON.
