# Linxup API guide

Source: Linxup's published Swagger 2.0 spec, "API Integration" v2.13
(`https://app02.linxup.com/ibis/apidocs/api.yaml`, rendered at `/ibis/apidocs/`). Facts marked
**(live)** were checked against FFH's account on 2026-11-10. Where the spec and the API
disagree, the live behavior wins and is noted.

## Connection

- Base: `https://<apiHost>/ibis/rest/api/v2`. FFH's `apiHost` (from `GET /company`) is
  `https://app02.linxup.com`. The spec's description shows the host as a placeholder
  (`X_API_HOST_X`), so read it from `/company` rather than assuming it.
- Auth: header `Authorization: Bearer <token>`, where the `Bearer ` prefix is required. Tokens
  come from the portal (Setup > API / Developers), last 5 years, and are revoked in the portal.
  `POST /token/generate` with `{username, password}` also mints one; don't build on it.
- Scope: the portal lists tokens for the whole account with no user attached **(live,
  2026-11-20)**. The spec still says results are those "visible to the calling user", and Limited
  users have `visibleGroups`, so whether a token is filtered by its creator's groups is untested.
  Create tokens as an Administrator and check the tracker count against
  `references/ffh-instance.md`.
- Rate limits: none documented, and no rate-limit headers were seen **(live)**. The CLI retries
  429/502/503/504 with backoff anyway.
- JSON in and out. Date-range queries are **POST** with a body, even though they only read.

## Envelope and errors (live)

- `/locations`, `/trips`, `/stops`, `/advancedTrips`, `/alerts`, `/usagehours` and `/company`
  wrap results: `{"responseType": "Success", "data": {"trips": [...]}}` (the key is named after
  the endpoint: `locations`, `trips`, `stops`, `advancedTrips`, `alerts`, `usagehours`).
- Their errors are **HTTP 200** with `{"responseType":"Error","data":{"message": "..."}}`.
  Seen: `supported date range is within 48 hours`, `missing to date`, `invalid from date`,
  `invalid imei`.
- `/tracker`, `/groups`, `/users`, `/customers`, `/geofences`, `/customers/visits`,
  `/geofences/activity` and `/safety-report-card` return bare arrays or objects. Their errors are
  real HTTP codes: 400 `Required parameter 'start' is missing.`, and 422
  `{"errors":{"general":"Max date range of 93 days was exceeded."}}`.

## Date windows

All times are epoch **milliseconds**, UTC.

| Endpoint family | Request | Max range |
|---|---|---|
| `/locations/all`, `/locations/{imei}`, `/locations/uuid/{uuid}`, `/stops`, `/trips`, `/advancedTrips`, `/alerts`, `/usagehours` (+ `/{searchBy}/{value}`) | POST `{"fromDate": ms, "toDate": ms}` | 48 h |
| `/customers/visits` | GET `?start=&end=` (or POST `{startDate,endDate,trackerId,driverId,customerId}`) | 48 h |
| `/geofences/activity` | GET `?start=&end=&offset=&limit=` | 48 h, or 93 days with `limit` ≤ 1000 (page by `offset`) |
| `/safety-report-card` | GET `?start=&end=` (fleet) or POST `{start,end,fleetIds,trackerIds,userIds}` | 93 days |

`{searchBy}` is `IMEI`, `UUID` or `SERIAL_NUMBER`. Per-device routes exist, but with ~23 trucks
the fleet-wide call plus a client-side filter is one request instead of 23.

## Endpoints (all)

Read: `GET /company`, `GET /locations` (current fix per device; the POST form is legacy),
`POST /locations/...`, `/stops...`, `/trips...`, `/advancedTrips...`, `/alerts...`,
`/usagehours...`, `GET /tracker`, `GET /tracker/{id}?idType=imei|deviceUUID`, `GET /groups`,
`GET /groups/{id}`, `GET /users`, `GET /users/{userId}`, `GET /customers`,
`GET /customers/{customerId}`, `GET|POST /customers/visits`, `GET /customers/uploads...`,
`GET /geofences`, `GET /geofences/{geofenceUUID}`, `GET /geofences/notifications/{uuid}`,
`GET|POST /geofences/activity`, `GET|POST /safety-report-card`, `GET /push-config`,
`GET /media/{mediaId}` (dashcam clip URLs), `POST /job/get/{uuid}`.

Write (**out of scope for this skill**): `POST /job/create|update|reassign|cancel|complete`,
`POST|PUT|DELETE /geofences...` (incl. bulk and notifications), `PUT /tracker/{id}`,
`POST /users`, `PUT /users/{userId}`, `PUT|POST|DELETE /customers...` (incl. uploads and
finalize), `POST /push-config`. The CLI's `post` command refuses any path that isn't on its
read list, matched in full: the read POSTs above with an optional `/{searchBy}/{value}` (or, for
locations, `/all`, `/{imei}`, `/uuid/{uuid}`), `/job/get/{uuid}`, `/customers/visits`,
`/geofences/activity` and `/safety-report-card`. Every command refuses a path with `#`, `..` or an
encoded `.`/`/` (`%2e`, `%2f`).

## Records and field notes

**TrackerInfo** (`/tracker`): `imei`, `deviceUUID`, `driverId`, `firstName`, `lastName`,
`groupId`, `make`, `model`, `year`, `vin`, `licensePlate`, `deviceTypeDescription`,
`customerUUID`, `eldVehicleId`.
- `driverId` here is the **tracker's** internal ID. It's the value `safety-report-card`
  `trackerIds` wants **(live)**. Passing the IMEI returns zeros.
- `firstName` is the vehicle's display name: the tech's full name, "Spare Truck" or
  "Unassigned" **(live)**.

**CurrentLocation** (`GET /locations` → `data.locations`): tracker fields plus `date` (fix
time), `latitude`, `longitude`, `speed` (mph), `heading` (N, NE, ...), `direction` (degrees),
`status` (`Moving`, `Stopped`, `Idling`, `Offline - Unplugged`), `speeding`, `fuelLevel`,
`battery`, `trueOdo`, `virtualOdo`, `engineHours`, `personName`, `appDriverName`,
`sensorData` (°F, %RH).

**Location** (history): `imei`, `deviceUUID`, `date`, `latitude`, `longitude`, `speed`,
`heading`, `speeding`, `estSpeedLimit`, `behaviorCd`, odometers. About 4,300 points per
24 hours across the fleet **(live)**.

**Trip**: `tripUUID`, `imei`, `deviceUUID`, `startDateTime`, `endDateTime`, `durationMinutes`,
`distanceMiles` (rounded), `distanceMilesDetailed` (3 dp), `startAddress`/`endAddress`, start
and end lat/lon, `authorized`, `authorizedMiles(Detailed)`, `unauthorizedMiles(Detailed)`,
`personName`, `appDriverName`, `driverName`.
- `driverName` is always null on FFH **(live)**. A trip still in progress has no end
  (`endDateTime` null).
- Duration runs from ignition on to ignition off, so it includes idling.
- Start and end coordinates don't reliably bound the distance: for about 25% of trips the
  distance is *less* than the straight line between them **(live, n=409)**. Don't derive a
  road factor from them.

**Stop**: `deviceNbr` (= IMEI), `imei`, `deviceUUID`, `beginDate`, `endDate`, `duration`
(whole minutes, truncated), `stopType` (`Engine Off` or `Idling`), `latitude`, `longitude`,
`street`, `city`, `stateCode`, `postalCode`, `geofenceName`, `geofenceUUID`. A stop can span
days (a truck parked over a weekend).

**AdvancedTrip** (`/advancedTrips`): one row per event. `rowType` is `driving`, `idling`,
`stop` or `ignitionOff`, and `rowLabel` is a unique row ID. Each row has `eventDescription`
("Driving(6m)"), `startDateTime`, `endDateTime`, `distanceMilesDetailed`, and `travelTime`,
`idleTime` and `stopTime`.
- The spec says `travelTime`, `idleTime` and `stopTime` are "friendly format" strings. They are
  integer minutes **(live)**.
- `stopTime` is 0 even on `stop` rows. Compute stop time from end minus start.
- `stop` rows have no end coordinates.

**Alert**: `alertUUID`, `alertCode`, `alertDesc`, `alertShortDesc`, `alertDateTime`,
`formattedAlertDateTime`, `deviceNumber`, `deviceUUID`, `fenceName`, `geofenceUUID`, vehicle
fields, `mediaId`. Codes seen in a week **(live)**: `SPEEDING`, `HIGH_SPEED`,
`GEOFENCE_ENTERED`/`GEOFENCE_EXITED`, `IDLE_START`/`IDLE_END`, `FIRST_IGNITION_OF_DAY`,
`UNAUTHORIZED_USE`, `RAPID_ACCELERATION`, `HARSH_BRAKING`, `NO_SIGNAL_MODEM` (daily on
unplugged units), `POWER_ON`, `POWER_OFF`.

**SafetyReportCard**: `score`, `grade`, `milesDriven`, `authorizedMilesDriven` and
`unauthorizedMilesDriven`, `driveTime`/`idleTime`/`stopTime` (minutes) with `formatted*`
twins, a `*EventCount` and `*Score` per behavior (speeding minor/major/posted/high/geofence,
harsh acceleration and braking, phone use, tailgating, seatbelt), `topSpeed`,
`greatestSpeedOverLimit`, `fleetName`.
- An ID the API doesn't recognize in `trackerIds`/`userIds` is **ignored silently**, and you
  get fleet-wide totals back **(live)**. So check that `milesDriven` differs from the fleet
  figure; the CLI's `safety --by user` drops cards that match it.
- `driverCount` is always 0 **(live)**.

**UserInfo** (`/users`): `userId`, `driverId`, `userName`, `email`, `userType`
(`Administrator`/`Limited`), `assignedGroup`, `visibleGroups`, and `assignedVehicle` (an IMEI,
**only present when one is assigned**).

**Group**: `groupId`, `groupName`, `groupDesc`, `trackers` (tracker IDs), `drivers`.

**CustomerVisit**: `customerVisitId`, `customerId`, `customerLocationId`, `customerName`,
`address`, `trackerName`, `startDate`, `endDate`, `visitDuration` (minutes, float). Rows can
repeat **(live)**.

**Company**: `companyName`, `apiHost`, `serviceTier`, `createdDate`, `has*Trackers` flags.

**PushConfig**: per-event webhook URLs (`positionUrl`, `tripsUrl`, `stopUrl`, `alertsUrl`,
`deviceStatusUrl`, `geofenceChangeUrl`, `usageHoursUrl`, `mediaUrl`) and the `bearerToken` that
Linxup sends to them. It's one config per account: overwriting it breaks whatever consumes it.

## Minimal request

```
POST https://app02.linxup.com/ibis/rest/api/v2/trips
Authorization: Bearer <token>
Content-Type: application/json

{"fromDate": 1794200400000, "toDate": 1794373200000}
```

Check `responseType` before reading `data.trips`. For a longer range, split it into ≤ 48 h
windows and de-duplicate on `tripUUID` (stops: `imei`+`beginDate`; alerts: `alertUUID`;
advancedTrips: `rowLabel`). Reuse `_load_infowest_env()` from the CLI verbatim so the token
comes from the shared env file.
