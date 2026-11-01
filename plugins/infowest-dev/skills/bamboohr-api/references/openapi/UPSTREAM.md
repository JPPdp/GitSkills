# Upstream OpenAPI spec

- Source: https://openapi.bamboohr.io/main/latest/docs/openapi/public-openapi.yaml
  (linked from https://documentation.bamboohr.com/docs/postman-collection)
- Downloaded: 2026-09-10 (OpenAPI 3.1.0, info.version "1.0", 268 paths, 373 operations)
- Vendored verbatim. BambooHR publishes no version tag; re-download and diff when the docs'
  "Historical Changes to the API" page lists something relevant, then regenerate
  `../endpoint-catalog.md` with `scripts/build_endpoint_catalog.py` (needs PyYAML).

`../upstream/*.md` are the guide pages from documentation.bamboohr.com fetched the same day via
the `.md` suffix; the first lines of each are the site's llms.txt boilerplate.
