# Review checklist

Two parts. **Repo rules** come from CLAUDE.md and are must-fix. **Heuristics** are the defect patterns past reviews kept finding, listed most frequent first. A heuristic finding is a nit unless you reproduced it as a real bug, which makes it should-fix. The exception is a write that gets past a read-only guard: that is must-fix (SKILL.md Step 3).

When a rule here and CLAUDE.md disagree, CLAUDE.md wins. Fix this file.

## Repo rules (must-fix)

### Audience and PII
- Any employee can read the repo. Sample data is synthetic: 555 phone numbers, fake account IDs, tenants and addresses, `A1B2C3`-style serials. Real production identifiers (ONT serials, account numbers, site aliases) get swapped for fakes unless the user approves keeping them.
  - **Carve-out:** a skill's instance reference (`references/infowest-instance.md`, `instance-facts.md` and similar) may name InfoWest's own network devices, sites and circuits, since that is its job. Customer-identifying data (a customer's name, tenant, account or circuit description) is still swapped there.
  - **Approved keeps** (don't re-flag): tarana-deploy's site aliases in its naming standard (2026-11-12); the office main line `435-674-0165` (published company number); sage-intacct-api's business records (vendor, PO and item IDs, crew pseudo-customer IDs; 2026-11-12).
- Employees' infowest.com work emails and ClickUp/GitLab IDs are allowed where a skill needs them (e.g. iw-clickup `people.md`). Personal contact info is not.
- No personal workstation paths (`~/ai-dev/...`) or a maintainer's shell setup presented as everyone's. Point at the repo on git.infowest.dev instead.
- Eval files too: no realistic names or non-555 phone-shaped numbers, even as fabricated test values.
- No employee personal contact info, and no editorial commentary about named people. Watch for framing like "X's login" or "X decided", where a role or a neutral phrasing fits.

### Credentials and env files
- The three `env.example` copies (repo root, `plugins/infowest-ops/`, `plugins/infowest-dev/`) stay in sync. Compare them with `md5sum`.
- `.env.sample` / `.env.example` values are plain `KEY=`, never `export KEY=`.
- `_load_infowest_env()` stays byte-identical across every script that has it.
- Multi-instance CLIs (`calix-smx-api`, `cnmaestro-api`) keep instances in the script's built-in `INSTANCES` table, overridable via `<PREFIX>_<SLUG>_URL`. No side config file. A new override var gets a mention in the README.

### Packs and listing
- No `version` field in any pack's `plugin.json`.
- A new skill goes in the pack for its audience, and the README pack table is updated. `marketplace.json` changes only for a new pack.
- A new InfoWest-specific skill is named `iw-<name>`, not `infowest-<name>`. Vendor- or system-named skills (`*-api`, `ams-db`, `tarana`) stay unprefixed. A skill-improve MR that still names an `infowest-*` skill came from an older plugin version: the branch and paths need retargeting to the `iw-` name before merge. Pack and marketplace names keep `infowest`.
- iw-snmp-traps was folded into iw-network-logs (2026-12-03). A skill-improve branch or MR still naming `iw-snmp-traps` is retargeted to `plugins/infowest-ops/skills/iw-network-logs/` before merge.
- Descriptions near 600 chars. `check_skills.py` warns above 700, and the hard cap is 1024.
- Parked skills (see CLAUDE.md "Parked") are not brought back.

### Code and vendored content
- `*-api` CLIs are stdlib-only Python. Every bundled script (docx/pptx included) is cross-platform: no hardcoded `/tmp`, an XDG fallback for caches, no bare binary assumptions (route LibreOffice through `scripts/office/soffice.py`), and text-mode `open()` always passes `encoding="utf-8"` (Windows defaults to cp1252).
- Vendored upstream content, including bundled vendor API specs, is pinned in a `<skill>/UPSTREAM.md` (source URL, or "source unverified", plus date). docx/pptx syncs are cherry-picked, and `scripts/office/soffice.py` is preserved. Every copy of `soffice.py` (docx, pptx, and any skill that bundles one, e.g. iw-pet-finalize) stays byte-identical: `md5sum plugins/*/skills/*/scripts/office/soffice.py` shows one hash.
- Generated files are not hand-edited (e.g. n8n-api `references/api-endpoints.md`). When a generator or its input changes, the regenerated output is committed with it, and a second run gives no diff.
- n8n write commands are tested only against a throwaway the user names.
- Bundled tests (`test_*.py` / `test_*.js` under `plugins/*/skills/*/`) pass offline, with no credentials. CI's `skill-tests` job runs them on the MR merged with its target branch, but only the target as it was when that pipeline ran: if main has moved since, re-run the pipeline or run `scripts/run_skill_tests.py` in a worktree of the merge (the !345 case). MR pipelines take `.gitlab-ci.yml` from the source branch, so a branch cut before the job existed (2026-12-17) has no `skill-tests` job and goes green on `validate` alone: confirm the job is in the pipeline, or run the tests on a local merge. A test that needs network or a credential goes in the runner's `SKIP` table with its reason, not into CI as a failure.

## Heuristics (judgment)

1. **Doc drift and incomplete propagation** (most common).
   - A sibling skill or reference now contradicts the change.
   - Endpoint counts, tables or rows that weren't updated.
   - Stale dates and headings.
   - Leftovers from a rename.
   - An MR description that covers only the first commit.
2. **Overstated or unsourced claims.**
   - "only way", "proves", "always": would "practical way" or "suggests" be accurate?
   - A claim contradicted by the example next to it.
   - An unverified fact stated flatly where the skill's own convention tags or dates its facts.
   - A "settled" or "decided" standard dated by the contributor, which needs the maintainer's confirmation.
   - Wording that will go stale (a "3 or 4 digit" ID that will grow).
   - A "no marker", "silent" or "never returns" claim about an API: check it against the bundled vendor spec when there is one.
   - A skill asserting which system is primary or authoritative after the business changed course (e.g. which CRM is in use).
3. **Script bugs that return a wrong answer silently.**
   - `x or 10` turning a real 0 into a default.
   - A broad `except` that falls back quietly.
   - Row or page caps hit without a warning.
   - Timezone cutoffs (UTC vs. Mountain or Eastern).
   - `rows[0]` on a possibly empty list.
   - Flags ignored in combination (`--cols` with `--json`).
   - A half-given range silently dropped.
   - Exit 0 with "(no rows)" when the sweep read nothing, or swallowed every per-item error.
   - A 2xx response whose body carries per-item failures, treated as success.
   - Duplicate keys collapsing in a dict (repeated query params, duplicate column names, duplicate target ids).
   - Client-side filtering applied after a row cap.
   - A partial fix: when a commit fixes one instance of a pattern, grep the file for the rest.
4. **Gaps in read-only and write guards.**
   - Allowlists matched by prefix or regex. Use exact sets, or anchored `fullmatch` with `[^/#?]+` segments (never prefix or `(/.*)?` tails), on the normalized path that is actually sent.
   - `..` path traversal, including percent-encoded `%2e`/`%2f`, `//` and `./`. Refuse, don't resolve.
   - The checked string differing from the sent URL: a `#` fragment (urllib drops it), an inline `?query`, case.
   - A "read" POST that is really a write; check it against the spec.
   - A GET with a side effect (LibreNMS `discover`) or one that mints a credential for another API (Intacct's XML session id). A GET-only guard passes both.
   - SQL guards: first-keyword checks miss `INTO OUTFILE`, `FOR UPDATE`, `LOCK IN SHARE MODE`, client backslash commands; regex literal stripping misses dialect quoting (`\'`, `E''`, `"..."`, `$$`) and MySQL `/*! */` comments, which the server executes.
   - An escape-hatch `raw`/`get` subcommand that skips the gate the named subcommands use, or a write path that skips the shared gate function.
   - A confirmation prompt gated on `isatty()`: under an agent's shell it silently never asks.
   - A free-looking endpoint whose spec body spends credits or quota.
   - Secrets on stdout, in logs, or in `ps`.
   - A scope filter that one subcommand skips.
5. **Data handling.**
   - Over-broad pulls (every custom field, including security answers).
   - Output files written into the cwd or a repo when they can hold customer data.
   - Metadata in binary assets (DXF "last saved by", user paths).
   - R2018+ DWG/DWT files are compressed, so inspect the matching DXF for metadata instead.
   - Fonts and images: the font name table and source match what the docs and OFL claim; strip PNG tEXt/zTXt/EXIF chunks that carry tool or screenshot metadata.
   - Commit author emails.
6. **Evals.**
   - Behavior changes keep `evals.json` coherent.
   - Existing assertions don't reward the old wording.
   - New guidance that's easy to get wrong has an eval.
   - An eval that rewards behaviour the skill now forbids is should-fix, not a nit.
   - An eval whose fixture breaks the skill's own precondition, or that depends on another skill's state (a fix there silently stales it).
   - When an enum or table is copied from another skill's authoritative reference, re-check it against that reference.
7. **Triggering.**
   - The description overlaps a sibling skill's and would win queries meant for it.
   - The skill points to skills the target audience won't have installed, or that don't exist. A claude.ai-mirrored skill pointing at Claude Code-only `*-api`/DB skills counts.
8. **Cross-platform smells in docs.** `jq`-only recipes, chmod-only security (meaningless on Windows), Linux-only paths.
9. **Env-file trap.** An inline `# comment` on a `KEY=` line becomes part of the value, because the shared loader keeps it. That includes setup blocks in SKILL.md and references that users copy into the env file. `check_skills.py` now fails on these.

## Tiering notes

- Docs-only skills: a contradiction between two of the skill's own files (or with its stated default) counts as the reproduction, so a doc error with real security or correctness weight can be should-fix.
- In a whole-tree audit, docs that claim behaviour the script lacks are should-fix (in an MR they'd be "doesn't do what it claims", must-fix).
