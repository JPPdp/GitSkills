# Tarana TCS endpoint cheatsheet

Current endpoints only, grouped by task. `{sn}` is a radio serial number. "Scope" is the
device type the spec says the call applies to (blank = not stated). Writes marked **!**
are in the blast-radius table in `tcs-api.md` § Blast radius.

Deprecated endpoints and their replacements are at the bottom. Full schemas:
`python3 -c 'import json,sys; print(json.dumps(json.load(open("references/openapi.json"))["paths"][sys.argv[1]], indent=2))' '<path>'`.

Contents: Devices · Diagnostics · Operations · Alarms · Software · Hierarchy · Operator ·
SLA profiles · Collectors · Alerts and webhooks · Users and retailers · Deprecated

## Devices

| Method | Path | Use | Scope |
|---|---|---|---|
| GET | `/v3/network/radios/{sn}` | Config, hierarchy, carriers, connected state | BN, RN |
| PATCH | `/v3/network/radios/{sn}` | Change config (merge object; 202, no op ID) | BN, RN |
| GET | `/v3/network/radios/{sn}/state` | What the device reports (VLANs, carriers, location) | BN, RN |
| GET | `/v3/network/radios?serialNumber=…` | Bulk config read (repeat the param) | |
| PATCH | `/v3/network/radios` | Bulk config write | |
| POST | `/v2/network/radios/search` | Inventory search, paged, filters below | BN, RN |
| POST | `/v1/network/radios/mac-search` | Which RN reported a CPE MAC `{"macAddresses":[…]}` | RN |
| GET | `/v2/network/radios/{sn}/services` | remoteAccess / webLocal / webAdminAccess overrides | |
| PATCH | `/v2/network/radios/{sn}/services` | JSON Patch `{override, enable}` | BN, RN |
| GET | `/v1/network/operators/orphans` | Radios not assigned to a sector; `?type=BN\|RN` | |
| GET | `/v1/network/operators/devices` | Deprecated, but the only filter by `primaryBnSerialNumber` | |
| POST | `/v1/network/radios/{sn}/reboot` | Reboot one radio **!** | BN, RN |
| POST | `/v1/network/radios/reboot` | Batch reboot `{"serialNumbers":[…]}` **!** | |
| POST | `/v1/network/radios/{sn}/mute` / `/unmute` | Stop / resume BN transmit **!** | BN |
| POST | `/v1/network/radios/{sn}/reconnect` | BN search / RN reconnect **!** | |
| POST | `/v1/network/radios/{sn}/reset-ethernet-interface` | Bounce RN ethernet | RN |
| POST | `/v1/network/radios/{sn}/clear-mac-table` | Clear RN MAC table | RN |
| POST | `/v1/network/radios/{sn}/push-latest-config` | Re-push stored config | |
| POST | `/v1/network/radios/{sn}/save-config-to-disk` | Persist running config | |
| POST | `/v1/network/radios/{sn}/snapshot` | Generate a diagnostic snapshot (async) | |
| POST | `/v1/network/radios/{sn}/upload-snapshot` | Upload a snapshot file (multipart) | |
| POST | `/v1/network/radios/delete` | Delete disconnected RNs **!** | RN |
| POST | `/v1/network/radios/set-password-pass-through` | Batch set device `admin` password **!** | BN, RN |
| POST | `/v2/network/radios/{sn}/reacquire-spectrum?carriers=0&afc-reacquire=false` | Re-acquire spectrum grant **!** | |
| POST | `/v2/network/radios/{sn}/cbrs-deregister?re-register=true` | CBRS deregister / re-register **!** | |
| POST | `/v1/network/radios/{sn}/start-special-metrics-mode` | "Special telemetry mode"; effect undocumented | |
| POST | `/v1/network/radios/{sn}/stop-special-metrics-mode` | | |
| GET | `/v1/network/radios/{sn}/special-metrics-mode-status` | `timeLeftSeconds` | |

Search body:

```json
{"offset": 0, "count": 100, "filter": {
  "regionName": "…", "marketName": "…", "siteName": "…", "cellName": "…", "sectorName": "…",
  "deviceType": "RN", "isConnected": false, "isSpectrumAssigned": true,
  "range": {"firstSeenTime": {"gte": 1733745619000, "lte": 1736337619000}}}}
```

## Diagnostics

| Method | Path | Use | Scope |
|---|---|---|---|
| POST | `/v1/network/radios/{sn}/speed-test` | Start speed test (no body) | RN |
| GET | `/v1/operations/speed-test/id/{id}?serialNumber=` | Result | RN |
| POST | `/v1/operations/speed-test/id/{id}/stop` | Stop | RN |
| POST | `/v1/network/radios/{sn}/speed-test/set-baseline` | `{"operationId": …}` | RN |
| POST | `/v1/network/radios/{sn}/speed-test/get-baseline` | Read baseline (POST, no body) | RN |
| POST | `/v2/network/radios/{sn}/ping` | `{"destination","count"}` (flood ping) | BN |
| GET | `/v2/operations/ping/id/{id}?serialNumber=` | Result (ms) | BN |
| POST | `/v2/operations/ping/id/{id}/stop` | `{"serialNumber"}` | BN |
| POST | `/v1/network/radios/{sn}/traceroute` | `{"destination"}` | BN |
| GET | `/v1/operations/traceroute/id/{id}?serialNumber=` | Result, per-hop | BN |
| POST | `/v1/operations/traceroute/id/{id}/stop` | `{"serialNumber"}` | BN |
| POST | `/v1/network/radios/{sn}/start-alignment-collection?durationSeconds=30` | Alignment score, 15–180 s | |
| GET | `/v1/operations/alignment/id/{id}?statsOnly=true` | Result: min/avg/max, per-carrier path loss | |

## Operations

| Method | Path | Use |
|---|---|---|
| GET | `/v1/operations/config/id/{id}` | Config op status (mute/unmute, push-latest-config) |
| GET | `/v1/operations/reboot/id/{id}` | Reboot trigger status |
| GET | `/v1/operations/reboot/batch/{batchId}` | Batch reboot status |
| GET | `/v1/operations/upgrade/id/{id}` | Upgrade progress (`downloadProgress`, `upgradeMessage`) |
| GET | `/v1/operations/upgrade/batch/{batchId}` | Batch upgrade status |
| GET | `/v1/operations/snapshot/id/{id}` | Snapshot status and `fileRetrievePath` |
| PUT | `/v1/operations/switch-software-bank` | `{"serialNumber","bank"}` **!** |

## Alarms

| Method | Path | Use |
|---|---|---|
| GET | `/v1/network/radios/{sn}/alarms` | Filters: `status` (ACK/NACK), `severity`, `source` (TCS/RN/BN), `type-id`, `count`, `sortBy`, `order` |
| POST | `/v1/network/radios/{sn}/alarms/acknowledge` | `{"alarms":[{"alarmId","resourceId","note"}]}` |
| POST | `/v1/network/radios/{sn}/alarms/unacknowledge` | Same body |

Severity: WARNING, MINOR, MAJOR, CRITICAL. Each alarm carries `recommendedAction`.

## Software

| Method | Path | Use |
|---|---|---|
| GET | `/v1/network/radios/software-packages` | `?bnCompatible=true&rnCompatible=true&limit=10` |
| POST | `/v1/network/radios/{sn}/upgrade` | `{"packageId","activate","factory"}` **!** |
| POST | `/v1/network/radios/upgrade` | Batch: `{"serialNumbers":[…],"packageId",…}` **!** |

## Hierarchy

Each level supports list (GET, paged), create (POST), get / patch (JSON Patch) / delete on
the named child. Paths nest:

```
/v1/network/regions[/{regionName}]
  /markets[/{marketName}]
    /sites[/{siteName}]
      /cells[/{cellName}]
        /sectors[/{sectorName}]
```

| Extra | Path |
|---|---|
| Move a market / site / cell | `PUT …/{name}/change-parent` with the new parent names. No downtime; performance graph history for what moved is lost. OP Admin only **!** |
| Assign an orphan BN to a sector | `PUT …/sectors/{sectorName}/assign-bn` `{"serialNumber","hostName","muteMode"}` **!** |
| Replace a sector's BN | `POST …/sectors/{sectorName}/change-bn` `{"serialNumber","preserveCurrentBnConfig"}` **!** |

Sector-level settings (carriers, transmit power, target RXSI, DHCP relay, auto-mute,
primary-BN behavior) affect every RN on the sector **!**. Sector auto-mute overrides the
operator setting only with `/autoMuteBnRadioDelayOverrideEnabled` true.

## Operator

| Method | Path | Use |
|---|---|---|
| GET | `/v2/network/operators` | Operator details, SLA profiles, telemetry, DHCP relay defaults |
| PATCH | `/v2/network/operators` | JSON Patch. Includes primary BN (`/primaryBnEnabled`, `/autoReconnectToPrimaryBnEnabled`, `/primaryBnSearchTimeoutSeconds`) and BN auto-mute (`/autoMuteBnRadioDelayEnabled`, `/autoMuteBnRadioDelaySeconds` 300–1800) **!** |
| GET/PATCH | `/v2/network/operators/policies` | Device access: `/rn/remoteAccess`, `/bn/webLocal`, `/…/webAdminAccess` booleans. Not upgrade policy (auto-upgrade is portal-only) |
| GET/POST | `/v1/network/operators/custom-attributes` | Names for the two device custom attributes |

## SLA profiles

| Method | Path | Use |
|---|---|---|
| GET | `/v1/network/operators/sla-profiles?profileType=ALL\|CUSTOM\|PREDEFINED` | List |
| POST | `/v1/network/operators/sla-profiles` | Array of `{"name","dlPeakRateMbps","ulPeakRateMbps"}`. Operator total: 20 (app note) or 200 (Admin Guide v1.15) |
| GET/PATCH/DELETE | `/v1/network/operators/sla-profiles/{slaProfile}` | `usageCount` shows how many RNs use it |

## Collectors

| Method | Path | Use |
|---|---|---|
| GET/POST | `/v1/network/operators/collectors` | `{"name","host","port","intervalSeconds","authMethod","accessKey"}` |
| GET/PUT/DELETE | `/v1/network/operators/collectors/{collectorName}` | |

`intervalSeconds`: 60, 300, 900, 1800, 3600. `authMethod`: 1 = no TLS, 2 = one-way TLS.
Attach with `/telemetryCollectorId` + `/telemetryEnabled` on the operator or a region (region also needs
`/telemetryOverrideEnabled`); sectors only toggle on/off. Collector setup and the metric list are in
`telemetry.md`.

## Alerts and webhooks

| Method | Path | Use |
|---|---|---|
| GET | `/v1/alerts/templates` | Template names |
| GET | `/v1/alerts/templates/{templateName}/notification-attribute` | Fields a template can include |
| GET/POST | `/v1/alerts/configurations` | List / create |
| GET/PATCH/DELETE | `/v1/alerts/configurations/{idOrName}` | |
| POST | `/v1/alerts/configurations/{idOrName}/enable` / `/disable` | |
| GET/POST | `/v1/alerts/webhooks` | List / create (test-delivers on create) |
| GET/PATCH/DELETE | `/v1/alerts/webhooks/{webhookIdOrName}` | |
| POST | `/v1/alerts/webhooks/{webhookIdOrName}/rotate-secret` | Returns the new secret once |
| POST | `/v1/alerts/webhooks/{webhookIdOrName}/test` | Send a test delivery |

## Users and retailers

| Method | Path | Use |
|---|---|---|
| GET/POST | `/v1/users` | TCS portal users |
| GET/PUT/DELETE | `/v1/users/{email}` | |
| POST | `/v1/users/{email}/resend-signup-details` | |
| POST | `/v1/users/{email}/set-password` | Admin sets a portal password |
| GET/POST | `/v1/network/retailers` | Retailer groups |
| GET/PUT/DELETE | `/v1/network/retailers/{retailerName}` | |

## Deprecated

| Deprecated | Use instead |
|---|---|
| `GET/PATCH /v1/network/radios/{sn}`, `/v2/network/radios/{sn}` | `/v3/network/radios/{sn}` |
| `GET/PATCH /v1/network/radios`, `/v2/network/radios` | `/v3/network/radios` |
| `POST /v1/network/radios/search` | `/v2/network/radios/search` |
| `PATCH /v1/network/radios/{sn}/services` | `/v2/network/radios/{sn}/services` |
| `POST /v1/network/radios/{sn}/reacquire-spectrum` | `/v2/.../reacquire-spectrum` or `/v2/.../cbrs-deregister` |
| `POST /v1/network/radios/{sn}/ping`, `/v1/operations/ping/id/{id}[/stop]` | v2 equivalents |
| `GET /v1/network/operators` | `/v2/network/operators` |
| `PATCH /v1/network/operators/policies`, `POST …/policies/delete` | `PATCH /v2/network/operators/policies` |
| `GET /v1/network/operators/devices` | `/v2/network/radios/search` (except BN filtering) |
