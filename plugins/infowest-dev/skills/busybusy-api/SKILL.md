---
name: busybusy-api
description: >-
  Query InfoWest's busybusy (GPS time tracking for field crews) read-only through a stdlib Python
  CLI, or build on its REST API at api.busybusy.io: members, projects, cost codes, time entries,
  breaks, progress quantities, net worked hours, who's clocked in, and clock-in locations. Use whenever the user mentions
  busybusy or busy busy, crew time cards, field hours by project, clock-in GPS or location checks,
  reconciling busybusy hours against BambooHR or payroll, or the BusyBusy to BambooHR n8n workflow,
  even without "API". NOT for creating or importing projects (busybusy-projects), BambooHR
  timesheets (bamboohr-api), or n8n mechanics (n8n-api).
---

# busybusy API (read-only)

busybusy is the GPS time clock InfoWest's Infrastructure Ops crews have used since July 2026
(they clock in there instead of BambooHR). Query it through the bundled CLI, and use the
references when writing your own integration. Reads only by design: no clock-ins, edits,
approvals, or deletes, even though any key can write. Creating or editing projects in bulk is a
CSV import: the `busybusy-projects` skill (infowest-osp).

busybusy publishes no public API docs; the vendor shares them privately on request. What this
skill knows comes from InfoWest's production n8n integration, field shapes observed in its
executions, and unauthenticated probing of the API. Each fact in `references/api-guide.md` is
marked by how it was verified, so you can tell observed behavior from inference.

## The iw-mcp busybusy MCP Server

A read-only busybusy MCP Server on InfoWest's Gateway (iw-mcp, `/mcp/busybusy`) was built under
devops/iw-mcp#128 (decisions in its ADR 0009) and has been live since 2026-11-20
(devops/iw-mcp#179). People without a key use it from claude.ai as the `IW-BusyBusy`
connector: tools for members, projects, net hours, time entries, who's clocked in and
progress quantities, implementing the time rules below. It runs only on the
Gateway's prod-only Finance stack, because the key is admin-equivalent: there is no staging copy.
Access is through Authentik groups that people are added to directly: `iw-mcp-busybusy` for those
tools, and `iw-mcp-busybusy-locations` (nested under it) for clock-in GPS, with coordinates
rounded to 3 decimal places. The server sends only GETs to an allowlist of resources, never
`api-key`, and leaves out PINs, phones and wage or cost fields.
This CLI stays the tool for scripts, raw resources, and anything the server's tools don't cover.
For example, the server's `progress_quantities` sums each project and cost code without the
entries' Notes, so its totals include lines the Intacct import skips (noted `COSTED` or
`OLD STOCK`): reconcile progress against Intacct with this CLI.
The Gateway's own key (`iw-mcp`) belongs to it alone; never reuse it here.

## Setup

Auto-loaded from `~/.config/infowest/.env` (exported vars win):

```bash
# sent as the `api-key` header
BUSYBUSY_API_KEY=...
# optional, default https://api.busybusy.io
BUSYBUSY_API_URL=
# optional, default 3.2 (sent as ?_version=)
BUSYBUSY_API_VERSION=
```

Keys are **Integration Keys**, created at busybusy > Settings > API Keys
(`https://app.busybusy.io/settings/api-keys`; admin-level positions only, shown once). A key is
an org-level object with no scope of its own. Every admin sees it in Settings > API Keys, all
but its value, though `GET api-key` returns the value to any key (see below). Its record names
only who created it (see `api-key` in `references/api-guide.md`). The production key is held in
n8n, which can't read secrets back, so make your own instead of copying it. A 401 means a
missing or bad key, or the wrong header name: the web app's own `key-authorization` header
rejects Integration Keys, so a key you just created that 401s is almost always being sent in the
wrong header.

## Usage

Run the CLI by its full path under this skill's base directory (shown when the skill loads):

```bash
python3 <skill-dir>/scripts/busybusy.py <command> [options]
```

Default output is a table of curated columns; `--all-columns` shows every field, `--json` raw
JSON, `--csv` a spreadsheet export. Row counts go to stderr. `--member` accepts a member id,
email, username, member number, or a name substring; ambiguous names list the candidates.

```bash
busybusy.py members                                   # active members (archived_on null)
busybusy.py members --include-archived --search 101   # incl. archived; substring over name/email/number
busybusy.py projects --search "BEAD"                  # active projects
busybusy.py time-entries                              # last 7 days by org-local work date
busybusy.py time-entries --start 2026-09-28 --end 2026-10-04 --summary   # net hours per member
busybusy.py time-entries --start 2026-10-01 --by-day --member jdoe@infowest.com
busybusy.py time-entries --open                       # entries with no clock-out in the window
busybusy.py time-entries --start 2026-10-06 --end 2026-10-06 --locations   # + start/end lat/lon
busybusy.py breaks --start 2026-10-06                 # breaks, paid and unpaid
busybusy.py clocked-in                                # open entries, incl. forgotten clock-outs (--days 7)
busybusy.py list cost-code                            # all pages of any resource
busybusy.py list member-location -q id=<location-uuid> --json
busybusy.py list project-info -q project_id=<project-uuid> --json   # site lat/lon, radius, Project #
busybusy.py list project-cost-code-quantity -q '_gte[assigned_on]=1791158400' --json   # progress quantities
busybusy.py get time-entry -q page_size=5 --json      # one raw page; envelope to stderr
```

`-q` takes `KEY=VALUE`; `null` becomes busybusy's `_-NULL-_` token. Comparison and sort
filters use bracket keys: `-q '_gte[updated_on]=1759300000' -q '_asc[]=updated_on'`.

## How time works (the part integrations get wrong)

- **Entry and break times are already local wall clock.** `start_time`/`end_time` are
  org-local times encoded as epoch seconds: read them as UTC and you get the local time.
  Don't add the entry's `offset` (that shifts them six or seven hours a second time) and
  don't convert with a client timezone. The CLI's `start_local`/`date` columns are computed
  this way. Server timestamps (`created_on`, `updated_on`, location `time_gmt`) are true UTC.
- **Net hours = (end − start) − closed unpaid breaks.** Only breaks with `paid_break: false`
  and an `end_time` are deducted; paid breaks are worked time. The CLI merges overlapping
  breaks so a double-logged break isn't subtracted twice.
- **Shifts split at local midnight**, as the production sync does: each day gets the hours
  worked on it, and a break comes off the day it was taken. `--by-day` and `--summary` count
  only the in-range part of a shift that crosses either end of the range (a night shift
  begun the evening before `--start` contributes its after-midnight hours). The plain entry
  list shows each entry's full hours under its start date.
- **Open entries have no `end_time`.** They have no hours yet. The CLI leaves them blank and
  excludes them from `--summary` and `--by-day`, with a stderr count. `clocked-in` looks back
  7 days by default (`--days N`) so forgotten clock-outs show up too.
- **"Today" is America/Denver**, whatever the machine's timezone (fixed UTC-7 if the OS has
  no tz database, e.g. Windows without the `tzdata` package).
- **Filter on `updated_on`, then clamp by local date.** The production sync pulls
  `_gte[updated_on]` windows, and the CLI does the same: an entry worked on or after a date
  can't have been last updated before it, so nothing is missed. Entries edited later for
  earlier days are dropped by the clamp. Filtering on `start_time` server-side is unverified.
- **Deleted and archived rows come back unless you filter.** Use `deleted_on=null` on entries
  and breaks, and `archived_on=null` on members and projects. Archived members still own old
  entries, which is why the CLI's member lookup includes them.

## Clock-in locations

**The REST API does return clock-in and clock-out GPS**, just not on the entry itself, which is
why it's easy to conclude it doesn't. It also returns each project's site: `project-info` (one
row per project, joined on `project_id`) has `latitude`, `longitude`, `location_radius`
(meters) and the address. What it doesn't return is busybusy's own geofence flags (punches
outside a project's location, and their review status), which are Zapier-only (see
`references/api-guide.md`). So "was this person at the job?" means comparing the clock-in point
to the project's `project-info` coordinates yourself, not reading a flag.

Many projects have no coordinates. When one has none, fall back to its top-level parent's
(`root_project_id`), and report entries on projects with neither as "no site to
compare" rather than as exceptions. On 2026-11-16, 436 of 665 active projects had
coordinates, but only 15 of the 78 projects with time in the previous 14 days did (20 counting
the parent fallback). [live]

Time entries and breaks carry `start_location_id` / `end_location_id`, which resolve one-to-one
through `member-location?id=<uuid>` to `latitude`, `longitude` and `horizontal_accuracy`
(meters). `time-entries --locations` does the lookups (one request per id, cached). Before
comparing clock-ins against the office or job sites:

- **Audit each member's first and last entry of the day, not every entry.** A project or
  cost-code switch opens a new entry without a new GPS fix, so most location-less entries are
  mid-shift switches (38 of 54 on a sampled day), not missing clock-ins.
- **A real clock-in with no location** usually means the web app (no GPS) or a member with
  `time_location_required` off; `distant_location_flagging_disabled` on a member means busybusy
  won't flag far-away punches for them.
- **Weigh accuracy.** Most fixes are within ~5 m, but some are 100 m+; treat a distance smaller
  than the accuracy as a match.
- **Compare times in the same frame.** A location's `time_gmt` is true UTC and its
  `time_local` is the org-local clock, which lines up with the entry's `start_time`/`end_time`
  (those are already local; see "How time works"). Match locations to entries by id; if you
  compare times, use `time_local`.

## Writing your own integration

Read `references/api-guide.md` first: base URL and auth, the response envelope, paging through
the absolute `next` URL, query syntax, record fields for each resource, the routes that exist,
and errors. Then `references/infowest-instance.md` for InfoWest's org: the BusyBusy to BambooHR
n8n workflow (how members are matched to BambooHR employees and when hours post), data volumes,
org settings (no automatic breaks, supervisor signatures off), and project conventions.

Check what the REST API can't give you before designing around it. Overtime splits, the
daily time-accuracy answers and each project's Project # (the Sage project ID) come from the
separate payroll export (`export.busybusy.io`, CSV, same key); the Project # is also
`project-info.number`. busybusy's geofence flags,
sign-off reasons and entry change log are only in its Zapier app, and signature images aren't
available at all. `api-guide.md` covers both.

Budgets (hours, cost, progress), time off and the equipment catalog have their own routes;
see "Budgets, time off and catalogs" in `api-guide.md`. A delta pull filtered on
`deleted_on=null` never sees deletions, so a sync that must drop deleted entries downstream
needs a second pull for them (see "Writing a sync").

Minimal request in any language: HTTPS GET `https://api.busybusy.io/<resource>?_version=3.2`
with header `api-key: <key>`, follow `next` until it's absent, retry 429/503 honoring
`Retry-After`. Reuse `_load_infowest_env()` from the CLI verbatim so credentials come from the
shared env file.

## Privacy

Member records hold names, emails, phone numbers, and PIN codes; location records are where
people were. Prefer aggregates (`--summary`, counts per project) in anything shared, keep
`pin_code` and phone out of output (the curated columns omit them, `--all-columns` doesn't),
and never commit exports. Treat a location comparison as HR data: report exceptions to the
manager who asked, not to a channel.

`GET api-key` returns every Integration Key in the org **with its secret value**, readable by
any key. The CLI redacts any `key` field it prints, whatever the path; code of your own that
touches it should too, and nothing should log it.
