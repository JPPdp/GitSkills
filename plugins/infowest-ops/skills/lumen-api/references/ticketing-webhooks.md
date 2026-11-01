# Lumen ticket and maintenance notifications

Spec: `specs/Ticketing_and_Schedule_Maintenance_API.yaml` (v4.0.5). Production base
`https://api.lumen.com/ServiceAssurance/v4/`.

## Onboarding order (Lumen enforces it)

1. Get an approved **Service Assurance** API key (1–3 business days).
2. Choose how to receive notifications:
   - **Webhooks**: Lumen POSTs to our endpoint with an `authorization` header value we supply. Lumen tests
     delivery first, then turns on inbound calls (create and update tickets).
   - **Polling**: `GET /Trouble/ticket/notifications?pageNumber=1&pageSize=250[&createdAfter=...]`, then
     `/notifications/{identifier}`. Unread notifications are returned until read.
3. Only after that: `POST /Trouble/ticket/metadata` (fields needed for a service) and
   `POST /Trouble/ticket` (create). Tickets can't be created on a service under scheduled maintenance.

## CLI (`scripts/lumen.py`)

| Command | Endpoint |
|---|---|
| `ticketable --customer 1-XXXXX` | `GET /Trouble/ticketableInventory` (pageSize max 350) |
| `tickets [--since N] [--service ID]` | `GET /Trouble/ticket/notifications` (createdAfter, includeReadNotifications=true, pageSize 500) |
| `ticket-show TICKET` | `GET /Trouble/ticket/notifications/{ticket}`: the ticket's latest state and `notesHistory` |
| `ticket-metadata SERVICE` | `POST /Trouble/ticket/metadata` |
| `ticket-open` | `POST /Trouble/ticket` |
| `ticket-note TICKET [--close]` | `PUT /Trouble/ticket/{ticket}` (`ticketClose.closeImmediately` with --close) |
| `ticket-escalate TICKET` | `POST /Trouble/ticket/{ticket}/escalate` |
| `tickets --potential` | notifications whose case type is Potential Trouble |
| `ticket-dismiss TICKET` | `PUT /Trouble/ticket/{ticket}/dismiss` (no validationOnly: prints only, unless `--submit`) |
| `ticket-convert TICKET` | `PUT /Trouble/ticket/{ticket}/convertToCustomerTrouble` (same) |

The three validating writes (open, note, escalate) send `validationOnly=true` unless `--submit`. All
writes are sent once (never retried) and take only ticket IDs of letters, digits and `-`. A 400 carries
`dataException[]`, which the CLI prints before exiting 1; any other 400 also exits 1. List calls that
return `dataException` exit 1 rather than show an empty list. Not wrapped: attachments and MACD
configuration tickets; use the spec.

## Webhook payloads

| Endpoint Lumen calls | Schema | Key fields |
|---|---|---|
| `/OutboundTblTktNotifyV3` | outboundTroubleTicketNotificationsV3 | `ticket`, `notificationType` (Ticket Created / Updated / Closed / Auto Close), `serviceIdentifier`, `symptom`, `parentTicketId` (network outage), `notesHistory[]`, `nextUpdateTime` |
| `/OutboundSchedMaintNotifyV2` | outboundScheduledMaintenanceNotificationsV2 | `schedMaintId`, `status`, `summary`, `windows[]` (start/end UTC, status), `serviceImpacts[]` (`circuitId`, `altCircuitId`, `impactType`, `durationMs`, A/Z locations) |
| `/OutboundPctTktNotifyV2` | outboundPctTicketNotificationsV2 | Same ticket fields with `ticketType` Potential Trouble: Lumen-detected trouble we dismiss or convert |
| `/OutboundServiceInventoryNotifyV1` | OutboundServiceInventoryNotificationsV1 | `serviceInventory[]` (serviceId, parentServiceId, product, bandwidth, A/Z address, billAccountId). Sent daily: the full ticketable inventory, **not** change events, so changes come from comparing pushes |

Lumen POSTs to our base URL plus these paths. The n8n webhook's path is `:endpoint`, and n8n serves a path
with a route parameter under the node's webhookId (`lumen-notify`), so it listens on
`/webhook/lumen-notify/<endpoint>`: give Lumen `https://<n8n>/webhook/lumen-notify` as the base URL. The flow
tells the payloads apart by body.

Maintenance notices carry a confidentiality notice: keep them inside InfoWest tools and don't forward them to
contractors.

## Draft n8n flow (`assets/n8n/`)

- `lumen_notify_logic.js`: pure functions `normalize()`, `matchCircuits()` (NetBox match on the circuit's
  digit run; a cid holding two IDs matches both), `inventoryDiff()` and `route()`. Routing:
  - A ticket reporting the service down pages PagerDuty, and "Ticket Closed" resolves it ("Auto Close" is
    only logged, since the ticket stays open until then).
  - Maintenance with an outage creates a ClickUp NOC task, or updates the open one tagged with its dedupe
    key; Cancelled or Completed closes it. Negated impacts ("No Outage Expected") and cancelled impacts
    don't count as outages. The task holds the `lumen.py maint-silence` command for its circuits and
    every window, and the `--cancel` command to run if Lumen cancels (the close route also comments it
    on the task).
  - A new potential trouble creates a ClickUp task with the dismiss and convert commands in it. It never
    pages: our own monitoring pages if the problem is real. "Ticket Closed" or a dismiss closes the task;
    "Auto Close" is only logged.
  - An inventory push is compared per service (`serviceId`; component rows collapse) with the stored
    baseline and with NetBox. The first push and any push with services added or gone make a ClickUp
    task; an unchanged push is logged. A push under half the baseline is treated as partial: it makes a
    task, reports no removals and keeps the baseline. If the next push is that small too, the shrink is
    real: it becomes the baseline and its removals are reported. The baseline lives in the workflow's
    static data (saved only for production runs), written by "Commit success (seen, inventory)" after the ClickUp
    step succeeds, so a failed task doesn't swallow a change.
  - Everything else is logged. Dedupe keys: `lumen-ticket-<id>`, `lumen-pct-<id>`, `lumen-maint-<id>`,
    `lumen-inventory-<date>`.
- ClickUp tasks are upserted by dedupe tag: a task-type route updates the open task tagged with the key
  (a rescheduled maintenance edits its task, not a second one), else creates one; a close route comments
  on that task and sets it to the list's closed status.
- `circuitDownCommand(alert)` and `circuitDownNote(cmd)`: an Icinga alert (host, service, output) to the
  `lumen.py ticket-draft` command, circuit ID first, else host plus interface; `alertFromPagerDuty` reads
  that alert out of a PagerDuty v3 webhook plus the incident's alerts.
- Poll mode (`pollWindow`, `newNotifications`, `detailBodies`, `commitSeen`): when Lumen's webhooks aren't
  set up, every 5 minutes read `GET .../Trouble/ticket/notifications?createdAfter=` (10 minutes of overlap,
  identifiers already seen skipped, read ones included), then each notification's detail, whose `ticket`
  or `change` body is the webhook body, so the same routing handles both. A Lumen error, or more than one
  page (500) in the window, fails the run without moving the window. A notice is marked seen only once its
  PagerDuty, ClickUp or log step succeeds ("Commit success (seen, inventory)"), and the window moves only
  once every notice in the poll is seen, so one whose step still fails after retries is read again next
  poll. A notice whose detail has no `ticket` or `change` body is marked seen at once. Several notices for
  one maintenance in a poll make one task update, which marks them all seen. When a step fails part-way
  through a batch, notices it already handled are sent again next poll; PagerDuty's `dedup_key` and the
  ClickUp tag lookup make that an update, not a duplicate.
- `test_lumen_notify.js`: `node --test assets/n8n/test_lumen_notify.js`, synthetic payloads; it also builds
  the workflow into a temp file and checks every connection names a node.
- `build_workflow.js [out.json]`: writes `lumen-notify.workflow.json` (inactive) to the current directory,
  with the logic pasted into its Code nodes. If NetBox can't be read the flow retries, then routes with
  every circuit marked "not in NetBox", so a down ticket still pages. Three entry points share the routing:
  - **Lumen webhook**: after import, check that the node's production URL reads
    `/webhook/lumen-notify/:endpoint` before giving Lumen the base URL.
  - **Every 5 min (poll mode)**, shipped disabled: enable it only if the webhooks aren't used, or every
    notification arrives twice. Needs a Lumen OAuth2 (client credentials) credential.
  - **Our alert (PagerDuty)** (`lumen-notify-alert`): a PagerDuty v3 webhook subscription on Icinga
    NetOps. For a new incident whose alert names a carrier circuit or interface, it adds an incident note
    with the `ticket-draft` command. It never opens a Lumen ticket.

  After import, bind credentials (webhook header auths, NetBox read-only, ClickUp, PagerDuty REST, Lumen
  OAuth2) and replace the `SET_ME_*` placeholders (PagerDuty NOC integration key, ClickUp list and closed
  status, the PagerDuty `From` user). Publishing is a production change: confirm scope with NetOps first.
