# Production integration lessons — InfoWest AMS ↔ SMx

Behavior learned from InfoWest's live integration (`iw-ams/library/smx.inc` +
`library/service_fiber_smx.inc`, in production since ~2020). Read this before writing anything
that provisions, deletes, or interprets SMx data.

## The virtualOLT pseudo-device

ONTs pre-provisioned before install are created against a pseudo-device named **`virtualOLT`**.
Once the physical ONT ranges on a real OLT, **SMx rewrites its services' `device-name` to the
real OLT** — but stale service rows can exist under either name. Production code that needs
"all services on this ONT" queries **both** `virtualOLT` and the real OLT and merges:

```
GET ems/service?device-name=virtualOLT&ont-id={id}&offset=0&limit=100
GET ems/service?device-name={realOlt}&ont-id={id}&offset=0&limit=100
```

Deleting a service only from the OLT you *think* owns it is the classic way to leave orphans.
When purging, filter the merged list by `serviceType` and `service-name`, then delete each hit
against the `device-name` **the service row itself reports**, not the one you assumed.

## FSAN serial handling

- ONT FSANs are printed on the unit as `CXNK00A1B2C3`. SMx's `ont/searchall` stores/matches the
  **suffix without the `CXNK` prefix and without leading zeros** — strip both
  (`s/^CXNK0*//`) and uppercase before searching: `CXNK00A1B2C3` is stored as `A1B2C3`, and
  searching `00A1B2C3` matches nothing (verified 2026-11-05 on GigaSpire ONTs). The same box
  is `CXNK00A1B2C3` in Calix Cloud. FFH's SMx stores serials the same way: every distinct ONT in a
  full paged `searchall` pull (about 2,000 of FFH's 4,096; unfiltered pages overlap, so the
  rest weren't seen, 2026-11-11) had a 7-hex-character `object.serial-number` with no `CXNK`
  and no leading zero, and `object.vendor-id` was `CXNK` on every one, so the vendor code is
  kept apart from the serial. An earlier 1,000-ONT sample agreed, and its padded search missed (2026-11-05).
- The `object.serialNumber=` filter is **exact and case-sensitive**: on `main`, a stored
  serial (say `A1B2C3`) found its ONT while `a1b2c3`, `0A1B2C3`, `A1B2C`, `1B2C3` and short
  values (`0`, `A`, `123`) found nothing (2026-11-05). A partial serial never returns a near match, so uppercase and send
  the whole stripped value.
- When *creating* an ONT (`POST config/device/{olt}/ont`), the full uppercase FSAN is used as
  `serial-number`.

## Subscriber quirks

- `name` max length is **63 characters** — truncate before sending.
- SMx rejects some Unicode punctuation; production replaces en-dash `–` with `-`. Sanitize
  names coming from billing.
- `customId` is the join key to billing (InfoWest: AMS accountID). `orgId` is a fixed
  organization bucket (InfoWest uses `"Calix"` for everything).
- **Changing the account ID on an ONT** can't be done in place: force-delete the subscriber
  (`DELETE ...?force-delete=true` — this cascades and removes its services), then re-create the
  subscriber and re-provision services. Plan for the service gap.

## Service-layer rules

- `admin-status` is `ACTIVE`/`INACTIVE` (uppercase strings).
- Policy map and service name travel together as a pair; InfoWest's pairs:
  `PolicyMap-Untagged`→`DATA-Untagged`, `PolicyMap-Tagged`→`DATA-Tagged` (router/NNI mode),
  VoIP rides `DATA-VoIP`. Custom shapers go in `policy-map-override` (see cheat sheet).
- `cvlan-subscriberid` is a uniqueness key: InfoWest suffixes the user ID by role —
  `_VoIP`, `_DATA_{port}`, `_STB_{port}`, `_ARRIS_{port}` — so one subscriber can hold several
  services without collisions.
- Router mode (customer-managed router / tagged) forces port `g1` and the Tagged pair, with
  the port's `service-role` set to `nni`.
- Per-subscriber egress shaping: `egress.shaper.maximum` is in **Mbps** (production computes
  `serviceMir/1000` from a Kbps MIR).

## Deletion ordering

Teardown that works in production: delete services → unlink/delete ONT → force-delete
subscriber. Force-delete on the subscriber cascades to services, so a fast path is
force-delete subscriber + delete ONT, but explicit service deletion first gives cleaner audit
logs and fewer surprises with the virtualOLT split above.

## Endpoints the spec doesn't tell you about

- The live bridge-table read used in production is
  `GET performance/device/{olt}/bridge-table?interface={ont-id}/{port}&vlan-id={v}&refresh=true`
  — it is **absent from the Swagger spec**, which only documents the older
  `config/device/{olt}/bridgeTable`. The spec is generated but not exhaustive; when the spec
  search comes up empty for something the SMx GUI can clearly do, sniff the GUI's own XHR calls
  (the GUI eats the same NBI, note the `config/device/{olt}/gui/...` path family).
- `refresh=true` on performance endpoints forces a live poll of the device instead of cache —
  slower but current. Use it for bridge tables and SIP status; skip it for bulk sweeps.

## API account permissions (RBAC)

SMx enforces per-endpoint RBAC on API accounts, at finer granularity than you'd guess:
InfoWest's `apiuser` (as of 2026-08) reads `ont/searchall` and `fault/alarm?filter=ont-id=...`
fine, but gets `401 SEC.1000` ("Subject does not have permission
[Read Management-All:Get_EMSAlarm]") on `fault/alarm-count`. A 401 does **not** always mean bad
credentials — check `resultCode`/`userMessage` in the body. `SEC.1000` = authenticated but
missing a permission; fix it in the SMx UI under the user's role, don't rotate passwords.

## Operational interpretation

- ONT online = `oper-status: "present"` from `performance/device/{olt}/ont/{id}/status`.
- That status call also returns `linked-pon` (shelf/card/pon path) — how you locate the ONT
  physically without asking the OLT.
- **Current light for one ONT** is in that same status call (read-only probes on `main`,
  2026-10-28; same fields, all filled, on 4 different ONT models): `opt-signal-level` (RX at
  the ONT), `ne-opt-signal-level` (RX at the OLT from that ONT), `tx-opt-level` (ONT TX) and
  `range-length` (fiber distance). There is no laser temperature, bias or voltage in the reply,
  and its `avo-*` fields are RF video overlay, not data-path optics. The first call took about
  13.6 s even without `refresh=true` — expect it to be slow.
- **PON status is a whole-PON read.**
  `performance/device/{olt}/ponstatus/shelf/{s}/slot/{sl}/port/{p}/status` returns one entry
  per ONT on that PON, each with that ONT's full status including light (about 20 s for 18
  ONTs). Don't use it for light: one customer's live light is the per-ONT status call, and
  light across a PON comes from LibreNMS.
- **Light across a PON, OLT or the fleet, and history** are not SMx jobs. LibreNMS polls each
  ONT's RX/TX as sensors on the OLT (`ONT {id} RX Power`; `librenms.py onts <olt>` reads a whole
  OLT in one fast call, values minutes old), and RX power graphs in the AMS come from those
  sensors. History also flows to InfluxDB (`calix_ont_light` measurement) via a separate
  collector, and reporting reads it there.
- **FFH (`ffh`) matches** (read-only probe, 2026-10-28): the ONT status call returns the same
  89 fields, with all four light fields filled, in about 3.5 s; PON status took about 5 s for 8
  ONTs. FFH roles may lack the ONT reads: an FFH role without them got `401 SEC.1000` on
  `Read Management-All:Get_OntStatus`, `Get_OntPort` (ONT port list/status) and
  `Get_OntManagement` (`config/device/{olt}/ont`) until those were added to the role. Lookups,
  services, alarms and subscribers worked without them.
- ONT alarms (`fault/alarm?filter=ont-id={id}`) are the quick "why is this customer down"
  check: look for LOS/dying-gasp style entries.

## Transport / client behavior

- Production PHP client: 60 s timeout, TLS verification off (written for the self-signed cert;
  `main` now has a real one, so new code should verify there), treats any
  cURL error / non-JSON / non-2xx as a uniform failure. New code should keep the long timeout
  (some device-touching calls are slow — the full spec fetch takes >20 s) but *should* log the
  response body on failure; SMx errors are actionable.
- Dual environment: prod (`smx.infowest.com`) and dev (`smx.infowest.dev`). The AMS routes
  selected accounts to dev via a per-account flag for testing. Dev is not reachable from every
  network segment — a connection timeout to dev usually means network path, not SMx being down.

## Known InfoWest naming specifics (context for reading AMS code, not rules of the API)

- Any SIP service whose name starts with `VoIP-Netsapiens` is collapsed to the literal
  service name `VoIP-Netsapiens-infowest` (one shared service definition).
- SunRiver TV legacy: VLAN 207 = STB (`PolicyMap-SunRiver-STB`→`VIDEO-SunRiver-Legacy`),
  VLAN 199 = Arris (`PolicyMap-SunRiver-Arris`→`DATA-SunRiver-Arris`), VLAN 201 = data with a
  per-subscriber shaper.
- OLT VLAN creation defaults: `N2ONE` mode, MAC learning on, DHCP snoop profile
  `IW-DEFAULT-SNOOP`, PPPoE IA profile `PPPOE-1`.
