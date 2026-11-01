---
name: netsapiens-api
description: >-
  Work with the Netsapiens (Crexendo NetSapiens) VoIP platform APIs — legacy v1 object/action
  and REST v2 (/ns-api/v2) — through a bundled CLI (ns.py). Use whenever the user mentions
  Netsapiens, SNAPsolution, Hermes (support tool), CDRs / call detail records, call queues and
  queue or agent stats,
  call transcriptions or recordings, VoIP subscribers/devices/DIDs, phone registrations,
  active calls, the VoIP audit log, CDR webhooks / event subscriptions, or voicemail resets
  — or asks about InfoWest phone data without naming it: "pull yesterday's calls", "is this
  DID available", "which phones are unregistered". NOT for building n8n workflow nodes (the
  devops/n8n repo's skill).
---

# Netsapiens API (v1 + v2)

Netsapiens exposes **two generations of API** on the same server, and InfoWest uses both in production:

| | v1 "object/action" | v2 REST |
|---|---|---|
| Shape | `POST {host}/ns-api/` with form params `object=`, `action=` | `GET/POST {host}/ns-api/v2/domains/{d}/...` |
| Auth | OAuth2 password grant → Bearer token | Bearer token (same OAuth flow) or static API key header |
| Verified by | Hermes production code (the `hermes` repo on git.infowest.dev, ~50 calls) | Live probes + n8n Call Identifier production workflow |
| Use when | Writes/support actions, dial rules, audio, attendant detail, the Hermes-proven shapes | Reads: CDRs + transcriptions, queue state and statistics, registrations, active calls, inventory counts, audit log, event subscriptions |

Neither is a strict superset. v1 has the write shapes Hermes has proven for years; v2 on this server (45.1.3) serves the whole bundled spec, including devices, phone numbers, traces and recordings, with cleaner reads. Default to **v2 for read paths, v1 for writes and coverage gaps**.

## InfoWest deployment

- API host: `https://nms-tdc.infowest.com` — v1 at `/ns-api/`, v2 at `/ns-api/v2`
- Office domain (tenant): `iwoffice` (about 200 user rows, 2026-11-18). Customer domains are separate tenants; `domain=*` in v1 reads across all
- Hermes keeps working v1 credentials in its `.env` (`NETSAPIENS_CLIENT_ID/SECRET/USERNAME/PASSWORD`); n8n holds a v2 header-auth credential (`Netsapiens API Key R/W`)
- Queue IDs are extensions (`6000` Tech Support, `6010` Billing); queues appear as subscribers in `/users` too

## Critical gotchas (cost real incidents — read before coding)

1. **v2 `/cdrs` with `limit` > 100 silently switches to a reduced ~28-field schema** — callid fields vanish, transcription URLs are generated blank, HTTP 200 either way. Always `limit=100` + `start` offset pagination. Details: `references/v2-rest-api.md`.
2. **Scope-denied v2 `/statistics/*` endpoints return `200 + []`, never 401/403.** A 200 is not success — probe a known-busy 7-day window and require rows. Scope is per key: one key can be denied while another returns full stats. Details + verdict table: `references/v2-rest-api.md`.
3. **v1 writes return `202 Accepted`, not 200.** Checking `== 200` on an update/delete makes every successful write look like a failure.
4. **v1 returns XML unless you pass `format=json`** — and even with it, some error paths return HTML with a 200 status. Validate the body is JSON before parsing.
5. **v2 CDR field names are hyphenated** (`call-orig-call-id`, `talking-duration`). `source`/`destination`/`duration`/`disposition` are not real fields on this API.
6. **v1 client methods in Hermes swallow exceptions and return `[]`/`false`/`null`** — when reading Hermes code as reference, an empty result means "success with no rows" OR "any failure at all". Don't copy that pattern into anything that needs to distinguish them.
7. **`call-answer-datetime` lies on off-net forwarded legs** — it fires ~+1s when the SBC bridges the INVITE, answered or not. Any answered/abandoned metric that trusts it on forwards overcounts answers. And even full-schema CDRs occasionally carry a `prefilled-transcription-api` URL with blank callids that Netsapiens' own endpoint 403s. Details + the 4-signal readiness check: `references/cdr-field-semantics.md`.

## What's bundled

- **`references/v1-object-action.md`** — the full Hermes-verified v1 inventory: every object/action pair with params, filter conventions (`_LIKE` wildcards, `uid` vs `user`+`domain`), the DID treatment→application map, audio upload multipart shape, and OAuth login/caching. **Read before any v1 call.**
- **`references/openapi.json`** — the official NetSapiens API v2 OpenAPI 3.1 spec (329 paths, from docs.ns-api.com; labelled v45.0 when bundled, though the file's own `info.version` is `1.0.0` and its fetch date wasn't recorded). Grep/jq it for anything not covered by the verified references. InfoWest runs 45.1.3 (`ns.py v2 version`), which serves this spec; paths that exist only in the newer 46.0 docs 404 here, and so does a misspelled path, so check a 404 against the spec before blaming the build.
- **`references/v2-rest-api.md`** — verified v2 endpoints by area (call center and statistics, live calls, devices and registrations, inventory and capacity, audit log), the limit-flip and scope-denial gotchas in full, per-call tools (SIP trace, recording, transcript), E911 addresses and call control (both from the spec, unverified), what is 46.0-only, date formats, queue model, pagination.
- **`references/event-subscriptions.md`** — v2 webhooks: the `cdr` subscription that already feeds Hermes, the models, delivery rules (failed batches are dropped), create/renew/delete shapes, and upkeep. **Read before building an event-driven consumer or touching a subscription.**
- **`references/archiving.md`** — keeping CDRs, recordings and transcripts beyond platform retention: which endpoint and key for each, the recording leg-ID quirk, the `auth=` download URL, and the pull design. **Read before building a recording or CDR archive.**
- **`references/cdr-field-semantics.md`** — how to actually *interpret* CDRs: canonical call ID derivation, the 4-signal transcription-readiness check, disposition from the orig→through→term routing triplet, off-net answer-datetime unreliability, `adhoc.*`/agent-event filtering, direction-dependent role field mapping, CNAM sanitization, no-transcript classification heuristics, and the proven polling architecture. **Read before building anything that classifies, dedups, or reports on calls.**
- **`scripts/ns.py`** — stdlib-only CLI. `ns.py v1 <object> <action> key=value ...` and `ns.py v2 <path> [key=value ...] [--paginate [--max-pages N]] [--method POST|PUT|PATCH|DELETE]`. Handles OAuth password-grant login, token caching (expiry-aware, one cache per host and OAuth user), 202-vs-200 semantics, and warns on the 200+empty statistics pattern and on a v1 read that comes back exactly full (100 rows with no `limit`, where `mac read` is capped, or exactly `limit` rows). Both APIs return credentials in clear (v1 `mac` `*_pass`, v2 `device-sip-registration-password`, `voicemail-login-pin`, reseller SMTP passwords, conference `SipSipAuthKey` and PINs), and a recording's `file-access-url` carries an `auth=` token, so every read prints password, PIN and token values as `***` unless `--show-secrets` is passed; `object`/`action`/`format` are refused as key=value so they can't override the action the write gate checked. A non-JSON body (the HTML-with-200 error) exits 1. Three read-only task views work with a read-only key and exit 1 rather than report a partial list: `ns.py devices <domain> [--unregistered]` (registration state, never the passwords), `ns.py subs [<domain>]` (event subscription health), `ns.py inventory [<domain>]` (counts; platform-wide without a domain). `--paginate` is GET-only, stops after 200 pages by default with a `warning: stopped at N rows` on stderr, and errors out if the endpoint ignores `start`.
- **`.env.sample`** — credential env vars.

## Running live queries

```bash
# Setup once: copy .env.sample values into ~/.config/infowest/.env (auto-loaded; exported vars win)
python3 scripts/ns.py v2 domains/iwoffice/callqueues limit=200          # live queue state
python3 scripts/ns.py v2 domains/iwoffice/cdrs \
    "start_date=2026-07-10 00:00:00" "end_date=2026-07-11 00:00:00" --paginate
python3 scripts/ns.py v1 callqueue read domain=iwoffice                  # v1 equivalent
python3 scripts/ns.py devices iwoffice --unregistered                    # phones not registered
python3 scripts/ns.py subs                                               # webhook health
python3 scripts/ns.py inventory                                          # platform counts
python3 scripts/ns.py v1 phonenumber read "dialplan=DID Table" "matchrule_LIKE=%4355551212%"
```

Writes are dry runs until `--yes`: any v1 action other than `read`/`count`/`report` (`update`, `create`, `delete`, `deleteall`, `upload`), and any v2 `--method` other than GET, prints what it would send and exits 2. Confirm with the user before re-running with `--yes` to mutate subscriber/DID/device state — v1 credentials are full-power, and Hermes is the audited path for support actions.

## Cross-reference

- Hermes (Laravel support tool, v1 consumer): the `hermes` repo on git.infowest.dev — `app/Models/Netsapiens/API.php`
- n8n consumer (node configs, workflow pointers): the `devops/n8n` repo on git.infowest.dev — project skill `.claude/skills/n8n-netsapiens-integration/`, Call Identifier workflow `workflows-main/call-identifier/`
- Queue inventory: read it live with `ns.py v2 domains/iwoffice/callqueues limit=200` (`callqueue` = extension, plus `description`)
