# The official n8n CLI (`@n8n/cli`, binary `n8n-cli`)

A thin client over the same public API this skill's `n8n.py` uses. It is **not** the server's
own `n8n export:workflow` / `n8n import:workflow` commands (those run on the n8n host with
database access and bypass permissions); `n8n-cli` talks to a running instance over HTTPS with
an API key and respects that key's rights. Version 0.x — the surface still moves between
releases (0.1.0 in 2026-03, 0.19.0 by 2026-09-21, 0.28.0 on 2026-11-24, which renamed every
`package` policy flag), which is why the skill's own CLI stays the default and this one is
optional. **Nothing in this skill requires it**: `n8n.py package export|inspect|import|import-selection`
covers the one area that used to need it (see SKILL.md, "Packages"), and promotions are plain
JSON reachable with `n8n.py raw`. Reach for `n8n-cli` only if someone already has it and wants
its `--jq`/`--stdin` piping.

## Install / run

```bash
npx -y @n8n/cli@latest --help          # no install; fine for occasional use
npm install -g @n8n/cli                # persistent; Node via nvm on Linux/macOS
which n8n-cli || echo "not installed"  # check before assuming it exists
```

Don't install it on a user's behalf; ask, or use `npx`. On Windows the binary is
`n8n-cli.cmd` under npm's global prefix and works from Git Bash.

## Auth (resolution order)

1. flags `--url` / `--apiKey`
2. env `N8N_URL` and `N8N_API_KEY`
3. `~/.n8n-cli/config.json` written by `n8n-cli login` (interactive) or
   `n8n-cli config set-url <url>` + `config set-api-key <key>`; `config show` to inspect.

It does **not** read `~/.config/infowest/.env`. The shared file uses `N8N_API_URL`; either
export `N8N_URL` from the same value or let `n8n-cli login` store it. Note `N8N_URL` is the
instance base (`https://n8n.infowest.com`), no `/api/v1`. One config = one instance; there is
no named-profile switch, so a second instance means flags or env vars per call.

`login` saves the **public API key** (not an OAuth grant — that is the MCP's separate credential),
so once you have run it the same key exists in two places: the shared env file that `n8n.py` and
any REST script read, and `~/.n8n-cli/config.json`. **Rotating the key means updating both** —
re-run `n8n-cli login` after changing the shared file, or the CLI keeps presenting the old key
until something exports `N8N_API_KEY` over it.

`url` and `apiKey` resolve **independently** (`dist/config.js`: each falls through flag -> env ->
config on its own; the file is skipped only when *both* flags are given). So `n8n-cli workflow
list --url https://other-host` runs with the saved production key against the other host. Never
pass `--url`/`-u` or `--apiKey`/`-k` on a workstation that has run `login` for InfoWest — if you
must talk to a second instance, export both `N8N_URL` and `N8N_API_KEY` for that call.

`--debug` prints each request URL and the response status/timing to stderr (0.19.0 does not print
the key header, contrary to an earlier version of this note). Still keep it out of anything that is
saved: it lists every webhook path and id, and the guarantee can change between 0.x releases.

## Commands (0.28)

| Topic | Subcommands |
|---|---|
| `workflow` | `list [--active] [--tag] [--name] [--limit]`, `get ID`, `create --file f.json \| --stdin`, `update ID --file \| --stdin`, `delete ID`, `activate ID`, `deactivate ID`, `tags ID`, `transfer ID` |
| `execution` | `list [--workflow ID] [--status canceled\|error\|running\|success\|waiting] [--limit]`, `get ID [--includeData]`, `retry ID`, `stop ID`, `delete ID` |
| `credential` | `list`, `get`, `schema TYPE`, `create`, `delete`, `transfer` |
| `project` | `list`, `get`, `create`, `update`, `delete`, `members`, `add-member`, `remove-member` |
| `tag`, `variable` | `list`, `create`, `update`, `delete` |
| `data-table` | `list`, `get`, `create`, `delete`, `rows`, `add-rows`, `update-rows`, `upsert-rows`, `delete-rows` |
| `user` | `list`, `get` |
| `package` (beta) | `export`, `import`, `import-selection` — `.n8np` bundles, see below (prefer `n8n.py package`) |
| `promotion-provider` | `list`, `get`, `create`, `update`, `delete`, `list-repositories`, `list-branches` (GitLab providers only) |
| `promotion-environment` | `list`, `get`, `create`, `update`, `delete`, `connect`, `disconnect`, `list-projects`, `add-project`, `remove-project`, `list-changes`, `promote`, `promote-selection`, `apply`, `apply-continue`, `apply-selection`, `apply-selection-continue`, `list-missing-projects`, `create-missing-projects`. **License-gated here** (`403 feat:promotions`, 2026-11-24); see "Promotions" below |
| `source-control` | `pull` (overwrites the instance to match the branch). Never run it against `n8n.infowest.com`. `git-connections` (0.19) is gone in 0.28 |
| `skill` | `install [--global] [--target claude-code\|cursor\|windsurf]` |
| top level | `audit`, `login`, `logout`, `config` |

Global flags on every command: `--format table|json|id-only` (json is automatic when stdout
is piped), `--json`, `--jq '<filter>'` (built-in jq-style filter, implies json), `--quiet`,
`--noHeader`, `--debug` (request URLs + response status to stderr; see above).

`--jq` is a **path-only** filter (`.[0].id`, `.[].name`, `.nodes[].type`), not jq: an object
projection such as `.[] | {id,name}` returns `[null]`, and `.[].id` returns a JSON array. For
projections pipe `--format=json` into real `jq`; for newline-separated ids use `--format=id-only`
(verified 0.19.0, 2026-09-21).

`id-only` is made for piping:

```bash
n8n-cli workflow list --tag=temp --format=id-only | xargs -I{} n8n-cli workflow deactivate {}
cat wf.json | n8n-cli workflow update Ab12Cd34 --stdin
n8n-cli execution list --workflow=Ab12Cd34 --status=error --limit=10 --jq '.[].id'
```

`workflow activate/deactivate` are the CLI's names for publish/unpublish; `activate` promotes the
whole current draft, exactly like the REST route, so read the draft back first. The CLI sends that
POST with **no body** (`client.js` `post(path)`), though it always sets
`Content-Type: application/json`, so the 415 that a bare `curl` POST hits does not apply here;
whether the instance accepts the empty body has not been verified — prefer `n8n.py publish` until
it is. `workflow tags <id> --set=id,id` replaces the whole tag set by tag **id**. `workflow list
--name=X` is a server-side **substring** match (`--name=capplan` matched 29 workflows) and lists
other users' workflows too (verified 2026-09-21). `execution list
--status` lacks `crashed` and `new`, and there is no `--since`; use `n8n.py executions` or
`raw` for those filters.

## `package export` / `package import` (beta)

Moves workflows, folders, Agents or whole projects between instances as one `.n8np` file,
resolving credentials, variables, tags, data tables and folders on the target by policy instead
of hand-editing IDs. **Use `n8n.py package` for this** (same endpoints, snapshot-safe export
defaults, an offline `inspect`, and an import that previews by default and needs `--yes`). This
section is the CLI's own syntax, for reading other people's commands.

0.28 renamed every policy flag; the 0.19 names (`--workflowVersionPolicy`,
`--missingWorkflowDependencyPolicy`, `--workflowConflictPolicy`, `--workflowPublishingPolicy`,
`--workflowIdPolicy`) now fail with `Nonexistent flag`, and the server rejects the old form-field
names too. Flags accept camelCase or kebab-case.

```bash
# value-less folder snapshot (what n8n.py package export does by default)
n8n-cli package export --folderId <folderId> -o <dir>/<name>.n8np \
    --includeVariableValues=false --credentialExportPolicy no-values \
    --versionPolicy prefer-published --dependencyPolicy reference-only
n8n-cli package import --file <name>.n8np -p <targetProjectId> \
    --conflictPolicy fail --publishingPolicy unpublish-all \
    --credentialMatchingMode name-and-type --credentialMissingMode create-stub
```

- **Export selection**: `-w/--workflowId`, `--folderId`, `--agentId`, or `-p/--projectId`
  (projects can't be mixed with the others). Each is repeatable, not comma-separated, max 300.
- **Export policies**: `--versionPolicy latest|published-strict|prefer-published|ignore-unpublished`
  (default `latest` = drafts, not what runs), `--dependencyPolicy fail|reference-only|include-in-package`
  (default `fail` aborts on any sub-workflow outside the selection), `--credentialExportPolicy
  expression-values-only|no-values` (instance default `expression-values-only`),
  `--includeVariableValues` (default **true**), `--includeTags` (default true), `--includeArchived`
  (default false). The defaults are not a safe snapshot. `-o` overwrites silently.
- **Export scopes**: `workflow:export` (also folders), `agent:export`, `project:export`, and
  `variable:list` when variable values travel. A personal key on this instance has them.
- **Import**: `--file` (no short flag: `-f` is `--format`), `-p/--projectId`, `--folderId`,
  `--conflictPolicy new-version|fail|skip` (required by the server), `--publishingPolicy
  preserve-published-state|match-source|publish-all|unpublish-all`, `--idPolicy source` (the only
  value: **every import matches by source id**, so importing back into the same instance versions
  over the originals), `--missingNodeTypeMode`, `--projectConflictPolicy`, `--folderConflictPolicy`,
  `--overwriteDeletionPolicy archive|hard-delete`, `--credentialMatchingMode id-only|name-and-type|type-only`
  (default `id-only`), `--credentialMissingMode`, `--credentialConflictPolicy`,
  `--dataTableMatchingMode by-id`, `--dataTableMissingMode`, `--dataTableSchemaConflictPolicy`,
  `--variableMissingMode`, `--variableConflictPolicy`, `--variableParentPolicy`, `--tagMissingMode`,
  `--tagConflictPolicy`, `--bindings '{"credentials":{"<srcId>":"<targetId>"}}'`.
  `--dataTableSchemaConflictPolicy overwrite` drops or retypes columns (and their values) for
  every workflow using that table.
- **`import-selection`** takes a *project* package and imports chosen workflows into one project:
  `--selectedProjectId` (required), `--selectedWorkflowIds`, `--deletedWorkflowIds`,
  `--conflictPolicy`, `--overwriteDeletionPolicy`. Credentials and variables must already exist.
- There is no dry run on either side. Import refuses the whole package (nothing written) and
  prints every issue when it can't resolve something; a publication failure still returns 200
  with `publishing.state: failed` per workflow.

The `.n8np` is a gzipped tar: `manifest.json` (counts, `sourceN8nVersion`, `requirements`),
`folders/<slug-id>/folder.json`, `.../workflows/<slug-id>/{workflow.json,workflow-metadata.json}`,
`credentials/<slug-id>/credential.json` holding only `{id,name,type}` under `no-values`.
Folder-scoped export worked here on 2026-09-21; `-p <projectId>` export failed under the old
community license (`feat:projectRole:admin`) and hasn't been retried since the Business upgrade.

## Promotions (0.28, license-gated here)

Promotions move team projects between instances through a Git repo: a **provider** holds the Git
credentials (`git` over SSH/token, or `gitlab` with an access token that can list repos and
branches), an **environment** binds one direction (`promote` = export all team projects and
push; `apply` = reset to the branch tip and import, **overwriting the instance to match**). On
n8n.infowest.com every route answers `403 ... feat:promotions` (verified 2026-11-24 with
`n8n.py raw GET /promotions/providers`): the Business license doesn't include it. If that
changes, these are plain JSON routes, so `n8n.py raw` plus `n8n.py spec promotions -v` drive
them without the CLI:

| CLI | REST |
|---|---|
| `promotion-provider list` / `get <id>` | `GET /promotions/providers[/{id}]` (only `get` returns the SSH public key) |
| `promotion-provider list-branches <id> <repo>` | `GET /promotions/providers/{id}/repositories/{repo}/branches`; percent-encode `acme/flows` as `acme%2Fflows` yourself |
| `promotion-environment list-changes <projectId> apply` | `GET /promotions/projects/{projectId}/changes/apply` |
| `promotion-environment promote <envId>` | `POST /promotions/environments/{envId}/promote` |
| `promotion-environment apply <envId>` | `POST /promotions/environments/{envId}/apply` with `expectedSource` |

Review-then-apply: take `commitSha` and `source` from the same `list-changes --json` response,
then apply with all three `--expected-environment-id/--expected-branch/--expected-commit-sha`
(full SHA). The CLI's exit 3 (`source-changed`) and 4 (`blocked`: bindings, access or conflicts
to resolve, then `apply-continue`) are derived from the response's `status`; through `raw`, read
`status` yourself, because nothing is imported in either case. `--confirm-destructive-changes`
lets an apply drop data-table columns and delete team projects the package lacks. Treat
`promote` and every `apply*` against `n8n.infowest.com` as a production change that needs an
explicit go-ahead.

## Command cookbook (from n8n's bundled agent skill)

`n8n-cli skill install [--global] [--target claude-code|cursor|windsurf]` writes n8n's own
`n8n-cli` skill (428 lines in 0.28; 0.19's 268 plus a Promotions section) into `.claude/skills/`
so `/n8n-cli` loads it. Don't install it alongside this skill: its description competes for the
same requests, and its `allowed-tools: Bash(n8n-cli:*)` pre-approves every CLI write (deletes,
updates, `promotion-environment apply`) with no permission prompt. Its content is folded in here so this skill is
enough on its own; nothing in it knows InfoWest's instance, env file, or the workflows repo.

```bash
# workflows
n8n-cli workflow list --active --tag=production --name="Sonar" --limit=5
n8n-cli workflow get <id> --jq '.nodes[].name'          # full JSON incl. nodes/connections; --json > backup.json
n8n-cli workflow create --file=workflow.json            # or: cat workflow.json | n8n-cli workflow create --stdin
n8n-cli workflow get <id> --json | jq '.name = "Renamed"' | n8n-cli workflow update <id> --stdin
n8n-cli workflow activate <id> ; n8n-cli workflow deactivate <id> ; n8n-cli workflow delete <id>
n8n-cli workflow transfer <id> --project=<projectId> ; n8n-cli workflow tags <id>
# executions
n8n-cli execution list --workflow=<id> --status=error --limit=10   # canceled|error|running|success|waiting
n8n-cli execution get <id> [--includeData] ; n8n-cli execution retry <id> ; execution stop <id> ; execution delete <id>
# credentials (secrets never readable; schema tells you what create needs)
n8n-cli credential list ; n8n-cli credential get <id> ; n8n-cli credential schema slackApi
n8n-cli credential create --type=notionApi --name='My Notion' --data='{"apiKey":"..."}'   # or --file / --stdin
n8n-cli credential delete <id> ; n8n-cli credential transfer <id> --project=<projectId>
# projects / members, tags, variables (license-gated; answer on this instance's Business plan since 2026-10)
n8n-cli project list|get|create --name=X|update <id> --name=Y|delete <id>
n8n-cli project members <id> ; project add-member <id> --user=<userId> --role=<role> ; project remove-member <id> --user=<userId>
n8n-cli tag list|create --name=production|update <id> --name=staging|delete <id>
n8n-cli variable list|create --key=K --value=V|update <id> --key=K --value=V|delete <id>
# data tables
n8n-cli data-table list|get <id>|delete <id>
n8n-cli data-table create --name=Inventory --columns='[{"name":"item","type":"string"},{"name":"qty","type":"number"}]'
n8n-cli data-table rows <id> [--search=..] [--filter='{json}'] ; add-rows <id> --file=rows.json ; update-rows ; upsert-rows
n8n-cli data-table delete-rows <id> --filter='{"type":"and","filters":[{"columnName":"status","condition":"eq","value":"archived"}]}'
#   (n8n's bundled skill says --ids=r1,r2 — that flag does not exist in 0.19.0 or 0.28.0. delete-rows hits
#    DELETE /data-tables/{id}/rows/delete with filter + returnData as query params; the CLI has no
#    --dryRun flag, so preview with: n8n.py raw DELETE /data-tables/<id>/rows/delete --param 'filter={..}' --param dryRun=true)
# users, audit, source control, config
n8n-cli user list ; n8n-cli user get <id>
n8n-cli audit --categories=credentials,nodes
n8n-cli source-control pull
n8n-cli config show ; n8n-cli config set-url <url> ; n8n-cli config set-api-key <key> ; n8n-cli login ; n8n-cli logout
```

Composability notes from that skill: output is JSON automatically when stdout is not a TTY;
`--jq` filters without needing jq installed; `--no-header` (`--noHeader` in 0.19's help) for
`awk`; `--debug 2>debug.log` for HTTP detail. Workflow JSON it expects is the API shape —
`name`, `nodes[]` (`type` like `n8n-nodes-base.httpRequest`, `position`, `parameters`) and
`connections` keyed by source node name — and it does *not* strip read-only fields or
whitelist `settings` for you, so pipe a freshly fetched workflow through `jq` edits rather
than a saved copy with `id`/`active`/`tags` still in it, or use `n8n.py update` which does.
