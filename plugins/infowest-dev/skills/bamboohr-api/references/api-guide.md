# BambooHR API: working guide

Distilled from the official docs (`upstream/`), the OpenAPI spec (`openapi/`), and live probing
of InfoWest's tenant on 2026-09-10. Official docs: https://documentation.bamboohr.com/ (append
`.md` to any page URL for markdown; `llms.txt` at the root indexes everything).

## Contents

1. Base URL and versions
2. Authentication
3. Request/response conventions
4. Errors and rate limiting
5. The field-request model
6. Pagination (three styles)
7. Endpoint families worth knowing
8. Dataset filter grammar
9. Webhooks
10. MCP server and Claude connector
11. Gotchas checklist

## 1. Base URL and versions

- Current: `https://{subdomain}.bamboohr.com/api/v1/...` (InfoWest: `infowest`). The
  subdomain is just `infowest`; a full hostname (`infowest.bamboohr.com`) yields
  `infowest.bamboohr.com.bamboohr.com`, which fails as an SSL handshake error
  (`SSLV3_ALERT_HANDSHAKE_FAILURE`) rather than anything naming the hostname. `bamboohr.py`
  accepts either form; code of your own should strip a trailing `.bamboohr.com` from config too.
- Legacy, still works and is what `/meta/company` reports as `baseApiUrl`:
  `https://api.bamboohr.com/api/gateway.php/{subdomain}/v1/...`. Use the current form.
- Versioning is **per endpoint**, not global: `/api/v1/`, `/api/v1_1/`, `/api/v1_2/`, `/api/v2/`
  coexist (e.g. datasets list is v1 or v1_2; dataset data query is v1 (deprecated) or v2;
  employee time-off policies is v1 or v1_1). The spec lists each.
- Two URL dialects coexist too: older `snake_case` paths (`/time_off/requests`,
  `/time_tracking/timesheet_entries`) and newer `kebab-case` paths (`/time-off/requests`,
  `/whos-out`, `/time-tracking/clock-entries`). They are different endpoints with different
  shapes and permissions, not aliases. See section 7.

## 2. Authentication

API key as the HTTP Basic **username**; the password is ignored (convention: `x`).

```bash
curl -u "$BAMBOOHR_API_KEY:x" -H "Accept: application/json" \
  "https://infowest.bamboohr.com/api/v1/employees/directory"
```

- Keys are created per user (name menu > API Keys), shown once, revocable there.
- A key has exactly the permissions of its creator. No scopes, no read-only mode. This is why
  every integration should run under a least-privilege or dedicated service user.
- OAuth 2.0 (authorization code, `offline_access`, 1-hour tokens with refresh) exists for
  Developer Portal apps and the MCP server. Not needed for internal tools; the OAuth scopes
  quoted in the spec (`time_off:requests`, `employee.write`, ...) only apply to OAuth clients.
- `POST /api/v1/login` exists in the spec (user credentials → key); don't build on it.

## 3. Request/response conventions

- Always send `Accept: application/json`; the default for many endpoints is XML.
- JSON bodies need `Content-Type: application/json` **exactly**, no `; charset=utf-8` suffix.
  `/reports/custom` parses the body as XML otherwise and returns `400 Malformed XML`.
- Dates are `YYYY-MM-DD` and interpreted in the **company timezone** (America/Denver).
  Timestamps are ISO 8601 with offset (`2026-09-09T13:54:07+00:00`).
- Employee `id` is the immutable internal id (string in most responses, int in timesheet
  entries). `employeeNumber` is the editable "Employee #" field; don't confuse them.
- A **login** has a third id: `/meta/users` entries carry their own `id` (the user id) plus
  `employeeId` (the employee `id` above; `0` when the login has no employee record). User ids
  look like employee numbers, but nobody outside BambooHR's admin screens recognizes them —
  when showing a login to people, label it by the linked employee's `employeeNumber`.
- The `0` self sentinel (`/employees/0` = the key owner) is documented but returned 500 for
  InfoWest's key. Don't rely on it.
- Ignore unknown keys in responses; BambooHR adds fields without versioning.

## 4. Errors and rate limiting

| Code | Meaning | Notes |
|---|---|---|
| 400 | bad request | also "Invalid page parameter", "Start date is required" |
| 401 | key missing/invalid | |
| 403 | no permission | header `X-BambooHR-Error-Message` says which permission, sometimes |
| 404 | not found | also used for "no files for this employee" and unsupported Accept values |
| 406 | unknown field in a **write** | reads silently drop unknown fields instead |
| 409 | duplicate | |
| 422 | invalid query on newer endpoints | e.g. bad OData filter, bad pageSize |
| 429 | rate limited (since 2026-09-16) / employee-limit reached (older meaning) | honor `Retry-After` |
| 500 | server error | some endpoints 500 on permission problems (`/employees/0`, `/benefit/*`) |
| 503 | temporarily unavailable; was also **rate limiting until 2026-09-16** | may carry `Retry-After` |

Rate limit change: BambooHR announced that from **2026-09-16** throttled requests return
**429 + Retry-After** instead of 503 (`upstream/planned-changes-to-the-api.md`; not observed
at InfoWest). Limits themselves are unpublished (community estimate ~100 requests/min/key). 503
still means "temporarily unavailable", so back off on both codes, as `scripts/bamboohr.py` does.

`X-BambooHR-Error-Message` is for humans and logs; its text can change at any time.

## 5. The field-request model

`GET /employees/{id}` returns almost nothing unless you pass `?fields=a,b,c`. Field names are
the **aliases** from `GET /meta/fields` (`hireDate`, `jobTitle`, `supervisorEId`, ...). Custom
fields have aliases like `customTeamLead` or only a numeric id; either works in `fields=`.
`upstream/list-of-field-names.md` is the official standard list with types and which are
read-only (`displayName`, `supervisor*`, `fullName1..5`, `bestEmail`, `isPhotoUploaded`).

Table data (`GET /employees/{id}/tables/{table}`) uses table aliases from `GET /meta/tables`:
`jobInfo`, `employmentStatus`, `compensation`, `emergencyContacts`, custom tables prefixed
`custom`. Table field names differ from employee field names (`reportsTo` vs `supervisorEId`).

Datasets use a **third** vocabulary: `jobInformationDepartment`, `compensationPayRate`,
`employmentStatus`, `supervisorName`, `timeOffAvailableBalance`... Discover with
`GET /api/v1_2/datasets/{name}/fields`; `GET /custom-reports/legacy-field-map` maps old numeric
report field ids to dataset names.

Permission behavior per family (all return 200):

| Endpoint | Restricted field shows as |
|---|---|
| `GET /employees/{id}` | omitted, no marker |
| `GET /employees` | `null` + name listed in `_restrictedFields`; filtered/sorted-on restricted fields drop the employee |
| `GET /employees/{id}/tables/{t}` | row keeps only `id`, `employeeId` (+ `type`) |
| `POST /api/v2/datasets/{n}/data` | empty string; per the spec also named in the row's `_restrictedFields` (unverified live as of 2026-11-12) |
| `POST /reports/custom` | column omitted from `fields` |
| `/whos-out`, `/time_off/requests`, `/time_tracking/timesheet_entries` | invisible employees absent |
| `/employees/{id}/time_off/calculator` | explicit **403** |

## 6. Pagination (three styles)

1. **None**: directory, `/meta/*`, `/time_off/requests`, `/time_tracking/timesheet_entries`,
   `/employees/{id}/tables/*`, `/employees/changed` return everything in one response.
2. **Page number**: `page` + `pageSize` (newer kebab endpoints: `/whos-out` max 100,
   `/time-off/requests` max 1000, `/time-tracking/*` max 200) with `meta.totalPages` and
   `_links.next`; or `page` + `page_size` (datasets, custom-reports, max 1000) with a
   `pagination` block (`total_pages`, `next_page`).
3. **Cursor**: `GET /employees` uses `page[limit]` (default 250, max 2500) and
   `page[after]=<meta.page.nextCursor>`; `_links.next` is a ready-made URL. Plain `page=1` is a
   400 here.

## 7. Endpoint families worth knowing

Read `endpoint-catalog.md` for the full list with InfoWest probe results. Highlights:

**Employees**
- `GET /employees/directory` — published directory, active only (`onlyCurrent=false` adds
  future/inactive-but-listed). Field set is an admin UI setting, not a query param (18 fields at
  InfoWest). Can be disabled entirely by admins; then it 404s/empties with a valid key.
- `GET /employees` — full roster incl. inactive, cursor paged, `fields=` for extras,
  `filter[firstName]=`, `filter[lastName]=`, `filter[ids]=1,2`, `filter[status]=active|inactive`,
  `sort=-lastName`. No department filter (400 "Unknown filter").
- `GET /employees/{id}?fields=...&onlyCurrent=` — one record.
- `GET /employees/{id}/tables/{table}` — history rows, oldest first.
- `GET /employees/changed?since=<ISO>&type=inserted|updated|deleted` — `{latest, employees:{id:{action,lastChanged}}}`; `/employees/changed/tables/{table}?since=` for table-level changes. Basis for incremental sync.
- `GET /employees/{id}/photo/{size}` — raw image bytes (base64 in JSON mode); roster rows
  carry a signed `photoUrl` instead, prefer that.

**Time off**
- `GET /whos-out?start&end[&filter][&directReportsOnly][&includePersons][&page]` — approved
  occurrences, `{id, employeeId, timeOffTypeId, start, end}`; range ≤ 366 days; filter grammar
  `employeeId eq 42`, `department in (10, 20)` (ids, not names). Legacy `/time_off/whos_out` is
  disabled at InfoWest.
- `GET /time_off/requests?start&end[&status=a,b][&type][&employeeId][&action=view|approve]` —
  rich rows: `status{status,lastChanged,lastChangedByUserId}`, `type{id,name,icon}`,
  `amount{unit,amount}`, `dates{YYYY-MM-DD: hours}`, `actions{view,edit,cancel,approve,deny,bypass}`, `notes{employee,manager}`. `start` is required. 213 rows for two months at InfoWest.
- `GET /time-off/requests?filter=<OData>&orderBy&page&pageSize[&returnActions]` — flat rows
  (`categoryId`, `startDate`, `endDate`, `amount`, `unit`, `status` upper-case, `dailyAmounts`,
  `employeeNote`, `managerNote`, `statusUpdatedAt/By`), 12.5k rows total. Filter:
  `status eq 'requested'`, operators eq/ne/lt/le/gt/ge/in/and, no `or`. Bracket forms 422.
- `GET /meta/time_off/types[?mode=request]` — types + `defaultHours` per weekday.
- `GET /employees/{id}/time_off/calculator?end=YYYY-MM-DD&precision=` — balances per type as
  of a date (`balance`, `usedYearToDate`, `policyType` accruing/discretionary). Rows have a
  top-level `name`, a scalar `timeOffType` (id string, not an object), and `units`; `balance`
  and `usedYearToDate` are in those units (hours for most policies, days for FMLA at InfoWest).
  Convert hours to days yourself using `defaultHours` from `/meta/time_off/types`.
- `GET /employees/{id}/time_off/policies` (v1) / `/api/v1_1/...` — assigned policies.
- `GET /meta/time_off/policies` needs the "subscribe employee to policies" permission.

**Time tracking**
- `GET /time_tracking/timesheet_entries?start&end[&employeeIds=1,2]` — the workhorse. Both
  `clock` and `hour` types; `start`/`end` UTC ISO, `timezone`, `hours` (float, null while open),
  `approved`, `approvedAt`, `note`, `projectInfo{project,task}`. Dates must be within the last
  365 days. Fast even for a year (~19k rows, ~6 MB).
- `GET /timetracking/record/{id}` — legacy hour records (empty at InfoWest).
- `GET /api/v1/time-tracking/clock-entries?filter=…&page=1&pageSize=200` — the same clock
  entries plus punch GPS (`clockInLocation` / `clockOutLocation`: `latitude`, `longitude`,
  `accuracy`, `address`), `startSource` / `endSource` (`USER`/`SYSTEM`), `clockedInBy` /
  `clockedOutBy` and `createdAt` / `updatedAt`. OData `filter` on `start` (e.g.
  `start ge '2026-11-09T00:00:00Z'`), page-based (`meta.totalPages`). `page` is required: 422
  without it. Works with InfoWest's manager key; `createdAt` is when the entry was written
  (at clock-out), not the clock-in. See `infowest-instance.md`. [live, 2026-11-16]
- Other newer `/time-tracking/*` paths: `hour-entries` works (empty at InfoWest);
  `employees`, `projects`, `configurations` return 403 with a manager key; `timesheets` times
  out.
- Clock in/out, approvals, and entry store/delete are POSTs: out of scope for this skill.

**Datasets and reports**
- `GET /api/v1_2/datasets` → `employee`, `applicants`, `scheduling`.
- `GET /api/v1_2/datasets/{name}/fields?page_size=1000` → 500 employee fields with
  `parentName` (page/tab) and `entityName` (table).
- `POST /api/v1_2/datasets/{name}/field-options` `{"fields":[...]}` → valid values for
  options fields (department ids+names, status Active/Inactive).
- `POST /api/v2/datasets/{name}/data` `{"fields":[...],"filter":"...","orderBy":"...","page":1,"pageSize":1000}` → rows wrapped as `{"fields":{...}}`, `meta.totalPages`. v1 `POST /datasets/{name}` is deprecated (flat rows, `pagination` block, `showHistory`, `groupBy`, aggregations).
- `GET /custom-reports[?page&page_size]` → saved reports the key can see; `GET /custom-reports/{id}` runs one (`fields`, `data`, `aggregations`, `pagination`). Old `GET /reports/{id}` 404s for these ids.
- `POST /reports/custom?format=json[&onlyCurrent=]` `{"title":"x","fields":[...],"filters":{...}}` — deprecated but works; returns **all** employees incl. inactive; unknown/forbidden fields silently omitted.

**Metadata**
- `GET /meta/fields` (578 at InfoWest), `GET /meta/tables` (33), `GET /meta/company`,
  `GET /company_information`. `/meta/lists` and `/meta/users` need admin.

## 8. Dataset filter grammar

`POST /api/v2/datasets/{name}/data` `filter` is an OData-style string: comparison `eq ne lt le
gt ge`, membership `in (...)`, logical `and` **or** `or` (not both in one expression, → 422
`INVALID_FILTER`). Support depends on field type: `eq`/`ne` on text, numeric, date, and
single-select; ordering operators on numeric/date; `in` on single-select. Observed on InfoWest:
`status eq 'Active'` works; `jobInformationDepartment eq 'Dev Ops'` and `hireDate ge
2026-01-01` returned 422 (options fields likely want ids from field-options; dates may need
quoting). When in doubt, pull the columns and filter client-side: 407 rows is small.

The v1 dataset body uses a structured `filters` object instead (`{"match":"all","filters":[{"field":..,"operator":..,"value":..}]}`); operator names are type-specific (`includes` with a bracketed array for options). It is deprecated; prefer v2.

## 9. Webhooks

Two kinds: **global** (admin-configured in Settings > Webhooks, standard fields) and
**permissioned** (created via `POST /webhooks` by a user, scoped to that user's visible fields).
`GET /webhooks/monitor_fields` lists what can be watched; custom-table fields cannot.
Delivery is HTTPS only, JSON or form-encoded, up to 5 retries with exponential backoff over
~40 minutes. Payload: `{"employees":[{"id":..,"changedFields":[..],"fields":{..}}]}`.

Verify with `X-BambooHR-Timestamp` and `X-BambooHR-Signature`: HMAC-SHA256 over
`raw_body + timestamp` using the webhook's private key, constant-time compare. Details and
the event-based vs field-based variants: `upstream/webhooks.md`, `upstream/field-based-webhooks.md`,
`upstream/event-based-webhooks.md`. InfoWest's manager-level key gets 403 on `/webhooks`; ask an
HR admin to create one, or poll `/employees/changed`.

## 10. MCP server and Claude connector

BambooHR hosts an MCP server at `https://{subdomain}.bamboohr.com/api/mcp` (streamable HTTP,
OAuth, beta) that powers its Claude and ChatGPT connectors. An HR admin must enable the **AI
Connectors** app (Settings > Apps) and pick who may connect; access mirrors the signed-in
user's permissions. Tools cover directory/employees, fields, datasets, reports, time off,
goals, hiring, global employment, files. During beta, MCP client registration is manual (no
dynamic client registration), so Claude Code can't attach it without credentials from
BambooHR. For claude.ai users the connector is the natural path; for scripts and Claude Code,
this skill's API-key CLI is. `upstream/mcp-server.md` has the tool list and access-model notes,
which also describe the REST API's silent-permission behavior well.

## 11. Gotchas checklist

- Empty result ≠ no data. Compare requested vs returned fields; watch `_restrictedFields`.
- `hireDate`, `payRate`, compensation rows are restricted for a manager-level key at InfoWest.
- `/employees/directory` is active-only and its field set is fixed by admins.
- `/time_off/requests` needs `start` and `end`; `/time_tracking/timesheet_entries` needs both
  and only accepts the last 365 days.
- `/whos-out` `filter` takes department/division/location **ids**; the CLI filters by name
  client-side via the directory instead.
- Status spelling: `superceded`. Newer `/time-off/requests` uses upper-case statuses.
- `Content-Type: application/json` exactly, on the dataset and report POSTs.
- Three pagination styles; `page=1` on `/employees` is a 400.
- Rate limiting is 429 since 2026-09-16 (503 before; 503 now means unavailable). Retry both
  with `Retry-After`.
- Timestamps are UTC; dates are company-local (America/Denver). Timesheet entries carry the
  employee's own `timezone` (a few InfoWest entries are `America/Vancouver`: a phone set to
  Pacific, not a Canadian employee).
- Datasets include inactive employees; `/reports/custom` ignores its `onlyCurrent` for status.
- Directory shows 111 people, roster 407: 295 inactive (former staff and future hires both show
  `Inactive`).
