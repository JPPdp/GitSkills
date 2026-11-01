# Upstream spec

| File | What it is | Source | Version (in file) | Added / last changed |
|---|---|---|---|---|
| `references/openapi.json` | Cambium cnHeat API, OpenAPI 3.0.0, 21 paths | Spec embedded inline in Cambium's public docs page, https://cnheat.airspan.com/apiref/ (per SKILL.md) | title "cnHeat API", `info.version` 1.0 | 2026-08-26 / 2026-08-26 |

- Exact download date unknown. The added date is the repo's first commit, so it only bounds the fetch.
- Refresh: "Updating the bundled spec" in `SKILL.md` (extracts the `var spec = ` blob from the docs page and
  pretty-prints it into `references/openapi.json`). Diff against the old copy afterwards.
- Treat as Cambium documentation; the spec under-documents several live behaviors (see `references/overview.md`).
