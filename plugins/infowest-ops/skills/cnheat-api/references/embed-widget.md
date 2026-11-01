# cnHeat Embed widget: deep links for people without a cnHeat login

cnHeat 2.2+ has an **Embed** feature (bottom-left of the control panel, Admin or Write
permission): it mints a *token* that encapsulates a map configuration and serves the map UI at
`https://cnheat.airspan.com/cnheatwidget?token=<token>`. Cambium's "Embed Feature Guide"
(pmp-3666, Release 2.2) documents it for website lead capture; it also works as a **clickable map
link** from internal tools (Slack bots, CRMs), which is how InfoWest uses it. Everything below was
live-verified 2026-10-04 against the widget bundle and its API calls.

## How the token's domain whitelist really works

The token carries a comma-separated **domain whitelist**. The widget (a React SPA) decides which
domain to validate with, in this order:

1. `location.ancestorOrigins[0]` when it runs inside an iframe (the parent page's origin), else
2. `document.referrer` when it was navigated to from another page, else
3. its own host, `cnheat.airspan.com`.

It then calls `https://api.cnheat.airspan.com/api_settings/tile_auth?token=<t>&domain=<d>`
(and `/procruns`, `/towers` with the same two params). A whitelisted domain answers 200 in every
spelling (`n8n.example.com`, `https://n8n.example.com`, `https://n8n.example.com/`); anything else
is `403 {"message":"Invalid Domain.","status":"failure"}`, and the UI shows *"Note: Coverage
validation is unavailable at this time."*. Case 3 is rejected too, so the bare widget URL works
only for someone already logged in to that cnHeat project (then project permissions take over).

Consequences:

- **Reps need no cnHeat account** if the link they click is a page on a whitelisted domain that
  navigates to the widget (a bounce page with `location.replace()`, or a plain link). The browser
  sends `Referer: https://<your-host>/` and the widget validates with that.
- **The `cnheatwidget` URL itself is not shareable.** Pasted, bookmarked or opened from history it
  arrives with no referrer and fails validation for anyone not logged in. Share the bounce link.
- **Hosting the bounce page behind n8n needs a header override**: n8n stamps webhook HTML
  responses with `Content-Security-Policy: sandbox …`, which gives the page an opaque origin, so
  the browser sends no Referer at all (and an iframe parent reads as `null`). The Respond node
  cannot override that header; replace it per path at the reverse proxy (InfoWest: Traefik router
  on the n8n host, `n8n-cnheat-map`).
- **Don't iframe the widget from a cross-site page.** Beyond the origin problem above, the SPA
  makes unguarded `sessionStorage`/`localStorage` calls and white-screens under third-party
  storage restrictions. Navigate to it top-level instead.
- The widget's HTML shell answers **HTTP 404** for `/cnheatwidget` (SPA catch-all). That is
  normal; the status says nothing about the token.

## URL parameters that matter for a point link

From the guide, confirmed live:

| Param | Value | Note |
|---|---|---|
| `pointAnalysisLocation` | `lat,lon` or an address | Opens the Point Analysis dialog on load (per-AP signal at each install height). Requires **Point Analysis enabled** on the token (the "Disable Point Analysis" box unchecked), otherwise the param is ignored. **Keep the comma literal**: `%2C` also reaches the widget's address search and toasts "The provided search location is invalid." |
| `pointAnalysisUnit` | `ft` / `m` | |
| `pointAnalysisShowNA` | `true` | Show APs with no coverage in the dialog |
| `pointAnalysisSortOrder` | `distanceasc` … | Nearest AP first |
| `zoom` | 1–23 | 19 frames a single lot |
| `mapTypeButton` | `satellite` / `roadmap` | |
| `showAllPredictions` | `true` / `false` / `auto` | `true` draws every heatmap on load and is very slow on a large project (InfoWest standard: ~290 predictions); `auto` draws small projects only. The point dialog is a server query and works whatever is drawn |
| `heightReferenceButton`, `heightSlider`, `heightUnit` | `ground`/`clutter`, 0–80, `ft`/`m` | The height slider filters coverage *above* the value |
| `propagationButton` | `los` / `nlos` | |
| `signalSlider` | -40 … -100 | Heatmap cutoff |

Token-level settings worth getting right once: Web Lead Form **off** (it hides the height and
signal sliders and front-loads a form), Point Analysis **enabled**, Show All Predictions **auto**,
Map Nav enabled, whitelist = the host that serves the bounce page. One token per cnHeat project
(credentials and predictions are per project), so a multi-band operator needs one token per
product set; set each token's Signal Strength default to that band's qualifying threshold.

## Static prediction list

A token's "Include the Following Predictions" list is frozen at creation: predictions created
later are **not** added automatically (guide, Appendix A). Add new active APs to every token when
they go live, or the map silently lacks them while the API-side prequal still sees them.

A rebuild counts as "created later": delete + recreate (including the temp-name rename dance)
gives the prediction a new `id`, so it drops out of every token that listed the old one. After a
bulk rebuild (an RF re-model across a project), re-add the rebuilt predictions to that project's
token, and re-check its Signal Strength slider if the thresholds changed.

## Worked example

InfoWest's `cnHeat Map Embed` n8n workflow (`workflows-main/cnheat-map-embed` in the n8n repo)
serves `GET /webhook/cnheat-map?product=standard|cn60|cn28&lat=..&lon=..`, validates the query,
and bounces to the matching token with `pointAnalysisLocation`, feet, satellite, zoom 19. The
cnHeat Tool returns those URLs as `cnheat_map_url_<product>` and the SDI bot renders one per band.
