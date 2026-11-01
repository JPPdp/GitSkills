# PagerDuty REST API v2

From PagerDuty's developer docs, pulled 2026-11-08. The docs index for agents is
`https://docs.pagerduty.com/llms.txt`; every page is also available as markdown by appending `.md`
(for example `https://docs.pagerduty.com/developer/pagination.md`). The full OpenAPI spec is
`https://raw.githubusercontent.com/PagerDuty/api-schema/main/reference/REST/openapiv3.json`.
Fetch the endpoint's page when you need a parameter not listed here.

## Request basics

- Host: `https://api.pagerduty.com`, HTTPS only, JSON only.
- `Authorization: Token token=<key>` on every request. This exact format is required; anything
  else returns 401.
- `Accept: application/vnd.pagerduty+json;version=2` pins the API version. Without it, the
  version is whatever was current when the token was created.
- `Content-Type: application/json` on POST/PUT.
- `From: <email of a PD user>`: required on incident writes (create, update, manage,
  notes, merge) **when using an account token**, which has no user of its own. That user is
  recorded as the actor. A missing or unknown address is error 2011 / 1008. With a user token
  the token's user is the actor and `From` can be omitted (verified 2026-11-08: create,
  update and note all succeeded without it).

Token types: **account tokens** see the whole account and are either read-only or full
access; only PD account admins can create them. **User tokens** carry one user's
permissions. `GET /users/me` returns 200 for a user token and fails for an account token,
which is the quickest way to tell which one you hold.

## Pagination

- **Classic** (most endpoints): `limit` defaults to 25, max 100; `offset` sets the start.
  Responses include `limit`, `offset`, `more`, and `total`. `total` is `null` unless you pass
  `total=true`. Loop until `more` is false.
- **Hard cap:** `offset + limit` must stay at or below 10,000, or you get a 400. For larger
  sets, narrow with filters (time window, service) and walk the windows.
- **Cursor** (`/audit/records` and a growing list of others): pass the response's
  `next_cursor` back as `cursor`; a `null` `next_cursor` means the end.
- Array filters repeat the key: `statuses[]=triggered&statuses[]=acknowledged`. Quote or
  escape the `&` and `[]` in shells.

## Rate limits

960 requests/min per account token, per user (across all of that user's tokens), or per
app. Some operations add their own limits, including `GET /oncalls` and bulk
`PUT /incidents`. Responses carry `ratelimit-limit`, `ratelimit-remaining`, and
`ratelimit-reset` (seconds). A 429 includes error code 2020; wait for `ratelimit-reset`
before retrying.

## Errors

The body is `{"error": {"message": "...", "code": 2001, "errors": ["detail", ...]}}`. Read
`errors[]` for the specific reason, because `code` alone is often generic (2001 covers many
"invalid input" cases). Retry 408, 429 and 5xx. Don't retry 400/401/403/404. A 402 means the
account lacks a feature (check `GET /abilities`).

Codes you're likely to see: 1008 Requester User Not Found (bad `From`), 1014 Escalation
Policy Not Found, 1015 Escalation Policy Has No User On Call, 1020 Invalid Priority,
2001 Invalid Input, 2002 Arguments Caused Error, 2006 Authentication failed, 2011
requester_id required (missing `From`), 2014 Required abilities unavailable (402),
2018 Access Denied, 2020 Rate Limit Exceeded, 5001 Not Found, 5002 Service Not Found.

Observed on InfoWest's account (2026-11-08). The docs' 1001 "Incident Already Resolved" never
appeared; the reason is in `errors[]`:

| Request | Response |
|---|---|
| status or EP change on a resolved incident (reopen, re-resolve, reassign) | 400, code 2001, `errors: ["Invalid Status Provided"]` or `["Incident Already Resolved"]` |
| urgency change on a resolved incident | 400, code 2002, `cannot change urgency to high: incident ... is already resolved` |
| priority, title, or note on a resolved incident | 200, accepted |
| priority + urgency in one PUT on a resolved incident, urgency changing | 400, code 2002; the whole PUT is rejected and the priority is not applied |
| same, urgency unchanged (low to low) | 200; the priority is applied |
| `service` on an open incident | 200; the incident moves to that service (and its urgency rules) |
| urgency low → high on an acknowledged incident | 200; the incident goes back to `triggered` and the escalation policy is notified again |
| `POST /incidents` reusing an open incident's `incident_key` on the same service | 400, code 2002, `Open incident with matching dedup key already exists on this service` |
| same key after that incident resolved | 201, a new incident |
| `offset + limit` > 10,000 | 400, code 2002, `Offset+limit exceeds maximum allowed value of 10000...` |
| `GET /teams` (account lacks the teams ability) | 402, code 2014 |

## Incidents

| Call | Notes |
|---|---|
| `GET /incidents` | Filters: `statuses[]` (triggered, acknowledged, resolved), `service_ids[]`, `user_ids[]`, `urgencies[]`, `incident_key`, `since`/`until` (default the last month, max 6 months; `date_range=all` ignores them), `time_zone`, `sort_by=created_at:desc`. `include[]`: assignees, acknowledgers, services, escalation_policies, priorities, first_trigger_log_entries, conference_bridge, users, agents. The default window applies even with `statuses[]=triggered&statuses[]=acknowledged`: verified 2026-11-12, 82 open incidents in the default window vs 754 with `date_range=all`, so pass `date_range=all` when asking what's open (`pd.py open` does). |
| `GET /incidents/{id}` | One incident. `{id}` is the PD ID (`Q...`); the incident number also works on GET (verified 2026-11-08), so read by number first and use the returned `id` for writes. |
| `POST /incidents` | Needs `From`. Body `{"incident": {"type": "incident", "title": "...", "service": {"id": "<SVC>", "type": "service_reference"}}}`. Optional: `priority` `{id, type: "priority_reference"}`, `urgency` high/low, `body: {type: "incident_body", details}`, `incident_key` (a duplicate open key on the same service returns 400), `escalation_policy` *or* `assignments` (not both), `conference_bridge`. Heavily rate-limited, meant for human-speed creates. |
| `PUT /incidents/{id}` | Needs `From`. Body `{"incident": {"type": "incident", ...}}` with any of: `status` (acknowledged/resolved; resolved is final, see the errors table), `resolution` (goes into the resolve log entry), `priority`, `urgency`, `title`, `escalation_level`, `escalation_policy` `{id, type: "escalation_policy_reference"}`, `assignments`, `service` (move), `conference_bridge`. |
| `PUT /incidents` | Bulk version of the above with `incidents[]` (each with `id`). At most 250 per call (413 beyond). Separate rate limit. |
| `POST /incidents/{id}/notes` | Needs `From`. `{"note": {"content": "..."}}`. Max 2,000 notes per incident. Notes arrive at webhooks as `incident.annotated`. |
| `GET /incidents/{id}/notes` | Notes on one incident. |
| `GET /incidents/{id}/log_entries` | Full timeline (who was notified, acked, reassigned). `is_overview=true` trims it to major events. |
| `GET /incidents/{id}/alerts` | The alerts grouped into the incident (Events-API sourced). |
| `PUT /incidents/{id}/merge` | Needs `From`. `source_incidents[]` are merged into `{id}` and resolved. |
| `POST /incidents/{id}/responder_requests` | Pull extra responders in (arrives as `incident.responder.added`). |
| `POST /incidents/{id}/snooze` | `duration` in seconds (max 604800, 7 days); the incident returns to triggered afterwards. |

## Who's on call

`GET /oncalls`. Filters: `escalation_policy_ids[]`, `schedule_ids[]`, `user_ids[]`, and
`since`/`until` (defaults to now; at most 90 days ahead). `earliest=true` returns only
the next shift per policy, level, and user. `include[]` accepts users, schedules, and
escalation_policies. You get one entry per user per escalation level, and `schedule` is
null when the policy targets a user directly. Such a direct-user entry also has `start` and
`end` both null (on call indefinitely, i.e. "always"), and schedule entries can come back with a
null `start` too (18 of 1,547 rows across 9 InfoWest policies, 2026-11-18), so anything that
stores these needs nullable times. Volume: a shift-following level (NOC, VoIP level 1) is
about 560 rows per policy over 89 days. A range over 3 months is refused (400 code 2001 "Time
range cannot be greater than 3 months", observed 2026-11-18).
`/oncalls` is cached: right after an override is added it can still return the regular person
for a few seconds (observed 2026-11-08), while `GET /schedules/{id}?since&until` already renders
the override.

## Configuration lookups

- `GET /services` (`query=` name filter, `include[]=escalation_policies`), `GET /services/{id}`.
  Each service's Events API integrations are under `/services/{id}/integrations`.
- `GET /escalation_policies` (`query=`, `include[]=targets`).
- `GET /priorities`: the account's priority scheme, with IDs used in incident bodies.
- `GET /schedules`, `GET /schedules/{id}` (`since`/`until` render the final layer),
  **classic schedules only.** Shift-based schedules (PD's newer type; EPs target them as
  `schedule_v3_reference`) are missing from that list and `/schedules/{id}` answers 400 code
  3005 "Use the v3 Schedules API". Read them with `GET /v3/schedules` and
  `GET /v3/schedules/{id}` (rotations and shift events, no rendered entries); who they put on
  call comes from `GET /oncalls?schedule_ids[]=<id>`.
- `GET /users` (`query=`). InfoWest's plan has no teams ability, so `GET /teams` and
  `team_ids[]` filters return 402; scope by service or escalation policy instead.
- `GET /webhook_subscriptions`: v3 webhook subscriptions (delivery URL, event list,
  filter). The signing secret is returned only once, when the subscription is created.

## Configuration writes

Observed on InfoWest's account on 2026-11-08 with a full-access user token, against scratch
objects. `pd_admin.py` wraps all of these.

| Call | Notes |
|---|---|
| `POST /services`, `PUT /services/{id}`, `DELETE /services/{id}` | Body `{"service": {"type": "service", "name", "escalation_policy": {id, type: "escalation_policy_reference"}, "incident_urgency_rule": {"type": "constant", "urgency": "high"\|"low"\|"severity_based"}, "description", "status": "active"\|"disabled"}}`. PUT takes only the fields you change, except for urgency: a change to `support_hours` or `scheduled_actions` needs all three (`incident_urgency_rule` of type `use_support_hours`, `support_hours`, `scheduled_actions`) in the same PUT, or PD returns 2001 "Incident urgency rule is required." / "Support hours is required." / "The length of Scheduled actions must be within [0]". A constant rule goes alone, and PD clears the support hours and actions itself (sending `scheduled_actions: []` with it is rejected). `support_hours` is `{type: "fixed_time_per_day", time_zone, days_of_week: [1..7, 1 = Monday], start_time: "07:00:00", end_time}`; an overnight window (18:00–06:00) is accepted. The morning bump is `scheduled_actions: [{type: "urgency_change", at: {type: "named_time", name: "support_hours_start"}, to_urgency: "high"}]`. Deleting leaves the service's incidents readable. |
| `POST /services/{id}/integrations` | `{"integration": {"type": "events_api_v2_inbound_integration", "name"}}` returns `integration_key` (the routing key). Email: `generic_email_inbound_integration` with `integration_email: "<local>@infowest.pagerduty.com"`. `GET /services/{id}/integrations/{iid}` shows the key again later. |
| `POST /escalation_policies`, `PUT /escalation_policies/{id}` | `escalation_rules[]` of `{escalation_delay_in_minutes, targets: [{id, type: "schedule_reference"\|"user_reference"}]}`, plus `num_loops`. A PUT with `escalation_rules` replaces the whole list. A shift-based schedule already on a level reads back as `schedule_v3_reference`; whether a PUT that re-sends it is accepted is unverified. |
| `DELETE /escalation_policies/{id}` | 400/2001 `Can't delete an escalation policy that contains services.` |
| `POST /schedules`, `PUT /schedules/{id}` | `schedule_layers[]` of `{name, start, rotation_virtual_start, rotation_turn_length_seconds, users: [{user: {id, type}}]}`, plus `time_zone`. PUT sends every layer. Editing a layer keeps its ID and start, so the rotation is recomputed from that start. `GET /schedules/{id}?since&until` adds `final_schedule.rendered_schedule_entries`, which render the past too but start no earlier than the schedule's creation. |
| `DELETE /schedules/{id}` | 400/2001 `Schedule can't be deleted if it's being used by escalation policies`. |
| `GET/POST /schedules/{id}/overrides`, `DELETE .../overrides/{oid}` | GET needs `since` and `until`. POST takes `{"overrides": [{start, end, user}]}` and answers with a **list** of `{status, override}` per item, so check each `status` (201) and not just the HTTP code (`pd_admin.py override add` does, and exits non-zero on a rejected item). Times come back in UTC. |
| `GET/POST /maintenance_windows`, `DELETE /maintenance_windows/{id}` | `{"maintenance_window": {type: "maintenance_window", start_time, end_time, description, services: [refs]}}`. GET `filter=` open (default), ongoing, future, past, all. PD opens no incidents from the covered services' integrations during the window, so nobody is paged. |

## Webhooks v3 (receiving side)

- The payload is `{"event": {"id", "event_type", "resource_type", "occurred_at", "agent",
  "data", ...}}`. For incident lifecycle events, `data` is the incident.
  `incident.annotated` and `incident.responder.*` instead nest the incident under
  `data.incident` (see `infowest-instance.md`).
- Each delivery carries `X-PagerDuty-Signature`: comma-separated `v1=<hex>` values, each an
  HMAC-SHA256 of the raw body under the subscription's secret (several during secret rotation).
  Verify against the unaltered body using a constant-time compare.
- PD waits 5 s for a 2xx. On timeout or error it retries for up to 48 h, and queues later
  events for the same resource behind the failing one. A receiver that stalls therefore
  delays every event for that incident.
- A create fires `incident.triggered` plus side-effect events such as
  `incident.conference_bridge.updated` and `incident.service_updated`. Subscribe to only
  the types you handle, or filter the rest.
