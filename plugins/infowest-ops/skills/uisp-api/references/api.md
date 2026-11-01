# UISP NMS API reference

Base path `/nms/api/v2.1`, JSON, header `x-auth-token: <App Token>`. The full Swagger is served
by every UISP server at `/nms/api-docs/` (sign in first; `/nms/api-docs/swagger.json` answers 401
without a session). Read from InfoWest Overton on 2026-10-28: spec version 1.5.0, 419 paths.

## Endpoints the CLI uses

| Purpose | Endpoint | Useful query parameters |
|---|---|---|
| Device list | `GET /devices` | `type` (`onu`, `olt`, `airMax`, `airFiber`, `eswitch`, `erouter`, ...), `role` (`station`, `ap`, `gpon`, `router`, `switch`, ...), `siteId`, `withInterfaces`, `authorized` |
| One device | `GET /devices/{id}`, `GET /devices/mac/{mac}` | |
| AP live station table | `GET /devices/airmaxes/{id}/stations` (also `airfibers`, `waves`) | |
| ONUs | `GET /devices/onus`, `GET /devices/onus/{id}` | `parentId` (OLT id) |
| MACs behind an ONU | `GET /devices/onus/{id}/clients` | |
| OLT detail | `GET /devices/olts/{id}` | |
| Device statistics | `GET /devices/{id}/statistics` | `interval` (`hour`, `day`, `week`, `month`), `start`, `period` |
| Sites | `GET /sites`, `GET /sites/{id}`, `GET /sites/search` | `type`; search takes `query` (name, address, MAC or IP), `count`, `page` |
| Outages (last month) | `GET /outages` | `count`, `page`, `deviceId`, `siteId`, `inProgress`, `type` |

`GET /devices/macs` lists every device MAC **except ONUs**.

## Device fields worth knowing

All device types share `identification` (`id`, `name`, `mac`, `serialNumber`, `modelName`,
`type`, `role`, `status`, `site{id,name,type,parent}`), `overview` (`status`, `lastSeen`,
`signal`, `distance`, `frequency`, `channelWidth`, `downlinkCapacity`, `uplinkCapacity`,
`linkScore`, `uptime`, `temperature`), `attributes`, `ipAddress`, `meta` (`alias`, `note`,
`maintenance`) and `location`.

| Device | Fields |
|---|---|
| airMax station | `attributes.apDevice.id` (its AP), `attributes.ssid`, `overview.signal` |
| ONU | `attributes.parentId` (OLT), `attributes.dyingGasp`, `onu.port` (PON port), `onu.receivePower`, `onu.transmitPower`, `onu.rxRate`, `onu.txRate`, `onu.connectionTime`, `onu.wanAddress` |
| OLT | `olt.layer2` (LAG, VLANs), `olt.hasUnsupportedOnu`, `interfaces` |
| Live station row | `rxSignal`, `txSignal`, `rxModulation`, `txModulation`, `rxMcs`, `noiseFloor`, `latency`, `distance`, `downlinkAirTime`, `statistics.linkScore`, `deviceIdentification` |

Site records add `description.address`, `description.contact` (customer PII),
`description.ucrmId` and `ucrm.client` / `ucrm.service` (UISP's own CRM; InfoWest and FFH bill in
Sonar, so expect these empty).

## Behavior observed live

- Overton (2026-10-28): 577 devices, all wireless (510 airMax stations, 56 airMax APs, 6 airFiber
  stations, 5 airFiber APs); 10 sites, all towers.
- Unfiltered `GET /devices/onus` returns HTTP 500 on every server tried: the four InfoWest
  servers (no ONUs) and FFH (2,272 ONUs). `?parentId=<olt>` works, returning `[]` for an OLT
  without ONUs. `GET /devices` lists ONUs but without the `onu` block (power, port).
- The `type` / `role` filters on `GET /devices` silently exclude unauthorized devices
  (`?type=airMax` returned 4,261 of St. George's 4,385 airMax devices), and `authorized=false`
  returns nothing. Fetch `/devices` and filter on `identification.type` / `role` instead.
- `GET /devices/mac/{mac}` returns only `{id, series, type}`; follow it with `/devices/{id}`.
- `GET /outages` returns `{items, pagination, aggregation}`; items carry `startTimestamp`,
  `endTimestamp` (null while in progress), `inProgress`, `type`, `device`, `site`,
  `affectedDevices`, `affectedSubscribersCount`. The CLI reads the row total from
  `pagination.total` (that field name is not yet confirmed live); without it, a page of exactly
  `count` rows counts as possibly truncated.
- airMax stations: `identification.status` and `identification.serialNumber` are empty;
  `overview.status` (`active` / `disconnected`) and `identification.mac` are always filled;
  `overview.signal` is missing on about 1 in 10 (disconnected radios).

## Never call

- `GET /vault/{deviceId}/credentials` returns device usernames and passwords (the CLI refuses
  it).
- Anything other than GET: UISP's write routes reconfigure, reboot or upgrade live radios and
  OLTs.
