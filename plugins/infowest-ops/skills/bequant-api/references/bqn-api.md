# BQN REST API reference

Summarized from Bequant's API reference (https://bqn-api-rest.readme.io, spec R5.3-4169-1,
read 2026-12-16) and covering all 60 operations. Bequant's release notes list no REST changes in 5.4.
Paths are relative to `https://<bqn>:3443/api/v1`.

## Where the BQN departs from the docs

Seen on InfoWest's BQN (R5.4.1) on 2026-12-16. `bqn.py` handles all of these; `raw` and other clients
must do it themselves.

| Docs | What it really does |
|---|---|
| Bulk group items are keyed `subscriberGroupName` | The key is `subscriberGroup`, in both `/metrics` and `/dpi` |
| Errors are `{"subCode", "message"}` | They are wrapped: `{"error": {"code", "subCode", "message"}}` |
| Unknown IP, ID or group on a series is a 404 | It is a 200 with every value `-1`. Only the plain lookups (`/subscribers/{ip}`, `/subscriberIds/{id}/subscribers`, `/subscriberGroups/{name}`) return 404 |
| `-1` is listed only for RTT, Rtx and congestion | Bandwidth, volume, max-speed and bulk volumes use it too. Drop it before summing |
| Bulk DPI `volume` is MB | It is about 0.06% of real traffic and varies widely between items. The percentages are right: multiply them by `dnVolume`/`upVolume` from `/metrics`, hour by hour |
| An unknown path | 400 `Unknown URI`, not 404 |
| `?subscriberGroup=` with an unknown group | 200 with no items |
| 500 means try a shorter period | `Transaction expired` is the 10-second limit. `Transaction error` came from a `from` in the future or more than about 30 days back |
| `interval` and `period` have a minimum of 1 | 0 is accepted and means the default |

## Transport

- HTTPS and JSON. HTTP Basic auth on every request. Default port 3443 on the management interface.
- Disabled by default (GUI: External Systems > REST API). The BQN can limit access to listed client IPs.
- The factory certificate is self-signed for `bequant.com` with no SAN and expires 2028-01-29. It can
  never match a BQN's hostname. To install a real one, put it on the BQN at
  `/bqn/root/etc/ssl/certs/bqn.crt` with the key at `/bqn/root/etc/ssl/private/bqn.key`, then reboot
  the BQN (a service-affecting change: it sits inline).
- TLS 1.2 only, with plain-RSA ciphers (best: `AES256-GCM-SHA384`). Many Python 3.10+ builds leave those
  out of their defaults, so a stock client fails with `SSLV3_ALERT_HANDSHAKE_FAILURE`.
- Errors use 400 (bad parameter), 401 (bad credentials or client), 403 (restricted user, on writes; the R5.4.1 GUI has no way to restrict one),
  404, 409 and 500.
- No pagination: list endpoints return everything in `items` (about 42k subscribers, 12 MB, 3 s).
  Rate limits aren't documented.
- Time-series responses carry `timestamp` (epoch seconds, start of each interval) plus data arrays
  aligned with it.

## Reads (what `bqn.py` covers)

| Area | Path | Notes |
|---|---|---|
| Rate policies | `GET /policies/rate`, `GET /policies/rate/{policyName}` | `?policyId=` filter. `rateLimitDownlink` and `rateLimitUplink`: `rate`, `burstRate`, `burstThreshold` (Kbps), `burstThresholdWindow` (s), `burstDuration`, `burstTransitionDuration` (ms). Downlink adds `congestionMgmt`. `flowLimit` (null = none) |
| Subscribers | `GET /subscribers`, `GET /subscribers/{ip}`, `GET /subscriberIds/{id}/subscribers` | `?subscriberGroup=` filter (`?subscriberId=` is deprecated). IPv6 lookups use the global prefix length (64 by default) |
| Subscriber groups | `GET /subscriberGroups`, `GET /subscriberGroups/{name}` | |
| Per-IP series | `GET /subscribers/{ip}/{metric}` | metric: `bandwidth`, `congestion`, `dpiDownlink`, `dpiUplink`, `flows`, `latency`, `retransmission`, `trafficAtMaxSpeed`, `volume` |
| Per-ID series | `GET /subscriberIds/{id}/{metric}` | same metrics |
| Per-group series | `GET /subscriberGroups/{name}/{metric}` | `congestion`, `flows`, `latency`, `retransmission`, `trafficAtMaxSpeed`, `volume` |
| Node series | `GET /node/{metric}` | all except `bandwidth` |
| Bulk QoE | `GET /metrics/subscribers`, `/metrics/subscriberIds`, `/metrics/subscriberGroups` | see below |
| Bulk DPI | `GET /dpi/subscribers`, `/dpi/subscriberIds`, `/dpi/subscriberGroups` | see below |

The per-resource series take `interval` (minutes, default 60, min 1) and `period` (hours, default
24, max 2232). The period ends now and its start is rounded down to the hour, so expect one more point
than `period / interval`. The last point is still filling.

### Series fields

| Metric | Fields |
|---|---|
| bandwidth | `dataDownlink`, `dataUplink`: Mbps, max speed in the interval |
| latency | `dataDownlink`: access ms; `dataUplink`: Internet ms |
| retransmission | `dataDownlink`: access %; `dataUplink`: Internet % |
| congestion | `dataDownlink`: % of traffic under congestion |
| trafficAtMaxSpeed | `dataDownlink`: % of traffic close to max speed |
| flows | `flowsCreated`, `flowsActive` |
| volume | `dataDownlink`, `dataUplink`: MB per interval |
| dpiDownlink/dpiUplink | `categories[]`: `name` (for example `tcp:youtube`), `usage` (MB per interval). `REST` is the remainder, not the REST API |

Per-IP responses also carry `subscriberIp`.

### Bulk metrics and DPI

Bulk QoE query: `from` (required, `YYYY-MM-DDTHH:MM[:SS][TZ]`; with no TZ the BQN's own time zone
is used), `duration` (minutes, default 60, 10 to 133920), `interval` (minutes, default 10, min 10)
and `metrics`. `metrics` is a comma list of `accessRtx`, `inetRtx`, `accessRttMin`,
`accessRttMed`, `accessRttP80`, `inetRttMin`, `accessCongestion`, `upVolume` and `dnVolume`, and
defaults to all of them. One point for the whole window (`interval` = `duration`) returns the same
volumes and nearly the same averages in a much smaller response.

The response is `{"timestamp": [...], "items": [{"bqnId", <key>, <metric>: [...]}]}`, where
`<key>` is `subscriberIp`, `subscriberId` or (despite the docs) `subscriberGroup`. Units: RTTs in ms, `*Rtx` and
`accessCongestion` in %, volumes in MB per interval. Intervals start at `from`.

Bulk DPI takes the same `from` and `duration` (60 minutes at least), plus `interval` (minutes, default 60, min 60),
`metrics` (`dnDpi` and/or `upDpi`) and `categories` (1 to 50, default 10, plus a remainder
category). Each item carries `dnDpi` and/or `upDpi`, each `{volume: [MB], categories: [{name,
percent: [0..100]}]}`.

## Subscriber and group objects

**SubscriberInfo:** `subscriberIp`, `subscriberId`, `userName`, `callingStationId`, `nasId`,
`nasIpAddress`, `nasPort`, `policyRate`, `policyAssignedBy` (`rest`, `radius`, `billing` or
`rules`), `quota` (`time` as an epoch expiry, `volume` and `volumeConsumed` in kB),
`subscriberBlock`, and `subscriberGroups` (up to three, plus an all-subscribers group). Fields that
aren't set are left out.

**SubscriberGroupInfo:** `subscriberGroupName`, `subscriberMembers` (IPs), `subscriberIdMembers`,
`subscriberRanges` (CIDRs), `subscriberAll` (every member IP), `policyRate`, `vlanIds` (null =
untagged), and `subscriberGroupType`. The type is one of `generic`, `all-subscribers`,
`dual-stack`, `location`, `site`, `access-point`, `tower`, `sector`, `cell`, `olt` or `olt-port`.

## Writes (deliberately not in the CLI)

Documented for integrations; none of these have been tested here. Each one changes customer service, so
it falls under the production-change rule. POST creates or replaces and resets any field you leave out.
PUT changes only the fields you send. InfoWest's REST user isn't restricted, so these would succeed.

| Operation | Body | Notes |
|---|---|---|
| `POST`, `PUT /policies/rate/{policyName}` | PolicyRateEdit | Names can't contain spaces. Creates a dynamic policy. POST on a name configured in the GUI or CLI is refused (409) |
| `DELETE /policies/rate/{policyName}` | none | Dynamic (REST-created) policies only |
| `DELETE /policies/rate?policyId=` | none | Every dynamic policy with that ID |
| `POST`, `PUT /subscribers/{subscriberIp}` | SubscriberAttributes | |
| `DELETE /subscribers/{subscriberIp}` | none | REST-created subscribers only |
| `DELETE /subscribers?subscriberId=` | none | REST-created only. An empty ID deletes every subscriber without one |
| `POST`, `PUT /subscriberGroups/{subscriberGroupName}` | SubscriberMemberInfo | |
| `DELETE /subscriberGroups/{subscriberGroupName}` | none | |
| `POST`, `DELETE /subscriberGroups/{subscriberGroupName}/subscriberMembers/{subscriberIp}` | none | Add or remove one IP |
| `POST`, `DELETE /subscriberGroups/{subscriberGroupName}/subscriberIdMembers/{subscriberId}` | none | Add or remove one ID |

The bulk DELETEs' filter is optional, and the docs don't say what happens without it. Assume it deletes
everything.

**PolicyRateEdit:** `policyId` (may repeat across policies), `rateLimitDownlink`, `rateLimitUplink` and
`flowLimit` (null = no limit). Each rate limit has the fields in the Reads table; `congestionMgmt` is
downlink only.

**SubscriberAttributes:** `subscriberId`, `userName`, `callingStationId`, `nasId`, `nasIpAddress`,
`nasPort`, `policyRate`, `quota`, `subscriberBlock` and `subscriberGroups` (three at most).

**SubscriberMemberInfo:** `subscriberMembers`, `subscriberIdMembers`, `subscriberRanges`, `policyRate`,
`vlanIds` and `subscriberGroupType`.

**quota:** set `time` (epoch expiry) or add `timeRemaining` (seconds); set `volume` or add
`volumeIncrement` (kB). `time` and `volume` win if both forms are sent, and a PUT with null turns that
quota off. The subscriber is blocked when a quota runs out. `volumeConsumed` is read-only.
