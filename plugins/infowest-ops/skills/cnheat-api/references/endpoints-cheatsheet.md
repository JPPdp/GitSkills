# cnHeat endpoints cheat sheet

Quick map from "what does the user want?" to the right endpoint. For full request/response detail, read the operation in `references/openapi.json` (relative to this skill's directory).

The full API is 21 paths across 9 tags. This sheet lists every path with a one-line use-case, because the surface is small enough to keep on one page.

## Auth (tokens)

| What you want                 | Method | Path                                |
|-------------------------------|--------|-------------------------------------|
| Mint initial access + refresh | POST   | `/api/v1/oauth/token`               |
| Refresh both tokens           | POST   | `/api/v1/oauth/token/refresh`       |

Access TTL ~15 min, refresh TTL ~24 h. Both rotate on every refresh call.

## Pre-qualification (the "scoring" surface)

This is the heart of cnHeat for fixed-wireless ops — answering "can we serve this address?" against pre-computed coverage predictions.

| Order | What you want                                                | Method | Path                                       | Cost     | Kind     |
|-------|--------------------------------------------------------------|--------|--------------------------------------------|----------|----------|
| 1     | Rooftop coverage for an address (preferred first try)        | POST   | `/api/v1/prequal/building_analysis`        | Free     | Lookup   |
| 2     | Fallback: covering sites + predicted RSL at one lat/lon      | GET    | `/api/v1/prequal/point_analysis/`          | Free     | Lookup   |
| ⚠️    | Virtual heatmap + patch sampling (only when asked)           | POST   | `/api/v1/prequal/patch_analysis`           | 1 credit | **Compute** |

**Default lookup flow for "is this address covered?":** try `building_analysis` first; if the rooftop isn't in cnHeat's database (**406** with `{"response": "No buildings found."}`) fall back to `point_analysis`. The other two 406 bodies are not fallback cases: `"No coverage found."` is a real negative for that project, and `"No predictions found."` means the project doesn't cover the point at all — branch on the `response` text (see `overview.md`). Both answer against existing pre-computed data, so repeated calls are idempotent and free.

**Do not auto-run `patch_analysis`.** Despite the name, it is not "point_analysis for an area" — per Cambium, it generates a fresh virtual heatmap on the backend for every radio within `max_distance` of the input point and then samples the patch against those heatmaps. Slow, metered, non-idempotent, and the heatmaps aren't persisted (they exist only for the duration of the call). Only invoke it when the user explicitly asks for a patch / area / prequalification compute.

`building_analysis` requires Cambium's rooftop database to know about the building. It's specifically for "is the roof of this address covered?" — more nuanced than point analysis because rooftop antenna placement is modeled. `point_analysis` is the safer fallback because it works at any lat/lon, just with coarser fidelity.

## Sites and radios (your deployment in cnHeat's model)

| What you want               | Method        | Path                              | Cost     |
|-----------------------------|---------------|-----------------------------------|----------|
| List sites in the project   | GET           | `/api/v1/sites`                   | Free     |
| Add a site                  | POST          | `/api/v1/sites`                   | 1 credit |
| Update a site               | PATCH         | `/api/v1/site/{site_id}`          | Free     |
| List radios at a site       | GET           | `/api/v1/radios/{site_id}`        | Free     |
| Add a radio to a site       | POST          | `/api/v1/radio/{site_id}`         | Free     |
| Read one radio's details    | GET           | `/api/v1/radio/{radio_id}`        | Free     |
| Update a radio              | PATCH         | `/api/v1/radio/{radio_id}`        | Free     |
| Delete a radio              | DELETE        | `/api/v1/radio/{radio_id}`        | Free     |

Path conventions are inconsistent: `/sites` (plural) for collection-level GET/POST but `/site/{id}` (singular) for one-resource ops. Same for `/radios/{site_id}` (radios at site) vs `/radio/{radio_id}` (one radio). Be deliberate with the URL when copying patterns.

Live-behavior notes (spec is silent on all of these):
- `POST /api/v1/sites` **requires a `credits` field** — the credit *type* string to burn (e.g. `"pcredit12"`); list valid types via `GET /api/v1/credits`.
- `GET /api/v1/radios/{site_id}` returns only `{id, name}` per radio — full RF params need `GET /api/v1/radio/{radio_id}` per radio.
- `PATCH`/`DELETE` return message bodies like `{"response": "Radio details updated."}` with **no id** — don't use "has an id" as the success check.
- **Response verbs are inconsistent across resources**: radio delete returns `{"response": "Radio <id> deleted.", "status": "success"}` but **prediction delete returns only `{"status": "success"}`** (no "deleted" verb, no id). A substring-"deleted" success predicate false-negatives on predictions — accept `status == "success"` too (live-verified 2026-08-07, InfoWest executor fleet).
- **The API 502s under rapid same-endpoint bursts**: ~35 back-to-back `GET /api/v1/predictions` calls tipped Cambium's gateway into `502 Bad Gateway` (2026-08-08, InfoWest standard project). One fetch per task, cache the list — in n8n, `executeOnce: true` on any HTTP node fed by a multi-item stream.

## Predictions (the coverage maps)

| What you want                                | Method | Path                                          |
|----------------------------------------------|--------|-----------------------------------------------|
| List all active predictions for the project | GET    | `/api/v1/predictions`                         |
| Submit a new prediction (async)              | POST   | `/api/v1/predictions`                         |
| Job-status view                              | GET    | `/api/v1/predictions/jobmanagement`           |
| Rename a prediction                          | PATCH  | `/api/v1/prediction/{prediction_id}/rename`   |
| Delete a prediction                          | DELETE | `/api/v1/prediction/{prediction_id}`          |

Two prediction categories returned in the list response:
- `heatmap` — single-site coverage map
- `towereval` — multi-site evaluation

Prediction generation is asynchronous and slow (minutes to hours). Don't block; let it queue and poll. Keep **≤5 active jobs** (count `pending`/`running`/`submitted` from `jobmanagement`) before submitting more. Build status comes ONLY from `jobmanagement` — names are never server-decorated (a `(Analyzing)` name is InfoWest's manual marker for temporary tower-eval predictions, not an in-flight flag).

**Only the NAME is wrong** (e.g. the site was renamed — predictions snapshot names)? `PATCH /api/v1/prediction/{id}/rename` `{"name": …}`. Free, instant, keeps the built model and its `id`. Do not rebuild just to fix a name.

**Radio membership / RF actually changed?** There is no membership update, so you must replace — and duplicate names are rejected, so a same-name create-before-delete is impossible. To replace with no uncovered window, use the temp-name dance: POST under `"<final name> (rebuilding)"` → confirm the new id → DELETE the old (**singular** path) → PATCH rename to the final name.

**Mind the singular/plural split**: collection ops are `/predictions`, single-resource ops are `/prediction/{id}`. A DELETE against the plural path 404s — and behind n8n's `neverError: true` that failure is invisible (InfoWest's processor shipped that typo and silently orphaned every prediction it "replaced").

## Antennas (catalog)

| What you want                              | Method | Path                                       |
|--------------------------------------------|--------|--------------------------------------------|
| List supported antennas at a frequency     | GET    | `/api/v1/antennas?frequency={frequency}`   |

`frequency` is in **GHz** (spec: 2.3–74.52; live-verified 2026-08-07 with 3.6 / 5.5 / 6.1 / 28.0 / 64.8). The `required` param is enforced: omitting it returns 406 `Missing frequency in request.`, and the bare singular path `/api/v1/antenna` doesn't exist (404). Response objects are `{id, antenna}` — the `antenna` string embeds vendor, beamwidth, gain, part number, and supported range, e.g. `"RF-30 Degree Horn Antenna(30°)-18.4dBi HG3-TP-S30 (5100-6400)-(D)"`.

Catalog quirks that bite mapping/sync tooling (all live-verified, InfoWest 2026-08-07):
- **The same UUID can appear at multiple query frequencies with DIFFERENT display gain** (frequency-dependent gain baked into the name): ePMP4500 `75c1c4e3` shows 17.2 dBi @5.5 and 17.9 dBi @6.1. Merge per-frequency pulls by UUID; don't treat the name string as stable.
- **Near-twin entries model physical variants of one antenna** — pick by label, never assume one physical antenna = one UUID: AH90WB exists as 2x2 (`…a0192e8a7ff5`, plain label) AND 4x4 (`…7ff6`, "4x4" in label — dual horn, same pattern); the HG3-TP-A20-30 asymmetric horn has separate entries per mounting orientation ("RF-20 Degree (20°)" vs "RF-30 Degree (30°)", both 20.5 dBi). Vendor product FAMILIES split the same way: UBNT Titanium `AM-V5G-Ti` is 21 dBi @60° but the MidBand `AM-M-V5G-Ti` is 17 dBi @60° — a mapping table keyed on name similarity or majority vote conflates them (InfoWest's antenna map did, 2026-08: both variants voted onto the 21 dBi entry, leaving two radios modeled 4 dB hot). Map by exact model string.
- A radio's `antenna` field (in `GET /radio/{id}`) is this catalog UUID; changing the modeled antenna is a free radio PATCH (full 11-field RF replay still required).

## Credits and subscriptions

| What you want                       | Method | Path                                              |
|-------------------------------------|--------|---------------------------------------------------|
| Read remaining API credits          | GET    | `/api/v1/credits`                                 |
| List per-site subscriptions         | GET    | `/api/v1/subscriptions`                           |
| Renew a site's subscription (spends a credit) | PATCH  | `/api/v1/subscription/{site_id}/renew`  |
| Terminate a site's subscription     | PATCH  | `/api/v1/subscription/{site_id}/terminate`        |

Subscriptions are the per-site billing entitlement — separate from API credits. A site needs an active subscription before predictions on it return non-trivial data.

## Users (admin)

| What you want                       | Method      | Path              |
|-------------------------------------|-------------|-------------------|
| List project users                  | GET         | `/api/v1/users`   |
| Add a user                          | POST        | `/api/v1/users`   |
| Change a user's permission          | PATCH       | `/api/v1/user`    |
| Remove a user                       | DELETE      | `/api/v1/user`    |

PATCH and DELETE here use the singular `/user` path with the target user identified in the request body — different shape from the radio/site endpoints. Read the request body schema carefully.

## What's *not* in the API

- No webhook / push for prediction completion — you must poll.
- No way to download the raw coverage raster — point/patch/building analysis are the only ways to query coverage data.
- No batch operation for prequal queries — one HTTP call per lat/lon.
- No project-management endpoints — projects are managed only in the cnHeat UI.
