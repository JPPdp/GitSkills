---
name: cnheat-api
description: >-
  Work with Cambium's cnHeat REST API for LOS / RF coverage prediction. Use whenever the user
  mentions cnHeat, coverage predictions, heatmaps, or prequal, or asks serviceability without
  naming it — "can we serve this address?", "what RSL does this lat/lon get?", scoring candidate
  APs by path quality, LOS/NLOS modeling, or the cnHeat Embed widget (embed tokens, domain
  whitelist, clickable map links for staff without a login). Also covers radio/site CRUD and
  bulk writes: renaming radios, PATCHing RF params, AMS-to-cnHeat sync, prediction rebuilds.
  Bundles the OpenAPI spec and a CLI (scripts/cnh.py). Distinct from cnmaestro-api — cnHeat
  predicts coverage; cnMaestro manages the live fleet.
---

# cnHeat API

cnHeat is Cambium's coverage-prediction SaaS. It models fixed-wireless propagation from your sites/radios across the surrounding terrain and answers questions like "what's the expected receive level at this lat/lon?" and "which of my sites can reach this rooftop?".

The API at `https://api.cnheat.airspan.com` is scoped to a single cnHeat project per credential pair. Client credentials are minted in the cnHeat UI under project configuration.

All paths below are relative to this skill's directory unless they start with `/api/`.

## What's bundled

- **`references/openapi.json`** — the full OpenAPI 3.0 spec (21 paths, 9 tags), mirrored from Cambium's public API reference. Single file, much smaller than cnMaestro's spec.
- **`references/endpoints-cheatsheet.md`** — every path mapped to a use case, with cost/kind annotations.
- **`references/overview.md`** — auth flow, response envelope, credits/metering, prediction lifecycle, and live response-shape gotchas the spec doesn't document.
- **`references/embed-widget.md`** — the Embed feature as a deep-link tool: how the token's domain whitelist is really validated (parent origin, then referrer, then host), the URL params for a point link, and the iframe / referrer / static-prediction-list traps.
- **`scripts/cnh.py`** — stdlib-only CLI. Handles token mint, refresh rotation, auto-reauth, multi-product credential routing, and gates writes: every non-GET except the free `building_analysis` POST needs `--yes`, and the credit-spending calls also print a warning. Without a terminal (Claude Code's shell, a pipe) a missing `--yes` is a refusal (exit 2), not a prompt.
- **`scripts/prequal_probe.py`** — side-by-side building (both / AGL-only / clutter-only) and point analysis at one lat/lon, per product. Free calls only.
- **`.env.sample`** — env var documentation and where to generate credentials in the cnHeat UI.

## Projects and product sets (multi-credential reality)

A client_id/client_secret pair is scoped to **one cnHeat project**. Operators commonly split coverage by frequency product into separate projects, each with its own credential pair. InfoWest, for example, runs three:

| Product slug | Covers | Env vars |
|---|---|---|
| `standard` | 5 GHz, 6 GHz, CBRS (3 GHz) | `CNHEAT_STANDARD_CLIENT_ID` / `_SECRET` |
| `cn60` | 60 GHz cnWave (FiberWave) | `CNHEAT_CN60_CLIENT_ID` / `_SECRET` |
| `cn28` | 28 GHz cnWave | `CNHEAT_CN28_CLIENT_ID` / `_SECRET` |

`cnh.py` routes with `--product <slug>` (env pattern `CNHEAT_<SLUG>_CLIENT_ID`, slug uppercased). Bare `CNHEAT_CLIENT_ID` / `CNHEAT_CLIENT_SECRET` still work for single-project setups and act as the default when no `--product` is given. `cnh.py products` lists which slugs have credentials set.

**A complete "can we serve this address?" answer requires querying every product set** — coverage the standard project can't see may exist in the 60 GHz project. Loop the prequal calls across products and merge.

## Preferred order for a lat/lon coverage question

When the user hands you GPS coordinates (or an address you've geocoded) and asks "is this covered?" / "what RSL would they get?" / "can we serve here?", try the endpoints in this order, per product set:

1. **`POST /api/v1/prequal/building_analysis`** — first try. Free. Looks up the rooftop in cnHeat's building database and returns rooftop-level coverage. If the building isn't in cnHeat's database it returns **406 NOT ACCEPTABLE** with `{"response": "No buildings found.", "status": "failure"}` (live-verified 2026-07-10) — treat that as "fall back to point_analysis", not as an error. The same 406 status carries two other bodies that mean different things: `"No coverage found."` = the building WAS found and nothing reaches it at the requested heights (a real negative for that project), and `"No predictions found."` = this project has no prediction covering the point at all (e.g. a 60 GHz project queried outside its footprint) — not an API failure, and the point call there returns `clutter: 9999` and no sites. Branch on the `response` text, never on the status code alone. Body accepts optional `height_above_clutter(ft)` and `height_above_ground(ft)` (note the literal unit suffixes in the field names); `-1` disables a height and omitting both returns a null `summary`. **When both heights are sent, cnHeat models two antennas and reports the per-prediction max of the two** (live-verified 2026-10-04, zero mismatches across 5 height pairings). The production shape `{"lat": ..., "lon": ..., "height_above_clutter(ft)": 3, "height_above_ground(ft)": 12}` therefore means "best of 3 ft above the roof or 12 ft AGL", never one antenna at both; the response (`max_los`/`max_nlos` per prediction) does not say which height won — run the two single-height calls if you need to know. A 200 with an empty `coverage[]` means nothing reaches the building at the requested height(s); for 60 GHz the AGL height alone often returns empty while the clutter height qualifies. Full semantics: `references/overview.md` § "Prequal height semantics".
2. **`GET /api/v1/prequal/point_analysis/`** — fallback, and worth running alongside the building call because it carries what the building response lacks: the `clutter` height at the pixel (`9999` = no data) and per-prediction install heights. Also free. Query params are `lat`, `lon`, `unit` only. **`los_height` is above clutter; `nlos_heights` are above ground** — convert LOS to AGL as `los_height + clutter` before comparing to a mount height. The raster is ~2 m, so the clutter at an address point can be a tree beside the house rather than the roof, or 0 where the raster predates the building. **Clutter height alone cannot tell a roof from a tree** — commercial roofs read 20-44 ft, overlapping trees — so use a building footprint for that. Roof-height clutter with a 406 from the building endpoint happens too (cnHeat's footprint database is incomplete, and separate from the clutter raster). **Clutter is per project**: each product set has its own raster, so the same lat/lon can read 0 ft on one project and 19 ft on another — read clutter from the point call of the project you are qualifying, never reuse another project's value. Each call takes ~1.5 s, so budget accordingly before sampling many points.

`scripts/prequal_probe.py --lat .. --lon .. [--product ..]` runs the building call three ways (both heights, AGL only, clutter only) plus the point call and prints them side by side per prediction — the fastest way to see which mount height is doing the work at an address.

**Never** reach for `POST /api/v1/prequal/patch_analysis` for a coverage lookup. Despite the name, `patch_analysis` runs fresh propagation compute — it generates virtual heatmaps per radio in range and samples the patch. It is slow, not idempotent, and consumes a credit every time you run it. Only run it if the user **explicitly** asks for a patch / area analysis or asks you to "generate" / "compute" a new prequalification. If their question can be answered against existing coverage data (which is almost always the case for "is this address covered?"), the first two endpoints are the right answer.

This is the most common mistake when working with cnHeat: `patch_analysis` sounds like "the natural area version of point_analysis" but it is operationally a different category of call. Treat it as a compute/build operation, not a read.

## Giving someone a map link (Embed widget)

When the ask is "let the rep *see* it" rather than "return the numbers", use cnHeat's Embed
feature: a token-scoped widget URL with `pointAnalysisLocation=lat,lon` opens the map on the
point with the per-AP height table, and a token whitelisted to your own host lets people without
a cnHeat login open it, as long as they arrive from a page on that host (the widget validates
the parent origin, else the referrer, else its own host). Read `references/embed-widget.md`
before building one; it covers the whitelist mechanics, the params, and three traps (cross-site
iframes white-screen, the widget URL alone is not shareable, and the token's prediction list is
frozen at creation).

## Choosing a workflow

If the user is asking what cnHeat can do, what fields a response carries, or how to call an endpoint from code, start with the spec lookup workflow. If they're asking a question about real coverage / real sites / real predictions, jump to live queries.

## Workflow 1: Spec lookup

1. **Identify the tag** the question maps to. Tags: `antenna`, `credits`, `predictions`, `prequal`, `radios`, `sites`, `subscriptions`, `tokens`, `users`. The cheat sheet at `references/endpoints-cheatsheet.md` maps each tag to its key endpoints.
2. **Open `references/openapi.json`** and search for the path. Single file, so navigation is straightforward.
3. **For response shapes**: cnHeat uses `{count, objects: [...]}` for list responses (no offset/limit, no continuation token). Single-resource responses are flat objects. But note: the spec under-documents several live behaviors (list radios returns `{id, name}` only; update/delete return message bodies with no id) — see `references/overview.md` § "Live response shapes the spec doesn't tell you".

Search the spec quickly (Python rather than `jq`, which Git Bash on Windows lacks):
- All paths: `python3 -c "import json; print(*json.load(open('references/openapi.json', encoding='utf-8'))['paths'], sep='\n')"`
- Search by keyword: `grep -i "<keyword>" references/openapi.json`
- One operation: `python3 -c "import json; print(json.dumps(json.load(open('references/openapi.json', encoding='utf-8'))['paths']['/api/v1/sites'], indent=2))"`

Schemas only define two components (`smheat.radioCoverage`, `smheat.radioResult`); most response shapes are inlined per operation. Read the operation directly rather than chasing component refs.

For auth flow, response envelope, credits / metering, and gotchas, read `references/overview.md`.

## Workflow 2: Live query

The `scripts/cnh.py` CLI handles token mint, refresh, auto-reauth, product routing, and surfacing credit costs.

```bash
# Which product sets have credentials configured?
python3 scripts/cnh.py products

# One-shot GET (default product, or bare CNHEAT_CLIENT_ID creds)
python3 scripts/cnh.py get /api/v1/sites

# Same, against a specific product set
python3 scripts/cnh.py get /api/v1/sites --product cn60

# Rooftop coverage for an address (free; preferred first try for a lat/lon question)
python3 scripts/cnh.py post /api/v1/prequal/building_analysis \
  --data '{"lat":37.0965,"lon":-113.5684,"height_above_clutter(ft)":3,"height_above_ground(ft)":12}'

# Coverage at a single point (free — fallback after building_analysis)
python3 scripts/cnh.py get /api/v1/prequal/point_analysis/ \
  --params lat=37.0965 lon=-113.5684 unit=ft

# Check remaining credits before running paid endpoints
python3 scripts/cnh.py get /api/v1/credits

# Writes below refuse without --yes; add it only after the user has confirmed the call.

# Patch analysis — METERED, RUNS FRESH PROPAGATION COMPUTE, only run when explicitly asked
python3 scripts/cnh.py post /api/v1/prequal/patch_analysis \
  --data '{"lat":37.0965,"lon":-113.5684,"patch_radius(m)":10,"max_distance(m)":15000,"prop_mode":"nlos"}' --yes

# Create a new site — METERED (1 credit; body REQUIRES a credits type from GET /credits)
python3 scripts/cnh.py post /api/v1/sites \
  --data '{"name":"New Tower","lat":37.1,"lon":-113.6,"credits":"pcredit12"}' --yes

# Submit a prediction (asynchronous job — poll status afterward)
python3 scripts/cnh.py post /api/v1/predictions \
  --data '{"name":"Tower A 60GHz (Active)","radio_list":["<radio-uuid>"]}' --yes

# Poll prediction/job status
python3 scripts/cnh.py get /api/v1/predictions/jobmanagement
```

**Importing `cnh` as a library** (the pattern InfoWest batch scripts use — `sys.path.insert` the scripts dir, then `cnh.Client(base_url, client_id, client_secret)`): pass **full `/api/v1/...` paths** to `Client.request()` — it does NOT prepend the prefix (a bare `radio/{id}` 404s), and the request body kwarg is **`body=`**, not `json=` (`client.request("PATCH", "/api/v1/radio/<id>", body={...})`). `Client.request()` has none of the CLI's `--yes` gate or metered warnings, so a batch script owns that check itself.

Before recommending the CLI, verify creds are set — run `python3 scripts/cnh.py products`; it lists all configured project slugs (or succeeds for bare single-project setups) if creds are present, and errors otherwise.

If creds are missing, surface that to the user and point at `.env.sample`; values go in `~/.config/infowest/.env` (auto-loaded by the CLI; exported vars win). Don't ask for the secret in chat; don't write it to a file the user didn't ask for. The user generates these in the cnHeat web UI under project configuration (pencil icon next to the project name → API Key Management).

## Gotchas worth surfacing proactively

- **Access tokens last 15 minutes.** This is much shorter than cnMaestro's 1 hour. Long-running tools must handle refresh — the CLI does this automatically using the refresh token (24-hour TTL). After 24h the refresh token also dies and the client must re-authenticate from scratch.
- **`patch_analysis` is a compute operation, not a lookup.** Per Cambium (Seth Poche, Jul 2025 community thread), each call generates a fresh *virtual* heatmap for every radio within `max_distance(m)` of the input lat/lon, then samples the small patch around the point and returns aggregated coverage stats. The virtual heatmaps are ephemeral — not persisted, not visible in the cnHeat UI, recomputed on every call. That's why it's metered: real propagation modeling runs each invocation. Only run it when the user explicitly asks for a patch / area / prequalification compute; for "is this address covered?" use `building_analysis` then `point_analysis` instead, which query existing data.
- **Three calls consume credits.** `POST /api/v1/prequal/patch_analysis` (1 credit per call, runs fresh compute), `POST /api/v1/sites` (1 credit per site created), and `PATCH /api/v1/subscription/{site_id}/renew`, whose required body is a `credits` type "to be used" — the same shape as the site create (per the bundled spec; not live-verified). Everything else — including `building_analysis`, `point_analysis`, all reads, all radio CRUD, subscription listing and terminate, user and antenna calls — is free. 100 free credits per month, then ~$0.05/call (5,000 credits for $250 via part HT-SUB-API-5K). Before any metered call, check `GET /api/v1/credits` and warn the user about expected spend. Terminate is free but ends the site's subscription, after which its predictions return trivial data.
- **`POST /api/v1/sites` requires a `credits` field** naming the credit *type* to burn (e.g. `"pcredit12"`). List valid types via `GET /api/v1/credits`. Omitting it fails the create.
- **Predictions are asynchronous AND throttled server-side.** `POST /api/v1/predictions` queues a job (body: required `name` + `radio_list` array of radio UUIDs; optional `subscribers`, `install_height`, `install_reference`, `los_only`). Poll `GET /api/v1/predictions/jobmanagement` for status. Heatmap predictions take many minutes to hours. cnHeat processes only a handful of jobs concurrently — production experience: keep **≤5 active jobs** (count status `pending`/`running`/`submitted` from `jobmanagement`) before submitting more, and wait/re-poll rather than dumping a large batch. Don't poll faster than ~30–60 s.
- **Prediction names have a stricter charset than site/radio names.** `POST /api/v1/predictions` rejects any name outside letters, numbers, and `-_|@/ ()` — notably **no dots** — with `{"response": "Name cannot be blank and can contain only letters, numbers and (-_|@/ ) [parentheses included]", "status": "failure"}` (live-verified 2026-08-05). Site and radio names DO accept `.` and `[`/`]`, so a prediction name derived from either must be sanitized before submit (InfoWest convention: map `.` → `-` for readability, then strip `[^a-zA-Z0-9 \-_|@/()]`).
- **Prediction paths mix singular and plural — getting it wrong 404s silently behind `neverError`.** Collection ops are PLURAL (`GET/POST /api/v1/predictions`, `GET /api/v1/predictions/jobmanagement`); single-resource ops are SINGULAR (`DELETE /api/v1/prediction/{id}`, `PATCH /api/v1/prediction/{id}/rename`). An n8n HTTP node with `neverError: true` pointed at `DELETE /api/v1/predictions/{id}` returns a swallowed 404 and the workflow stays green — InfoWest's prediction processor shipped that typo and orphaned every prediction it ever "replaced" (found 2026-08-06, ~98 orphans). If a delete appears to do nothing, check singular-vs-plural first.
- **Predictions CAN be renamed: `PATCH /api/v1/prediction/{prediction_id}/rename`** with body `{"name": "New Name"}` → `{status, response}`. Free, instant, preserves the built coverage model and its `id`. **Use this instead of a rebuild whenever only the NAME is wrong** (e.g. after a site rename — predictions snapshot names). Renaming is not a substitute for rebuilding when the radio membership or RF changed: there is still no "update" for a prediction's `radio_list`.
- **Rebuilding a prediction = delete + recreate**, and **duplicate prediction names are rejected**, so a same-name create-before-delete is impossible. To rebuild with NO coverage gap, use the temp-name dance: `POST /predictions` under `"<final name> (rebuilding)"` → confirm the new id → `DELETE /prediction/{old_id}` → `PATCH /prediction/{new_id}/rename` to the final name. A naive delete-then-create leaves the site uncovered if the create fails.
- **`(Analyzing)` in a prediction name is a HUMAN convention, not a server state.** The server never decorates names (verified 2026-08-07: 98 fresh builds, zero markers; the only `(Analyzing)` predictions were hand-named tower evaluations, capitalization inconsistent). Build status comes ONLY from `GET /predictions/jobmanagement`. InfoWest names temporary tower-eval predictions `(Analyzing)`/`(analyzing)` to mark them non-active — still exclude them from serviceability answers, but match case-insensitively, and never infer "in-flight" from a name.
- **A just-submitted prediction is NOT reliably in `GET /predictions` until its build finishes — `jobmanagement` lists it from submit.** Live-verified 2026-08-14: two predictions checked ~5 min after `POST /predictions` were absent from `GET /predictions` but present in `GET /predictions/jobmanagement` (with `id`, current `name`, `status: submitted`). Consequences: (1) any existence/dedup check against `/predictions` can MISS an in-flight prediction — this visibility lag is what caused InfoWest's bootstrap re-queue race (a sync re-queued rows whose predictions were already submitted; retries then hit the duplicate-name rejection and false-failed — fixed executor-side by adopting a rejected create when the exact name shows up in `/predictions`); (2) to verify a submit landed, read `jobmanagement`, not `/predictions`. Also verified: `PATCH /prediction/{id}/rename` works on a still-building (submitted) prediction — the temp-name replacement dance's rename doesn't need to wait for the build.
- **List-radios responses are skeletal.** `GET /api/v1/radios/{site_id}` returns only `{id, name}` per radio. Full RF parameters require a follow-up `GET /api/v1/radio/{radio_id}` per radio. Plan loops (and any diff/sync tooling) accordingly.
- **Radio objects are metric; the UI displays imperial.** Field names carry the unit (`height(m)`, `radius(m)`, `txclearance(m)`); the cnHeat UI converts to ft/mi for display (verified: UI 98.43 ft ↔ API 30.0009 m). Comparing a UI reading against an API value without converting produces false "data corruption" alarms. Prequal endpoints, by contrast, default to feet.
- **A radio has two height fields with different references.** `height(m)` is above ground; `height_rooftop(m)` is above clutter (the spec's words — on a building, the roof). Set one and zero the other: a roof-mounted radio is `height(m): 0` + `height_rooftop(m): <mast>`, a tower radio is `height(m): <AGL>` + `height_rooftop(m): 0`. A source that stores "height above roof" (AMS `height_type = 'har'`) exported as `height(m)` puts the radio at ground level, which kills a mmWave prediction. The 0 + rooftop shape is accepted on create and on PATCH of an existing radio (live-verified 2026-10-10), and a changed height needs a prediction rebuild. Detail: `references/overview.md` § "Radio height fields".
- **`radius(m)` is clamped to the site's credit-tier max on ANY radio PATCH** — silently (HTTP 200, no warning; the response body doesn't say). Tier caps: Macro 24.14 km / 15 mi, MicroPOP 5 km / 3.1 mi, Pico 1 km / 0.6 mi (per the Choose-a-Credit sheet). A PATCH that replays a stored over-cap radius verbatim gets it clamped DOWN, with no API path to restore it — always re-GET and compare after writes at long-range sites (live-verified 2026-07-12). Counter-evidence narrowing the risk (2026-08-19, stage-(d) waves 1–2): live PATCHes on macro radios stored at 20 km, 21.7 km, and exactly 24.14 km (at cap) ALL held — no clamp below the published macro cap, so the earlier "legacy 20 km tier" worry did not reproduce on PATCH replay; the danger is radii stored ABOVE the site's tier cap (e.g. 20–24 km on a MicroPOP).
- **Write operations return message bodies, not objects — and prove nothing about what was stored.** All three radio-write response shapes (live-verified 2026-07-13): Create → `{"id": "...", "response": "Radio created."}`; Update → `{"response": "Radio details updated."}` (no id); Delete → `{"response": "Radio <id> deleted.", "status": "success"}`. A 200 does NOT mean your values landed unmodified (see the radius clamp above). PATCH also requires the full 11-field RF body replayed even for a name-only change. The safe write pattern — fresh GET → snapshot → allowlist PATCH → re-GET full-field compare → halt on drift — is in `references/overview.md` § "Radio writes: PATCH semantics", with a production worked example (1,061-radio bulk rename, incl. `--reverse` rollback and 5xx retry).
- **Rejections can be plain messages with NO error wording — never treat "any non-error message" as success.** A radio create placed >100 m from its site returns `{"response": "Site <=> Radio distance > 100m"}` — no `id`, no "error"/"fail" text. A predicate like "message doesn't contain error words" classifies this as success (it did, in production: a prediction got queued for a radio-less site). Safe predicate: success = body has `id`, OR its `response`/`message` contains an explicit created/updated/deleted verb. Everything else is a failure.
- **Radios must sit within 100 m of their site's pin — for creates AND coordinate PATCHes.** If a radio's real coordinates are >100 m out, the create is rejected; an existing radio's lat/lon can be PATCHed freely while it stays within 100 m of the pin (InfoWest/Cambium 2026-08-14). There is **no API or UI way to relocate an existing site** — but **Cambium support CAN move a site pin on request**: a 2026-08 support ticket relocated one site to exact requested coordinates in two projects (verified 0.0 m), unblocking a DN create that had been distance-rejected for months. Sites are also not deletable; if support turnaround doesn't work, the fallback is a new site (1 credit).
- **Antenna catalog is frequency-scoped: `GET /api/v1/antennas?frequency={GHz}`** (GHz, not MHz; required — omitting it 406s, and singular `/antenna` 404s). Same UUID can appear at several frequencies with different display gain, and near-twin entries model physical variants (2x2 vs 4x4, horn mounting orientations) — details + examples in `references/endpoints-cheatsheet.md` § antenna.
- **Radio-name bracket codes are naming convention, not device truth.** InfoWest radio names embed an SDI-style code with a bandwidth suffix (`[CMBM-EPMP-6.40]`), carried forward from whatever the tech entered at creation. A 2026-08-13 audit found 6 of 51 6 GHz radios whose live cnMaestro width disagreed with the name code. For deployed RF, query cnMaestro (`radio.channel_width`/`radio.frequency` on `/statistics`); treat cnHeat names as labels that heal via rename, never as an RF source.
- **Prediction details snapshot radio names at build time.** Renaming a radio does not update existing predictions' embedded `radios[].name` — the new name appears only after that prediction's next rebuild. Consumers parsing names from prediction details need dual-format handling or a live GET by radio id during a rename transition; name-only changes never justify a rebuild. The same snapshot carries each radio's RF (`frequency(ghz)`, `sm_gain(dbi)`, `antenna`, heights), which makes it the check that a fleet RF change actually rebuilt. Its `txpower(dbm)` is a modeled value, not the radio's configured power, so compare it only snapshot-to-snapshot (`references/overview.md`).
- **Bulk write runs hit transient 502/503/504s** (~1 per few hundred gateway calls). Retry with exponential backoff; retrying a verbatim-replay PATCH is idempotent. Throttle ~0.2 s between calls; the 15-min token TTL will lapse mid-run, so use the CLI's auto-refreshing `Client`.
- **Site PATCH re-snaps hand-picked pins.** ANY `PATCH /api/v1/site/{id}` — even a name-only body — can move the site's lat/lon to cnHeat's building/DSM layer (observed 1.2–93.1 m on 32 of 232 PATCHes, InfoWest 2026-08-05). Radios never move. If pin placement matters (lidar/obstruction), snapshot lat/lon before the PATCH and restore with a `{lat, lon}` PATCH afterwards (restores are sticky; moves ≤100 m allowed). Worked tooling: `workflows-main/cnheat-site-deployment/scripts/rename_sites.py` (`restore-coords`).
- **`GET /api/v1/site/{site_id}` does not exist** — 405. The singular site path is PATCH-only; read sites via the plural `GET /api/v1/sites` list and index client-side.
- **The `internal.` hostname is real**, not a leak. That's the published API server. Don't strip the subdomain.
- **No pagination in v1.** List endpoints return everything in one shot via `{count, objects}`. If a project grows past ~thousands of sites/radios this could become a constraint, but it's not one today.
- **One project per credential pair.** Multiple projects/product sets → multiple credential sets. Use `--product` routing rather than re-exporting env vars mid-session.
- **cnHeat ≠ cnMaestro.** Despite the shared vendor, these are different products with different APIs. cnMaestro manages live fleet (PMP/ePMP/cnWave devices); cnHeat models RF propagation. Don't suggest cnHeat for "is this AP online?" or cnMaestro for "what's the predicted RSL at this address?"

## Auth flow at a glance

```
POST /api/v1/oauth/token            {client_id, client_secret}
   → {access_token, access_expires_at, refresh_token, refresh_expires_at}

POST /api/v1/oauth/token/refresh    {refresh_token}
   → {access_token, access_expires_at, refresh_token, refresh_expires_at}

Subsequent calls: Authorization: Bearer <access_token>
```

Access token TTL: ~15 minutes. Refresh token TTL: ~24 hours. Both rotate on every refresh. After refresh expires, restart from `/oauth/token`.

For long-running integrations, track both `access_expires_at` and `refresh_expires_at` timestamps and refresh proactively at ~12 minutes (access) and ~22 hours (refresh).

## Interpreting results (serviceability thresholds)

Signal alone doesn't answer "can we sell service here?" — a qualification layer maps RSL to a yes/no plus an expected speed tier. These thresholds are InfoWest's production values (from its n8n cnheat-tool); treat them as a sane starting point, not gospel, for other operators:

| Band | Qualifying signal | Typical offer at qualification |
|---|---|---|
| 60 GHz | ≥ -52 dBm (≥ -48 dBm for the top tier) | 1 Gbps sym (top) / 250 Mbps sym |
| 28 GHz | ≥ -60 dBm | 200 x 100 Mbps |
| 6 GHz | ≥ -68 dBm | 200 x 40 (strong) / 100 x 20 |
| 5 GHz | ≥ -68 dBm | 100 x 20 (strong) / 50 x 10 |
| CBRS (3 GHz) | ≥ -68 dBm | 50 x 10 and up |

Sort candidates by estimated speed first, then signal. Exclude predictions named `(Analyzing)`/`(analyzing)` — that's InfoWest's marker for temporary tower-evaluation predictions (non-active coverage), not a build state; match it case-insensitively.

## Updating the bundled spec

The spec is embedded inline in Cambium's public docs page. To refresh after a cnHeat upgrade:

```python
import json, tempfile, urllib.request, os

path = os.path.join(tempfile.gettempdir(), 'apiref.html')
urllib.request.urlretrieve('https://cnheat.airspan.com/apiref/', path)
raw = open(path, encoding='utf-8').read()
start = raw.find('var spec = ') + len('var spec = ')
spec, _ = json.JSONDecoder().raw_decode(raw[start:])
json.dump(spec, open('references/openapi.json', 'w', encoding='utf-8'), indent=2)
print(f"saved: {len(spec['paths'])} paths")
```

Run from this skill's directory. Sanity-check the path count (21 as of v1.0) and diff before committing.
