# Archiving CDRs, Recordings and Transcripts

Read this before building anything that keeps call data longer than Netsapiens does: a recording archive, a CDR warehouse, a transcript store. It covers which artifact comes from which endpoint, the key that ties them together, and the pull design that doesn't lose rows.

Facts marked **verified** were probed read-only on InfoWest's 45.1.3 server on 2026-11-18. Facts marked **vendor docs** come from docs.ns-api.com and were not tested; several come only from the 46.0 docs and may not hold on 45.

## Contents

- [Why archive](#why-archive)
- [The three artifacts](#the-three-artifacts)
- [Recordings](#recordings)
- [Pull design](#pull-design)
- [Handling](#handling)
- [Prior art](#prior-art)

## Why archive

CDRs, recordings and transcriptions age out of Netsapiens. The retention periods are not documented by the vendor and were not measured here; `GET /domains/{d}/quotas` returns `ageLimit`, `countLimit`, `sizeLimit` and `timeLimit` per domain, but the docs do not say what those limit or in what units. Treat any call older than a few weeks as possibly gone until you have checked a known old call yourself.

## The three artifacts

| Artifact | Endpoint | Key | Notes |
|---|---|---|---|
| CDR row | `GET /domains/{d}/cdrs` | canonical call ID (see `cdr-field-semantics.md`) | `limit=100` plus `start` paging only; above 100 the schema degrades (`v2-rest-api.md`) |
| Recording | `GET /domains/{d}/recordings/{callid}` | a call ID from the CDR | Returns metadata and a download URL, not audio |
| Transcript | the CDR's `prefilled-transcription-api` path | `call-intelligence-job-id` + month + call IDs | Summary, topics, sentiment-tagged segments. **A read-only API key gets 403** here ("Apikey being used is for read only actions", 6 of 6 calls); the n8n pipeline fetches transcripts with a read/write key |

On 46.0, `GET /domains/{d}/vcon/{cdr_id}` returns legs, recording, transcript and summary as one document (vendor docs). It 404s on 45.

## Recordings

Verified:

- `GET /domains/{d}/recordings/{callid}` returns a **list**; one call can have several recordings (a probed call had 3).
- **Which leg's call ID matters.** The recording hangs off the leg on the tenant's own domain: across 8 recorded office calls, the 3 inbound ones answered on `call-term-call-id` and 404'd on `call-orig-call-id`, and the 5 outbound ones did the reverse. Pick by direction (orig domain equals the tenant domain means outbound, so use the orig ID), fall back to the other ID, and treat 404 from both as "no playable recording". The 46.0 docs agree that either leg may hold it and that recordings still converting or failed are not returned. That 404 reads "The requested resource could not be found", which is different from the "No Route Found" of a bad path.
- URL-encode the call ID: it contains `@` and can contain other reserved characters.
- Fields: `call-id`, `call-recording-status` (seen: `converted`), `call-recording-started-datetime`, `call-recording-ended-datetime`, `file-duration-seconds`, `file-size-kilobytes`, `file-access-url`, `call-recording-remote-wav`, `call-recording-remote-wav-size-kilobytes`, `call-recording-remote-storage-config-id`, `call-recording-retrieved-datetime`, `call-recording-match-pattern`, `geo-call-id`.
- `file-access-url` points at a different host than the API and carries an `auth=` query value. It is a bearer credential for the audio: anyone holding the URL can download it. `ns.py` prints it with `auth=***`; pass `--show-secrets` only in the step that actually downloads, and never write the full URL to a log, a ticket or a chat message.

Vendor docs (46.0, not verified on 45):

- The URL is a signed link that expires 180 minutes after `call-recording-retrieved-datetime`. Re-read the recording for a fresh one; don't store the URL as the archive pointer.
- Default audio is the original WAV. `convert=` on the play URL offers `aac`, `ogg`, `wav16`; `download` forces a file response.
- The `...-kilobytes` fields are documented as bytes. Compare against a downloaded file before using them for an integrity check.
- A per-user variant exists: `GET /domains/{d}/users/{u}/recordings/{callid}`.

Whether a call was recorded at all is a configuration matter: `recording-configuration` on a queue takes `yes`, `yes-with-transcription`, `yes-with-transcription-and-sentiment` or `no`. A call with no `call-intelligence-job-id` has no transcript; whether it has a recording has to be asked of this endpoint.

## Pull design

The production CDR pipeline (n8n Call Identifier, described in `cdr-field-semantics.md` under "Polling architecture that works") already solves the hard parts. An archiver is that pipeline plus downloads:

1. **Bounded windows.** Pull CDRs in windows of 30 minutes to a few hours with `limit=100` and `start` paging. Overlap consecutive runs (the production lookback is 2 hours) so late CDRs and late transcripts are picked up.
2. **Upsert on the canonical call ID.** Overlapping windows and re-runs must be idempotent. Refuse a batch where most rows lack both call-ID fields; that is the reduced-schema signature.
3. **Transcript when ready.** Use a key that is allowed to read transcriptions (not a read-only one). Apply the 4-signal readiness check; fetch `prefilled-transcription-api` only when it passes, and revisit not-ready rows on the next run rather than marking them empty.
4. **Recording after the CDR.** For each row that should have audio, read `/recordings/{callid}` (the tenant-side leg's ID, then the other), download `file-access-url` straight away, and store the file under a name derived from the canonical call ID. Write to a temporary name and rename on completion so an interrupted download is never mistaken for a finished one. Record size and a checksum.
5. **Retry with a ceiling.** A 404 can mean "still converting"; retry over the following hours, then record "no recording" explicitly so the gap is visible.
6. **Trigger plus backstop.** The `cdr` event subscription can trigger step 1 for a single call within seconds, but failed webhook batches are dropped (`event-subscriptions.md`), so keep the windowed pull as the system of record and run it on a timer regardless.
7. **Go easy on the platform.** Run serially. Rate limits are not documented; nothing here needs parallel requests.

Counting without pulling rows: `GET /domains/{d}/cdrs/count` with the same date window returns `total`, `minutes` and `seconds`, and `total` matched the paged row count on two separate windows. Use it to reconcile an archive run (rows archived against rows reported) before trusting the archive.

## Handling

- Recordings, transcripts and CDR rows are CPNI and often carry PII. Store them only in company systems, and get approval before sending any of it to an outside service, including a third-party transcription or AI API.
- Keep call content, caller numbers and download URLs out of logs. Log the canonical call ID and an outcome.
- Decide the archive's own retention before filling it. An archive that keeps everything forever becomes a liability and a discovery target.
- A request for call records or recordings from law enforcement or under legal process is not an archiving task: use the `law-enforcement-response` skill (infowest-legal pack; without it, hand the request to whoever handles legal process rather than pulling records yourself).

## Prior art

Named for their patterns; nothing here is vendored, and none of it should be pointed at InfoWest credentials without review.

- `AllanAV/n8n-NetSapiens-CDR-pipeline`: daily CDR pull into Postgres with offset paging and upsert on the CDR ID. Its weekday-only schedule skips weekend calls unless changed, a reminder to reconcile counts.
- `DallanL/NCVault`: an archiver for CDRs, recordings and transcripts. Its open roadmap is a useful checklist of what an archiver needs: download retries, atomic `.part` writes with checksum verification, log scrubbing, filename sanitizing, retention and secure purge.
- `dszp/netsapiens-lib`: a TypeScript client whose list calls refuse to return a partial result. `ns.py`'s task views and `--paginate` follow the same rule.
