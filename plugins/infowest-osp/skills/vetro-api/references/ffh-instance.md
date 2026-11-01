# FFH Instance (Fiber Fast Homes)

Live-discovered facts, 2026-08-25, via read-only queries (FFH personal token). Used by the BDC
filing pipeline in the `ffh-bdc` repo on git.infowest.dev — see that repo's CLAUDE.md for filing specifics.

## Access

- Token: `FFH_VETRO_API_TOKEN` in `~/.config/infowest/.env` (older setups: the ffh-bdc repo's
  `.env`). **Not** `$VETRO_API_TOKEN`
  (that's InfoWest's, and wins if it's exported in your shell). Same `api.vetro.io` base — the token alone selects
  the instance. Sanity-check after connecting: FFH has 48 layers; InfoWest has ~140.
- Read-only use only so far (BDC filings). No write operations tested on this instance.

## Layers (48 total)

Route/plant layers used for BDC buffers:

| Layer | ID | Note |
|-------|----|------|
| Backbone | 14 | Same ID as InfoWest — coincidence, don't rely on it |
| Lateral | 15 | Same ID as InfoWest |
| Drop | 17 | Same ID as InfoWest |
| Duct | 654 | **InfoWest's Duct is 40** — the ID that proves label-based discovery is mandatory |

Feature counts at first pull (2026-08-25): backbone 619, lateral 1,430, drop 12,592, duct 14,312
(28,953 total across 59 plans). Ducts mirror the retired OSPInsight routes 1:1.

## Projects and Plans

16 projects / 63 plans (2026-08-25). Projects are state-metro coded: `CA-SOC`, `CO-FRR`,
`FL-JAX`, `FL-KSM`, `FL-ORL`, `FL-PMC`, `GA-SAV`, `NC-CLT`, `NC-CST`, `TN-NSH`, `TX-AUS`,
`TX-DFW`, `VA-NOV`, plus `Global`, `Support Project`, `VETRO Demonstration Project`.
Plans carry subdivision names (e.g. `Arborwood`, `Beacon Lake`).

`GET /v3/plans` response shape: `{"projects": [...], "plans": [...]}`. Project keys:
`id, label, created_time, last_edited_time`. Plan keys add `project_id, phase_id, tags`.

Gotchas:

- **`VETRO Demo Plan` and `Support Plan` contain junk geometry in Wisconsin** (736 and 10 route
  features respectively) — exclude from any real-world analysis or they mint phantom coverage.
- **No `* F1*` plans exist** (unlike the OSPInsight era). Inter-project fiber feeds are plans like
  `FL-ORL Backbone` / `NC-CLT Backbone`.
- **`Canebrake`** (plan id 220, project 130 / TN-NSH): divested 2026, still in Vetro, zero route
  features. Must never generate FCC availability.
- **No Arizona plans** — FFH's Arizona City footprint has no geometry in Vetro (BDC uses a
  prior-filing backfill for it).
- Plan-name spelling is inconsistent and load-bearing for exact-match lookups: `Dunns Crossing`
  (no apostrophe) vs `Dunn's Crossing 4`; `Saul's Ranch PH 1` / `Saul's Ranch - PH. 2` /
  `Saul's Ranch - PH. 3`.

## API behavior confirmed on this instance

- `GET /v3/features/query` paging with `order=vetro_id:ASC`, `limit=1000`, ~1s between pages works
  identically to InfoWest (second instance confirming it as the universal transport).
- Auth header is `token:` (bare), same as everywhere.
