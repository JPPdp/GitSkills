---
name: linxup-api
description: >-
  Query Fiber Fast Homes' Linxup GPS fleet tracking read-only through a stdlib Python CLI, or build
  on its REST API: where each truck is now, nearest truck to an address, trips and mileage, stops,
  daily drive/idle/parked time, speeding and harsh-driving alerts, the safety report card, and a
  Sonar job check (did the tech's truck stop at the job, when, how long). Use whenever the user
  mentions Linxup, FFH trucks, vehicles or drivers, fleet GPS, idle time, mileage, or dispatching
  techs by distance, even without "API". NOT for Sonar scheduling itself (sonar-api) or
  InfoWest's trucks (samsara-api).
---

# Linxup API (read-only, Fiber Fast Homes)

Linxup is the GPS tracking on Fiber Fast Homes' service trucks (InfoWest's fleet is on
Samsara: samsara-api). Use the bundled CLI for questions, and read `references/api-guide.md`
before writing an integration of your own. This skill only reads, by design. The token could
also create and reassign Linxup jobs and edit geofences, customers, users and trackers, and it
can change the **push config**, which feeds FFH's Fleetio account (see
`references/ffh-instance.md`). Don't change any of those from here.

## Setup

Auto-loaded from `~/.config/infowest/.env` (exported vars win):

```bash
# Linxup portal > Setup > API / Developers; sent as Bearer
FFH_LINXUP_API_TOKEN=...
# optional, default https://app02.linxup.com (the account's apiHost)
FFH_LINXUP_API_URL=
```

A token is good for 5 years and is revoked in the portal. The portal lists tokens for the whole
account with no user attached **(live, 2026-11-20)**, and any Administrator can see and revoke
them, so give each a name that says who uses it. Linxup's spec still describes results as what is
"visible to the calling user", and whether a token is filtered by its creator's visible groups is
untested. Create it as an Administrator, then check that `linxup.py vehicles` returns every
truck (23 on 2026-11-10). Don't use `POST /token/generate`: it takes a username and password.

## Usage

Run the CLI by its full path under this skill's base directory:

```bash
python3 <skill-dir>/scripts/linxup.py <command> [options]
```

Output is a table of curated columns. `--all-columns` shows every field, `--json` gives raw
JSON, `--csv` gives a spreadsheet export, and row counts go to stderr. `--vehicle` accepts an
IMEI, a device UUID or a name substring. `--group` takes a Linxup group (market) name
substring. Ranges are `--start/--end YYYY-MM-DD` (local days, default today) or `--hours N`,
not both.

```bash
linxup.py vehicles                         # every truck: group, status, last fix + age, lat/lon
linxup.py vehicles --stale-days 7          # trackers with no GPS fix in a week (unplugged/spare)
linxup.py near 30.21,-81.62 --group jacksonville   # closest trucks now, est road miles/minutes
linxup.py trips --start 2026-11-03 --end 2026-11-07 --summary   # trips, miles, trip_min, after-hours miles
linxup.py day --start 2026-11-03 --end 2026-11-07 --group orlando  # first/last move, drive/idle/parked
linxup.py stops --hours 12 --type idling --min-minutes 10   # long idles (fuel)
linxup.py stops --start 2026-11-09 --near 30.21,-81.62 --radius-m 150   # who stopped at a site
linxup.py alerts --start 2026-11-03 --end 2026-11-09 --summary   # counts per truck and alert code
linxup.py alerts --hours 24 --code SPEEDING,HIGH_SPEED,HARSH_BRAKING,RAPID_ACCELERATION
linxup.py safety --days 30 --by vehicle    # score, grade, miles, speeding/harsh events (--by group|user|fleet)
linxup.py track "spare truck" --hours 3    # GPS breadcrumbs
linxup.py job-check --sonar-jobs <scratch-dir>/jobs.json   # Sonar jobs vs where the tech's truck stopped
linxup.py drivers | groups | company | visits | geofence-activity
linxup.py get /tracker/<imei> -q idType=imei   # raw GET; `post` allows read-only POST endpoints only
```

## How the data works (what integrations get wrong)

- **Times are true UTC epoch milliseconds.** The CLI shows each truck in its group's zone:
  Austin and Dallas are Central, Colorado is Mountain, California is Pacific, and everything
  else is Eastern. That mapping is `GROUP_TZ` in the script, so add new markets there.
  `--tz` forces one zone for all rows.
- **History is capped at 48 hours per call.** Trips, stops, alerts, locations and visits
  past 48 hours fail with HTTP 200 and `{"responseType":"Error","data":{"message":"supported
  date range is within 48 hours"}}`. The CLI pulls in 48-hour chunks and de-duplicates. The
  safety report card and geofence activity (with `limit` ≤ 1000) allow 93 days.
- **Errors usually arrive as HTTP 200.** Check `responseType`, not just the status code. The
  GET-with-`start/end` endpoints (safety, visits, geofence activity) use 400/422 with
  `{"errors":{...}}` instead.
- **Vehicles are named after their driver.** A tracker's `firstName` (+ `lastName`) holds
  the tech's name, "Spare Truck", or "Unassigned". `driverName` on trips is always
  null: the name is in `personName` / `appDriverName`. Matching Sonar techs to trucks by name
  covered every tech in a sampled week (one through a last-name + first-initial fallback). Use
  `job-check --map "Sonar Name=vehicle"` when a name matches nothing. Old unplugged units
  sometimes keep a tech's name, and the CLI merges same-named trackers.
- **Trip duration isn't drive time.** A trip runs from ignition on to ignition off, so its
  `durationMinutes` includes idling (on one sampled day, a truck's 687 trip minutes were 269
  driving), and so does `trips --summary`'s `trip_min`. For drive, idle and parked time, use `day`, which is built from `/advancedTrips`
  driving and idling rows. `day` cuts each row at local midnight: time after midnight isn't
  counted, and the row's miles stay on its start day.
- **Authorized hours.** `authorized:false` trips and `unauthorizedMiles` are miles driven
  outside the authorized hours set in the Linxup portal. Treat them as after-hours use, not
  as wrongdoing: take-home trucks rack them up on the commute.
- **Offline trackers keep reporting their last fix.** `status: "Offline - Unplugged"` with a
  fix days or months old is a spare or unplugged unit. `near` skips fixes older than
  `--max-age-hours` (24 by default).

## Dispatch and schedule optimization

These are the questions FFH asks this skill: who should drive where, and how to cut drive
time. Sonar is the source for jobs, techs and availability, and Linxup is where the trucks
actually are and were. Both are reached read-only.

**Who is closest to a job right now.** Take the job's `address { latitude longitude }` from
Sonar (sonar-api, `--instance ffh`), then run `linxup.py near LAT,LON --group <market>`.
`est_road_mi` is the straight-line distance × 1.3 and `est_min` assumes 30 mph. Both are
rough estimates: rank trucks with them, but don't quote them as ETAs. Linxup's own trip data
can't calibrate these numbers, because trip miles come out shorter than the straight line
between a trip's start and end points for about a quarter of trips (2026-11-10, n=409). Also
check who can actually take the job: `job_available_times` in sonar-api
(`references/queries-scheduling.md`) knows availability, job types and time off, which Linxup
doesn't. The nearest truck is a suggestion, not an assignment. This skill never creates or
moves Sonar jobs.

**Did the scheduled jobs happen where and when Sonar says.** Save the jobs board from Sonar
to a scratch directory outside any repo (it holds tech names and customer job locations),
then compare:

```bash
python3 <sonar-skill>/scripts/sonar.py --instance ffh --vars '{"from":"2026-11-03T00:00:00-05:00","to":"2026-11-10T00:00:00-05:00"}' 'query($from: Datetime!, $to: Datetime!) { jobs(search: [{ datetime_fields: [{ attribute: "scheduled_datetime", search_value: $from, operator: GTE },{ attribute: "scheduled_datetime", search_value: $to, operator: LT }] }] paginator: { page: 1, records_per_page: 500 }) { page_info { total_count } entities { id scheduled_datetime length_in_minutes complete job_type { name } users { entities { id name } } address { latitude longitude } job_check_ins { entities { user_id check_in_datetime check_out_datetime } } } } }' > <scratch-dir>/jobs.json
python3 <skill-dir>/scripts/linxup.py job-check --sonar-jobs <scratch-dir>/jobs.json
```

For each job and assigned tech, `job-check` finds that tech's truck and the stops it made
within `--radius-m` (200 by default) of the job address that day. It merges stops less than
20 minutes apart into one visit and picks the visit closest to the scheduled window.
`late_min` is arrival minus `scheduled_datetime`. "Timeframe" job types schedule the start of
an arrival window, so a negative value there is early, not wrong. Compare `arrived` with
Sonar's `checked_in`: a check-in long after arrival means the tech is checking in late.
"No stop" results have three usual causes: the tech drove a different truck, Sonar's
geocode is off (try `--radius-m 1000`), or the stop was too short for Linxup to log one. On
a sampled week, 25 of 35 jobs matched.

**Where time goes.** `day --group <market>` shows each truck's first and last movement,
drive, idle and parked minutes per day. `trips --summary` gives miles (its `trip_min` is
ignition-on time, not drive time). `stops --type idling
--min-minutes 10` finds the long idles. Put these next to the Sonar job count per tech for
the same days: drive minutes per job, and late first moves on days with early jobs, are the
schedule levers. Linxup's `visits` and `geofence-activity` are only as good as the customer
locations and geofences configured in Linxup (FFH has none of the latter). Matching Sonar jobs
covers more.

## Privacy

This is location data about named employees. Answer the manager who asked, and prefer
aggregates (per market, per week) in anything shared. Don't post individual movements to
channels, and don't commit exports. Stop and trip addresses can be customers' homes. Keep the
data inside company tools: don't paste it into outside services (routing or geocoding APIs
included) without approval. `GET /push-config` returns a live bearer token for the Fleetio
feed. The CLI redacts it, and any code of your own that reads it must redact it too.
