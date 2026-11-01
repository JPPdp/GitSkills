# Netsapiens API v2 (REST)

Two sources of truth here, in priority order:

1. **Live-probed behavior on InfoWest's deployment** (`nms-tdc.infowest.com`, probes 2026-06/07 + n8n Call Identifier production workflow) — this file's tables.
2. **The official OpenAPI 3.1 spec** — bundled at `references/openapi.json` (329 paths, from docs.ns-api.com; labelled v45.0 when bundled, though the file's own `info.version` is `1.0.0` and its fetch date wasn't recorded). Use it for anything not covered here: `python3 -c "import json; s=json.load(open('openapi.json')); print([p for p in s['paths'] if 'device' in p])"`. Official docs: https://docs.ns-api.com/ (llms.txt index available). v1→v2 migration guide: https://docs.ns-api.com/docs/v1-migration-to-v2

**Caveat**: InfoWest runs 45.1.3 (`GET /version`, checked 2026-11-18), which serves the bundled 45.0 spec: no spec path probed that day returned 404. Paths that exist only in the 46.0 docs (`/license`, `/nmsstatus`, top-level `/devices/count`, `/domains/{d}/agent-logs`) return `404 "No Route Found"`, and so does a misspelled path. On a 404, check the spelling against `openapi.json` before concluding the build lacks the feature.

## Contents

- [Auth](#auth)
- [Verified endpoints (InfoWest build)](#verified-endpoints-infowest-build) — core, call center and statistics, live calls, devices and registrations, inventory and capacity, audit
- [CRITICAL: /cdrs limit>100 schema flip](#critical-cdrs-limit100-schema-flip)
- [CRITICAL: silent scope denial (200 + empty)](#critical-silent-scope-denial-200--empty)
- [Per-call tools](#per-call-tools)
- [E911 addresses](#e911-addresses)
- [Call control and agent actions (writes)](#call-control-and-agent-actions-writes)
- [46.0 only (404 on this server)](#460-only-404-on-this-server)
- [Date formats](#date-formats)
- [Queue model](#queue-model)
- [Call-leg & speaker heuristics](#call-leg--speaker-heuristics)
- [Pagination & rate limits](#pagination--rate-limits)

## Auth

All three methods send the same header: `Authorization: Bearer <token-or-key>`.

| Method | Get it via | Use for |
|---|---|---|
| OAuth2 access token | `POST /ns-api/v2/tokens` (`grant_type=password|refresh_token|mfa`, `client_id`, `client_secret`, `username`, `password`) | Sessions, scripts reusing v1 credentials |
| API key | Provisioned in admin UI (Hosted customers may need NetSapiens support); IP-restrictable, optional read-only flag | Server-to-server (n8n's `Netsapiens API Key R/W` credential is one of these) |
| JWT | `POST /ns-api/v2/jwt` | End-user web access |

A v2 API key also authenticates v1 calls on this server (verified 2026-11-18 with a v1 `mac count`; the vendor docs describe keys as v2-only, so don't assume it elsewhere). Keys can be read-only and system-wide, which is the right credential for reporting and monitoring. Base URL: `https://nms-tdc.infowest.com/ns-api/v2`; most resources live under `/domains/{domain}/...` (InfoWest office domain: `iwoffice`).

## Verified endpoints (InfoWest build)

Every row below returned 200 with a read-only, system-wide API key on 45.1.3 (2026-11-18) unless it says otherwise; the one exception is the transcription fetch, which a read-only key cannot do. Paths are under `/ns-api/v2`; `{d}` is the domain. "System" paths have no domain and need a key scoped above one domain.

**List sizes.** A list without `limit` returns 100 rows and no marker that more exist. Outside `/cdrs`, a large `limit` returns everything with the full schema (verified: 146 devices, 201 users, 453 domains at `limit=1000`), so pass `limit=5000` or use `--paginate`; where a `/count` sibling exists, compare. Only `/cdrs` degrades above 100.

### Core

| Endpoint | Purpose | Notes |
|---|---|---|
| `GET /domains/{d}` | Domain config | `time-zone`, `count-users-configured`, `dial-plan`, `recording-configuration`, ~50 fields. Good auth/scope sanity check |
| `GET /domains/{d}/users?limit=N` | User/agent directory | Pass an explicit `limit` (see List sizes above; without one you get 100 rows). ~56 fields incl. **`email`** (real join key), `name-first-name`/`name-last-name`, `user` (extension), `login-username`, `department`. Queues appear here too (subscriber type). 201 rows on `iwoffice` (2026-11-18) |
| `GET /domains/{d}/cdrs?start_date=&end_date=` | CDRs | `YYYY-MM-DD HH:mm:ss` UTC. Rows with a `call-intelligence-job-id` carry a `prefilled-transcription-api` URL path. **See limit-flip below** |
| `GET /domains/{d}/cdrs/<prefilled-transcription-api>` | Transcription segments | Concatenate path with base host. Returns `call-intelligence-segments` (sentiment-tagged), `-summary`, `-topics`. A read-only API key gets 403 here. Before fetching, run the 4-signal readiness check in `cdr-field-semantics.md` — even full-schema CDRs occasionally carry blank-callid URLs (`...orig_callid=&term_callid=`) that this endpoint 403s, and transcriptions lag CDRs by minutes |
| `GET /domains/{d}/callqueues?limit=200` | All queues + **live state** | `active-queued-calls-total-current`, `agent_loggedin_count`, `callqueue-count-agents-available`/`-total`, `callqueue-calculate-statistics`, `callqueue-dispatch-type`, `site`, `description` |

### Call center and statistics

| Endpoint | Purpose | Notes |
|---|---|---|
| `GET /domains/{d}/agents` | Every agent row across queues | `callqueue`, `callqueue-agent-availability-type`, `callqueue-agent-has-registered-devices`, `active-calls-total-current`, `last-callqueue-dispatch-datetime`, `queue_list`. `/domains/{d}/callqueues/{q}/agents` is the per-queue form |
| `GET /domains/{d}/statistics/callqueues/{q}` | One queue, one window | `calls-total-count`, `calls-answered-count`, `calls-abandoned-count`, `calls-queueing-avg-duration-seconds`, `calls-talking-avg-duration-minutes`, `calls-service-level-percent` |
| `GET /domains/{d}/statistics/callqueues/per-queue` | Same fields keyed by queue, plus `name` | |
| `GET /domains/{d}/statistics/agent` | Per agent, keyed by extension | `calls-answered-count`, talk/hold/handle averages, `name` |
| `GET /domains/{d}/statistics/agentLog` | Minutes per agent in each status | `status-available-duration-minutes`, `-break-`, `-lunch-`, `-unavailable-` |
| `GET /domains/{d}/statistics/DNIS` | Per dialed number | Keys are DIDs and short codes |
| `GET /domains/{d}/callqueuereport/abandoned` | One row per abandoned call | Needs `datetime-start`/`datetime-end` (400 without). Queue and agent timings, caller, `queue-call-disconnect-reason-text` |
| `GET /domains/{d}/presence/list` | Presence per user | `user-presence-status`, `status-message`, department, site |

Statistics rows name agents and the abandoned report carries caller numbers; keep examples synthetic.

### Live calls

| Endpoint | Purpose | Notes |
|---|---|---|
| `GET /domains/{d}/calls` | Active calls now | orig/through/term users and URIs, `call-start-datetime`, `call-answer-datetime`, codec, `core-server` |
| `GET /domains/{d}/calls/count` | `{total}` | Cheap enough to poll |

### Devices and registrations

| Endpoint | Purpose | Notes |
|---|---|---|
| `GET /domains/{d}/devices` | SIP devices with live registration state | `device-sip-registration-state` (`registered`/`unregistered`), `-user-agent`, `-ip-address`, `-expires-datetime`, `device-sip-latency-seconds-current`/`-average`, `device-models-model`, `user`. No server-side state filter. Carries `device-sip-registration-password`. **Use `ns.py devices <domain> [--unregistered]`** |
| `GET /domains/{d}/devices/count` | `{total}` | The top-level `/devices/count` is 46.0-only |
| `GET /domains/{d}/phones`, `GET /phones/count` | Provisioned MACs (the v2 view of v1 `mac`) | Model, line URIs, `device-provisioning-last-retrieved-datetime`, registration state. Carries `global-one-time-pass` |
| `GET /phones/models` | Provisionable models | |

An unregistered softphone or a phone at a closed desk is normal, so an unregistered count is a starting point, not an outage. On an unregistered device `-expires-datetime` is when its last registration lapsed.

### Inventory and capacity

| Endpoint | Purpose | Notes |
|---|---|---|
| `GET /domains/{d}/users/count`, `/phonenumbers/count`, `/devices/count`, `/calls/count` | Per-domain counts | **`ns.py inventory <domain>`** |
| `GET /domains/count`, `/phonenumbers/count`, `/phones/count`, `/connections/count` (system) | Platform counts | **`ns.py inventory`**. Phones and connections have no per-domain count |
| `GET /domains` (system) | Every tenant | `count-users-configured`, `active-calls-total-current`, `active-calls-offnet-current`, `active-calls-against-license-count`, `limits-max-*` |
| `GET /resellers` (system) | Per reseller | `domains-total`, `users-total`, active calls. Carries `email-send-smtp-password` |
| `GET /domains/{d}/phonenumbers` | DIDs and their routing | `dial-rule-application`, `dial-rule-translation-destination-user`/`-host`, `enabled` |
| `GET /domains/{d}/cdrs/count` | `{total, minutes, seconds}` for a window | Takes `start_date`/`end_date`. Volume and minutes without pulling rows |
| `GET /domains/{d}/smsnumbers`, `/sites/list`, `/departments/list`, `/timeframes`, `/autoattendants`, `/dialplans`, `/contacts`, `/quotas`, `/messagesessions` | Other config reads | Seen 200 with rows; fields not characterized |

`/domains/{d}/connections` (trunks) returned no rows for the office domain, where none are expected; `/connections/count` reports the platform total.

### Audit

| Endpoint | Purpose | Notes |
|---|---|---|
| `GET /auditlog` (system) | Who changed what | `timestamp-datetime`, `action-type`, `target-object`, `target-domain`, `target-user`, `by-user`, `by-domain`, `by-ip`, `by-client`, `auditlog-details` |
| `GET /accesslog` (system) | Logins | Same shape; `action-type` `login`, objects like `oauth-password`, `oauth-jwt` |

`/auditlog` pages differently from everything else: it **ignores `start`** (so `--paginate` refuses it), returns oldest first, and without dates starts about a week back. Bound it with `datetime-start`/`datetime-end` (ISO UTC) and a `limit` larger than the window holds (5000 returned all 724 rows of a 3-day window); if a read comes back exactly at `limit`, move `datetime-start` to the last row's timestamp and read again. Filters verified: `target-domain`, `target-object`. The spec also lists `action-type`, `target-user`, `by-ip`, `by-client`, `by-domain`.

```bash
ns.py v2 auditlog datetime-start=2026-11-17T00:00:00Z datetime-end=2026-11-18T00:00:00Z \
    target-domain=iwoffice target-object=Subscriber limit=5000
```

**Queued calls**: the path is `GET /domains/{d}/queuedcall/{queue}` (singular, with the queue). It routes here (200) but has only been seen empty, with no call waiting; v1 `queued read` is the proven alternative. `/domains/{d}/queuedcalls` (plural) and `/domains/{d}/statistics` (no parent index) are not spec paths and 404.

Field names are hyphenated (`call-orig-call-id`, `talking-duration`). `source`/`destination`/`duration`/`disposition` are not real CDR fields.

**CDRs can be pushed as well as polled.** v2 has event subscriptions (`GET/POST /subscriptions`, `/domains/{d}/subscriptions`) that POST rows to a URL, one subscription per `model`: `cdr`, `call`, `call_origid`, `agent`, `presence`, `subscriber`, `voicemail`, `message`, `messagesession`, `auditlog`, `auditlog_lite`. An active `cdr` subscription on `iwoffice` already posts to Hermes; check it with `ns.py subs` before designing a second consumer. Creating, changing or deleting a subscription is a production write. Models, delivery rules, upkeep and consumer rules: `event-subscriptions.md`.

**Secret-bearing fields** (populated in clear on this server): `device-sip-registration-password` on `/devices`, `voicemail-login-pin` on `/users` and `/sites`, `global-one-time-pass` on `/phones`, `email-send-smtp-password` on `/resellers`, `SipSipAuthKey`, `leader_pin` and `participants_pin` on `/conferences` (and v1 `conference read`), and the `auth=` query value in a recording's `file-access-url` (`/recordings/{callid}`), which lets anyone holding the URL download the audio. `ns.py` masks these; any other client should drop them before printing or saving rows.

## CRITICAL: /cdrs limit>100 schema flip

Live-probed 2026-07-08 (same 2h window):

| Request | Records | Fields/record | callids | transcription URL |
|---|---|---|---|---|
| `limit=100` | 100 | ~99 (full) | present | populated — fetch works |
| `limit=100&start=100` | 19 | ~100 (full) | present | populated — offset pagination works |
| `limit=200` | 119 | **28 (reduced)** | **absent** | **blank callids — unfetchable** |

Above ~100, the endpoint silently flips to a lighter serialization: ~65 fields vanish (both callid fields, `call-audio-*`, `call-disposition-*`, `prefilled-trace-api`, ...). No header signals it — HTTP 200 either way. The 2026-07-08 `limit=1000` incident produced wrong dedup keys, zero transcriptions, and silent metadata-only ingestion.

**The trap is two-sided.** With `limit` omitted or ≤100, the response silently caps at 100 rows — no total-count header, no next-page token, nothing distinguishes "100 of 100" from "100 of 900". A busy window just looks like a quiet one (this silent truncation is what pushed Call Identifier to try `limit=1000` in the first place, which then hit the schema flip). Raising `limit` above 100 trades silent row loss for silent field loss. There is no single-request way to get a full, full-schema result.

**Correct pattern** (the only safe exit): fixed `limit=100`, paginate with `start=100, 200, ...` until a page returns <100 rows. Treat any un-paginated response of exactly `limit` rows as probably truncated. Defensive tripwire (from Call Identifier's Data Normalizer v2.2): fail loudly when >50% of a batch lacks both callid fields. `ns.py v2 ... --paginate` implements the pagination.

## CRITICAL: silent scope denial (200 + empty)

When the token's role lacks permission for a stats endpoint, Netsapiens returns **`200 + []`** (or `200 + {<id>: [], ...}`) — never 401/403. A workflow that treats 200 as success silently produces empty reports.

Scope is a property of the key, not of the platform. In mid-2026 the n8n `Netsapiens API Key R/W` key was scope-blocked for the whole `/statistics/*` family (per-queue, per-agent, DNIS — all `200 + empty`; not re-tested since). On 2026-11-18 a read-only, system-wide API key returned populated rows from every family (per-queue, single queue, agent, `agentLog`, DNIS). So test the key you are actually using. The DNIS response is the smoking gun for a denied key: keys correctly enumerate every queue/DID (routing layer works) but every value array is empty (stats query blocked).

**Detection**: probe a known-busy 7-day window (busiest queue) and require rows. Verdicts:

| Behavior | Means |
|---|---|
| `200 + populated rows` | Scope granted, working |
| `200 + []` over a busy window | Scope denied (silent) |
| `200 + {<id>: [], ...}` | Scope denied — keys from routing, values blocked |
| `404 "No Route Found"` | Endpoint not on this build |

**Mitigation**: use a key that has the scope, grant the API user's role a Read Statistics/Reports permission in the admin UI, or derive metrics from ingested CDRs (n8n Call Identifier's `call_analysis` table covers offered/answered, abandonment, AHT, ASA, DNIS volume). The spec declares no per-endpoint OAuth scopes — enforcement is role-based on the authenticated user/key.

Spec-documented statistics paths (9): `/statistics/callqueues/{q}`, `/statistics/callqueues/aggregate`, `/statistics/callqueues/per-queue`, `/statistics/agent`, `/statistics/agent/{agent}`, `/statistics/agent/callqueues/{q}`, `/statistics/agentLog`, `/statistics/DNIS`, `/statistics/DNIS/callqueues/{q}`. Params: `datetime-start`/`datetime-end` (RFC3339), `fields` (default `NAME,CH,ATT,AH,AHT,TT`), `department`, `remove_zeros`.

`/statistics/*` does NOT filter by `site`/`department` as queue selectors — resolve site → queue list client-side, pass comma-separated `queue_list`.

## Per-call tools

Everything needed to investigate one call hangs off its CDR row (fetch the row at `limit<=100` so the fields exist):

| Step | How | Verified 2026-11-18 |
|---|---|---|
| SIP trace | `GET /sipflow` with the query from the row's `prefilled-trace-api` (`start_time`, `end_time`, `callids`, `servers`) plus `type` | 200. `type=call_trace` (default) returns `[{sql, svg}]` with the ladder diagram as base64 SVG; `type=cradle_to_grave` returns `[{sql, cradle}]` (event list); `type=csv` returns `[{sql, csv}]` |
| Recording | `GET /domains/{d}/recordings/{callid}` | 200 with a list for the call ID of the leg on the tenant's domain (term ID for inbound, orig ID for outbound), 404 for the other leg's ID. Details and the `auth=` URL caveat: `archiving.md` |
| Transcript | the row's `prefilled-transcription-api` path | Query is `id` (job ID), `date` (`YYYYMM`), `orig_callid`, `term_callid`, `by_callid`. **403 with a read-only API key** ("Apikey being used is for read only actions"), even though it is a GET; use a read/write key. Readiness check first: `cdr-field-semantics.md` |
| QoS | v1 `cdr2 read` with `qos=yes` + `cdr_id` | Per-leg MOS/jitter in v2 is 46.0-only |

The `prefilled-*` values are paths with a query string, and the trace one contains spaces in its datetimes. Parse the query and pass each pair to `ns.py v2 sipflow key=value ...` rather than pasting the string. Traces age out faster than CDRs (the field mappings doc ties this to the core server's event keep duration), so an old call can have a CDR and no trace.

## E911 addresses

InfoWest does not currently use the Netsapiens E911 address integration (confirmed by NetOps, 2026-11-18), so empty results are expected: the office domain returned an empty list and a count of 0. The paths below are from the spec, kept for evaluating the integration; none has been seen with data.

- `GET /domains/{d}/addresses`, `/addresses/count`: validated emergency addresses for a domain. `GET /domains/{d}/users/{u}/addresses`: per user.
- `GET /domains/{d}/addresses/endpoints`: the callback-number endpoints tied to addresses.
- Devices and domains carry `emergency-address-id`, and devices carry `caller-id-number-emergency` (both verified present on `/devices` rows). An audit is a join: every device or user that can dial out should resolve to an address.
- `POST /domains/{d}/addresses/validate` checks an address. It is a POST, so `ns.py` dry-runs it until `--yes`; whether it has side effects with the 911 provider is unknown, so ask before running it.

If the integration is adopted, confirm the shapes on the first domain that has addresses, then move this into the verified tables.

## Call control and agent actions (writes)

From the spec only. **None of these was run**; each changes a live call or an agent's state, so run them only as `ns.py v2 <path> --method <M> ... --yes` after the user confirms the exact target.

| Action | Request |
|---|---|
| Originate | `POST /domains/{d}/users/{u}/calls` |
| Answer / hold / unhold | `PATCH /domains/{d}/users/{u}/calls/{call_id}/answer`, `/hold`, `/unhold` |
| Transfer | `PATCH /domains/{d}/users/{u}/calls/{call_id}/transfer`, `/transferPeer` |
| Disconnect / reject | `DELETE /domains/{d}/users/{u}/calls/{call_id}`, `.../reject` |
| Agent login / logout | `PATCH /domains/{d}/callqueues/{q}/agents/{agent_id}/login`, `/logout` |
| Agent single call / offline status | `PATCH .../agents/{agent_id}/onecall`, `PATCH /domains/{d}/callqueues/all/agents/{agent_id}/{status}` |
| Add or remove a queue agent | `POST /domains/{d}/callqueues/{q}/agents`, `DELETE .../agents/{agent_id}` |

`ns.py` sends `--method PATCH` bodies as JSON built from the `key=value` pairs. Read the operation's request schema in `openapi.json` first. Hermes remains the audited path for support actions.

## 46.0 only (404 on this server)

The 46.0 docs (https://docs.ns-api.com/v46.0/) add reads that would be useful and do not exist on 45.1.3. Verified 404: `/license`, `/nmsstatus`, top-level `/devices/count`, `/domains/{d}/agent-logs`. Documented for 46.0 and not probed: per-leg call quality (MOS, jitter, loss) and CDR statistics, concurrent-call history, the SIP reject log, license and process/server health, the agent status timeline, vCon export (`/domains/{d}/vcon/{cdr_id}`), CDR schedule exports, by-CDR trace paths, and bulk device reboot. Re-probe after a platform upgrade (`ns.py v2 version`) before building on any of them.

## Date formats

| Endpoint family | Params | Verified formats |
|---|---|---|
| `/auditlog`, `/callqueuereport/abandoned` | `datetime-start`/`datetime-end` | ISO UTC `2026-11-17T00:00:00Z` |
| `/cdrs` | `start_date`/`end_date` | `YYYY-MM-DD HH:mm:ss` UTC (MySQL space format) — production convention |
| `/statistics/*` | `datetime-start`/`datetime-end` (also accepts `start_date`/`end_date`) | ISO UTC `2026-04-30T06:00:00Z`, bracketed `...Z[US/Mountain]`, and MySQL format all 200 |

## Queue model

- Queue ID = extension (`6000` Tech Support, `6010` Billing); field `callqueue` on each `/callqueues` row
- A queue is functionally a subscriber — appears in both `/users` and `/callqueues`
- `callqueue-calculate-statistics: "yes"` marks queues eligible for historical stats — filter on it to skip Call Park (7000-7002) etc.
- InfoWest queue inventory/name map: read it live from `GET /domains/iwoffice/callqueues?limit=200` (`callqueue`, `description`)

## Call-leg & speaker heuristics

**Leg ordering**: `call-leg-ordinal-index` — `0` = original call, `>0` = transfers/forwards. Sort by it to reconstruct transfer chains (Leg 0 customer→agent A, Leg 1 A→B transfer, Leg 2 customer→B).

**Speaker identification** (Netsapiens doesn't tag speakers): SIP URI matches tenant domain → Agent/Internal; raw number or external domain → Customer/External. Strengthen with a known-extension lookup from `/users` — bare-domain alone misclassifies edge cases. Production implementation: `Merge and Format` node (v3.1) in n8n `workflows-main/call-identifier/` — adapt, don't reimplement.

## Pagination & rate limits

- `start` + `limit` on every non-count collection GET (official: https://docs.ns-api.com/docs/pagination-and-api-data.md). For `/cdrs` the effective max useful `limit` is 100 (schema flip). `start` is a 0-based row offset. `/auditlog` ignores `start` (see Audit above).
- Rate limits are **not documented** as an API contract — platform-specific. Observed: intra-minute `/callqueues` polling fine in production; keep `/statistics/*` polling at 15-min+ intervals.
