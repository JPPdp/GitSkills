---
name: calix-cloud-api
description: >-
  Query Calix Cloud (api.calix.ai), the SaaS behind Service Cloud, for InfoWest and, as a separate org, Fiber Fast Homes: a subscriber's GigaSpire/GigaCenter router, connected devices with Wi-Fi signal and PHY rate, QoE score, issues, WAN, SSIDs, uptime and last boot (did they reboot?). Use whenever the user mentions Calix Cloud, Service Cloud, CSC, GigaSpire, CommandIQ, Wi-Fi score or QoE, or wants Calix data in a script or AI triage. Bundles the published specs and a CLI (calixcloud.py). NOT for OLTs/ONTs (calix-smx-api) or AXOS CLI (calix-axos-olt).
---

# Calix Cloud API

Calix Cloud is Calix's SaaS for the subscriber's home network: the GigaSpire / GigaCenter
routers (RGs) and mesh satellites, their Wi-Fi clients, QoE scores, issues and managed
services (ProtectIQ, ExperienceIQ). Service Cloud is the support UI on top of it. Its REST
API lives at `https://api.calix.ai/v1` behind OAuth.

**Not SMx.** SMx (`calix-smx-api`) is the on-prem element manager for OLTs and ONTs, with
its own server, logins and IDs. Calix Cloud never shows OLT or PON data; SMx never shows
the router's Wi-Fi. A fiber "no internet" call usually needs both: SMx/LibreNMS for the ONT
and light, Calix Cloud for the router behind it.

All paths below are relative to this skill's directory unless they look like API routes.

## What's bundled

- **`scripts/calixcloud.py`**: stdlib-only multi-org CLI. Handles the token, refresh and
  cache; GET by default, writes need `--yes`; masks passphrases and passwords in output;
  refuses a path with `#`, `..` or an encoded `.`/`/` (`%2e`, `%2f`).
- **`references/endpoints-cheatsheet.md`**: the live-verified calls (lookup by account,
  router status, reboot check, clients, QoE, SSIDs) with real response fields. Start here.
- **`references/overview.md`**: auth, the API user and app setup, rate limits, the terms of
  use, what is and isn't published, and gotchas.
- **`references/path-index.md`**: every operation in the five bundled specs on one line.
- **`references/specs/*.yaml`**: the published OpenAPI specs (System Health, Service
  Insights, Subscriber Service, Subscriber Self Service, ACS).

## Orgs

| Slug | Org | Credentials |
|------|-----|-------------|
| `iw`  | InfoWest | `CALIX_IW_CLIENT_ID`, `_CLIENT_SECRET`, `_USER`, `_PASSWORD` |
| `ffh` | Fiber Fast Homes | `CALIX_FFH_*`, its own API user and app (verified 2026-11-05) |

Same base URL for both; the API user decides the org. Data and IDs never cross orgs. Run
`calixcloud.py instances` first; it shows which orgs have credentials (never the values).
Credentials live in `~/.config/infowest/.env`; never ask for them in chat. Say which org every
answer came from.

## Workflow

1. **Find the subscriber.** `get /billing/subscribers --params account=<id>` (exact match;
   also `devices=<router serial>`, `email=`, or `phone=` in the exact stored format; the
   cheat sheet says how each matches). On InfoWest `account` is the Sonar account number,
   which is also AMS's `accountID` and SMx's subscriber `customId` (one number everywhere; not the
   AMS username/login). On FFH it's the FFH Sonar account ID (short, unlike InfoWest's 7
   digits), though a few records carry an InfoWest Sonar number instead, or none, so fall
   back to the router serial. Returns `_id` (the Calix subscriber ID) and `devices`, a list
   of router serials.
2. **Read the router** by serial: `/csc/health/system` (model, firmware, WAN, `uptime`,
   `lastBootTime`, `lastInformTime`, `lastInformEventCodes`, issues), `/csc/health/system/device-list`
   (clients; `connection` is the band), `/csc/insights/system/data` (QoE for the last ~15
   minutes, not days; WAN counters, issues; needs `timeZoneOffset`),
   `/billing/support/operator/ssid` (SSIDs).
3. **Answer** with the org, the router serial and when the data is from.

The cheat sheet has each call with its fields.

```bash
python3 scripts/calixcloud.py instances
python3 scripts/calixcloud.py token --instance iw
python3 scripts/calixcloud.py get /billing/subscribers --instance iw --params account=1234567
python3 scripts/calixcloud.py get /csc/health/system --instance iw --params serialNumber=CXNK0012ABCD
python3 scripts/calixcloud.py get /csc/health/system/device-list --instance iw --params serialNumber=CXNK0012ABCD
```

## Rules

- **Read-only unless the user asks.** Calix's `APIUser` role can do everything (reboot,
  factory reset, SSID and service changes) and has no read-only version, so the CLI is the
  guard: POST/PUT/DELETE need `--yes`. Before any write, state the org, the subscriber and
  router and what it does, and wait for confirmation. Reboots and speed tests also need the
  Self Service API ticked on the app, which the InfoWest app doesn't have.
- **One subscriber at a time.** Calix's API terms allow interactive use and prohibit "mass
  reporting or data extraction". Don't loop over every subscriber or router (no fleet sweeps,
  no full exports) unless the user says Calix has approved it. `--all` is for paging one
  query's results, not for dumping the org (the CLI refuses it on `/billing/subscribers`
  without `account`, `phone` or `email`).
- **Customer data.** Results carry names, phone numbers, emails, addresses, client hostnames
  and MACs. Keep them out of files, commits and other tools unless the user asks; never put
  them in skill examples. Passphrases and passwords are masked; don't pass `--show-secrets`
  unless the user needs the actual Wi-Fi password.
- **Stay under the rate limit.** 4 requests/second per app; the CLI spaces calls 0.3 s apart.
- **`forceRefresh=true` polls the router live** (System Health): slower, and touches the
  device. Use the cached default unless the user needs right-now values.

## Did the customer reboot?

`/csc/health/system` → `deviceInfo.lastBootTime` (ISO 8601 with offset), `uptime` (seconds)
and `lastInformEventCodes` (`1 BOOT` on the first check-in after a boot). If `lastBootTime` is
after the time the customer says they rebooted, it rebooted. If `lastInformTime` is old, the
router hasn't checked in since, so the cached values may predate the reboot: say so, or
retry with `forceRefresh=true`.

## Fiber "no internet": Calix Cloud plus SMx

Calix Cloud has the router; the ONT and its light are in SMx (`calix-smx-api`). The account
number is the same in Sonar, AMS, SMx and Calix Cloud on InfoWest. What links the devices
(checked 2026-11-05):

- **GigaSpires with a built-in ONT** (`GS2128XG`, `GS5229XG`; many in SMx) are the same box
  in both systems, under the same serial written two ways: Calix Cloud uses the full
  `CXNK0012D4F6`, SMx stores it without `CXNK` *and without leading zeros* (`12D4F6`).
  So: from Calix, strip `CXNK` and leading zeros and search SMx `ont/searchall` with
  `filter=object.serialNumber=<that>`; from SMx, use `CXNK` + the serial zero-padded to 8
  digits in Calix (`devices=` or `serialNumber=`). 8 of 8 sampled matched, with the same
  model in both.
- **GigaSpires behind a separate ONT** (`GS4220E`, `GS4227E` and other non-XG models) have
  no device link: the router is only in Calix, the ONT only in SMx.
- SMx's API can't go from an account to its ONT: ONT records carry a blank `subscriber-id`,
  and `ems/service` refuses a query without `device-name`. For a separate ONT, get it (FSAN,
  SMx ONT ID, OLT) from AMS (`ams-db`: service_fiber → service_fiber_smx →
  service_fiber_smx_ont) or from the account's equipment in Sonar.
- Only 3 of 12 sampled IW Calix accounts had an SMx subscriber, and IW ONTs aren't linked to
  subscribers in SMx, so a missing SMx subscriber proves nothing about fiber: check the
  account's service type in Sonar.

Check the ONT first (no light or offline means the router can't help), then the router:
WAN status and last boot, clients, QoE.
