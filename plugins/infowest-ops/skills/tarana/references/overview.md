# Tarana TCS API: behavior reference

Sources, so you can weigh conflicting claims:

- **Spec**: vendor OpenAPI v1.5.3, matching the portal copy as of 2026-10-13. Default source.
- **Admin Guide**: TCS Administration Guide Rev 1.15 (2026).
- **App notes**: APIs (2024-08), Integration Framework (2024-01), Webhooks (2025-04),
  Telemetry Streaming (v2.5, 2026-10). The older notes use v1 paths and an older hostname.
- **KB**: Tarana support knowledge base articles and TCS release notes through 2026-09-22.
  Some KB examples use deprecated or nonexistent endpoints; the spec wins on paths and fields.

None of it is verified against a live tenant. When you confirm or disprove an item live,
update it and add the date.

Contents:
1. Transport and auth
2. Response envelope and errors
3. Bulk responses
4. Async operations
5. Time and unit conventions
6. Pagination
7. Field-name drift between versions
8. Patch styles
9. Device config fields worth knowing
10. Webhook delivery and signature verification
11. Spec defects

## 1. Transport and auth

- Base URL `https://api.tcs.taranawireless.com` (spec), fronted by AWS API Gateway. The
  Integration Framework note (2024) shows `https://api.cloud.taranawireless.com`; treat that
  as an older hostname until a live call shows which still resolves.
- **Keys are issued by Tarana Support**, not generated in the portal (APIs note, Admin
  Guide). A key is specific to one TCS instance (Prod, Trial), so a Trial key against the
  Prod URL fails. Each key is registered to a TCS user's email, and TCS refuses to delete a
  user who has a key registered. Whether the key's permissions follow that user's role is
  not documented.
- One header: `x-api-key: <key>`. A missing or bad key returns `403`, not `401`:
  `{"data":null,"error":{"code":403,"message":"Invalid API Key.","status":"Forbidden"}}`.
- An unknown method/path combination also returns `403` (`"Unsupported API"`), so a typo
  in a path looks like an auth failure. Check the path before suspecting the key.
- `504 INTEGRATION_FAILURE` means the gateway timed out talking to the backend. Retry with
  backoff for reads; for writes, read state back before retrying.
- **Quota: 10,000 calls per operator per calendar month** (Admin Guide; Integration
  Framework note). That is roughly 330 a day, shared by every person and integration using
  the operator. Tarana positions the API for event-driven work (provisioning,
  commissioning, decommissioning), not monitoring loops. Use webhooks for events and
  telemetry streaming for metrics. How the quota is enforced (a `429`, a `403`, or a
  silent cutoff) is not documented.
- Swagger's "Try it out" in the portal sends real calls to the production network and
  counts against the same quota.
- `multipart/form-data` is used only by `upload-snapshot`.

## 2. Response envelope and errors

Almost every response is:

```json
{"data": <payload or null>, "error": {"code": 400, "message": "...", "status": "Bad Request"}}
```

On success `error` is absent or null. Errors use the HTTP status and repeat it in
`error.code`. The exception is `POST /v1/network/radios/mac-search`, which returns
`{"items": [...]}` with no `data` wrapper.

Paginated lists put the page in `data`: `{items, count, offset, totalCount}`.

## 3. Bulk responses

Bulk endpoints (`/v3/network/radios` GET/PATCH, `delete`, SLA profile create, alarm
ack/unack, batch reboot/upgrade, set-password) return one result per input:

```json
{"data": {"items": [
  {"request": "S111F1202200226", "data": {...}, "error": null},
  {"request": "S111F1202200227", "data": null, "error": {"code": 404, "message": "..."}}
]}}
```

The HTTP status can be `200`/`202` with failed items inside, and alarm ack/unack returns
`207` for partial success. Count successes and failures from `items[]` and report both.

## 4. Async operations

| Operation | Poll path | Status field | Final values (per spec) |
|---|---|---|---|
| Config | `/v1/operations/config/id/{id}` | `data.status` | SUCCESS, FAILED, PARTIAL_SUCCESS, ABORTED, SETCONFIG_FAILED, SAVECONFIG_FAILED, SETCONFIG_SKIPPED |
| Reboot | `/v1/operations/reboot/id/{id}` | `data.status` | SUCCESS, FAILED (this is the trigger status, not "came back up") |
| Upgrade | `/v1/operations/upgrade/id/{id}` | `data.status` | SUCCESS, FAILED |
| Snapshot | `/v1/operations/snapshot/id/{id}` | `data.status` | COMPLETED, PARTIAL_COMPLETED, FAILED |
| Speed test | `/v1/operations/speed-test/id/{id}?serialNumber=` | `data.status` | COMPLETED, STOPPED, FAILED |
| Alignment | `/v1/operations/alignment/id/{id}` | `data.status` | COMPLETED, FAILED |
| Ping | `/v2/operations/ping/id/{id}?serialNumber=` | `data.testStatus` | not enumerated |
| Traceroute | `/v1/operations/traceroute/id/{id}?serialNumber=` | `data.testStatus` | not enumerated |
| Reboot batch | `/v1/operations/reboot/batch/{batchId}` | per item | — |
| Upgrade batch | `/v1/operations/upgrade/batch/{batchId}` | per item | — |

Notes:

- A reboot `SUCCESS` means the reboot was triggered. To confirm the radio came back, read
  `device` and check `connected` and `uptimeSeconds`.
- Speed tests move through QUEUED, IN_PROGRESS, IN_PROGRESS_TELEMETRY_DATA,
  IN_PROGRESS_DOWNLINK and IN_PROGRESS_UPLINK before finishing. Throughput is in **kbps**.
- `getSpeedTestBaselineResult` is a `POST` (`/v1/network/radios/{sn}/speed-test/get-baseline`)
  even though it only reads. Mark a result as the baseline with
  `POST .../speed-test/set-baseline` `{"operationId": "..."}`.
- Alignment: `durationSeconds` must be 15–180. Add `?statsOnly=true` to the result call to
  skip raw scores.
- `PATCH /v3/network/radios/{sn}` returns no operation ID. Read the device back instead.
- `mute`/`unmute` return a config operation (`operationId`, `operationStatus`).
- The spec's ~ timings: config ~1 min, reboot ~5 min, speed test ~1 min, ping ~5 s.

## 5. Time and unit conventions

The suffix is usually right; the example values sometimes are not.

| Field pattern | Unit |
|---|---|
| `*TimeSeconds`, `*Seconds` | epoch / duration seconds |
| `*TimeMillis`, `*Millis`, `createdTimeMs` | epoch / duration milliseconds |
| `*Nanos` (`lastDisconnectTimeNanos`, ping v1 RTTs) | nanoseconds |
| Alarm `timeCreated` | no suffix; the example (`1712136109645448960`) is nanoseconds |
| Search `firstSeenTime.gte/lte` | epoch **milliseconds** |
| Carrier `frequency` | **kHz** (`3550000` = 3550 MHz) |
| Carrier `bandwidth` / `channelWidth` | MHz |
| `txPower`, `transmitEirpMax`, `rn/bnTransmitPower` | dBm |
| Speed test throughput | kbps; latency in ms |
| `heightAgl` | meters |
| Ping v2 RTTs | milliseconds (`*Millis`) |

## 6. Pagination

| Endpoint family | Parameters | Notes |
|---|---|---|
| Hierarchy lists, users, retailers, orphans | `offset`, `count` (query) | `sortBy`, `order` ASC/DESC |
| `POST /v2/network/radios/search` | `offset`, `count` (body) | loop until `offset >= totalCount` |
| Alert configurations | `offset`, `count` (1–100) | |
| Software packages | `offset`, `limit` | sorted by `buildTimeMillis` DESC by default |
| Device alarms | `count` only | no offset; raise `count` to see more |
| Webhooks, SLA profiles, collectors | none | full list in one response |

The maximum page size is not documented outside alert configs.

## 7. Field-name drift between versions

| Concept | Names in use |
|---|---|
| Hostname | `hostName` (v2 device, `/state`, v1 device list) vs `hostname` (v3 device) |
| Primary BN on an RN | `primaryBn` (v2/v3 device) vs `preferredBn` (v1 device list, orphans) |
| Primary BN toggle | `primaryBnEnabled` (operator, sector) vs `preferredBnEnabled` (v1 device list) |
| Carrier width | `channelWidth` (sector `Carrier`) vs `bandwidth` (device carriers) |
| SLA profile | `slaProfile` (spec, v3) vs `sla-profile` (Integration Framework note's v1 examples) |

`v3` device details drop `services` and `webUiAdminUserEnabled`; read services from
`GET /v2/network/radios/{sn}/services`.

## 8. Patch styles

- **Merge object**: `PATCH /v3/network/radios/{sn}` and the bulk form
  `{"northboundDeviceConfigs":[{"serialNumber":"...","deviceConfigUpdate":{...}}]}`.
  Send only the fields to change. `dataVlan: 0` resets the VLAN to default.
- **JSON Patch, replace only**: operator, operator policies, region, market, site, cell,
  sector, SLA profile, device services, alert config, webhook. Body is an array of
  `{"op":"replace","path":"/field","value":...}`. Other ops return `400`. Each
  `JsonPatch*Request` schema in the spec has a table of allowed paths.
- **PUT full object**: users, retailers, collectors, change-parent.

Device services (`/v2/.../services`) take `{"override": bool, "enable": bool}` per service
(`remoteAccess`, `webLocal`, `webAdminAccess`). `override: false` reverts to the operator
policy and ignores `enable`.

## 9. Device config fields worth knowing

| Field | Device | Meaning |
|---|---|---|
| `slaProfile` | RN | Speed plan; must be an existing profile ID from `GET /v1/network/operators/sla-profiles` (custom SLA ceilings below) |
| `dataVlan` | both | S-VLAN for subscriber traffic |
| `subscribers.vlanMode` | RN | `SFU` or `MDU` |
| `subscribers.cvlans` | RN | C-VLAN list, 1–4091 |
| `primaryBn` | RN | Preferred BN serial |
| `connectedBn` | RN | BN it is on right now (read-only) |
| `connected`, `spectrumAssigned`, `orphan` | both | Health flags; also search filters |
| `carriers` | both | Map keyed `"0"`–`"3"`: frequency, bandwidth, status, txPower, pathLoss |
| `classification` | RN | `LoS`, `nLoS`, `NLoS` |
| `customAttributes` | both | `customAttributeName1` (string), `customAttributeName2` (JSON object); the names must first be set at operator level |
| `macTableAlarmThreshold` | RN | 2–129, default 11; needs device software 3.x. The alarm it drives is informational and doesn't affect traffic (KB) |
| `activeBank` / `currentBank` | both | Saved vs booted firmware bank |

Carrier `status` values: UP, DOWN, INITIALIZING, WAITING_FOR_SPECTRUM,
CHANNEL_AVAILABILITY_CHECK, UNKNOWN. For SAS- or AFC-controlled carriers (CBRS, 6 GHz),
`frequency` and `bandwidth` must be null on write.

### Custom SLA ceilings (Custom DL/UL SLA app note)

Peak rates are bounded by the sector's network profile (NP) and carrier mode. A custom
profile above these is accepted but not delivered.

| Carrier mode | Network profile | Max DL (Mbps) | Max UL (Mbps) |
|---|---|---|---|
| 2-carrier | NP6 | 499 | 285 |
| 2-carrier | NP5 | 570 | 214 |
| 2-carrier | NP2 | 570 | 143 |
| 2-carrier | NP1 | 641 | 143 |
| 4-carrier | NP6 | 998 | 570 |

Only NP6 is recommended for 4-carrier mode: the RN's data port is 1 Gbps, so other profiles
cost UL. Overall custom limits: the app note says up to 1000/570 Mbps, the SLA KB article
(2026-02) says DL 10–1000 and UL 10–550. Total profile limit: 20 per the app note, 200 per the Admin Guide v1.15 (2026-08); the spec sets no array limit on the `POST`.

## 10. Webhook delivery and signature verification

Payload shape by `endpointType`:

- `REST`: the raw alert JSON is the HTTP body, signed.
- `SLACK`, `MICROSOFT_TEAMS`, `GOOGLE_CHAT`: `{"text": "<pretty-printed alert JSON>"}`, unsigned.

Signature: `x-tarana-signature = base64(HMAC_SHA256(secret, raw_body_bytes))`. It is
base64, not hex. A value of `INVALID_SIGNATURE` means Tarana failed to sign; reject it.

```python
import base64, hashlib, hmac

def verify(secret: str, raw_body: bytes, header: str) -> bool:
    expected = base64.b64encode(hmac.new(secret.encode(), raw_body, hashlib.sha256).digest()).decode()
    return hmac.compare_digest(expected, header or "")
```

Verify against the bytes as received. Re-serializing parsed JSON changes whitespace and
breaks the match.

Other rules:

- `url` must be `https://` (lowercase scheme). Create and URL/type changes send a real test
  delivery and need a `2xx`.
- Changing `/endpointType` requires replacing `/url` in the same PATCH.
- Custom headers: at most 3, names `[A-Za-z0-9-]+` up to 64 chars, values up to 512.
- `secret` is 8–255 chars, returned only on create and `rotate-secret`. Omit it to have one
  generated. `POST .../rotate-secret` with no body generates a new one.
- `POST /v1/alerts/webhooks/{name}/test` fires a test delivery on demand.
- Alert config `templateName` can't be patched; delete and recreate. Enable/disable through
  `/enable` and `/disable`, not PATCH.

### Network and payloads (Webhooks note, 2025-04; Integration Framework note, 2024-01)

- Deliveries come from Tarana's cloud. Allow `*.taranawireless.com` inbound to the receiver
  (Prod: `webhooks.cloud.taranawireless.com`, Trial: `webhooks.trial.cloud.taranawireless.com`).
  TCS delivers over IPv4 or IPv6, to any HTTPS endpoint.
- The note calls the secret "immutable"; the spec has `rotate-secret`. Trust the spec, and
  confirm rotation works on the first live use.

Every REST payload has the same outer shape; the per-event fields sit in `significantData`,
whose keys are human-readable strings with spaces:

```json
{
  "alertStatus": "RAISED",
  "alertName": "...", "alertId": "<uuid>", "alertDescription": "...",
  "alertCreatedAt": "<date string>",
  "significantData": {
    "Device Hostname": "...", "Device Serial Number": "S111F1202200226",
    "Device Type": "BN|RN", "Device Software": "...",
    "Operator": "...", "Region": "...", "Market": "...", "Site": "...", "Cell": "...", "Sector": "...",
    "Device Uptime": 12345, "Device Boot Reason": "warm boot|cold boot"
  }
}
```

**`alertStatus` is `"RAISED"` on every event, including "Critical Alarm Cleared" and the
"Up" events.** Route on the alert (`alertName` or the template it was created from) and
on `significantData`, never on `alertStatus`.

| Event | Extra `significantData` keys |
|---|---|
| Device connected | `Device First Seen`, `Last Disconnect Reason`, `Device Reported Reason`, `Reboot Reason`, `Device Uptime Since` |
| Device disconnected | `Device First Seen`, `Disconnect Reason`, `Device Reported Reason`, `Device Uptime Since` |
| Critical alarm raised / cleared | `Alarm Name`, `Alarm State` (`Alarm Raised` / `Alarm Cleared`), `Alarm Description`, `Alarm Created At` (epoch **ns**) |
| RN Ethernet port down / up | `Alarm Type` (`connections/connection/system/alarms`), `Alarm Name`, `Alarm Severity` (integer as string), `Alarm Created At` (ns) |
| Radio carrier down / up | `Carrier Disabled` / `Carrier Enabled` (`"0"`/`"1"`), `Lower Frequency [Mhz]`, `Upper Frequency [Mhz]` |
| New device installed (RN) | `Device First Seen` |
| New BN onboarded | Only serial, type, operator |
| Base node unreachable | Listed as an event; no template in the note |

- "Radio carrier down/up" reports the **CBRS SAS grant** (suspended/terminated vs
  authorized), not whether the radio is transmitting. Software 0.990+ passes traffic on any
  carrier with an active grant; 0.989 and older needs grants on both carriers.
- Units are mixed inside one body: `alertCreatedAt` is a date string, `Alarm Created At` is
  epoch nanoseconds. This supports reading the API's alarm `timeCreated` as nanoseconds too.

## 11. Spec defects

Generated clients will trip on these:

- `operationId` `changeParent` is used by both the market and cell change-parent calls.
- `GET /v1/operations/ping/id/{id}`, `/v2/operations/ping/id/{id}`, traceroute and
  speed-test result endpoints are tagged "Device Config & Operations", while their start
  endpoints are tagged "Diagnostics".
- Speed test result fields `downlinkSnr`, `uplinkSnr`, `pathloss`, `frequency0..3`,
  `bandwidth0..3` are typed `object`; expect numbers.
- `regulatoryCountry` allows `PHL` in `NorthboundRegionDetails` but not in `NewRegion`.
- Alarm `status` filter accepts one value; omit it to get both ACK and NACK.
- `/v1/network/operators/devices` says it's deprecated for `/v1/network/radios/search`,
  which is itself deprecated for `/v2/network/radios/search`.
