# Production integration lessons

InfoWest has run automated integrations against its cnMaestro instances since ~2020 — full-fleet nightly syncs, per-device polling, and end-to-end cnWave 60 GHz provisioning. This file captures the API behavior that experience established: verified payload shapes, write-operation choreography, exact success sentinels, and field semantics that the OpenAPI spec doesn't tell you. Read it before writing any code that *modifies* devices, provisions cnWave 60 GHz, or interprets device status fields.

Everything here reflects what production code actually sends and reads — stronger evidence than the spec, but frozen at the cnMaestro versions the fleet runs; re-verify sentinels and the v1 workaround after upgrades.

## Table of contents

1. [Known API bugs and workarounds](#1-known-api-bugs-and-workarounds)
2. [Success detection: exact-string sentinels](#2-success-detection-exact-string-sentinels)
3. [Write operations with production-proven payloads](#3-write-operations-with-production-proven-payloads)
4. [cnWave 60 GHz provisioning choreography](#4-cnwave-60-ghz-provisioning-choreography)
5. [Field semantics per family](#5-field-semantics)
6. [MAC handling](#6-mac-handling)
7. [Pagination and polling patterns](#7-pagination-and-polling-patterns)
8. [Where the production integrations live](#8-where-the-production-integrations-live)

## 1. Known API bugs and workarounds

- **`PUT /devices/{mac}` is broken on v2 — production calls it on `/api/v1/`.** The v2 device-update endpoint misbehaved when the integration was built (~2020), and device updates have run against `/api/v1/devices/{mac}` ever since; every other call uses v2. If a v2 device update misbehaves, try v1 before concluding the payload is wrong — and if you get a chance, test whether current cnMaestro versions have fixed v2 so the workaround can retire.
- **Device onboarding is not immediately consistent.** After `POST cnwave60/devices`, an immediate link POST referencing the new node fails; production waits ~3 seconds between device-add and link-add. Any create-then-reference sequence should poll or delay.
- **Offline devices give you hollow `/devices/{mac}/performance` rows, not an error.** Older cnMaestro returned an `error` object for an offline device; on 5.2.0 (verified 2026-09-13) the call succeeds and returns one identity-only row per hour (`mac`, `name`, `timestamp`, no `radio`/`ethernet` block). Code that reads `radio.*` off a row has to tolerate the block being absent, and "rows came back" no longer means "the radio was up".
- **"Ghost" APs 422 on `/performance` instead.** A different population from the hollow rows above: pre-claimed or abandoned records with `mode: "ap"`, offline for months, empty `tower`/`network`, null `product`/`software_version`. Their performance endpoint returns HTTP 422 with exactly `{"error":{"message":"Requested data not found.","cause":"Requested data not found."}}` — the signal is nested under `error`, not top-level, and the string ends in a period. Match on that body verbatim (an integration once shipped a matcher against a paraphrased fixture that passed its tests and never fired in production) and treat the AP as an empty series, not a failed pull.
- **Onboarding an already-claimed device errors, but idempotently.** `POST /devices` for a claimed MAC returns `error.message == "Device is already claimed : <MAC>"`; production treats that as success. Match on the `"already claimed"` substring for idempotent onboard logic.
- **Setting `config.variables` requires naming a template.** Push `variables: {...}` together with a `template` name in the same PUT — variables without a template don't take effect.
- **Some hardware rejects API GPS writes.** 3 GHz/CBRS PMP SMs won't accept `latitude`/`longitude` via the API; production flags those for manual fixes instead. If a coordinate PUT silently doesn't stick, suspect the hardware/SKU before your code.
- **CBRS (3 GHz) SMs are kept out of onboarding automation entirely.** Production's add-SM paths and the nightly "onboard what AMS knows but cnMaestro doesn't" audit both skip the 3 GHz SM models, and equipment-pickup tickets for a 3 GHz radio tell a human to delete the CBRS grant and remove the device from the onboarding queue by hand. The reason is that the API has no grant surface — the spec's only CBRS content is event codes (`CBRS_GRANT_SUSPEND`, `CBRS_GRANT_TERMINATE`, …) and the single-device `cbrs_status`/`cbrs_state` fields — so a device claimed or deleted by API can strand a SAS grant. Treat CBRS provisioning and teardown as UI work and automate only the read side (`pmp450-local-ui-scrape.md` for grant detail).

## 2. Success detection: exact-string sentinels

cnMaestro write responses don't carry reliable machine-readable status — production string-matches `message` exactly:

| Operation | Success looks like |
|---|---|
| `DELETE /devices/{mac}` | `message == "Success"` |
| `POST /devices/{mac}/reboot` | `message == "Reboot request submitted successfully. Please check the device."` |
| Errors generally | present in `error.message`; HTTP status is not trustworthy on its own |

These strings are version-fragile. Prefer checking for the *absence* of an `error` key first, and treat the sentinel as confirmation; log the full body when neither matches.

## 3. Write operations with production-proven payloads

Payloads verified in production (main instance, PMP/ePMP):

```jsonc
// Onboard/claim: POST /devices
{ "mac": "AA:BB:CC:DD:EE:FF", "name": "...", "type": "pmp", "approved": true }
// approved=false leaves it pending approval in the UI; both are used in practice.
// Only type "pmp" is verified — the ePMP onboard type value is unconfirmed.

// Update: PUT /api/v1/devices/{mac}   (v1! see §1)
{
  "name": "...",              // hard cap: 64 chars — cnMaestro rejects longer
  "description": "...",       // free-form — commonly used to store an external account/billing ID
  "latitude": 37.1, "longitude": -113.6,
  "azimuth": 245,
  "approved": true,
  "template": "sm-set-location-info",
  "variables": { "SITE_CONTACT": "...", "SITE_LOCATION": "..." }
}
```

InfoWest fleet **naming conventions** (useful when interpreting device listings): SMs are `"{accountID} - {contactName}"`, APs are `"{locationName} {apName}"`, cnWave CNs are `"{contactName} - {accountID}"` (quotes/periods stripped), and retired SMs are renamed `"old - {name} - {mac}"` before cleanup. The 64-char name cap is enforced API-side.

## 4. cnWave 60 GHz provisioning choreography

The full E2E sequence production uses to bring a CN online. `{network}` is the E2E controller ID. Hierarchy: **network → site → device → link**.

```text
1. POST cnwave60/networks/{network}/sites
   { "name", "latitude", "longitude", "altitude", "accuracy": 5 }
2. POST cnwave60/devices
   { "network", "name", "mac", "site", "model", "mode": "CN",
     "pop": false, "azimuth": <deg toward DN>, "elevation": 0 }
   // model normalized: "V3000..." → "V3000", "V2000..." → "V2000"
3. PUT cnwave60/networks/{network}/devices/overrides   (DHCP Option-82)
   { "<deviceName>": { "dhcpParams": { "dhcpOpt82": {
       "circuitID": "cnwave60-cn", "remoteID": "$nodeMac$", "opt82Enabled": true } } } }
   // "$nodeMac$" is a literal cnMaestro macro token, not a placeholder to substitute
4. wait ~3s   (controller must register the device before a link can reference it)
5. POST cnwave60/networks/{network}/links
   { "name": "link-{a_name}-{z_name}",   // endpoints sorted alphabetically by name
     "a_node_name", "a_node_mac", "z_node_name", "z_node_mac",
     "link_type": "wireless" }
6. PUT cnwave60/networks/{network}/links/{link}/ignition  { "enable": true }
```

Teardown reverses it: delete link → delete device (`DELETE /devices/{mac}` — generic path, **no** `cnwave60/` prefix) → delete site.

Two update calls cover the post-install changes production actually makes, both triggered when a customer's GPS coordinates are corrected: `PUT cnwave60/networks/{network}/sites/{site_name}` with the same body as the create (moves the site), then `PUT cnwave60/devices/{mac}` with `{ "pop": false, "azimuth": <recomputed heading toward the DN>, "elevation": 0 }` (re-aims the CN). `azimuth` is computed client-side from CN→DN coordinates; cnMaestro doesn't derive it.

**Names on the `cnwave60` instance are customer-identifying.** Production names the site and the CN after the subscriber (`"{contactName} - {accountID}"`), and link names concatenate both endpoint names (`link-{DN}-{contactName} - {accountID}`). So a link or site listing from this instance is a customer list — apply the same PII handling as billing data, keep names out of shared summaries unless needed, and never paste real link names into skill content or tickets that leave the company.

**Sector-MAC derivation (link endpoints).** The link API wants the DN's *per-sector* radio MAC, not its base MAC. Derivation: first octet = `base_octet + 0x02 + (0x10 × sector_index)` — i.e., set the locally-administered bit and add a per-sector 0x10 offset. Non-obvious and required for programmatic link creation.

**"PTP Links"** is a reserved network name on the cnwave60 instance holding point-to-point links — fleet-cleanup automation must skip it.

## 5. Field semantics

What the fields actually mean, per years of production consumption:

| Field | Semantics |
|---|---|
| `status` (PMP/ePMP/cnWave 28, string) | `"online"`/`"offline"` — live connection state, **on the `/statistics` endpoints** (`/devices/statistics` and `/devices/{mac}/statistics`). Production gates all rename/config writes on `status == "online"`. |
| `online` (**bool**, every family) | The "is it up" field on `/devices` and `/devices/{mac}` — for PMP/ePMP/cnWave 28 too, not only cnWave 60 (verified on `main` 2026-09-13: neither device endpoint returns `status` for any family). So the shape follows the *endpoint*, not the family: `/devices*` → `online` bool, `/statistics` → `status` string, cnWave 60 links → `status` string. A consequence worth knowing when a downstream mirror looks stale: integrations written against older cnMaestro read `status` off `/devices` rows, and on 5.2.0 that key is simply absent — the code sees null, never errors, and silently stops updating (InfoWest's AMS `service_canopy_sms.cnmaestro_status` column is fed exactly this way; re-verify it before trusting it). |
| `status_time` (seconds) | Time spent **in the current status** (uptime if online, downtime if offline) — not a timestamp. |
| `msn` | Manufacturer serial number — the field to reconcile against inventory/billing systems. |
| `product` | Model name string — the model discriminator on list responses. |
| `ap_mac` | An SM's registered parent AP — the authoritative "which sector is this SM actually on" field; audit sector assignments against it. |
| `location.coordinates` | **GeoJSON order: `[0]` = longitude, `[1]` = latitude.** Easy to flip. |
| `description` | Free-form; safe scratch field for external-system cross-references (InfoWest stores account IDs here). |
| `mode` | The role discriminator, present on `/devices` and `/statistics`: `ap`/`sm` for PMP and ePMP, `bts`/`cpe` for cnWave 28, `sw` for cnMatrix, `DN`/`CN` for cnWave 60. Use it to keep cleanup automation from touching APs. (An older integration read `"pmp"` for SMs from `/devices/{mac}/statistics`; the 5.2.0 bulk endpoint returns `sm`.) It can also be the empty string: ~985 `/devices` rows on `main` (2026-08) carried `mode: ""` — unclassified records, almost all `type: pmp` — so filter them out alongside `product: null` rather than letting them land in an "unknown role" bucket. |
| `product: null` + `onboarding.state` `WAITING_FOR_DEVICE` / `IN_QUEUE` | A **pre-claimed device that has never connected** (install stock claimed by MSN/MAC). It is listed on `/devices` with `type: pmp` regardless of real family — ePMP OUIs `BC:E6:7C` show up as `pmp` — with null `product`/`software_version`, `online: false`, `name` = `PMP-<mac tail>` or the raw MAC, and it is **absent from `/devices/statistics`**. Exclude these from offline counts and firmware audits (on `main` 2026-09-13 they were ~1,000 of 12,400 rows, 8% of the inventory). |
| `cbrs_status` / `cbrs_state` (PMP, **single-device `/devices/{mac}` only**) | `cbrs_status` is `"Enabled"`/`"Disabled"` (5 GHz APs and SMs report `Disabled`); `cbrs_state` (`"Registered"`, ...) appears only when enabled. Neither is on the list endpoint — `fields=cbrs_status` on `/devices` is silently ignored, not rejected — so a CBRS audit is one GET per 3 GHz AP. Grant-level detail (channel, EIRP, expiry) is still only on the radio's web UI (`pmp450-local-ui-scrape.md`). |
| `config.variables` (`/devices/{mac}` only) | The template variables cnMaestro holds for the device — InfoWest templates populate `LATITUDE`/`LONGITUDE` (strings), `SRC_MAC`, `HEIGHT`, `DISPLAY_NAME`, `SITE_CONTACT`. Second source of device coordinates when `location` is `0,0`. Also single-device only: `description`, `inactive_software_version` (the standby bank — non-empty means an image is staged but not activated), and `overrides`. |
| `radio.sessions_dropped` (PMP SM) | Cumulative since the SM's session began (floor is 1, the initial registration), not a rate. Hundreds-plus on an online SM with `dl_rssi` below about −72 dBm = a marginal link that re-registers constantly; compare against `ap_mac` siblings before blaming the AP. |
| `radio.dl_snr_v` / `dl_snr_h`, `dl_modulation` / `ul_modulation` (PMP SM, `/statistics`) | SNR is **split per polarization** — `dl_snr_v`/`dl_snr_h` and `ul_snr_v`/`ul_snr_h` — with no combined value, so pick a rule (min, or mean) and apply it consistently. Modulation is Cambium's rate-scale string, not a generic name: across 10,840 SMs on `main` (2026-08) every value was `<N>X MIMO-A` or `<N>X MIMO-B`, N = 1–8. Rank by the leading integer, with `MIMO-A` below `MIMO-B` at the same N; a rank table of `QPSK`/`QAM-64` names matches zero rows and silently disables whatever depends on it. Null on offline SMs. Alongside: `dl_lqi`/`ul_lqi`, `dl_pkts_loss`. |
| `distance` (PMP/ePMP SM, top level) / `maximum_range` (AP) | SM distance from its AP in km, straight on the SM row — a better input than deriving it from coordinates. cnWave 28 CPEs report top-level `distance` as null; their range is `radio.cpe_range`. |
| `radio.dfs_status` (PMP AP) | `"Idle"` = channel outside the DFS band, nothing to do; `"Normal Transmit"` = DFS (or CBRS) channel cleared and transmitting; `"Checking Channel Availability... Time remaining: N second(s)"` = 60-second CAC in progress, SMs are dropped until it finishes (seen after channel changes and on APs recovering from a radar hit). ePMP reports `"not-applicable"`. |
| `radio.sync_source` / `radio.sync_state` (PMP AP) | Where TDD sync comes from (`Main/Power Port (Cambium Sync)`, `Timing Port (UGPS/cnPulse)`, `On-board GPS`, or `Searching`) and whether it is held (`Receiving Sync (…% Sync pulses received)`) or lost (`Generating Sync - Free Run`). Free-run APs self-interfere with their tower-mates on TDD; cnMaestro raises the minor `GPS Sync` alarm for the same condition, so both surfaces agree. |
| `radio.dl_frame_utilization` / `ul_frame_utilization` (PMP AP) | Percent of TDD frame slots in use — the sector's real capacity meter, and a **sustained** value: a busy 3 GHz sector sat at 100/75 for two straight hours of 5-minute `/performance` samples. Use it, not throughput, to rank sectors for splits. Null on SMs. |
| `radio.dl_mcs` / `ul_mcs` (ePMP 4x00, `/statistics`) | Encoded, not a plain index: observed values are `1xx` and `2xx` (e.g. `211`, `106`). Reading it as `<streams><MCS index>` — 2 = dual-stream, 1 = single-stream, low digits = 802.11 MCS 0–11 — matches the fleet's RSSI/SNR ordering, but this decoding is inferred from live data, not from Cambium documentation. PMP 450 reports `dl_modulation` as text instead (`"8X MIMO-B"`, `"1X MIMO-A"`). |
| cnWave 28 `radio` (BTS) | `frequency` is a **string** in MHz with three decimals (`"27556.000"`), `bandwidth` a string (`"112 MHz"`), `link_symmetry` `"5:2"`, `max_eirp` a string, `polarization` `Horizontal`/`Vertical`; `dl_frame_util`/`ul_frame_util` (note: not `_utilization`) are the capacity meters. Top-level `connected_cpe` / `registered_cpe` replace `connected_sms`; `interfaces[]` gives per-port counters (`Main`, `SFP 1`, `SFP 2`, `Wireless`); `boot`/`shutdown[]` carry the last restart reasons. **`dl_frame_util`/`ul_frame_util` exist only on `/statistics` and are live, instantaneous readings** — the BTS's hourly `/performance` rows carry just `radio.dl_throughput`/`ul_throughput` plus top-level `cpe_connected`/`cpe_registered`, no utilization series at all. So 28 GHz capacity can't be read as a percentile of hourly samples the way PMP/ePMP can; it is one point sample per poll, and the poll has to land in the evening peak or it measures night load (a nightly 03:15 job silently produced a 3–4 am picture). Rank it in its own cohort and say so. |
| cnWave 28 `radio` (CPE) | `dl_rx_power`/`ul_rx_power` (dBm), `dl_mcs`/`ul_mcs` (plain 0–23 here), `dl_evm`/`ul_evm`, `cpe_range` (km), `current_eirp`, `dl_backoff`/`ul_backoff`, `dl_sounding_state`/`ul_sounding_state` (`Tracking` is steady state, `Assessing` is re-acquiring). Top-level `cpe_registration_state`, `cpe_registration_count`, `cpe_imsi` (the SIM identity — treat as device-identifying data), `ethernet_interface`/`wireless_interface` counters. **No parent/BTS field**: the CPE row carries `tower` and `network` but nothing naming its sector, `GET /devices/{bts_mac}/links/statistics` returns 400 (cnWave 60 only) and `GET /devices/{bts_mac}/clients` returns an empty list (a Wi-Fi concept), so a CPE can be attributed to a tower but not to a BTS at multi-BTS towers — report 28 GHz CPE health at tower level rather than guessing. Top-level `distance` is null; use `radio.cpe_range`. |
| `radio.color_code` (statistics) | Cambium sector color code — statistics-endpoint only, not on `/devices`. |
| `radio.channel_width` (statistics, ePMP) | **Format varies per device**: enum int `5` = 80 MHz (verified InfoWest 6 GHz sweep 2026-08-13) vs literal `"20 MHz"`/`"40 MHz"` strings — same firmware can emit either. Map both; unmapped values = unknown, not MHz. |
| `radio.frequency` (statistics, ePMP) | Deployed center frequency in MHz. **`0` = radio mid-reconfig** — re-poll, never persist. 5985 @ 80 MHz is the legitimate 6 GHz floor channel (bottom edge = U-NII-5 band edge), not an anomaly. |
| `network` | Container name; on cnwave60 it's the E2E controller. |
| `ipv6` (cnWave 60) | Mesh address of the radio — also the host for the local on-device API (see `cnwave60-local-api.md`). |
| `ethports[]` / `radios[]` (cnWave 60, `/devices/{mac}/statistics`) | Per-port counters (`port`, `speed`, `rx_pkts`/`tx_pkts`, errors, drops) and per-sector radio state (`id`, `mac` = the sector MAC that link endpoints reference, `channel`, `sync_mode`, `rx_bps`/`tx_bps`). Full row also carries `cpu`, `memory`, `last_sync`, `site`/`site_id`. `fields=status,ipv6,ethports,radios` is the production up-check projection. |
| `mode` (cnWave 60, on `/devices`) | `"DN"` / `"CN"`. No POP indicator exists in the API — InfoWest marks POP nodes with a `-POP` name suffix. |
| `ip` (cnWave 60) | Always the link-local placeholder `169.254.1.1`; meaningless for reachability. Use `ipv6`. |
| link `status` (`/cnwave60/networks/{nid}/links`) | String `"online"`/`"offline"` — a third "is it up" shape, distinct from the device `online` bool. `link_status_time_in_sec` is the link-level `status_time`; `ignition_attempts` accumulates across the link's life. |
| `status_time` on recovery | A node returning from offline with a long `status_time` (days) never rebooted — cnMaestro lost visibility, the radio stayed up. A short value means it actually restarted. Verified 2026-09-13 during a POP visibility loss. |
| link stats `rssi` / `rx_mcs` / `tx_mcs` | cnWave 60 link quality: RSSI in dBm plus current MCS rates, from `cnwave60/devices/{mac}/links/{link}/statistics`. |

## 6. MAC handling

cnMaestro accepts and returns colon-separated MACs; production normalizes to **UPPERCASE colon-separated** before every call on both instances. Path parameters embed the MAC directly (`/devices/AA:BB:CC:DD:EE:FF`). Normalize case early — mixed-case comparisons against API responses are a recurring bug source. Unverified: some legacy tooling called `GET /devices/{mac}` with *colonless* MACs for APs but colon format for SMs, suggesting the endpoint may accept both — confirm with a live probe before relying on colonless.

## 7. Pagination and polling patterns

- Production sync jobs page `/devices` with `limit=50`, `offset += 50`, `sort=mac`, terminating on `paging.total`. `status=offline` / `status=online` work as list filters on the main instance (note: the *list* filter param is `status` here, while `fields=status` is invalid on the list endpoint — see the cheatsheet). `status=offline` and `online=false` are **not** the same set: the former excludes pre-claimed never-connected devices, the latter includes them (2,708 vs 3,739 `type=pmp` rows on `main`, 2026-09-13), while `status=online` and `online=true` agree. Cleanup jobs that page `status=offline` therefore never see install stock — which is what you want.
- Off-by-one to avoid: `while (offset <= total)` fetches one extra empty page when total is an exact multiple of the limit. Use `<`.
- **No enforced rate limit has ever been hit** in years of nightly full-fleet sweeps plus unthrottled per-device GET loops. Treat rate limiting as effectively absent on these on-prem instances, but keep the good-citizen defaults from `overview.md` for new code.
- Token caching at scale: cache tokens in shared storage (a DB table works) with a **60-second expiry safety pad** on both read and write — many cron jobs can then share one token instead of minting per-process. Key the cache row on `(base_url, client_id)` so one table serves every instance without a `main` token ever being replayed against `cnwave60`.
- **`/performance` time handling (verified 2026-09-13, 5.2.0).** `start_time`/`stop_time` take ISO-8601 only — epoch seconds get 422 `Invalid start_time`. A value with no zone is parsed as **UTC**, so a window built from local wall-clock time (`date("Y-m-d\TH:i")` on a Mountain-time server) lands six hours in the past; send `Z` or an offset. Rows are returned **oldest-first** and the server picks the resolution from the window: a 3 h window gave 36 five-minute samples, a 24 h window 24 hourly ones (hourly rows add `uptime`/`online_duration`). An hourly row's `timestamp` is the **end** of its bucket (verified 2026-12-17 on `main`: a PMP 450 AP's hourly `dl_frame_utilization` at 17:00 equalled the mean of its 5-minute samples from 16:02 to 16:57, and the 18:00 row matched 17:02-17:57), so when dating an onset from hourly data, the change happened in the hour *before* the first bad row. Response `timestamp`s carry the server offset (`-06:00`). Production's map-icon coloring reads `data[0].radio.dl_modulation` from a naive-local 24 h window — i.e. the sample from ~30 hours ago — which is the bug pattern this bullet exists to prevent; for "current modulation" use `/statistics`, or `data[-1]`.
- **`/performance` pages at 100 like a list endpoint** (verified 2026-10-09, 5.2.0): a 14-day hourly window on an AP returned `paging.total: 337` over four pages, and an unpaged GET returned rows 1–100 — the oldest ~4 days — with no hint that anything was cut. Walk `offset` against `paging.total` exactly as for `/devices` (`cnm.py --all` does); a capacity tool once shipped keeping 100 of 336 samples per sector, which only showed up when someone counted rows against the window.
- **From n8n.** n8n's generic **OAuth2 API** credential (client-credentials grant, access-token URL `<base>/api/v2/access/token`, auth sent in the header) works directly on the HTTP Request node — `authentication: genericCredentialType`, `genericAuthType: oAuth2Api` — with token refresh handled transparently (verified on `main`, 2026-08; check whether Ignore SSL Issues is needed for the on-prem cert). No separate token-fetch node is needed. Issue a **separate API client per integration** (its own cnMaestro client ID and secret, stored in the n8n credential) rather than reusing another tool's client ID, so each one shows up distinctly in cnMaestro's logs and can be revoked on its own. The instance enforces no server-side limit, so be polite by construction: set batching `{batchSize: 1, batchInterval: 200}` on every HTTP node, and `requestInterval: 200` plus a `maxRequests` fuse on paginated ones (~5 rps) so a runaway loop stops itself.

## 8. Where the production integrations live

Everything above was distilled from InfoWest's AMS codebase (GitLab `iw-ams`), so when a claim here needs re-checking against what actually runs, read the source rather than guessing. All of it targets the `main` and `cnwave60` instances; nothing in production talks to `wifi` or `dev`.

| Piece | What it does |
|---|---|
| `library/cnmaestro.inc` | PMP/ePMP client for `main`: token (cached in a single-row DB table), `GET /devices/{mac}` + `/statistics` + `/performance`, paged `GET /devices`, `POST /devices` onboard, the v1 `PUT` update, `DELETE`, reboot. MAC normalizer accepts pairs or quads and emits uppercase-colon. |
| `library/cnwave.inc` | cnWave 60 client for `cnwave60`: site/device/link CRUD, Opt82 overrides, per-link statistics, token cached in `api_token_cache` keyed by URL + client id. Provisioning is driven from `library/service_cnwave.inc` (assign/remove DN). |
| `scripts/cnmaestro/sm_status_update_cron.php` | Seven times a day, pages `/devices` and mirrors up/down into AMS `service_canopy_sms.cnmaestro_status` (see the `online` caveat in §5). |
| `scripts/cnmaestro/ams_cnmaestro_audit_cron.php` | Nightly: every non-CBRS SM assigned to an AP in AMS but unknown to cnMaestro gets onboarded (`type: pmp`, `approved: true`). |
| `scripts/cnmaestro/cnmaestro_old_sm_cleanup_cron.php` | Daily: pages `status=offline`, skips AP IPs, AMS-assigned MACs, the `PTP Links` network and a hard-coded allow-list, confirms `mode != "ap"` via `/statistics`, then `DELETE`s. |
| `scripts/cnmaestro/sm_info_update_cron.php` | Daily: for every online SM, pushes name / `description` (= AMS userID) / GPS / `SITE_CONTACT` + `SITE_LOCATION` template variables when they drift from AMS. |
| `scripts/cnmaestro/ap_info_update_cron.php` | Weekly: renames online APs to `"{location} {apName}"` when cnMaestro disagrees with AMS. |
| `web/newmail/include/display_cambium_reboot_popup.lib.php`, `sites/map.php`, `include/cnwave_online_check.php` | The interactive uses: reboot button (gated on `status == "online"`), map icon color from SM modulation, and the 30-second cnWave CN up/IP/RSSI widget. |

The AMS-side columns those jobs write (`cnmaestro_status`, `cnmaestro_name`, `cnmaestro_link`, `e2e_id`) are documented in the `ams-db` skill.
