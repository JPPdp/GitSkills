# Netsapiens v1 Object/Action API

Everything here is extracted from Hermes production code (`app/Models/Netsapiens/API.php`, ~50 methods in daily use since ~2020). Hermes is InfoWest's read-only support tool; its calls are the proven-working shapes.

## Contents

- [Request shape & auth](#request-shape--auth)
- [Response semantics](#response-semantics)
- [Filter & addressing conventions](#filter--addressing-conventions)
- [Verified object/action inventory](#verified-objectaction-inventory)
- [Worked details for tricky objects](#worked-details-for-tricky-objects)
- [Hermes integration lessons](#hermes-integration-lessons)

## Request shape & auth

Every call is `POST {host}/ns-api/` with `application/x-www-form-urlencoded` params. Two params route the call, the rest are arguments:

```
object=<object>&action=<read|update|create|delete|count|report|deleteall|upload>&format=json&<args...>
Authorization: Bearer <access_token>
```

**Login** — OAuth2 password grant:

```
POST {host}/ns-api/oauth2/token/
grant_type=password&client_id=...&client_secret=...&username=...&password=...
→ 200 {access_token, expires_in, ...}
```

Hermes caches the token for `expires_in - 60` seconds. Do the same — logging in per-request works but is wasteful and rate-limit-risky.

## Response semantics

| Action family | Success status | Body |
|---|---|---|
| `read`, `count`, `report` | **200** | JSON array/object (only if `format=json` was passed — otherwise XML) |
| `update`, `delete`, `deleteall`, `upload` | **202 Accepted** | usually empty — treat 202 as the success signal |
| `email create` | **200** | JSON `{sent: ...}` |

Gotchas:
- Omit `format=json` and you get **XML** (Hermes parses attendant detail via `simplexml_load_string` for exactly this reason).
- Some v1 error paths return **HTML with a 200 status** — Hermes guards `quota` reads with an is-it-JSON check before decoding. Validate the body, not just the status.
- No pagination envelope on most objects; `cdr2 read` takes explicit `start`/`limit`.
- **`mac read` stops at 100 rows unless you pass `limit=`**, with a normal 200 and nothing marking the cut. Pass a `limit` above the `mac count` total, e.g. `ns.py v1 mac read 'domain=*' limit=5000` (quote the `*`; verified 2026-11-17; `subscriber` and `phonenumber` reads were not capped). `ns.py` warns on any v1 read that comes back exactly full: 100 rows without a `limit`, or exactly `limit` rows.

## Filter & addressing conventions

- **`uid`** = the AOR `user@domain` (e.g. `100@iwoffice`). Subscriber/answerrule updates take `uid`; some (e.g. `rej_anony`) take separate `user` + `domain`. Both work — match the inventory below.
- **`_LIKE` suffix** turns a column into a SQL LIKE filter; supply your own `%` wildcards: `matchrule_LIKE=%5551212%`, `number_LIKE`, `mac_LIKE`, `model_LIKE`. Some free-text columns accept `%...%` directly without the suffix (`plan_description`, `notes`, `application`).
- **`domain=*`** reads across all tenants (subscriber reads).
- **`fields=*`** requests all columns (device reads).

## Verified object/action inventory

| Object | Actions | Key params | Notes |
|---|---|---|---|
| `domain` | read, update | `domain`, `territory` (reseller), `billing=yes` for billable view | update accepts arbitrary field=value pairs |
| `subscriber` | read, update | read: `domain` (or `*`), `user`. update: `uid` + field | Field cheat-sheet below — password reset, vmail PIN, anon-block, email |
| `device` | read, update | `domain`, `user`, `device` (AOR), `fields=*` | `noNDP=true&mode=registered_endpoint` = live registrations only. update: `check-sync=yes` resyncs; `authentication_key=<new>` + `domain` rekeys |
| `cdr2` | read, count | `raw=yes`, `start`, `limit`, `range_interval` (e.g. `6 HOURS`), `start_date`, `end_date`, `domain`, `caller`, `dialed`, `type` (`Off-net`), `cdr_id`, `qos=yes` | Call history. `qos=yes` + `cdr_id` returns per-call QoS. `count` + `range_interval` gives bucketed volumes |
| `call` | read, count, report | `domain`; report: `report_by=day`, `type=offnet`, `start_date`, `end_date` | read/count = **live active calls** |
| `callqueue` | read | `domain`, `queue_name` | Queue configs |
| `agent` | read | `domain`, `queue_name` | Queue agent membership + state |
| `queued` | read | `domain`, `queue_name` | **Calls currently waiting in queue**. The v2 path is `/domains/{d}/queuedcall/{queue}`; this v1 read is the one proven with calls waiting |
| `recording` | read | `aor` | Presence of rows = recording enabled for that AOR |
| `phonenumber` | read, update, delete | `dialplan=DID Table`, `dest_domain`, `matchrule` / `matchrule_LIKE`, `enabled=yes|no`, `to_user`, `plan_description`, `application` | The DID inventory. Treatment map below |
| `smsnumber` | read | `domain`, `number_LIKE`, `dest` | SMS DID inventory |
| `phaxio` | read | `domain` | Fax number inventory (Phaxio integration) |
| `mac` | read, count | `domain` (or `*`), `mac_LIKE`, `model` / `model_LIKE`, `extension`, `notes` (`%..%`), `limit` | The NDP (device provisioning) inventory. **Capped at 100 rows without `limit`** (see above). Rows carry `model`, `transport` (`tcp`/`udp`, the provisioned SIP transport, a top-level field rather than an `overrides` line), `overrides`, `last_pull` (last config fetch), `device1`..`deviceN` line AORs, and **`auth_pass` / `global_pass` in clear**. `ns.py` prints `*_pass` values as `***` on `mac read` unless `--show-secrets` is passed; with any other client, drop those fields before printing or saving rows |
| `devicemodel` | read | — | Supported device model list |
| `attendant` | read | `domain`, `owner`, `starting` | Auto attendants. Detail read (`starting`) **returns XML** — no `format=json` support there |
| `dialrule` | read | `domain`, `dialplan`, `matchrule_LIKE` | Dial plan rules |
| `answerrule` | read, update | `uid`, `time_frame` (`*` = default) | update: `acp_parameters`/`rej_parameters` (space-separated allow/block lists, `acp_control=e`, `rej_control=e`, `deletesok=true`), `fsp_parameters` (spam rule, `fsp_control=e`) |
| `audio` | read, count, deleteall, upload | `type` (`moh`, `vmail`, greetings...), `domain`+`user` or `owner`+`owner_domain` | deleteall clears a user's vmail/greetings. Upload is multipart — see below |
| `conference` | read | `domain`, `aor` | Conference bridges |
| `quota` / `quotaUsage` | read | `domain` | Storage quota config / usage. Body may be non-JSON on error — validate |
| `email` | create | `uid`, `subject` (`<UseHtmlTitle>` = take from template), `sender`, `template` (e.g. `welcome_email.php`), `client_id` | Sends platform template email (welcome email). Returns 200 + `{sent}` |
| `trace` | read | filter pairs (call ids, dates) | SIP trace lookup |
| `uiconfig` | read | `config_name` | Portal UI config values |
| `elementdomain` | read | — | Server/element info |
| `ndpserver` | read | `server` | Device-provisioning (NDP) server detail. NDP also has its own host (`NETSAPIENS_NDP_URL`) |
| `ndpserverList` | read | — | Core server list |

### Subscriber update field cheat-sheet

| Support action | Fields |
|---|---|
| Reset portal password | `uid`, `pwd_hash=` (empty string forces reset) |
| Set voicemail PIN | `uid`, `subscriber_pin=<pin>` |
| Enable/disable vmail | `uid`, `vmail_enabled=yes|no` |
| Vmail email notify | `uid`, `vmail_notify=<mode>` + `vmail_notify_enabled=yes` (both empty/`no` to disable) |
| Block anonymous calls | `user`, `domain`, `rej_anony=yes|no` |
| No-answer timeout | `uid`, `no_answer_timeout=<seconds>` |
| Change email | `uid`, `email=<addr>` |

### DID treatment → `application` filter map (phonenumber reads)

| Treatment | `application` filter |
|---|---|
| Available | `%AvailableDID%` |
| User | `%user%` |
| Call queue | `%queuing%` |
| Conference | `%owned%` |
| Voicemail | `%vmail%` |
| Trunk/route | `%connection%` |

Marking a DID available (Hermes' update): `dest_domain=admin-only`, `responder=AvailableDID`, `to_user=[*]`, `to_host=<domain>`, `matchrule=<number>`, `enable=yes|no`, `plan_description=<notes>`.

## Worked details for tricky objects

**Audio upload** is multipart, not form-params:

```
object=audio, action=upload, owner=<user>, owner_domain=<domain>, type=moh|greeting|...,
convert=wav, script=intro, index=0, source_type=upload,
format=<mime type of file>, file=<binary>
→ 202
```

**cdr2 paging** (Hermes call-history UI): `start=(page-1)*limit`, `limit=15`, `raw=yes`, `range_interval=6 HOURS`, plus whatever filters (`domain`, `caller`, `dialed`, dates). `action=count` with the same filters gives the total for pagination.

## Hermes integration lessons

Patterns worth copying — and one to avoid:

- **Token caching**: cache the OAuth response for `expires_in - 60`s (Hermes uses Laravel Cache; `ns.py` uses a file in `~/.cache/netsapiens/`).
- **TLS**: Hermes sets Guzzle `verify => false` — the NMS host has had cert-chain issues historically. Prefer verification on; fall back knowingly, not silently.
- **The read-only boundary**: Hermes exists because Netsapiens OAuth logins have no read-only Super User scope (v2 API keys can be read-only, but Hermes predates them). Its only writes are narrow support actions (welcome email, password/PIN resets, clearing vmail, DID availability flags, device resync/rekey). Keep automation inside that boundary unless explicitly asked otherwise — v1 credentials are full-power.
- **Anti-pattern — silent failure**: every Hermes client method catches all exceptions and returns `[]`/`false`/`null`. Fine for a support UI that degrades gracefully; wrong for pipelines and reports, where "empty" and "failed" must be distinguishable. Surface errors in new code.
