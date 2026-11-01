# InfoWest's Icinga 2 instance

Facts about the deployment that the upstream API docs can't tell you. Sections marked
*(probe)* record what the bundled CLI observed against the live master; re-check them after
an Icinga upgrade.

## Where things are

| | |
|---|---|
| Web UI | `https://icinga.infowest.com/` → redirects to `/icingaweb2/` |
| API master | `https://icinga.master.tdc.infowest.com:5665/v1/` (plain HTTP on that host does not answer). Reachable only over the InfoWest VPN (the office LAN no longer counts); off-VPN, 5665 is filtered (TCP times out) while the host still answers ping *(probe 2026-09-25)* |
| Auth | HTTP basic with an ApiUser; no client-cert users in use by tooling |
| TLS | Icinga's internal CA — system trust store rejects it (`ICINGA_CA_BUNDLE` or `ICINGA_INSECURE=1`) |
| Config | Managed centrally (Director-style); treat `/v1/objects` create/modify/delete as off-limits |

## Object model as deployed

- ~3,500 host objects, 51 hostgroups, a dozen standing downtimes (snapshot 2026-09). Naming is free-form: site prefix plus role
  (`SGU.CRK-UAP2`, `CDC.WST-2-KNR.TNK-AF11` for a link), with device class often in the
  name (`UPS`, `PDU`, `CAM`, `GPS`); `COLO-*` hosts are customer colocation gear.
- **Host `vars` carry `site_id`** (a *string* holding the AMS `authenticate.sites.id`;
  same key NetBox stores as `Site.custom_fields.ams_id`) and `contact_groups` (list; the
  first element is the paging team, e.g. `TowerOps-STG`, `TowerOps-CDC`, `DevOps`), plus
  the check command's `ARG1..n` (ARG1 = SNMP community — redacted by the CLI).
  Customer colocation gear is identified by the **host name prefix `COLO-`**; some of those hosts
  also carry a `COLO-*` contact group, but not all — the live `COLO-*` hosts probed 2026-09-17 were
  paged to `DevOps`. Filter on the name, not the contact group, when separating colo from network.
- **Fiber Fast Homes hosts live in this InfoWest instance** (verified 2026-09-25). They are the
  four FFH PoP routers `FFH-NCS-ATL-DigitalRealty`, `FFH-NCS-DAL-Equinix`,
  `FFH-NCS-FL-JAX-SBA` and `FFH-NCS-FL-ORL-CoreSite` (zone `stgeorge`, contact group
  `FFH-IWNOC`), plus a few `ffh-*` hosts in zone `ffh`.
  - No hostgroup or var marks them. Classify by name prefix `ffh-`/`FFH-` or `zone == "ffh"`.
  - The PoP routers are in **neither** LibreNMS instance, so this is their only monitoring.
  - They carry no `site_id`.
  - InfoWest-run infrastructure named for FFH (e.g. the `SGU.XEN-FFH*` VMs behind FFH's
    LibreNMS) stays InfoWest: company follows the monitoring instance except for the hosts
    above.
  - The n8n Icinga tool (v1.10.0+) hides them from InfoWest answers and returns them under
    `company: ffh`.
- **Host `address` is often a loopback.** Core routers are checked on `10.250.10.x`
  loopbacks, while LibreNMS polls the same routers on `10.248.x` management IPs, so an
  IP join between the two systems misses them. Border routers happen to share one address.
  A router's `site_id` can also simply be wrong (one out-of-state router pointed at an
  unrelated Utah site in 2026-09), and anything that copies `site_id` across systems
  copies the error too.
- There is **no site name** anywhere in Icinga. Names, aliases and each site's host-name
  prefixes live in the cross-system **site directory** (`site_directory` on IW-VectorDB, built
  nightly by n8n `site-directory-builder` from AMS + NetBox + Icinga + LibreNMS; 366 sites, 300
  with Icinga hosts as of 2026-09). The n8n tool resolves `site_filter` through it (via the
  `Site-Resolver-Tool` sub-workflow) and no longer reads AMS MySQL; this CLI exposes `--site-id`
  only, so resolve the name first. The raw source remains the AMS `sites` table.
- **Downtime objects carry no `site_id`** (they hang off host/service, and `vars` cannot be
  joined — see finding 3). Scope downtimes to a site by **host-name prefix**: the prefix is the
  part before the first `-` (`SGU.CRK` from `SGU.CRK-UAP2`), and the match must be anchored —
  `name == prefix or name.startswith(prefix + "-")` — because a bare `startswith` lets `ABC`
  claim `ABCD-router`. `site_directory.icinga_host_prefixes` lists every prefix seen per site
  (a site can have several: `SGU.WBH`, `SGU.WSD`, `CHERRYCREEK`…).
- Check-name conventions worth translating for humans. This table mirrors the `CHECK_LABELS`
  constant in the n8n tool's `format-results.js` (v1.7.0+); the tool translates deterministically
  and leaves an unrecognized `check_*` name in backticks. Change both together.

  | check | say |
  |---|---|
  | `check_epmp_gps` | GPS sync lost |
  | `check_cn28_tddsync` | cnWave28 TDD sync lost |
  | `check_ospf_*` | routing neighbor down (+ peer name from output) |
  | `check_ifoperstatus_*` | interface down (+ circuit/link from output) |
  | `PING`, `check_ping`, `check_host_alive` | device unreachable |
  | `check_ups_*` | UPS battery / status / load |
  | `check_ict_input_voltage` | UPS / power input voltage |
  | `check_powersupply_*` | router power supply |
  | `check_env_*` | router environment sensor |
  | `check_nrpe_disk_*`, `check_nrpe_data`, `check_nrpe_root` | disk space (+ mount) |
  | `check_epmp_eth`, `check_af_eth`, `check_cambium_eth`, `check_ubnt_eth` | Ethernet link degraded |
  | `check_ubnt_ap_assoc`, `check_cambium_ap_assoc`, `check_epmp_ap_assoc`, `check_cnwave*_assoc` | subscriber / CN association low |
  | `check_af24_modulation` | backhaul modulation degraded |
  | `check_nrpe_chrony_ntp_server` | NTP sync |
  | `check_nrpe_3ware` | RAID |
  | `check_web_cert`, `check_web_resp` | TLS certificate / web response |

  The most frequent names in the 2026-09-17 problem set were `check_epmp_eth`, `check_ubnt_ap_assoc`,
  `check_cnwave28_assoc`, `check_ups_alpha` and `check_af24_modulation` — none of which the original
  six-row table covered, so the LLM was improvising or quoting raw names.

- **Backbone hosts** (verified 2026-09-25). The two St. George core sites are Tonaquint Data
  Center (TDC, ValorC3 colo, `site_id` 40) and InfoWest's Dixie Drive building (D3C, `site_id`
  38), joined by dark fiber and backing each other up:

  | Role | TDC | D3C |
  |---|---|---|
  | Border (upstream carriers) | `SGU.TDC-NCS-BORDER-1` | `SGU.D3C-NCS-BORDER-1` |
  | NCS core (regional backbones) | `SGU.TDC-CORE1`, `SGU.TDC-CORE2`, `SGU.TDC-Core100-1` | `SGU.D3C-CORE1`, `SGU.D3C-CORE2` |
  | Core switch / carrier ASR920s / RR | `SGU.TDC-6807`, `SGU.TDC-ASR1`/`ASR2`, `SGU.TDC-7301-RR` | `SGU.D3C-6807`, `SGU.D3C-ASR`/`ASR2`, `SGU.D3C-7301-RR` |

  Out-of-area PoPs use city prefixes, not `SGU.`: `LAX.LA2-NCS` (CoreSite LA2), `SLC.DLG-NCS`
  (Salt Lake City, Delong), `SJC.EQX-NCS` (San Jose), `DEN.DE1-CORE` (Denver). A search for
  `LA2*` misses the LA host; match on `display_name` or `*LA2*`. Several of these
  (`SGU.TDC-CORE2`, `LAX.LA2-*`, `SJC.EQX-NCS`) have no `vars.site_id`, so a `--site-id 40`
  query does not return them. OSPF and interface checks on the core routers are named for
  the far end (`OSPF-Gi10.2802-EXAMPLECUSTOMER_1GLUMEN`), so an alert there affects that
  circuit's site, not the data center.
- Device-class heuristics (uppercase `name + display_name`): `UPS`, `PDU`, `CAM` (but **not**
  `CAMBIUM`), `GPS` / `RASPBERRY PI` → "infrastructure support" tier; everything else is
  primary network. Report support-tier problems as counts or site context.
- cnWave 60 GHz association checks output `N of M (P%) active`; iwbot suppresses these when
  `P >= 50` and fewer than 3 nodes are offline — churn, not outage.
- Thresholds iwbot uses that match how the NOC reads the board: **fresh** < 48 h gets full
  detail; **long-standing** 48 h – 90 d gets one line; **stale** ≥ 90 d is hidden as
  decommissioned-but-not-removed.

## API quirks observed on this instance

Findings from the n8n tools (2026-03 → 2026-08) and the CLI probe on 2026-09-17 with the
`llmapi` ApiUser. The CLI handles each; they matter when you hand-write `raw` requests.

1. **`POST /v1/objects/<type>` + `X-HTTP-Method-Override: GET` works** *(probe)*. It is the
   CLI's primary path and the only way to send `filter_vars`. The n8n tool's 2026 finding that
   "POST returns 404" was a POST *without* the override — that is a modify request, and 404 is
   Icinga's "nothing to modify" (or, for a query-only user, a silent empty result).
2. **GET with the filter in the query string also works** *(probe)*, including `match()`
   and quoted strings. Prefer `%20` for spaces; on 2026-09-17 a `+`-encoded filter
   (`host.state+%3D%3D+1`) returned the same 92 rows as the `%20` form, so the earlier note
   that `+` "silently matches nothing" did not reproduce — treat `+` as unreliable rather than
   broken. `host.state == HostDown` evaluated fine on both paths *(probe)*, so the n8n team's
   old "constants don't work over GET" note was something else; numeric literals are still
   preferred because they survive any encoder.
3. **`output` is not a valid `attrs` entry** (nor is `was_started` on downtimes); Icinga
   answers HTTP 400 `Invalid field specified`. Check output lives in `last_check_result.output`
   (multi-line; first line is the summary) and `.performance_data`. The n8n tool requested
   `was_started` from 2026-03 to 2026-09 and, because it swallowed the 400, reported "no active
   downtimes" for six months — an empty result after a query is not proof of nothing (see 7).
   **`vars` cannot be sub-selected either**: `attrs=vars.site_id` and `joins=host.vars.site_id`
   both 400 *(probe 2026-09-17)*. Anything that needs `site_id` or `contact_groups` receives the
   whole `vars` dictionary, SNMP community included — redact before storing or displaying.
4. **`host.vars.site_id` is a string** (`"11"`, not `11`) *(probe)*. Compare it with a string
   filter_var or wrap in `string()`; an integer comparison silently matches nothing — verified
   2026-09-17: `filter_vars {"site":"11"}` → 14 hosts, `{"site":11}` → 0 with HTTP 200,
   `string(site)` with `11` → 14.
5. **Host `vars` also carry `ARG1..ARGn`** — the check command's arguments, and `ARG1` is the
   SNMP community *(probe)*. Some plugins echo the community in their output too
   (`(community: "…")`). The CLI redacts both unless `--show-secrets`; anything built on
   `raw --json` must do the same before the output leaves the operator's terminal.
6. `Accept: application/json` is required on every request or Icinga answers 400.
7. A filter that matches nothing returns **HTTP 404 `No objects found.`**, not an empty
   `results` array. Icinga sends the **same 404 when the ApiUser lacks the permission for an
   action**, and `/v1/status` and `/v1/types` return `{"results": []}` with HTTP 200 for a user
   without `status/query` / `types` *(probe)*. Empty is not proof of nothing — check
   permissions first.
8. No API rate limit is configured or documented. Querying all services with joins is a
   multi-MB response — always filter or restrict `attrs`. A full `problems` run (two queries)
   takes ~2 s.
9. Timestamps are UTC epoch floats (`last_state_change: 1758000000.123`); the CLI renders
   them in local time.

## ApiUsers on the master *(probe 2026-09-17)*

| user | permissions | used by |
|---|---|---|
| `llmapi` | `objects/query/*` | this CLI and the n8n Icinga tools — **query-only**: no `status/query`, no `types`, no `actions/*` |
| `icingaweb2` | `*` | Icinga Web 2 |
| `icingaweb2_dependencies`, one personal user | `status/query`, `objects/query/*` | dependency module / an engineer |
| `icingabeat` | `events/*`, `status/query` | Elastic icingabeat |
| `root` | `*` | local admin |

The CLI's action subcommands therefore fail with a permission 404 until `llmapi` (or a new
`llmapi-actions` user) is granted the `actions/*` entries listed in `.env.sample`. Adding
`status/query` and `types` lets `status` and `types` return data.

## Related tooling

- **n8n `Icinga-Monitoring-Tool`** (workflow `fDToF8ov22M2k9pA`, `workflows-common/icinga-monitoring-tool/` in the `devops/n8n` repo),
  v1.10.0, deployed 2026-09-25 (v1.8.0 2026-09-19, v1.7.0 2026-09-17): read-only; `all_problems` (default) runs the hosts DOWN and the
  services non-OK queries together and renders hosts first, `services_critical` is CRITICAL
  only, `downtimes` lists current downtime objects, `summary` gives counts. It returns an
  envelope with `error` ∈ `""` / `monitoring_unavailable` (any non-200, malformed or missing
  response — never an all-clear) / `site_unknown` (with site-name suggestions) /
  `site_ambiguous` (candidates — a bare alias suffix like `TWR` is shared by several sites) /
  `resolver_unavailable` (the site directory could not be read — also never an all-clear),
  per-kind `counts`, and pre-translated labels. v1.8.0 dropped the AMS MySQL read: `site_filter`
  accepts a site name, dotted alias or bare suffix and is resolved through `Site-Resolver-Tool`
  (`VGDqiyXMB5QukTKf`) against `site_directory`; `downtimes` are scoped by the resolved site's
  host-name prefixes. Attached to iwbot's NetworkStatus sub-agent (prompt v5.3.0), which also
  carries a `Site Lookup` tool on the same resolver for "which site is X" questions. Its `code/format-results.js` is the reference implementation of the tiering /
  staleness / COLO / cnWave rules above, and this CLI's `problems` view (hosts + services,
  same exclusions) should agree with it.
- **n8n `Icinga-Info-Tool`** (`PjprePN4ce9Os8lt`): **retired 2026-09-17** (deactivated and
  archived). Anything that still references it should use the monitoring tool's `hosts_down`.
- **Design notes**: `docs/ICINGA2-API-RESEARCH.md` in the `devops/n8n` repo — push-vs-poll analysis,
  suggested query-only / action-only ApiUser split, ChatOps query patterns.
- **NetBox** has an `svc-icinga` API token: Icinga checks NetBox's `/api/status/`.
- **ClickUp**: Icinga work is tracked in the DevOps space (list id in the iw-clickup
  skill's devops-space reference).

## Not in use here

- `/v1/events` streaming: nothing consumes it. It long-polls, drops events across
  reconnects, and `CheckResult` is extremely noisy; alerting goes out via
  NotificationCommands instead.
- `/v1/config/packages` and object CRUD: config is managed outside the API.
