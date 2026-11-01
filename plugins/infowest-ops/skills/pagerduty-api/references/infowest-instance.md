# InfoWest's PagerDuty setup

**Source and date:** the workflow notes come from the n8n code (n8n repo
`workflows-main/noc-dispatch/` and `workflows-main/pagerduty-clickup-sync/`). Every ID, name and
priority below was **verified against the live account on 2026-11-08** (`pd.py services`, `eps`,
`priorities`, `webhooks`). When you re-confirm, update the date. When the API disagrees, fix this
file and tell the user, because the n8n maps are then wrong too.

## All services

The account is shared across InfoWest, UBB, AireBeam and FFH. Teams (the PD feature) aren't on
the plan, so services and escalation policies are the only way to scope. `pd.py services` gives
live status. "Disabled" services take no events; the others page.

| Group | Service | ID | Escalation policy | Fed by (integration) |
|---|---|---|---|---|
| IW monitoring | Icinga NetOps | `PTH2ZTR` | InfoWest-NOC Escalation `P1TKEUG` | Icinga NetOps, LibreNMS NetOps |
| IW monitoring | InfoWest-DevOps | `PFEW083` | InfoWest-DevOps Escalation `PPNMX12` | Icinga |
| IW monitoring | Instaproofs Service | `P83NG3F` | Instaproofs Escalation `PXPGBQX` | Nagios |
| IW escalation | VoIP Escalation Support | `PDCBZI1` | VoIP Escalation Policy `PHLBABY` | email, Events API v2 |
| IW escalation | InfoWest Priority Support | `PHF7QON` | Priority Support `PT8T9QY` | email, NOC-Dispatch |
| IW dispatch | the five IW dispatch services | see next table | | NOC-Dispatch (REST) |
| AB dispatch | the two AireBeam dispatch services | see next table | | NOC-Dispatch (REST) |
| AB monitoring | AireBeam-noc-alerts | `PCPP6WX` | AireBeam-noc-alerts-ep `PL87L0B` | email |
| UBB | UBB-NetOps | `PMVS05M` | UBB-NetOps Escalation `P6UFISD` | "UBB Dude Alerts" email; urgency from alert severity |
| FFH | FFH - IWNOC | `PHEGMLS` | FFH-IWNOC-ep `PDL683V` | LibreNMS, Icinga, email |
| FFH | FFH - NetOps | `PORIWU1` | Fiber Fast Homes `PTESW6D` | FFH-LibreNMS |
| Other | Default Mobilization | `PLLKUJP` | Default Mobilization EP `PH4D30P` | none (manual) |
| Disabled | InfoWest-NetOps `PMTBUOG`, Icinga TowerOps `PW1MFMC`, TowerOps `PI4CAEY`, LibreNMS AireBeam `PSLBW42`, AireBeam-engineering-email `P5ZFJ0Q`, AireBeam-TowerOps-email `PY1TSRZ` | | | legacy |

Monitoring services use constant high urgency. The dispatch services' urgency setup is
covered under "Severity → priority / urgency" below. The dispatch services also carry an "Integromat" (Make) integration;
NOC-Dispatch calls the REST API and doesn't use it.

## Dispatch teams → PD objects

One PD service and one escalation policy per dispatch team. The ClickUp task's list picks the
company: tasks on list `900900805389` are AireBeam and use the "Dispatch Team - AB" field. NOC-Dispatch
treats any other list as InfoWest ("Dispatch Team" field). pagerduty-clickup-sync creates new
IW tasks on list `900900568039`.

| Company | Dispatch Team (ClickUp) | PD service | Escalation policy |
|---|---|---|---|
| InfoWest | NetOps | `PTXB3OP` | `POV027D` |
| InfoWest | InfraOps-SGU-CDC | `PY2JJU9` | `PDT33BB` |
| InfoWest | InfraOps-RCH-BVR | `P0GM5VU` | `PN7DE8U` |
| InfoWest | InfraOps-OVR | `PG3K53O` | `PTEHZY5` |
| InfoWest | InfraOps-Fiber-SGU | `PFMVGYP` | `PQC5H2N` |
| InfoWest | IT Priority Support | `PHF7QON` | `PT8T9QY` |
| AireBeam | NetOps | `P5UEBOT` | `PP25LKS` |
| AireBeam | TowerOps | `PWLME4J` | `PAQG0BU` |

"NOC" is also a Dispatch Team value. It means "keep it an internal NOC ticket": no PD incident
is created, and pulling a dispatched task back to NOC resolves its incident.

## Escalation levels (InfoWest NOC and NetOps)

Verified 2026-11-18 with `pd_admin.py ep show` and `schedule show`. Weekly rotations hand over
**Monday 08:00 America/Denver**.

| Escalation policy | L1 | L2 | L3 | L4 |
|---|---|---|---|---|
| InfoWest-NOC Escalation `P1TKEUG` (loops 5) | NOC-NEW `PC6FKW3`: shift-based (v3), whoever is on NOC shift | InfoWest-NetOps `PDFM2X8`: weekly rotation of NetOps staff | NetOps - Escalation `PAKIANT`: the NOC manager and the Director of Network Operations, alternating weekly | one person, as a direct user |
| InfoWest-NetOps Dispatch-ep `POV027D` (loops 0) | InfoWest-NetOps `PDFM2X8` | NOC manager (direct user) | Director of Network Operations (direct user) | the same L4 person (direct user) |

NOC-NEW also sits on VoIP Escalation Policy, Tower Ops Escalation, AireBeam-noc-alerts-ep and
FFH-IWNOC-ep. Direct-user levels never rotate, so `/oncalls` returns them with no start or end.
The classic schedule named `NOC` (`PPG9KQ8`) is on no escalation policy (2026-11-18), so it is
not the NOC rotation: NOC-NEW is.

**iw-sched reads this too.** The scheduling app (iw-sched.infowest.com) syncs `/oncalls` for
its mapped InfoWest policies every 5 minutes with its own read-only REST key, and its On-Call
page (`/on-call`) is the readable who's-on-call view for people who don't use PagerDuty.
Deleting a mapped policy flags it there ("Not found in PagerDuty"); a rename is picked up.

## Severity → priority / urgency

ClickUp's Severity field drives the PD priority and urgency. pagerduty-clickup-sync matches PD's
`priority.summary` against the short forms in the second column, and those are PD's actual
priority names (verified 2026-11-08). Monitoring incidents carry no priority.

| ClickUp Severity | PD priority (short) | Priority ID | Urgency | ClickUp native priority |
|---|---|---|---|---|
| Critical - Multi-Area | CRIT | `POFEH9G` | high | Urgent |
| High - Dispatch Now | HIGH | `P86TGXT` | high | High |
| Medium - Next Day | MED | `P4X5FI3` | low | Normal |
| Low - No Impact | LOW | `P0KHF5D` | low | Low |
| Informational | INFO | `PJH3FSK` | low | (none) |

Urgency is what sets paging behavior: high-urgency incidents call or text through the
escalation policy, low-urgency ones follow each user's low-urgency rules.

**Why dispatch urgency is split this way:** CRIT and HIGH should always page. MED and lower
should wait overnight and page in the morning. Two pieces make that work. NOC-Dispatch sets
urgency explicitly on create, and an explicit urgency overrides the service's rule (off-hours
HIGH dispatches since May 2026 all came out high). The dispatch services also use support
hours with a scheduled action that raises still-open low-urgency incidents to high at
`support_hours_start`. That bump is the morning page: raising urgency on an incident puts it
back to *triggered* (even an acknowledged one) and re-notifies the escalation policy, verified
2026-11-08. Checked 2026-11-08:

| Service | Support hours | Morning bump |
|---|---|---|
| IW-InfraOps-SGU-CDC, RCH-BVR, OVR; InfoWest Priority Support | 07:00–17:30 daily, America/Denver | 07:00 |
| AireBeam-NetOps, AireBeam-TowerOps | 06:00–17:30 daily, America/Phoenix | 06:00 |
| InfoWest-NetOps Dispatch | 16:55–17:45 Mon–Fri, America/Denver | 16:55 weekdays |
| IW-InfraOps-Fiber-SGU-Dispatch | none (constant high rule) | none: a MED/LOW dispatch stays low |

So a MED or lower dispatch never escalates by itself until the bump, or ever on a service
without one. To make one page now, raise its Severity in ClickUp (CRIT/HIGH sets high urgency).
Not yet observed: whether a low-urgency dispatch created during support hours waits for the
next day's bump. The bump triggers no webhook event the subscriptions include, so ClickUp
never learns that an incident now pages. Urgency rules and the bump belong to the incident's
**service**, and a Dispatch Team change only swaps the escalation policy, so a reassigned
incident keeps its original service's hours and bump.

## The sync pair (n8n)

Both workflows share the tables above as hardcoded maps (`prepare-data.js` in NOC-Dispatch,
the `Switch: Service?` node in pagerduty-clickup-sync). Adding a team or changing a service
means editing both. For deploys or execution debugging, use the n8n-api skill and each
workflow's `CLAUDE.md` in the n8n repo.

**NOC-Dispatch** (`9vr0JO2fTbRHO1TK`), ClickUp → PD. Triggered by ClickUp automations on the
NOC task lists.

- Setting a Dispatch Team (not NOC) on a task with no `PD INCIDENT` creates an incident via
  `POST /incidents`. It sets `incident_key` to the **ClickUp task ID** and writes the PD
  incident ID and URL back to the task's `PD INCIDENT` / `PD INCIDENT URL` fields.
- Both edits read the incident from PD first (since 2026-11-08, n8n repo `devops/n8n` MR !1)
  and branch on its real state, because PD's error codes can't drive it (below).
- **Dispatch Team change**: open incident → its escalation policy is reassigned (not its
  service; `PUT /incidents/{id}` with `service` would move it). Resolved incident → a new
  incident for the new team if the ClickUp task isn't closed (Postmortem counts as open).
- **Severity change**: open incident → priority always; urgency only when Severity crosses
  CRIT/HIGH ↔ MED/LOW/INFO, so a within-tier edit leaves a fired morning bump alone. Resolved
  incident → raising into CRIT/HIGH on an open task re-pages with a new incident; any other
  edit is a Slack note in #alerts-n8n and nothing is written to PD.
- Pulling a task back to NOC resolves the open incident and adds a note linking the task.
- A create that hits PD's open-incident dedup (400/2002, same `incident_key` on the same
  service: a create that reached PD but timed out and was retried) repoints the task to the
  existing incident instead of failing.
- ClickUp's Reassign and Severity automations fire only when the task has `PD STATUS` **and**
  `PD INCIDENT` set, so clearing `PD INCIDENT` on a dispatched task stops further team or
  Severity changes from reaching n8n.
- Every PD write runs as **NOC Automation** (`PYNHJSH`, `netops@infowest.com`; n8n
  credential "NOC Pagerduty acct" = that user's token), so PD logs show "by NOC Automation".
  Its role is User, it has no notification rules, and it is in no schedule or EP.
- n8n's native PagerDuty node drops PD's error body: its error output only says "Bad request -
  please check your parameters", never PD's code or `errors[]`. That is why the workflow
  branches on state instead of classifying errors; do the same in any new n8n PD logic.

**pagerduty-clickup-sync** (`L90XhL0h3gmhcIIR`), PD → ClickUp. Fed by eight v3 webhook
subscriptions, one filtered to each dispatch service (`pd.py webhooks`). Incidents on
monitoring, UBB and FFH services never reach it.

- Handled events: `incident.triggered`, `.acknowledged`, `.reassigned`, `.escalated`,
  `.delegated`, `.unacknowledged`, `.resolved`, `.reopened`, `.priority_updated`,
  `.annotated`, `.responder.added`, `.responder.replied`. These update the task's `PD STATUS`
  field, priority/Severity, or add comments. Routine side-effect events (conference bridge,
  service updated, custom fields, workflows, tasks) are silently dropped; anything else
  unknown alerts in Slack.
- It finds the ClickUp task by `incident_key` first, accepting it only if that ID is a real
  ClickUp task (Events-API incidents carry a dedup key there instead). Next it searches the
  `PD INCIDENT` field, and failing both it creates a new task. So an incident opened directly
  in PD still gets a ticket.
- `incident.priority_updated` events whose agent is `PYNHJSH` (NOC Automation) are dropped as
  NOC-Dispatch's own echoes. Priority changes by people, including through `pd.py priority`
  with a personal token, sync to ClickUp Severity, which then fires NOC-Dispatch once more
  (a same-value priority write PD ignores, so it doesn't loop).
- **Payload shape drift:** lifecycle events put the incident at `event.data`, while
  `incident.annotated` and `incident.responder.*` nest it at `event.data.incident`. Any field
  read (`id`, `title`, `html_url`, `priority.summary`, `service.id`) needs a fallback for both.
  Some of those events also lack the service ID, so the workflow fetches the incident to get it.

Practical consequence: to re-dispatch, re-prioritize, or stand down a crew, change the ClickUp
task and let NOC-Dispatch carry it to PD. Changing PD directly works, but ClickUp only learns
about it through the webhook, and the hardcoded maps must already know the service.

## Testing writes

Never test against a team's service: an incident pages its crew, and on a dispatch service
the webhook also opens a ClickUp ticket. Build a throwaway set that pages nobody, test, and
delete it. Point the EP at **NOC Automation** (`PYNHJSH`): it has no notification rules, so
its incidents notify no one. Target yourself instead only when the test is about being paged.
This was done on 2026-11-08:

```bash
python3 scripts/pd_admin.py ep create --name "ZZ Test EP" --level user:PYNHJSH --yes
python3 scripts/pd_admin.py service create --name "ZZ Test svc" --ep "ZZ Test EP" --urgency low --yes
python3 scripts/pd.py create --service "ZZ Test svc" --title "TEST - ignore" --urgency low --yes   # ... test ...
python3 scripts/pd_admin.py service delete "ZZ Test svc" --yes      # then the EP:
python3 scripts/pd_admin.py ep delete "ZZ Test EP" --yes            # PD refuses to delete anything still in use
```

To test schedules too, add `python3 scripts/pd_admin.py schedule create --name "ZZ Test sched" --users PYNHJSH
...` and target `schedule:ZZ Test sched`, then delete it last. The service gets no integrations
and no webhook, so nothing else reacts to it. Test incidents stay in PD's incident history
after the service is deleted, so title them as tests. Don't put other people on a scratch
schedule: anyone with handoff notifications turned on gets a notification for the shift.

## Testing the dispatch workflows end-to-end

A scratch service can't exercise NOC-Dispatch, which only knows the real dispatch services.
What worked on 2026-11-08 (n8n repo `devops/n8n` MR !1, tests T1–T11):

1. Pick a quiet hour, not running past 16:55 on a weekday (the NetOps Dispatch bump would raise
   any open test incident). Override yourself onto the team's schedule, for example
   `python3 scripts/pd_admin.py override add "InfoWest-NetOps" --user <you> --start <now-07:00> --end <+75m>`.
   Ack every page within 30 minutes: L2 and up on the dispatch EPs are named people.
2. Create one task on the IW NOC list titled as a test, and drive it through ClickUp (Severity,
   Dispatch Team, back to NOC).
3. Read each run with the n8n repo's `scripts/exec_summary.py --id <n>`, never a full data
   pull, and check who acted with `python3 scripts/pd.py get /incidents/<id>/log_entries` (n8n's writes show as
   `PYNHJSH`).
4. For paths ClickUp can't trigger (its Reassign and Severity automations need PD STATUS and PD
   INCIDENT set), POST what ClickUp would send:
   `{"payload": {"id": "<task id>", "list": {"id": "<list id>"}}, "trigger_id": "<automation UUID>"}`
   to `https://n8n.infowest.com/webhook/clickup-task-update`. The trigger UUIDs are in
   NOC-Dispatch's `CLAUDE.md`.
5. Clean up: resolve the test incidents, delete the overrides (`pd_admin.py override list` shows
   their IDs), and close the task.
