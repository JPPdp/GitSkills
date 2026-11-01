# Upstream OpenAPI specs and doc pages

- `v2.yaml`: https://developers.pipedrive.com/docs/api/v2/openapi.yaml ("Pipedrive API v2" 2.0.0,
  OpenAPI 3.0.1, 85 paths). `https://developers.pipedrive.com/docs/api/v1/openapi-v2.yaml` is the
  same file.
- `v1.yaml`: https://developers.pipedrive.com/docs/api/v1/openapi.yaml ("Pipedrive API v1" 1.0.0,
  OpenAPI 3.0.1, 143 paths). The 58 v1 endpoints that v2 replaced are already gone from it.
- Downloaded 2026-10-08 (both `Last-Modified: Thu, 08 Oct 2026 08:53:39 GMT`), vendored verbatim.
  Pipedrive regenerates them often and publishes no version tag; the specs carry no license
  field, so treat them as Pipedrive documentation and keep them inside InfoWest.
- Refresh: re-download both, diff, then regenerate `../endpoint-catalog.md` with
  `scripts/build_endpoint_catalog.py` (needs PyYAML). Watch the developer changelog
  (https://developers.pipedrive.com/changelog, no feed) or the Keep-a-Changelog file in
  https://github.com/pipedrive/client-nodejs (generated from the specs) for what changed.
  Pipedrive aims to announce breaking changes 60 days ahead.

`../upstream/*.md` are guide pages from pipedrive.readme.io fetched the same day via the `.md`
suffix (index: https://pipedrive.readme.io/llms.txt); each starts with an `updatedAt` header.
Webhooks are covered by the v2 guide only; v1 webhooks are a legacy fallback slated for removal.
