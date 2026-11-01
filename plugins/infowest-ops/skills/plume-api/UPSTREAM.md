# Upstream spec

| File | What it is | Source | Version (in file) | Added / last changed |
|---|---|---|---|---|
| `references/specs/plume-gamma-customer.json` | Plume Cloud (Gamma) customer API, Swagger 2.0, 840 operations | Live spec served by Plume Cloud, behind Plume's partner login (per SKILL.md). URL not recorded: source unverified | title "customer", `info.version` 1.166.0 | 2026-11-10 / 2026-11-10 |

- Partner-gated: keep in this private repo only.
- Refresh: `python3 scripts/plume.py spec -o references/specs/plume-gamma-customer.json`, then
  `python3 scripts/gen_path_index.py` to regenerate `references/path-index.md` (never hand-edit it).
