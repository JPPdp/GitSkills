# cnHeat API overview

Reference for auth, response shape, metering, live response-shape gotchas, and the asynchronous prediction lifecycle. Read this when implementing a cnHeat integration or answering a question whose answer is not in the spec itself.

## What cnHeat models

cnHeat is a propagation prediction engine. You give it the locations and configurations of your radios (APs) and it pre-computes coverage maps over the surrounding terrain using DSM (digital surface model) data. Once a prediction is built, you can query it for free via point/building analysis (patch analysis is a metered fresh compute, not a lookup) to ask "what coverage would an SM at this lat/lon get from these sites?"

The data hierarchy:

```
Project (one per credential pair)
└── Site                       (a geographic site you operate from, e.g. a tower)
    ├── Radio                  (an AP at the site — antenna model, height, azimuth, tilt, power, frequency)
    └── Prediction             (a pre-computed coverage map, generated asynchronously)
        ├── category: heatmap     (per-site coverage prediction)
        └── category: towereval   (multi-site tower-evaluation prediction)
```

A `site` corresponds roughly to what an ISP would call a tower / POP. A `radio` is one Cambium AP face. Coverage is generated per radio configuration.

Operators commonly run **one project per frequency product** (e.g. a standard 5/6 GHz + CBRS project, a 60 GHz project, a 28 GHz project), each with its own credential pair. A complete serviceability answer means querying every product set and merging — see the multi-product section in SKILL.md.

## Auth (custom OAuth-ish, not RFC OAuth 2.0)

The spec description says "OAuth 2.0," but the actual flow does not match any RFC grant. It is a custom token-mint exchange that takes JSON in the request body, not form-encoded credentials in an Authorization header. Code accordingly.

### Step 1: Mint tokens

```
POST /api/v1/oauth/token
Content-Type: application/json

{
  "client_id": "...",
  "client_secret": "..."
}
```

Response:

```json
{
  "access_token":  "<base64-ish opaque string>",
  "access_expires_at":  "2026-05-12T15:00:00.000000",
  "refresh_token": "<base64-ish opaque string>",
  "refresh_expires_at": "2026-05-13T14:45:00.000000"
}
```

The token is NOT actually a JWT, despite `bearerFormat: JWT` in the spec — it's an opaque token. Treat it as such.

### Step 2: Authenticated calls

```
GET /api/v1/sites
Authorization: Bearer <access_token>
```

### Step 3: Refresh before expiry

```
POST /api/v1/oauth/token/refresh
Content-Type: application/json

{"refresh_token": "<refresh_token>"}
```

Returns a fresh `access_token` + new `refresh_token` (each refresh call rotates both).

### TTLs and refresh strategy

- **Access token: ~15 minutes.** Refresh at ~12 minutes to leave margin for clock skew.
- **Refresh token: ~24 hours.** If your service runs longer than a day, you must mint new tokens via `/oauth/token` again before the refresh token expires.
- The `*_expires_at` fields are ISO-8601 strings without timezone — treat them as UTC.

Cache tokens in memory only. They are bearer credentials; never persist to disk except briefly during interactive CLI use if you really need them across processes.

## Response envelope

List endpoints return:

```json
{
  "count": 12,
  "objects": [ {...}, {...} ]
}
```

Note: no `paging` block, no `offset`, no `limit`, no `next_continuation_token`. cnHeat v1.0 does not paginate — list endpoints return the full set. This is fine at the current scale but worth knowing if you build a generic client expecting pagination.

Single-resource and action responses are operation-specific; check the spec.

Errors are typically `{ "message": "..." }` with the appropriate HTTP status. 403s commonly mean "you don't have a credit-bearing subscription for the site you're querying."

## Metering and credits

Three calls consume cnHeat credits:

| Endpoint                                        | Cost / behavior                                                                  |
|-------------------------------------------------|----------------------------------------------------------------------------------|
| `POST /api/v1/prequal/patch_analysis`           | 1 credit per call — **runs fresh propagation compute**, slow, not idempotent     |
| `POST /api/v1/sites`                            | 1 credit per call — creates a new site in the cnHeat project                     |
| `PATCH /api/v1/subscription/{site_id}/renew`    | spends a credit of the type in its required `credits` body field (spec; not live-verified) |

Everything else — including `building_analysis`, `point_analysis`, predictions list/submit/poll, radio CRUD, subscription listing and terminate, antenna catalog, user management, and credit balance — is free. List endpoints, point/rooftop lookups, and other updates are unmetered. The skill's job is to keep the model from accidentally hitting a metered call without explicit user consent; `cnh.py` refuses every non-GET except the free `building_analysis` POST unless `--yes` is given, and warns on the three metered ones.

Cambium offers 100 free credits per month. Beyond that, the SKU is HT-SUB-API-5K (5,000 credits for $250 — ~$0.05/call).

Read remaining balance via `GET /api/v1/credits`. Always check before running these in a loop. Before any metered call, surface the expected spend to the user.

### `patch_analysis` is structurally different from the other prequal endpoints

The three prequal endpoints look like cousins in the spec but they aren't:

- `point_analysis` is a **read** against existing predictions at a single lat/lon. Free.
- `building_analysis` is a **read** against existing rooftop coverage data. Free. Returns **406 NOT ACCEPTABLE** + `{"response": "No buildings found.", "status": "failure"}` if the building isn't in cnHeat's database (live-verified). The same 406 has two other bodies (live-verified 2026-10-04): `"No coverage found."` (building found, nothing reaches it at the requested heights: a real negative) and `"No predictions found."` (the project has no prediction covering the point, e.g. a mmWave project queried outside its coverage area: neither an error nor a building verdict). Branch on the `response` text.
- `patch_analysis` is a **compute**. Per Cambium (community thread linked below), each call generates a *virtual* heatmap on the backend for every radio within `max_distance(m)` of the input point, then samples the small patch (1-60m radius, default 10m) and returns aggregated stats per radio per site. The virtual heatmaps are not persisted and aren't visible in the cnHeat UI — they exist only for the duration of the call. Same input twice → two independent computations, two credits, potentially different runtimes.

The practical rule: if you can answer the user's question with point_analysis or building_analysis, do that. Reach for patch_analysis only when the user explicitly asks for a *patch*, *area sweep*, or *prequalification analysis* over a region — and confirm the credit spend with them before firing it.

### Useful patch_analysis behaviors worth knowing

When the user does ask for a patch_analysis, these defaults and filters are good to surface:

- The API automatically filters out radios whose sector beam is not aimed within ±15° of the input point. You don't need to pre-filter your `radiolist` for directional sectors.
- `report_signal_percentile` (default 1) aggregates over the sampled pixels. Setting it to e.g. 75 means "discard the strongest 25% of pixel signals and report the 75th percentile" — useful for getting a realistic typical-signal estimate rather than the cherry-picked peak.
- `signal_cutoff(dBm)` drops weak pixels before the percentile aggregation; -100 (default) keeps everything, -72 is typical for a serviceability cutoff.
- `height_above_clutter(m)` results are discarded automatically when the clutter at that pixel is a tree (only rooftops count). So setting a height-above-clutter while keeping height-above-ground gives you the right answer for "what if the antenna is on the roof OR on a pole in the yard?".
- `radiolist` is the right knob if you want to score a single candidate AP — pass just that radio's UUID and you'll pay one credit for a focused analysis rather than a fleet sweep.

Source: Cambium community thread, "Prequal: Patch_Analysis Endpoint Explained" (Seth Poche, Jul 2025) — https://community.cambiumnetworks.com/t/prequal-patch-analysis-endpoint-explained/106463

## Prediction lifecycle

Predictions are asynchronous. Submitting a prediction:

```
POST /api/v1/predictions
```

queues a job and returns a job identifier. The work happens server-side and can take many minutes (heatmaps) to hours (large tower-eval predictions). Two ways to check:

- `GET /api/v1/predictions` — list active predictions for the project, includes status.
- `GET /api/v1/predictions/jobmanagement` — explicit job-status endpoint.

Don't poll faster than every ~30-60 seconds. The work isn't bottlenecked by your client.

Observed build times (InfoWest production, 2026-08): small 5 GHz sector predictions ~13–15 min;
large 3 GHz CBRS predictions ~1h45m. With the ≤5-concurrent-job server throttle, a 225-prediction
bulk rebuild drained in ~30 h wall-clock — budget fleet-wide rebuild storms in days, not hours,
and batch them if reviewability between chunks matters.

### Server-side job concurrency (throttle your submissions)

cnHeat only works a handful of prediction jobs at once. Production experience (InfoWest's queue-based prediction processor): count jobs with status `pending`, `running`, or `submitted` from `/predictions/jobmanagement`, and hold new `POST /api/v1/predictions` submissions while **≥5 are active**. Dumping a large batch doesn't make it finish faster; it just makes job status harder to reason about. For bulk rebuilds, drive submissions from a queue with a claim/lease + retry model rather than fire-and-forget.

### Rename vs rebuild — pick the cheap one (updated 2026-08-06)

**Only the name is wrong** (site renamed, naming-convention change — predictions snapshot names at build time): **`PATCH /api/v1/prediction/{prediction_id}/rename`** with `{"name": "..."}` → `{status, response}`. Free, instant, preserves the built coverage model and its `id`. Never rebuild just to fix a name (InfoWest's Round-2 rename rebuilt 98 predictions that could have been renamed — hours of compute for nothing).

**Radio membership or RF changed**: rebuild is required — there is no endpoint to change a prediction's `radio_list`. Find the old prediction by name in `GET /api/v1/predictions` (a stable convention like `"{site_name} 60GHz (Active)"` makes this reliable). Two server behaviors shape the safe order:

- **Duplicate prediction names are rejected**, so you can't create the replacement under the final name while the old one exists.
- A naive delete→create leaves the site with NO prediction if the create then fails.

**Gapless replacement (temp-name dance)**: `POST /predictions` under `"<final name> (rebuilding)"` → confirm the returned `id` → `DELETE /api/v1/prediction/{old_id}` → `PATCH /prediction/{new_id}/rename` to the final name. Any step failing leaves the site covered (worst case: a duplicate to clean up later).

**Singular/plural trap**: collection ops are `/predictions` (GET/POST, `/predictions/jobmanagement`); single-resource ops are `/prediction/{id}` (DELETE, `/rename`). A DELETE against the plural path 404s — and behind an n8n HTTP node's `neverError: true` that 404 is invisible: InfoWest's prediction processor shipped exactly this typo and silently orphaned every prediction it ever "replaced" (found 2026-08-06). If a delete seems to do nothing, check the path first.

**Names never indicate build state** (corrected 2026-08-07): the server does not decorate a building prediction's name — it carries its exact submitted name throughout. It is **not** reliably in `GET /predictions` until its build finishes, though: `jobmanagement` lists it from submit, and a dedup or existence check against `/predictions` can miss an in-flight prediction (live-verified 2026-08-14; that lag caused a re-queue race, see SKILL.md). Poll `jobmanagement` for status and to confirm a submit landed. The `(Analyzing)`/`(analyzing)` suffix seen in InfoWest data is a **human naming convention** marking temporary tower-evaluation predictions (modeled coverage for a non-active tower) — exclude those from serviceability answers, case-insensitively.

## Live response shapes the spec doesn't tell you

Learned from production sync tooling; the spec under-documents all of these:

- **`GET /api/v1/radios/{site_id}` returns skeletal objects** — only `{id, name}` per radio. Full RF parameters (azimuth, height, tilt, power, frequency) require a follow-up `GET /api/v1/radio/{radio_id}` per radio. Diff/sync tools must do the N+1 fetch and should preserve the radio id before overwriting state with the detail response.
- **Write ops return message bodies; rejections can look like successes.** Live-verified shapes: Create → `{"id": "...", "response": "Radio created."}`; Update → `{"response": "Radio details updated."}` (no `id`); Delete → `{"response": "Radio <id> deleted.", "status": "success"}`; create rejection → `{"response": "Site <=> Radio distance > 100m"}` (no `id`, no error wording — radios must be within 100 m of the site pin; a `{lat, lon}` site PATCH moves the pin at most 100 m (§ Site writes), and a larger move needs Cambium support (SKILL.md, "Radios must sit within 100 m")). Success detection via "response has an id" misclassifies every update/delete; "any non-error message" misclassifies rejections. Safe predicate: `id` present, OR message contains a created/updated/deleted verb.
- **`POST /api/v1/sites` requires `credits`** — a string naming the credit *type* to consume (e.g. `"pcredit12"`). Valid types come from `GET /api/v1/credits`. The create fails without it.
- **`POST /api/v1/predictions` body**: required `name` (string) + `radio_list` (array of radio UUIDs); optional `subscribers` (comma-separated emails notified on completion), `install_height` (0-329 ft), `install_reference` (`'Clutter'` or `'Ground'`), `los_only` (MicroPOP sites, allows runs beyond 5 km).

## Radio height fields

Every radio carries two heights, both metric and both required on create/PATCH:

| Field | Reference | Use for |
|---|---|---|
| `height(m)` | above ground level | tower, pole, mast on bare ground |
| `height_rooftop(m)` | above clutter (spec: "height of the radio above clutter level") | mast on a building roof |

Populate one and set the other to 0. Mixing them up does not error: a roof mast written as
`height(m)` is modeled at ground level, and the UI just shows a tiny height (0.91 m reads as
2.99 ft). Shapes seen in production:

- Tower radio: `height(m): 14.63, height_rooftop(m): 0`
- Roof radio: `height(m): 0, height_rooftop(m): 0.91`, accepted on create and on PATCH of an
  existing radio (live-verified 2026-10-10: a cn60 DN moved from 0.91/0 to 0/0.91, re-GET exact)
- No known height: InfoWest's syncs send `height(m): 0, height_rooftop(m): 1.524` (5 ft over
  clutter) as a placeholder rather than a ground-level radio

Clutter is the project's raster (see prequal: ~2 m pixels, tree or roof). A rooftop height over
a pin that lands on a tree or empty lot should inherit that pixel's clutter rather than the
building's (inferred from the field definition, not tested), so pin roof radios on the roof.
Predictions snapshot heights at build time; a height change only reaches coverage after the site's prediction is
rebuilt.

## Radio writes: PATCH semantics (live-verified 2026-07-12, 1,061-radio bulk rename)

Everything in this section was learned the hard way during InfoWest's fleet-wide
radio rename. `PATCH /api/v1/radio/{radio_id}` is free, but it has sharp edges
the spec doesn't mention.

### The safe write pattern

The spec marks 11 RF fields *required* on PATCH (`antenna, azimuth,
foliage_tuning, frequency(ghz), height(m), height_rooftop(m), radius(m),
sm_gain(dbi), tilt, txclearance(m), txpower(dbm)`); `name`, `lat`, `lon` are
optional-but-accepted. Because the full RF body must be replayed on every
PATCH, even a name-only change is an RF write. The pattern that survived 1,061
production writes:

1. `GET /api/v1/radio/{id}` fresh (never trust a cached inventory — names/RF drift).
2. Snapshot the full pre-write body to a local log (this IS your rollback data).
3. PATCH an **explicit allowlist** (the 11 required + `lat` + `lon` + whatever
   you're changing), all untouched values replayed verbatim from the fresh GET.
4. Re-`GET` and compare EVERY replayed field pre/post. The PATCH response is
   `{"response": "Radio details updated."}` — it proves nothing about what was
   stored. The re-GET is the only verification.
5. Halt the whole run on any unexpected drift; investigate before continuing.

That step-4 compare is not paranoia — it caught a real silent rewrite (next
section) on write #538.

### `radius(m)` silently clamps to the site's credit-tier max

Each cnHeat site is created against a credit tier, and the tier carries a max
range: **Macro 24.14 km / 15 mi, MicroPOP 5 km / 3.1 mi, Pico 1 km / 0.6 mi**
(per the Choose-a-Credit sheet). On ANY radio PATCH, the server clamps `radius(m)` down to the
site's tier cap — **HTTP 200, no warning, nothing in the response body**.
2026-08-19 narrowing (stage-(d) waves 1–2): live PATCHes on macro radios stored
at 20 km, 21.7 km, and exactly 24.14 km (at cap) all held — the earlier "legacy
20 km tier" observation did not reproduce on PATCH replay; the real exposure is
a radius stored ABOVE the site's own tier cap (e.g. 20+ km on a MicroPOP).
Replaying a stored over-cap radius verbatim (hand-set in the UI before the cap
existed) gets it clamped DOWN, permanently shrinking modeled coverage. There
is no API path to restore an over-cap value. So: know the site's tier before
writing radios at long-range sites, and always do the re-GET compare.

Related policy (InfoWest, 2026-07-12): radius is a tuned modeling parameter,
authority = cnHeat. Sync tooling must REPLAY the current cnHeat radius, never
assert its own value (AMS `service_radius` is hand-entered with ambiguous
units and is not a valid source).

### Prediction details snapshot radio names at build time

`GET /api/v1/predictions` embeds per-radio details (`radios: [{id, name,
frequency(ghz), ...}]`) — but those are frozen at prediction build time.
Renaming a radio does NOT update any existing prediction's details; the new
name appears only after that prediction's next delete+recreate rebuild.
Consequences:

- Any consumer that parses radio names out of prediction details must handle
  BOTH old and new naming formats during a rename transition (or fetch live
  names by radio id).
- Name-only changes never justify a prediction rebuild — the RF didn't change.
  Let embedded radio names converge as predictions rebuild for real reasons.
- The prediction's own NAME is the exception: that IS directly fixable via
  `PATCH /prediction/{id}/rename` (see "Rename vs rebuild" above) — use it
  after a site rename instead of waiting for (or forcing) a rebuild.

The snapshot holds RF too: each `radios[]` entry carries `frequency(ghz)`,
`sm_gain(dbi)`, `txpower(dbm)`, `antenna`, `azimuth`, `height(m)`,
`height_rooftop(m)` and `radius(m)` as they were at build time. Two uses and
one trap (live-verified 2026-10-10, a 99-site cn60 re-model):

- **Proving a fleet RF change landed.** PATCHing radios changes nothing in
  coverage until each prediction rebuilds, and a rebuild pipeline can report
  "complete" while a delete or rename failed. The reliable done-check is: every
  prediction a consumer would read has `radios[]` on the new values, each site
  has exactly one such prediction, and `jobmanagement` shows nothing pending,
  running or submitted.
- **Finding stale sites.** A site whose live radios (`GET /radio/{id}`) are on
  the new values but whose prediction snapshot is not was skipped by the
  rebuild; queue it again.
- **`txpower(dbm)` in the snapshot is not the radio's configured power.** Radios
  configured at 15.5 dBm snapshotted 6.2 dBm with a 44.5 dBi `sm_gain(dbi)` and
  4.0 dBm with 34.5 dBi. cnHeat derives it, and the API doesn't document how.
  Compare a snapshot's tx power only against another snapshot built on the same
  basis (a canary against a hand-built test prediction), never against the radio.

### Bulk-run hygiene (hundreds+ of writes)

- **Transient 502/503/504s happen** (~1 per few hundred calls through the
  gateway). Retry with exponential backoff (2/4/8 s). Retrying a PATCH is safe
  when the body is a verbatim replay — it's idempotent by construction.
- Throttle politely: ~0.15–0.25 s between calls was plenty for ~3,500 calls.
- The 15-minute access-token TTL WILL expire mid-run; use `scripts/cnh.py`'s
  `Client` (auto-refresh) rather than a hand-rolled token.
- Make runs resumable: skip rows whose live value already equals the target,
  and guard forward writes on the expected current value so a drifted radio
  gets skipped + reported instead of blindly overwritten.

Worked example implementing all of this (snapshots, allowlist PATCH,
full-field verify, halt-on-drift, `--reverse` rollback, retry):
the n8n workflows repo (`devops/n8n` on git.infowest.dev), `workflows-main/cnheat-site-deployment/scripts/rename_radios.py`.

### Radio name conventions (InfoWest)

InfoWest radio names follow the AP naming spec: `{alias} {DESIGNATOR}
[Medusa] {dir|Omni} [POP] [{vendor-code}]`, e.g. `SGU.700 UAP01 ENE
[ubnt-ac.40]`. The identity key for any AMS↔cnHeat sync is **(project, site,
alias + designator)** — never the full name (tails are mutable). Canonical
spec: the n8n workflows repo (`devops/n8n` on git.infowest.dev), `workflows-main/cnheat-site-deployment/AP-NAMING-SPEC.md`.

## Prequal height semantics (live-verified 2026-10-04, standard + cn60 + cn28 projects, Cedar City)

What the two free prequal endpoints actually model, established by height sweeps at one address and a 35-point grid around it. These facts decide how a qualification rule has to be written.

| Fact | Evidence |
|---|---|
| **`building_analysis` with both heights = per-prediction max of two separate models.** `-1` disables a height; omitting both gives `summary: null`. | 5 pairings (e.g. HAC 3 + AGL 12, HAC 22 + AGL 12), 12-18 predictions each, plus two cn28 points: the combined result equalled `max(single HAC run, single AGL run)` on every row. |
| **The clutter reference for a building check is the footprint's roof DSM, not the clutter at the query pixel.** | At a footprint where the point pixel read 49 ft (an overhanging tree), HAC 0 matched AGL 20: cnHeat used an ~20 ft roof. |
| **Signal is monotonic in height; the building result is the best pixel of the footprint**, so it always meets or beats the point result at the same height. | AGL sweep 6 → 60 ft: every prediction improved or held; LOS appeared at the sweep height where `point` LOS height + clutter predicted it, or earlier. |
| **A 200 with empty `coverage[]` is "nothing at that height", not an error.** 60 GHz is where it bites: AGL 12 alone returned `[]` while HAC 3 (roof ≈ 19 + 3 ft) returned two qualifying sites. | cn60 and cn28 projects at the same 19 ft roof: cn28 AGL 12 alone also returned `[]` while HAC 3 returned three sites at -48 to -56 dBm. |
| **`point_analysis.los_height` is above clutter; `nlos_heights` are above ground.** AGL for a LOS mount = `los_height + clutter`. | Across one block LOS to the same 3 GHz AP landed at ~40-45 ft AGL whether the pixel was bare (clutter 0, LOS 39) or roof (clutter 11, LOS 33); on a 55 ft tree pixel the LOS height was 6. |
| **The clutter raster is ~2 m and noisy at address scale.** 0, 1, 10-23 and 30-61 ft all occurred within 30 m of one house (the 30+ values there were trees). | 35-point grid, 30 m spacing; 2 m transect through the roof read 10-15 ft across 20 m. |
| **Clutter height does not classify roof vs tree.** Large commercial roofs read 20-44 ft, overlapping residential trees (30-61 ft), and some large roofs read 0 at every pixel. Footprint membership is the only reliable roof test; a height cutoff will reject tall buildings or accept trees. | Eight footprints over 7,000 sq m, 5 pixels each: five read 20-44 ft, three read 0 (one with a single 11). |
| **cnHeat's building database and its clutter raster are separate datasets.** A footprint whose pixels all read clutter 0 can still return a building result with a modeled roof (HAC 0 and AGL 3 gave the same signal as AGL 40 there). | 18,500 sq m footprint, clutter 0 everywhere, building found. |
| **Footprint sampling is stable against grid placement.** A 320 sq m house sampled on a 3 m grid, the same grid shifted 1.5 m, and a 1.5 m grid gave the same roof median and the same qualifying fraction within a few pixels. A 3 m step is enough. | 33, 34 and 134 samples. |
| **Roof-height clutter does not guarantee a building hit.** Pixels reading 14, 20 and 23 ft returned 406 "No buildings found" — cnHeat's footprint database is incomplete. | Same grid: 29 of 35 points 406'd. |
| **No-data point**: `clutter: 9999`, `sites: []`. `unit=m` works (11 ft ↔ 3.4 m). | Open desert test point. |
| **Clutter is per project.** Each product set (standard / cn60 / cn28) has its own clutter raster, so the same pixel can read different heights per project. Where a project has no prediction covering the point, its point call returns `clutter: 9999` with no sites and its building call 406s "No predictions found." | One 19 ft roof read clutter 0 on the standard project and 19 on cn60 and cn28; a point outside the mmWave coverage area returned 9999 / "No predictions found." on cn60 and cn28 while standard answered normally. |

Consequences for a qualification rule:

- Send **both** heights to `building_analysis` and describe the result as "best of X ft AGL or Y ft above the roof". Dropping the clutter height loses real 60 GHz qualifications.
- On the point path, qualify a LOS mount on `los_height <= roof_offset` or `los_height + clutter <= pole_height_agl`; compare `nlos_heights` directly to the AGL mount height. Treating `los_height` as AGL over-qualifies on roof and tree pixels (a "6 ft" LOS on a 55 ft tree is a 61 ft install).
- Clutter 0-1 ft at a known address usually means newer construction than the raster, not open ground. A tall reading may be a tree next to the house or a tall commercial roof — clutter height cannot tell them apart. Use a building footprint (inside the footprint and near its median clutter = roof) instead of a height cutoff.
- `nlos_heights` can be lower than the roof top (e.g. a -68 dBm NLOS height of 8 ft on an 11 ft roof). A roof mount cannot go below the roof, so clamp the extension to 0 and report the roof height as the mount AGL.
- A tiny LOS height on a bare, no-footprint pixel (clutter 0, `los_height` 1-2 ft) is a roof-mount qualification, not a pole install. The pixel is usually a house newer than cnHeat's data, signal is monotonic in height, and InfoWest's standard install is a roof mount — so anything reaching within ~12 ft of the ground is cleared by any roof. Report it as "qualifies with a standard roof mount (signal reaches 2 ft above ground; no building in cnHeat)", never "needs a pole"; reserve pole/mast language for heights above what a roof gives. Likewise report a project's `"No predictions found."` as "that band isn't built out near this point" (a clean negative for the band), not as unknown or failed.
- `point_analysis` is free but takes ~1.5 s per sequential call. Sampling a footprint yourself (3 m grid, ~33 calls for a 300 sq m house, per project) is feasible as a batch job when the building endpoint 406s, but too slow for an interactive answer unless you cap it to a handful of pixels. ~400 calls in an afternoon drew no refusal; ask Cambium before a bulk sampler.

## Integration pattern: scoring candidate APs

For "given an SM lat/lon, can AP-B reach it well?" the right shape is:

1. First try `POST /api/v1/prequal/building_analysis` — if the address is in cnHeat's rooftop database, this is the highest-quality answer (rooftop-level coverage, accounts for actual antenna placement on the roof). Free.
2. Fall back to `GET /api/v1/prequal/point_analysis/?lat=...&lon=...` — also free, returns nearby sites with predicted RSL and required SM height at the exact point.

Never reach for `patch_analysis` in this workflow. It runs fresh compute, costs a credit per call, and answers a different question (area statistics from a fresh virtual heatmap, not coverage from existing persisted predictions). An automated recommender/scorer should never auto-fire it.

A natural integration pattern: to score a recommendation like "move this SM from AP-A to AP-B," call building_analysis at the SM's address; if that 406s with "No buildings found." (not "No coverage found." or "No predictions found."), fall back to point_analysis at the SM's lat/lon and check whether AP-B's site appears in the response with a reasonable predicted RSL.

Predictions must already exist in cnHeat for these lookups to return useful data. If a candidate AP site doesn't have a generated prediction yet, you'll get sparse / no data — the workflow has to handle that gracefully (fall back to a heuristic score, not auto-firing patch_analysis to populate it).

## Coordinate / unit conventions

- Lat/lon: floats, decimal degrees. Lat is `[-90, 90]`, lon is `[-180, 180]`.
- **Prequal endpoints**: heights default to feet (`unit=ft` on point_analysis; `height_above_*(ft)` field names on building_analysis). Pass `unit=m` where supported.
- **Radio objects are METRIC** — the unit is baked into the field name (`height(m)`, `radius(m)`, `txclearance(m)`) and the cnHeat **UI converts to imperial for display** (ft/mi). Verified three ways 2026-07-12: UI 98.43 ft ↔ API 30.0009 m; UI 15 mi ↔ API 24140 m; UI 200 ft ↔ API 60.9589 m. Never eyeball-compare a UI value against an API value without converting.
- Frequency is in GHz on both: the antenna lookup's `?frequency=` takes GHz, not MHz (spec range 2.3–74.52, live-verified 2026-08-07), and radio objects carry `frequency(ghz)`.


## Site writes: PATCH semantics (live-verified 2026-08-05, Round-2 site rename)

- **`GET /api/v1/site/{site_id}` does NOT exist** — 405 METHOD NOT ALLOWED. The singular path is PATCH-only; all site reads go through `GET /api/v1/sites` (list) and client-side indexing.
- **A `{name}`-only PATCH body is legal** (no required fields, unlike radio PATCH's 11-field RF replay).
- **cnHeat re-snaps hand-picked site pins on ANY site PATCH** — even name-only bodies. Observed on 32 of 232 site PATCHes, moves of 1.2–93.1 m, apparently to cnHeat's building/DSM layer; the pin can move AWAY from where the radios physically sit. Radios do NOT move (radio PATCH never snaps: 2,200+ PATCHes byte-stable). Remedy: snapshot lat/lon before any site PATCH and restore afterwards with a `{lat, lon}` PATCH (moves ≤100 m are accepted; restores are sticky — residual 0.0 m). Worked tooling: `workflows-main/cnheat-site-deployment/scripts/rename_sites.py` (`apply` pre-snapshots + `restore-coords`).
- A site PATCH doesn't re-check the 100 m radio-distance rule: radios already more than 100 m from a re-snapped pin stay as they are. The rule still applies to radio creates and radio coordinate PATCHes (see SKILL.md).
