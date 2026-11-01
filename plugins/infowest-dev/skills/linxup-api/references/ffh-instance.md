# FFH's Linxup account

Checked 2026-11-10. Re-check the counts before relying on them, and update the date when you
do.

- **Account**: Fiber Fast Homes, LLC, created 2022-12-07, service tier `LINXUP`, apiHost
  `https://app02.linxup.com`. Plug-in (OBD) and wired vehicle trackers only: no asset, mini
  or sensor trackers, no dashcams seen.
- **Fleet**: 23 trackers. 9 are plug-in LTE Cat-M units, 9 are plug-in AT&T LTE OBD units and
  5 are wired. About 14 report daily. The other 9 sit at `Offline - Unplugged`, from weeks to
  over a year old: spares, swapped units and old trucks. Several are named "Unassigned", and
  one old unit still carries a current tech's name.
- **Groups (markets)**: Jacksonville (11 trackers), Orlando (7), and one each in Austin,
  Dallas, Colorado, California and North Carolina. Capitol Region and Savannah exist with no
  trackers. "No Group" holds users only. The CLI's `GROUP_TZ` maps Austin/Dallas → Central,
  Colorado → Mountain, California → Pacific, and the rest → Eastern. Add a row when a
  market opens in a new zone.
- **Naming**: trucks are named after their tech: the full name in `firstName`, or split
  across `firstName`/`lastName`. There's also "Spare Truck" and several "Unassigned". All 9
  techs on the sampled FFH Sonar jobs board matched a truck: 8 by full name, and 1 whose
  Linxup name is a short form of the Sonar name, matched by the CLI's last-name + first-initial
  fallback. Pass `--map` when a name matches nothing.
- **Users**: 11 (6 Administrator, 5 Limited). Only 1 has an `assignedVehicle`, so the truck
  name, not the user, is the reliable link to a tech.
- **Geofences**: `GET /geofences` is empty, yet alerts carry `GEOFENCE_ENTERED`/`EXITED`
  with `fenceName` values matching community names. Those come from Linxup *customer
  locations* (50 customers, `/customers`), which also drive `/customers/visits`.
- **Push config feeds Fleetio**: every push URL points at `secure.fleetio.com`, so Linxup
  streams positions, trips, stops, alerts and device status into FFH's Fleetio (fleet
  maintenance). Overwriting `/push-config` would silently cut that feed. Leave it alone.
- **Volume**: about 4,300 GPS points, 60–70 trips, ~140 stops and ~440 alerts per 24 hours
  fleet-wide. Speeding alerts dominate. Every fleet-wide 48-hour call returned in under 3 s.
- **Safety report card**: over 30 days the fleet scored in the D range. Jacksonville scored
  lowest of the markets, and Austin and Colorado highest (A).
- **Sonar side** (FFH tenant, sonar-api `--instance ffh`): every job on the sampled board
  had an address with lat/lon and an assigned tech, and most had check-ins, so
  `job-check` has what it needs. Job types are mostly "… - Timeframe", where
  `scheduled_datetime` is the start of the arrival window.
