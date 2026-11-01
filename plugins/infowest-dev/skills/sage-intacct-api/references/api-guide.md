# Sage Intacct REST API guide

Condensed from the official docs in `upstream/` (fetched 2026-10-12). Read this before writing
your own integration; the CLI already implements all of it.

Contents:
1. Two APIs, and which one to use
2. Authentication (client credentials)
3. Entities in a multi-entity company
4. URL shapes
5. Query service
6. Model and allowed-operations services
7. Reports (async)
8. Limits, cost, and throttling
9. Errors
10. Versioning
11. Sage's MCP server
12. Minimal integration

## 1. Two APIs, and which one to use

| | REST (use this) | XML (legacy) |
|---|---|---|
| Base | `https://api.intacct.com/ia/api/v1` | `https://api.intacct.com/ia/xml/xmlgw.phtml` |
| Auth | OAuth 2.0 bearer token | sender ID/password + company login in every request |
| Status | all new objects and features | supported, no enhancements |

Partners and older Intacct docs speak XML: "sender ID, sender password, WSU, WSU password,
locationid". In REST the sender ID is used only to register the app; the entity that XML puts
in `<locationid>` goes after a `|` in the OAuth username. `upstream/xml-rest-object-map.md` maps
XML object names (`ITEM`, `ITEMWAREHOUSEINFO`, `GLACCOUNT`, `GLENTRY`, ...) to REST objects.

## 2. Authentication (client credentials)

Unattended scripts use the client credentials grant against a Web Services user:

```http
POST /ia/api/v1/oauth2/token
Content-Type: application/json

{"grant_type": "client_credentials", "client_id": "...", "client_secret": "...",
 "username": "infowest-api-ro@Boston Omaha|E19"}
```

- Response: `{"token_type": "Bearer", "access_token": "<JWT>", "refresh_token": "...", "expires_in": 43200}`
  (12 h). Send `Authorization: Bearer <token>` on every call.
- `username` is `userId@companyId` for the top level, `userId@companyId|entityId` for one
  entity. `session_id` can replace `username` (an existing UI/API session).
- Send a User-Agent of your own. Cloudflare in front of `api.intacct.com` answers urllib's
  default `Python-urllib/3.x` with 403 error 1010 before Intacct sees the request (its JSON
  body has `cloudflare_error: true`).
- `400 unauthorized_client` ("not authorized to use this authorization grant type") means the
  client ID/secret authenticated but the company hasn't paired the client ID with this Web
  Services user under Authorized Client Applications.
- Preconditions, all on the Intacct side (see `.env.sample`): app registered with BoB's sender
  ID; client ID listed under **Authorized Client Applications** with this exact Web Services
  user ID; sender ID authorized in the company. A token request that fails with a valid
  secret is almost always one of these, or the wrong sandbox/production pairing.
- The Web Services user's password is never used by this grant.
- `POST /oauth2/introspect` is documented but answers 400 "Invalid token endpoint" on
  api.intacct.com for every auth style (2026-10-14). The access token is a JWT; its payload
  already carries `cnyId`, `userId`, `entityId`, `exp`, `aiEnabled`, so decode it instead.
- Token error codes, as observed live: `invalid_client` = wrong client ID/secret;
  `unauthorized_client` = this client isn't authorized for that user (no Authorized Client
  Applications entry); `invalid_grant` "The provided credentials are invalid" = unknown
  company, or an entity the user isn't allowed; `invalid_grant` "The resource owner or
  authorization server denied the request" = the client is authorized for the user but the
  user can't log in (inactive, unapproved, no role, locked).
- `POST /oauth2/revoke` revokes a token **and every other token for that user in that
  company**. Don't call it from a shared integration casually.
- Authorization code (+ PKCE) is for apps acting as a person; `upstream/oauth2.md` has it.

## 3. Entities in a multi-entity company

BoB's Intacct is one company; each sister ISP is an entity. Ways to target an entity:

- Log in to it: `username` ends in `|E19`. Every call runs in that entity. This is what the
  CLI does, and the only option when the user lacks top-level access.
- Top-level token plus header `X-IA-API-Param-Entity: E19` per request.
- Refresh grant with `location_id` (also documented as `entity_id`) to swap a top-level
  refresh token for an entity token.

Top-level records (chart of accounts, shared items, dimensions) are normally visible from
inside an entity; records owned by another entity are not. Whether a given object needs
top-level access is something to verify, not assume (see `infowest-instance.md`).

## 4. URL shapes

| Pattern | Use |
|---|---|
| `GET /objects/{app}/{object}` | list: returns only `key`, `id`, `href` per record, 100 per page |
| `GET /objects/{app}/{object}/{key}` | one full record; `{key}` may be `k1,k2,k3` |
| `POST /services/core/query` | filtered/sorted/aggregated reads with chosen fields (use this) |
| `GET /services/core/model?name={app}/{object}` | field definitions |
| `POST /services/reports/{app}/{report}` | queue a standard report |
| `/workflows/...`, `POST/PATCH/DELETE /objects/...` | writes; never from this skill |

Transaction documents have a base and a derived form: `order-entry/document` (all types) vs
`order-entry/document::Sales Invoice` (one type; needed for type-specific custom fields).
Custom fields appear as `nsp::FIELD_NAME`. `endpoint-catalog.md` lists every path.

## 5. Query service

```json
{
  "object": "inventory-control/item-warehouse-inventory",
  "fields": ["item.id", "warehouse.id", "onHand", "onOrder"],
  "filters": [{"$eq": {"warehouse.id": "STG"}}, {"$gt": {"onHand": 0}}],
  "filterExpression": "1 and 2",
  "orderBy": [{"item.id": "asc"}],
  "filterParameters": {"caseSensitiveComparison": false, "asOfDate": "2026-09-30"},
  "start": 1,
  "size": 4000
}
```

- `fields` is required and must be explicit (no `*`). Dot notation reaches referenced
  objects (`item.id`, `glAccount.name`) and an owned line's parent (`journalEntry.id` from a
  line). A parent can't pull its lines; query the line object instead.
- Operators: `$eq $ne $lt $lte $gt $gte $in $notIn $between $notBetween $contains
  $notContains $startsWith $notStartsWith $endsWith $notEndsWith`. `null` matches empty.
  Values must match the field's model type: integer fields (`onHand`) reject `"0"`, while
  decimals and many quantities are string-typed and reject `0` (400 "The value for the X
  field is of type string instead of expected type integer"). String comparisons on
  numeric-string fields are numeric. Dates are strings.
- Filters AND together by default. `filterExpression` combines them by 1-based index:
  `"(1 and 2) or 3"`, or just `"or"`.
- Relative dates as values: `today yesterday currentWeek lastWeek currentMonth priorMonth
  currentQuarter priorQuarter currentYear priorYear`; `asOfDate` moves "today".
- Comparisons are case-sensitive unless `caseSensitiveComparison` is false.
- Aggregates: put `sum:field`, `avg:`, `min:`, `max:`, `count:` in `fields`; every
  non-aggregate field becomes the implicit GROUP BY.
- Paging: max 4,000 rows per response (default 100). Response `ia::meta` has `totalCount`,
  `start`, `pageSize`, `next`; re-query with `start = next` until `next` is null. Pages are
  evaluated independently, so concurrent changes can shift boundaries.
- A JSON array of query objects runs several queries in one call; results nest per query.
- Some objects reject aggregates with a bare 422 "query request ... was unsuccessful"
  (`inventory-control/item-warehouse-available-inventory`).
- Entity scoping is per object, not per login: an entity login sees only its entity's GL,
  items and warehouses, but `item-warehouse-inventory` and
  `item-warehouse-available-inventory` return every entity's warehouse rows (confirmed in
  production too). Filter those by the warehouse IDs the `warehouse` object returns;
  `Client.query()` in `scripts/intacct.py` does it automatically.
- Fields that can't be queried: `writeOnly`, list-valued, deprecated.
- Response: `{"ia::result": [...rows keyed by the requested field names...], "ia::meta": {...}}`.
  Every value comes back as a string.

The full official guide is split by topic in `upstream/`:
`query-service-objects.md` (field selection, related and owning objects, sorting, `start`/`size`),
`query-service-operators.md` (one example per operator),
`query-service-filters.md` (relative dates, filter expressions, `asOfDate`,
`caseSensitiveComparison`, `includePrivate`) and `query-service-aggregates.md` (sum/avg/min/max/count,
a complete query, large datasets, FAQ).

## 6. Model and allowed-operations services

- `GET /services/core/model?name=inventory-control/item` returns the object's fields
  (type, format, enum, readOnly, required, nullable, mutable), groups, refs (related
  objects) and owned lists. Use it before guessing a field name or a filter value's type.
  It doesn't say which fields can be filtered: a field you can select may still fail as a
  filter (422 "Field requested is not valid"). Run each new filter once before relying on it.
  For an example, see the 2026-10-28 bill-attachment entry in `infowest-instance.md`.
- `GET /services/core/model` with no parameters lists ~930 resources as
  `{apiObject: "objects/<app>/<object>", type, httpMethods, href}`. The documented `type` and
  `filter` parameters return `[]` live (2026-10-14); filter the full list yourself.
- `POST /services/core/allowed-operations/list` says what the current user may do with
  specific records.

## 7. Reports (async)

Standard reports (`general-ledger/trial-balance`, `account-balance`,
`account-balance-by-dimension`, `details`, `account-group-hierarchy`;
`inventory-control/inventory-valuation`, `item-activity`) run offline:

1. `POST /services/reports/{app}/{report}` with `reportName`, `outputType`
   (`csv|pdf|excel|html|text`), `outputLocation: "intacct"`, `parameters` → 202 with
   `ia::result.reportId`.
2. `GET /services/reports/status?reportId=&outputType=&outputLocation=` → `status`
   (`submitted`, ...), then **303** with a `Location` to the download when completed.
   Don't let the HTTP client auto-follow it if you want to tell completion from running.
3. `GET /services/reports/download?reportId=&outputType=` → the file.

Parameter schemas come from `GET /services/core/model?name=services/reports/{app}/{report}`
or the spec. Report runs use the company's **offline process** slots (one at Tier 1, shared
with scheduled jobs and people running reports in the UI), so they queue behind other work.
`POST /services/reports/cancel` cancels a still-submitted run.

## 8. Limits, cost, and throttling

- Request body max 1 MB; batch max 500 operations; query max 4,000 rows per response.
- Performance tier sets monthly API transactions and concurrency (Tier 1: 100,000/month,
  6 concurrent per app / 8 per company). **Overage is billed to the company, not blocked.**
  A query counts as one transaction regardless of rows; each created/updated/deleted record
  counts as one. Usage is visible per app under the developer portal's Usage page (up to
  3 days behind).
- Throttling returns 429 or 503. Headers: `Retry-After`, `X-IA-Throttle-Limit(-Remaining,
  -Retry-After)`, `X-IA-Minute-Rate-Limit(-Remaining)`, `X-IA-Hour-Rate-Limit(-Remaining)`.
  Retry with backoff honoring them; keep integrations serial.

## 9. Errors

```json
{"ia::result": {"ia::error": {"code": "invalidRequest", "message": "...", "supportId": "...",
  "details": [{"message": "..."}]}}, "ia::meta": {"totalCount": 1, "totalSuccess": 0, "totalError": 1}}
```

The error object is sometimes top-level `ia::error` instead. 400 schema error, 401 bad
token, 403 role/entity doesn't allow it, 404 no such record or path, 422 business-rule
failure, 429/503 throttled, 500 internal (quote `supportId` to Sage support). Gateway
errors use codes like `GW-0011`. Full table: `upstream/error-handling.md`.

## 10. Versioning

The path carries the version (`/v1`). Breaking changes ship as a new version only with a
quarterly release; the previous version keeps working for two years. Fields deprecated in
one version disappear in the next. `1-beta2` was retired 2025-12-10.

## 11. Sage's MCP server

`https://mcp.intacct.com/mcp`: read-only, four tools (`listAvailableModels`,
`getModelDefinition`, `getModelHints`, `executeQuery`), OAuth as the signed-in person.
Needs the **AI Gateway add-on** and an AI-enabled sender ID; the app must register
`https://claude.ai/api/mcp/auth_callback` and `https://claude.com/api/mcp/auth_callback`.
It suits people (finance staff) who should see exactly what their own Intacct login allows;
this skill's CLI suits scripts and n8n with a shared service user. `upstream/mcp-setup.md`.

## 12. Minimal integration

Any language: POST the token request in §2, then `POST /services/core/query` with
`Authorization: Bearer`, `Content-Type: application/json`, a body like §5; page on
`ia::meta.next`; retry 429/503. In Python, reuse `_load_infowest_env()` and the `Client`
from `scripts/intacct.py` rather than re-implementing paging and the token call. In n8n,
the generic OAuth2 client-credentials credential has no place for Intacct's extra `username`
field, so fetch the token with its own HTTP Request node (JSON body as in §2) and pass
`access_token` to the query node's Authorization header.
