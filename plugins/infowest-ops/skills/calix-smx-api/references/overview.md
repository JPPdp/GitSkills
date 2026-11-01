# SMx NBI overview — auth, transport, conventions

## What SMx is

Calix SMx is the element/service management platform for Calix AXOS gear (E7-2, E9-2 OLTs and
their ONTs). It sits on an OpenDaylight controller core, speaks NETCONF southbound to the
devices, and exposes a REST/JSON northbound API (NBI) for OSS/BSS integration. InfoWest uses it
for all fiber (GPON/XGS-PON) subscriber, ONT, and service provisioning.

## Transport and base URL

- Base URL: `https://<smx-host>:18443/rest/v1/` — port 18443 is the SMx default.
- The URL version segment is `v1` across all SMx releases; the *product* version (22.x → 26.x)
  is what changes behavior. There is no `/v2/`.
- TLS: SMx ships a **self-signed certificate** (`CN=localhost.localdomain`). InfoWest's `main`
  has since been given a CA-issued `*.infowest.com` certificate, so verification passes there;
  FFH's still has the default (checked 2026-11-05; on 2026-11-11 it was `CN=localhost.localdomain`,
  expiring 2035-11-30, SHA-256 fingerprint
  `C0:48:6F:53:87:34:5A:9A:01:79:9C:34:86:E0:7C:31:F7:09:33:B4:29:F1:CE:D3:E6:52:22:14:8F:29:26:6F`).
  The bundled CLI verifies by default and takes `--insecure` for FFH; an integration should pin
  that fingerprint instead (it fails closed if the certificate ever changes). iw-ams predates
  the real cert and still disables verification.
- Responses are JSON. List endpoints return a **bare JSON array** (no `data`/`paging` envelope).

## Authentication

- **HTTP Basic auth** with a normal SMx user account. No OAuth, no token endpoint.
  (Don't confuse SMx with Calix Cloud — the cloud platform has a separate OAuth-based API.)
- Best practice: a dedicated integration user per consuming system, for audit-log clarity.
- **IP accept-list**: SMx has a System Accept/Block List (SMx UI → System tab). The calling
  host's IP must be allowed or calls fail regardless of credentials — this is the most common
  "my creds are right but I get errors" cause for a new integration host.

## The spec

`references/openapi.json` is the Swagger 2.0 document served by InfoWest's production SMx
itself (`/rest/v1/activate/api.json`, the JSON behind the on-box Swagger UI at
`/rest/v1/smx/doc`). 1,103 paths / 1,808 operations / 455 definitions. Because it is generated
by the running server, it exactly matches the deployed SMx version — re-pull after an SMx
upgrade (see SKILL.md).

Top-level tags and operation counts. 25 operations carry two tags; each is counted once, under
its first tag, as in `path-index.md`:

| Tag | Ops | What lives here |
|---|---|---|
| EMS Profile | 749 | Global (device-independent) profiles: policy maps, class maps, bandwidth, DHCP, SIP, ONT profiles… |
| Config Device | 640 | Per-device config: `config/device/{device-name}/...` — ONTs, ports, VLANs, interfaces, profiles |
| Config Profile | 128 | Per-device profile reads: `config/profile/...` |
| EMS | 82 | Device/EMS-level operations: device inventory, discovery, org management |
| Performance Monitoring | 51 | `performance/device/...` — live status, counters, PON stats |
| Config | 42 | Misc config endpoints not scoped to one device |
| EMS Service | 42 | `ems/service...` — the subscriber service (activation) layer |
| Config Template | 41 | Config templates |
| Fault | 16 | `fault/alarm...` — alarms, alarm counts, alarm log |
| EMS Subscriber | 9 | `ems/subscriber...` — subscriber records |
| EMS Region | 7 | Region grouping |
| Port | 1 | `config/template/sync/port-template/...` (the spec's tag is `Port ` with a trailing space) |

## Query conventions

Standard query parameters on list/search endpoints:

- `offset` / `limit` — pagination. Default page sizes vary; InfoWest code uses `limit=100`.
  Page until a short page returns (there is no `total` field).
- `filter` — `field=value` expressions, e.g. `filter=object.serialNumber=ABCD1234` on
  `/ont/searchall`, or `filter=ont-id=123` on `/fault/alarm`. URL-encode `=` inside the value
  when needed (`filter=deviceName%3DOLTNAME` appears in production code).
- `sort`, `fields` — sorting and field selection on some search endpoints.
- Exception: don't page unfiltered `/ont/searchall` (unstable order, overlapping pages, and
  `sort` returns a 500; seen on FFH and `main`); sweep it per OLT. See the cheat sheet's ONT search section.
- Many action endpoints take their arguments as **query params on PUT/DELETE**, not a JSON
  body — e.g. `PUT config/device/{olt}/ont/reset?ont-id=123&forced=true`,
  `DELETE config/device/{olt}/ont?ont-id=123&force-delete=true`. Check the spec per endpoint;
  don't assume body-only.

## Error behavior

- Success is a 2xx with a JSON body (sometimes an empty object).
- Errors return non-2xx with a JSON error body. InfoWest's PHP client treats
  cURL failure / non-JSON / non-2xx uniformly as failure; when writing new code, surface the
  response body — SMx error messages are usually specific enough to act on.

## Rate limiting

SMx **R24.3 introduced NBI rate limiting** (vendor-set; exact thresholds are in gated Calix
docs — ask Calix TAC for the numbers for the running version). Watch your own call volume in
the SMx UI: System → System Details → Health → Resource Metrics → "Req Entered" (15-minute
granularity). Batch-heavy jobs (audits, mass reads) should throttle and back off on 429s.

## Other northbound surfaces

- **WebSockets** — Calix lists WebSockets alongside REST for northbound event/alarm push.
  Not used at InfoWest yet; verify details in the gated Calix docs before designing around it.
- No customer-facing Kafka stream is documented for SMx.
- SMx itself manages the OLTs over southbound NETCONF. Tools can also read an E7 directly
  (read-only CLI/SSH, NETCONF or SNMP with a dedicated account), bypassing SMx: see
  calix-axos-olt. Provisioning stays in SMx, which may overwrite local OLT config.
