---
name: cnmaestro-api
description: >-
  Work with the Cambium cnMaestro RESTful API (v2) across InfoWest's instances (main / cnwave60
  / wifi / dev) for live wireless-fleet management. Use whenever the user mentions cnMaestro,
  Cambium APs/SMs, PMP 450, ePMP, cnWave (60 / 28 GHz, Terragraph), cnMatrix, or cnPilot, or
  asks about fleet status without naming it — AP busy rate, RSSI/SNR per SM, link quality,
  device telemetry or alarms. Also covers the cnWave 60 GHz on-device local API and direct PMP
  450 main.cgi scraping (CPE MACs behind an SM, CBRS grants). Bundles the OpenAPI spec and a
  multi-instance CLI (cnm.py). NOT for coverage prediction / prequal / "can we serve this
  address?" — that is cnheat-api.
---

# cnMaestro RESTful API

Cambium's cnMaestro management platform exposes a REST API at `${base_url}/api/v2/...`. This skill covers two workflows: **looking things up in the spec** (when writing client code or answering "does cnMaestro expose X?") and **running live queries** (when answering "how many of our cn60 SMs are offline right now?").

All paths below are relative to this skill's directory unless they start with `/api/` or `/devices`-style API routes.

## What's bundled

- **`references/yaml/`** — the OpenAPI 3.0 spec for cnMaestro 5.2.0. Entry point: `references/yaml/schemas/v2/base.yaml`. 132 paths, all `$ref`s into the same tree.
- **`references/endpoints-cheatsheet.md`** — the high-value endpoints mapped to use cases.
- **`references/overview.md`** — auth, pagination, family taxonomy, response envelopes, rate limiting.
- **`references/production-integration-lessons.md`** — API behavior verified by InfoWest's production integrations (~2020→now): known API bugs and workarounds (the v1 `PUT /devices/{mac}` fix, onboard eventual-consistency), exact success-string sentinels, real write payloads, the full cnWave 60 provisioning choreography (site→device→Opt82 overrides→link→ignition, incl. sector-MAC derivation), and field semantics per family. **Read it before any device write, cnWave provisioning task, or status-field interpretation.**
- **`references/cnwave60-local-api.md`** — the cnWave 60 GHz radios' own on-device HTTPS API (`https://[<ipv6>]/local/...`): auth flow, endpoints, envelope quirks. For fields cnMaestro doesn't expose (e.g., RF temperature `rfT0`) or direct-to-radio monitoring polls.
- **`references/pmp450-local-ui-scrape.md`** — the PMP 450 equivalent of direct-to-radio access: there's no local JSON API, only the `main.cgi` web GUI, and this documents the production-proven scrape surface (login flow, page map, selectors) for the fields cnMaestro doesn't carry — SNMP community strings, per-SM bridge tables (CPE MACs), CBRS grant detail, IDLE session state.
- **`scripts/fixed_wireless_sweep.py`** — one-shot review of the PMP 450 / ePMP / cnWave 28 fleet on an instance: per-band AP counts, offline APs, sync free-run, DFS CAC, empty sectors, saturated sectors, firmware mix, cnWave 28 BTS table, optional SM RF distributions. Reuses `cnm.py`.
- **`scripts/busy_rate.py`** — the API-side Busy Index: for every online PMP 450 / ePMP AP with SMs, pulls N days (default 14) of hourly `/performance` and reports each sector's share of hours at ≥90% DL (and UL) frame utilization, plus towers ranked by SM-weighted busy %. ~1 minute for ~300 APs on `main`. Failed pulls are counted and the first error printed to stderr; it exits non-zero when every pull fails or no AP matches. Reuses `cnm.py`.
- **`scripts/cnwave60_e2e_sweep.py`** — one-shot health/config sweep of every cnWave 60 E2E controller on an instance (controller sync, deployment type, node/link counts, offline and parked links, firmware mix). Reuses `cnm.py`.
- **`scripts/cnwave60_link_flaps.py`** — flap history and onset detection for one cnWave 60 link: per-day flap counts, median SNR/MCS, modal beam index, the first flap in the window, and with `--siblings` the same counts for every other link on the node, which separates a sick link from a sick radio. Reuses `cnm.py`.
- **`scripts/cnm.py`** — stdlib-only multi-instance CLI. InfoWest's four instances and their URLs are built in; credentials come from per-instance env vars, set in `~/.config/infowest/.env` (auto-loaded; exported vars win). `CNMAESTRO_<SLUG>_URL` overrides a URL or adds an instance.
- **`.env.sample`** — per-instance credential env vars and where to generate them.

## InfoWest cnMaestro fleet

InfoWest runs four cnMaestro instances. The skill assumes these slugs and routes queries based on the device family the user is asking about:

| Slug      | Host                          | Env  | Holds                                                              |
|-----------|-------------------------------|------|--------------------------------------------------------------------|
| `main`    | `cnmaestro.infowest.com`      | prod | PMP 450 3/5 GHz, ePMP 4500 5 GHz / 4600 6 GHz, cnWave 28 GHz 5G-NR (BTS + CPE), some cnMatrix |
| `cnwave60`  | `cnwave.infowest.com`         | prod | cnWave 60 GHz Terragraph (DN + CN)                                 |
| `wifi`    | `cnwifi.infowest.com`         | prod | Enterprise managed Wi-Fi (cnPilot), some cnMatrix                  |
| `dev`     | `cnwave28.infowest.com`       | dev  | Dev instance, safe to break (formerly hosted cnWave 28 GHz — since moved to `main`; hostname is historical) |

**Routing rule:** when the user asks about a specific family, hit the instance that owns it. Examples:

- "list all ePMP APs that are offline" → `--instance main`
- "is the cn60 mesh healthy?" → `--instance cnwave60`
- "show me cnPilot client counts" → `--instance wifi`
- "test API behavior without touching prod" → `--instance dev`

If the question spans families (e.g., "every offline device across the fleet"), call each prod instance in turn and merge — there is no cross-instance federation API. Surface the per-instance results separately so the user can tell which fleet a problem belongs to.

When the user asks about cnMatrix switches, both `main` and `wifi` hold some — ask which they mean, or query both.

For up-to-date instance config (URLs, credentials status, families), run `cnm.py instances`.

## Choosing a workflow

If the user is asking a question about the API itself — what endpoint, what fields, what request shape — start with the spec lookup workflow below. If they're asking a question about the live fleet, jump to live queries.

When the answer needs both ("write a function that polls /devices and saves the response"), look up the endpoint first, then run a single live call to capture a sample payload before writing the code. cnMaestro response shapes vary by device family and the spec only describes the envelope, not real field population — sample-driven development beats guessing.

## Workflow 1: Spec lookup

1. **Identify the tag** the user's intent maps to. Tags from the spec: `60 GHz cnWave`, `Access Control`, `Alarms`, `AP Groups`, `cnArcher`, `Configuration`, `Devices`, `EasyPass`, `Events`, `Guest-Access`, `Jobs`, `MSP`, `NSE Groups`, `Networks`, `Performance`, `Security`, `Sessions`, `Sites`, `Statistics`, `Switch Groups`, `Towers`, `WLANs`, `Wi-Fi`. The cheat sheet at `references/endpoints-cheatsheet.md` lists the most common path under each tag.
2. **Open `references/yaml/schemas/v2/base.yaml`** and search for the path. Every path is one line and `$ref`s into a file under `references/yaml/schemas/v2/` for the operation definition.
3. **Follow the `$ref` chain** to read parameters, request bodies, and any referenced schemas. Most leaf schemas live in `references/yaml/schemas/v2/devices/`, `references/yaml/schemas/v2/devices/configuration/`, or sibling subdirectories.
4. If the user asks "what fields does endpoint X return", note that the spec often only documents the *envelope* (`data`, `paging`). Real field population per device family is captured live, not from the spec — see Workflow 2 to grab a sample.

To search the spec quickly: `grep -rn "<keyword>" references/yaml/`. To list every path: `grep -E '^  /[a-zA-Z]' references/yaml/schemas/v2/base.yaml | sed 's/:.*//'`.

For auth, pagination, family taxonomy, and response-envelope details, read `references/overview.md`.

## Workflow 2: Live query

The `scripts/cnm.py` CLI handles OAuth client-credentials, retries, pagination, and routing across configured cnMaestro instances.

```bash
# List configured instances and check credentials status
python3 scripts/cnm.py instances

# One-shot GET (route ePMP/PMP queries to the main instance)
python3 scripts/cnm.py get /devices --instance main --params type=pmp

# Auto-paginate the entire 60 GHz mesh
python3 scripts/cnm.py get /devices --instance cnwave60 --all

# POST with JSON body (be deliberate — this reboots a real device)
python3 scripts/cnm.py post /devices/AA:BB:CC:DD:EE:FF/reboot --instance main

# Performance data needs start_time and stop_time (ISO-8601 with a zone; epoch is rejected)
python3 scripts/cnm.py get /devices/AA:BB:CC:DD:EE:FF/performance \
  --instance main \
  --params start_time=2026-05-11T00:00:00Z stop_time=2026-05-11T23:59:59Z

# Test against dev before touching prod (add --insecure only if you hit an SSL error)
python3 scripts/cnm.py get /devices --instance dev
```

Two CLI shapes that bite on the first try. `--params` takes **space-separated** `key=value` tokens, as above — commas are not separators, so `start_time=...,stop_time=...` arrives as one mangled param and the API replies `must have required property 'stop_time'`, which reads like the param was omitted. Repeating the flag doesn't accumulate either; the last `--params` wins. And `--all` returns a **bare JSON array** (it merges the pages) where a single call returns the `{"paging", "data"}` envelope, so code that reaches for `["data"]` on a paginated result fails on the one call you most want to page. A `?query` written into the path works too (quote it for the shell): its pairs are sent ahead of `--params`, so the cheatsheet's `GET /devices?network={nid}&fields=...` form pastes as-is, with or without `--all`.

Before recommending the CLI in a session, confirm which instance to hit and that its credentials are set:

```bash
python3 scripts/cnm.py instances
```

The output flags each instance as `credentials set` or `credentials MISSING`. If creds are missing for the instance you need, surface that to the user and let them export them — don't ask for the secret in chat, don't write it to a file the user didn't ask for. Env var names follow the pattern `CNMAESTRO_<SLUG>_CLIENT_ID` / `CNMAESTRO_<SLUG>_CLIENT_SECRET` (slug uppercased, e.g. `CNMAESTRO_MAIN_CLIENT_ID`).

The CLI is intentionally read-light: it's good for GETs and simple POSTs but is not a full SDK. For a production integration, point Claude at the spec and have it generate proper `httpx` / `requests` code with token caching. Multi-instance integrations should accept the instance slug as input, not hardcode hostnames.

### From n8n

For n8n, see `references/production-integration-lessons.md` section 7 (n8n OAuth2 credential, per-integration API client, request throttling).

## Workflow 3: cnWave 60 GHz direct-to-radio queries

cnMaestro is not the only way to talk to cnWave 60 GHz gear — each radio runs a local HTTPS API (its web GUI backend) at `https://[<mesh-ipv6>]/local/...`. Reach for it when cnMaestro's v2 API doesn't expose the field the user needs (RF temperature `rfT0` is the known case) or when a monitoring host should poll radios directly over the mesh (Nagios-style checks).

It uses device admin credentials (not cnMaestro OAuth), an all-POST `{"success", "message"}` envelope with some sharp edges (the getRadioStats payload is double-JSON-encoded), and self-signed certs. Read `references/cnwave60-local-api.md` before writing any code against it — the flow is short but the quirks are not guessable; the reference is production-verified (it backs a live Nagios check).

Default to cnMaestro first: it's the supported, documented surface with fleet-wide reach. The local API is undocumented, firmware-version-sensitive, and per-device.

## Gotchas worth surfacing proactively

- **Device writes and provisioning have non-obvious rules — read `references/production-integration-lessons.md` first.** Highlights: `PUT /devices/{mac}` was broken on v2 and runs on `/api/v1/` in production; write success is detected by exact `message` strings, not HTTP status; a freshly-POSTed device can't be referenced by a link for a few seconds; `config.variables` only apply when a `template` is named in the same PUT; device names cap at 64 chars.
- **`location.coordinates` is GeoJSON order** — `[longitude, latitude]`, the reverse of the colloquial lat/lon. Flipped coordinates are the classic bug here.
- **"Is it up" differs by family.** PMP/ePMP devices report `status: "online"/"offline"` (string); cnWave 60 devices report `online: true/false` (bool). `status_time` is seconds spent in the current state (uptime *or* downtime), not a timestamp.
- **cnWave 60 "network" = one E2E controller, and users name it by site.** "StGeorgeEast" is `E2E-WCO-StGeorgeEast` in the API; resolve via `GET /networks --instance cnwave60` before any network-scoped call (three naming generations coexist, plus a `default` placeholder with no controller — match on the site token). The controller-health / outage-triage endpoint set and recipe are in `references/endpoints-cheatsheet.md` ("Health check / outage triage"); for every controller at once, `scripts/cnwave60_e2e_sweep.py` does the loop and the section "Fleet-wide controller review" explains what it tolerates and why.
- **Three "is it up" shapes on cnwave60, not two.** Devices use `online` (bool), but `/cnwave60/networks/{nid}/links` uses `status: "online"/"offline"` (string). And on recovery, a node reporting a *long* `status_time` never rebooted — cnMaestro lost sight of it; don't report it as a power event.
- **A flapping cnWave 60 link is diagnosed from `link_up` in `/performance`, not from its current state** — a link polled between re-ignitions looks online. The counter climbs while the link holds and resets on each re-ignition, so decreases are flaps and the series dates the onset to the hour. Before concluding anything about the link, pull the same window for its siblings on that sector and for the far end's own links: if they are flat, the fault is that one path. And do not read the `rx_beam_azimuth_angle` / `tx_beam_azimuth_angle` fields as steering error off boresight — healthy links carry values like -95 and +118 at MCS 12, dish ends report ~0.0 whatever their health, and nothing in the API measures physical alignment. Two things that decide whether the read is any good: ask whether a tech is working the link before calling a burst of drops a fault (alignment work is indistinguishable from failure in this data), and judge a physical repair by both ends *backing off* `tx_power_index`/`eirp` with `fade_margin` rising, not by SNR, which the radios chase. Full recipe, the RF baselines to compare against, and `scripts/cnwave60_link_flaps.py`: `references/endpoints-cheatsheet.md` ("Diagnosing a flapping cnWave 60 link").
- **Each cnMaestro instance has its own OAuth credentials.** A token from `main` is useless on `cnwave60`. The CLI handles this per-instance automatically; custom code needs to track tokens per instance too.
- **Confirm the instance before destructive actions on prod.** `dev` is fine to break; `main` / `cnwave60` / `wifi` hold real customer traffic. When the user says "reboot this AP" without naming an instance, infer it from the device family but call out which prod instance you're about to touch before issuing the POST.
- **OAuth tokens last 1 hour.** The CLI caches the token for the process lifetime only. Long-running tools should refresh proactively around the 50-minute mark.
- **Self-signed certs are common on on-prem cnMaestro X.** The CLI accepts a `--insecure` flag that disables verification; default is to verify. If the user hits an SSL error, suggest `--insecure` after confirming this is an internal host.
- **Pagination has two flavors.** Most list endpoints use `offset`/`limit`; some return a `next_continuation_token` instead. The CLI's `--all` mode handles both (a full page with neither a token nor `paging.total` ends the walk with a stderr warning that more may exist), but custom code should check `paging.next_continuation_token` first and fall back to offset math.
- **Response shapes vary by device family.** A `/devices/{mac}` response for a PMP 450 AP, an ePMP SM, and a cnWave 60 GHz DN have overlapping but non-identical fields. When writing typed code, capture real fixtures per family before locking schemas.
- **Time fields: ISO-8601 with an explicit zone, always.** `/performance` rejects epoch seconds (422) and reads a zone-less timestamp as UTC, so a window built from local wall-clock time lands six hours in the past. Rows come back oldest-first and auto-downsampled to the window (5-minute samples for a few hours, hourly at 24 h). An hourly row is stamped at the **end** of its hour: the 17:00 row averages 16:00-17:00, so reading it as the start dates an onset an hour late. Details and the bug pattern this prevents: `references/production-integration-lessons.md` §7.
- **"Statistics" vs "Performance" are different.** `/devices/{mac}/statistics` is point-in-time; `/devices/{mac}/performance` is a time series with required `start_time` / `stop_time`. Recommending the wrong one wastes a round trip. **`/performance` is paged like a list endpoint** — 100 rows per page with `paging.total`, so a 14-day hourly window (~337 rows, verified on `main` 2026-10-09) comes back as four pages, and a single GET silently hands you the first ~4 days with no error. Use the CLI's `--all` (it walks `offset` against `paging.total`) or the same loop in your own code; a 14-day pull works, so don't assume a 7-day cap.
- **AP "Busy Index" is not in the API.** The cnMaestro UI's busy rate ("% of hours over 90% utilization in the last 7 days") has no field on `/statistics`, `/performance` or anywhere in the 5.2.0 spec; derive it yourself from stored hourly `/performance` `radio.dl_frame_utilization` samples (share of hours above 90 over a trailing 7 days, per direction). `scripts/busy_rate.py` does exactly that, fleet-wide or for one `--tower`; ePMP 4600 rows carry no UL series, so their UL busy % is blank, not zero.
- **ePMP `/statistics` RF fields live at `radio.channel_width` / `radio.frequency` (nested, NOT top-level), and `channel_width`'s format varies per device**: some units return an enum int (`5` = **80 MHz** — decoded/verified against known-width radios, InfoWest 6 GHz fleet 2026-08-13), others literal strings `"20 MHz"`/`"40 MHz"`. Same firmware can return either — key off both formats, and treat an unmapped value as unknown, never as MHz. `radio.frequency` is the DEPLOYED center in MHz. **Same nested shape on PMP 450** (verified 2026-08-20 across 3 GHz CBRS and 5 GHz APs): `radio.frequency` = live deployed center, `radio.channel_width` came back in the string form (`"30 MHz"`/`"40 MHz"`). This is the ground-truth source for auditing AMS frequency columns (see ams-db skill — the two AMS columns have per-family opposite semantics).
- **A PMP 450 sector dropping some of its SMs is diagnosed from the SMs' SNR history, not the AP's health.** The AP's `/performance` `sm_drops` dates the onset; then compare the flapping SMs' `radio.dl_snr_v`/`dl_snr_h` before and after it against their `radio.dl_rssi`. A falling SNR on steady RSSI points to interference. Recipe: `references/endpoints-cheatsheet.md` ("Diagnosing a PMP 450 sector that is shedding SMs").
- **`/devices` query params are finicky (verified 2026-08-20, on-prem 5.2.0)**: `mode` is NOT a filter param (400 "must NOT have additional properties" — it's only a response field); `tower=` filter 400s without a `network=` alongside; some `fields=` combos 500 "Invalid fields" (e.g. adding `network`/`status` to `fields=name,mac,tower,mode` broke, while that base set worked). Practical recipe for "all APs at tower X": fetch `--all` with `type=<family>&fields=name,mac,tower,mode` and filter `mode == "ap"` + tower client-side. **`/devices/statistics` is the inverse** (verified 2026-09-13): it takes `mode=`/`network=`/`tower=` and dotted `fields=` but 400s on `type=` — so `mode=ap` is the one-call fleet RF snapshot, and the family split is done client-side on `type` (`pmp`, `epmp`, `cnWave 5G Fixed`) and on `radio.frequency` for band. Fleet review recipe and `scripts/fixed_wireless_sweep.py`: `references/endpoints-cheatsheet.md` ("Fixed-wireless fleet review").
- **Device-level `location.gps` is effectively unpopulated on the ePMP fleet** (verified 2026-08-27, `main`: 58/59 APs and all ~650 SMs report `0,0`). Location truth in cnMaestro is the **tower** object — for GPS audits, map each AP's `tower` field to tower coordinates instead of trusting device GPS. Towers are fetched per network: `GET /networks/{name}/towers` (top-level `GET /towers` 400s); `location` is a GeoJSON Point, so `coordinates` is `[lon, lat]`. Caveat: some APs have an empty `tower` field and therefore no location at all. The radio's GPS-puck coordinates are NOT exposed by the API — ePMP `/statistics` carries only `gps_sync_state` — so coordinates get INTO cnMaestro only by writing them (`PUT /api/v1/devices/{mac}` with `latitude`/`longitude`, see `references/production-integration-lessons.md`), not by reading the puck.
- **A radio mid-reconfig reports `radio.frequency: 0`** (seen while channel changes apply). Never persist a 0 frequency downstream — re-poll after the radio settles.
- **Not every radio metric is in cnMaestro.** If a spec search comes up empty, check the direct-to-radio surfaces before telling the user it's unavailable: cnWave 60 has a local JSON API (`references/cnwave60-local-api.md`; temperature is the known case), and PMP 450 has only its web GUI, scrapeable per `references/pmp450-local-ui-scrape.md` (SNMP community strings, per-SM bridge tables, CBRS grant detail are the known cases). Another known gap: 6 GHz ePMP 4600 carries **no AFC / EIRP / grant field** on `/devices/{mac}` or `/statistics` — `radio.tx_power` is the only power-related value — so AFC-aware spectrum work has no data source here at all.
- **Output files can be customer lists.** `--json`/`--csv`/`-o` write to the path given, relative to the cwd, which is often a repo checkout. `fixed_wireless_sweep.py --sm --json` holds every SM row, and SM names are `<accountID> - <contactName>`, so write it to a scratch directory outside any repo and delete it when done.
- **Handing a human a link.** The UI has stable MAC-keyed dashboard URLs per family (`references/endpoints-cheatsheet.md`, "cnMaestro UI deep links") — include one when the answer is about a specific radio and the user will go look at it.
- **Where the production code is.** When a claim in this skill needs re-checking against what InfoWest actually runs, `references/production-integration-lessons.md` §8 maps the AMS libraries and cron jobs that drive the `main` and `cnwave60` instances.
- **cnMaestro ≠ cnHeat.** "Can we serve this address?", predicted RSL, prequal, coverage heatmaps — that's cnHeat (separate product, separate API, separate skill: `cnheat-api`). cnMaestro answers questions about the live fleet, not modeled propagation.

## Updating the bundled spec

The bundled `references/yaml/` tree was mirrored from a live cnMaestro 5.2.0 install (the on-box Swagger/OpenAPI assets that back its API docs UI). After a cnMaestro upgrade, re-pull the yaml tree from the instance's API docs assets and replace `references/yaml/` wholesale, then spot-check `base.yaml`'s path count against the release notes. Keep the spec version noted here in sync (currently **5.2.0**).
