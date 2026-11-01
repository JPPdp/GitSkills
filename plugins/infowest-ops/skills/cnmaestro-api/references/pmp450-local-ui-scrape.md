# PMP 450 direct-to-radio access (web-UI scraping)

Like the cnWave 60 GHz local API (`cnwave60-local-api.md`), PMP 450 family radios have a per-device surface that covers data cnMaestro doesn't expose. Unlike cnWave, there is no JSON API — it's the AP's web GUI (`main.cgi`), and getting data out means HTML scraping. InfoWest has run a production scraper against the whole PMP AP fleet for years; this file distills what it learned so new tooling doesn't have to rediscover it.

**Default to cnMaestro first.** Scraping is firmware-version-fragile (element IDs and page indexes can shift across releases), per-device, and needs device admin credentials. Reach for it only for the known-gap fields below.

## Fields worth scraping (known or likely cnMaestro gaps)

| Data | Where in the UI | Notes |
|---|---|---|
| SNMP RO/RW community strings | Config SNMP pages, inputs `#SNMPComString` / `#SNMPComStringROnly` | Config secrets — never in cnMaestro telemetry, can't be fetched via SNMP itself |
| Bridge table (CPE MACs behind each SM) | `catindex=2&pageindex=5`, `div#SectionBTBL` table | The "what customer devices sit behind this SM" map — feeds DHCP customer-device tracking |
| CBRS grant/heartbeat detail | CBRS table on the sessions page (`table#cbrs_luidlisttable`) | Per-LUID `grant_state`, `eirp_requested/authorized`, heartbeat missed/failed/skipped, grant expiry |
| Per-SM session detail incl. IDLE state | Sessions page `catindex=0&pageindex=2` (`#luidlisttable_1`/`_2`) | SM MAC, LUID, state (incl. IDLE, which cnMaestro's online/offline view collapses), hardware model, uptime string, distance in feet |
| Configured GPS + height | `catindex=1&pageindex=0`, spans `#latitudeFixed`/`#longitudeFixed`/`#heightFixed` | The AP's *configured* coordinates (vs cnMaestro's `location`) |
| Device Info blob | Authenticated `/main.cgi`, every `span.var` under `div#SectionDeviceInfo` | Key set is firmware-dependent; includes `APColorCode`, `APChanFrequency` (" MHz" suffix), `ChanBandwidthOFDM_AP` |
| Per-SM link quality (modulation, EVM, BER, fragments) | Link Status page, `catindex=3&pageindex=18` | Richest per-SM RF table on the radio; no cnMaestro equivalent. See "Link Status page" below |

Before scraping any of these, check whether current cnMaestro exposes it (spec grep + one live sample) — the gap list dates from when the scraper was written and cnMaestro grows coverage over time. `color_code` for example is available via `GET /devices/{mac}/statistics` (`radio.color_code`).

## Access mechanics

- **Plain HTTP** to the AP's management IP (the production scraper forces `http://`; HTTPS on these radios is self-signed where enabled). An 8-second open timeout is the production default; a 200 with an empty body is a failure mode to check for.
- **Unauthenticated `GET /main.cgi`** already reveals the AP's MAC (`span#DeviceString`, fallback `div#page > h2`, last 17 chars) — useful for identify-before-login.
- **Pre-login cookies are required:** set `JS=true` and `JS_<APMAC-no-colons>=true` (domain = AP IP, path `/`) before posting the login form, or the login won't stick.
- **Login:** `POST /login.cgi` with form fields `login=Login`, `CanopyUsername`, `CanopyPassword`. On wrong credentials the AP returns HTTP 401. The session token comes back as a cookie named `Session_<APMAC-no-colons>`; subsequent pages take `?Session=<token>&mac_esn=<mac-no-colons>` query params.
- **Pages are addressed as `/main.cgi?catindex=<cat>&pageindex=<page>`** — cat 0 = status (page 2 = SM sessions), cat 1 = configuration (page 0 = coordinates; SNMP page index varies by firmware: 7/10/11/12/13), cat 2 = tools/stats (page 5 = bridge table), cat 3 = tools → Link Status at page 18 (verified 2026-08 across 3.6 GHz CBRS, 5.1 and 5.7 GHz Medusa APs — note Link Status lives under cat 3 even though other tools pages sit under cat 2). Probe the SNMP page indexes in order rather than hardcoding one.
- Fleet credentialing reality: admin creds vary across the fleet; the production pattern is try a candidate list (retrying the same pair up to 3 times on read timeouts before moving on), then persist whichever pair worked back to inventory.

## Link Status page (`catindex=3&pageindex=18`)

The per-SM RF quality table cnMaestro has no equivalent for — this is where to look when hunting worst offenders on a busy sector (low-modulation SMs, interference victims, re-registration churn). Verified 2026-08 on Medusa APs across 3.6 GHz CBRS, 5.1 and 5.7 GHz.

- **One row per SM**, subscriber cell in the session-table format (`<account> - <name> - [0a-00-3e-…]`, hyphenated MAC). Columns split into Downlink Statistics and Uplink Statistics groups.
- **Per direction:** power level dBm with V/H split, signal-to-noise V/H, EVM dB (1-min worst/avg/best per polarization), rate as SU-MIMO and MU-MIMO cells (e.g. `8X/4X MIMO-B`), BER (downlink), fragments modulation percentages (uplink, e.g. `Path V:16-QAM:100%` or mixed `QPSK:77% 16-QAM:22%`), plus Beacon/Maps % received (Cur/Min/Avg/Max) and Reg/ReReg counts.
- **Rate cells are color-coded by modulation tier** (legend at top of page): 2X/1X, 3X-4X/2X, 5X-6X/3X, 7X-8X/4X. The colors are the fastest visual triage; the text in the cell carries the actual rate.
- **Interpretation trap:** low modulation with healthy power level (e.g. 8X/2X at -71 dBm) reads as EVM/interference, not weak signal — check the EVM column before prescribing a signal fix. High ReReg counts corroborate an unstable link.
- Page banner warns downlink statistics update at most every 5 s under load, and measuring receive modulation of *every* fragment requires enabling Receive Quality Debug on the radio.

## Parsing gotchas

- **MAC formats vary by context:** hyphenated (`0a-00-3e-…`) in session/bridge tables, colon format elsewhere. Normalize to colon-separated early (and note cnMaestro calls use uppercase).
- **Session table layout varies by firmware:** column positions for Subscriber/LUID/Hardware/State must be discovered from the `#luidlisttable_1` header row, not hardcoded, and the subscriber cell comes in two formats (`LUID: 002 - [0a-00-3e-…]Name` vs `NAME [0a-00-3e-…]` when a separate LUID column exists). `span#LUIDMACList` text `"No Entries"` means zero SMs.
- **SM uptime** is `"N days, HH:MM:SS"` — but with under one day of uptime the `"N days, "` part is absent; parse both. **Distance** is embedded text like `"…(1234 feet)"`.
- **IDLE sessions** appear in the session table and the bridge table still lists MACs for recently-idle LUIDs — decide explicitly whether IDLE counts as "connected" for your purpose (the production convention: count them separately, skip their bridge entries).
- **Bridge-table filtering:** LUIDs above 257 are AP-internal, skip them. SM radios' own MACs appear in the table too, including a variant with the locally-administered bit set (leading `0` nibble becomes `1`) — filter both before treating entries as customer CPE MACs.
- **Device Info values can contain the UTF-8 degree sign** (`\xC2\xB0`), which needs escaping before strict JSON serialization.
- **CBRS grant expiry** renders as `MM/DD/YYYY : HH:MM:SS <TZ-abbrev>` (or `NA`). The production TZ map: CDT=−5, CST/MDT=−6, MST/PDT=−7, PST=−8; UTC epoch = `gm(fields) − offset×3600`. (The legacy Ruby scraper got this wrong by ~1 month + 14 h — any historical `expires` values it stored are suspect.)
- **Missing scrape values must mean "no update", not zero** — the legacy scraper coerced a missing `APColorCode` to `0` and overwrote good inventory data with it.
