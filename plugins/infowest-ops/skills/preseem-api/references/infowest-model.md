# How InfoWest populates Preseem (interpreting what you read)

The Preseem API is generic; everything in it at InfoWest was put there by two cron sync scripts
(repos on git.infowest.dev):

- **preseemsync-towers** — sites, APs, OLTs from the AMS MySQL database. Additive-only: it never
  updates or deletes.
- **preseemsync-customers** — packages (mirrored from Sonar), accounts and services (from AMS +
  RADIUS). Upserts every run; a companion cleanup script prunes accounts/services gone from AMS.

Knowing these conventions lets you decode any object ID, explain missing joins, and judge how
fresh the data is.

## ID conventions

| ID pattern | Preseem object | Source | Notes |
|---|---|---|---|
| `site-{id}` | site | AMS `sites` | |
| `cambium-{id}` | access point | AMS `service_canopy_aps` | Cambium PMP/Canopy AP; name "Cambium {name}" |
| `ubiquiti-{id}` | access point | AMS `service_ubnt_aps` | name "Ubiquiti {name}" |
| `cn28-{id}` | access point | AMS `service_cnwave28_aps` | 28 GHz cnWave AP |
| `cn60-{dnId}-{1\|2}` | access point | AMS `service_cnwave_dns` | one 60 GHz cnWave DN = **two** Preseem APs (Sector 1 & 2), same IP |
| `axos-{id}` | **OLT** (native object — appears in `olts`, not `access-points`) | AMS `service_fiber_smx_olt` | Calix AXOS E7 |
| `gofiber-{id}` | access point | AMS `service_fiber_gofiber_devices` | GoFiber Cisco aggregation devices are modeled as APs, not OLTs; site hardcoded "GoFiber" |
| `bng-{n}` | shaping parent for PPPoE/dedicated | AMS `preseem_bucket_id` (default 1) | not created by the towers sync; exists only as a `parent_device_id` target |
| `package-{sonarId}` | package | Sonar DATA services | name + up/down speed (Kbps) mirrored; deleted when the Sonar service goes away |
| bare number (e.g. `10000000`) | account | AMS `accountID` | name from the AMS contact; house account `1` is excluded from sync |
| username string | service | AMS/RADIUS `userID` | **service IDs are RADIUS usernames — PII** |

## Service attachments and parents

Each service carries one attachment: `{cpe_mac, network_prefixes[]}`.

- **`cpe_mac` present:** ubnt SU, canopy SM, cn60 CN, cn28 SM, and AXOS fiber (ONT MAC).
- **`cpe_mac` absent (structural, not a data gap):** PPPoE, dedicated, and GoFiber services.
  These can *never* match in the `cpe-radio-scores --with-account` MAC join — that's the main
  reason join coverage sits around ~68%, and it won't improve by retrying.
- **`parent_device_id`:** fixed wireless (ubnt/canopy) services have *null* parent — Preseem
  learns SM→AP topology itself by SNMP-polling the APs. cnWave services point at
  `cn60-{dn}-{sector}` / `cn28-{ap}`; fiber points at `axos-{olt}` or `gofiber-{dev}`; PPPoE and
  dedicated point at `bng-{bucket}`.
- **`network_prefixes`:** for dynamic services, captured from the *live RADIUS session*
  (RADONLINE: v4 /32, v6 prefix, delegated v6) at sync time; `static_configured`
  dedicated/fiber services come from AMS `*_nets` tables; plus Framed-Route entries parsed from
  RADIUS reply attributes (10.x routes excluded).

## Freshness and trust caveats

- **Stale infrastructure:** the towers sync never updates or deletes, so gear renamed or
  decommissioned in AMS lingers in Preseem forever. A chronically **Offline** AP may be retired
  hardware, not an outage — cross-check AMS state before escalating.
- **Stale service IPs:** prefixes reflect the RADIUS session as of the last cron run. A
  subscriber who re-authenticated with a new IP is misattributed until the next sync, so
  per-account byte metrics can have gaps or bleed between accounts around IP changes.
- **Speeds are Kbps** everywhere. When a service has no Sonar package, the sync falls back to
  AMS `peak_bits/1000`, then to parsing `NNN{K|M|G}_MIR` / `_CIR` service-level labels — so
  odd-looking speeds usually trace to a label parse.
- **Packages only cover Sonar DATA services.** Legacy services carry inline `up_speed`/
  `down_speed` and a null package — a service without a package is normal, not broken.
