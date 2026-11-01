# Pipedrive API guide

What you need to write your own Pipedrive integration (n8n flow, script, website worker).
"Live-verified" means checked against InfoWest's account on the date given; everything else
comes from the vendored specs and docs (`openapi/`, `upstream/`) as of 2026-10-08.

Contents: 1. Versions and base URLs · 2. Auth · 3. Pagination · 4. Rate limits ·
5. Custom fields · 6. Record shapes · 7. Leads · 8. Incremental sync · 9. Webhooks ·
10. Official MCP server · 11. Errors

## 1. Versions and base URLs

- **v2** (`https://api.pipedrive.com/api/v2/...`, or `https://infowest.pipedrive.com/api/v2/...`,
  which Pipedrive recommends for routing): deals, persons, organizations, activities,
  products, pipelines, stages, itemSearch, deal products/installments, lead search and
  lead↔deal conversion, projects, and the Fields API for deal/person/organization/product/
  project/activity fields.
- **v1** (`https://api.pipedrive.com/v1/...`): everything without a v2 equivalent: leads CRUD,
  lead labels/sources, notes, files, filters, goals, mailbox, users, permission sets/roles,
  activity types, `/recents`, `/deals/{id}/flow` and `/changelog`, merges, webhooks CRUD.
  Live-verified 2026-10-08: v1 answers only under `/v1/`; `/api/v1/leads` returns 404
  "Unknown method", despite docs implying both work.
- The 58 v1 endpoints that v2 replaced (deals, persons, organizations, activities, products,
  pipelines, stages, itemSearch) have been **out of support since 2026-08-01**. They may
  still respond, but Pipedrive can change or remove them without notice, and Zapier and
  Make already treat them as gone. Never build on `/v1/deals`, `/v1/persons`, and so on.
- v2 accepts JSON bodies only and uses PATCH (not PUT) for updates.
- `PIPEDRIVE_API_BASE` in the shared env file holds the v1 base. Derive the root by stripping
  `/v1` (the CLI does this).

## 2. Auth

Send the personal API token in the `x-api-token` header. Both specs document only the header.
The `api_token` query parameter is undocumented, and it leaks the token into logs and n8n
execution data. A token:

- belongs to one user and inherits that user's permission set and visibility; it can do
  anything the user can do in the UI. There is no read-only scope.
- is one per user. Regenerating it (Personal preferences > API) breaks every integration
  using the old one.
- stops working when the user is deactivated. Integrations should run on a dedicated
  integration user's token, not a salesperson's.

OAuth (Marketplace apps) is only needed for a published app. It has scopes, 4× the burst
limits, and refresh tokens that expire after 60 days unused.

## 3. Pagination

- v2: `limit` (max 500) + opaque `cursor`. Read `additional_data.next_cursor` and stop when it
  is null. List filters: `updated_since`/`updated_until` (RFC 3339), `ids` (≤100, comma),
  `owner_id`, `pipeline_id`, `stage_id`, `status` (deals; comma list such as
  `open,won,lost`, plus `deleted` for the last 30 days), `filter_id` (a saved filter),
  `sort_by` (`id`/`add_time`/`update_time`), `custom_fields` (subset of keys),
  `include_option_labels=true`.
- v1: `start` + `limit` (max 500). Continue while
  `additional_data.pagination.more_items_in_collection`, using `next_start`.
- Since 2025-07-15, list endpoints omit **archived** deals and leads. Use
  `/api/v2/deals/archived` and `/v1/leads/archived`. Archived items are read-only (403
  `ERR_DEAL_ARCHIVED`).

## 4. Rate limits

Two limits apply, and both count API calls only (UI use is free):

- **Daily token budget per company**, shared by every token and OAuth app:
  30,000 × plan multiplier × seats, plus any purchased top-ups, reset at midnight server
  time. Every operation has an `x-token-cost` (see `endpoint-catalog.md`). Typical v2 costs:
  get one 1, list page 10, create/update 5, search 20, lead conversion 40. v1 costs roughly
  double: list 20, write 10, `/recents` ~20 per page, `/deals/{id}/flow` 40.
  Live-verified 2026-10-08: responses carry `x-daily-ratelimit-token-limit` and
  `x-daily-ratelimit-token-remaining` (the docs say no such header exists). InfoWest's
  budget was 810,000/day, so a full export of every deal, person, org, and activity costs
  under 1,000 tokens. Budget only becomes a concern with polling loops.
- **Burst**: a rolling 2-second window per token, reported in `x-ratelimit-limit`,
  `x-ratelimit-remaining`, and `x-ratelimit-reset`. InfoWest's token showed a limit of 80.
  Search endpoints allow 10 per 2 s on every plan.

On 429, back off (`Retry-After` if present, else `x-ratelimit-reset` or exponential). If you
keep retrying hard after 429s, Cloudflare can start returning an HTML 403 block. Prefer
webhooks and `updated_since` over polling loops. (On InfoWest's per-execution n8n, a
scheduled `updated_since` run is often cheaper than a webhook; see §8.)

## 5. Custom fields

- Custom fields are keyed by a 40-character hex hash (`field_code`), unique per account and
  immutable. Renaming a field keeps its key. Never hardcode a hash in shared code without
  the field name beside it, and resolve by name at startup where you can
  (`GET /api/v2/dealFields`).
- Leads have no custom fields of their own. They use the **deal** field definitions.
- v2 field metadata: `field_code`, `field_name`, `field_type`, `options` (`[{id,label}]`; ids
  are integers for custom fields), `subfields`, `is_custom_field`, `is_writable`.
- v2 records carry custom values in a `custom_fields` object. Write them nested there; one
  doc example shows top-level hash keys, but that is stale v1 style. Value shapes:

  | type | write as |
  |---|---|
  | varchar, text, phone, date, double | plain value |
  | enum | option id (integer) |
  | set | array of option ids; `null` clears (`[]` is a validation error) |
  | monetary | `{"value": 45, "currency": "USD"}` |
  | daterange | `{"value": "2026-01-01", "until": "2026-03-31"}` |
  | address | `{"value": "123 Example St, St George, UT"}` (Pipedrive geocodes the parts) |
  | user, org, people | the id |

- The core `label_ids` field on deals, persons, and orgs is a set field with option ids, read
  from the entity's fields endpoint. Lead labels are a separate UUID list (`/v1/leadLabels`).
- Create fields with `POST /api/v2/{entity}Fields` (`field_name`, `field_type`, `options`).
  Add options in bulk with `POST /api/v2/{entity}Fields/{code}/options`. **A field's type
  cannot change after creation**, and deleting a field deletes its data, so get the type
  right the first time. Field count is capped per plan (Premium 300).

## 6. Record shapes (v2)

- Persons: `emails` and `phones` are arrays of `{value, primary, label}`. **PATCH replaces
  the whole array**, so read, append, then write, or you drop the existing addresses.
- **Phone search**: phones are stored as typed (`435-555-0142`, `(435) 555-0142`, ...) and
  `exact_match` compares that stored text, so an E.164 term found 0 of 10 sampled persons. Search
  the 10 national digits without `exact_match` (matched 10 of 10 stored with dashes, dots or
  parentheses), then keep results whose digits are equal (verified 2026-10-10).
- Organizations: `address` is an object (`value` plus parsed parts).
- Notes (`/v1/notes`, `content`) are HTML. Pipedrive keeps your tags and `</p>` boundaries and
  does **not** decode `&lt;`/`&gt;`, so escaped untrusted text stays text (unlike Sonar). It does
  store `&amp;` as `&` and `&quot;` as `"`, so a note isn't byte-identical on read-back (verified
  2026-10-10).
- Deals: `value` and `currency` are core fields. v2 also returns computed `mrr`, `arr`, and
  `acv`. These are filled only when the deal has products with a recurring billing
  frequency; deals with one-time or no products return null.
- Related names (`org_name`, `person_name`, `owner_name`) were removed in v2. Resolve ids with
  a second call: `ids=` on the list endpoint, 100 per call.
- `is_deleted` replaces `active_flag`; `owner_id` replaces `user_id`; timestamps are RFC 3339.

## 7. Leads

- Lead ids are UUID strings. CRUD is `/v1/leads`. Search is `/api/v2/leads/search`.
- Body: `title` (required), `person_id` and/or `organization_id` (note: not `org_id`),
  `owner_id`, `label_ids` (lead-label UUIDs), `value: {amount, currency}`,
  `expected_close_date`, `origin_id`/`channel` for source tracking, plus deal custom-field
  hashes **at the top level** (v1 style).
- Convert with `POST /api/v2/leads/{id}/convert/deal` (optional `pipeline_id`/`stage_id`).
  Conversion is asynchronous: poll `GET /api/v2/leads/{id}/convert/status/{conversion_id}`.
  The lead is deleted on success. Custom-field values carry over to the deal but labels do
  not (live-verified 2026-10-08), so set deal labels after converting.
- Adding a note doesn't touch a lead's `was_seen`; to put an updated lead back in front of its
  owner, `PATCH /v1/leads/{id}` with `{"was_seen": false}` (verified 2026-10-10).
- Leads and deals share one cap; persons and organizations have none on any plan. Pipedrive's
  docs disagree on the cap's size for legacy Professional: 10,000 × seats
  ([usage limits](https://support.pipedrive.com/en/article/usage-limits-in-pipedrive)) versus
  10,000 per company ([new plans](https://support.pipedrive.com/en/article/new-pipedrive-plans)),
  so read the real figure in Company settings > Usage. Past it, deals that automations, the API
  or imports create go to a waitlist (deleted after a year) and auto-created leads are dropped
  without an error.

## 8. Incremental sync

From best to worst:

1. Webhooks v2 (push; see §9) plus a nightly reconcile. On InfoWest's per-execution n8n, a
   webhook that can't be filtered (§9) bills every delivery, so a scheduled run on option 2
   is often the better fit.
2. `updated_since=<last high-water mark>` on v2 list endpoints, sorted by `update_time`.
3. `GET /v1/recents?since_timestamp=YYYY-MM-DD HH:MM:SS&items=deal,person,...`. This is one
   feed across entity types, with UTC timestamps and no `T`.
4. `/v1/deals/{id}/changelog` (field-level history) and `/v1/deals/{id}/flow` (everything that
   happened to a deal) for audits.

`status=deleted` on v2 lists shows items deleted in the last 30 days. They are purged after
that. A DELETE is a soft delete (`is_deleted: true`, recoverable in the UI), and
`itemSearch` keeps returning deleted items for a while afterward, so confirm a deletion
with a GET, not a search.

## 9. Webhooks

Create via `POST /v1/webhooks` (webhook CRUD has no v2 path) with `subscription_url`,
`event_action` (`create|change|delete|*`), `event_object` (`deal`, `person`, `organization`,
`lead`, `activity`, `note`, `deal_product`, `product`, `pipeline`, `stage`, `user`, ...),
`version: "2.0"` (the default), and optional `http_auth_user`/`http_auth_password`.

- Payload: `meta` (`action`, `entity`, `entity_id`, `id`, `timestamp`, `user_id`,
  `change_source` `app|api`, `attempt`, `is_bulk_edit`), `data` (current; custom fields under
  `data.custom_fields`; null on delete), and `previous` (only the changed fields; null on
  create). A merge arrives as a `delete` with `meta.merged_to_id` plus a `change`.
- Delivery: a 10 s timeout and 3 retries (3 s, 30 s, 150 s). After 10 failed first attempts the
  webhook is **banned for 30 minutes and those events are lost**. After 3 days with no
  successful delivery the webhook is **deleted**. Webhooks don't count against the rate
  limit. There is a 40-webhook cap per user, and no request signing (basic auth only).
- So the receiver should answer 2xx fast, queue the work, dedupe on `meta.id`, ignore its
  own writes (`change_source == "api"` and `meta.user_id` = the integration user) to avoid
  loops, and rely on a scheduled reconcile for anything that must not be missed.
- There is no filter beyond `event_action` and `event_object`: a `change.deal` webhook fires on
  every update to every deal, and stage or field filtering happens in the receiver. On
  InfoWest's per-execution n8n, that makes it a poor trigger for one stage; use an automation
  webhook or the scheduled sync instead.
- Automation webhooks (fired from a Pipedrive workflow automation) are a separate kind,
  created by a global admin on the Webhooks page.

Full detail: `upstream/guide-for-webhooks-v2.md` and `upstream/list-of-webhooks-v2.md`.

## 10. Official MCP server

Pipedrive runs a remote MCP server (`https://mcp.pipedrive.ai/mcp`, OAuth, beta label on
the support page; also in Claude's connector directory). It has about 40 tools covering
get/add/update/search on deals, persons, orgs, products, activities, leads, and notes, plus
lead conversion and stage lookup. It acts as the logged-in user. It has **no delete, no
field-definition, filter, file, webhook, or user tools, and no bulk operations**. It suits a
salesperson asking about their own deals conversationally. Use this skill's CLI or the REST
API for bulk work, field admin, imports, exports, and integrations.

## 11. Errors

- Errors return JSON `{"success": false, "error": "...", "error_info": "..."}`.
- A **non-JSON HTML 404** means the path doesn't exist for that API version, usually a v1
  path under `/api/v2` or the reverse.
- 401: bad, revoked, or deactivated token.
- 402: feature not on the plan or add-on not bought. For example, Projects returns 402 at
  InfoWest (live-verified 2026-10-08).
- 403: permission set, an archived item, or a Cloudflare block after hammering.
- 404 `Deal not found`: deleted beyond 30 days or wrong id.

Full table: `upstream/core-api-concepts-http-status-codes.md`.
