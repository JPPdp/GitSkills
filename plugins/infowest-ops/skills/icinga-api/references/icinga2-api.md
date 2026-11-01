# Icinga 2 REST API — condensed reference

Distilled from the upstream chapter *12. Icinga 2 API*
(https://icinga.com/docs/icinga-2/latest/doc/12-icinga2-api/), consulted 2026-09-17 for the
"latest" (2.14/2.15-era) docs. Instance-specific behaviour is in `infowest-instance.md`;
where the two disagree, trust the instance file. Upstream is the authority on parameters not
listed here.

## Transport and auth

- HTTPS only, default port **5665**, TLS 1.2+. The listener's certificate comes from Icinga's
  own CA (`/var/lib/icinga2/certs/ca.crt` on the master).
- Auth: HTTP basic against an `ApiUser` object, or an X.509 client cert whose CN matches
  `client_cn`. Both may be set on one user.
- **`Accept: application/json` is mandatory** on every request.
- Optional query params on anything: `pretty=1`, `verbose=1` (more error detail).
- Every response is `{"results": [...]}`. Each result carries `code` (HTTP-style, as a float)
  and `status` for actions/CRUD, or `name`/`type`/`attrs`/`joins`/`meta` for queries.

## Sending a body with GET: method override

Icinga's own recommendation for queries with filters, `attrs`, `joins`, or `filter_vars`:

```bash
curl -k -u "$ICINGA_USER:$ICINGA_PASSWORD" -H 'Accept: application/json' \
  -X POST -H 'X-HTTP-Method-Override: GET' \
  "https://icinga.master.tdc.infowest.com:5665/v1/objects/services" \
  -d '{"filter":"service.state == st && host.vars.site_id == site",
       "filter_vars":{"st":2,"site":"555"},
       "attrs":["name","state","last_check_result"],
       "joins":["host.name","host.state"]}'
```

`X-HTTP-Method-Override: DELETE` likewise turns a POST into a delete. Without the header, a
POST to `/v1/objects/<type>` is a **modify** request.

The same parameters can go in the query string (`?filter=…&attrs=name&attrs=state&joins=host.name`,
repeat `attrs`/`joins` per value, URL-encode the filter), except `filter_vars`, which has no
query-string form.

## Filter language

Icinga DSL expressions evaluated per object. The object is addressed by its lowercase type
name: `host.…`, `service.…`, `downtime.…`, `comment.…`, `notification.…`. On service queries
`host.…` is also available (the joined host), and on `Host`-typed actions only `host.…`.

- Operators: `== != < <= > >=`, `&& || !`, `in` / `!in` (`"grp" in host.groups`), `+ - * /`.
- Functions: `match(pattern, value)` (shell glob `*`/`?`), `regex(pattern, value)`,
  `contains(container, value)`, `len()`, `typeof()`, `string()`, `number()`, `bool()`,
  `get_time()`, `keys()`, `intersection()`, `union()`.
- Dotted access into dictionaries: `host.vars.site_id`, `service.last_check_result.output`.
- Literals: numbers, `"strings"` (escape `"` as `\"` inside a JSON body), `true`/`false`,
  `null`. Named state constants (`ServiceOK`, `HostDown`, `StateTypeHard`) exist in the DSL;
  an old note said they failed over GET, but `host.state == HostDown` evaluated fine on both
  query paths when InfoWest's instance was probed (see `infowest-instance.md`). Numbers are
  still preferred because they survive any encoder.
- `filter_vars`: a JSON object of variables usable bare in the filter. This is the only safe
  way to include user-supplied names; never string-concatenate them. Match the variable's JSON
  type to the attribute's: `host.vars.site_id` is a string on InfoWest's master, so pass
  `"555"` (or compare against `string(site)`) — a bare `555` returns HTTP 200 with no rows.
- Since 2.17 the ApiUser needs `filter-expression` permission for anything beyond the simple
  `?host=name` / `?service=host!svc` shortcuts.

Common state fields: `state` (host 0 UP / 1 DOWN / 2 UNREACHABLE; service 0 OK / 1 WARNING /
2 CRITICAL / 3 UNKNOWN), `state_type` (0 SOFT / 1 HARD), `last_state_change`,
`last_hard_state_change`, `last_check`, `next_check`, `last_check_result` (dict:
`output`, `performance_data`, `exit_status`, `execution_start/end`, `check_source`),
`acknowledgement` (0 none / 1 normal / 2 sticky), `downtime_depth`, `check_attempt`,
`max_check_attempts`, `enable_notifications`, `enable_active_checks`, `groups`, `vars`,
`check_command`, `display_name`, `address`, `host_name` (services), `__name`.

## Querying objects: `GET /v1/objects/<type>[/<name>]`

Types (plural, lowercase): `hosts`, `services`, `hostgroups`, `servicegroups`, `downtimes`,
`comments`, `notifications`, `users`, `usergroups`, `checkcommands`, `notificationcommands`,
`eventcommands`, `timeperiods`, `dependencies`, `endpoints`, `zones`, `apiusers`,
`scheduleddowntimes`, plus feature objects. Composite names use `!`: `host!service`,
`host!service!uuid` for downtimes/comments.

Parameters: `filter`, `filter_vars`, `attrs` (list; omit for everything), `joins` (list of
`type.attr`, or `all_joins=1`), `meta` (`used_by`, `location`).

Joins available: Service → `host`, `check_command`, `check_period`, `event_command`,
`command_endpoint`; Host → `check_command`, `check_period`, `event_command`, `command_endpoint`;
Notification → `host`, `service`, `command`, `period`; Dependency → `child_host`,
`child_service`, `parent_host`, `parent_service`, `period`.

No pagination and no server-side limit: an unfiltered `/v1/objects/services` returns every
service. Restrict `attrs` and filter.

A filter matching nothing returns **HTTP 404** `{"error":404,"status":"No objects found."}`.

## Object CRUD (not used at InfoWest — config is Director-managed)

- Create: `PUT /v1/objects/<type>/<name>` with `{"templates":[…],"attrs":{…},"ignore_on_error":true}`.
- Modify: `POST /v1/objects/<type>/<name>` with `{"attrs":{…},"restore_attrs":[…]}`.
- Delete: `DELETE /v1/objects/<type>/<name>?cascade=1` (cascade removes dependents such as a
  host's services). Requires `objects/delete/<Type>`.

## Actions: `POST /v1/actions/<action>`

Targets are given as `type` (`Host` or `Service`) plus either `filter` (+ `filter_vars`) or
the shortcut fields `host` / `service` (`"service": "host!svc"`). One result per matched
object with `code` and `status`.

| action | required | optional |
|---|---|---|
| `acknowledge-problem` | `author`, `comment` | `expiry` (epoch), `sticky` (bool, default false), `notify` (default false), `persistent` (default false) |
| `remove-acknowledgement` | — | `author` |
| `schedule-downtime` | `author`, `comment`, `start_time`, `end_time` (epoch) | `fixed` (default true), `duration` (seconds; required when `fixed=false`), `all_services` (host downtimes only), `trigger_name`, `child_options` (`DowntimeNoChildren` \| `DowntimeTriggeredChildren` \| `DowntimeNonTriggeredChildren`) |
| `remove-downtime` | `downtime` (full name) **or** a type/filter | `author` |
| `reschedule-check` | — | `next_check` (epoch, default now), `force` (default false; true bypasses check period / disabled checks) |
| `add-comment` | `author`, `comment` | `expiry` |
| `remove-comment` | `comment` (full name) **or** a type/filter | `author` |
| `send-custom-notification` | `author`, `comment` | `force` |
| `delay-notification` | `timestamp` | — |
| `process-check-result` | `exit_status` (0-3 svc / 0-1 host), `plugin_output` | `performance_data` (list or string), `check_command`, `check_source`, `execution_start`, `execution_end`, `ttl` |
| `execute-command` | `ttl` | `command_type` (`CheckCommand` \| `EventCommand` \| `NotificationCommand`), `command`, `endpoint`, `macros`, `user`, `notification` |
| `generate-ticket` | `cn` | — (PKI; run locally only) |
| `restart-process`, `shutdown-process` | — | — (may not return; **never** run casually) |

Notes:
- A host downtime does not cover its services unless `all_services: true`.
- Acknowledging a Host also silences its services' *host-down* notifications, not their own
  problems.
- `expiry`, `start_time`, `end_time`, `next_check`, `timestamp` are Unix epoch seconds.
- Acks create a Comment object (`entry_type` 4); removing the ack removes it.
- Success codes come back as `200.0` inside `results`; a failed match is a top-level 404.

## Status: `GET /v1/status[/<Type>]`

`/v1/status` lists every component with its `status` dict and `perfdata`. Useful types:
`IcingaApplication` (version, node name, `enable_notifications`, program start),
`CIB` (check/notification counts, active/passive host and service totals, latency,
`num_hosts_down`, `num_services_critical`, uptime), `ApiListener` (zone connectivity, JSON-RPC
peers), `IdoMysqlConnection` / `IcingaDB` (backend health), `CheckerComponent`,
`NotificationComponent`.

## Types, templates, variables

- `GET /v1/types[/<Type>]` — every object type with `fields` (attribute names, their types,
  and whether they are config, state, or navigation) and `prototype_keys` (callable methods).
  Answers "what can I put in `attrs`".
- `GET /v1/templates/<type>` — templates (filter with `tmpl.name`).
- `GET /v1/variables` — global constants.
- `GET /v1/console/execute-script` / `auto-complete-script` — DSL console; needs `console`.

## Event stream: `POST /v1/events`

Body `{"types":[…], "queue":"name", "filter":"event.…"}`; response is HTTP/1.1 chunked,
newline-delimited JSON, held open. Types: `CheckResult`, `StateChange`, `Notification`,
`AcknowledgementSet`, `AcknowledgementCleared`, `CommentAdded`, `CommentRemoved`,
`DowntimeAdded`, `DowntimeRemoved`, `DowntimeStarted`, `DowntimeTriggered`, `Flapping`,
`ObjectCreated`, `ObjectModified`, `ObjectDeleted`. Events during a disconnect are lost
(queues are in memory); `CheckResult` fires for every check. Not used at InfoWest.

## Config packages: `/v1/config/packages|stages|files`

`POST /v1/config/packages/<name>` creates; `POST /v1/config/stages/<pkg>` with
`{"files":{"conf.d/x.conf":"…"},"reload":true,"activate":true}` uploads and validates;
`GET /v1/config/files/<pkg>/<stage>/startup.log` shows validation output. Packages starting
with `_` are internal (Director uses `director`). Off-limits here; documented for completeness.

## ApiUser permissions

```
object ApiUser "name" {
  password = "…"          # or client_cn = "cert CN"
  permissions = [
    "objects/query/Host", "objects/query/Service",      # per type; "objects/query/*" for all
    "objects/create/*", "objects/modify/*", "objects/delete/*",
    "actions/acknowledge-problem", "actions/*",
    "status/query", "types", "templates/*", "variables", "console", "debug",
    "config/query", "config/modify",
    "events/StateChange", "events/*",
    "filter-expression",                                # needed for filter=… (2.17+)
    { permission = "objects/query/Service", filter = {{ host.vars.contact_groups contains "NOC" }} }
  ]
}
```

Permissions are exact strings or `*` wildcards per path segment; a dictionary entry scopes a
permission with a DSL filter. Missing permission → **HTTP 404** for queries on older
versions, **403** with `"Missing permission: objects/query/Host"` on current ones.

## Errors

| code | meaning |
|---|---|
| 400 | malformed JSON / missing `Accept` header / bad parameter |
| 401 | bad or missing credentials |
| 403 | ApiUser lacks the permission (message names it) |
| 404 | unknown path, unknown object, **or an empty filter match** |
| 500 | object validation failed or internal error; details in `results[].errors` |

Error envelope: `{"error": 404.0, "status": "No objects found."}` at top level, or per-object
`{"code": 500.0, "status": "…", "errors": ["…"]}` inside `results` for CRUD/actions.

## Examples the CLI does not wrap

```bash
# who was notified for a service, and when
raw objects/notifications --data '{"filter":"notification.host_name == h && notification.service_name == s",
  "filter_vars":{"h":"stg-ap3","s":"PING"},"attrs":["users","user_groups","last_notification","notification_number"]}'

# hosts checked from a specific satellite/endpoint
raw objects/hosts --data '{"filter":"host.command_endpoint == ep","filter_vars":{"ep":"sat-stg"},"attrs":["name","state"]}'

# check latency outliers
raw objects/services --data '{"filter":"service.last_check_result.execution_end - service.last_check_result.execution_start > 20",
  "attrs":["__name","check_command"]}'

# everything Icinga knows about one downtime
raw 'objects/downtimes/stg-ap3!PING!2f4c0b3e-…'
```
