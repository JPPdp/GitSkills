# CDR Field Semantics & Interpretation Heuristics

Hard-won interpretation knowledge from the Call Identifier production pipeline (`workflows-main/call-identifier/` in the `devops/n8n` repo on git.infowest.dev, ingesting every InfoWest call since 2026-02). Everything here is about **what v2 `/cdrs` fields actually mean** — needed by anything that classifies, dedups, or attributes calls. The production code nodes (`code/data-normalizer.js`, `code/prepare-ingestion-row.js`, `code/filter-new-calls.js`) are the reference implementations; adapt them rather than rederiving.

## Contents

- [Canonical call ID](#canonical-call-id)
- [Transcription readiness (4 signals)](#transcription-readiness-4-signals)
- [call-answer-datetime is unreliable on off-net forwards](#call-answer-datetime-is-unreliable-on-off-net-forwards)
- [Disposition from the routing triplet](#disposition-from-the-routing-triplet)
- [System/feature events pollute /cdrs](#systemfeature-events-pollute-cdrs)
- [Call-flow classification & role assignment](#call-flow-classification--role-assignment)
- [No-transcript call classification](#no-transcript-call-classification)
- [CNAM sanitization](#cnam-sanitization)
- [Users-directory lookup quirks](#users-directory-lookup-quirks)
- [Polling architecture that works](#polling-architecture-that-works)

## Canonical call ID

Dedup/join key derivation (Data Normalizer v2.2):

```
canonical_call_id = call-term-call-id
                 || call-orig-call-id || call_id || call-parent-cdr-id
```

`call-parent-cdr-id` is a **different ID scheme** — a mass fallback to it (which is exactly what the limit>100 reduced schema causes, since both real callid fields vanish) corrupts the whole keyspace. Hence the tripwire: if most of a batch lacks BOTH `call-orig-call-id` and `call-term-call-id`, refuse to ingest.

## Transcription readiness (4 signals)

A CDR is transcription-ready only when **all four** hold:

1. `call-intelligence-job-id` is non-empty (a transcription job exists)
2. `call-answer-datetime` exists
3. `call-talking-duration-seconds` > 0
4. `prefilled-transcription-api` is present **and does not end in `orig_callid=&term_callid=`** — Netsapiens occasionally generates URLs with blank callids even in full-schema responses, and its own transcription endpoint 403s them (exec 488156: one bad URL killed an entire ingestion tick until the fetch got `onError: continue` + this pre-check)

Transcriptions lag the CDR by minutes — poll with a lookback window and re-process rows once ready, rather than treating not-ready-yet as permanent. Also note **retention**: CDRs/transcriptions age out of Netsapiens; a re-fetch for an old call may legitimately find nothing.

## call-answer-datetime is unreliable on off-net forwards

On a leg forwarded off-net (e.g. to an after-hours answering partner), `call-answer-datetime` fires ~+1s **whether or not the far side answered** — it records the SBC bridging the INVITE, not a human pickup. It is reliable only on on-net legs (an agent device on the tenant's own domain). Any answered/abandoned metric that trusts it on forwarded calls overcounts answers. Disposition logic must branch: on-net → answer-datetime is truth; off-net → use talk-time thresholds and who ended the call instead.

## Disposition from the routing triplet

`deriveDisposition()` (prepare-ingestion-row v1.1) classifies answered / forwarded_external / voicemail / abandoned / no_answer from the orig→through→term fields of a single CDR row:

| Field | Signal |
|---|---|
| `call-term-to-uri` | Where the call terminated. Internal device = `sip:<user>@<tenant-domain>` (key on **domain**, not extension length — 10-digit direct lines are internal too). Platform app legs use **bare names without `@`**: `vmail`, `call-queue`, `auto-attendant`, `speakaccount` |
| `call-term-match-uri` | `record-vmail` = voicemail leg |
| `call-through-action` | `QueuesDispatch` = queue rang an agent; `MoveTo` + external sip target = off-net forward |
| `call-disconnect-reason-text` | `Term: Bye` = far side ended; `all logged out` / `no digit` = system released (no_answer, not abandoned) |
| `call-talking-duration-seconds` | Tie-breaker thresholds: voicemail message left ≥3s; off-net real answer ≥25s when far side ended; off-net "handled" ≥45s regardless of ending (the 40–120s band is irreducibly ambiguous from the CDR alone) |

Priority: on-net agent + answer-datetime → answered; off-net → talk-time rules; vmail leg → voicemail vs abandoned by talk; terminal app → no_answer vs abandoned by disconnect reason; default abandoned.

A queue that merely **rang** an agent's extension leaves a ringing-datetime and nonzero ring duration but no answer-datetime and no recording — don't count ring-only dispatch legs as answered.

## System/feature events pollute /cdrs

Filter these out before any call analytics (`isSystemFeatureEvent()`):

- **`adhoc.*` prefixed** users/caller-ids: `adhoc.monitor` (barge/listen/whisper), `adhoc.recording` (on-demand recording), `adhoc.conference` — none are customer calls
- **Agent state events**: toggle-availability, agent login/logout/ready, queue join/leave tokens in the request/to-user/disconnect-text fields
- **Signature combo**: `call-term-caller-id == "0"` + total duration ≤5s + both orig and term domains = the tenant domain

## Call-flow classification & role assignment

Direction (`classifyCallFlow()`): orig-domain == tenant → `outbound_external`, else `inbound_external`; `call-direction == 3` + same orig/term domain + both SIP users look like extensions → `internal_agent`.

Which fields hold whom **depends on direction**:

| | Agent fields | External party | `company_did` (the InfoWest number involved) |
|---|---|---|---|
| Outbound | `call-orig-from-name`, `call-orig-user`, `call-orig-department/domain/site` | `call-term-from-name`/`-to-name`, `call-term-caller-id` or `call-orig-request-user` | from `call-orig-caller-id` |
| Inbound | `call-term-from-name`/`-to-name`, `call-term-user`, `call-term-*` | `call-orig-from-name`, `call-orig-from-user` or `call-orig-caller-id` | SIP user of `call-orig-to-uri` (**survives queue routing**), fallback `call-orig-to-user` (unless `X`-prefixed), then `call-through-caller-id` |

Queue detection on inbound: check `call-orig-to-user` and `call-through-user` extensions against the users directory (see below); `call-through-action` containing `queue` or term URI containing `call-queue` is the explicit hint.

## No-transcript call classification

CDR-only heuristics for calls that will never transcribe (`classifyNoTranscript()`):

| Condition (in priority order) | Classification |
|---|---|
| total ≥ 300s | leave unclassified — likely transcription *failure*, re-processable |
| queue call + (no answer or talk <5s) | Queue-Abandoned |
| outbound + no answer + total ≥15s | Voicemail (left a message) |
| no answer or talk <5s | Abandoned |

## CNAM sanitization

CNAM name fields are full of garbage — sanitize before displaying or matching:

- Generic values to discard: `WIRELESS CALLER`, `UNKNOWN`, `PRIVATE`, `RESTRICTED`, `ANONYMOUS`, `UNAVAILABLE`, `TOLL FREE`, `NO NAME`, `CELLULAR ONE`, etc. (also comma-flipped variants)
- **City+state pattern** (`SAINT GEORGE UT` — all-caps words ending in a 2-letter state) is a location, not a name
- `LAST,FIRST` format (`DOE,JA`) needs flipping and title-casing; CNAM truncates first names
- Internal queue prefixes leak into names (`Support Q - DOE,JA`) — strip them
- Full implementation: `sanitizeExternalName()` in data-normalizer

## Users-directory lookup quirks

Building an extension→user map from `GET /domains/{d}/users`:

- Key on `user` (extension), but ALSO on the extension prefix of `login-username` (`214@iwoffice`) and on `caller-id-number` when it's 3–6 digits — different CDR fields resolve through different keys
- A directory row is a **queue** (not a person) when `service-code` or `name-first-name`/`name-last-name` contains "queue"

## Polling architecture that works

The production pattern, proven at ~5-min cadence since 2026-02. A `cdr` event subscription can trigger ingestion sooner, but failed webhook batches are dropped, so this poll stays the system of record (`event-subscriptions.md`):

- Poll every 5 min with a **2-hour lookback window** (transcription lag + late CDRs), split into 30-min sub-windows per request
- Dedup against already-ingested `canonical_call_id`s (bounded read — last 3 days, not the whole table) and **upsert** on canonical_call_id so overlapping windows and re-runs are idempotent
- `limit=100` + `start` offset pagination per window (see v2-rest-api.md), bounded page count as a runaway guard
- Dates: query params in UTC; convert for local display (`America/Denver`); an ISO→MT formatter and window builder live in the production code
- For targeted re-ingestion of a specific old call: fetch a narrow ±60min window around its start time — don't widen the whole poll
