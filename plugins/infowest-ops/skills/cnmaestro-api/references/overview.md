# cnMaestro API overview

Reference for auth, pagination, families, and response envelopes. Read this when working with cnMaestro endpoints — most of these details are absent from or only hinted at in the OpenAPI spec.

## InfoWest instance map

InfoWest runs four separate cnMaestro instances. Each has its own OAuth credentials; tokens are not portable across instances.

| Slug      | Host                          | Env  | Holds                                                              |
|-----------|-------------------------------|------|--------------------------------------------------------------------|
| `main`    | `cnmaestro.infowest.com`      | prod | PMP 450 3/5 GHz, ePMP 4500 5 GHz / 4600 6 GHz, cnWave 28 GHz 5G-NR (BTS + CPE), some cnMatrix |
| `cnwave60`| `cnwave.infowest.com`         | prod | cnWave 60 GHz Terragraph (DN + CN)                                 |
| `wifi`    | `cnwifi.infowest.com`         | prod | Enterprise managed Wi-Fi (cnPilot), some cnMatrix                  |
| `dev`     | `cnwave28.infowest.com`       | dev  | Dev sandbox. Safe to break.                                         |

The source of truth is the `INSTANCES` table in `scripts/cnm.py` (plus any `CNMAESTRO_<SLUG>_URL` override in the env file). Run `cnm.py instances` for the live view (URLs + credential status).

Family-to-instance routing for live queries:

- `pmp450`, `epmp`, `cnwave28` → `main`
- `cnwave60` → `cnwave60`
- `cnpilot` → `wifi`
- `cnmatrix` → `main` *or* `wifi` (depends on which group the switch was added to — ask if unclear)


## Auth (OAuth 2.0 client credentials)

cnMaestro accepts only client-credentials grants. There is no user-password flow. Each instance issues and validates its own tokens — a token from `main` will not authenticate against `cnwave60`.

```
POST  /api/v2/access/token
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded
Body: grant_type=client_credentials
```

Response:
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

Use the token as `Authorization: Bearer <access_token>` on every subsequent call. Tokens are not refreshable — request a new one when nearing expiry. Cache in memory only, never on disk.

For long-running clients, request a new token at ~50 minutes. Don't try to predict the exact expiry; clock skew between the client and cnMaestro X is real.

On-prem cnMaestro X often has a self-signed cert. If you control the trust store, install the cert there. Otherwise, disable verification at the boundary of the call (`verify=False` in requests, `httpx.AsyncClient(verify=False)`, `-k` in curl) but log a clear warning so it isn't forgotten in production.

## Pagination

List endpoints accept `limit` and `offset` query parameters and return:

```json
{
  "data": [...],
  "paging": {
    "offset": 0,
    "limit": 100,
    "total": 437,
    "next_continuation_token": null
  }
}
```

Two flavors exist:

1. **Offset/limit** (most endpoints). Increment `offset += limit` until `offset >= total`.
2. **Continuation token** (some bulk endpoints, especially events/alarms). If `paging.next_continuation_token` is non-null, pass it as `continuation_token=<value>` on the next call and ignore `offset`.

Defensive code should check for `next_continuation_token` first, then fall back to offset math. The CLI helper does this automatically with `--all`.

Default `limit` varies by endpoint; assume 100 if unset. The maximum supported limit is usually 100 — going higher silently caps.

This includes `/devices/{mac}/performance`, which looks like a single-device call but pages exactly like a list: 100 rows per page with `paging.total` (a 14-day hourly window on an AP was `total: 337` over four pages, `main` 2026-10-09). One unpaged GET returns the first 100 rows — the oldest ~4 days — and nothing flags the truncation, so loop on `offset` (or `cnm.py --all`) for any window longer than a few days.

## Common query parameters

- `fields` — comma-separated list of fields to include in the response. Useful for reducing payload size and JSON parsing time when polling at scale. Field names are case-sensitive and family-specific.
- `start_time` / `stop_time` — required on the `/performance` endpoints. ISO-8601 strings only: epoch seconds are rejected with 422 `Invalid start_time` (verified 2026-09-13, 5.2.0). A timestamp with no zone designator is read as **UTC**, not server-local, so a window built from local wall-clock time silently lands six hours in the past — always send `Z` or an explicit offset. Response `timestamp`s come back in the server's zone (`-06:00`). A 14-day hourly window works (paged — see Pagination); the spec states no range cap, so confirm anything longer against the instance before relying on it.
- `msp` — only used in MSP-mode cnMaestro deployments. Ignore for single-tenant installs.

## Family taxonomy

cnMaestro normalizes Cambium hardware into broad families, but the response shapes differ. The user-facing names you'll see in this codebase:

| Family    | Aliases / notes                                  | Typical role values     |
|-----------|--------------------------------------------------|-------------------------|
| `pmp450`  | PMP, PMP 450, 450i, 450m. API `type` is `pmp`.   | `ap`, `sm`              |
| `epmp`    | ePMP 1000/2000/3000/4500/4600. API `type` is `epmp`. | `ap`, `sm`, `mp`    |
| `cnwave28`| 28 GHz cnWave (cn28 / cnWave 5G). **API `type` is the literal `cnWave 5G Fixed`** (quote it: `--params "type=cnWave 5G Fixed"`); products are `cnWave 5G Fixed B1000` (base station) and `C100` (CPE). | `bts`, `cpe` — not `ap`/`sm` |
| `cnwave60`| 60 GHz cnWave / Terragraph                       | `DN` (distribution node), `CN` (client node) — uppercase in `mode` |
| `cnmatrix`| Switches                                          | `sw`                    |
| `cnpilot`| Wi-Fi APs (Enterprise + Home)                    | `ap`                    |
| `cnreach`| Industrial 900 MHz                                | `ap`, `sm`              |

The full `type` enum lives in `yaml/schemas/v2/common/parameters.yaml` (`deviceType`). The internal slugs above are for routing between instances; the API never sees them.

When the user mentions "cn28", they mean cnwave28. When they say "cnHeat", that's a separate Cambium product (LOS planning) — different API surface.

For cnwave60 / Terragraph, the link-level data ("links") is often more useful than per-device stats because the mesh topology is the unit of analysis.

## Response envelope

Standard list response:

```json
{
  "data": [ { ... }, { ... } ],
  "paging": { ... }
}
```

Single-resource responses use the **same list envelope** — `GET /devices/{mac}` and `GET /devices/{mac}/statistics` return `data` as a one-element list, not an object (verified 2026-09-13 on 5.2.0, `main` and `cnwave60`; InfoWest's production code has always read `data[0]`):

```json
{
  "data": [ { ... } ]
}
```

Error response:

```json
{
  "error": {
    "code": "...",
    "message": "..."
  }
}
```

5xx responses sometimes return HTML from the front-door nginx instead of JSON — surface those distinctly so they don't get mistaken for API errors.

## Common endpoints by use case

- **Fleet inventory:** `GET /devices?limit=100&offset=0` paginated. Use `fields` to trim.
- **One device snapshot:** `GET /devices/{mac}` and `GET /devices/{mac}/statistics`.
- **Time-series telemetry:** `GET /devices/{mac}/performance?start_time=...&stop_time=...`. Required times.
- **Sites / Towers / Networks:** `GET /networks`, then `GET /networks/{nid}/sites` and `GET /networks/{nid}/towers` — inventory of the deployment context. There is no top-level `/sites` or `/towers`.
- **Alarms / Events:** `GET /alarms`, `GET /events`. Continuation-token paged.
- **Action endpoints:** `POST /devices/{mac}/reboot|ping|cli|traceroute|pull_config` — destructive, confirm with user before running.
- **Performance at the link level (cnwave60):** `GET /cnwave60/networks/{nid}/links/statistics`.

## Rate limiting and throttling

cnMaestro X does not enforce a hard rate limit, but the platform has finite capacity and can hand back 5xx under load. Be a good citizen:

- Cap concurrency at ~8 connections (`httpx.Limits(max_connections=8)`).
- Retry on `429` and `5xx` with exponential backoff (tenacity is the usual choice).
- Respect `Retry-After` if present.
- Don't poll the same endpoint more than once every 5 minutes per device; the underlying data updates on similar cadence.

## When the spec disagrees with reality

The OpenAPI spec is generated from internal Cambium definitions and lags real cnMaestro behavior. If a response includes fields the spec doesn't document, treat the response as authoritative. Capture a real payload to `tests/fixtures/` (or equivalent) before writing typed code — that's the reliable source of truth for field names and presence per family.
