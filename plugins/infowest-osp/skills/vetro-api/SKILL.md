---
name: vetro-api
description: >-
  Vetro FiberMap REST API reference and migration playbook, with live facts for InfoWest's and Fiber
  Fast Homes' Vetro instances. Use whenever the user mentions Vetro, FiberMap, or vetro.io:
  features, plans, projects, changesets, exports, webhooks, bulk import, parent-child equipment,
  splicing, or upload errors (400, 429). Also for InfoWest fiber tasks that don't name Vetro: fiber
  availability, Z-Manager zones, Vetro-to-SDI sync, BSL/BEAD layers, footage or homes-passed
  reports, KMZ/shapefile import, drop QC, BlackRock conduit reporting, naming or renaming
  features/circuits in a plan (feature naming scheme, circuit IDs). NOT for general GIS work
  without Vetro.
---

# Vetro FiberMap API

REST API for managing fiber network data in Vetro FiberMap. Version 3.1.0.

- **Base URL:** `https://api.vetro.io`
- **Auth:** API key in the `token` request header
- **Regional endpoints:** US (`fibermap.vetro.io`), EU (`fibermap.uk.vetro.io`), ZA (`fibermap.za.vetro.io`)

## InfoWest Instance

For any work against InfoWest's Vetro, read [references/infowest-instance.md](references/infowest-instance.md) FIRST — it has the live-discovered project IDs, layer catalog (141 layers, incl. all 13 polygon layers with attributes and the BEAD/BSL layers), lifecycle status IDs, and per-layer required attributes with permitted values. Key facts: production instance only (no sandbox), 34 projects / ~1,600 plans, `Build` is a required attribute on most network layers, cables require `Fiber Capacity` (enumerated, no default), and equipment port counts are enumerated. Layer 58 (Customer Records) holds customer PII — keep it out of logs and examples.

For integration work — syncing Vetro to **iw-sdi**, building **n8n MCP connectors**, fiber-availability lookups (**Z-Manager zones**, layer 44), Sonar/ClickUp sync, or format bridging (shapefile/KMZ/CAD↔Vetro) — read [references/infowest-integrations.md](references/infowest-integrations.md). It documents the team's real workflows, the proven Laravel nightly-export pattern (from InfoWest's internal reporting app), and the pain points to design around (huge GeoJSON payloads, metered exports, layer-ID drift, change-managed writes).

For the **SDI re-implementation of the legacy apps** (reporting, geochecker, selfservice), read [references/legacy-apps.md](references/legacy-apps.md) — a rebuild-level spec of their Vetro logic: the geochecker API contracts, fiber-stats/churn pipeline, exact status strings and layer quirks, DB schemas, and the known defects not to carry forward.

For **recurring jobs** — the drop endpoint audit (bundled script: `scripts/drop_endpoint_audit.py`) or BlackRock conduit reporting — read [references/recurring-workflows.md](references/recurring-workflows.md): the settled decisions are encoded there, don't re-derive them. For **naming or renaming features or circuits** in a plan, read [references/feature-naming.md](references/feature-naming.md) and use its scripts. For **UI-only techniques** (print-resolution map export, marker/legend overlays), read [references/ui-workarounds.md](references/ui-workarounds.md).

The "Production Gotchas" below were battle-tested on a **different** Vetro instance. Generic API behaviors (batch sizing, rate limits, changeset permissions, two-phase upload) likely transfer; instance-specific facts (exact layer IDs, parent-child combos) must be verified against InfoWest before relying on them.

## FFH Instance (Fiber Fast Homes)

InfoWest also maintains a second instance: **Fiber Fast Homes' Vetro** (BDC filing pipeline in the `ffh-bdc` repo on git.infowest.dev). Read [references/ffh-instance.md](references/ffh-instance.md) for its layer IDs, project/plan structure, and gotchas. Its token is `FFH_VETRO_API_TOKEN` in `~/.config/infowest/.env` (older setups: that repo's `.env`) — **never `$VETRO_API_TOKEN`, which is InfoWest's** (see Authentication). Both instances share `api.vetro.io`; only the token selects the instance.

## Authentication

Tokens live in `~/.config/infowest/.env`, the shared InfoWest skill env file (see `.env.sample`;
exported vars win): `VETRO_API_TOKEN` for **InfoWest**, `FFH_VETRO_API_TOKEN` for **FFH**.
**Never source that file** — the secret-read guard blocks any Bash command that reads it, and it
isn't valid shell anyway (it's parsed by the CLIs' Python loader). For feature reads use the
bundled read-only CLI, which loads the token itself and never prints it:

```bash
python3 scripts/vetro_query.py --layer 44 --filter 'Status="Coming Soon"' --all --summary
python3 scripts/vetro_query.py --layer 26 --filter 'Address~="100 Main"' --limit 20   # GeoJSON
python3 scripts/vetro_query.py --token-var FFH_VETRO_API_TOKEN --layer 654 --limit 5    # FFH
python3 scripts/vetro_query.py --layer 26 --layer 17 --filter 'ID~="ACME"' --summary     # a business by name
```

To find a business, search `ID` on Service Location (26) and Drop (17): commercial features are named
`SL-<BUSINESS> ...` / `DR-<BUSINESS>(...)` and often have no `Address` at all. `ID~=` on those two
layers returns in seconds; a `Name~=`/`Address~=` sweep across many layers can run for minutes. Run
each layer as its own call under a `timeout` if you do sweep. To find which cabinet feeds a location,
see "Tracing a location to its cabinet" in [references/recurring-workflows.md](references/recurring-workflows.md).

It wraps `GET /v3/features/query` (`--layer`/`--plan` repeatable, `--all` pages per the transport
notes below). For calls it doesn't cover, use the variable if it's already exported in the shell;
otherwise give the user the command to run themselves with `!`. Never print, log, or read the
token's value — if it's set in neither the shell nor the env file, ask the user.

**Multi-instance trap (bit us 2026-08-25)**: tokens are instance-bound, and the API base URL is
the same for every instance — a valid token quietly returns the *wrong instance's* data with 200s.
If `$VETRO_API_TOKEN` (InfoWest's) is exported in your shell, Python's `load_dotenv()` does NOT
override it, so a project `.env` reusing that name silently loses. Name per-instance
tokens distinctly (FFH uses `FFH_VETRO_API_TOKEN`). Before any bulk work, sanity-check which
instance you're on: InfoWest ≈ 140 layers / Duct = 40; FFH = 48 layers / Duct = 654.

```bash
curl -X GET 'https://api.vetro.io/v3/features/query' \
  -H "token: $VETRO_API_TOKEN"
```

Token types:
- **Personal tokens**: Created in Developer Portal > Tokens tab. Tied to user identity. Stricter rate limits.
- **Automation tokens**: For partner integrations. Customer creates, partner uses. Higher rate limits.

Tokens go in the `token` header (not `Authorization`). Tokens must not be shared with unauthorized parties.

**Known limitations of InfoWest's current token/API** (details in [references/infowest-instance.md](references/infowest-instance.md)): Address Genius endpoints 403 (missing `PUBLIC ADDRESS GENIUS ACCESS`) — use `filter=Address~="..."` feature queries instead; labor and material templates are readable (`GET /v3/features/templates/{labor,material}`) but there is no create/update endpoint — entry is manual in the UI; raw splice export is blocked, but provisioned strand assignments are readable through `/v3/network/*` (see [references/connectivity.md](references/connectivity.md)).

**Developer Portal**: Customer-only, not public. Available at `app.vetro.io/integrations` after purchase/onboarding. No separate sandbox/staging environment exists. Work on the real instance using test Plans, validate, then keep or delete.

## Endpoint Summary

### Read Endpoints (28)

| Method | Path | Purpose | Rate Limit |
|--------|------|---------|------------|
| `GET` | `/v3/plans` | List projects and plans | -- |
| `GET` | `/v3/plans/{plan_id}/details` | Plan details with feature counts | medium |
| `GET` | `/v3/plans/phases` | List all phases | medium |
| `GET` | `/v3/plans/tags` | List all tags | medium |
| `GET` | `/v3/features/query` | Query features with filters | medium |
| `GET` | `/v3/layers` | List layers and attribute schemas | medium |
| `GET` | `/v3/lifecycle` | Get statuses, phases, lifecycle types | medium |
| `GET` | `/v3/settings` | Organization unit/currency settings | medium |
| `GET` | `/v3/export/layer/{layer_id}` | Export a layer | low |
| `GET` | `/v3/export/plan/{plan_id}` | Export a plan | low |
| `GET` | `/v3/export/{export_id}` | Poll export status | medium |
| `POST` | `/v3/network/circuit_details` | Fiber circuit/connectivity details | medium |
| `POST` | `/v3/address_genius/*` | Address lookups (4 endpoints) | medium |
| `GET` | `/v3/features/templates/labor` | List labor templates (paged `limit`/`offset`) | -- |
| `GET` | `/v3/features/templates/material` | List material templates (paged `limit`/`offset`) | -- |
| `GET` | `/v3/features/templates/{labor,material}/{ids}` | Get templates by ID | -- |
| `GET` | `/v3/features/templates/{equipment,duct}` | Design Library templates (+ `/build`) | -- |

### Write Endpoints (10)

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/v3/plans` | Create plan |
| `PATCH` | `/v3/plans/{plan_id}` | Update plan |
| `DELETE` | `/v3/plans/{plan_id}` | Delete plan |
| `POST` | `/v3/projects` | Create project |
| `PATCH` | `/v3/projects/{project_id}` | Rename project |
| `DELETE` | `/v3/projects/{project_id}` | Delete project |
| `POST` | `/v3/features` | Create features (array) |
| `PATCH` | `/v3/features` | Update features |
| `POST` | `/v3/features/delete` | Delete features (POST, not DELETE) |
| `POST` | `/v3/changeset` | Batch mutations (up to 1000 ops) |

## Key Concepts

### Data Hierarchy

**Project > Plan > Features**. Features belong to a Plan and a Layer. Equipment features use `parent_vetro_id` with null geometry.

### Feature Structure

Every feature requires `geometry` (GeoJSON or null), `x-vetro` (plan_id, layer_id), and `properties` (layer-specific attributes).

```json
{
  "type": "Feature",
  "geometry": {"type": "Point", "coordinates": [-81.5, 30.2]},
  "x-vetro": {"plan_id": 12, "layer_id": 14, "status_id": 2},
  "properties": {"Name": "HH-001", "Material": "Concrete"}
}
```

Equipment (splitters, splice closures, OLTs) uses null geometry with `parent_vetro_id`:

```json
{
  "type": "Feature",
  "geometry": null,
  "x-vetro": {"plan_id": 12, "layer_id": 20, "parent_vetro_id": "parent-uuid"},
  "properties": {"Splitter Configuration": "1:8"}
}
```

### Changesets (Batch Operations)

The changeset endpoint (`POST /v3/changeset`) supports complex batch operations with 7 action types, up to 1000 operations per request, and placeholder IDs for intra-batch parent-child references.

**Important**: `?apply=true` requires the APPLY CHANGESET permission, which many tokens lack. Without this permission the param is **silently ignored** -- the changeset is created in "Open" state and must be manually approved in the Vetro UI Change Management panel. **For bulk feature creation, prefer `POST /v3/features` instead** (see below). **For connectivity/splicing, changesets are the only option** -- use `Connection Change` actions.

Action types: `Feature Create`, `Feature Delete`, `Attribute Change`, `Geometry Change`, `Connection Change`, `Bulk Attribute Change`, `Instruction`.

#### Connection Change (Strand-Level Splicing)

The `Connection Change` action creates strand-level fiber connections between cables and/or equipment. This is the **only API mechanism** for creating fiber connectivity in Vetro.

```json
{
  "type": "Connection Change",
  "payload": {
    "from": {
      "type": "cable",
      "vetro_id": "cable-uuid",
      "enclosure_vetro_id": "splice-closure-uuid"
    },
    "to": {
      "type": "cable",
      "vetro_id": "other-cable-uuid",
      "enclosure_vetro_id": "splice-closure-uuid"
    },
    "connections": {
      "create": [[16, 1], [17, 2], [18, 3]],
      "delete": []
    }
  }
}
```

**Interface types for `from` and `to`:**
- **CableInterfaceSide**: `{"type": "cable", "vetro_id": "...", "enclosure_vetro_id": "..."}`
- **EquipmentInterfaceSide**: `{"type": "equipment", "vetro_id": "...", "side": "a"|"b"}`

`connections.create` takes `[from_strand, to_strand]` pairs. `connections.delete` is required (use `[]` if not deleting). See [references/connectivity.md](references/connectivity.md) for full schema details.

Key changeset details:
- Response is always 201 with `package_id` and `message`
- If apply fails, status is "Open" with error in message; changeset is still created
- Max 1000 changes per request
- Placeholder IDs (`placeholder_vetro_id`) allow parent-child references within the same changeset

### POST /v3/features (Preferred for Bulk Import)

`POST /v3/features` is the recommended approach for bulk data import. Unlike changesets, it works with standard write permissions and returns created features with `vetro_id` UUIDs directly in the response (order matches request order).

```json
POST /v3/features
{
  "features": [
    {
      "type": "Feature",
      "geometry": {"type": "Point", "coordinates": [-81.5, 30.2]},
      "x-vetro": {"plan_id": 12, "layer_id": 14},
      "properties": {"Name": "HH-001"}
    }
  ],
  "unit": "imperial"
}
```

Response: array of `VetroFeature` objects with `x-vetro.vetro_id` assigned. Use these IDs for subsequent equipment uploads as `parent_vetro_id`.

### Discovery Workflow

Before creating features, discover the target environment:

1. `GET /v3/layers` to find layer IDs and their `available_attributes`
2. `GET /v3/lifecycle` to map status labels to `status_id` values
3. `GET /v3/plans` to find existing projects/plans or create new ones

### Exports (Async)

Exports are three-step: initiate, poll, download.

1. `GET /v3/export/plan/{plan_id}?format=geojson` returns `export_id`
2. Poll `GET /v3/export/{export_id}` until `status === "COMPLETE"`
3. Download from `download_url` (pre-signed S3 URL with TTL)

Formats: `geojson`, `csv`, `csvgeom`, `shp`, `gpkg`, `dxf`, `kmz`, `vetro`.

Layer exports (`/v3/export/layer/{id}`) can return `download_url` directly in the initiate response — InfoWest's Laravel app relies on this (brief sleep, then fetch; see references/infowest-integrations.md). Handle both shapes: use `download_url` if present, otherwise poll the `export_id`. The download is a ZIP with a Vetro-generated inner filename.

## Rate Limits

| Tier | Applies To |
|------|------------|
| `low` | Export initiation endpoints |
| `medium` | Most read endpoints, changeset, circuit details |
| Not specified | Feature write endpoints (create, update, delete) |

**MEASURED on InfoWest's instance (2026-08-13, InfoWest token): the `low` tier allows ~1 export initiation per HOUR per token.** Not a burst limit — 19s, 90s, and 30-min gaps between layer-export initiations all 429'd (executions 746544/746582/746685); ~70-75-min spacing succeeds reliably. A multi-layer nightly export cannot loop layers in one run; design around it. Budget one initiation/hour when sequencing supervised runs, and retry a 429'd initiation no sooner than 30-60 min. (InfoWest's nightly syncs no longer hit this: both migrated to the unmetered `GET /v3/features/query` transport on 2026-08-22 — see the section below. The one-layer-per-night rotation the old `vetro-plant-sdi-sync` used to dodge this limit is retired.)

## `GET /v3/features/query` as a bulk transport (MEASURED 2026-08-22, InfoWest instance, full-corpus pulls)

InfoWest's nightly Vetro→SDI syncs (`vetro-sdi-sync-query` zone layer 44, `vetro-plant-sdi-sync-query` all four plant layers) cut over to paged `features/query` on 2026-08-22. Facts any integration against this transport must design around:

1. **Unmetered.** No export-initiate token limit applies; a 9-page 27MB four-layer pull spent 0 metered requests. Paging: `layer_ids=<id>&limit=5000&offset=<n>&order=...`, ≥1s between pages.
2. **Feature timestamps were null at the cutover, and are populated again (re-measured 2026-09-16).** Through 2026-08-22 `x-vetro.created_time` and `last_edited_time` came back null on every feature, which is why both syncs reconcile by id-set comparison. Vetro has since restored them: on layer 44, `created_time` is set on 983/983 features (488 distinct values, 2023-05 through the current day) and `last_edited_time` on 84.7%; the four plant layers sample 199-200/200 on both. Incremental date-based sync is therefore viable, with two caveats that make a naive watermark lose rows. Coverage is near-total, not total -- a small number of plant features still carry a null `created_time` -- and a feature never edited since creation has a null `last_edited_time`, so watermark on `COALESCE(last_edited_time, created_time)` and treat a null as *always include*, never as *unchanged*. Dates also cannot see a deletion, so id-set comparison (EXCEPT / sorted-set digests) stays the way to detect removals even once incremental sync is in place. There is still no per-feature endpoint to cross-check a timestamp (`GET /v3/features/{id}` and the v2 form both 404) and no `vetro_ids` query filter (400).
3. **Unset properties are OMITTED, not sent as null.** The export transport represented "no value" as an explicit key with null; the query transport drops the key entirely (e.g. `Name` absent on ~25% of zone features, `Construction_Status` absent on 58–93% of plant features). Every property check must be optional-presence (absent → SQL NULL), never required-key — three separate gate aborts plus one promote abort traced to this one class during cutover. If a downstream contract requires the key (InfoWest's plant promote does), inject the layer's canonical spelling with null before staging.
4. **The `order` attribute is validated per layer.** Layer 44 (Z-Manager Zone) rejects `order=id:ASC` with 400 `Unknown attribute 'id'`; the plant layers accept it. **`order=vetro_id:ASC` works on every layer tested** and `x-vetro.vetro_id` is 100% present, unique, and globally sorted across pages — the safe universal deterministic paging key.
5. **Identity is `x-vetro.vetro_id` only.** `properties.vetro_id` is present on ZERO features via this transport (the export transport injected it). Cross-check when present; never require it.
6. Corpus scale at migration (for drift baselines): zone layer 44 ≈ 965 features; plant total 40,231 = backbone 3,416 (LineString) / distribution 4,255 (LineString) / cross_connects 4,386 (Point, SPACE-spelled `Construction Status` key) / drops 28,174 (LineString). The other three plant layers spell it `Construction_Status`.
7. **Transient non-JSON bodies happen.** A page can come back as an nginx `502 Bad Gateway` HTML document instead of JSON (observed 2026-09-02 on a full-layer pull; the immediate retry succeeded). Check that the body parses as JSON before consuming it, and retry once after a short pause on a non-JSON body — don't treat it as an empty layer, and don't let a parser exception abort a multi-layer run.

Personal tokens have stricter limits than automation tokens. Rate limits during bulk operations are very aggressive. Integration partners report caps around ~400 RPM combining UI and API traffic. Implement exponential backoff with jitter: 7 retries, 2s base delay, 60s max delay. Respect `Retry-After` headers when present.

## Error Responses

| Status | Meaning |
|--------|---------|
| 400 | Bad request (body includes `message` and `errors` with `path`, `message`, `errorCode`) |
| 401 | Unauthorized (invalid or missing token) |
| 403 | Forbidden (insufficient permissions) |
| 404 | Not found |
| 429 | Rate limited |

## Production Gotchas (Battle-Tested)

These non-obvious behaviors were discovered through production use. The Vetro docs do not document most of these.

1. **Body size limit, not feature count**: `POST /v3/features` has a ~1MB body size limit. LineString geometries with many coordinates are large. Batch at **100 features** per request (not 500 or 1000). This is the safe ceiling.

2. **Equipment layers have required fields**: On InfoWest's instance the schema does declare them — check `available_attributes[key].is_required`, `.default_value`, and `.permitted_values` from `GET /v3/layers` (see references/infowest-instance.md for the full table; port counts are enumerated, off-list values fail). On instances where the schema omits `is_required`, these were still enforced at upload time:

   | Layer | Required Field | Suggested Default |
   |-------|---------------|-------------------|
   | ONT | Number of Ports | 1 |
   | OLT Card | Number of Ports | 4 |
   | Multiport | Number of Ports | 8 |
   | Patch Panel | Number of Ports | 12 |
   | Splitter | Splitter Configuration | "1:8" |

3. **Invalid parent-child layer combos are rejected**: Vetro enforces which equipment can be children of which network points. These return HTTP 400 or fail with cryptic errors. Key restrictions (empirically tested on a non-InfoWest instance — layer IDs mostly coincide with InfoWest's, but note InfoWest's layer 28 is Flower Pot, not Handhole, and OLT Card is 705, not 737; combos are instance-configured, so verify before a bulk run):
   - **Multiport (11)**: Valid under Handhole (28), Pedestal (42), and Cabinet (43). Pedestal and Cabinet were added by Vetro support on 2026-03-23 (not defaults, must be requested).
   - **ONT (39)**: Only valid under Service Location (26) and Pedestal (42). Rejected under Handhole, Cabinet, and others.
   - **Patch Panel (37)**: Rejected under Handhole (28).
   - **OLT Card (737)**: Rejected under Handhole (28).
   - **These constraints are configurable**, not hardcoded. They're instance-level defaults set during onboarding. Vetro support (support@vetrofibermap.com) can add associations per their "Adding and Configuring Equipment" docs. If your migration needs a combo that's blocked, file a support ticket rather than working around it.

4. **Feature delete 404 fails the entire batch**: `POST /v3/features/delete` rejects the whole request if any `vetro_id` is missing. Use small batches (100) and fall back to one-by-one deletion on 404.

5. **Cleanup must delete project too**: Deleting a plan's features and the plan itself leaves an orphan Vetro project in the project list. Always `DELETE /v3/projects/{id}` after plan deletion.

6. **Changeset permission gap**: Most personal tokens lack `APPLY CHANGESET` permission. The `?apply=true` param is silently ignored (no error, changeset just stays "Open"). Use `POST /v3/features` for bulk feature import. For connectivity (ConnectionChange), changesets are the only option -- create them via API and approve in the UI Change Management panel.

7. **Geometry must be valid**: Self-intersecting polylines or malformed polygons fail. Pre-validate with Shapely's `make_valid()` before upload.

8. **Two-phase upload for equipment**: Equipment features need `parent_vetro_id` from already-created network points. Upload mappable features (structures, buildings, cables) first, capture `vetro_id` from the response, then upload equipment using those IDs. See [references/migration-guide.md](references/migration-guide.md) for the full pattern.

9. **Service Location limit per Plan**: Vetro enforces a hard cap on Service Locations per Plan. Exceeding it fails silently. If a project has thousands of service locations, split into multiple Plans.

10. **Splice Report endpoint gone in v3**: Was available in v2, removed in v3. Generate splice reports client-side from raw data if needed. Don't waste time looking for it in the API spec.

11. **PATCH can change layer within same feature_type**: `PATCH /v3/features` accepts `layer_id` changes between layers of the same `feature_type` (e.g., Handhole -> Cabinet, both `network_point`). Returns 400 "A feature's type cannot be updated" when crossing feature_types (e.g., `network_point` -> `service_location`). Must delete and recreate in that case.

12. **Validate and Build required before connectivity**: Plans must pass Validation and Build in the Vetro UI before splicing or Fiber Manager works. **No API endpoint exists for V&B.** UI workflow: lock icon (top-right) > pencil icon > select plan from "Editing Plan:" dropdown > Tools > Validate Plan > Continue to Build > select all cables (header checkbox) > Split Fiber Cables. **Build creates NEW cable segment features** by splitting cable geometry at Network Points. A cable passing through 3 network points becomes 4 separate features. This changes feature counts (cable layers 14, 15, 17 will have more features post-Build). Feature IDs also change, so any pre-Build vetro_ids for cables become stale. Confirmed on 57 plans (2026-03-29): zero blocking errors across all plans, only non-blocking Stacked Network Point warnings (equipment at same coords as parent structure, every plan has them).

13. **Cross-plan validation does NOT strictly require visibility toggling**: Despite Vetro docs saying validation includes "all visible plans as Supporting Plans," in practice V&B worked without explicit region visibility toggling. Backbone plans with endpoints referencing subdivision network points validated cleanly. All previously-validated plans accumulated as Supporting Plans automatically. That said, if you do get "Missing Endpoint" errors on a backbone plan, try toggling the relevant subdivision plans visible.

14. **Equipment Diagram vs Splice Diagram**: Equipment-to-cable connections (Multiport, ONT, Patch Panel) appear in the **Equipment Diagram** (yellow multiport icon with ports). Cable-to-cable splices at splice closures appear in the **Splice Diagram** (fiber strand lines between cables). Don't expect to see equipment connections in the Splice Diagram view, and vice versa.

15. **Build requires explicit cable selection**: The Build dialog lists cables with checkboxes. You must click the header checkbox ("Fiber Cable ID") to select all, then click "Split Fiber Cables." It is not automatic. After splitting, a "Done" dialog confirms "All cables in this plan have been split." Plans with zero cables (early-stage designs) pass trivially with nothing to split.

## Common Troubleshooting

**401 errors**: Verify the header is `token` (not `Authorization` or `Bearer`). Check token hasn't been revoked.

**400 on feature create**: Ensure `layer_id` and `plan_id` are integers (not strings). Verify property keys match the layer's `available_attributes` exactly. Check that geometry type matches the layer's `geom_type`. Check for missing required equipment fields (see Production Gotchas #2).

**Changeset created but not applied**: Check the response `message` field. Most likely: token lacks APPLY CHANGESET permission. Switch to `POST /v3/features` for feature creation instead. For connectivity changesets (which must use the changeset API), approve them manually in the UI: click **Change Management** icon in left sidebar (badge shows open count) > open the changeset > **Apply Selected** > **Close Change Set**.

**Equipment features failing**: Equipment must have `geometry: null` and a valid `parent_vetro_id`. The parent must already exist in Vetro (for `POST /v3/features`) or be created earlier in the same changeset using `placeholder_vetro_id`. Also check parent-child layer compatibility (see Production Gotchas #3).

**Export stuck**: Poll `GET /v3/export/{export_id}` and check for `FAILURE` status. Download URLs are time-limited S3 pre-signed URLs.

**Feature query returns empty**: `GET /v3/features/query` returns `[]` (not 404) for no matches. Verify `plan_ids` and `layer_ids` are correct integers. Check filter syntax uses `=` for exact match, `~=` for partial.

**Rate limit storms during bulk upload**: Vetro's rate limits are aggressive during sustained writes. If you get repeated 429s, slow down your batch frequency. Recommended: 7 retries, 2s base exponential backoff, 60s max, with random jitter (0-0.5s).

## Searching Reference Files

Find specific endpoint details, schema definitions, or examples in the reference files:

```bash
# Find a specific endpoint
grep -i "POST /v3/changeset" references/changesets.md

# Find schema definitions
grep -i "x-vetro" references/features.md

# Find connection/splice details
grep -i "Connection Change" references/changesets.md

# Find export format details
grep -i "format" references/exports.md

# Find webhook event types
grep -i "event_types" references/webhooks.md
```

## Reference Files

Detailed API documentation organized by topic:

- **`.env.sample`** - Token env vars for both instances, where to generate tokens, and the instance sanity check
- **`scripts/vetro_query.py`** - Read-only stdlib CLI for `GET /v3/features/query` (filters, paging, GeoJSON or `--summary`); the default way to read features without handling the token
- **`scripts/name_plan_features.py`** / **`scripts/apply_feature_names.py`** - Feature naming for a plan: build the `vetro_id,layer_id,old_ID,new_ID` CSV by walking backbone/distribution from the cabinet, then PATCH only `properties.ID` in batches of 100 (dry run by default)
- **[references/infowest-instance.md](references/infowest-instance.md)** - InfoWest's live instance: project IDs, 141-layer catalog (all polygon + BEAD/BSL layers with attributes), lifecycle/status/phase IDs, required attributes with permitted values, PII cautions, discovery commands
- **[references/ffh-instance.md](references/ffh-instance.md)** - Fiber Fast Homes' instance (BDC filing pipeline): token location (`FFH_VETRO_API_TOKEN`), layer IDs (Duct = 654, not 40), project/plan structure, demo-plan junk geometry, Canebrake/Arizona gotchas
- **[references/infowest-integrations.md](references/infowest-integrations.md)** - Team workflows & integration patterns: Laravel nightly layer exports, Z-Manager fiber availability, iw-sdi/n8n/Sonar/ClickUp targets, pain points, format bridging & CRS
- **[references/legacy-apps.md](references/legacy-apps.md)** - Rebuild-level spec of the legacy Vetro-consuming apps (reporting, geochecker, selfservice) being re-implemented into iw-sdi: API contracts, pipelines, schemas, exact strings, defects to drop
- **[references/recurring-workflows.md](references/recurring-workflows.md)** - Settled recipes for recurring jobs: drop endpoint audit (scope, Scenario B endpoint layers, tolerances, bundled script), BlackRock conduit reporting crosswalk method and Sheets write-back procedure
- **[references/feature-naming.md](references/feature-naming.md)** - InfoWest's feature naming scheme (area code, closure/FAT numbering, cable/drop/SL patterns, orphan handling) and the draft `GO-` circuit ID standard, with the bundled naming scripts
- **[references/ui-workarounds.md](references/ui-workarounds.md)** - UI-only techniques: print-resolution map export (scripted DPR-3 console capture, DevTools fallback), marker/legend overlay pattern
- **[references/overview.md](references/overview.md)** - Auth details, rate limit tiers, complete endpoint table
- **[references/features.md](references/features.md)** - Feature CRUD: create, update, delete, query. Geometry schemas, x-vetro properties, filter syntax, VetroFeature response schema
- **[references/changesets.md](references/changesets.md)** - Batch mutations: all 7 action types with payload schemas, placeholder IDs, connection changes, bulk updates
- **[references/plans-and-projects.md](references/plans-and-projects.md)** - Plan and project CRUD (12 endpoints), phases, tags, Plan/Project schemas
- **[references/layers-lifecycle-settings.md](references/layers-lifecycle-settings.md)** - Layer definitions, feature types enum, lifecycle statuses, unit settings, style/symbol schemas
- **[references/exports.md](references/exports.md)** - Async export workflow, 9 output formats, polling, download URLs
- **[references/connectivity.md](references/connectivity.md)** - Circuit details endpoint, CableConnection/EquipmentConnection schemas, provisioning chain
- **[references/webhooks.md](references/webhooks.md)** - 5 rule types, 11 event types, webhook CRUD schemas, delivery metadata
- **[references/address-genius.md](references/address-genius.md)** - 4 address lookup endpoints, polygon search, published address schema
- **[references/guides.md](references/guides.md)** - Developer guides: token types/policies, rate limits, code examples for exports, webhooks, changesets
- **[references/migration-guide.md](references/migration-guide.md)** - Fiber network migration into Vetro: two-phase upload pattern, batch sizing, retry strategy, required equipment fields, invalid parent-child combos, layer mappings, geometry conversion, cleanup procedures, validation, OSPInsight-specific notes
