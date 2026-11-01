# Upstream sources

Fetched 2026-10-12 from the Sage Intacct developer portal. Every docs page has a
Markdown twin at the same URL plus `.md`; developer.sage.com answers 403 to
clients without a browser User-Agent, so fetch with one
(`curl -A 'Mozilla/5.0 ...' https://developer.sage.com/intacct/docs/1/sage-intacct-rest-api/<page>.md`).
Vendored verbatim (line endings normalized):

| File | Source page (under `/intacct/docs/1/sage-intacct-rest-api/`) |
|---|---|
| `oauth2.md` | `authorization-and-security/oauth2` |
| `query-service-*.md` | `api-essentials/query-service`, split at its `##` headings (see below) |
| `error-handling.md` | `api-essentials/error-handling` |
| `headers.md` | `api-essentials/headers` |
| `reports.md` | `api-essentials/reports` |
| `owned-objects.md` | `api-essentials/owned-objects` |
| `txn-volume-concurrency.md` | `api-essentials/txn-volume-concurrency-scaling` |
| `versioning.md` | `api-essentials/versioning` |
| `quick-start.md` | `get-started/quick-start` |
| `xml-rest-object-map.md` | `get-started/xml-rest-object-map` (XML object names like `ITEMWAREHOUSEINFO` → REST objects) |
| `rest-api-faq.md` | `rest-api-faq` |
| `mcp-setup.md` | `/intacct/ais/intacct-ai-gateway/latest/intacct-ai-gateway/mcp-setup-and-connection-guide` |

`query-service` is about 3,200 lines, so it is split into four files, verbatim, each
starting at a `##` heading; concatenated in this order they are the original page:

| File | Starts at |
|---|---|
| `query-service-objects.md` | top of page (`## Querying objects`, sorting, pagination) |
| `query-service-operators.md` | `## Query filters` |
| `query-service-filters.md` | `## Date filters` (also expressions, filter parameters) |
| `query-service-aggregates.md` | `## Aggregate functions` (to end of page) |

To resync, refetch the page, cut at the same headings and diff each part. If Sage
renames or reorders those headings, pick new cut points and update this table.

The OpenAPI spec (`/intacct/apis/intacct/1/intacct-openapi.md`, ~27 MB, 1,184 paths
at fetch time) is not vendored; `../endpoint-catalog.md` is generated from it by
`scripts/build_endpoint_catalog.py`. Sage ships API changes with its quarterly
releases (release notes under `/intacct/docs/1/sage-intacct-rest-api/release-notes`);
refetch these pages and rebuild the catalog when one lands.

Known upstream inconsistencies, kept as-is in the vendored text:
- `oauth2.md` calls the sub-entity parameter on the refresh grant `entity_id` in
  one section and `location_id` in another.
- `reports.md` shows the report request field as `name` in its sample body; the
  OpenAPI spec requires `reportName` (the CLI sends `reportName`).
- The spec has one path under `acounts-payable` (sic).
