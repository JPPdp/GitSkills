# PagerDuty Events API v2

Docs pulled 2026-11-08 from `https://docs.pagerduty.com/developer/send-alert-event.md` and
`events-api-v2-overview.md`.

The Events API is for machines reporting problems: a monitor or script fires `trigger`, then
later `resolve`. It is asynchronous. A 202 means "queued", not "incident created", and the
response carries no incident ID. To open an incident on a human's behalf (the NOC dispatching
a crew), use `POST /incidents` on the REST API instead, which is what NOC-Dispatch does. PD
recommends the same split.

## Send

```bash
curl -sS https://events.pagerduty.com/v2/enqueue -H 'Content-Type: application/json' -d '{
  "routing_key": "'"$ROUTING_KEY"'",
  "event_action": "trigger",
  "dedup_key": "example-olt-01/pon-1-1-1",
  "payload": {
    "summary": "PON 1/1/1 down on example-olt-01",
    "source": "example-olt-01.example.net",
    "severity": "critical",
    "component": "pon-1-1-1",
    "custom_details": {"onts_affected": 32}
  },
  "links": [{"href": "https://example.net/runbook", "text": "Runbook"}]
}'
```

- `routing_key` (required) is the 32-char integration key of an "Events API v2" integration on
  a service (or a ruleset key, which starts with `R`). It decides which service, and so
  which team, gets paged. No `Authorization` header is used.
- `event_action` is `trigger`, `acknowledge`, or `resolve`.
- `payload.summary` (max 1024 chars), `payload.source`, and `payload.severity`
  (`critical`, `error`, `warning`, `info`) are required on `trigger`. Optional:
  `timestamp`, `component`, `group`, `class`, `custom_details`, plus top-level `images`,
  `links`, `client`, and `client_url`.
- Payloads are capped at 512 KB.

## dedup_key

- Max 255 chars. If omitted on `trigger`, PD generates a UUID and returns it, so every
  trigger then opens a new alert. Set a stable key (host + check) so repeats fold into one alert.
- `acknowledge`/`resolve` must reuse the trigger's `dedup_key` **and** its `routing_key`.
  Sent under a different routing key, they are dropped silently. They are also dropped when
  no alert is open.
- After a resolve, a new `trigger` with the same key opens a **new** incident; the old one
  is not reopened.
- An Events-API incident's `incident_key` is this dedup key, not a ClickUp task ID. The
  pagerduty-clickup-sync workflow has a guard because of this (see `infowest-instance.md`).

## Responses and limits

| Code | Meaning | Retry |
|---|---|---|
| 202 | Accepted: `{"status": "success", "message": "Event processed", "dedup_key": "..."}` | no |
| 400 | Invalid JSON or missing field | no |
| 429 | Throttled | yes, with backoff |
| 5xx / network | PD-side failure | yes, with backoff |

The limit is roughly 120 events/min per routing key over a sliding 60 s window, with
account-wide caps on top. On 429, PD drops the event, so retry it. PD suggests three
retries 30 s apart. A sustained flood (an outage firing per-ONT events) needs aggregation
upstream, not faster retries.

Change events (deploys, config pushes) go to `https://events.pagerduty.com/v2/change/enqueue`.
They never page anyone and only appear as context on the service and its incidents.
