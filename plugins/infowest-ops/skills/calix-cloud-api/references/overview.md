# Calix Cloud API overview

## Auth

OAuth password grant (verified 2026-11-04):

```
POST https://api.calix.ai/v1/authentication/token
X-Calix-ClientID: <client id>
Content-Type: application/x-www-form-urlencoded

grant_type=password&client_secret=<secret>&username=<api user>&password=<password>
```

Returns `access_token` (valid 1799 s), `token_type`, `expires_in` and `refresh_token` (valid
two years). Refresh with `grant_type=refresh_token&client_secret=...&refresh_token=...`
(verified; returns a new refresh token too). Every API call sends `X-Calix-ClientID` and
`X-Calix-AccessToken` headers. Responses may be gzip-compressed.

`calixcloud.py` caches tokens per org in `~/.cache/infowest/calixcloud/<slug>-token.json`
(`%LOCALAPPDATA%` on Windows; owner-only on Linux/macOS), refreshes them, and falls back to
the password grant when the refresh token fails.

**`client_credentials` doesn't work for these APIs.** With the client ID in both the header
and the form body it does issue a token, but System Health, Service Insights and Subscriber
Service reject it with a 500 (`...accesstoken.Scopes message is not available...`): the
token carries no user, so no org or role. It's for the Partner Events API.

## Setting up an org (API user + app)

1. Register a dedicated My Calix account on the org's email domain with a real inbox
   (https://community.calix.com/s/newapiuser, or my.calix.com → Create Account; the
   registration form is `https://calix.my.salesforce-sites.com/SelfRegistration`, whose
   Next button is cut off when it's embedded in my.calix.com). Calix approves it and sends a
   welcome email to set the password. Log in to My Calix once (sets up 2FA; the API itself
   doesn't use 2FA).
2. A Calix Cloud org admin assigns that user the **APIUser** role (Administration → Users).
   It can take a while to take effect: calls answer 401 "User Unauthorized" until it does.
3. Signed in to developers.calix.com as that user, Add App. Leave Callback URL blank (it's
   only for three-legged OAuth). Tick only the API products needed: InfoWest's app has
   Calix Cloud System Health, Calix Cloud Service Insights and Subscriber Service (FFH's
   app answers on the same three). Self Service (speed tests, reboot) and ACS (device-op,
   factory reset) are left off on purpose.
4. Put the four values in `~/.config/infowest/.env` as `CALIX_<SLUG>_*`.

Separate apps (one for Claude Code, one for the iw-mcp Gateway) each get their own rate
budget and can be revoked independently.

## Errors

| Response | Meaning |
|---|---|
| 401 `User Unauthorized` | Token fine, but the user lacks the APIUser role (or it hasn't synced) |
| 401 `Invalid Client ID` | That API product isn't ticked on the app |
| 401 `Invalid Request` | Same, seen on Self Service paths |
| 400 `Missing required parameters` | Authorized; add the required query params |
| 404 `No device found with the given query filter!` | Authorized; that serial isn't a router in this org |
| 500 `...Scopes message is not available...` | A client_credentials token; use the password grant |
| 500 `An unexpected error occurred` | Seen on `/csc/insights/system/data` with no parameters |

## Limits and terms

- 4 requests/second per app by default, and a per-org 30/s limit. (Some endpoints were
  said to have 15-minute quotas; the bundled specs don't show any, so treat that as
  unverified.) Self Service speed tests: 3,000 a day per org.
- Every API product's terms allow "interactive" use and prohibit "mass reporting or data
  extraction". Per-subscriber lookups when someone asks fit; nightly fleet sweeps don't,
  pending Calix's written answer (InfoWest asked 2026-11-02).
- The `APIUser` role is all-or-nothing: no read-only version, no per-endpoint scoping.

## What isn't in the published API

Service Cloud's UI shows more than the API publishes: LAN/Ethernet port stats, client and
Wi-Fi history, mesh topology, QoE timeline with reboot events, event and system logs, DHCP
settings, ping/traceroute/latency tests, and the data behind the Service Cloud dashboards.
The web app calls unpublished `/csc/*` endpoints for these. Don't call them: they aren't
covered by the API terms and can change without notice. InfoWest asked Calix for API parity
in the 2026-10-29 brief.

Traffic Usage Insights (`/insights`) needs an Operations Cloud license; the Persona APIs
(bulk Wi-Fi experience exports) need a separate entitlement. Neither is licensed.
