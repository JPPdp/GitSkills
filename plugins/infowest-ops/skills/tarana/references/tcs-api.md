# Tarana TCS northbound API (reference only)

**Claude doesn't call this API.** The whole operator shares 10,000 calls a calendar month
across every person and integration, and how TCS enforces the cap is undocumented, so a
stray loop could lock everyone out until the month rolls over. The skill bundles no API
client and the env files carry no key. Don't call it with `curl`, Python or any other
client, even when the user has a key on hand.

Use this file to explain what the API can do, to review or draft integration code that a
person will run (state its call cost), and to tell the user which portal action or
endpoint does what and how far it reaches. When a task needs a call, say so and leave it
to the user: the TCS portal at `https://portal.tcs.taranawireless.com`, or their own tooling.

Source: the vendor OpenAPI spec (v1.5.3, `openapi.json`), confirmed identical to the copy
served by the TCS portal on 2026-10-13; not verified against a live tenant. The other API
files: `endpoints-cheatsheet.md` (every endpoint by use case and device scope) and
`overview.md` (envelope, bulk/207, async operations, time units, pagination, webhooks).

## Auth

A single API key sent as the `x-api-key` header, against
`https://api.tcs.taranawireless.com` (Prod). Keys are issued by **Tarana Support**, not
generated in the portal. Each key belongs to one TCS instance (Prod or Trial) and is
registered to a named TCS user. No path in the API carries an operator ID, so a key is
scoped to the whole operator: anything it can write, it can write network-wide.

## Monthly call quota

**Each operator gets 10,000 API calls per calendar month**, about 330 a day, shared by
every person and integration on the operator. Tarana intends the API for event-driven work
(provisioning, commissioning, decommissioning), not monitoring. So:

- "What's down" and every metric question belong to telemetry, and "what's alarming"
  to webhooks. Polling the API for either drains the shared quota.
- Any integration that loops over radios needs its call count estimated up front. A paged
  search costs one call per 100 radios, and every poll of an async operation is a call.
- How the quota is enforced once it runs out is undocumented. A sudden run of errors near
  month end may be the quota rather than a bad key.

## Data model

```
Operator → Region → Market → Site → Cell → Sector → BN
                                                     └── RNs connect to a BN over the air
```

- **BN** (base node) is the sector radio; **RN** (remote node) is the subscriber radio.
  Many fields and endpoints apply to only one type; the cheatsheet marks which.
- **Radios are addressed by serial number**: uppercase alphanumeric starting with a
  letter (e.g. `S111F1202200226`).
- **Hierarchy objects are addressed by name in the path**, not by ID:
  `/v1/network/regions/{regionName}/markets/{marketName}/sites/{siteName}/cells/{cellName}/sectors/{sectorName}`.
  Names can contain spaces, `&` and `.`, so URL-encode each segment. Renaming any level
  breaks stored paths under it, so resolve names fresh rather than caching paths.
- **Orphans** are radios not yet assigned to a sector (`GET /v1/network/operators/orphans`).

## Use the current endpoint versions

The spec keeps v1 and v2 endpoints alive alongside their replacements, and the response
shapes differ. Use these:

| Task | Endpoint |
|---|---|
| Device config (read/write) | `GET/PATCH /v3/network/radios/{sn}` |
| What the device actually reports | `GET /v3/network/radios/{sn}/state` |
| Bulk config | `GET /v3/network/radios?serialNumber=A&serialNumber=B`, `PATCH /v3/network/radios` |
| Inventory search | `POST /v2/network/radios/search` |
| Operator details | `GET /v2/network/operators` |
| Operator access policies | `GET/PATCH /v2/network/operators/policies` |
| Per-device service overrides | `GET/PATCH /v2/network/radios/{sn}/services` |
| Ping | `POST /v2/network/radios/{sn}/ping`, `GET /v2/operations/ping/id/{id}` |

`GET /v1/network/operators/devices` is deprecated in favor of search, but it is the only
call that filters RNs by `primaryBnSerialNumber`. Search filters by hierarchy names, not by BN.

## Lookups

| Need | Call |
|---|---|
| Device config, hierarchy, carriers | `GET /v3/network/radios/{sn}` |
| Device-reported state | `GET /v3/network/radios/{sn}/state` |
| Everything at a site, offline RNs | `POST /v2/network/radios/search` (filters on hierarchy names, `deviceType`, `isConnected`; 100 per page) |
| Alarms on one device | `GET /v1/network/radios/{sn}/alarms` |
| Which RN a subscriber CPE MAC is behind | MAC search (see the cheatsheet) |

For anything else, find the path in `endpoints-cheatsheet.md`. Encode hierarchy
names in paths (`Example%20Peak`, `%26` for `&`). An unencoded or wrong path comes back as
`403 Unsupported API`, which looks like a bad key but isn't.

**Triaging an alarm:** quote the alarm's own `recommendedAction`, then use
`alarms.md` for context. **On a BN, GPS Lock Lost, Reference Clock Unlocked
or GPS Satellites Low means the BN will mute itself after 30 minutes of holdover, dropping
every RN on the sector.** Escalate these as an imminent outage, not a warning.

**There is no operator-wide alarm list.** Alarms are per device. To answer "what's
alarming right now?", use alert webhooks (pushed); for "what's down", telemetry. Looping the alarms call over a search result
costs one call per radio against the monthly quota, so only do it for a small, named set
and say what it costs first.

## Diagnostics and other async operations

Most actions return an `operationId` (batch actions a `batchId`) and finish in the
background. Start the action, wait about the expected time, then poll:

| Operation | Start | Applies to | Expected time |
|---|---|---|---|
| Speed test | `POST /v1/network/radios/{sn}/speed-test` | RN | ~1 min |
| Ping | `POST /v2/network/radios/{sn}/ping` `{destination, count}` | BN (per v1 docs) | ~5 s |
| Traceroute | `POST /v1/network/radios/{sn}/traceroute` `{destination}` | BN (per schema) | not stated |
| Alignment score | `POST /v1/network/radios/{sn}/start-alignment-collection?durationSeconds=30` | — | 15–180 s, caller sets |
| Reboot | `POST /v1/network/radios/{sn}/reboot` | BN, RN | ~5 min |
| Upgrade | `POST /v1/network/radios/{sn}/upgrade` `{packageId}` | BN, RN | not stated |
| Snapshot | `POST /v1/network/radios/{sn}/snapshot` | — | not stated |

Poll `GET /v1/operations/<type>/id/{operationId}` until the status is final (`COMPLETED`,
`STOPPED` or `FAILED`), waiting about the expected time before the first poll. Speed test,
ping and traceroute results also need the `serialNumber` query parameter. Speed-test
throughput comes back in kbps.

A speed test saturates the subscriber's link while it runs, and a ping is a flood ping.
Tell the user that before they run either on a customer radio during business hours.

## Changing configuration

`PATCH /v3/network/radios/{sn}` takes a plain partial object (not JSON Patch) and returns
`202` with `data: true`. **That means accepted, not applied, and there is no operation ID
to poll.** Integration code should confirm by re-reading `GET /v3/network/radios/{sn}` after about a minute and
comparing the fields it sent, and treat the change as done only after that read-back matches. If it never
matches, look for a `Configuration Mismatch` alarm (TCS-generated) on the device.

Hierarchy objects, operator settings, SLA profiles, services, alert configs and webhooks
use **JSON Patch arrays** instead, and only `op: replace` is supported:
`[{"op":"replace","path":"/notes","value":"..."}]`. Each schema's description in the spec
lists which paths are patchable.

## Subscriber lifecycle

Tarana's Integration Framework note describes the provisioning touchpoints. The note's
examples use v1 paths and `sla-profile`; these are the v3 equivalents. Each is one
`PATCH /v3/network/radios/{sn}` followed by the read-back above.

| Stage | Body (v3) |
|---|---|
| Commission (after the installer verifies alignment and runs a speed test) | `{"hostname","latitude","longitude","slaProfile","dataVlan","customAttributes":{...}}` |
| Delinquent (suspend to captive portal) | `{"slaProfile":"sla-min","dataVlan":<captive-portal VLAN>}` |
| Decommission | `{"slaProfile":"sla-min","dataVlan":<unrouted VLAN>}`, plus null `hostname`, `latitude`, `longitude` and custom attributes |

- **Set an SLA on every new RN within 5 days of install.** TCS's Post-Install SLA
  Configuration runs a new RN uncapped for 5 days, then sets it to `sla-100` if nobody
  has set an SLA (the RN's events show "Device updated through NB API"). The operator can
  opt out, or pick a different post-install SLA, in the support portal (Assets & Licenses →
  License Dashboard → Manage RN SLA).
- Built-in profiles are `sla-<Mbps>` (symmetric, e.g. `sla-100`, `sla-1000`), `sla-min`, and
  an unlimited max. The Integration Framework note (2024) gives `sla-min` as 0.5 Mbps; the
  SLA KB article (2026-02) says 1 Mbps. Read the real list from
  `GET /v1/network/operators/sla-profiles`.
- Custom profiles (`/v1/network/operators/sla-profiles`): up to 20 (app note) or 200
  (Admin Guide v1.15) per operator; name fixed once
  created, rates patchable. They need BN software 3.0+ (a BN downgraded to 2.x reverts to
  built-in profiles), and only Network Administrator or OP Admin can create them (Admin Guide v1.15). The real ceiling is the sector's
  network profile, not the API's limits (table in `overview.md`). Rates above
  it are accepted but not delivered. SLA changes apply immediately, with no reboot.
- **Pre-provisioning (zero-touch):** PATCH an RN before it's installed and it applies the
  config 2–5 minutes after it first reaches TCS. The serial must already be in the TCS
  inventory. The KB article on this uses a deprecated v2 call and a `device-status`
  endpoint that doesn't exist; use the v3 PATCH and read back with the v3 GET.
- An RN's `dataVlan` overrides the BN's data VLAN for that subscriber, so the upstream
  router must send that tag. The BN's default data tag is 2000 (VLAN app note).
- `dataVlan: 0` resets the VLAN to the device default.
- `customAttributes.customAttributeName1` is a string; `customAttributeName2` is a JSON
  object. Both names must first be defined on the operator
  (`GET /v1/network/operators/custom-attributes`).
- Whether v3 accepts `null` to clear a field is unverified. Check the read-back.

## Blast radius

Whether done in the portal or by an integration, each of these needs its scope stated
(which radios, how many subscribers sit behind them) and an explicit go-ahead first.

To count the RNs behind a BN, read the BN's `hierarchy` from the v3 GET, then search with
all five names (region, market, site, cell, sector) and `deviceType` RN. Sector names like
`Sector-1` repeat across sites, so filtering on the sector name alone overcounts.

| Call | Effect |
|---|---|
| `POST /v1/network/radios/{sn}/mute` | BN stops transmitting; every RN on the sector drops. Raises `Radio Transmit Off` until unmuted |
| Enabling BN auto-mute (`/autoMuteBnRadioDelayEnabled` on operator or sector) | A backhaul outage longer than the delay (300–1800 s) now mutes the BN on purpose, so its RNs hunt for another BN. Requires `primaryBnEnabled`; off by default |
| `POST .../sectors/{name}/change-bn`, `PUT .../assign-bn` | Swaps or assigns the sector's BN |
| `POST /v2/network/radios/{sn}/cbrs-deregister`, `.../reacquire-spectrum` | Releases the CBRS/AFC grant; the radio is off-air until it re-acquires |
| `PUT /v1/operations/switch-software-bank` | Next boot runs a different firmware bank |
| `POST /v1/network/radios/upgrade`, `/v1/network/radios/reboot` | Batch actions on a list of serials |
| `POST /v1/network/radios/{sn}/reconnect` | "Initiate BN search / reconnect RN": drops the link and re-searches. On a BN, assume every RN on it reconnects (unverified) |
| `POST /v1/network/radios/{sn}/reset-ethernet-interface` | Bounces the RN's ethernet port; the subscriber's traffic drops until it relinks |
| `PATCH` on a sector (carriers, transmit power, targetRxsi) | Changes RF for the whole sector |
| `PATCH /v3/network/radios` | Bulk config change across every listed radio |
| `PATCH /v2/network/operators` | Operator-wide settings (BN auto-mute, primary BN, DHCP relay, telemetry) apply to every radio |
| `POST /v1/network/radios/delete` | Deletes disconnected RNs from inventory |
| `POST /v1/network/radios/{sn}/upgrade` on a BN | Every RN on the sector drops for the upgrade, typically 5–10 min |
| `PUT .../change-parent` (market, site, cell) | Moves hierarchy with no downtime, but **performance graph history is lost** for what moved. OP Admin only |
| Any `DELETE` in the hierarchy | Removes topology |
| `POST /v1/network/radios/set-password-pass-through` | Sets device `admin` passwords in bulk |
| `POST /v1/users`, `PUT`/`DELETE /v1/users/{email}`, `POST /v1/users/{email}/set-password` | Creates, changes or deletes TCS portal accounts, or resets a user's password |

For the password call, the password comes from an env var or a file, never a command
line, a script, or logged output.

## Alert webhooks

Alert configurations (`/v1/alerts/configurations`) select a template from
`GET /v1/alerts/templates`, a scope (hierarchy names, at most one region) and recipients
(emails and/or named webhooks). Webhooks (`/v1/alerts/webhooks`) deliver as `REST`,
`SLACK`, `MICROSOFT_TEAMS` or `GOOGLE_CHAT`. Two things to know before building a receiver:

- Creating a webhook, or changing its `url`/`endpointType`, sends a real test delivery and
  fails unless the URL returns `2xx`. Stand the receiver up first.
- REST deliveries carry `x-tarana-signature` = base64 HMAC-SHA256 of the raw body. The
  secret is returned only on create and on `rotate-secret`. Load it straight into the
  receiver's secret store; it doesn't belong in a repo, a log or a conversation.
  Verification code is in `overview.md`.
- **Every payload says `"alertStatus": "RAISED"`, including clears and "up" events.**
  Route on the alert name and `significantData` (for example `"Alarm State": "Alarm
  Cleared"`). Payload shapes per event are in `overview.md`.
- Deliveries come from `*.taranawireless.com`; the receiver's firewall must allow them.
- TCS retries failed deliveries (since 2026-08), so expect duplicates; deduplicate on
  `alertId`. Newer event types (auto-upgrade upcoming/complete) and extra fields (New
  Device Installed) postdate the payload list in `overview.md`, so log unknown
  payloads instead of rejecting them.

## Gotchas

Details and examples are in `overview.md`. The ones that change answers:

- **Error behavior may have shifted.** The 2026-09-22 TCS release "aligned" API status
  codes and messages. Behavior documented here from the spec (`403` for an unknown path,
  `202` on config PATCH) needs a live check.
- **`202` is not success** for config PATCH (see above). Bulk responses carry an error per
  item, and alarm ack/unack can return `207`; check every `items[].error`.
- **Field names drift across versions**: `hostName` (v2, state) vs `hostname` (v3).
- **Time units are mixed**: seconds, milliseconds and nanoseconds all appear, sometimes in
  the same response. Check the field suffix before converting.
- **Carrier frequency is in kHz**, bandwidth in MHz.
- **Pagination is inconsistent**: `offset`/`count` on most lists, `offset`/`limit` on
  software packages, `count` only (no offset) on alarms, none on webhooks.
- **MAC search returns `{items: [...]}` without the usual `data` envelope.**

## Updating the bundled spec (`openapi.json`)

The spec is served by the TCS portal and needs a logged-in portal session; a plain
`curl` gets `403 RBAC: access denied`. To refresh after a TCS release:

1. Log in to `https://portal.tcs.taranawireless.com` and open
   `https://portal.tcs.taranawireless.com/northbound/swagger-ui.html`.
2. Click **Download Swagger Specs** (`/northbound/swagger.json`).
3. Pretty-print it into place from the skill's directory, so it stays greppable:

```bash
python3 -c 'import json,sys; json.dump(json.load(open(sys.argv[1])), open("references/openapi.json","w"), indent=2)' ~/Downloads/swagger.json
python3 -c 'import json; d=json.load(open("references/openapi.json")); print(d["info"]["version"], len(d["paths"]))'   # 1.5.3 103 as of 2026-10-13
```

Diff against the previous copy and update `endpoints-cheatsheet.md` for any added or deprecated
paths. The portal's "View API Documentation" page (`/northbound/tcs-api.html`) is
generated from the same endpoints but drops many field descriptions, so use the JSON.
