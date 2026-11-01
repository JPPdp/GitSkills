---
name: pagerduty-api
description: >-
  Work with InfoWest's PagerDuty through bundled CLIs and the REST and Events APIs: open
  incidents, who's on call, timelines, ack / resolve / reassign / re-prioritize, plus config —
  create or edit services, escalation policies, schedules and rotations, overrides,
  integrations, maintenance windows (all dry-run by default). Covers how PD is used: Icinga and
  LibreNMS pages to the NOC, ClickUp dispatch to IW and AireBeam crews via the NOC-Dispatch and
  pagerduty-clickup-sync n8n workflows, UBB and FFH services. Use whenever the user mentions
  PagerDuty or PD, on-call, paging a team, a PD webhook or PD STATUS field. NOT for Icinga
  alert state (icinga-api).
---

# PagerDuty API

PagerDuty does two jobs at InfoWest. Monitoring (Icinga, LibreNMS, UBB's Dude, email) pages the
NOC and on-call engineers directly. The NOC also dispatches field and NetOps crews from ClickUp,
which two n8n workflows mirror into PD incidents and back. The same account carries Utah
Broadband, AireBeam and Fiber Fast Homes services. `references/infowest-instance.md` maps every
service to its source and team.

## Which reference to read

| Task | Read |
|---|---|
| Any lookup or incident change | `scripts/pd.py` (below) |
| Creating or changing services, EPs, schedules, overrides, integrations, maintenance windows | `scripts/pd_admin.py` (below) |
| Raw REST calls from other code (n8n, scripts): auth, paging, error codes, endpoints | `references/rest-api.md` |
| Sending alerts from a script or monitor (`events.pagerduty.com`) | `references/events-api.md` |
| Which service/EP is which team; the n8n sync workflows; webhook payloads; testing writes | `references/infowest-instance.md` |

## pd.py

`PAGERDUTY_API_TOKEN` in `~/.config/infowest/.env` (auto-loaded). Run `python3 scripts/pd.py -h`
for every flag.

```bash
python3 scripts/pd.py open                              # triggered + acknowledged, all time, newest first
python3 scripts/pd.py open --service "Icinga NetOps"    # names resolve live; IDs work too
python3 scripts/pd.py oncall InfraOps-OVR               # every escalation level, with shift end
python3 scripts/pd.py incident 391540 --log --notes     # incident number or Q... ID
python3 scripts/pd.py incidents --service PTXB3OP --all-time --limit 20
python3 scripts/pd.py services          # also: eps, priorities, schedules, webhooks
python3 scripts/pd.py get /oncalls --params escalation_policy_ids[]=POV027D --all   # raw passthrough
```

Summary lines by default; `--json` gives the raw API objects. Paging follows `more` and stops
with a clear message at PD's 10,000-row window, so narrow with `--since`/`--until` or
`--service` when it does. `incidents` stops at `--limit` (default 100) and warns on stderr when
more exist. PD's `/incidents` only covers the last month unless asked otherwise: `open` sends
`date_range=all` by default (unless you give `--since`/`--until`), while `incidents` needs
`--all-time` for anything older. Times need a UTC offset (see below). `oncall` and `reassign`
take a service or EP name fragment. A fragment like `NetOps` matches several teams (IW,
AireBeam, FFH, UBB): `oncall` shows them all, `reassign` refuses and lists the IDs.

## Writes page people

`ack`, `resolve`, `note`, `reassign`, `priority`, `create`, and raw `post`/`put`/`delete` print
the current incident and the exact request, then stop. Show that to the user and add `--yes`
only after they agree. Creating or reassigning an incident pages real people, often a field crew
after hours, and resolving one stops the page.

- The installed token is a **user** token. Writes act as that user and need no `From` header.
  Pass `--from <PD login email>` only with an account-level token (PD then returns 2011/1008
  without it).
- A resolved incident is final. PD rejects reopen, re-resolve and reassign with 400 code
  2001, and pd.py refuses those up front. To re-dispatch, create a new incident. Notes, title
  and priority changes on a resolved incident are still accepted.
- Dispatched incidents should change through ClickUp, not PD. NOC-Dispatch treats the ClickUp
  task as the source of truth: changing Dispatch Team or Severity there reassigns or
  re-prioritizes the incident. A change made only in PD reaches ClickUp through
  pagerduty-clickup-sync, but the two can fight. Read `references/infowest-instance.md` first.
- To try a write, use a scratch service, never a team's
  (`references/infowest-instance.md` § Testing writes).

## pd_admin.py (configuration)

Same token, same dry-run rule. `python3 scripts/pd_admin.py -h` lists every action.

```bash
python3 scripts/pd_admin.py ep show POV027D                  # levels, targets, services using it
python3 scripts/pd_admin.py ep add-level <EP> --level "schedule:NOC,user:a@example.com" --at 2 --delay 15
python3 scripts/pd_admin.py schedule show "InfoWest-NetOps" --until 2026-11-20T00:00:00-07:00
python3 scripts/pd_admin.py override add "InfoWest-NetOps" --user a@example.com \
    --start 2026-11-10T18:00:00-07:00 --end 2026-11-11T06:00:00-07:00
python3 scripts/pd_admin.py maint create --service "Icinga NetOps" --start ... --end ... --description "core upgrade"
python3 scripts/pd_admin.py service create --name "IW-Example-Dispatch" --ep <EP> \
    --urgency support-hours --hours 07:00-17:30 --days daily      # dispatch pattern, with morning bump
python3 scripts/pd_admin.py service update <svc> --hours 07:00-17:30   # change only the window
```

- `pd.py oncall` (PD's `/oncalls`) can lag a new override by a few seconds, while
  `schedule show` renders it at once. Check there before deciding an override failed.
- Times need a UTC offset. PD reads a naive time as UTC, which puts it 6–7 hours off for
  Utah, so both CLIs reject naive times (pd.py's `--since`/`--until` too). Use `-07:00` (MST)
  or `-06:00` (MDT).
- `override add --yes` checks each override's own `status` in PD's reply, not just the HTTP
  code, and exits non-zero with PD's reason (an overlap, say) when one wasn't created.
- PD replaces an EP's levels and a schedule's layers wholesale. The CLI reads the current
  object, edits one level or layer, and sends all of it back. A layer edit recomputes that
  rotation from its start, so who is on call now can change. Check `schedule show` after.
  For a one-off swap, an override is safer than a layer edit.
- `--urgency support-hours` is the dispatch pattern: high urgency inside the hours, low
  outside, plus a "morning bump" that raises still-open low incidents to high when support
  hours start (`--no-morning-bump` turns it off). `service show` prints the whole setup.
  Changing the window or bump re-sends the rule, hours and actions together, because PD
  rejects a partial change.
- NOC-NEW (NOC level 1) is a shift-based (v3) schedule. `schedule show` reads it through PD's v3
  API and lists its shifts; editing it, its overrides, or adding it to an EP level goes through
  the web UI, and the CLI says so instead of failing on PD's 3005 error. The shifts come from
  `/oncalls`, so a window is at most 3 months, and with `--json` they are in an added `oncalls`
  list (`user`, `user_id`, `start`, `end`) rather than PD's `final_schedule`. `pd.py schedules`
  lists both kinds and tags the shift-based ones `(v3, shift-based)`.
- Delete in dependency order: service, then EP, then schedule. PD refuses with 2001 while
  something still uses the object.
- Changing or deleting a dispatch service (the CLI warns when a webhook watches it) also needs
  the hardcoded maps in both n8n workflows updated (`references/infowest-instance.md`).
- Routing keys are credentials that can page a team. `service add-integration` and
  `service integrations` mask them. Pass `--show-keys` only when the user needs the key, and
  keep it out of files and commits.

## Common asks

- **What's open / what's paging:** `open`, scoped with `--service`. Most open incidents are
  long-acknowledged monitoring alerts on Icinga NetOps and UBB-NetOps, not dispatches, and
  most are over a month old: `open` covers all time for that reason, and
  `incidents --status ...` without `--all-time` would miss them.
- **Who's on call for a team:** `oncall <team>`. Report every level. L1 can list several people
  when a schedule has overlapping layers. "nobody on call" means an incident on that policy
  would fail (code 1015).
- **Find the ClickUp ticket for an incident:** NOC-Dispatch sets `incident_key` to the ClickUp
  task ID (`incident` shows it). Monitoring and PD-native incidents have no key there; search
  ClickUp's `PD INCIDENT` field for the PD incident ID instead.
- **Why did the sync do X:** read the workflow notes in `references/infowest-instance.md`, then
  the executions in n8n (n8n-api skill).
