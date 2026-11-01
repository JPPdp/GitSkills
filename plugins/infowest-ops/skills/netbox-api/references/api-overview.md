# NetBox 4.6 REST API reference

Synthesized from official NetBox docs + release notes (verified 2026-07-11
against NetBox 4.6). Applies to the InfoWest instance at
`https://netbox.infowest.com`.

## Contents

1. Fundamentals & auth
2. Pagination
3. Filtering
4. Write operations
5. Available-IP / available-prefix allocation
6. GraphQL
7. API changes 4.3 → 4.6
8. Custom fields, tags, config contexts
9. Gotchas checklist
10. pynetbox

## 1. Fundamentals & auth

- Base URL: `/api/`. Apps: `circuits`, `core`, `dcim`, `extras`, `ipam`,
  `tenancy`, `users`, `virtualization`, `vpn`, `wireless` (+ `plugins` when any
  plugin exposes API views).
- Live schema browser (ground truth for exact fields on this instance):
  `/api/schema/swagger-ui/`.
- **Two token generations coexist in 4.6:**
  - **v1 (legacy)**: `Authorization: Token <plaintext>`. Deprecated in 4.5/4.6,
    **removal targeted for v5.0**. The InfoWest `iwapi` token (n8n) is v1 —
    reprovision as v2 before any 5.0 upgrade.
  - **v2 (default for tokens created on 4.5+)**: `Authorization: Bearer
    nbt_<KEY>.<TOKEN>`. Hashed with `API_TOKEN_PEPPERS`; plaintext shown once
    at creation, never retrievable again. Tokens have an `enabled` boolean.
  - The two use **different header schemes** — a client hardcoded to one
    gets a confusing 403 against the other. (`scripts/nb.py` auto-detects by the
    `nbt_` prefix.)
- Token provisioning from credentials: `POST /api/users/tokens/provision/`
  with `{"username":..., "password":...}`. Credential check:
  `GET|POST /api/authentication-check/` (4.5+).
- No CSRF needed for token auth (only for session/cookie auth).
- Response headers: `API-Version`, `X-Request-ID` (correlates with change
  records), and (4.6) `ETag` on detail responses — send `If-Match` on
  PUT/PATCH for optimistic locking (`412` on mismatch).
- `/api/status/` returns `netbox-version`, `plugins`, `rq-workers-running`,
  `hostname` (4.4+) — but **403s without a token on this instance**
  (`LOGIN_REQUIRED=True`). Probe `/login/` for is-it-up checks.

## 2. Pagination

- Envelope: `{"count", "next", "previous", "results"}`.
- `?limit=<n>&offset=<n>`. Default page 50 (`PAGINATE_COUNT`); ceiling
  `MAX_PAGE_SIZE` (default 1000). `?limit=0` = "everything", but still capped
  at `MAX_PAGE_SIZE` unless that's set to 0.
- **New in 4.6**: `?start=<pk>` cursor pagination — constant-time on large
  tables (filters PK ≥ value). `count` is `null` in cursor mode.
- Payload trimming: `?brief=true` (minimal representation) or
  `?fields=id,name,status` (precise selection).

## 3. Filtering

- Different fields AND together; repeated same-field values OR together
  (`?region=na&region=sa` = either). **Exception: `?tag=` repeats are AND.**
- Lookup suffixes:
  - numeric: `__n`, `__gt`, `__gte`, `__lt`, `__lte`, `__empty`
  - string: `__n`, `__ic`/`__nic` (contains), `__isw`/`__nisw` (startswith),
    `__iew`/`__niew` (endswith), `__ie`/`__nie` (iexact), `__empty`,
    `__regex`/`__iregex`
  - foreign keys: only `__n` (e.g. `?group_id__n=3203`)
- Related objects: `<field>_id=<pk>` or natural key on the bare name
  (`?site=hq` slug vs `?site_id=42`). Not every model has a slug filter —
  check swagger.
- Custom fields: `?cf_<name>=` (e.g. `?cf_accountID=12345`).
- Free text: `?q=` — fine interactively, **don't build production integrations
  on it** (coverage shifts between releases).
- Choice discovery: `OPTIONS` on a list endpoint →
  `.actions.POST.<field>.choices`.
- Ordering: `?ordering=facility,-name`.

## 4. Write operations

- `POST` create, `PATCH` partial update (**default choice**), `PUT` full
  replace (omitted optional fields reset — easy foot-gun), `DELETE`.
- **Trailing slash mandatory** — omission returns a 302 that breaks non-GET
  verbs on strict clients.
- **Bulk**: PATCH/DELETE the **list** endpoint with a JSON array, each element
  carrying `id`. All-or-nothing: one invalid row rolls back the whole batch.
- Related fields accept a bare PK (`{"site": 6}`) **or** a nested natural-key
  dict (`{"site": {"slug": "hq"}}`, chains OK). Must resolve to exactly one
  object or it's a validation error.
- Device creation minimum: `name`, `device_type`, `role`, `site`, `status`
  (each ID or nested dict).
- `changelog_message` (4.4+): optional field on any write — annotates the
  resulting change record. Use it on automation writes.
- Audit trail: every write returns `X-Request-ID`; pull the resulting records
  via `/api/core/object-changes/?request_id=<uuid>`.
- Journal entries: `/api/extras/journal-entries/` (filter by
  `assigned_object_type`/`assigned_object_id`).
- Webhooks: configured as data — `Webhook` object (receiver) + `EventRule`
  (`/api/extras/event-rules/`) tying events to it.
- No app-level rate limits; anything you hit is Traefik/proxy.

## 5. Available-IP / available-prefix allocation

- `GET /api/ipam/prefixes/<pk>/available-ips/` — list free IPs.
  `POST` same URL — allocate next available (body optional; any writable
  IPAddress field; `{"prefix_length": 32}` controls mask; POST a list to
  allocate several atomically).
- `GET /api/ipam/prefixes/<pk>/available-prefixes/` — list free child blocks.
  `POST` same URL — carve next child; **`prefix_length` is required** here
  (e.g. `{"prefix_length": 29}` for a business static /29). List body works.
- `400` when the parent can't satisfy the request.
- This is the mechanism behind the plan's "next available prefix" business
  provisioning flow (Customer-Assignments pool → /29 → role + tenant PATCH).
  Today that pool is ip-admin-owned (`synced-from-ipadmin`), so allocate customer
  space in ip-admin instead; see SKILL.md → IP allocation.

## 6. GraphQL

- `/graphql/`, same tokens as REST. **Read-only** (no mutations, no
  allocation endpoints).
- Shape: `device(id: ...)` single, `device_list(filters: {...})` collection;
  nested traversal in one round trip is the point.
- 4.5+ filters need typed lookups: `id: {exact: 123}`, with `AND`/`OR`/`NOT`.
- Pagination: `offset`/`limit` or cursor `start`/`limit` (4.5.2+).
- Prefer GraphQL for wide reads across relationships (reports, dashboards);
  REST for writes, bulk, and allocation.

## 7. API changes 4.3 → 4.6

| Version | Change |
|---|---|
| 4.4 | `extras/object-types` → `core/object-types` (old path removed); `extras/config-context-profiles/` added; `changelog_message` on writes; `hostname` in `/api/status/` |
| 4.5 | v2 tokens (`Bearer nbt_...`); `/api/authentication-check/`; `dcim/cable-terminations/` now read-only (manage via Cable); **`dcim.FrontPort`: `rear_port`/`rear_port_position` replaced by `positions` + `rear_ports` list** (breaking — affects GPON splitter modeling code); GraphQL typed lookups required |
| 4.6 | ETag/`If-Match` concurrency; `start` cursor pagination; new `dcim/cable-bundles/`, `dcim/rack-groups/`, `virtualization/virtual-machine-types/`; v1 tokens formally deprecated (removal target v5.0) |

## 8. Custom fields, tags, config contexts

- Custom fields defined at `/api/extras/custom-fields/`; surfaced on objects
  under a nested `custom_fields` dict. **Write via that nested dict**
  (`PATCH {"custom_fields": {"accountID": 12345}}`), not top-level keys.
- Tags at `/api/extras/tags/`; attach via `tags` array (slugs or
  `{"name": ...}` dicts on write).
- Config contexts at `/api/extras/config-contexts/`. Device/VM detail payloads
  include the rendered `config_context` **by default** — add
  `?exclude=config_context` on list queries; the render is expensive at scale.

## 9. Gotchas checklist

- Trailing slashes everywhere.
- PATCH, not PUT, unless full-replace is deliberate.
- Bulk writes are all-or-nothing.
- `q=` is for humans, not integrations.
- v1 vs v2 token header schemes differ (`Token` vs `Bearer`).
- `/api/status/` 403s here without a token — not an outage.
- `?exclude=config_context` on device list pulls.
- Nested natural-key writes must resolve uniquely.
- FrontPort field rename in 4.5 if reading port payloads.

## 10. pynetbox

- Current: **v7.8.0**; the de facto Python client, 4.6-compatible (cursor
  pagination + v2 tokens supported).
- `nb = pynetbox.api('https://netbox.infowest.com', token=...)`, then
  `nb.dcim.devices.all()`, `nb.ipam.prefixes.filter(status='active')`,
  `nb.dcim.sites.create(...)`.
- `threading=True` parallelizes page fetches on `.all()`/`.filter()`.
- For one-off queries prefer `scripts/nb.py` (stdlib, no install); for real
  integrations pynetbox or plain `requests`/`httpx`.
