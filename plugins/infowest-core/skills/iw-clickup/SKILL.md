---
name: iw-clickup
description: >-
  Work in InfoWest's ClickUp workspace (MCP connector, or a REST CLI for webhooks, roles and
  exports): workspace IDs, custom fields, task types and workflows across NetOps, NOC, DevOps,
  Infrastructure and Field Ops. ALWAYS trigger for conduit or fiber footage logged in
  ClickUp: weekly dashboards, date-range pulls, drum/reel look-ups, "what did the crew log
  yesterday", footage by IT number (IIW-####). Also any other ClickUp work: tasks, time
  tracking, NOC incidents, crew workload, KEV tracking, rosters, even a simple "add a task to
  NetOps" (it carries the IDs). NOT for whether conduit is in the ground
  (iw-conduit-records) or Vetro plans (vetro-api).
compatibility: "ClickUp MCP connector (https://mcp.clickup.com/mcp); scripts/clickup.py needs CLICKUP_API_TOKEN"
---

# InfoWest ClickUp Workspace Reference

**Workspace ID:** `14300264`  
**Workspace URL:** https://app.clickup.com/14300264  
**Plan:** Enterprise (confirmed 2026-10-03) — so the Enterprise-only API endpoints work (e.g.
per-member role and last-active via `GET /v2/team/{team_id}/user/{user_id}`), with the
10,000-requests/minute API rate limit.

The primary operational spaces are **NetOps**, **NOC**, **DevOps**, and **Infrastructure**. Use the IDs below directly — no need to search for them.

---

## Workspace Map

All spaces and their IDs. For the primary operational spaces, full folder+list breakdowns are in the reference files below.

| Space | ID |
|---|---|
| NetOps | `60191500` |
| NOC | `90090114484` |
| DevOps | `26312483` |
| Infrastructure | `901310787982` |
| Field Operations | `60207338` |
| Tech Support Space | `26350757` |
| IT Services | `26336354` |
| Sales | `26282069` |
| Marketing | `26297442` |
| CSR | `26371487` |
| IW-Warehouse | `90090043122` |
| IW-Finance | `90100342639` |
| InfoWest Operations | `90133218682` |
| Construction Project Management | `90130914472` |
| BOB - Shared Docs | `90131337318` |
| FFH-NetOps | `90131347538` |
| Executive | `90131774244` |

---

## Key People (User IDs)

The full roster (IT Services, Support Ops, all installation techs, splicers, tower crew, marketing, group-assignee IDs, departed members with retained IDs, and new unconfirmed accounts) lives in `references/people.md` — read it before any people-heavy work like footage attribution, workload reports, or assigning outside the teams below. The tables here cover the highest-frequency IDs. Roster verified against the live workspace 2026-07-05.

### Leadership / Executive

| Name | ID | Email | Title |
|---|---|---|---|
| Kelly Nyberg | `32238307` | nyberg@infowest.com | President, CEO |
| Cassidy Larson | `32212987` | cbl@infowest.com | CTO |
| Jackie Dearden | `32238306` | jackie@infowest.com | Director of Operations |
| Shalaine Coleman | `57088147` | shalaine@infowest.com | Director of Infrastructure Operations |
| Ryon Bowler | `32206887` | rbowler@infowest.com | Director of Sales & Development |
| Jeff Ferrin | `32236681` | jsf@infowest.com | Director of Support Operations |
| Tyler Nelson | `32236679` | tylernelson@infowest.com | Operations Manager |
| Dusty Jimenez | `32225203` | dustyjerran@infowest.com | Project Manager (Projects/Security) |
| Frank DeJoy | `50820296` | frank@bobfiber.com | BOB Fiber |

### Network Ops

| Name | ID | Email | Title |
|---|---|---|---|
| Cody Anderson | `38515460` | cody@infowest.com | Director of Network Operations |
| Rulon Anderson | `32216903` | ruanders@infowest.com | Network Engineer |
| Jonathan VanDeberg | `32216902` | jonathanv@infowest.com | Network Admin |
| Kaden Hardy | `38519908` | kadenh@infowest.com | Network Admin |
| Trevor Forsyth | `32216911` | trevor.forsyth@infowest.com | VoIP Operations Manager |

### NOC

| Name | ID | Email | Title |
|---|---|---|---|
| James Lockwood | `32200680` | jrl@infowest.com | NOC Manager |
| Trevin Woodcox | `32216910` | trevinw@infowest.com | NOC Supervisor |
| Andrew Kruse | `44176612` | andrew.kruse@infowest.com | NOC Technician |
| Angelito Cristobal | `106151168` | angelito.cristobal@infowest.com | NOC Technician |
| Carter Robinson | `32265749` | carter@infowest.com | NOC Technician |
| Chandler Huth | `32265751` | chandlerh@infowest.com | NOC Technician |
| Dylan Mathews | `81968805` | dylan.mathews@infowest.com | NOC Technician |
| Jonattan Oguis | `99935056` | jonattan.oguis@infowest.com | NOC Technician |
| Tristen Rhinehart | `32265756` | tristenr@infowest.com | NOC Technician |
| Triston Ulii | `32265760` | triston@infowest.com | NOC Technician |
| IW NOC (shared) | `88003350` | noc@bobnoc.com | Shared NOC account |

### DevOps

| Name | ID | Email | Title |
|---|---|---|---|
| Pete Larsen | `32216909` | petelarsen@infowest.com | DevOps Manager |
| Noah Roufus | `14802261` | nroufus@infowest.com | DevOps Engineer |
| Dustin Cortez | `32206711` | dcortez@infowest.com | DevOps Engineer |
| James Paloyo | `118023700` | james.paloyo@infowest.com | DevOps Engineer |
| Wineff Gulane | `111959214` | wineff.gulane@infowest.com | DevOps Associate |
| InfoWest API | `32289444` | devops@infowest.com | Service account |

### Key Infrastructure Contacts

| Name | ID | Email | Title |
|---|---|---|---|
| Jake Stenholm | `72045508` | jacobstenholm@infowest.com | Field Operations Manager |
| Gab Tremblay | `32233080` | gab@infowest.com | Infrastructure Regional Manager South |
| Joey Santos | `57111467` | joey@infowest.com | Infrastructure Regional Manager North |
| Randon Anderson | `38528118` | randon@infowest.com | Fiber Strategy and Development |
| Mike Stapley | `32236658` | stplymk@infowest.com | Senior Fiber Splice Manager |

#### Fiber Crew Patterns

Three distinct field crews handle the majority of Fiber Install Checks tasks. Useful for assignment and workload balancing (all IDs in `references/people.md`):

- **Crew A** (upgrades, Monroe/Richfield jobs): Joey Santos (Regional Mgr North), Jake Pedersen (Field Supervisor), Bryce Tong, Jesse Thomas, Jeff Griffiths (TowerOps Lead). Often assigned as a group.
- **Crew B** (SGU residential new installs): Cory Saugstad (Team Lead), Andrew Hogan, Drew Hansen. Former members Ethan Lee and Edgar Lopez have departed — expect their IDs on historical Crew B tasks.
- **Crew C** (fiber projects/splicing/large builds): Mike Stapley (Sr. Splice Mgr), Mark Hansen (Team Lead), Ryan Cooke, Vincent Rosso, Collin Shumway. Mixed assignment.

Jeff Griffiths bridges Crews A and C. Shalaine Coleman oversees all infra ops but is not a field tech.

---

## Detailed Space Breakdowns

For the primary operational spaces, full folder/list ID details are in:
- `references/people.md` — Full people roster: all teams, installation techs, group IDs, departed members (IDs retained for historical filtering), and new unconfirmed accounts
- `references/netops-space.md` — NetOps space (ID: 60191500)
- `references/noc-space.md` — NOC space (ID: 90090114484)
- `references/devops-space.md` — DevOps space (ID: 26312483)
- `references/infrastructure-space.md` — Infrastructure space (ID: 901310787982)
- `references/warehouse-space.md` — IW-Warehouse space (ID: 90090043122): the Requisition list (purchase requests and POs), its `SagePO#` link to Intacct, ship and payment dates, and what each status means for cash
- `references/weekly-fiber-footage-report.md` — Weekly fiber footage dashboard (Randon's Friday pull, JSX artifact)
- `references/ad-hoc-footage-pull.md` — Daily / custom-range footage and materials pulls (markdown table output)
- `references/footage-extraction-patterns.md` — Shared regex catalog for footage, drums, reels, vaults, splitters, EMT, and other materials called out in crew comments

Bundled scripts:
- `scripts/footage_window.py` — Computes epoch-millisecond bounds for any date range (single day, span, or "week-of"), with days running midnight to midnight Mountain time (America/Denver), the zone crews log in. Use this instead of doing date math by hand: `python3 <skill-dir>/scripts/footage_window.py 2026-05-18 2026-05-19`. The reverse, `--from-ms <ms>...`, turns task timestamps (`date_created`, `date_closed`, `due_date`, …) into Mountain time.

Read the relevant reference file when working in that space. Don't search for IDs that are already documented.

---

## Common Workflows

### Creating a task (fastest path)

1. Identify which space/list from the reference files — skip the hierarchy search.
2. Use `clickup_create_task` with `list_id` directly.
3. Default priority: omit unless specified (don't assume "normal").
4. For assignees: use IDs from the key people table above.

### Finding tasks

- Use `clickup_search` with `keywords` + optional `filters.location.projects` (space ID) to scope the search.
- Filter by `filters.task_statuses` to narrow to active/open work.
- If you know it's in a specific list, searching within that list is faster than workspace-wide: `filters.location.subcategories: ["<list_id>"]` scopes to the list, and `filters.created_date_from` / `created_date_to` (ISO dates, e.g. `"2026-09-24"`) bound it by creation date. "Lumen tickets in NOC-IW Incidents from the last two weeks" is one call this way, where `clickup_filter_tasks` plus client-side filtering pages through the whole list.

### NOC incidents and change management

NOC has four sub-organizations (IW, FFH, AireBeam, UBB), each with its own Change-Management and Incidents list. See `references/noc-space.md` for all IDs, and for where each company's *site list* lives (the FFH and AireBeam folders keep theirs in Docs, not in the `Site` field). Don't put IW incidents in FFH lists or vice versa.

**NOC-IW Incidents uses the "Ticket" task type**, not the default "Task" type. Key fields to set when creating:
- **Severity** (required): `Critical - Multi-Area`, `High - Dispatch Now`, `Medium - Next Day`, `Low - No Impact`, or `Informational` (a carrier or backbone event where redundancy held and no subscriber lost service)
- **Network Scope**: `Distribution - Backhaul or Switch`, `Power Issue (Impacting)`, `Power Issue (Non Impacting)`, `3rd Party Carrier`, `Individual Customer`. Single-select, so a carrier failure that also drops one customer can carry only one value.
- **Customer Downtime (Hours)**: `0` when backup circuits carried the traffic; only log hours when subscribers actually lost service. Field and option IDs for `clickup_update_task` are in `references/noc-space.md`.
- **Dispatch Team**: `NOC` keeps the ticket internal. Any other value (`NetOps`, `InfraOps-SGU-CDC`, `InfraOps-RCH-BVR`, `InfraOps-OVR`, `InfraOps-Fiber-SGU`, `IT Priority Support`) **pages that team's PagerDuty on-call**. NOC-AB Incidents uses a separate `Dispatch Team - AB` field (`NOC`, `NetOps`, `TowerOps`).
- **Site**: use site code format like `NHY New Harmony Solar (NHY.NHS)` or `SGU Rio Virgin (SGU.RIO)`
- PD fields (PD STATUS, PD ASSIGNEE, PD INCIDENT, PD INCIDENT URL) are written by the n8n PagerDuty sync. Don't set them by hand.

**Dispatch Team and Severity are live controls, not labels.** ClickUp Automations on the IW and AB
incident lists call the n8n workflow *NOC-Dispatch*. Setting a non-`NOC` dispatch team creates a
PagerDuty incident, or reassigns an existing one, and pages someone. Changing Severity on a
dispatched ticket re-prioritizes the PD incident (Critical and High page at high urgency).
Writes through the MCP connector fire these automations exactly like a click in the UI. So
create tickets with `NOC` or no dispatch team unless the user has asked to dispatch, and
confirm before changing either field on someone else's ticket. A ticket created from PagerDuty
already exists in ClickUp. Search `PD INCIDENT` before you open one for a PD alert.

See `references/noc-space.md` for the full field list and how the PagerDuty sync works.

### Infrastructure — Tower Sites

Tower site issues use the `Tower Sites-[REGION] Issues` lists (STG, CDC, RCH, OVR). See `references/infrastructure-space.md` for all IDs.

Statuses: `new`, `planned`, `scheduled`, `post check`, `complete`, plus `ON HOLD` (verified 2026-09-25). STG Issues alone can have 90+ tasks, many in ON HOLD.

Key fields: Dispatch Team, Severity, projectID (e.g., `SGU.TOWERS`), Region, Site.

### Infrastructure — Fiber Builds

Fiber builds split across several lists by type:
- **Residential Drops** / **Business Drops**: individual customer connections. Statuses: `INTAKE` → `CONSTRUCTION`. Task names follow `[Address] [Type]` pattern (e.g., "123 S 400 E Aerial drop"). Task type: `Task`.
- **Fiber Install Checks** (`901321178162`): the biggest, most field-rich list in the workspace. Task type: **`Fiber Build`** (not Task). Custom ID prefix: **`IIW-`**. Auto-created by InfoWest API from Sonar jobs. Workflow tracked via `Build Drop Stage` field: Check for Availability → Drop Scheduled → Drop Complete → Bluestakes Submitted → Splice Complete → Installation Complete. Heavy time tracking usage. See `references/infrastructure-space.md` for the full 35+ custom field inventory with IDs.
- **Fiber Projects**: long-running builds (months+), 21+ typically active. Rich field set including Sonar Account, Progress bar, Fiber Drop Stage, Physical Address. Sub-tasks may have independent status workflows.
- **Backbone Builds**: core network fiber routes.

Field naming: projectID follows `[REGION].[TYPE]` (e.g., `SGU.RES.DROP`, `MON.RES.DROP`, `SGU.TOWERS`).

Build Region/Area values: `SGU`, `CDC`, `RCH`, `ANA`, `ELS`, `ENO`, `MON`, `HUR`, `TOQ`, `WAS`, `OTHER`.

See `references/infrastructure-space.md` for full field details per list.

### Footage and Materials Pulls

Two procedures, depending on what the user is asking for:

**1. Weekly Fiber Footage Report (Randon's Friday pull, JSX dashboard)** — `references/weekly-fiber-footage-report.md`

Triggers on phrases like "Build the weekly fiber footage report for [week dates]." Deliverable is a static JSX artifact with editable cells, SLACK/MISSED badges, and a `sendPrompt()` button for next week. Source is ClickUp comments plus Joey Santos's Friday Slack summary.

**2. Ad-Hoc / Daily Footage Pull (markdown table output)** — `references/ad-hoc-footage-pull.md`

Triggers on phrases like "pull footage from 5/18 to today," "what did the crew log yesterday," "footage and materials since Monday," or any request for a span shorter than a week. Output is a markdown table with submitter, IT number (IIW-####), task, region, footage, drums, and materials. Don't build a dashboard unless the user explicitly asks.

**Both procedures share:**
- The same nine crew assignee IDs (see weekly reference for the list).
- The same extraction patterns — `references/footage-extraction-patterns.md` is the single source of truth for fiber/conduit/materials parsing.
- The same date-math helper — `scripts/footage_window.py` computes ms bounds for Mountain-time days, don't do it by hand. A comment belongs to the Mountain date of its `date`, not the UTC one (after 6 pm MDT the UTC date is already tomorrow).

**Common gotchas (apply to both):**
- Search ALL 9 crew member IDs across ALL spaces — multi-space search is mandatory.
- Joey Santos's RCH residential drops are individual customer tickets; they don't aggregate. Use his Slack summary if available.
- Always check Historic Reference space for Salarno Hills (`866a2m31v`).
- Use the crew's stated totals (including waste). Tyler Buchanan reports drum usage.
- "IT number" = the task's `custom_id` field (e.g., `IIW-2004`).
- Batch parallel `clickup_get_task_comments` calls in groups of ~8 to avoid MCP timeouts.

### Time Tracking

Time tracking is heavily used on fiber build tasks.

**Total time on a task**: `clickup_get_task` — read `time_spent` (milliseconds; divide by 3,600,000 for hours).

**Per-user breakdowns** (verified working Jul 2026): `clickup_get_time_entries` with the `assignee` parameter returns other users' entries — pass specific numeric user IDs, or `'any'` for everyone. Responses include a per-task duration summary, so this is the direct path for crew hours reports; no need to parse activity comments. Scope with `start_date`/`end_date`; `'any'` over large date ranges can hit ClickUp server errors, so prefer specific IDs when you know the people. (Older versions of this skill said per-user entries were impossible — that limitation is gone.)

**Time in status** (verified working, ClickApp enabled): `clickup_get_task_time_in_status` returns how long a task spent in each status; `clickup_get_bulk_tasks_time_in_status` handles up to 100 tasks per call. Use these for MTTR on NOC incidents and intake/installation dwell-time analysis on fiber builds.

To add time: `clickup_add_time_entry` with `task_id`, `start` (YYYY-MM-DD HH:MM), and `duration` (e.g., "2h 30m").
To start a live timer: `clickup_start_time_tracking` with `task_id`.

### VoIP orders

VoIP orders live in **NetOps > VoIP** folder, broken into: Business VoIP Orders, Residential VoIP Orders, Underline VoIP Orders, Fax Orders, Disconnects/Port Outs, SMS Requests. See `references/netops-space.md`.

### Security tracking (CISA KEV, patches, incidents)

Security tracking lives in **DevOps > Security** folder (`901318018535`). Two lists:

- **CISA KEV Alerts** (`901326816218`): Auto-fed daily from CISA's Known Exploited Vulnerabilities catalog via n8n. Each task = one CVE. Triage: New → Under Review → Not Applicable (doesn't affect us) or Resolved (remediation complete).
- **Security Incidents** (`901326816220`): Cybersecurity incident tracking. Reported → Active → Resolved → Closed. Empty until needed.

**To log a security patch** (e.g., Docker vuln fix, OS update):
1. Create the task in **Server Maintenance** (`158386762`) in the SysAdmin folder
2. Set Work Type = `Security Patch` (field `60d953f9-669d-4489-a99e-aea998ecb63d`; option UUIDs in `references/devops-space.md`)
3. If it relates to a KEV alert, link the two tasks with `clickup_add_task_link` (no relationship custom field exists — task links are the mechanism, verified Jul 2026)

**To triage a KEV alert**:
1. Review the CVE in the KEV Alerts list (the `CVE ID` field, `64d97e6c-d765-4a1a-91b9-bbff226a9ac7`, holds the bare CVE number)
2. Move from New → Under Review
3. If not affected: mark Not Applicable (done)
4. If affected: create a remediation task in Server Maintenance (Work Type = Security Patch), link it to the KEV alert via `clickup_add_task_link`, close KEV alert as Resolved when fix is deployed

See `references/devops-space.md` for full status workflows, field specs, and the n8n automation details.

---

## Tips

- `clickup_search` is the best general-purpose tool when you don't know the exact list.
- `clickup_get_workspace_hierarchy` is expensive — avoid it when IDs are already in this skill.
- `clickup_get_list` by name works if you don't have the ID, but direct IDs are faster.
- Assignee resolution: use IDs from the tables above instead of calling `clickup_resolve_assignees` for known team members.
- Tags must pre-exist in the space — don't assume a tag exists before adding it.
- **Status names belong to each list.** To close a task, read the list's statuses
  (`clickup_get_list`, or `GET /v2/list/{id}`) and use the one whose `type` is `closed`; one list's
  "complete" is another's "done", and a name the list doesn't have is rejected. Types seen live
  go beyond the docs' open/custom/closed: NOC-IW Incidents also has `unstarted` ("planned") and
  `done` ("postmortem", "rejected") — `done` is finished-but-not-closed, so it isn't the one to
  close with.
- **Task types matter**: NOC-IW Incidents uses the "Ticket" type. Fiber Install Checks uses the "Fiber Build" type (custom ID prefix `IIW-`). Most Infrastructure lists use "Task". When creating tasks, match the expected type for the list.
- **projectID convention**: `[REGION].[TYPE]` (e.g., `SGU.TOWERS`, `SGU.RES.DROP`, `CDC.TOWERS`). Useful for filtering and reporting.
- **PagerDuty fields** on NOC incidents are auto-synced — read them for status, don't write them. Editing `PD INCIDENT` breaks the sync's link to the incident, and the next PD event creates a duplicate ticket.
- **Dropdown values read back as `orderindex`**: on a task, a dropdown's `value` is the option's position (`0`, `1`, …), not its name or UUID. Map it through the field's `type_config.options` (which carry `orderindex`, `name` and `id`). Writes accept the option UUID.
- **Photos/attachments**: Field techs regularly upload site photos via ClickUp mobile. Expect attachments on tower site and fiber build tasks.
- **Time tracking**: Active on fiber build tasks; field techs log hours directly. Full how-to (totals, per-user entries, time-in-status) is in the Time Tracking workflow above — don't duplicate it here.
- **Sonar integration**: Fiber Install Checks tasks are auto-created by the InfoWest API from Sonar jobs. Fields like Build Sonar Account Name, Build Sonar URL, and Build Sonar JobID link back to the billing system.
- **ClickUp Brain AI fields**: Some fields on Fiber Install Checks auto-sum values from activity comments (footage, passings). Don't overwrite these manually.
- **Security work routing**: See the Security tracking workflow above. One rule worth repeating: don't rename KEV alert tasks — the n8n feed deduplicates by CVE ID in the task name, and renames cause duplicates.
- **Inherited custom fields**: `clickup_get_custom_fields` at any scope returns ~139 fields because workspace-level fields are inherited everywhere. Filter by name for the ones you need; don't assume every returned field is meaningful for that list.
- **Timestamps are epoch-millisecond strings in UTC** (`date_created`, `date_updated`, `date_closed`, `due_date`). Convert with `python3 <skill-dir>/scripts/footage_window.py --from-ms 1791384004302 …` (Mountain time; where tzdata is missing, e.g. Windows without the tzdata package, it warns and prints UTC) rather than re-deriving a shell one-liner each session; on Linux or Git Bash, `TZ=America/Denver date -d @$((t/1000)) '+%a %F %H:%M %Z'` also works.
- **`assignees` are strings in create/update payloads**: `clickup_create_task` with `"assignees": [32200680]` fails with `Invalid parameters: [assignees.0]: Invalid input: expected string, received number`; send `["32200680"]`. The people tables above show bare numbers — quote them.

### Reporting on Fiber Jobs

When asked for stats, summaries, or reports on fiber jobs:

1. **Use `clickup_filter_tasks`** with `list_ids` for bulk data. Paginate with `page` (0-indexed, 100 tasks per page). Include `include_closed: true` for historical data.
2. **Tag-based analysis**: Tags on Fiber Install Checks reliably indicate job type (new install vs upgrade vs transfer, residential vs business). Parse tags from task results.
3. **Assignee-based analysis**: The assignee list reveals crew patterns and workload distribution. See Fiber Crew Patterns above.
4. **Due date for completion timing**: Completed tasks usually have `due_date` set to the actual completion date (field techs set it when scheduling). Use this for throughput analysis.
5. **Dwell-time analysis**: `clickup_get_bulk_tasks_time_in_status` (up to 100 task IDs per call, custom IDs like `IIW-2004` accepted) returns per-status elapsed time. Use it to answer "how long do tasks sit in intake" or MTTR-style questions instead of reconstructing timelines from activity.
6. **Passings data is NOT in ClickUp.** Planned Passings, Current Passings, Fiber Passings, and Conduit/Strand Passings fields exist on Fiber Install Checks but are almost never populated. For passings data, direct the user to Sonar or Vetro.
7. **Stale intake tasks**: Some tasks sit in `intake` status for months (IIW-135, IIW-136 date back to the earliest tasks). These may be stalled projects, waiting on external factors, or just need cleanup.
8. **Subdivision batches**: Large builds (Firelight, Suniva Way) create clusters of tasks. Group by address pattern for cleaner reporting.
9. **Weekly fiber footage report**: For the weekly conduit/fiber footage dashboard (Randon Anderson's report), use the dedicated procedure in `references/weekly-fiber-footage-report.md`. This extracts footage from task comments across all spaces — different from the filter-based reporting above.

---

## MCP Capabilities & Limitations

What the ClickUp MCP connector can and cannot do. Important context for choosing the right approach.

### What works well via MCP

- **CRUD on tasks**: Create, read, update tasks. Set custom fields, assignees, statuses, priorities, dates.
- **Search**: `clickup_search` searches across the whole workspace (tasks, docs, attachments, etc.).
- **Comments**: Read task comments via `clickup_get_task_comments`. Useful for pulling field tech notes, materials logs, and ticket updates.
- **Time tracking (full)**: Add manual entries, start/stop timers, read total `time_spent` from task objects, and pull per-user entries via `clickup_get_time_entries` with the `assignee` parameter (see Time Tracking workflow). Time-in-status queries work too — the ClickApp is enabled.
- **Custom fields**: Read and write any custom field by ID, including fields that Brain AI populates (you're reading Brain's computed output, which is fine).
- **Task relationships**: `clickup_add_task_link` / `clickup_remove_task_link` for linking (used for KEV → remediation), and `clickup_add_task_dependency` / `clickup_remove_task_dependency` for blocking/waiting-on.
- **Docs, chat, reminders, merge**: The connector also exposes ClickUp Docs (create/read/update documents and pages), chat channels (read/send/schedule messages), personal reminders, and `clickup_merge_tasks` for consolidating duplicates. Lightly used at InfoWest so far, but available.
- **Triggering existing automations indirectly**: Creating a task, changing a status, or updating a custom field via the MCP will fire any ClickUp Automations watching for those events. This is powerful, you can build MCP workflows that deliberately trigger automation chains already configured in the ClickUp UI.

### What does NOT work via MCP (or the ClickUp API generally)

- **Creating custom fields**: The MCP only exposes `clickup_get_custom_fields` (read-only). You cannot create new dropdown fields, text fields, relationship fields, or any other custom field type via the MCP or ClickUp API. Custom field creation and status customization must be done in the ClickUp UI.
- **ClickUp Brain AI**: No API endpoints exist for Brain. You cannot trigger Brain to re-evaluate an AI custom field, generate a summary, or invoke Brain prompts programmatically. The AI auto-sum fields (Build Fiber Footage, Build Conduit Total, Conduit/Strand Passings, Fiber Passings) run on ClickUp's internal triggers only.
- **Automations management**: Cannot create, list, edit, or delete Automations via the API. Automations are UI-only configuration. You can only *trigger* them indirectly by performing the actions they watch for. To find out what an automation does, look for an n8n workflow listening for it. An automation's "Call webhook" action POSTs `{"payload": <task object>, "trigger_id": "<automation uuid>"}`, and n8n workflows route on `trigger_id` (see NOC-Dispatch in `references/noc-space.md`).
- **Webhooks**: Can be created via the ClickUp REST API directly, but not through the MCP connector. If you need event-driven workflows, use n8n or the direct API (below) to set up webhooks.
- **Native checklists**: The connector has no checklist create/update tool, and `clickup_get_task` with `include: ["checklists"]` returns only ClickUp's native checklists — a `- [ ]` list in the description is not one. Native checklists are REST-only (`<skill-dir>/scripts/clickup.py request POST /task/{id}/checklist …`); the markdown pattern below covers most needs.

### Workaround patterns

**Reading Brain field values**: Just use `clickup_get_task` — Brain-populated fields show up as regular custom field values. No special handling needed.

**Feeding data to Brain**: If Brain's AI prompt triggers on new comments (like the footage/passings auto-sum fields), posting a comment with the right keywords via `clickup_create_task_comment` (if available) or via n8n/API could cause Brain to re-calculate. Unreliable, though, since Brain's trigger timing isn't documented.

**Checklists as markdown**: Keep task checklists as `- [ ]` / `- [x]` lists in `markdown_description`. Read with `clickup_get_task` and `include: ["description"]`, tick items by rewriting the whole description with `clickup_update_task` (`markdown_description`), then read it back to confirm — the update replaces the description, so a partial rewrite loses the rest. A pasted ClickUp link of the form `https://infowest.clickup.com/t/<team_id>/<task_id>` carries the task id in its last segment; the `app.clickup.com/t/<task_id>` form has no team segment.

**Replacing Brain logic with Claude**: For the auto-sum fields, Claude can do the same work more reliably:
1. Pull comments with `clickup_get_task_comments`
2. Parse footage/passings values using `references/footage-extraction-patterns.md`
3. Write the result to the target custom field via `clickup_update_task` with the field ID

This bypasses Brain entirely and gives on-demand control, which beats waiting for Brain's undocumented trigger timing.

---

## Direct API (`scripts/clickup.py`)

Use the MCP connector first: it acts as the signed-in user and covers almost everything above.
Reach for the bundled REST v2 CLI when the connector isn't connected, or for what it can't do:
webhooks, member roles and last-active dates (Enterprise-only endpoint), seat counts, every
task in a list paged to the end, or a scripted run that must act as a service user.

```bash
python3 <skill-dir>/scripts/clickup.py whoami                     # whose token, which workspaces
python3 <skill-dir>/scripts/clickup.py task IIW-2004              # custom ids work
python3 <skill-dir>/scripts/clickup.py tasks <list_id> --include-closed --updated-since 2026-09-01 --json
python3 <skill-dir>/scripts/clickup.py statuses <list_id>         # names and types (open/custom/closed)
python3 <skill-dir>/scripts/clickup.py members --roles            # role, custom role, last active
python3 <skill-dir>/scripts/clickup.py webhooks                   # secrets redacted
python3 <skill-dir>/scripts/clickup.py get /team/14300264/seats   # any GET
python3 <skill-dir>/scripts/clickup.py create-task <list_id> --name "..." --description "markdown" --yes
python3 <skill-dir>/scripts/clickup.py close IIW-2004 --comment "what was done" --yes
```

- **Auth**: `CLICKUP_API_TOKEN` in `~/.config/infowest/.env` — a personal token (`pk_…`, avatar
  → Settings → Apps → API Token), sent as `Authorization: pk_…` with no "Bearer". ClickUp tokens
  can't be scoped: the token has every right of its user, and every write shows as that user.
  For automations, use a dedicated service user's token rather than a person's, so it survives
  staff changes. `CLICKUP_TEAM_ID` overrides the workspace (default `14300264`).
- **Writes are dry runs until `--yes`** — create-task, comment, close and `request` print what
  they would send. There's no dedicated delete command (`request DELETE …` still exists for
  the rare case); prefer deleting in the UI, where trash is recoverable.
- **Paging**: list tasks come 100 a page; `tasks` follows `last_page` to the end, so counts are
  complete. Closed tasks and subtasks are excluded unless asked for.
- **Webhooks** list only the ones created by the token's own user — ClickUp's rule — so an empty
  list from a person's token doesn't mean the workspace has none. Check `health.status`: ClickUp
  suspends a webhook after repeated delivery failures, and a suspended one silently stops firing.
- **Space and folder IDs aren't list IDs.** The workspace map's IDs are spaces; `/list/{id}` with
  a space ID answers `401 "Team not authorized"` (`OAUTH_027`) or `404 "List not found"`, which
  reads like a token problem but isn't. List IDs are in the `references/*-space.md` files.
- **Clearing values** (learned in the n8n PagerDuty sync): an empty value doesn't clear a custom
  field. `DELETE /task/{id}/field/{field_id}` does. To clear native priority, send
  `PUT /task/{id}` with `{"priority": null}`. n8n's ClickUp node treats a null priority as "no
  change". Priority integers: 1 Urgent, 2 High, 3 Normal, 4 Low.
- **Create with custom fields in one call**: `POST /list/{id}/task` accepts
  `custom_fields: [{"id", "value"}]` in the body. Use this when a field must exist from the start,
  such as a correlation ID another system searches for. If a follow-up set-field call fails, the
  task is left half-written. A `url` field rejects an empty string with `400 FIELD_010 "Value is
  not a valid URL"`, so leave it out instead. An empty `name` fails with `INPUT_005`.
- **Finding a task by custom-field value**: list tasks with
  `custom_fields=[{"field_id":"<id>","operator":"=","value":"<v>"}]` (URL-encoded JSON). Nothing
  makes the value unique, so expect more than one match.
- **Members vs seats**: `members` lists everyone in the workspace, guests included; `/seats`
  counts paid seats, and the two needn't match (live: more guests listed than guest seats filled).
  For "who has access", use the member list, not the seat count.
