# Event Subscriptions (v2 webhooks)

Netsapiens can push events to a URL instead of being polled. This file covers what exists on InfoWest's server, how to check a subscription's health, how to keep one alive, and what a consumer has to get right.

Two kinds of fact appear here and are kept apart: **verified live** on InfoWest's 45.1.3 server (read-only, 2026-11-18), and **vendor docs** (docs.ns-api.com), which were read but not tested. The 46.0 docs are far more detailed than the 45.0 ones; where a rule comes only from 46.0 it is marked, because InfoWest runs 45.

## Contents

- [What exists at InfoWest](#what-exists-at-infowest)
- [Checking health](#checking-health)
- [Models](#models)
- [Delivery behavior](#delivery-behavior)
- [Create, renew, delete](#create-renew-delete)
- [Upkeep](#upkeep)
- [Consumer rules](#consumer-rules)

## What exists at InfoWest

Verified live: one subscription, model `cdr`, domain `iwoffice`, scope Super User, geo support on, posting to Hermes at `/api/webhooks/netsapiens/calls`. About 253,500 posts and 59 failed posts as of 2026-11-18. It expires 2045-05-25, which matches the documented default of 20 years for a subscription created with an API key.

In the `hermes` repo (master as of 2026-11-18) the receiver is `App\Http\Controllers\API\Webhooks\NetSapiensController::calls`: it writes each payload to the `netsapiens` log channel and returns 202, and nothing else consumes the feed. No code in that repo creates or renews the subscription, so it has no automated upkeep; where it was created from is not recorded.

Before adding a second CDR consumer, decide whether it should share this feed (Hermes fans out) or get its own subscription. Two independent consumers each need their own gap handling.

## Checking health

```bash
python3 scripts/ns.py subs               # every subscription the key can see
python3 scripts/ns.py subs iwoffice      # one domain
python3 scripts/ns.py v2 subscriptions   # raw rows
```

`ns.py subs` prints the subscription ID, model, domain, status, post and error counters, expiry and the post-URL host (never the full URL), and warns when status is not `active` or expiry is within 30 days. The ID is needed to renew or delete, but it is also the value a receiver checks posts against (see Delivery behavior), so keep `subs` output and raw `v2 subscriptions` rows out of tickets and chat; the stderr warnings leave the ID out. Reading the fields:

| Field | Meaning |
|---|---|
| `status` | `pending` until the first successful send, then `active`; repeated errors over an interval set `error`, which clears after a clean interval (vendor docs) |
| `posts-count` | Cumulative posts, **including failed attempts** (vendor docs) |
| `error-count` | Cumulative failed posts. One read says nothing about whether delivery is failing now: read twice and compare |
| `subscription-expires-datetime` | Real expiry. Delivery stops then |
| `subscription-creation-datetime` | **Not the creation time on this server.** Verified live: it returned the time of each read. Don't use it for age |
| `current-active-server` / `preferred-server` | Which core server is delivering, and which one it fails back to |

## Models

One subscription carries one `model`; subscribe once per model you need. From the spec enum and the vendor guide (https://docs.ns-api.com/docs/event-subscriptions-1):

| Model | Emits |
|---|---|
| `cdr` | One event when a call completes |
| `call` | Every create, update and remove of an active call (`remove: yes` marks the end) |
| `call_origid` | Like `call`, keyed on the originating call ID, so it omits term-side events (multi-ring, transfers) |
| `agent` | Every agent entry change: availability and queue membership. There is no separate queue model |
| `presence` | A small subscriber-like presence dataset |
| `subscriber` | One event per subscriber update, with most user fields |
| `voicemail` | One event per recorded voicemail, after a built-in delay |
| `message` / `messagesession` | One event per chat or SMS received / per session update |
| `auditlog` | One event per audit entry. Super User only |
| `auditlog_lite` | Create and delete events for domain, user, reseller, callqueue, agent, conference, phonenumber. Phone-number events fire only for API changes, not admin-UI changes |

The 46.0 docs add `device` and `domain` models. Payload field lists are not documented for any model, and the 46.0 docs say events use internal platform field names rather than the hyphenated v2 names. Capture real payloads before writing a parser; the Hermes `netsapiens` log is a ready sample for `cdr`.

## Delivery behavior

Vendor docs, not verified live:

- Delivery is an HTTP POST of a JSON array of event objects. The guide says the platform checks for events every 3 seconds; the 46.0 reference says a batch goes out every 500 ms. Either way it is near-real-time, not real time.
- The `X-Correlation-ID` header carries the subscription ID. No signature or credential is sent, so treat that ID as a shared secret and check it on every post, and allowlist the core servers' addresses if the receiver can.
- With geo support on (the default), servers hand the subscription over when the active one fails, after 60 seconds of stability.
- **Failed batches are not retried** (46.0 reference): a response code above 302, a connection failure, a TLS error, or no reply in 15 seconds loses that batch. Failures never disable the subscription. This is the main design fact: a webhook is a trigger, never the system of record.

## Create, renew, delete

All three are production writes to the phone platform. None was run in the 2026-11-18 session; shapes below are from the spec and vendor docs. `ns.py` treats them as dry runs until `--yes`, and changing or removing the Hermes feed needs the user's explicit confirmation first.

| Action | Request | Notes |
|---|---|---|
| Create | `POST /subscriptions` (or `/domains/{d}/subscriptions`) with `model`, `post-url`, optional `domain`, `user`, `subscription-geo-support`, `preferred-server`, `subscription-expires-datetime` | `domain: "*"` needs Super User scope. `409` if a matching subscription already exists. Blank expiry means 20 years with an API key, or the token's own expiry with an OAuth token, which is short |
| Renew | `PUT /subscriptions/{id}` with a later `subscription-expires-datetime` (`YYYY-MM-DD HH:MM:SS`, UTC) | Returns 202. `domain`, `user` and `reseller` can't be changed; delete and recreate instead (46.0 docs) |
| Reset counters | `PUT /subscriptions/{id}` with `error-count: 0` and/or `posts-count: 0` | Only `0` is accepted |
| Delete | `DELETE /subscriptions/{id}` | The docs also require `subscription_id` in the body. Returns 202 |

Create subscriptions with an API key rather than a short-lived OAuth token, so the default expiry is 20 years rather than the token's lifetime. On 46.0, a non-Super-User create is refused with 400 when `post-url` resolves to a private, loopback, link-local or CGNAT address, and expired subscriptions are deleted about 8 hours after expiry.

## Upkeep

The public prior art is the Acrobits subscription manager (https://doc.acrobits.net/guides/netsapiens-subscription-manager/): a oneshot job on an hourly systemd timer with a randomized delay and catch-up after downtime, which recreates missing subscriptions, repairs broken ones, and picks up new domains. Its guide does not say how it detects "broken".

For InfoWest a lighter version of the same idea fits, since there is one long-lived subscription:

1. On a timer (hourly is plenty), read `ns.py subs --json`.
2. Alert when the expected subscription is missing, when `status` is not `active`, or when `error-count` rose since the previous read. Store the previous counter; the value is cumulative.
3. Alert well ahead of `subscription-expires-datetime`, and renew with a PUT after a human confirms.
4. Recreate a missing subscription only with confirmation, and only from a recorded definition (model, domain, post-url), so a repair can't quietly point the feed somewhere new.

Because failed batches are dropped, pair any subscription with reconciliation against the read API. For `cdr` that is the windowed poll in `cdr-field-semantics.md`, run less often than it would be as the primary path.

## Consumer rules

- **Return 2xx fast and do the work afterwards.** A slow receiver times out at 15 seconds and loses the batch. Hermes returns 202 immediately, which is the right shape.
- **Treat a `cdr` event as a trigger.** Re-read the CDR through `/domains/{d}/cdrs` for the full hyphenated row, and expect the transcription to lag by minutes (readiness check: `cdr-field-semantics.md`).
- **One call yields many `call` events** (ringing, answer, multi-ring legs, transfers). Define the terminal event yourself (`remove: yes`) rather than counting posts.
- **`voicemail` events can arrive before the transcript is ready.** Re-read the voicemail.
- **Deduplicate.** Failover and geo support can deliver the same event from more than one server; upsert on the canonical call ID.
- Payloads carry caller numbers and names, which are CPNI. Keep them out of general application logs and outside services.
