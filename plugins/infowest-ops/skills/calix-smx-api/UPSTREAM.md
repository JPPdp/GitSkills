# Upstream spec

| File | What it is | Source | Version (in file) | Added / last changed |
|---|---|---|---|---|
| `references/openapi.json` | Calix SMx northbound API, Swagger 2.0 | Served by InfoWest's own SMx server: `https://smx.infowest.com:18443/rest/v1/activate/api.json` (per SKILL.md; Swagger UI at `/rest/v1/smx/doc`) | title "SMx Northbound API", `info.version` 1.0.0 | 2026-08-26 / 2026-08-26 |

- Exact pull date unknown. The added date is the repo's first commit, so it only bounds the fetch.
- The spec reflects the SMx release running at InfoWest when pulled, not a vendor-published file.
- Refresh: "Updating the bundled spec" in `SKILL.md` (authenticated curl of the URL above, ~3 min), then rebuild
  `references/path-index.md` and sanity-check the path count against the old copy.
