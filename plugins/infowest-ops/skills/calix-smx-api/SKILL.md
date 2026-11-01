---
name: calix-smx-api
description: >-
  Work with the Calix SMx northbound REST API for InfoWest and, separately, Fiber Fast Homes (FFH): AXOS OLTs and GPON/XGS-PON ONTs. Use whenever the
  user mentions SMx, Calix, AXOS, OLTs, ONTs, FSAN serials, or PON provisioning, or asks
  fiber-fleet questions without naming SMx — "is this ONT online?", "this ONT's light
  right now?", "swap/RMA this ONT", "MAC behind this ONT port?". Covers ONT status and
  current light, reboot/swap, alarms, service profiles, OLT VLANs; bundles the live spec and a CLI
  (smx.py). NOT for light history/graphs/sweeps (librenms-api), direct OLT CLI/NETCONF/SNMP
  (calix-axos-olt), Cambium wireless (cnmaestro-api), Calix Cloud (calix-cloud-api), or map/GIS
  (vetro-api).
---

# Calix SMx Northbound API

SMx manages the fiber plant (InfoWest's, and Fiber Fast Homes' on its own server): AXOS OLTs
(E7-2/E9-2), the ONTs hanging off them, and the subscriber services provisioned onto ONT ports. Its REST NBI lives at
`https://<smx-host>:18443/rest/v1/` with HTTP Basic auth (an SMx user account).

Two workflows: **looking things up in the spec** (writing client code, "does SMx expose X?")
and **running live queries** ("is this ONT online?", "what's on this port?").

All paths below are relative to this skill's directory unless they look like API routes.

## What's bundled

- **`references/openapi.json`** — Swagger 2.0 spec pulled from InfoWest's production SMx
  (`/rest/v1/activate/api.json`). 1,103 paths, 1,808 operations, 455 definitions. Authoritative
  for the deployed version.
- **`references/path-index.md`** — every operation on one greppable line, grouped by tag.
  Search here first; open openapi.json only for the operation you found.
- **`references/endpoints-cheatsheet.md`** — the ~40 production-proven endpoints (subscriber,
  ONT lifecycle, search, ports/status, alarms, services, VLAN/TSP) with real request bodies.
- **`references/overview.md`** — auth, IP accept-list, conventions (offset/limit/filter),
  tag taxonomy, rate limiting (R24.3+), error behavior.
- **`references/production-integration-lessons.md`** — behavior verified by iw-ams in
  production: the virtualOLT pseudo-device, FSAN CXNK stripping, force-delete cascades,
  service naming/policy-map pairs, deletion ordering, spec gaps. **Read it before any write
  or before interpreting status fields.**
- **`scripts/smx.py`** — stdlib-only multi-instance CLI. The IW, FFH and dev instances and
  their URLs are built in; credentials from `SMX_<SLUG>_USER` / `SMX_<SLUG>_PASS`, and
  `SMX_<SLUG>_URL` overrides a URL or adds an instance.
- **`.env.sample`** — credential vars for the built-in instances.

## SMx instances

| Slug   | Host                          | Env  | Notes |
|--------|-------------------------------|------|-------|
| `main` | `smx.infowest.com:18443`      | prod | InfoWest: all live IW OLTs/ONTs/customer services |
| `ffh`  | `172.20.20.6:18443`           | prod | Fiber Fast Homes: FFH's own SMx (private IP, reach it from the FFH/IW network or VPN; see "Reaching `ffh`" below). No FFH dev instance |
| `dev`  | `smx.infowest.dev:18443`      | dev  | Staging; AMS routes flagged test accounts here. Not reachable from every network segment — timeouts usually mean network path, not an outage |

**IW and FFH are separate SMx servers.** Each has its own user accounts (a person who works in
both has two logins: `SMX_MAIN_*` and `SMX_FFH_*`), its own OLTs, ONTs and subscribers, and its own
IDs. An ONT ID, OLT name or subscriber account from one is meaningless on the other. Pick the
instance by company: run `smx.py instances` (shows which have credentials, never the values).
Most staff have only one company's login, so use that one without asking. Ask which company only
when both `main` and `ffh` have credentials and neither the question nor the conversation says
which (FFH Sonar's "Calix SMx subscriber ID" field and its "Calix ONT Upgrade" jobs point at
`ffh`). Say which instance every answer came from. FFH's UBNT OLTs (UISP) aren't in SMx at all.
FFH Sonar isn't fully synced with FFH SMx yet (as of 2026-10-28): that Sonar field can be blank or
stale, so find FFH ONTs by FSAN serial or ONT ID, and treat a Sonar-to-SMx miss as "not linked
yet", not "no ONT".

The existing production integration is `iw-ams` (`library/smx.inc` — flat PHP client;
`library/service_fiber_smx.inc` — provisioning orchestration). Reporting tools read SMx-derived
data from the AMS MySQL DB (`service_fiber_smx*` tables), not the API — if the user wants
fleet-wide IW reporting, check whether the AMS DB already has the answer before hammering the NBI.
AMS holds InfoWest data only; for FFH, the NBI is the source.

## Choosing a workflow

Question about the API itself (endpoints, fields, request shapes) → spec lookup.
Question about the live network ("is ONT 123 online?") → live query.
Writing integration code → look up the endpoint, then run one live call to capture a real
sample payload before locking schemas; the spec describes shapes loosely and at least one
production endpoint isn't in it at all.

## Workflow 1: Spec lookup

1. Start with **`references/endpoints-cheatsheet.md`** — if the task is subscriber/ONT/service
   CRUD, status, alarms, or VLANs, the exact call with a working body is already there.
2. Otherwise grep **`references/path-index.md`** for a keyword (`pon`, `dhcp`, `ont-profile`,
   `alarm`, …). Each line is `METHOD /path — summary` grouped under its tag.
3. Open **`references/openapi.json`** and search for the chosen path to read parameters and
   schema `$ref`s (`definitions.*`). It's Swagger 2.0, one big file — search by path string.
4. If the spec has nothing but the SMx GUI can clearly do the thing, the GUI's own XHR calls
   use the same NBI (`config/device/{olt}/gui/...` variants exist) — and see the bridge-table
   precedent in the lessons file. The spec is generated, not exhaustive.

## Workflow 2: Live query

```bash
# List configured instances and check credentials status
python3 scripts/smx.py instances

# Find an ONT by serial (strip the CXNK prefix and leading zeros!)
python3 scripts/smx.py get /ont/searchall --instance main --params filter=object.serialNumber=A1B2C3

# Is it online? (oper-status: "present" = yes)
python3 scripts/smx.py get /performance/device/OLT-NAME/ont/123/status --instance main

# Alarms for an ONT
python3 scripts/smx.py get /fault/alarm --instance main --params filter=ont-id=123

# All services on an ONT — remember to also check virtualOLT (see lessons file)
python3 scripts/smx.py get /ems/service --instance main --params device-name=OLT-NAME ont-id=123 --all

# MACs behind a port (live poll)
python3 scripts/smx.py get /performance/device/OLT-NAME/bridge-table --instance main \
  --params interface=123/g1 refresh=true

# Reboot an ONT (customer-impacting — confirm first)
python3 scripts/smx.py put /config/device/OLT-NAME/ont/reset --instance main --params ont-id=123 forced=true
```

Run `smx.py instances` first in a session; it flags `credentials MISSING` per instance. If
creds are missing, tell the user which vars to set (`SMX_MAIN_USER` / `SMX_MAIN_PASS`, or
`SMX_FFH_USER` / `SMX_FFH_PASS` for FFH) in
`~/.config/infowest/.env` (auto-loaded by the CLI; exported vars win) — don't ask for the
secret in chat. A `401` with body `Authentication failed` means the username or password was
rejected (or the account is locked); a `401` with `SEC.1000 ... does not have permission` means
the login worked but the SMx role lacks that operation. SMx uses a plain SMx user account over
Basic auth; a dedicated integration user is the norm. If auth is right but calls fail, the caller's IP is
probably missing from SMx's System Accept/Block List (SMx UI → System tab).

TLS differs by instance (checked 2026-11-05). `main` (`smx.infowest.com`) has a CA-issued
`*.infowest.com` certificate, so normal verification passes — never use `--insecure` there.
`ffh` still has Calix's default self-signed cert, issued to `localhost.localdomain`, so
verification can't pass by IP; `--insecure` is needed for FFH until it gets a DNS name and a
real certificate (an open ask with network ops); integrations should pin its fingerprint
instead (`references/overview.md`). `dev` (`smx.infowest.dev`) hasn't been checked;
try without `--insecure` first.

Reaching `ffh`: not only over the FFH VPN. docker.infowest.net reaches `172.20.20.6` over its
default route (so InfoWest's network carries it), and the iw-mcp Gateway's `iw-mcp-ro` user read
ONTs from there on 2026-11-11 (source `208.65.2.23` is on FFH SMx's accept-list). Other InfoWest
hosts weren't tested; if one connects but correct credentials still fail, its address probably
isn't on the accept-list.

The CLI is for ad-hoc queries and simple writes. For production integrations, generate proper
client code from the spec, keep the 60 s timeout habit (device-touching calls can be slow),
and log response bodies on failure.

## Gotchas worth surfacing proactively

- **Read `references/production-integration-lessons.md` before any write.** Highlights:
  services can live under the `virtualOLT` pseudo-device *and* the real OLT — query both;
  subscriber force-delete cascades to services; ONT search wants the FSAN without `CXNK` or leading zeros,
  uppercase, and whole (exact match only: no partial or prefix hits);
  subscriber names cap at 63 chars and reject en-dashes.
- **Writes hit live customer gear.** ONT reset, service delete, subscriber force-delete are
  customer-impacting on `main` and `ffh`. Confirm instance + target before POST/PUT/DELETE; prefer `dev`
  for experiments.
- **List endpoints return bare JSON arrays** — no envelope, no total. Page with
  `offset`/`limit` until a short page returns (`--all` does this). **Except unfiltered
  `ont/searchall`:** its order isn't stable, so pages overlap and about 43-50% of the fleet goes
  missing, and `sort` returns a 500 (FFH and `main` both, 2026-11-11). To sweep ONTs, list OLTs with
  `config/device --all`, then run `searchall` once per OLT with
  `--params filter=object.deviceDisplayName=<olt> --all --page-size 2000`, so each OLT fits one
  page. `--all` warns on stderr when rows repeat, but still prints every row and exits 0, so a
  script reading `-o` output has to watch stderr.
- **Action endpoints often take query params on PUT/DELETE**, not a body (ont reset, replace,
  delete). Check the cheat sheet/spec rather than assuming JSON bodies.
- **Rate limiting exists since SMx R24.3.** Throttle bulk jobs; watch System → Health →
  "Req Entered" in the SMx UI. Sonar and other integrations share the same budget.
- **`refresh=true` forces a live device poll** on performance endpoints — current but slow.
  Default cache is fine for sweeps.
- **Through SMx, live light for one ONT comes from its status call**,
  `performance/device/{olt}/ont/{ont-id}/status`: `opt-signal-level` (RX at the ONT),
  `ne-opt-signal-level` (RX at the OLT from that ONT), `tx-opt-level` (ONT TX) and
  `range-length` (fiber distance). Slow (~14 s seen on `main`), so read it one ONT at a time —
  never call PON status (`ponstatus/.../status`) for light; it pulls every ONT on the port.
  LibreNMS already polls the same RX/TX values (minutes old, fast for a whole OLT:
  `librenms.py onts <olt>`, `--rx-below`), so use librenms-api for light across a PON, OLT or
  fleet, and InfluxDB (`calix_ont_light`, scorecard DB) or LibreNMS sensors for history.
  Same fields on `ffh` (verified 2026-10-28). With a read-only OLT login, calix-axos-olt reads
  the same fields straight off the E7 (`show ont <id> detail` or a NETCONF detail filter,
  0.13-0.15 s in the sandbox) and a whole PON live with `show ont-summary pon <p>`.
- **SMx ≠ Calix Cloud.** Compass/Calix Cloud links (`compass.calix.com`) and its OAuth API are
  a separate product: use `calix-cloud-api` for the router, Wi-Fi and QoE side. A GigaSpire
  with a built-in ONT (`GS2128XG`, `GS5229XG`) is in both under one serial: SMx's
  `12D4F6` is Calix Cloud's `CXNK0012D4F6`. This API can't go from an account to its ONT
  (ONT `subscriber-id` is blank; `ems/service` needs `device-name`), so for a separate ONT
  get it from AMS or Sonar first (calix-cloud-api's "Fiber no internet" section). Official SMx docs live
  behind My Calix / Calix Community logins; the bundled spec came from the live server and
  beats them for accuracy anyway.

## Updating the bundled spec

After an SMx upgrade, re-pull the spec from the server and regenerate the index:

```bash
# creds: an SMx user; the doc endpoint is slow — allow ~3 min
curl -sk -u "$SMX_MAIN_USER:$SMX_MAIN_PASS" -m 180 \
  https://smx.infowest.com:18443/rest/v1/activate/api.json -o references/openapi.json
```

Then rebuild `references/path-index.md` (group operations by tag, one line each — see its
header) and sanity-check the path count against the previous version. The Swagger UI itself is
at `https://smx.infowest.com:18443/rest/v1/smx/doc` for eyeballing.
