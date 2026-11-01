# Calix Cloud endpoints cheat sheet

Live-verified against InfoWest's org on 2026-11-04 and Fiber Fast Homes' org on 2026-11-05
(Subscriber Service, System Health, Service Insights). Field lists are what the live
responses carried, not just the spec.
Examples use synthetic IDs. All calls: `calixcloud.py get <path> --instance iw --params ...`.

## Find the subscriber

`GET /billing/subscribers` with one of `account`, `devices`, `phone`, `email` (exact
match). Add `withDevices=true` to include device IDs. Pages with `offset`/`limit` (100 by
default, 500 at most; `limit=1000` is a 400); response is
`{"records": [...], "metadata": {"offset", "limit"}}`. Past the last page `records` is
missing, not empty.

```bash
calixcloud.py get /billing/subscribers --instance iw --params account=1234567
calixcloud.py get /billing/subscribers --instance iw --params devices=CXNK0012ABCD
```

How each filter matched (live, 2026-11-05, both orgs):

| Filter | Matches |
|---|---|
| `account` | exact |
| `devices` (a router serial) | exact full serial, any case; no partial or `CXNK`-less match. Also takes the MAC-style device IDs some FFH records have. The way back from a serial (SMx, a support ticket, a sticker) to the subscriber and account |
| `phone` | the exact stored string, and the stored format varies, so a number stored as `(435) 555-0100` matches only in that form, not as `435-555-0100` or `4355550100`. Many records have no phone (155 of 200 on IW; FFH has `--` placeholders), so a phone miss proves nothing |
| `email` | exact, case-insensitive |

When an account lookup misses, try the router serial next, then email, then phone in the
common formats, before saying the customer isn't in Calix Cloud.

Record fields: `_id` (Calix subscriber ID, a UUID), `account`, `subscriberLocationId`
(usually `<account>:<service address>`), `name`, `firstName`, `lastName`, `phone`, `email`,
`serviceAddress`, `lat`, `lon`, `devices` (with `withDevices=true`).

On InfoWest, `account` is the Sonar account number (confirmed by InfoWest, 2026-11-04):
7 digits for 93 of a 100-record sample, a few 5 or 6 digits, one blank. It's the same
number as AMS's `accountID` and SMx's subscriber `customId` (AMS account IDs are identical
to Sonar's), and not the AMS username, which only sometimes contains it.

On FFH (2026-11-05, 100-record sample), `account` is the FFH Sonar account ID: 3 or 4 digits
for 90 records, all 16 checked found in FFH Sonar. Six were 7-digit numbers that aren't FFH
Sonar IDs but are InfoWest Sonar account IDs (all 6 found there, 4 with the same name), and
4 were blank. So an FFH lookup by account can miss a home that was loaded under its
InfoWest number or with no account; look it up by router serial (`devices=`) or email
before saying it isn't in Calix Cloud. FFH records also carry `billingAddress`, `street`,
`city`, `state`, `postcode`, `country`, `location`, `customerType` (`RESIDENTIAL`),
`techType` (`Fiber`), `highValue`, `optout`, `attainableRate` and `field1`-`field5`. A few
FFH device IDs are MAC addresses rather than serials. Whether the `/csc/*` calls accept a
MAC as `serialNumber` is unverified; if one returns 404 "No device found", get the router's
serial another way (the Service Cloud UI, or the account's equipment in Sonar) rather than
reporting the router missing.

`GET /billing/subscribers/{_id}` adds `services`. `GET /billing/subscribers/{_id}/devices`
returns a list of device IDs; on InfoWest these are the router serials (12 characters,
e.g. `CXNK0012ABCD`), which the `/csc/*` calls take as `serialNumber`.

## Router status and the reboot check

`GET /csc/health/system?serialNumber=<serial>` (optional `forceRefresh=true` for a live poll).

- `deviceInfo`: `modelName`, `productClass`, `manufacturer`, `softwareVersion`,
  `hardwareVersion`, `serialNumber`, `macAddress`, `ipAddress`, `wanAccessType`,
  `wanConnType`, `opMode`, `uptime` (int, seconds), `lastBootTime` and `lastInformTime`
  (ISO 8601 with offset), `lastInformEventCodes` (e.g. `1 BOOT`), `periodicInformInterval`,
  `createTime`, `bDecommissioned`, `pppUsername`
- `issues[]`: `code`, `type`, `severity` (int), `reason`, `recommendation`, `source`,
  `sourceId`, `serialNumber`, `subscriberId`

Without `serialNumber` it returns 400 "Missing required parameters".

## Connected devices (Wi-Fi and wired clients)

`GET /csc/health/system/device-list?serialNumber=<serial>` returns a bare list (empty when
nothing is connected). Per client: `hostName`, `macAddress`, `ipAddress`, `connection`,
`connectionType`, `mode`, `ssid`, `accessPoint`, `accessPointSerialNumber`,
`accessPointHostName` (router or which mesh satellite), `wifiSignalStrength` (dBm),
`dsPhyRate`, `usPhyRate`, `wifiExperienceScore`, `status`, `isLegacy`.

- `connection` is the Wi-Fi band the client is on, e.g. `5GHz` or `2.4GHz` (FFH, 2026-12-10).
  Expect `6GHz` too on 6 GHz-capable models (the spec documents 6G radios; not yet seen live).
  It's empty when `connectionType` is, as on offline clients (`status: "offline"`).
- The spec also lists a numeric `band` (`2.4`/`5`/`6`) per client; it wasn't among the fields
  seen live, so read the band from `connection`.
- `mode` is the Wi-Fi standard (`11ax`, `11ac`, `11n`), not the band.
- A per-band summary is just these clients grouped by `connection` as returned (don't hard-code
  the two bands); no extra call is needed.
- This is the current state only. Calix Cloud keeps no per-client signal history that the
  API returns, so history means saving your own snapshots (one subscriber at a time, from
  lookups, not a fleet sweep).

One client in depth: `GET /csc/health/device/detail?serialNumber=<serial>&deviceMac=<mac>`.

## QoE, WAN and issues

`GET /csc/insights/system/data?serialNumber=<serial>&timeZoneOffset=-7` (`-7` is Mountain
Standard Time; use `-6` while daylight saving time is in effect, mid-March to early November.
`timeZoneOffset` is required, and the call returns a 500 without parameters).

- `qoeInfo`: `avgHomeScore`, `fsan_sn`, `router_mac`, `rawData[]`: one row per minute for
  about the last 15 minutes, not a daily history (FFH, 2026-12-10: 15 rows spanning
  22:02-22:16 in the `-5` offset that session sent; times come back in whatever offset you
  send). Fields: `date` (`YYYYMMDD`), `time` (`HHMM`, in the offset you
  sent), `qoeScore`, `homeScore`, `status`, `wanDownTime`, `qoeHelpingCode`, `qoeHelpingText`,
  `wanContinuity`, `wanService`, `wanserviceHelpingCode`, `wanserviceHelpingText`,
  `dl_created` (epoch seconds). The newest row can carry `qoeScore: -5` with
  `wanContinuity: "BAD(GREY)"` and helping text "Homescore not available": that means no
  data yet, not a bad score, so skip negative scores and use the latest row of 0 or more.
  The spec also defines `qoeInfo.dailyData[]` (one row per day, with
  `failed15MinutesBinCount`), but it wasn't in the live responses checked, so don't count on a
  multi-day QoE trend from this call.
- `wanInfo[]`: per WAN interface `Name`, `ConnectionStatus`, `Uptime`, `VlanId`,
  `ExternalIPAddress`, `DefaultGateway`, `DNSServers`, `BytesSent`/`BytesReceived`,
  `PacketsSent`/`PacketsReceived`, `UpstreamRate`/`DownstreamRate`, `bIsData`/`bIsVoice`/
  `bIsVideo`/`bIsMgmtWan`
- `allIssues[]`: same fields as System Health `issues`
- `details[]`

## Radios

- `GET /csc/health/system/radio?serialNumber=<serial>&radio=<band>`: radio settings
- `GET /csc/health/system/wifi/currentRadioAirTime?serialNumber=<serial>`: current airtime
  (returned `{}` on a router with no recent data)

## SSIDs

`GET /billing/support/operator/ssid?serialNumber=<serial>` (or `subscriberId=`): list of
SSIDs with `SSID`, `SSIDName`, `freqBand`, `Enable`, `RadioEnabled`,
`SSIDAdvertisementEnabled`, `BeaconType`, encryption and auth modes, and `PRConfig`.
`KeyPassphrase`, `X_CALIX_KeyPassphrase` and `X_CALIX_SXACC_KeyPassphrase` hold the Wi-Fi
password: the CLI masks them (verified) unless `--show-secrets`. On FFH (2026-11-05, 4
routers) the response carried no passphrase fields at all, so don't rely on it for the Wi-Fi
password there.

## Not available to the InfoWest app (as of 2026-11-04)

- Speed test results and runs, router reboot: Subscriber Self Service
  (`/calix/partner/self-service`), not ticked on the app. Calls answer 401 "Invalid Request".
- Device lookup by MAC/IP, raw TR-069 `device-op`: ACS APIs (`/calix/acs`), not ticked
  (401 "Invalid Client ID").
