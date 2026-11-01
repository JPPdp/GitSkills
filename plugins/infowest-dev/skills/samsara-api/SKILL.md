---
name: samsara-api
description: >-
  Query InfoWest's Samsara fleet telematics read-only through a stdlib Python CLI, or build on
  its REST API: where each vehicle is now, nearest vehicle to a point, trips and miles, idling
  and fuel burned, safety events (harsh braking, speeding), GPS breadcrumbs, drivers, tags,
  addresses/geofences and dispatch routes. Use whenever the user mentions Samsara, InfoWest
  trucks or fleet GPS, vehicle location, idle time, mileage or driver safety, even without "API".
  NOT for Fiber Fast Homes trucks (linxup-api) or busybusy crew time (busybusy-api).
---

# Samsara API (read-only, InfoWest)

Samsara is the telematics on InfoWest's fleet (org **11005944**; legacy v1 group ID **132380**).
Use the bundled CLI for questions. It sends **GET requests only**, so it can't change anything
in Samsara.

## Setup

Auto-loaded from `~/.config/infowest/.env` (exported vars win):

```bash
# Dashboard > Settings > API Tokens; sent as Bearer
SAMSARA_API_KEY=
# optional, default https://api.samsara.com
SAMSARA_API_URL=
# optional, default 11005944 (`me` warns on a mismatch)
SAMSARA_ORG_ID=
```

Create the token with read scopes only: Read Vehicles, Read Vehicle Statistics, Read Vehicle Trips,
Read Drivers, Read Tags, Read Addresses, Read Idling, Read Safety Events & Scores, and Read Routes.
A missing scope gives HTTP 403 on that command only. The token is shown once. **Regenerating it
invalidates the old one**, which then gets 401 "invalid token". Run `samsara.py me` first: it
confirms the token works and belongs to org 11005944.

## Usage

```bash
python3 <skill-dir>/scripts/samsara.py <command> [options]
```

Output is a table. `--json` gives raw JSON, `--csv` a spreadsheet export, and `--all-columns`
every field. Row counts go to stderr. `--vehicle` takes a name substring, id or VIN
(comma-separated for several), and `--tag` takes a tag name substring or id. Ranges are
`--start/--end YYYY-MM-DD` (local days, inclusive; `--start` alone is one day, neither is today)
or `--hours N`, not both. Times are shown in America/Denver unless you pass `--tz` (without a tz
database, e.g. Windows without `pip install tzdata`, the CLI warns and uses UTC).

Vehicle names start with the fleet number (`#16 2014 Nissan Frontier`), so `--vehicle "#16"`
is the usual handle. A whole-token match wins (`#16` doesn't pick up `#160`); only when nothing
matches that way does it fall back to a substring. The table shows which vehicles matched. Tags are market plus department (`STG Infrastructure`,
`CDC Field Ops`, `RCH Office`, `OVR Office`, plus `Procom`). Run `samsara.py tags` for the
current list.

```bash
samsara.py me                                  # token check: org id + name
samsara.py vehicles --tag "stg infra"          # vehicle list with tags, VIN, assigned driver
samsara.py where                               # every vehicle now: engine, fix age, mph, location
samsara.py where --stale-hours 24              # gateways with no GPS fix in a day (unplugged/spare)
samsara.py near 37.0965,-113.5684 --limit 5    # closest vehicles, est road miles/minutes (fixes >24h old rank last)
samsara.py trips --start 2026-12-01 --end 2026-12-05 --summary   # trips, miles, drive min, gallons
samsara.py idling --hours 24 --min-minutes 10 --summary          # long idles + gallons burned
samsara.py safety --start 2026-12-01 --end 2026-12-07 --summary  # events per vehicle/behavior
samsara.py track "#16" --hours 3               # GPS breadcrumbs (--moving drops stopped points)
samsara.py drivers                             # active drivers (--deactivated for former)
samsara.py tags
samsara.py addresses --search shop
samsara.py routes --start 2026-12-08
samsara.py get /fleet/vehicles/stats -q types=gps,fuelPercents   # raw GET; --all-pages follows cursors
```

## How the data works (what integrations get wrong)

- **Trips use legacy `/v1/fleet/trips`** (one vehicle per call, `startMs`/`endMs`, 90-day
  window). That endpoint returns `distanceMeters`, `fuelConsumedMl`, `driverId` and start/end
  addresses. The newer `/trips/stream` returned **no `finalDistanceMeters`** on InfoWest's org
  (checked live 2026-12-07), so it can't give mileage. Ongoing trips have `endMs` = 2^63-1.
- **Idling is `/idling/events`** (limit at most 200, data from 2024-01-01). Its `asset.id`
  is a JSON number, while every other endpoint returns ids as strings, so cast before matching.
- **Safety uses legacy `/fleet/safety-events`**, which filters by time range, vehicle and tag.
  The newer `/safety-events` only fetches events by ID, so it can't search a date range.
- **Pagination:** `after` plus `pagination.endCursor`, repeated while `hasNextPage` is true.
  Pages can be short or empty while `hasNextPage` is still true. `limit` is at most 512.
- **Rate limits:** 150 req/s per token and 200 req/s per org, with tighter per-endpoint limits
  (drivers, tags, addresses, trips, idling and routes allow 5 req/s). A 429 carries
  `Retry-After` in fractional seconds, and the CLI waits and retries.
- **Vehicle stats** (`/fleet/vehicles/stats`, `/stats/history`) accept at most 3 `types` per
  call (per the docs; not yet tested live). The snapshot returns objects, and history returns
  arrays per type.
- **`/fleet/vehicles` has no name, id or VIN filter.** The CLI lists all vehicles and matches
  locally.
- **Versioning is per token.** An `X-Samsara-Version: YYYY-MM-DD` header overrides it. The CLI
  doesn't send one.
- **Hosts:** US `api.samsara.com`, EU `api.eu.samsara.com`, CA `api.ca.samsara.com`.

## Verified

Run live against org 11005944 on 2026-12-07. These worked: `me`, `vehicles` (79), `tags` (15),
`where` (77 with GPS; `gps.time` and `reverseGeo.formattedLocation` confirmed), `--stale-hours`,
`near`, `drivers` (76), `addresses` (1), `trips` (v1, miles and fuel), `idling`, `safety`, and
`track`. `routes` returned HTTP 200 with 0 rows for 2026-11-01..12-07. The token can read routes,
but InfoWest isn't using Samsara dispatch routes. Pagination, 429 retry and errors were also checked
against a local mock.
