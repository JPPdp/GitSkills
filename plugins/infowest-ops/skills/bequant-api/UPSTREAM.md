# Upstream source

No spec file is bundled. `references/bqn-api.md` is a hand-written summary.

| What | Source | Version | Taken |
|---|---|---|---|
| BQN REST API reference (endpoints, fields, units) | https://bqn-api-rest.readme.io (each page's embedded OpenAPI 3.1 JSON; `https://bqn-api-rest.readme.io/llms.txt` lists every page) | spec `info.version` R5.3-4169-1 | 2026-12-16 |
| Enabling REST and creating a user on the BQN | https://www.bequant.com/docs/rest#rest-configuration (linked from the reference) | n/a | 2026-12-16 |
| Release notes, for REST changes per version | https://www.bequant.com/docs/software-releases | up to 5.5; the last REST change is in 5.3 | 2026-12-16 |
| Live behavior | InfoWest's BQN, GET requests only | R5.4.1 | 2026-12-16 |

Refresh: check the release notes for REST changes, then compare the operations listed in `llms.txt`
against the read and write tables in `references/bqn-api.md`, and check whether the spec version
string has changed. New GET operations go into `bqn.py`. Write operations stay out of the CLI. After
a BQN upgrade, recheck the "departs from the docs" table against the box.
