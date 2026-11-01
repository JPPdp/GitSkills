# InfoWest's BambooHR: what is in it and what a key can reach

Snapshot 2026-09-10, probed with a manager-level (Director) API key. Counts drift; the shape
and the permission boundaries don't, unless HR changes access levels.

## Tenant

- Subdomain `infowest` → `https://infowest.bamboohr.com/api/v1/`. `/meta/company` reports the
  legacy `baseApiUrl` `https://api.bamboohr.com/api/gateway.php/infowest`; both work.
- Company timezone America/Denver. Time-off dates and timesheet `date` are company-local.
- 111 active employees in the directory (112 with `onlyCurrent=false`); 407 in the full roster
  (295 `Inactive`: former staff plus not-yet-started hires).
- ~100 employees clock in; ~19k clock entries per rolling year, 28-30 open entries on a
  workday afternoon. No `hour`-type entries exist, only `clock`.

## Org structure (directory values, exact strings for `--department` etc.)

**Departments**: Accounting, CSR, Dev Ops, Drill Ops, Executive, IT Services, Infrastructure Ops,
Marketing, Network Ops, Operations, Projects / Security, Sales, Support Ops.

**Divisions** (5): CDC, OVTN, ProComm, RCH, STG. These are the InfoWest entities/regions, not
org-chart divisions: STG = St. George, CDC = Cedar City, RCH = Richfield, OVTN = Overton,
ProComm = the drilling/construction company.

**Locations**: Cedar City 200N Office, Cedar City Airport Road Shop, Cedar FieldOps, IW Remote,
Overton Office, Remote Employee, Richfield Infrastructure Warehouse, Richfield Office,
St. George Field Ops Building, St. George Infrastructure Warehouse, St. George Office.

**Directory fields** (18, fixed by HR): displayName, firstName, lastName, preferredName,
jobTitle, workPhone, mobilePhone, workEmail, department, location, division, linkedIn,
pronouns, workPhoneExtension, supervisor, photoUploaded, photoUrl, canUploadPhoto.
`mobilePhone` is populated for nearly everyone; `workPhone`/`workPhoneExtension` for ~25.

## Time off

Types (`timeoff-types`): 1 Vacation (hours), 10 Sick Pay (hours), 4 Unpaid Time Off (hours),
3 Bereavement Leave (hours), 6 FMLA (days), 8 CV-19 Childcare leave (hours). Default day is
8 hours Mon-Fri, 0 Sat/Sun. Vacation dominates requests (~75%), then Sick Pay, Unpaid, FMLA.

- Legacy `GET /time_off/whos_out` → **403 "This api disabled for this account"**. Use
  `GET /whos-out` (works, 26-29 rows for a two-week window).
- `GET /time_off/requests` works with a manager key and returns every employee's requests
  the key owner can see (213 rows over two months), with `actions` showing what the key owner
  could do to each (all `false` except `view` for non-reports).
- Balances (`/employees/{id}/time_off/calculator`) worked for every employee tried: the key's
  access level has the Time Off view permission broadly. Rows carry a top-level `name` (the
  type name), a scalar `timeOffType` (the type id as a string), and `units`: `hours` for every
  InfoWest policy except FMLA, which is `days`. `balance` and `usedYearToDate` are in those
  units, so a consumer that wants days must divide the hours policies by the type's
  `defaultHours` from `/meta/time_off/types`.
- Time off is routinely approved after the fact. Sick, FMLA, and unpaid requests are often
  submitted days after the dates they cover and approved days after that (seen 2026-10-07: of
  25 missed-clock-in escalations, 13 were covered by a request approved only after the alert
  fired, most of them also submitted after the shift). `created` is the submission date and
  `status.lastChanged` the date of the last status change (the approval, for approved rows);
  both are plain `YYYY-MM-DD`. Comparing them to the request dates tells "approved late" from
  "approved in advance".
- `GET /meta/time_off/policies` → 403 (needs "Subscribe an employee to new time off
  policies"); per-employee `/employees/{id}/time_off/policies` works.
- `whos-out --direct-reports` returned nothing for the probe key even though the owner
  supervises people; BambooHR's "direct reports" here follows the `reportsTo` field on the
  jobInfo table, so check that HR has it set before relying on the flag.

## Timesheets

- `GET /time_tracking/timesheet_entries` works fleet-wide: 394 rows for 10 days, 4.6k for
  three months, 18.9k for 365 days (~6 MB, a few seconds). `employeeIds=` narrows it.
- Entries are `America/Denver` except a handful of `America/Vancouver` (a phone's timezone,
  not a Pacific employee). Always render with the entry's own `timezone`.
- Not every hourly employee clocks in. The offshore/remote support techs never use the Bamboo
  clock, so for them "no entries" means nothing; a monitor needs an exemption list (the
  scheduler keys it on a work-location field), not an inference from the timesheet.
- An entry that spans midnight stays on its start `date` (company-local). An overnight NOC
  shift started at 23:00 yesterday is still an open entry (`end` null) today, but a query for
  today's `date` alone misses it; ask for yesterday and today.
- `approved` is true for ~98% of rows; unapproved ones cluster in the current pay period.
- `projectInfo` is set on ~1.5% of entries (project/task names); most clock entries have none.
- `GET /api/v1/time-tracking/clock-entries` **works with the manager key** and is where the
  API returns punch GPS: `clockInLocation` / `clockOutLocation` {`latitude`, `longitude`,
  `accuracy` (m), `address`}, `startSource` / `endSource` (`USER` or `SYSTEM`), `clockedInBy` /
  `clockedOutBy`, `createdAt` / `updatedAt`, plus `id`, `employeeId`, `date`, `start`/`end`
  (local with offset), `timezone`, `hours`, `note`, `timesheetId`, `projectId`, `taskId`,
  `schedulingShiftId`. The legacy `timesheet_entries` has no location.
  `page` is required: without it the endpoint returns 422 "Invalid query parameters", which is
  why it was first taken for admin-only. Filter with OData, e.g.
  `filter=start ge '2026-11-09T00:00:00Z' and start lt '2026-11-14T07:00:00Z'`, `pageSize` up
  to 200, follow `meta.totalPages`. Unfiltered it holds the whole history (149k entries on
  2026-11-16). [live, 2026-11-16]
- For 11/9-11/13 it returned 231 entries for 37 people, with GPS on all 231 clock-ins and 229
  clock-outs; median clock-in accuracy 8 m. 220 entries were `USER`/`USER`. [live]
- **`createdAt` is not the clock-in moment.** It was more than an hour after `start` on 216 of
  231 entries and within two minutes of `end` on 211: the entry is written at clock-out. Use
  `start` for when someone clocked in. [live]
- `/time-tracking/hour-entries` also answers with `page` (empty: InfoWest logs no hour entries).
  `employees`, `projects` and `configurations` return 403 "not allowed to hit this endpoint";
  `timesheets` times out. Kiosks, time-clocks and break-policies were not re-probed. [live,
  2026-11-16]
- `/time_tracking/projects` (legacy) → 404.

## Employee records

- `GET /employees/{id}` returned: firstName, lastName, jobTitle, department, division,
  location, supervisor, supervisorId, supervisorEId, supervisorEmail, status, employeeNumber,
  workEmail, workPhone, payType, terminationDate, employmentHistoryStatus, lastChanged.
- **Silently missing** for the manager key: `hireDate`, `originalHireDate`, `payRate`,
  `dateOfBirth`, `ssn`, `mobilePhone` on some records. The roster endpoint confirms with
  `_restrictedFields: ["hireDate", "payRate"]`. Tenure questions therefore need HR to widen the
  access level or a key from an HR user. Note the directory *does* publish `mobilePhone`.
- Tables: `jobInfo` and `employmentStatus` return full rows (employmentStatus rows carry extra
  `benetracStatus` and `gusto` keys); `compensation` rows come back as `{id, employeeId, type}`
  only; `emergencyContacts` empty.
- `GET /employees` cursor list: 407 rows, `filter[lastName]` and `filter[ids]` work,
  `filter[status]=active|inactive` works (lower-case), `filter[department]` → 400.
- `/employees/0` (self) → 500. `/employees/{id}/files/view` → 404 "No files or categories".
- `/employees/changed?since=` works (103 employees changed in the first ten days of September,
  mostly `Updated`).

## Metadata

- 578 fields (`/meta/fields`): 249 date, 81 text, 60 int, 28 list, 22 time_off_type, 18
  new_benefit... 80 carry a string alias; the rest are numeric-id only (custom fields,
  benefit/time-off computed fields).
- 33 tables (`/meta/tables`): the standard set plus InfoWest custom tables: customAssets,
  customDriver'sLicenseInformation, customCommission(Custom), customDirectDepositInformation,
  customBonus, customCapPercent, customFiberCapRate, customFWBBCapRate,
  customInfrastructureCapRate (labor capitalization rates by line of business, with `asOf`
  dates: useful for finance tooling, restricted for most keys).
- Custom employee fields with aliases include customManager1, customOnboardingGroup,
  customTeamLead, customJacketSize, customLanguage, customOriginalHireDate, customAllergies.
- `/meta/lists`, `/meta/users` → 403 (admin).

## Datasets and reports

- Datasets: `employee` (500 fields), `applicants`, `scheduling`.
- One saved report visible to the probe key: id 79 "Infrastructure Lunch Deductions" (31 rows;
  employeeNumber, name, jobInformationJobTitle, jobInformationDepartment, compensationPayType).
- `POST /reports/custom` works: employeeNumber, jobTitle, department, supervisor, status came
  back for all 407 employees; `hireDate` was silently dropped.
- Employee dataset values need normalizing before joins (seen 2026-10-20): `workPhoneExt` is
  the whole "number ext NNNN" string, not the bare extension; `employmentStatus` values carry
  doubled spaces (`Full-Time  (5x8hr)`); `supervisorEmail` and `email` keep whatever case HR
  typed, so compare case-insensitively; a few active employees have no work email or a personal
  address in it.
- Dataset `field-options` for `jobInformationDepartment` lists 21 departments (includes
  retired ones beyond the 13 active in the directory) and `status` Active/Inactive.

## Not reachable with a manager key (403 unless noted)

`/webhooks`, `/webhooks/monitor_fields`, `/holidays`, `/calendar-events`, `/alerts`,
`/applicant_tracking/*`, `/meta/lists`, `/meta/users`, `/meta/time_off/policies`,
`/time-tracking/employees|projects|configurations`, `/time-tracking/kiosks|time-clocks` (403 on
2026-09-10, not re-probed; `clock-entries` and `hour-entries` work, `timesheets` times out), `/scheduling/shifts` (422), `/benefit/company_benefit` (500).
Goals, training, onboarding, compensation planning, pay bands, and company files were not
probed; expect the same.

## Practical implications for tooling

- Time-clock tools: `timesheet_entries` is all you need for hours, and it is fast; use
  `/time-tracking/clock-entries` only when you need punch GPS or who made the punch. Pull a
  rolling window, key on entry `id`, treat `end == null` as "on the clock". Start the window
  at yesterday so overnight entries show up as open, and keep an exemption list for hourly
  staff who never clock in (see Timesheets above) so their silence is not read as absence.
- Time-off calendars: `/whos-out` for approved absences (join `timeOffTypeId` to
  `/meta/time_off/types` and `employeeId` to the directory); `/time_off/requests?status=requested`
  for the pending queue. Company holidays are not readable with this key; hardcode or ask HR.
  Fetch `/time_off/requests` with a trailing window as well as the forward one (30 days back
  proved enough) because approvals land after the dates they cover, and re-evaluate anything
  already decided for a past date (an absence flagged, a shift marked unexcused) when a request
  in that window flips to `approved`. A `start=today` window never sees these.
- Directory sync (AD, phone system, ClickUp, Slack): `/employees/directory` for the published
  fields, `/employees/changed` for deltas, `/employees` roster for inactive/terminations
  (`status`, `terminationDate` via `fields=`).
- Anything with hire dates, pay, or SSN needs an HR-level key and a conversation about where
  that key lives.
