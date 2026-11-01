# Kentik alerting and mitigation API reference

Sources: `kentik/api-schema-public` protos under `proto/kentik/alerting/public/v202505/` and the
generated OpenAPI; kb.kentik.com `alerting-apis.md`; Kentik's official Python and Go SDKs (V5).
Researched 2026-10-09; *unverified* marks items not yet confirmed by a live call.

## V6 alerting (v202505): current

Base `https://grpc.api.kentik.com` (EU `grpc.api.kentik.eu`), same auth headers as V5, paths
with no service prefix: `https://grpc.api.kentik.com/v202505/alerts`. JSON fields are
lowerCamelCase, enums are their string names, timestamps RFC 3339 UTC, and uint64 ids (e.g.
`mitigationId`) arrive as strings.

### Read calls (scope `admin.alerting:read`), all allow-listed in the CLI

| Method | Path | CLI |
|---|---|---|
| POST | `/v202505/alerts` (list; POST but read-only) | `alerts` |
| GET | `/v202505/alerts/{id}`: `{alert, history[], comments[]}` | `alert <id>` |
| GET | `/v202505/alerts/{id}/comments` | `raw GET` |
| GET | `/v202505/mitigations` | `mitigations` |
| GET | `/v202505/mitigations/{id}`, `/{id}/actions` | `raw GET` |
| GET | `/v202505/mitigations/platforms[/{id}]`, `/methods[/{id}]` | `mitigation-platforms`, `mitigation-methods` |
| POST | `/v202505/policies/list`; GET `/v202505/policies/{type}/{id}` | `policies` |
| POST | `/v202505/suppressions/list`, `/alerts/silence/list`, `/alerts/ack/auto/list` | `raw POST` |

### Write calls (blocked by the CLI's allow-list)

`/alerts/{id}/ack`, `/unack`, `/alerts/clear`, POST comments, PUT external-context, POST
`/mitigations` and `/mitigations/{action}` (start/stop RTBH or Flowspec), policy enable/disable,
and create/update/delete of silences, suppressions and auto-acks. These change production
routing or the NOC's alert state; do them in the portal, where the operator owns the action.

### Alert list request

```json
{"pagination": {"limit": 100, "offset": 0, "includeTotalCount": true},
 "sorting": {"fields": [{"by": "BY_START_TIME", "order": "ORDER_DESCENDING"}]},
 "filters": {"states": ["ALERT_STATE_ACTIVE"],
             "activeAt": {"start": "2026-10-09T12:00:00Z", "end": "2026-10-09T18:00:00Z"}}}
```

Filters (ANDed, all optional):
- `states`: `ALERT_STATE_ACTIVE`, `ALERT_STATE_CLEAR`
- `severities` / `highestSeverities` / `recentSeverities`: `SEVERITY_MINOR`, `_WARNING`,
  `_MAJOR`, `_SEVERE`, `_CRITICAL` (`_CLEAR` also exists)
- `startedAt`, `endedAt`, `activeAt`: `{start, end}`. `activeAt` (what the CLI uses) catches
  alerts that began before the window but were still active in it.
- `sources`: `[{policyType, id}]`; `policyType` one of `POLICY_TYPE_TRAFFIC`, `_PROTECT`,
  `_DEVICE`, `_INTERFACE`, `_AGENT`, `_KMETRICS`, `_CUSTOM`, ...
- `ackStates`, `alertIds`, `contextSearch` (free text: device/interface names, IPs),
  `includeRemovedPolicies`

Response: `{"alerts": [...], "pagination": {"totalCount": "64"}}` (count is a string); page
with `offset`. With no time filter the list returns only recent alerts (12 vs 64 for a 7-day
`activeAt` on 2026-10-09), so always send a window.

**`states: ["ALERT_STATE_ACTIVE"]` fails** with HTTP 400 `{"code":3,"message":"backend
request error"}`, with or without time filters, while `ALERT_STATE_CLEAR` works (seen
2026-10-09). `kentik.py alerts --state active` therefore fetches the window and keeps rows
whose `state` is `ALERT_STATE_ACTIVE`. Retry the server-side filter occasionally; if it starts
working, simplify `cmd_alerts`.

### Alert object

- `id` (UUID), `source {policyType, id}`: `id` is the policy id; the CLI joins names from
  `policies/list`. That list returns `{"policies": [...], "pagination": {...}}`, pages at
  about 30 rows by default, and keeps each policy's own id at `source.id` (there is no
  top-level `id`).
- `state`, `severity`, `highestSeverity`, `startTimeAt`, `endTimeAt`, `eventStartTimeAt`
- `acknowledgement {state, ackedByUser, ackedAt}`
- `mitigationId`: set when the alert triggered a mitigation
- `flow` (traffic/DDoS policies):
  - `metricValues [{name, value}]`: the measured values (bits, packets, ...)
  - `baselineValue`: what the policy considered normal
  - `alertKeyDetails {<dimension>: {device{name}, interface{snmpAlias, description}, site{...}, extendedValue}}`:
    the key that tripped, e.g. the attacked destination IP
- `nms` (device/interface/SNMP policies): metric detail instead of `flow`

### Mitigation list (GET query params)

`pagination.limit`, `pagination.offset`, `filters.createdAt.start` / `.end` (RFC 3339),
`filters.states` (repeatable), `filters.mitigationIds`, `filters.alarmIds`,
`filters.platformIds`, `filters.methodIds`, `filters.ipCidrs`, `filters.types`.
A `createdAt.start` more than 90 days ago is a 400 ("Mitigation listing time range cannot exceed
90 days"), even for a short range ending in the past. Two defaults hide rows (verified
2026-11-13, when the unfiltered list returned 0 of 6 mitigations from the last 90 days):
- Without `filters.states` the list excludes `ARCHIVED`, the state every auto mitigation reaches
  once it clears, so past mitigations vanish. Name every state to see them.
- Omitting `createdAt` is accepted but applies a short server-side window (1 of 6 rows), not
  "all time".

`kentik.py mitigations` therefore always sends every state (or the `--state` ones) and a
window: 7 days by default, 89 days for a `--state` query without `--since`/`--start`.

Mitigation object: `id`, `type`, `target` (the mitigated IP/CIDR, usually a customer address),
`currentState`, `previousState`, `platformId`, `methodId`, `alarmIds[]`, `startTimeAt`,
`endTimeAt`, `autoStopTtl`, `comment`, `source`.

States (`MITIGATION_STATE_` + one of, from `mitigation.proto`): `ACK_REQUIRED`, `ARCHIVED`,
`CLEARING`, `CLEARING_FAIL`, `END_GRACE`, `END_WAIT`, `MANUAL_CLEAR`, `MANUAL_CLEARING`,
`MANUAL_CLEARING_FAIL`, `MANUAL_MITIGATING`, `MANUAL_STARTING`, `MANUAL_STARTING_FAIL`,
`MITIGATING`, `STARTING`, `STARTING_FAIL`, `START_WAIT`. Any other name is a 400.
An auto RTBH runs START_WAIT → STARTING → MITIGATING → END_GRACE (alarm cleared, auto-stop) →
END_WAIT → CLEARING → ACK_REQUIRED → ARCHIVED.
The blackhole route stays announced from STARTING until CLEARING withdraws it, so an auto
mitigation in END_GRACE or END_WAIT (alarm already cleared) is still dropping traffic (END_WAIT
inferred from the lifecycle order, not observed). To list what is in effect now:

```bash
kentik.py mitigations --state starting --state manual_starting --state mitigating \
  --state manual_mitigating --state end_grace --state end_wait
```

## V5 alarms: legacy fallback

Use only if V6 returns 403 for the user's role. `kentik.py v5-alarms [--history]`. Verified
2026-10-09: `--history` returns the same alarms V6 shows (alarm ids are the V6 alert UUIDs);
plain `alarms` lists only currently active ones. V5 severities carry sub-levels
(`minor2`, ...) that V6 folds into `SEVERITY_*`.

- `GET /api/v5/alerts-active/alarms` and `/alerts-active/alerts-history`
- Params: `startTime`, `endTime` (`YYYY-MM-DDTHH:MM:SS`, UTC), `filterBy` (`None`, `alert_key`,
  `alarm_id`, `any_state`, ...), `filterVal`, `showMitigations`, `showAlarms`, `showMatches`,
  `learningMode` (0/1), history also `sortOrder`
- Alarm row: `alarm_id`, `alarm_state`, `alert_severity`, `policy_id`, `policy_name`,
  `alert_dimension` (e.g. `IP_dst`), `alert_key` (the value), `alert_metric`, `alert_value`,
  `alert_baseline`, `alarm_start`, `alarm_end` (`"0000-00-00 00:00:00"` while active),
  `mitigation_id`
- History row adds `old_alarm_state`, `new_alarm_state`, `ctime`, `alarm_start_time`
- `POST /api/v5/alerts/manual-mitigate` is a write; the CLI refuses it.
