---
name: bamboohr-api
description: >-
  Query InfoWest's BambooHR (infowest.bamboohr.com) read-only through a stdlib Python CLI, or build
  on its REST API: employee directory and org chart, records and history, who's out, time-off
  requests and balances, timesheet clock entries, and saved reports. Use whenever the user mentions
  BambooHR, Bamboo, HRIS, timesheets or the time clock, PTO/vacation/sick time, who's out or on
  leave, hire dates or tenure, or wants a script or n8n flow pulling HR data — even without "API".
  NOT for AMS accounts (ams-db), Sonar billing (sonar-api), or busybusy crew time cards (busybusy-api).
---

# BambooHR API (read-only)

Query InfoWest's BambooHR through a bundled Python CLI, and use the bundled references when
writing your own integration code. Reads only by design: no employee edits, time-off
approvals, clock-ins, or deletes, even though a key would allow whatever its owner can do.

## Setup

Two variables, auto-loaded from `~/.config/infowest/.env` (exported vars win):

```bash
# the part before .bamboohr.com
BAMBOOHR_SUBDOMAIN=infowest
# BambooHR > your name (bottom left) > API Keys > Add New Key
BAMBOOHR_API_KEY=...
```

A key **inherits every permission of the user who created it**, and permission failures are
mostly silent (see "Permissions are silent" below). Create keys under the least-privileged
user that can see what the tool needs; treat them like that user's password. `.env.sample` has
the key-generation steps.

## Usage

Run the CLI by its full path under this skill's base directory (shown when the skill loads):

```bash
python3 <skill-dir>/scripts/bamboohr.py <command> [options]
```

Default output is a readable table of curated columns; `--all-columns` shows every field,
`--json` gives raw JSON, `--csv` a spreadsheet export. Row counts go to stderr. These are
global output flags, and `get` needs `--json` for JSON output (it prints a table otherwise).
Every `WHO` argument accepts an employee id, an exact work email, or a name substring (display,
preferred, first+last); ambiguous substrings list the candidates instead of guessing.

### People and org structure

```bash
bamboohr.py directory                                   # 111 active employees, published fields
bamboohr.py directory --department "Network Ops"        # exact match on department/division/location
bamboohr.py directory --supervisor "smith"              # everyone reporting to a name substring
bamboohr.py directory --search "field tech"             # substring over name/title/email
bamboohr.py employee 165                                # one record: identity, job, dates, supervisor
bamboohr.py employee jdoe@infowest.com --fields jobTitle,department,hireDate   # exact work email
bamboohr.py employee 165 --table jobInfo                # history tables: jobInfo, employmentStatus, ...
bamboohr.py roster --status inactive                    # all 400+ people incl. terminated, cursor-paged
bamboohr.py roster --fields hireDate,department         # shows _restrictedFields per row
```

`employee` prints a stderr line naming any requested field that did **not** come back — that is
the only signal you get when the key lacks permission for a field (BambooHR returns 200 and
drops it). A typical InfoWest key cannot read `hireDate`, `payRate`, or compensation rows; use
`roster --fields hireDate` to see `_restrictedFields` confirm it.

### Time off

```bash
bamboohr.py whos-out                                    # approved time off, today +14 days
bamboohr.py whos-out --start 2026-10-01 --end 2026-10-31 --department "Support Ops"
bamboohr.py timeoff --status requested                  # pending requests (default window -30d..+60d)
bamboohr.py timeoff --employee 165 --start 2026-01-01 --end 2026-12-31
bamboohr.py timeoff-types                               # id -> Vacation / Sick Pay / FMLA / ...
bamboohr.py balance 165 --as-of 2026-12-31              # projected balances per type
```

`whos-out` uses the newer `/whos-out` endpoint: the legacy `/time_off/whos_out` is **disabled
for the InfoWest account** (403 "This api disabled"). Time-off requests come from the legacy
`/time_off/requests` endpoint because it returns type names, amounts, and per-day hours in one
call; it requires `start`/`end`. Statuses: `approved`, `denied`, `superceded` (sic), `requested`,
`canceled`. Requests are routinely submitted and approved days after the dates they cover
(sick, FMLA, unpaid), so a window that starts today never sees them; anything mirroring
approved time off needs a trailing window too (see `references/infowest-instance.md`).
Request notes (employee/manager free text) are omitted from the table view; use
`--json` if you need them and keep them out of shared output.

### Time clock / timesheets

```bash
bamboohr.py timesheets                                  # clock entries, last 7 days, local times
bamboohr.py timesheets --summary --start 2026-09-01 --end 2026-09-15      # hours per employee
bamboohr.py timesheets --by-day --department "Infrastructure Ops"        # hours per employee per day
bamboohr.py timesheets --unapproved --start 2026-08-16 --end 2026-08-31
bamboohr.py clocked-in                                  # open entries (no clock-out) since yesterday
```

Entries carry UTC `start`/`end` plus the entry's own `timezone`; the CLI adds `start_local` /
`end_local` (in UTC with a ` UTC` suffix and a stderr warning when the zone can't be resolved,
e.g. Windows without the `tzdata` package). The endpoint only accepts dates within the **last 365
days** and returns every accessible employee (~19k entries/year at InfoWest, ~130 KB per 10
days). Only `clock` entries exist here; hour-type entries have never appeared. `hours` is null while an entry is open.

Punch GPS (latitude, longitude, accuracy) and who made each punch are not in these entries:
they come from the newer `/time-tracking/clock-entries`, which the manager key can read (`page`
is required; see `references/infowest-instance.md` "Timesheets"). Treat punch locations as HR
data, like `note` below.

```bash
bamboohr.py get /time-tracking/clock-entries -q "filter=start ge '2026-11-09T00:00:00Z'" -q page=1 -q pageSize=200
```

### Sync / change feeds

```bash
bamboohr.py changed --since 2026-09-01T00:00:00Z        # employee ids inserted/updated/deleted
bamboohr.py changed --since 2026-09-01T00:00:00Z --type inserted
```

`latest` on stderr is the high-water mark to persist for the next run. Webhooks would be the
push alternative but the InfoWest key gets 403 on `/webhooks` (admin-only).

### Reporting datasets and saved reports

```bash
bamboohr.py datasets                                    # employee / applicants / scheduling
bamboohr.py dataset-fields employee --search "time off"  # 500 fields; names differ from employee fields
bamboohr.py dataset-options employee jobInformationDepartment status
bamboohr.py dataset employee --fields employeeNumber,jobInformationDepartment,status --filter "status eq 'Active'"
bamboohr.py reports                                     # saved custom reports the key can see
bamboohr.py report 79                                   # run one, all pages
```

Datasets are the supported replacement for the deprecated `POST /reports/custom`. They include
inactive employees (295 of 407 at InfoWest) unless you filter on `status`. Restricted fields
come back empty; the bundled spec says each row also names them in `_restrictedFields`, which the
CLI shows as a column when present. Live behaviour is unverified (not re-probed as of 2026-11-12);
if the marker is absent, treat a column of blanks as "no permission", not "no data". `dataset`
warns on stderr when `--max-pages` (default 50) stops it before the last page.
Filter grammar is OData-ish and only some field types accept it (see the API guide).

For bulk org data (title, department, manager, employment status, work phone) use
`dataset employee`: `roster` supports only a few fields and `directory` lacks the manager's
email. Dataset names for those: `email` (work email), `jobInformationJobTitle`,
`jobInformationDepartment`, `supervisorEmail`, `employmentStatus`, `workPhoneExt`. Value quirks
are in `references/infowest-instance.md`.

### Metadata and escape hatch

```bash
bamboohr.py fields --search hire                        # 578 fields incl. custom; alias is the API name
bamboohr.py tables                                      # 33 tables incl. InfoWest custom tables
bamboohr.py company
bamboohr.py get /employees/165/time_off/policies        # any GET; relative to /api/v1 or full /api/... path
bamboohr.py get /api/v1/whos-out -q start=2026-09-01 -q end=2026-09-30
bamboohr.py --json get /employees/changed -q since=2026-09-01T00:00:00Z
```

Pass query parameters with `-q KEY=VALUE`, not as `?a=b` on the path: the client percent-encodes
the path, so an inline query string became part of the route and BambooHR answered 404 "Route
Not Found". The CLI splits an inline `?` off and merges it into `-q`; repeated keys are all sent.

## Permissions are silent

This is the single most important thing about BambooHR's API and it shapes every integration:

- `GET /employees/{id}` **omits** fields the key can't read (200, no marker). Unknown field
  names are also silently dropped, not 406'd.
- `GET /employees` (roster) nulls them and lists their names in `_restrictedFields`. Filtering
  or sorting on a restricted field drops those employees entirely.
- Tables return rows with only `id`/`employeeId` when the row fields are hidden (compensation).
- Datasets return empty strings for restricted fields; per the spec each row lists them in
  `_restrictedFields` (unverified live, see above).
- `/whos-out` and `/time_off/requests` return only the employees the key owner can see.
- Time-off balances are gated on the Time Off *view* permission, separately from being someone's
  manager; that one does give an explicit 403.

So: an empty or short result means "nothing this key can see", never "nothing exists". When
building a tool, compare the fields you asked for with the fields you got, and say so in output.

## Writing your own integration

Read `references/api-guide.md` first (auth, base URLs, three pagination styles, error codes,
the 2026-09-16 rate-limit status-code change (503 to 429), date formats, dataset filter grammar,
webhooks, MCP server). Then:

- `references/infowest-instance.md`: what our tenant contains, which endpoints a typical key
  can reach, tenant-specific quirks. Check it before assuming an endpoint works.
- `references/endpoint-catalog.md`: all 373 operations by area with query params and the
  InfoWest probe result. Grep it to find the endpoint for a field or feature.
- `references/openapi/public-openapi.yaml`: the official spec (request/response schemas, filter
  grammar per endpoint). Grep for the path, then read that block.
- `references/upstream/list-of-field-names.md`: every standard employee field alias with type.
  `fields --search` is faster for "does this field exist here".

Minimal request in any language: HTTPS GET `https://infowest.bamboohr.com/api/v1/<path>`,
Basic auth with the key as username and any password, `Accept: application/json`. Retry on
429 **and** 503 honoring `Retry-After`. Reuse `_load_infowest_env()` from the CLI verbatim so
credentials come from the shared env file.

## Privacy

BambooHR holds PII. Keep raw output out of shared docs and chat: prefer aggregates
(`--summary`, counts by department), drop notes and personal contact fields unless the task
needs them, and never commit exported CSVs. Timesheet entry `note` text is where people
explain a late clock-in or a sick day, so it is kept out of the `timesheets` table (as request
notes are out of `timeoff`); `--all-columns` or `--json` still carries it. Compensation, SSNs,
dependents, and direct-deposit tables exist in the schema; a key that can read them should not
be used from a shared machine.
