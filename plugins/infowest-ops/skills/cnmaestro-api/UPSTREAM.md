# Upstream spec

| Path | What it is | Source | Version (in file) | Added / last changed |
|---|---|---|---|---|
| `references/yaml/` (69 files; entry `schemas/v2/base.yaml`) | cnMaestro RESTful API v2, OpenAPI 3.0.0, 132 paths, all `$ref`s inside the tree | Mirrored from a live cnMaestro 5.2.0 install: the on-box Swagger/OpenAPI assets behind its API docs UI (per SKILL.md). No public URL recorded: source unverified | title "cnMaestro RESTful API", `info.version` 5.2.0 | 2026-08-26 / 2026-08-26 |

- Exact download date unknown. The added date is the repo's first commit, so it only bounds the fetch.
- Refresh: "Updating the bundled spec" in `SKILL.md`. After a cnMaestro upgrade, re-pull the yaml tree from the
  instance's API docs assets, replace `references/yaml/` wholesale, spot-check the `base.yaml` path count,
  and keep the version note in `SKILL.md` in sync.
- The spec lags real cnMaestro behavior; see `references/overview.md`.
