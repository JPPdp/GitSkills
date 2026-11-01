# busybusy REST API guide

busybusy has no public developer docs. Everything here was verified on 2026-10-09, and each fact
is tagged with how:

- **[prod]** InfoWest's production n8n workflow relies on it daily (`ldkfjGS8ls5g6sTH`).
- **[observed]** Seen in real API responses captured in that workflow's executions (field names
  and types only; values were not copied).
- **[probe]** Unauthenticated requests to the live API (status codes, CORS headers).
- **[live]** Seen working with an API key on 2026-10-09 (`busybusy.py` read commands; field
  names only were recorded).
- **[vendor]** Stated in writing by busybusy support (2026-10-12), in answer to InfoWest's API
  questions. Not yet exercised by InfoWest unless also tagged [live]. A dated tag such as
  `[vendor, 2026-10-13]` marks a later answer from support.
- **[vendor guide]** busybusy's client-facing "Advanced API 2.0 Endpoint & Capability Guide"
  (PDF, API version 3.2, last updated 2026-07-29). A general guide, not InfoWest-specific;
  where it disagrees with live behavior the conflict is noted.
- **[admin, date]** Confirmed by InfoWest's busybusy admin on that date (account-level facts
  the API can't show, such as how limits are applied to the org).
- **[inferred]** Consistent with the above but not yet seen working. Verify before relying on it,
  and upgrade the tag here when you do.

busybusy shared an OpenAPI spec (v3.2) and a Postman collection privately in October 2026, and
an endpoint guide (PDF) dated 2026-07-29. They are wrong in places (timestamps, see time-entry
below; `project_number` on GET; the guide's default page size and 30-day deletion window), so
reconcile them against this file rather than replacing it: the tags record what InfoWest has
actually seen.

Contents: Base URL, version, auth · Response envelope (paging, deletions) · Query syntax ·
Resources (member, time-entry, time-entry-break, project, member-location, other routes;
budgets, time off and catalogs) · Payroll export · Only through busybusy's Zapier app ·
Writing a sync

## Base URL, version, auth

- Base: `https://api.busybusy.io`, one path segment per resource (`/member`, `/time-entry`). [prod]
- Every request sends `_version=3.2` as a query parameter. [prod] Other versions are untested.
  Without `_version` the API answers 404 with the JSON string `"404 Not Found"`, even with a
  key. [probe]
- Auth: the API key in an `api-key: <key>` request header. [live] Production uses n8n's
  generic Header Auth credential with that header name. [prod] `key-authorization`, although
  the CORS preflight lists it [probe], answers 401 `{"success": false, "code": [],
  "supported": 200}`; so does a missing or wrong key.
- Methods: CORS advertises `DELETE, OPTIONS, PATCH, PUT` [probe], plus GET, which the
  integration uses [prod]. Writes exist; this skill doesn't use them.
- Keys come from busybusy > Settings > API Keys ("Integration Keys"), which creates them with
  `POST api-key` and disables them with `PATCH api-key` (`disabled_on`). [webapp: read from
  busybusy's own web app bundle] `key-authorization` is the web app's *session* header, its
  value decoded from the login token; `Authorization: <key>` and `Bearer <key>` also 401. [live]
- GraphQL: `https://graphql.busybusy.io/` is the web app's main API [webapp] and answers 401
  to a POST with an Integration Key in any header form [live]. The REST API covers the rest.
- There are no read-only keys, and a key can't be scoped to hide wage and cost fields. Both are
  open feature requests. [vendor] So any key can write and can read pay rates: keep the
  integration's own code read-only and limit who can create keys.

## Response envelope

```json
{"success": true, "code": [], "total_rows": 2891, "returned_rows": 1000,
 "next": "https://api.busybusy.io/time-entry?...", "supported": 200, "data": [ ... ]}
```

- `data` is the record array; `total_rows` counts across all pages. [observed]
- `next` is an absolute URL to the next page and is absent on the last page. Follow it verbatim
  until it's missing; don't rebuild the query yourself. [prod] The key goes with every request,
  so only follow a `next` on the API's own host; the CLI errors on any other.
- `page_size` up to 1000 works. [prod] `page=N` (from 1) also works, and `next` is simply the
  same query with `page` incremented; the guide's alternative stop rule is an empty or short
  page. [live, 2026-10-22] The guide gives a default page size of 25, but `member` without
  `page_size` returned all 52 rows in one page [live, 2026-10-22], so always pass `page_size`
  rather than relying on either default.
- Errors: a missing or bad key returns HTTP 401 with
  `{"success": false, "code": [], "supported": 200}`. [probe] Treat any `success: false` as an
  error even on a 200, and log `code`. [inferred]
- An unknown resource returns 404 with an HTML "Not Found" body, not JSON. [probe]
- Rate limits: documented as 5 requests per second and 1,500 per 5 minutes [vendor]. The
  1,500 is **org-wide**, not per key [admin, 2026-11-12], so the production n8n sync, the
  iw-mcp Gateway (which caps itself at 1,000 per 5 minutes) and any CLI run share
  it: avoid large loops, especially `--locations`, which costs one request per location. Whether
  it covers the payroll export host is unconfirmed. None hit yet. The CLI retries 429 and 503
  with `Retry-After` as a precaution.
- Soft-deleted records (`deleted_on` set) stay visible for 30 days, so the guide says to sync
  at least weekly and daily if possible. [vendor guide] The window isn't enforced as written
  today: on 2026-10-22 a time entry deleted 72 days earlier still came back. [live] Plan on
  the 30 days anyway, since a deletion you never pulled is invisible once it ages out.

## Query syntax

| Want | Parameter | Tag |
|---|---|---|
| field is null | `deleted_on=_-NULL-_` | [prod] |
| field equals | `field=value`; `archived_on=_-NULL-_` filters members and projects | [live] |
| greater-or-equal / less-than | `_gte[updated_on]=<epoch>`, `_lt[updated_on]=<epoch>` | [prod] |
| same on other numeric fields | `_gte[start_time]=<epoch>`, `_lt[start_time]=<epoch>` | [live] |
| field equals an id | `member_id=<uuid>`, `id=<uuid>` | [live] |
| sort | `_asc[]=updated_on`, `_desc[]=updated_on` | [live] |
| page size | `page_size=1000` | [prod] |

`start_time` is already org-local (see time-entry below), so a local day's bounds are its
local midnights read as UTC epochs, with no offset applied. On 2026-10-09 a one-day `start_time` window returned 85 of 2,908
entries, and every row of a `member_id=` query matched. [live]

## Resources

Routes confirmed to exist (401 unauthenticated rather than 404) [probe]:
`member`, `time-entry`, `time-entry-break`, `project`, `cost-code`, `equipment`, `position`,
`organization`, `member-group`, `project-group`, `member-location`.
Also answering with the key: `project-cost-code-quantity`, `project-cost-code-link`,
`cost-code-group`. [live, 2026-10-22] On that date an unauthenticated GET returned 404 even
for `member`, so probe with the key now. `project-info` answers with the key too. [live,
2026-11-16]

Routes that 404: `location`, `member-gps`, `gps-location`, `time-entry-location`,
`location-history`; with the key, `progress`, `cost-code-progress`, `time-entry-progress`,
`project-cost-code-budget`.

### member [observed]

`id` (uuid), `organization_id`, `first_name`, `last_name`, `email`, `username`,
`member_number` (string, nullable), `position_id`, `member_group_id`, `phone`, `pin_code`,
`time_location_required` (string), `distant_location_flagging_disabled` (bool),
`is_sub_contractor`, `verified_email`, `certified_email`, `pending_email`, `last_access`
(epoch), `archived_on`, `deleted_on`, `created_on`, `updated_on`, `submitted_on`, `updated_by`,
`custom_field1`–`custom_field5`, `gusto_employee_id`, `gusto_contractor_id`, image and signature
URL fields, `member_settings`.

`email` can be null for members who sign in by username, so fall back to `username` the way
the production sync does.

For anyone writing members (this skill doesn't): a member needs an existing `position`, so
sync positions first; usernames and emails must be unique across all of busybusy, not just
InfoWest's org; and passwords are sent as a SHA-256 hash, never plaintext. [vendor guide]

### time-entry [observed]

`id`, `member_id`, `project_id`, `cost_code_id`, `equipment_id`, `start_time`, `end_time`
(org-local wall clock as epoch seconds; `end_time` null while open), `offset` (the
org's UTC offset at that time, in seconds),
`daylight_saving_time`, `meta_offset`, `meta_daylight_saving_time`, `start_device_time`,
`end_device_time`, `start_time_trusted`, `end_time_trusted`, `start_location_id`,
`end_location_id` (nullable), `description`, `action_type`, `created_on`, `updated_on`,
`submitted_on`, `deleted_on`.

- Local wall clock = `start_time` read as UTC; true UTC = `start_time - offset`. [live]
  Verified 2026-10-09: a clock-in's `member-location.time_gmt` (which matches the server's
  `created_on`) equals the entry's `start_time - offset` within seconds, and start times read
  as UTC peak at 06:00-07:00. Adding `offset` shifts them a second time; the production sync
  did that until this was found.
- busybusy confirms the times are org-local and that its spec, which calls them UTC, is wrong
  here; whether this is intended and permanent is with their product team. They give true UTC
  as `start_time - meta_offset`. [vendor] On 2026-10-12 `offset` and `meta_offset` were both
  -21600 on 25 sampled entries and both matched `time_gmt`, so the two can't be told apart in
  one season. Recheck across a daylight-saving change (or a device in another timezone) before
  relying on either. [live]
- `*_device_time` is the phone's own clock and `*_trusted` looks like a server-trust marker.
  Use them for spotting device clock tampering, not for payroll. [inferred] Meanings of
  `*_trusted` and `meta_offset` are pending with busybusy.
- `action_type` records how the entry was made. The vendor spec's code list (10 GPS, 20 manual,
  30 kiosk, 40 import, 50 web) doesn't match what busybusy's own testing returns, so don't map
  codes from it [vendor]. Values seen on entries over two weeks: 11, 20, 21, 25, 40, 50, 60;
  on breaks: 20, 21, 50. [live, 2026-10-09]
- There is no created-by field, so the REST API can't show that a supervisor clocked someone
  in. [vendor] The payroll export's `CreatedBy` (a display name) is the only signal today.
- An entry carries at most one piece of equipment (`equipment_id`), and so does each export
  row. [vendor guide]

### time-entry-break [observed]

`id`, `time_entry_id`, `start_time`, `end_time`, `paid_break` (bool), `start_meta_offset`,
`end_meta_offset`, `start_time_dst`, `end_time_dst`, `start_device_time`, `end_device_time`,
`start_time_trusted`, `end_time_trusted`, `start_location_id`, `end_location_id`,
`action_type`, `created_on`, `updated_on`, `submitted_on`, `deleted_on`.

Only `paid_break === false` with an `end_time` and no `deleted_on` is deducted from worked
time. [prod] Clamp each break to its entry before subtracting.

Automatic breaks (busybusy > Break Mode > Automatic (Interval)) are always 30 minutes; only
the hours worked before each one is set, for up to two per shift. A shorter automatic break
isn't supported. Breaks added by an automation (busybusy's Zapier "Create Break Entry") land
here with `paid_break: false`, the same as manual ones. [vendor] Whether the REST API
accepts `POST time-entry-break` with an Integration Key, and with which fields, is unconfirmed
and is with busybusy's product team. [vendor, 2026-10-13] The endpoint guide lists time entries
and breaks as read-only (no create, update or remove), so expect the answer to be no.
[vendor guide] A position's `break_settings` is where automatic breaks show up; null means
none.

### project [live]

`id`, `organization_id`, `title`, `parent_project_id`, `root_project_id`, `depth`,
`project_group_id`, `all_access`, `time_loggable`, `task_loggable`, `custom_field1`..`5`,
`archived_on`, `created_on`, `updated_on`, `submitted_on`, `updated_by`. GET returns no number
field. busybusy does have an optional `project_number` that can be set on create or update,
but GET doesn't return it (a request to add it is open); the payroll export's `ProjectNumber`
column and the Zapier time-entry searches do. [vendor] So to get a project's number, read it
from the export or from `project-info` (below), not from `project`. Support also said InfoWest's projects leave it empty; that
was wrong, the export carries it on nearly every row (see `infowest-instance.md`). [live,
2026-10-15] For orgs that really don't use the field, busybusy suggests putting the number in
the title as `12345 - Project Name`. [vendor]

The endpoint guide describes two levels: a top-level project and its subprojects. [vendor
guide] InfoWest's projects are two levels deep: on 2026-10-22 every project had `depth` 1 (537)
or 2 (273). [live] Deeper nesting exists elsewhere, though: the payroll export carries up to six
sub-project levels (see "Payroll export"), and the project import and export CSVs go to seven
(`Project Name Lvl 2..7`, see the busybusy-projects skill), so don't hard-code two. Archiving a
parent doesn't archive its children [vendor guide], so `archived_on=null` can return
subprojects of an archived project; check the parent too. Keep `project_number` and `member_number` to
`[A-Za-z0-9_-]`: busybusy accepts other characters, but QuickBooks and Sage can reject them
downstream. [vendor guide]

### project-info [live]

One row per project, joined on `project_id` (833 rows for 833 projects on 2026-11-16, archived
included; a later check found one archived project with no row, so every active project has
one but don't assume it for archived ones): `id`, `project_id`, `number`, `customer`, `phone`, `address1`, `address2`, `city`,
`county`, `state`, `postal_code`, `country`, `latitude`, `longitude`, `location_radius`
(meters), `require_time_entry_gps`, `track_gps`, `distant_location_flagging_disabled`,
`reminder`, `additional_info`, `created_on`, `updated_on`, `submitted_on`, `deleted_on`.

- **This is the project's site and geofence**: the point and radius busybusy flags punches
  against. Compare a clock-in from `member-location` to it for a job-site check. Only the
  flags busybusy raises are Zapier-only (see "Only through busybusy's Zapier app").
- **Coordinates are often missing.** On 2026-11-16, 436 of 665 active projects had
  `latitude`/`longitude` (283 of 459 top-level, 153 of 206 subprojects). When a project has
  none, fall back to its top-level parent's (`project.root_project_id`); of the 78 projects with time
  in the previous 14 days, 15 had their own coordinates and 20 had them with that fallback.
  [live]
- **`location_radius` is not a reliable fence.** Across all 833 rows it was 4000 m on 198 (it
  looks like a default), 100 m on 45, 0 on 41 and null on 195; every project with
  coordinates had a radius. Pick your own tolerance (plus the fix's `horizontal_accuracy`)
  rather than trusting a 4 km radius. [live]
- `number` is the Project # (set on 662 of 665 active projects on 2026-11-16). Writing it
  through the API is untested here; renumber through busybusy's project re-import (the
  `busybusy-projects` skill). On active projects `track_gps` was true on all,
  `require_time_entry_gps` was null on all, and `distant_location_flagging_disabled` was true
  on 84. [live]

### member-location [live]

GPS points: `id`, `member_id`, `latitude`, `longitude`, `altitude`, `horizontal_accuracy`,
`vertical_accuracy`, `time_gmt`, `time_local`, `time_zone_offset`, `time_dst`, `created_on`,
`updated_on`, `submitted_on`, `deleted_on`. [live, 2026-10-09; rechecked 2026-11-16: 11 of 16
entries on 2026-11-13 resolved to a start location and 9 to an end location, 3-53 m accuracy]

- `time-entry.start_location_id` / `end_location_id` resolve via `member-location?id=<uuid>`,
  with a matching `member_id` (25 of 25 sampled entries).
- `time_gmt` is true UTC and `time_local` = `time_gmt` + `offset` (org-local), so
  `time_local` lines up with the entry's already-local `start_time` / `end_time` (median 35 s
  apart on the sample). Match locations to entries by id.
- `horizontal_accuracy` was ~5 m median, ~100 m worst on the sample.
- About 15,000 rows against ~2,900 entries: the app records fixes beyond clock-in/out.
- On a sampled day 31 of 85 entries had a start location; 38 of the 54 without one started
  within two minutes of the same member's previous entry ending (project/cost-code switches).

### project-cost-code-quantity [live]

Progress entries: the quantities crews log against a project and cost code, which the web
app's Reports > Progress shows (that report needs the Manage Progress permission). Fields:
`id`, `project_id`, `cost_code_id`, `amount`, `description`, `type`, `assigned_on`,
`submitted_by`, `last_edited_by`, `created_on`, `created_on_offset`, `created_on_dst`,
`updated_on`, `submitted_on`, `deleted_on`. [live, 2026-10-22]

- `amount` is the quantity, in the cost code's `unit_title`; mostly integers, a few
  fractional. `description` is the entry's Notes; Infra Ops' Intacct import skips lines
  noted `COSTED` or `OLD STOCK`. `submitted_by` and `last_edited_by` are member ids.
- `assigned_on` is the work date as a local midnight read as UTC (all 368 rows sat at
  00:00), the same convention as `time-entry.start_time`. Entries were created a median of
  about a day after it, up to 20 days.
- `type` was null on every row. `list` returns soft-deleted rows (3 of 368), so drop any with
  `deleted_on` set.
- Filters work as on other resources: `-q project_id=<uuid>`,
  `-q '_gte[assigned_on]=<epoch>'`.
- Resolve `cost_code_id` through `cost-code` (whose `cost_code` is the Intacct item ID; see
  `infowest-instance.md`) and `project_id` through `project`. The project's Project #
  (the Sage project ID) isn't on `project`; read it from `project-info.number` (above) or the
  export.

### Other routes

All answered with data on 2026-10-09. [live]

- `cost-code`: `id`, `cost_code` (the code), `title`, `unit_title`, `cost_code_group_id`,
  `archived_on`, `workers_comp_id`, `general_liability_id`, `custom_field1`..`5`, timestamps.
- `member-group`, `project-group`: `id`, `group_name`, `deleted_on`, timestamps. Members carry
  `member_group_id`; projects carry `project_group_id`.
- `position`: one permission profile per role (`title`, `level`, dozens of `manage_*` /
  `view_*` flags, `clock_in_restriction`, `break_settings`); members carry `position_id`.
- `organization`: one row of org policy (`time_rounding`, `time_rounding_interval`,
  `track_paid_break`, `require_project`, `require_cost_code`, `web_gps`, ...). Check
  `time_rounding` before reconciling hours against another system.
- `equipment`: `equipment_name`, `equipment_model_id`, `serial_number`, `last_location_id`,
  tracking flags.
- `api-key`: `id`, `name`, `description`, `key` (**the secret, in plain text**),
  `created_by`, `created_on`, `last_access`, `disabled_on`, `permissions`. Any key can read
  every other key's secret here, so never print or log it (the CLI redacts it). `last_access`
  confirms whether a key is in use. busybusy has escalated this as a security issue and recommends
  limiting who can create keys and rotating any that may have been exposed. [vendor]
  `permissions` was null on every key in the org, and `created_by` is the creating member's
  id; `created_on` was null too. [live, 2026-11-19] Keys can't be assigned to a person: every
  admin sees every key in Settings > API Keys, all but its value. [admin, 2026-11-19] Whether a
  key keeps working once its creator is archived or loses the admin position is unconfirmed (no
  creator had been archived), and it affects the production n8n key as much as any other.

### Budgets, time off and catalogs

All of these answered with the key on 2026-10-22, with the row counts shown; field names are
[live] where rows existed, and behavior is [vendor guide] unless tagged otherwise.

- `budget-hours` (3 rows): `project_id`, `cost_code_id`, `member_id`, `equipment_id`,
  `budget_seconds`, `equipment_budget_seconds`, `is_latest`, timestamps. Budgets are in
  **seconds** (576000 = 160 h). It's a ledger: a revision adds a record instead of changing
  one, so take the record with `is_latest` true (or the newest) as the current budget. These
  feed the payroll export's budgeted-hours columns.
- `budget-cost` (19 rows): same shape with `cost_budget` and `equipment_cost_budget`; also a
  ledger with `is_latest`. Feeds the export's budgeted-cost columns.
- `progress-budget` (1 row): `project_id`, `cost_code_id`, `member_id`, `quantity`, `value`,
  timestamps. Production quantity and dollar value on a project's cost code, edited in place
  (no ledger; soft or hard delete). `quantity` is in the cost code's unit (`unit_title`:
  feet, yards, tons, each), so don't add quantities across cost codes with different units.
  The quantities crews log day to day are a separate resource, `project-cost-code-quantity`.
- `project-cost-code` (0 rows), `project-cost-code-cost-budget` (0),
  `project-cost-code-hours-budget` (0): per-project cost code records with unit metadata, and
  at most one active cost or hours budget each (remove the old one before adding another).
- `project-cost-code-link` (about 99,000 rows): `project_id`, `cost_code_id`, `created_by`,
  `updated_by`, timestamps. Which cost codes a project offers; each pairing is unique.
  InfoWest scopes cost codes per project, so a new company cost code isn't usable on a
  project until it's linked there.
- `cost-code-group` (5 rows): `id`, `group_name`, timestamps.
- `time-off` and `time-off-request` (0 rows each; InfoWest records PTO in BambooHR). Per the
  guide time off is read-only, typed Holiday, Personal, Sick, Vacation or Other, with a paid
  flag, and only paid time off counts toward payable hours. It is **not** in the payroll
  export, so a complete payroll from busybusy needs both.
- `equipment-make` (2 rows: `title`, `review`, `unknown`), `equipment-model` (2 rows:
  `title`, `model_number`, `year`, `type`, `equipment_make_id`, `equipment_category_id`),
  `equipment-group` (0 rows). Create in the order make, model, equipment, group.

## Payroll export

`GET https://export.busybusy.io/?start=YYYY-MM-DD HH:mm:ss&end=YYYY-MM-DD HH:mm:ss` returns a
CSV of payroll-ready rows. [live, 2026-10-15: a one-day window returned 95 rows as
`text/csv`]

- Auth is the same `api-key` header and nothing else; no organization ID is needed, since the
  key identifies the org. [live] `start`/`end` are org-local and inclusive (URL-encode the
  space), with a 31-day maximum window. [vendor] `Start`/`End` come back in the same
  `YYYY-MM-DD HH:mm:ss` local form. [live]
- Rows are per time-entry segment with unpaid breaks already taken out of `Hours`;
  `BreakHours` shows what was deducted. The spec lists `WageType` as REG, OT or DT, but
  InfoWest's rows also carry `BREAK` (the break itself) and `SAL` (salaried time), so don't
  assume three values. [live] Overtime is calculated on the org's 7-day workweek (Settings >
  Pay Period & Overtime). How a window that ends mid-week treats that week's overtime is
  unconfirmed. [vendor]
- Columns include `Id` (the time entry), `CreatedBy`, `LastEditedBy`, `EmployeeId`
  (= `member_number`), `Date`, `Start`, `End`, `Wage`, `Hours`, `BreakHours`, `WageType`,
  `Cost`, `SafetySignOffInjured`, `CorrectTimeSignOffTimeAccurate`, project and up to six
  sub-project levels with numbers, `CostCode`, `CostCodeDescription`, `CostCodeGroup`,
  equipment fields and `Description`. No GPS. [vendor] The project's number is in
  `ProjectNumber`. [live] `Wage` and `Cost` are pay data, and
  `SafetySignOffInjured` is an injury report: leave them out of anything you store or share
  unless that's the job.
- There's no change feed: re-query the window and compare by `Id` to catch edits; deleted
  entries simply stop appearing. [vendor]
- Deduplicate only on `Id`. One employee can have several rows for the same date and
  `WageType` (14 such groups in 74 rows on 2026-10-20), so employee plus date isn't a key.
  [live] The guide describes one row per employee, wage type and work date, which doesn't
  match these per-segment rows. [vendor guide]
- `Date` is `MM/DD/YYYY` (unlike `Start`/`End`), and every value is text: convert before
  doing math. [live, 2026-10-20] `Wage` is blank where no wage is set (the guide says
  0.0), and `EmployeeId` is blank for members without a `member_number`. [vendor guide]
- Not included: time off (use the time-off routes) and labor burden; `Cost` is wage times
  hours. Align windows to pay-period or workweek boundaries so a week's overtime isn't
  split across two exports. Don't re-apply overtime or break rules to these rows; busybusy
  already did. [vendor guide]

## Only through busybusy's Zapier app

These aren't in the REST API or the export. [vendor] Clock-in and clock-out GPS points are
not on this list: they come back through `member-location`, and each project's site
coordinates and radius through `project-info` (both above). Only the flags busybusy raises
when one falls outside the other are here.

- **Geofence location flags** (clocked in or out outside the project's location): status
  (Authorized, Unauthorized, Pending Review), reviewer, distance and coordinates.
- **Daily sign-off responses**: the employee's reason when they answer that their time is
  inaccurate, plus the resolution comment and resolved date.
- **Time entry log**: clock-in, clock-out, edit and delete events per entry with timestamps,
  but not the before and after times.

Signature images aren't available anywhere; Zapier's sign-off search only says whether a
sign-off was signed.

Don't plan on reaching this data another way. The Zapier app runs on internal APIs that
busybusy doesn't open to customers, there are no customer-configurable webhooks, and the
"v4.2 Partner Advanced" Postman collection is the same customer API documented here, not a
higher tier. [vendor, 2026-10-13] Requests to expose these, plus entry history with original
values, are filed with no timeline, so an integration that
needs them polls the REST API and export and does without the rest.

### Cross-check

`time-entries --summary` for Tue 2026-10-06 matched what the production BambooHR sync posted
for that day exactly: 356.48 h across the same 35 people. [live]

## Writing a sync

The pattern production uses, which survives late edits:

1. Pick a window `[from, to)` in epoch seconds with a generous lookback (production uses 100
   days) and request `_gte[updated_on]=from&_lt[updated_on]=to&deleted_on=_-NULL-_&_asc[]=updated_on`.
2. Pull breaks with the same window, and members once per run.
3. Compute local dates from `start_time`/`end_time` as they are (already local), subtract closed unpaid breaks, split what's
   left at local midnight (so each break comes off the day it was taken), then keep only the
   work dates you're posting. Select entries by overlap with those dates, not by start date,
   or a night shift begun the evening before loses its after-midnight hours.
4. Make writes to the downstream system idempotent (compare against what's already there),
   because the lookback window re-reads the same entries every run.
5. To propagate deletions, also pull the window with `_gte[deleted_on]=1` in place of step 1's
   `deleted_on` filter, which hides them, and remove or recompute what those entries fed
   downstream. Deleting an entry sets its `updated_on` to the deletion time, so the same
   `updated_on` window catches it. [live, 2026-10-22: all 10 deletions in 60 days]
   Run at least weekly so no deletion ages past the documented 30-day visibility window.
   [vendor guide] A per-day total stays wrong after a deletion until that day is recomputed.
