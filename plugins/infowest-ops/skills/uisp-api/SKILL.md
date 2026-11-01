---
name: uisp-api
description: >-
  Read-only CLI for Ubiquiti UISP (UNMS): InfoWest's four regional wireless servers (Overton,
  St. George, Cedar City, Richfield) and Fiber Fast Homes' UISP (UBNT OLTs and ONUs, FFH VPN
  only). Subscriber radio status, signal, capacity and parent AP, an AP's live station table,
  ONU optical power, PON port and parent OLT, sites and outages, plus joining a radio or ONU to
  its AMS/Sonar account. Use whenever the user mentions UISP, UNMS, airMax, airFiber, a UBNT
  radio or OLT, or an FFH ONU on a Ubiquiti OLT. NOT for Cambium (cnmaestro-api), Calix ONTs
  (calix-smx-api) or SNMP history (librenms-api).
---

# UISP API (read-only)

Query InfoWest's and FFH's UISP servers through `scripts/uisp.py`, a stdlib-only CLI. It only
issues GETs, refuses the `/vault` credential routes, and redacts secrets and customer contact
details unless `--show-secrets` is passed.

## Instances and setup

| Slug | Server | What's on it (2026-10-28) |
|---|---|---|
| `ovr` | `unms.ovr.infowest.com` | InfoWest Overton: 577 devices, 516 subscriber radios |
| `stg` | `unms.stg.infowest.com` | InfoWest St. George: 4,526 devices, 3,962 subscriber radios, plus EdgeRouters, switches and one disconnected UISP Fiber OLT with no ONUs |
| `cdc` | `unms.cdc.infowest.com` | InfoWest Cedar City: 2,471 devices, 2,093 subscriber radios |
| `rch` | `unms.rch.infowest.com` | InfoWest Richfield: 1,000 devices, 877 subscriber radios |
| `ffh` | `172.31.1.244` | Fiber Fast Homes: 15 UISP Fiber OLTs, 2,272 ONUs. **Only reachable over the FFH VPN** (or a tunnel: `references/ffh-onus.md`) |

The InfoWest servers are wireless (airMax, airFiber, a few Wave); none has ONUs.

Each instance needs its own App Token: UISP > Settings > Users > App Tokens, read-only is
enough. Put it in `~/.config/infowest/.env` as `UISP_OVR_TOKEN`, `UISP_STG_TOKEN`,
`UISP_CDC_TOKEN`, `UISP_RCH_TOKEN` or `UISP_FFH_TOKEN` (auto-loaded; exported vars win; never
read or source that file in a session). `UISP_<SLUG>_URL` overrides a built-in URL or adds an
instance. For a self-signed certificate, set `UISP_<SLUG>_CA_FILE` to its CA; if UISP's default
certificate doesn't name the address you use, `UISP_<SLUG>_INSECURE=1` skips verification for
that one instance (never set it for a public hostname).

`python3 scripts/uisp.py instances` shows which instances have a token. Pick the instance from
the region or company the question names (Overton → `ovr`, St. George → `stg`,
Cedar City → `cdc`, Richfield → `rch`, FFH → `ffh`). If only one has a token, it is the default;
otherwise ask, unless `UISP_DEFAULT_INSTANCE` is set. Every command prints `instance: <slug>` on
stderr; say which server an answer came from. There is no federation: an InfoWest-wide answer
means running the command once per region.

## Commands

```bash
python3 scripts/uisp.py instances
python3 scripts/uisp.py --instance ovr stations --status disconnected      # subscriber radios
python3 scripts/uisp.py --instance ovr stations --match 90001@infowest.net  # one customer's radio
python3 scripts/uisp.py --instance ovr devices --role ap                    # APs
python3 scripts/uisp.py --instance stg devices --role ap --freq 5855-5895   # APs on or overlapping a channel
python3 scripts/uisp.py --instance ovr stations --ap <ap-device-id>         # AP's live station table
python3 scripts/uisp.py --instance ovr stations --ap <ap-id> --type airFiber # same, airFiber/wave AP
python3 scripts/uisp.py --instance ffh olts
python3 scripts/uisp.py --instance ffh onus --olt <olt-id> --below -27      # weak ONUs on one OLT
python3 scripts/uisp.py --instance ovr device aa:bb:cc:00:00:01             # one device by MAC or id
python3 scripts/uisp.py --instance ovr outages --active
python3 scripts/uisp.py --instance stg outages --all                        # every page, not just 100
python3 scripts/uisp.py --instance ovr get /devices/<id>/statistics --param interval=day
```

`--json` gives JSON instead of a table on any listing. `device <MAC>` resolves the MAC first:
`/devices/mac/{mac}` only answers `{id, series, type}`. `outages` covers the last month; an
outage in progress has no `endTimestamp`. It returns one page of `--count` rows (default 100) and
warns on stderr (`warning: stopped at N rows; more may exist`) when UISP reports more; `--all`
fetches every page.

## What the fields mean

Subscriber radios (`stations`: `identification.type` airMax by default, `identification.role` =
`station`):
- **The CLI filters type and role itself.** UISP's own `type`/`role` query parameters silently
  drop devices that aren't authorized (adopted): 124 of St. George's airMax radios.
- **Status** is `overview.status`: `active`, `disconnected`, or `unauthorized` (83 at St.
  George, 48 Cedar City, 9 Richfield). `identification.status` is empty on airMax stations.
- **Signal** is `overview.signal` in dBm (-31 to -83 on Overton, 2026-10-28). Missing on
  disconnected radios.
- **Parent AP** is `attributes.apDevice.id`; `uplinkDevice` is empty for stations. It is
  missing on 10 to 25% of radios depending on the region (mostly disconnected or unauthorized
  ones), so "which radios are on AP X" from this field undercounts; `stations --ap <id>` is the
  AP's own live list.
- No serial number: identify a radio by MAC.
- Sites on the InfoWest servers are towers (type `site`); there are no per-customer endpoint
  sites, addresses or CRM links.

`stations --ap <id>` (`GET /devices/airmaxes/{id}/stations`; `--type airFiber` or `wave` uses
the `airfibers` / `waves` route) is the AP's live table: RX/TX signal, modulation, noise floor,
latency, distance, capacity, airtime and link score per station. `--match` filters it;
`--status` and `--site` are refused there.

Radio channel: `devices` shows `freq` (center, `overview.frequency`) and `width`
(`overview.channelWidth`), both MHz, so a co-channel or interferer sweep around one of our
sectors is a single call: `devices --role ap --freq LOW-HIGH` keeps radios whose channel
overlaps the span. Give a span rather than one MHz, and `--role ap`, since stations share their
AP's channel. The width is missing on about half the airFibers, LTU included (St. George,
2026-12-05); those are matched on the center alone, and `get /devices/<id>/statistics` carries
the width as `frequency.channelWidth`. LTU Rockets list as type `airFiber` (same date).

ONUs (`onus`, `GET /devices/onus`): `attributes.parentId` is the OLT, `onu.port` the PON port,
`onu.receivePower` / `onu.transmitPower` the optical levels in dBm, `attributes.dyingGasp` a
power-loss flag, `overview.lastSeen` the last contact. Unfiltered `GET /devices/onus` answers HTTP 500 on
every server tried, FFH's 2,272 ONUs included, and `/devices` leaves out the `onu` block, so the
CLI asks once per OLT (`?parentId=`; about 35 s for all of FFH, faster with `--olt <id>`).
`references/ffh-onus.md` covers FFH specifics.

## Joining a device to a customer

InfoWest wireless (verified on a 25-radio Overton sample, 2026-10-28):
- **A station's device name is the customer's AMS login** (`users.userID`): `<user>@ppp.infowest.com`,
  `<number>@ppp.infowest.com`, `<accountID>@infowest.net`, and a few `@infowest.com` /
  `@dhcp.infowest.com`. On Overton 24 of 25 sampled names matched `users.userID` exactly. Some
  radios carry a default `@ubiquiti.com` name or free text (e.g. a backhaul description), so
  fall back to the MAC.
- **Its MAC is `authenticate.service_ubnt_sus.mac`** (25 of 25). Walk `service_ubnt.su_id` →
  `users` to the account; `users.accountID` is the Sonar account ID, and `service_ubnt_sus`
  also carries `sonar_inventory_id`. See the ams-db skill.
- Sonar's `radius_accounts` is empty on InfoWest, so don't join through it.

FFH fiber (verified 2026-10-28, match figures 2026-11-11; details in `references/ffh-onus.md`):
- ONU names are `(<n>) <service address>`; `<n>` is a per-OLT number, **not** a Sonar account ID.
- Join by MAC where FFH Sonar has the ONU in inventory (`Ubiquiti ONU` model; 128 items
  on 2026-10-28, 124 matched on 2026-11-11), otherwise by the service address in the name.
- **`scripts/ffh_onu_accounts.py` does the whole join**: one row per ONU with OLT, port, status,
  RX and the Sonar account, plus how it matched (`mac`, then `street`, `address`, `fuzzy` from the
  ONU name; `ambiguous`, `none`) and a `name_conflict` flag, with `name_account`, where the name
  points at a different account than the MAC record. A direction or unit that contradicts the
  Sonar address rules a name match out. About a minute. `--below -27`, `--status`, `--olt`,
  `--unmatched`, `--csv FILE`, `--json`. Needs `UISP_FFH_TOKEN` and `SONAR_FFH_TOKEN`. Name-based
  matches were right 117 of 124 times against MAC records and wrong 4 (about 3%; re-measured
  2026-11-11 with the direction/unit checks); for anything consequential, confirm the account
  in Sonar.

## Sensitive data

The schema allows Wi-Fi passphrases (`aircube.wifi*.key`), SNMP communities
(`discovery.snmpCommunity`) and cloud tokens (`express.cloudDeviceToken`) in device payloads, and
site `description.contact` holds customer names, phones and emails. None appeared in the four
InfoWest servers' device lists on 2026-10-28, but airCube and FFH devices may carry them; the CLI
redacts all of them by default. `/vault/{deviceId}/credentials` returns device logins and is refused. Pass
`--show-secrets` only when the operator needs a value, and keep it out of saved files.

`ffh_onu_accounts.py` output pairs customer service addresses with Sonar account IDs: write
`--csv` files to a scratch location, not a repo or shared folder.

## API reference

`references/api.md`: base path, auth, the endpoints this CLI uses, the fields worth knowing, and
where the live Swagger lives.
