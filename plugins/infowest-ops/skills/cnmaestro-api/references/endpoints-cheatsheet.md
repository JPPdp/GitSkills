# cnMaestro endpoints cheat sheet

Quick map from "what does the user want?" to the right endpoint. For full request/response detail, follow the path into `references/yaml/schemas/v2/base.yaml` and chase the `$ref`.

This is curated, not exhaustive — 132 paths exist; the high-value ones for fleet ops and integrations live here. For everything else, `grep -rn "<keyword>" references/yaml/`.

## Inventory

| What you want                | Endpoint                              |
|------------------------------|---------------------------------------|
| List all devices             | `GET /devices`                        |
| One device's metadata        | `GET /devices/{mac}`                  |
| Networks / sites / towers    | `GET /networks`, `GET /networks/{nid}/sites`, `GET /networks/{nid}/towers` |
| Switch groups (cnMatrix)     | `GET /cnmatrix/switch_groups`         |

Tip: `GET /devices` accepts `?type=` and `?network=` filters, and `online=false` for offline gear. Use `fields=mac,name,ip,online,type,product,location` to keep responses small when sweeping. `status` is NOT a valid `fields` value on the list endpoint (500 "Invalid fields in query parameters") — both `/devices` and `/devices/{mac}` carry the bool `online`; the string `status` lives on the `/statistics` endpoints. Verified live 2026-07-10 and 2026-09-13. Unknown `fields` names that don't 500 are silently dropped (`cbrs_status`), so check the returned keys rather than trusting the request. Two up/down *filters* coexist and disagree: `status=online|offline` and `online=true|false` are both accepted, and `online` counts match `status=online` exactly, but `status=offline` excludes pre-claimed devices that have never connected while `online=false` includes them (on `main` 2026-09-13, `type=pmp`: 2,708 vs 3,739 — the ~1,000 gap is the `product: null` / `WAITING_FOR_DEVICE` inventory described in the lessons file). Use `status=offline` for "radios that went down", `online=false` for "everything not up".

Joining `/devices` to `/devices/statistics`: ~1,000 inventory rows have no statistics row at all (the pre-claimed stock above, 12,325 vs 11,307 on `main` 2026-08), so a join has to tolerate misses rather than treat them as errors. The statistics list is also sorted **offline-first**, so a "sample the first few pages" sanity check paints a 100%-offline fleet; page it all or filter server-side before drawing conclusions. And `mode` can be `""` on ~985 rows (unclassified `type: pmp` records) — exclude those with `product: null` before counting roles.

## Telemetry and stats

| What you want                                    | Endpoint                                                  |
|--------------------------------------------------|-----------------------------------------------------------|
| Point-in-time stats for one device               | `GET /devices/{mac}/statistics`                           |
| Point-in-time stats across all devices           | `GET /devices/statistics`                                 |
| Time-series performance (requires start/stop)    | `GET /devices/{mac}/performance`                          |
| cnWave 60 GHz per-link statistics (point-in-time)| `GET /cnwave60/devices/{mac}/links/statistics`            |
| One cnWave 60 GHz link, both directions          | `GET /cnwave60/devices/{dn_mac}/links/{link_name}/statistics` |
| cnWave 60 GHz per-link time series               | `GET /cnwave60/devices/{mac}/links/{link_name}/performance` |
| Mesh of cnWave 60 GHz links (network-scoped)     | `GET /cnwave60/networks/{nid}/links/statistics`           |
| Best route (cnWave 60 GHz)                       | `GET /cnwave60/devices/{mac}/best_route`                  |
| iPerf result for a cnWave 60 GHz link            | `GET /cnwave60/devices/{mac}/links/{link_name}/iperf`     |

The split between `/statistics` and `/performance` matters: `statistics` is a snapshot the user can poll on a cron, `performance` is a range query for charts/backfill. Don't reach for `performance` when `statistics` is what was asked for. `performance` rows come back **oldest-first** and auto-downsampled to the window (5-minute samples for a few hours, hourly at 24 h) — `data[0]` is the start of the window, so "current modulation" is `data[-1]`, or better, `/statistics`. Time-format rules: `production-integration-lessons.md` §7.

The named-link form takes the **DN's** MAC plus the link name and returns two rows, one per `direction` (`"A to Z"` / `"Z to A"`), each with `rssi`, `rx_snr`, `rx_mcs`/`tx_mcs`, `rx_per`/`tx_per`, `fade_margin`, `distance`, beam indices and `link_status_time_in_sec` — it backs InfoWest's per-customer link-quality widget. The beam angle fields that come with those indices do not mean what they look like; see "Diagnosing a flapping cnWave 60 link" below before drawing an alignment conclusion from them. On `cnwave60`, `GET /devices/{mac}/statistics?fields=status,ipv6,ethports,radios` is the cheap "is this node up and on which sector" projection (`ethports[]`: `port`, `speed`, rx/tx pkts/errors/drops; `radios[]`: `id`, `mac`, `channel`, `sync_mode`, `rx_bps`/`tx_bps`).

## Wi-Fi (cnPilot Enterprise / Home)

| What you want                                   | Endpoint                                       |
|-------------------------------------------------|------------------------------------------------|
| All connected clients (any AP)                  | `GET /devices/clients`                         |
| Connected clients for one AP                    | `GET /devices/{mac}/clients`                   |
| Wired clients on a switch port                  | `GET /devices/wired_clients`                   |
| Mesh peers                                      | `GET /devices/mesh/peers`                      |
| WLAN config + ePSK management                   | `GET /wifi_enterprise/wlans`, `.../epsk`       |
| AP group config                                  | `GET /wifi_enterprise/ap_groups`               |
| Client vulnerabilities (security mode)          | `GET /devices/{mac}/clients/vulnerabilities`   |

## Alarms, events, jobs

| What you want                  | Endpoint                |
|--------------------------------|-------------------------|
| Current open alarms            | `GET /alarms`           |
| Alarm history                  | `GET /alarms/history`   |
| System events                  | `GET /events`           |
| Job list / status              | `GET /jobs`             |
| One job's per-device details   | `GET /jobs/{id}/details`|
| Trigger a job (config push, etc.) | `POST /jobs`         |

`alarms` and `events` are typically continuation-token paged; everything else uses offset/limit. Neither `GET /alarms/history` nor `GET /events` takes a `mac=` filter (400 `must NOT have additional properties`; 5.2.0, verified 2026-12-05), but every row of both carries `mac`: for "what happened to this radio", pull a `start_time`/`stop_time` window and filter on `mac` client-side, alongside the radio's `/performance` series.

## Device actions (destructive — confirm first)

These are POST endpoints; they hit the device, not just the database. Confirm with the user before running, especially for `reboot`.

| Action                                | Endpoint                            |
|---------------------------------------|-------------------------------------|
| Reboot                                | `POST /devices/{mac}/reboot`        |
| Ping from the device                  | `POST /devices/{mac}/ping`          |
| Traceroute from the device            | `POST /devices/{mac}/traceroute`    |
| Run a CLI command on the device       | `POST /devices/{mac}/cli`           |
| Pull config from the device           | `POST /devices/{mac}/pull_config`   |
| Disconnect Wi-Fi clients from an AP   | `POST /devices/{mac}/disconnect_clients` |
| Onboard a new device                  | `POST /devices`                     |
| Remove a device from cnMaestro        | `DELETE /devices/{mac}`             |

Write-success detection is by exact `message` strings (e.g. delete returns `"Success"`), not HTTP status, and onboarding an already-claimed MAC errors with `"Device is already claimed : <mac>"` (safe to treat as success). Details: `references/production-integration-lessons.md`.

Some of these have `GET` variants (e.g., `GET /devices/{mac}/cli`) that return the *result* of a previously-issued action — the POST kicks off the job, the GET polls for output. The pattern is asymmetric across endpoints; check the spec when in doubt.

## Fixed-wireless fleet review (PMP 450 / ePMP / cnWave 28 on `main`; verified live 2026-09-13, on-prem 5.2.0)

For "how is the 3 GHz / 5 GHz / 6 GHz / 28 GHz fleet doing?" run `scripts/fixed_wireless_sweep.py --instance main` (add `--sm` for SM RF distributions, `--json <file>` for detail; with `--sm` that file names every SM, i.e. customers, so keep it in a scratch directory outside any repo). It applies everything below; the hand-rolled version gets these wrong:

- **`GET /devices/statistics` is the fleet-wide RF snapshot, and its filters are not `/devices`' filters.** It accepts `mode`, `network`, `tower`, `site`, `fields`, `limit`/`offset` — and **rejects `type=`** with 400 "must NOT have additional properties" (the mirror image of `/devices`, where `mode=` is the one that 400s). So "all APs" is `mode=ap` (PMP and ePMP together, ~330 rows), `mode=bts` / `mode=cpe` for cnWave 28, `mode=sm` for every SM (~11k rows, ~16 MB; pair it with `fields`). `fields` takes dotted paths (`fields=mac,name,radio.frequency,radio.channel_width`) and works, unlike most `fields` combos on `/devices`. `limit=1` with the filter you care about is the cheap way to get a count: read `paging.total`.
- **Band is not a field — derive it from `radio.frequency` (MHz)**: 3550–3700 CBRS (`fixed_wireless_sweep.py` buckets the wider 3300–3800 as `3GHz-CBRS`), 4900–5925 5 GHz, 5925–7125 6 GHz; cnWave 28 is `type == "cnWave 5G Fixed"` regardless. InfoWest's `network` names encode `<REGION>-<BAND>` (`SGU-3GHz`, `RCH-5GHz`, `CCU-6GHz`, `SGU-28GHz`; regions SGU/HUR/WCO = Washington County, CCU = Cedar City, RCH = Richfield, OVT = Overton NV) and the two agreed on every online AP, but `default`, `LAB` and `PTP Links` hold band-mixed gear, so frequency is the truth and the network name is the label. `frequency: 0` = mid-reconfig; re-poll.
- **Family-specific keys.** `connected_sms` (AP top level) is the live SM count and reconciled exactly against SM rows' `ap_mac`; cnWave 28 uses `connected_cpe`/`registered_cpe`. PMP APs carry `radio.sync_source`/`sync_state`, `dfs_status`, `tdd_ratio`, `color_code`, `dl_frame_utilization`; ePMP APs add `gps_sync_state` (null on nearly every 4600 — don't alarm on it), `ssid`, `auth_type` (`eap-ttls`), `reboots`. Field-by-field semantics: `production-integration-lessons.md` §5.
- **`/devices/{mac}/performance` for an AP** returns 5-minute samples: `radio.{dl,ul}_frame_utilization`, `radio.{dl,ul}_throughput` (kbps), `radio.ul_pkts_loss`, `ethernet.pcb_temperature`, `sm_count`, `sm_drops`. Two hours ≈ 24 rows in one page, but longer windows downsample to hourly and **page at 100**: a 14-day pull is ~337 rows over four pages, and an unpaged call keeps the oldest ~4 days without complaint, so use `--all` for anything beyond a day or two. `dl_frame_utilization` in the high 90s across a whole window is a saturated sector, not a sampling artifact. ePMP 4600 rows lack `ul_frame_utilization`.
- **cnWave 28 BTS `/performance` has no utilization series.** Hourly rows carry only `radio.dl_throughput`/`ul_throughput` and `cpe_connected`/`cpe_registered`; `dl_frame_util`/`ul_frame_util` live on `/devices/statistics` only and are live readings, so a capacity sweep of the 28 GHz BTSs is one instantaneous sample per run and must be timed to the evening peak. CPEs carry no BTS field (and `links/statistics` 400s, `clients` is empty for them), so attribute 28 GHz CPEs to towers, not sectors. Details: `production-integration-lessons.md` §5.
- **Alarms are unacknowledged noise-heavy.** On `main`, `GET /alarms --all` was ~3,200 rows: ~90% `Status` ("Device is offline.") — one per offline device, most of them SMs offline for months (`duration` in seconds; bucket it and drop anything over ~30 days before calling something an incident). cnWave 28 raises `ETHERNET_INTERFACE_STATUS` / `SFP1_` / `SFP2_INTERFACE_STATUS` alarms for **"interface is up"** as well as down, and a fiber-fed BTS permanently alarms `critical` on its unused copper port — filter by message text, not severity. `Configuration Import` ("Failed to import configuration") accumulates on 450b SMs. The signal alarms are the rare ones: `GPS Sync` (free-run AP), `SM_RECONNECT_FAILURE` ("N% of SMs did not re-connect after channel/EIRP change" — a CBRS grant or channel move that stranded SMs), `GPS Sync Status`.
- **`GET /events` is a firehose** (~85k events/day on `main`, `paging.total` populated) dominated by PMP `USER_LOGOUT`/`USER_LOGIN` notifications; useful codes are `STA_REG_FAIL`, `STA_DROP`, `STATUS_DOWN`/`STATUS_UP`, `LINK_ST` (ePMP eth link), `CFG_IMP`. Always scope with `start_time`/`stop_time` and filter client-side; there is no CBRS-specific event code.
- **Towers are per network and the AP's `tower` is a name, not an ID.** `GET /networks/{name}/towers` (URL-encode the name — `PTP Links` has a space; `cnm.py` now does this) returns `name`, `id` (= name), `location` GeoJSON. Every AP `tower` resolved to a tower in its own network; the ones with an empty `tower` are `default`-network test/decom radios and PTP ends.
- **Firmware fields.** `software_version` (list) is the active bank; `inactive_software_version` (single-device only) is what's staged. PMP versions look like `24.2.2` or `22.1 (Build STA-1)`, ePMP like `5.12.0-RC36` (RC builds are what Cambium ships to 6 GHz early adopters, not a mistake), cnWave 28 like `4.3`. Group by `product` before judging a mix: 450b SM banks lag the APs by design.

### Diagnosing a PMP 450 sector that is shedding SMs (verified live 2026-12-05, on-prem 5.2.0)

"Some subs on this AP keep dropping and reconnecting" while the AP itself looks fine (up for days, sync 100%, no alarm). Three calls separate a sector-wide RF problem from one customer:

1. **Date the onset from the AP's `/performance`** over a week with `--all`: sum `sm_drops` per day and track the minimum `sm_count`. A step from single digits to dozens a day dates the change to the hour. Check the hours the drops land in against `radio.dl_frame_utilization`: drops at 2-5am with the sector at 20-40% are unlikely to be load.
2. **The AP's SM table is `GET /devices/statistics?mode=sm&network=<network>` with `--all`, filtered client-side on `ap_mac`** (no `ap_mac=` filter). Each row carries `distance` (unit: see `production-integration-lessons.md` §5), `status_time`, and under `radio` `dl_rssi`, `dl_snr_v`/`dl_snr_h`, `ul_snr_v`/`ul_snr_h`, `dl_rssi_imbalance`, `dl_modulation`, `sessions_dropped`. Offline rows with `status_time` in the millions of seconds are SMs long gone that still name this AP; drop them. Offline rows with a `status_time` of seconds to minutes are the ones flapping right now.
3. **Compare each flapping SM's DL SNR before and after the onset** from its own `/devices/{sm_mac}/performance` (`radio.dl_snr_v`/`dl_snr_h`, `dl_rssi`; daily means are enough), and do the same for one SM that stayed up. **RSSI unchanged while DL SNR falls about 10 dB on the affected SMs, and the steady SM's SNR is flat, points to noise at the SM end: downlink interference the AP doesn't hear.** RSSI falling with SNR points at path or alignment instead. Distance alone didn't sort the two groups in the case this came from; the farther SMs are likely to suffer first because they have the least margin.

Interference then becomes a search for what transmits on that channel. On our side: `mode=ap` from `/devices/statistics`, kept where `radio.frequency` ± half of `radio.channel_width` overlaps the sector's channel, read alongside `radio.sync_state`. A co-channel AP that is synced and runs the same `tdd_ratio` still adds downlink noise to SMs that can hear it. Outside cnMaestro: Ubiquiti gear in UISP (`uisp-api`, `devices --freq`), and the AP's `sm_dereg` syslog for the timing of each drop (`iw-network-logs`).

**Same symptom without drops** (verified 2026-12-17): DL frame utilization pins at 100% one evening, every SM stays associated, and LQI/modulation dips across the sector. Run steps 2 and 3 anyway, at 5-minute resolution around the onset (a window of a few hours). A step down in DL SNR on most SMs while `dl_rssi` holds is lost capacity, not new demand: AP DL throughput per point of `dl_frame_utilization` falls, so normal evening traffic now fills the frame. Then split AP hardware from local interference before anyone reboots:

- **Same-tower siblings**: pull the same before/after SNR for a few SMs on the other APs at that tower facing the same way. Flat there and down here means this sector's channel or this AP.
- **An SM elsewhere on the same sector**: one at a clearly different `distance` (or bearing) that held its SNR rules out the AP's radio and sync, which would hit every SM. Interference near the affected cluster would not.
- **Search across vendors, starting at the same tower.** The overlap search above sees only Cambium. Co-located Ubiquiti APs can't share Cambium GPS sync, so even a few MHz of overlap from one of them puts noise into this sector. Preseem's `access-point-scores` (preseem-api) carries `frequency` and `channel_width` for Cambium and Ubiquiti APs alike, grouped by `site_name`, in one call. LibreNMS may not poll a tower's Ubiquiti APs at all.
- **Match the suspect's load to the onset**: Preseem `metrics ap <id> --start <RFC3339> --end <RFC3339> --interval 10m --tz America/Denver` gives its byte counts. A step in its download in the same 10 minutes as the SNR step, and milder SNR dips on its other busy evenings, make it the lead. Treat that as a lead, not proof, until a channel change clears it, and prefer moving one of the two off the overlap over an AP reboot.

## cnWave 60 GHz (Terragraph) specifics

The 60 GHz mesh has its own configuration model under `/cnwave60/...`. Two scopes matter:

- **Per-device** (`/cnwave60/devices/{mac}/...`): node config, links from this node, replace-node, topology scan.
- **Per-network** (`/cnwave60/networks/{nid}/...`): controller config, optimization runs, link CRUD, site management.

For "how is my mesh doing?", network-scoped `links/statistics` is usually the right starting point — it returns the whole mesh in one call.

### Health check / outage triage on one E2E network (verified live 2026-09-13, on-prem 5.2.0)

Users name an E2E controller by its short site name ("StGeorgeEast"); the API needs the full network ID. Resolve it first with `GET /networks` on `cnwave60` — every entry is `type: "e2e"` and the `id` equals the `name`. Three InfoWest naming generations coexist: current `E2E-<region>-<Site>` (`E2E-WCO-StGeorgeEast`), legacy `SGU.<SITE>-E2E` (`SGU.TWR-E2E`), and PTP pairs `<region>-PTP-<siteA>-<siteB>`; match on the site token, not the prefix. The list also carries a `default` entry with no `type` and no controller behind it (filter on `type == "e2e"` to drop it) and can hold retired controllers whose `topology_sync_status` is `Offline` with a `last_topology_sync_time` years old — skip both in any fleet loop. Then:

| What you want | Endpoint | Notes |
|---|---|---|
| Controller health | `GET /cnwave60/networks/{nid}/controller` | Version, mgmt IPv4/IPv6, `topology_sync_status`, `last_topology_sync_time`, `system_clock`, seed prefix. A `Success` sync stamped *after* an outage started means the controller is fine and the problem is in the field. |
| Controller config | `GET /cnwave60/networks/{nid}/controller/configuration` | Check `ignitionParams.linkAutoIgnite` — a link set to `false` here is intentionally parked, not broken. Also `topologyParams.enabledChannels`, `upgradeParams.goldenImage`. |
| Every node on the network | `GET /devices?network={nid}&fields=name,mode,online,status_time` | Works with `--all`. `mode` is `DN`/`CN`; `product` gives the model (V5000/V3000 DNs, V1000/V2000/V3000 CNs). There is no POP flag — POPs usually carry InfoWest's `-POP` name suffix, but not on every network (some name the POP DN `<site>-DN1` or as a `<A>-V3K-<B>` PTP hop), so treat a zero-POP result as a naming gap rather than a headless mesh. |
| Every link + ignition state | `GET /cnwave60/networks/{nid}/links` | **Paged at 100** with `paging.total` — a large mesh has 200+ links, so use `--all`. One row per link, and `type` is `Wireless` or `Wired` (DN↔DN cable at a POP site), so the row count is not the RF link count. `status` is the string `"online"`/`"offline"` (not the device-style bool), plus `link_status_time_in_sec`, `ignition_attempts`, `a_node_*`/`z_node_*`. High `ignition_attempts` on an offline link = chronic flapper, not today's outage. |
| Per-link RF | `GET /cnwave60/networks/{nid}/links/statistics` | **Two rows per link** (one per `direction`), so expect 2× the link count. |
| Alarm timeline | `GET /alarms?network={nid}` | Names `Status` (node offline) and `WIRELESS_LINK_STATUS`; `time_raised` is ISO-8601 with offset. Bucketing by minute pinpoints outage onset. |
| Firmware inventory | `GET /cnwave60/networks/{nid}/software_images` | `recommended_version` vs `latest_image`; per-node versions come from `software_version` on `/devices`. |

`GET /cnwave60/networks/{nid}/sites` returned 400 on a network whose devices all carry `site`/`site_id` — derive the site list from the device records instead. Device `ip` on cnWave 60 is the link-local placeholder `169.254.1.1` on every node; `ipv6` is the real mesh address.

Triage recipe: bucket offline nodes by `status_time`. A cluster sharing one short value (within a few seconds) is a single event; anything `>1d` is pre-existing and should be reported separately. Find the topmost offline node in that cluster (usually a `-POP` DN) — everything downstream falls with it. On recovery, watch `status_time`: a node that comes back reporting a *long* uptime never rebooted, so cnMaestro lost visibility to it (management/backhaul path) rather than the site losing power. Downstream DNs and CNs re-ignite outward from the POP over several minutes; re-poll rather than declaring stragglers broken.

### Diagnosing a flapping cnWave 60 link (verified live 2026-09-18, on-prem 5.2.0)

"It keeps dropping" is a different question from "is it down", and a `/statistics` snapshot cannot answer it — a link polled between re-ignitions looks online. Run `scripts/cnwave60_link_flaps.py --instance cnwave60 --network <nid> --link <name> --siblings`, which does everything below; reach for the raw endpoints when you need something it doesn't print.

**Ask whether anyone is working the link before reading a flap burst as a fault.** A tech aligning a radio sends disassociation requests, and in the data that is indistinguishable from the link failing: drops every few minutes, SNR excursions to 1-4 dB that recover immediately, beam index changing between them. Reported as spontaneous degradation it turns into "it's getting worse, dispatch" when the truth is "someone is on the mast right now". The tell is that the drops are confined to a work window and the recoveries are instant; the fix is to ask. Post-work numbers only mean something after the operator confirms they are off the radio.

**`link_up` in `/performance` is the flap detector.** The counter climbs while the link holds and resets to a small value on every re-ignition, so a monotonically increasing run is a stable period and each decrease is one flap. That dates the onset to the hour, which is what makes the rest of the investigation tractable — "started Friday 04:00" is checkable against work orders and weather, "it's been bad lately" is not. `link_available` tracks it. Note `/performance` returns two rows per timestamp, one per direction, but carries **no `direction` field** (unlike `/statistics`); tell the ends apart by their order within a timestamp, which is stable. Grouping on beam index or EIRP instead shatters the series, because those are the values that move on exactly the links worth investigating.

**Compare against siblings before blaming the link.** Pull the same window for the other links on that DN sector and for the far end's own links. If the siblings are flat, the fault is that one path; if they all move together, it is the radio, the sector, or the site. Highest-value step here, and cheap — an eight-sibling comparison is eight calls.

**`ignition_attempts` on `/cnwave60/networks/{nid}/links` is the chronic-flapper flag**, and it is cumulative, so it ranks history rather than today. Four figures on an infrastructure link is pathological; healthy DN↔DN links on the same mesh sit in the tens.

**Judge signal against the mesh, not against intuition.** Absolute `rssi` barely discriminates on InfoWest's mesh: healthy links cluster near -62 whether the path is 90 m or 1,400 m, so a "weak-looking" -65 proves nothing on its own. `rx_snr` and `rx_mcs` do — healthy DN↔DN infrastructure links run SNR 11-15 at MCS 12 across that whole distance range, so a link at SNR 7-8 / MCS 9 is genuinely marginal no matter how short the hop. Establish the local baseline from `/cnwave60/networks/{nid}/links/statistics` (the whole mesh in one call) and compare like for like.

**Beam *stability* is the signal; the beam angle fields are not.** A link that holds one `rx_beam_index` for days and then starts cycling between two or three has lost its preferred path, and each re-ignition is a fresh draw from a worse set. But do not read `rx_beam_azimuth_angle` / `tx_beam_azimuth_angle` as steering error off boresight — that reading is wrong, and acting on it sends someone up a tower to turn a correctly-aimed dish. On a healthy mesh those fields carry values like -86, -95, -124 and +118 on links running MCS 12, while every V3000/V1000 dish end reports ~0.0 regardless of health: a large number means nothing by itself, and a 0.0 is not evidence the dish is aimed correctly. Nothing in the API measures physical misalignment. When the question is "which way do we turn it", the answer comes from the two nodes' `location.gps` — compute the true bearing and the altitude delta yourself — plus an on-site peak against live SNR.

**Judging whether a physical fix worked: watch transmit power, not SNR.** SNR alone is a poor verdict on a repair because the radios chase it — they raise power to hold a marginal path, so a path that improves can read the same SNR as before. The honest measure is `tx_power_index` and `eirp` on both ends together with `fade_margin`: if the ends *back off* their power and margin rises while SNR holds, the path genuinely got better. (Session-verified case: after a partial vegetation trim the ends went from index 30/31 with the far end's EIRP pinned at its 60 ceiling, to index 24/25 with EIRP 31/54, fade margin 9-12 → 13-16, at the same SNR 8-9.) The inverse is the early-warning sign — a link quietly climbing toward its power ceiling is losing path, whatever its SNR still reads.

**Foliage is the common answer, and it behaves like a weather-modulated attenuator.** When the evidence points physical — RF bad, both radios healthy on all their other links, no config or firmware event at onset, a diurnal pattern — vegetation in the Fresnel zone is the first thing to have someone eyeball. Leaves are close to opaque at 60 GHz, so a branch does not produce a steady loss: it tracks wind and moisture, which is what makes the link bounce rather than simply run slow, and what puts the worst hours in the middle of the day. That also means a *partial* trim leaves a variable attenuator in place. Don't call a partially-cleared path fixed from a short post-work uptime on a calm dry afternoon — re-check the window that was historically worst for that link, and again after the first wind or rain.

**What the API cannot tell you.** There is no per-flap event log to lean on: `GET /events` rejects a `mac=` filter on this build (400 `must NOT have additional properties`), and `GET /alarms?network={nid}` is dominated by stale `WIRELESS_LINK_STATUS` rows years old. The `/performance` counter series is the timeline. Obstructions, radome damage, water ingress and mount slip are all invisible here — when the RF is bad, both radios are healthy on every other link, and nothing changed in config or firmware, say that the remaining candidates are physical rather than inventing a cause the data doesn't contain.

### Fleet-wide controller review (all E2E networks; verified live 2026-09-13, 30 networks)

For "are all our E2E controllers healthy / consistently configured?" run `scripts/cnwave60_e2e_sweep.py --instance cnwave60` (add `--json out.json` for per-network detail). It loops `/networks` and applies everything above per controller, tolerating the endpoints that fail on placeholder or dead networks. Things a hand-rolled loop gets wrong:

- **`controller.deployment` splits the fleet in two.** `External` controllers run on a VM (`management_address` is a routable IPv4, `seed_prefix` a `/48`); `Running Onboard` controllers live on a DN itself (PTP pairs), report the placeholder `169.254.1.1` as `management_address`, and hand out a `/60`. Anything that wants to SSH to the controller or compare configs has to branch on this field.
- **`controller/configuration` returns the bare controller JSON, no `data` envelope** — top-level keys are `flags`, `ignitionParams`, `prefixAllocParams`, `scanParams`, `statsAgentParams`, `topologyParams`, `upgradeParams`, `bstarMacParams`, `remoteConfigBackupParams`. The key set differs by deployment: onboard controllers lack `upgradeParams`, `remoteConfigBackupParams`, `bstarMacParams` and the Kafka/NMS stats blocks, and run `statsAgentParams.publisherParams.defaultStatsInterval` at 30 (external: 1) with `flags.bt_tracker_ipv6_global_addressable_ifname` = `lo` (external: the VM NIC). A config-drift diff has to treat "absent" as "not applicable to this deployment", not as drift. Real drift worth flagging is `flags.enable_centralized_prefix_alloc` / `enable_deterministic_prefix_alloc` (should be one policy fleet-wide) and `topologyParams.enabledChannels`.
- **Failure strings you will see and what they mean.** `controller/configuration` → 500 `"E2E Controller is offline"` = controller unreachable from cnMaestro (dead or decommissioned network, cross-check `topology_sync_status`). `software_images` → 500 `"Internal error..."` = the network has no devices to derive an inventory from. Neither means the API is broken; record and move on.
- **`recommended_version` is a cnMaestro-wide setting**, identical on every network, and `latest_image` is what the server has uploaded — neither is "what this network runs". Per-network reality is the `software_version` mix on `/devices`; a controller can also run a newer version than `recommended_version` (its own `version` field).
- **Offline CNs with `status_time` in the millions of seconds paired with `ignition_attempts` in the hundreds are the steady state**, not incidents: abandoned installs, powered-off customers, and links parked in `linkAutoIgnite`. Filter them out before reporting an outage count, and report the parked-link list separately since those are deliberate.

### Decoding InfoWest's cnWave 60 IPv6 plan (observed on live data 2026-09-13)

The `seed_prefix`, the controller `ipv6_address` on onboard controllers, and every node `ipv6` follow one scheme, so an address alone tells you county and, for POP uplinks, the site. Second hextet everywhere is the state and county FIPS codes as two hex bytes: Utah is 49 → `31`, then Washington County 053 → `35`, Iron 021 → `15`, Sevier 041 → `29`. So `3135` = Washington County, `3115` = Iron, `3129` = Sevier.

| Prefix | Meaning | Pattern |
|---|---|---|
| `fd60:<fips>:<n>::/48` | Terragraph mesh seed prefix (60 = 60 GHz) | `<n>` numbers up per county in hex (`1`, `2`, … `13`); gaps are retired networks. Nodes get `/64`s under it: POP DN is `…:<n>::1`, further sites `…:<n>:<k>::1` or `…:<n>:8000::1`. |
| `fd60:<fips>:ffff:<n>0::/60` | PTP pair (onboard controller) | `ffff` is reserved for PTP; each pair gets a `/60`, the two radios at `…:<n>0::1` and `…:<n>1::1`. |
| `fd94:<fips>:<XXYY>:…` | InfoWest-side address of a POP or onboard controller (94 = founding year 1994) | `<XXYY>` is the site's IPv4 network `10.XX.YY.0` in hex: `2414` → `10.36.20`, `2880` → `10.40.128`, `1a00` → `10.26.0`. The fourth hextet is the VLAN serving the POP node at that site, in decimal digits (`260` = VLAN 260, InfoWest's usual site management VLAN; `262` where a different VLAN carries it). |

Two legacy outliers predate the scheme and will confuse a decoder: `SGU.MSP-E2E` uses `fd9d:411b:1001:800::/56` for its whole mesh (also the only External controller on Centralized prefix allocation), and the retired `E2E-DEV-NetOps` seeded from an `fd94` `/56` instead of `fd60`.

### Provisioning a CN (production-proven write sequence)

| Step | Endpoint |
|------|----------|
| 1. Create site | `POST /cnwave60/networks/{nid}/sites` |
| 2. Add device (mode `CN`) | `POST /cnwave60/devices` |
| 3. DHCP Option-82 overrides | `PUT /cnwave60/networks/{nid}/devices/overrides` |
| 4. Create DN↔CN link | `POST /cnwave60/networks/{nid}/links` |
| 5. Ignite the link | `PUT /cnwave60/networks/{nid}/links/{link}/ignition` |
| Move a site (customer GPS corrected) | `PUT /cnwave60/networks/{nid}/sites/{site_name}` — same body as create |
| Re-aim a CN (new heading toward its DN) | `PUT /cnwave60/devices/{mac}` — `{ "pop": false, "azimuth": <deg>, "elevation": 0 }` |

Order matters (a just-added device can't be referenced by a link immediately), link endpoints need per-sector MACs derived from the DN's base MAC, and teardown reverses the sequence with `DELETE /devices/{mac}` (generic path, no `cnwave60/` prefix) for the device. Exact payloads, the `$nodeMac$` Opt82 macro, and the sector-MAC formula: `references/production-integration-lessons.md` §4.

## cnMaestro UI deep links (hand a human a clickable page)

The web UI has stable hash-routed URLs keyed by MAC, so an API answer can carry a link straight to the device dashboard. Patterns InfoWest's admin tools have used for years (MAC uppercase, colon-separated; `%7C` is a literal `|` and either form works):

| Family | URL |
|---|---|
| PMP / ePMP SM (`main`) | `https://cnmaestro.infowest.com/#/0/home-view/sm/sm=mac%7C<MAC>/dashboard/` |
| cnWave 28 CPE (`main`) | `https://cnmaestro.infowest.com/#/0/home-view/cpe/cpe=mac%7C<MAC>/dashboard/` |
| cnWave 60 node (`cnwave60`) | `https://cnwave.infowest.com/#/0/home-view/networke2e/cnWave60=mac%7C<MAC>/dashboard/` |

The host is the instance that owns the family (see the fleet table in `SKILL.md`); the `0` segment is the managed-account index and is `0` on single-tenant installs.

## What's missing from this list

- `/msp/...` — multi-tenant managed-service-provider routes. Only relevant in MSP deployments.
- `/cnarcher/...` — Cambium's installer-app summary endpoints.
- `/users/sessions` — admin-user session listing, not device sessions.
- EasyPass / Guest-Access — captive portal flows.

If the user asks about any of those, search the spec directly.
