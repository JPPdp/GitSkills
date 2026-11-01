# Plume Cloud API overview

Sources: Plume Partner Support knowledge base (partnersupport.plume.com, "Getting Started with
APIs" and the per-endpoint "- API" articles; partner login required) and the live Gamma spec,
read and verified 2026-11-10.

## Clouds and hosts

Plume runs separate clouds. FFH is on **Gamma** (us-west-2): the token's audience is
`api://m2m_gamma_usw2_prod`. The API host is `piranha-gamma.prod.us-west-2.aws.plumenet.io`
(`/api/*`), and the authenticated Swagger is at `/explorer/swagger.json`. Plume's articles
always write the host as "URL-Provided-by-Plume". A customer, its IDs and its nodes exist on
one cloud only.

## Auth: M2M (OAuth 2.0 client credentials via Okta)

1. A Plume Portal **SuperAdmin** generates the credential: Configuration > API Token
   Generation > Add app. They give it an app name and a token validation period between 5
   and 1440 minutes.
2. The summary screen shows three values, **once**:
   - the Authorization Token URL: `https://external.sso.plume.com/oauth2/<cloudId>/v1/token`
   - the Authorization Header: `Basic <base64 clientId:clientSecret>`
   - the Scope: `partnerId:<FFH partner id> role:partnerIdAdmin`

   Put them in `~/.config/infowest/.env` as `PLUME_FFH_TOKEN_URL`, `PLUME_FFH_AUTH_HEADER`
   and `PLUME_FFH_SCOPE`, and store the header in the password vault as well.
3. To get a bearer token, `POST` the token URL with that header,
   `grant_type=client_credentials` and the scope (form-encoded). The response has
   `access_token` and `expires_in` (seconds).
4. Send `Authorization: Bearer <token>` on API calls.

**Lifetimes.** The Portal credential lasts until someone deletes or refreshes the app in the
Portal, which is the way to revoke it if it leaks. The 1440 minutes is the lifetime of each
bearer token, not of the credential. The token lifetime is set per app in the Portal, from 5
minutes to 24 hours; Plume recommends 15–30 minutes for automated tools, since tokens are
checked statelessly and a short lifetime is the practical way to make a leaked token
expire. `plume.py` caches the bearer in
`infowest/plume/ffh-token.json` under the user cache dir (`$XDG_CACHE_HOME`, else `~/.cache`;
`%LOCALAPPDATA%` on Windows), renews it 60 s before expiry, and mints a new one on a 401. On
Linux and macOS the file is owner-only (mode 600); Windows ignores that mode, so there the
protection is the per-user profile directory.

**Token errors** come from Okta as `{error, error_description}`:

| Error | Cause |
|---|---|
| `invalid_client` | bad header |
| `invalid_scope` | wrong scope |
| `invalid_grant` / `unsupported_grant_type` | `grant_type` isn't `client_credentials` |
| `invalid_request` | malformed request |

`/v1/introspect` on the same base URL reports whether a token is still active.

**Role.** `partnerIdAdmin` (GroupAdmin) has full read/write access to FFH and its child
partners. There is no read-only M2M role. Plume's legacy tokens (`POST /api/Customers/login`,
email and password, no `Bearer` prefix, 14-day default TTL) can be `GroupSupport`, which is
read-only plus support tools.

**Plume Support confirmed, 2026-11-11 (case 00391639):**
- Portal M2M offers only `partnerIdAdmin` (and `uprise:oktaM2M`). There's no M2M read-only
  role.
- M2M credentials can't be bound to source IPs.
- A partner can have several M2M apps (Plume thinks up to 10), each revocable on its own.
  Give each integration its own app.
- Calls are logged per client ID, but there's no audit dashboard; request logs through
  Support.

**Plume Support follow-up, 2026-11-19 (same case):**
- **Logs:** there's no regular feed or export of API logs. On request, Support can review the
  calls for one client ID and time window. Plume recommends logging each call on our side
  (time, endpoint, status, and an `X-Request-Id` header) to match against theirs.
- **Rotating a secret:** each M2M app holds one secret at a time. To rotate without
  downtime, create a second app, switch the integration to it, check it works, then delete
  the old app.
- **Roadmap:** a read-only M2M role and IP allowlisting for M2M credentials are both planned.
  Until then, use a dedicated app per read-only tool.

## Contacting Plume Support

Case 00391639 closed on 2026-12-01. New tickets go through the **Partner Support (JSM)**
tile in the Partner Portal, which uses the same Partner Portal login (Plume announced it
2026-12-04). It's available now, once a Partner Portal admin turns the tile on under Team
Configurations. The support account is created the first time someone opens the tile and
can take up to 24 hours to activate, so open it a day before you need it. Email to
partnersupport@plume.com keeps working alongside the tile until about January 2027; after
that, use the tile.

Contract questions don't go to Support: whether FFH's contract covers a feature such as App
QoE is for FFH's Plume CSM, and turning it on goes through the TAM and account executive
(see the App QoE section of the cheat sheet).

## Rate limits

- **WAF:** 2000 calls per 5 minutes per **source IP** per cloud (not per client ID; Plume
  Support, 2026-11-19), so every tool behind the same outbound IP shares it. Past that,
  calls get HTTP **403** (an HTML body, not JSON) until the window rolls. Plume recommends at most 6 requests a
  second; the CLI spaces calls 0.2 s apart.
- **"Data mining" limit:** 50 calls a minute per IP, each, on `POST /Customers`,
  `POST /Customers/login`, `GET /Customers/exists`, `POST /Customers/reset` and
  `POST /Customers/resendEmailVerification`. Over it, the IP is blocked for 2 minutes with a
  **429**.
- **Token endpoint:** Okta limits token requests per minute on its own. Cache the token for
  its lifetime (`plume.py` does) rather than minting one per call.
- **Claim lock:** for one customer, only one of these can run at a time:
  - claim node (`POST …/nodes`)
  - unclaim one or all nodes (`DELETE …/nodes[/id]`)
  - delete location
  - delete customer

  A second call while one is in flight gets a **429**.

## Errors

API errors are `{"error": {"statusCode", "status", "name", "message", "code"}}`. Status
codes:
- **401** `AUTHORIZATION_REQUIRED`: a bad or expired token, or a resource or feature the
  role can't reach.
- **403**: the resource belongs to another partner, or the WAF blocked the IP.
- **404**: the customer, location or node doesn't exist.
- **422**: validation failed.

Plume's "API error codes" article lists the `CUSnnnnn` codes. For example:
- `CUS00001`: claiming a node without a partner ID.
- `CUS00002`: more than 29 Wi-Fi keys.
- `CUS00003`: an invalid email, MAC, IP or port.
- `CUS00004`: the email is already in use.

## Data model

- **Customer** (`id`, `accountId`, `name`, `email`). The first location ("Home") is created
  automatically.
- **Location** (`id`, `serviceId`): the Wi-Fi network config, nodes, devices and service
  level all hang off it.
- **Node**: the gateway or a pod, keyed by serial.
- **Device**: a client, keyed by MAC.

`accountId` is free text that defaults to a UUID. ISPs are meant to set it to their CRM
account ID. Set it on the **customer** (`PATCH /Customers/{id}`); its locations follow, and
nodes inherit it from the location they're claimed to (Plume Support, 2026-11-11). FFH
customers with it: 757 before and 1,770 of 3,905 (45%) after the verified 2026-11-10
backfill. It can also be set when the customer is created.

Changing it doesn't affect Plume's billing or licensing (those use partner ID, customer and
location IDs and node serials), Wi-Fi optimization or report metrics. Frontline shows it on
the subscriber header and can search by it, and Portal and Panorama reports include it for
cross-referencing (Plume Support, 2026-11-19). It must be unique within FFH; see the cheat
sheet for format rules.

## Panorama reports (separate API)

For fleet-wide data, use Panorama instead of looping over customers:
- **Request:** `GET https://panorama-global-prod-api.data.plumenet.io/panorama/partner/<partnerId>/download/<category>`,
  where `<category>` is `onboarding_report` or `Operational_data_report`.
- **Polling:** call it every 30 s while the status is `QUEUED` or `GENERATING`. At
  `COMPLETED`, it returns S3 `downloadUrls` for zip files. On `ERROR`, retry once with
  `?forceRetry=true`.
- **Auth:** Panorama does **not** accept the M2M token. It needs a Panorama user (a dedicated
  non-MFA Portal user) logging in through Okta; Plume's Postman collection shows how.
  `plume.py` doesn't support Panorama yet. Plume says the reports are available only if FFH's
  package includes Panorama/Haystack. They're also Plume's suggested bulk export of
  customers, locations and serials.

## Webhooks and release notes

- **Webhooks:** Plume can push events by outbound partner webhook. Real-time gateway and pod
  offline events come through **Plume Signal**, which FFH's TAM (Plume's account manager)
  registers against an HTTPS endpoint FFH provides.
- **Release notes:** API changes and deprecations are published in the Partner Portal under
  Resource Center > Cloud & API Release Notes. Check them before refreshing the spec.
- **Reference:** the host's `/explorer/swagger.json` is the live spec for our cloud, and its
  `info.version` shows when it changes. Some of its endpoints need admin scopes FFH
  doesn't have. Plume's curated partner docs are in the Partner Portal under Resource Center >
  API Documentation. Where Support's advice and the live spec disagree, test against the API
  (Support's 2026-11-19 singular paths, for example, don't exist).
- **`/gateway/*` paths** in the spec are internal service routes. Don't use them.

## Refreshing the spec

The CLI can't do this offline, because the spec sits behind the same auth as the API:

```bash
python3 scripts/plume.py spec -o references/specs/plume-gamma-customer.json
python3 scripts/gen_path_index.py
```

Then commit both files. Plume releases often (1.166.0 as of 2026-11-10).
