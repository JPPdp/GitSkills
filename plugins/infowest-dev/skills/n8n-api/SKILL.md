---
name: n8n-api
description: >-
  Work with InfoWest's n8n (n8n.infowest.com) through its REST API, the official `@n8n/cli`, and its
  instance-level MCP server: list, inspect, create, update, publish, archive and version workflows;
  deploy JSON safely; push a node's prompt or Code body; debug failed executions; count or read
  data-table rows. Use whenever the user mentions n8n, a workflow ID/URL, iwbot or a named workflow,
  "why did the workflow fail", an unpublished draft, n8n API keys, connecting Claude to n8n, or when
  n8n MCP tools (mcp__n8n__*, mcp__claude_ai_n8n__*) are present.
  NOT for authoring node parameters or workflow logic (n8n's skills plugin).
---

# n8n public API

Query and manage InfoWest's n8n (`https://n8n.infowest.com`, self-hosted 2.x) through its
public REST API. Reads are free. **Writes change production automation**: publishing turns
triggers on, a PUT replaces the whole workflow and, on a published one, republishes it, and
deleting an execution or workflow is permanent (archive is the soft option). Show the user what
a write will touch and get their go-ahead before running it.

Three clients, pick by situation:

- **`scripts/n8n.py`** (bundled, stdlib Python, zero install) — the default. Curated tables,
  cursor paging, error hints, and execution output that stays summarized until you ask for a
  node's items. Works on any machine that runs Claude Code.
- **`n8n-cli`** (official `@n8n/cli`, npm) — optional, and nothing in this skill needs it:
  `n8n.py` covers its package export/import natively. Use it only when it's installed
  (`which n8n-cli`) and the user asks for it, e.g. for `--jq`/`--stdin` pipelines. Don't install it on the
  user's behalf, and don't install n8n's bundled `n8n-cli` skill beside this one (it
  pre-approves every CLI write); `npx -y @n8n/cli` works without a global install. It wants `N8N_URL`
  (instance base, no `/api/v1`) — `N8N_URL="${N8N_API_URL%/api/v1}"` if only the shared var is
  set. Command reference, incl. n8n's own bundled agent skill: `references/n8n-cli.md`.
- **Official n8n MCP server** (`mcp__n8n__*` in Claude Code, `mcp__claude_ai_n8n__*` in
  claude.ai) — when its tools are in the session. Not a third way to do the same things: it is
  the only client that builds/edits workflows with node-aware validation, runs manual-trigger
  workflows headlessly, tests with pinned data, diffs/restores versions, changes data-table
  columns and folders, and builds n8n Agents. It cannot do users, audit, credential writes,
  execution retry/stop, transfers/migrate, package export, or bulk paging — those stay on
  the API. It only reads workflows whose **Available in MCP** toggle is on. Setup, tool map,
  live-verified instance behavior, and n8n's companion `n8n-skills` plugin:
  `references/n8n-mcp.md`. Read it before recommending how someone connects Claude to n8n.

The community `n8n-mcp` npm package is a fourth thing you may still meet in older transcripts
or repos; the workflows repo retired it in 2026-09. Don't add it to anything new — the
official server and this CLI cover it, minus its template library. `references/n8n-mcp.md` tells the three apart.

## Setup

Auto-loaded from `~/.config/infowest/.env` (exported vars win):

```bash
# default if unset; /api/v1 suffix optional
N8N_API_URL=https://n8n.infowest.com
# n8n > Settings > n8n API > Create an API key
N8N_API_KEY=...
# folder id for throwaway probe workflows (n8n.py folders)
N8N_SCRATCH_FOLDER=...
# value of the "IWbot Eval Token" header-auth credential (probe webhooks)
IWBOT_EVAL_TOKEN=...
```

Keys are created per user in the n8n UI with a label and an expiry; a key inherits everything
its user can do (scopes are an enterprise feature — on this instance a key is as powerful as
the user). Treat it like that user's password: never on a command line, never in a file in a
repo. The n8n workflows repo and the community `n8n-mcp` package use the same `N8N_API_URL` /
`N8N_API_KEY` names, so one key serves all three; the official CLI reads `N8N_URL` instead (see
the CLI reference). The official MCP server does not use this key at all: it authenticates by
OAuth as your n8n user (or its own bearer token) — see `references/n8n-mcp.md`.

## Usage

```bash
python3 <skill-dir>/scripts/n8n.py <command> [options]
```

Default output is a table of curated columns; `--all-columns` shows every field, `--json`
raw JSON, `--csv` a spreadsheet export. In `executions` rows `started` and `took` are display
strings; `--json` also carries `startedAt`, `stoppedAt` and numeric `seconds`, and
`--json --all-columns` every API field. Row counts go to stderr. Workflow and execution IDs are
what the editor URL shows: `https://n8n.infowest.com/workflow/<id>` and
`/workflow/<id>/executions/<execId>`. Execution ids are numeric and workflow ids are alphanumeric
strings (usually 16 characters), so a number someone calls a workflow ("error on workflow
1165885") is an execution: `execution <n>` names its `workflowId`.

### Find and inspect workflows

```bash
python3 scripts/n8n.py workflows                          # all non-archived, newest first
python3 scripts/n8n.py workflows --active --name sonar    # published ones whose name contains "sonar"
python3 scripts/n8n.py workflows --tag production
python3 scripts/n8n.py workflows --drafts --all           # published ones with an unpublished draft (what still needs deploying)
python3 scripts/n8n.py workflow Ab12Cd34                  # header + one row per node (type, version, credentials)
python3 scripts/n8n.py workflow Ab12Cd34 --save wf.json   # full JSON to disk (what create/update consume)
python3 scripts/n8n.py history Ab12Cd34                   # version history; version Ab12Cd34 <versionId> --save old.json
python3 scripts/n8n.py tags; python3 scripts/n8n.py tag Ab12Cd34 --set production noc
```

`workflow` never prints node parameters — they carry prompts, SQL and expressions that run
to thousands of lines. `--save` the JSON and read the node you need. `--name` is a
case-insensitive substring filter applied client-side to each page, and `--limit` counts
matching rows, so a match deep in the list is still found; a warning on stderr says when the
limit cut the list short. The API also has a server-side `name` query
(`references/api-endpoints.md`, `GET /workflows`), a substring match per `references/n8n-cli.md`
whose case handling is unverified here: `raw GET /workflows --param name=<text> --all`.
`--tag` and `--active` are server-side. Archived workflows are hidden unless `--archived`.

### Executions: "why did it fail?"

```bash
python3 scripts/n8n.py executions --workflow Ab12Cd34 --status error --limit 10
python3 scripts/n8n.py executions --since 2026-09-20T00:00:00Z --status running
python3 scripts/n8n.py executions --workflow Ab12Cd34 --summary --since 2026-09-20T20:00:00Z --until 2026-09-20T21:00:00Z   # window: status counts, per-node runs/errors, model tokens (counts only)
python3 scripts/n8n.py execution 766287                   # metadata: status, mode, timing, retryOf
python3 scripts/n8n.py execution 766287 --data            # per-node: runs, item counts, ms, first error
python3 scripts/n8n.py execution 766287 --node "Sonar Lookup" --items 3   # that node's output items
python3 scripts/n8n.py execution 766287 --save exec.json  # everything, for grep/jq
python3 scripts/n8n.py retry 766287 [--latest]            # rerun as it ran, or with the latest workflow version
python3 scripts/n8n.py stop 766287
```

Execution data is the fastest way to blow up a session: one `includeData=true` on a
busy workflow is megabytes. Go metadata → `--data` summary → `--node` for the one node you
suspect, and reach for `--save` plus `jq`/grep instead of `--json`. Oversized executions
come back with no data unless `--full` (`ignoreDataSizeLimit`). `status` values:
`success`, `error`, `crashed`, `canceled`, `running`, `waiting`, `new`, `unknown`.
`mode` tells you who ran it (`trigger`, `webhook`, `manual`, `retry`, `integrated` = called
as a sub-workflow); a Code node's `$execution.mode` is a different field (`production` /
`test`, see `references/platform-gotchas.md`). `retryOf` links a retry to its original.
The list leaves out in-progress runs unless you pass `--status running`, so a watcher must
query that too (see `references/infowest-instance.md`, Executions).
`executions --summary` takes about 1.8 s per execution and prints only at the end. It refuses
more than `--limit` (default 200) unless `--all`, so run a wide window in the background, not
under the 2-minute Bash timeout.

An agent's model calls, parser output and tool invocations aren't on the node's `main` port —
they sit on `ai_languageModel`, `ai_outputParser` and `ai_tool`. `--node` reads every port and
says which one the items came from (an IF or Switch prints its items grouped by output,
`main[0]` / `main[1]`, with `--items` capping each), so "the agent returned nothing"
usually means you were looking at the wrong port. A sub-agent's own tool calls (arguments,
results, child execution id) are in the parent execution's `runData` too, and a multi-turn agent
that "remembers" tool results is usually misremembering them. Both are covered in
`references/platform-gotchas.md` under AI
nodes, as is a tool that errors `Invalid parameter key` on every call (a `$fromAI` key such as
`caller` that n8n reserves), a Guardrails node that refuses harmless input when its classifier
model errors, the fallback-model setup for model outages (and why a Gemini primary logs
`thought_signature` 400s once the fallback has called a tool), why Simple Memory forgets a thread
after an hour, how to tell whether Anthropic prompt caching is hitting, the Anthropic thinking-effort
setting (its per-model defaults when left unset) and its token cap, Haiku spending the whole cap
thinking on one large prompt, why a parser's autoFix model needs thinking off, why an agent can post a
"let me check" status line as its answer, capping memory replay with `maxTokensFromMemory`,
keeping pasted thread history from repeating in memory (a watermark in the prompt), Claude's
occasional empty-argument tool calls, and why a Gemini embeddings failure shows up as an
empty-vector insert error. Retention here is short: the nightly
syncs keep about one run, a busy workflow a few hours' worth, so investigate while it's fresh.

### Deploy: create, update, publish

```bash
python3 scripts/n8n.py create wf.json --folder <folderId>            # inactive draft, placed in a folder
python3 scripts/n8n.py update Ab12Cd34 wf.json --dry-run             # per-node change summary, writes nothing
python3 scripts/n8n.py update Ab12Cd34 wf.json --expect-nodes 31 --yes   # PUT: replace nodes/connections/settings
python3 scripts/n8n.py update Ab12Cd34 wf.json --draft --yes         # save without republishing a live workflow
python3 scripts/n8n.py diff Ab12Cd34 wf.json                         # what the server has vs what the file says
python3 scripts/n8n.py publish Ab12Cd34 ; python3 scripts/n8n.py unpublish Ab12Cd34
python3 scripts/n8n.py archive Ab12Cd34 [--undo] ; python3 scripts/n8n.py delete Ab12Cd34 --yes
```

**Always `--dry-run` first.** A PUT is a full replacement, so the interesting question is never
"did it succeed" but "what else did it change". The summary names every added, removed and
altered node, and a `~ node X: parameters/flags changed (typeVersion)` line on a node you
weren't touching means your local JSON is stale. A Code node whose script changed reads
`~ node X: jsCode 120 -> 140 chars` (or `pythonCode`), with `; also changed (typeVersion)`
appended when anything else on that node moved too. `--expect-nodes N` is a cheap second
opinion: it refuses before writing if the count is off. The real write then needs `--yes`, like every
other destructive command here; a dry run never does.

`update` refuses outright when the target is published and carries an **unpublished draft**
(`versionId != activeVersionId`) — someone has unsaved work in the editor and the PUT would
discard it. Check with them, then `--force`. Before writing it saves a pre-image next to your
input file, re-reads the workflow to make sure nothing moved underneath you, and afterwards
re-reads again and compares the deployed graph against what you sent, so a silently dropped
parameter fails loudly instead of shipping.

What the CLI does for you, because the API rejects otherwise-valid workflow JSON:

- **Read-only fields are stripped** from the body (`id`, `active`, `tags`, `versionId`,
  `createdAt`, `isArchived`, `meta`, `shared`, ...). Sending `active` is a 400: activation
  state only changes through `publish` / `unpublish`.
- **`settings` is whitelisted.** The schema is `additionalProperties: false`, so any key the
  server added on read (`availableInMCP`, unknown UI keys) 400s the whole PUT. Dropped keys
  are listed on stderr. `availableInMCP` (the workflow's **Available in MCP** toggle, which
  gates the official MCP server) cannot be changed through the API at all — omitting it does
  not clear it, so `update` drops it silently. `create` can't set it either: a new workflow is
  never exposed, and when the source JSON had it on, stderr says to flip the toggle by hand.
- **`update` carries over `name` and `settings`** from the live workflow when the file omits
  them, since a PUT is a full replacement.
- **Publishing validates**: a workflow with a missing credential or a broken node saves as a
  draft but refuses to publish with a per-node error. Removing the last trigger from a
  *published* workflow is rejected — unpublish first. Publish order matters too: a parent is
  refused until every sub-workflow its Execute Workflow nodes reference is published, and
  `settings.errorWorkflow` can only name a workflow that already has a published version — so
  publish leaves first, then the conductor.
- **Set `settings.timezone` on anything scheduled.** The instance default is
  `America/New_York`, so a Schedule Trigger without a per-workflow timezone fires two hours
  early for Mountain time, silently. And `settings.executionTimeout` is capped at 3600 s here;
  a longer value is rejected, so leave it unset on a long-running conductor.
- A PUT on a published workflow republishes it (the new version goes live immediately);
  `--draft` sends `?publishIfActive=false` (a query parameter; in the body it 400s) to leave the
  running version alone. A second `--draft` on top of your own draft needs `--force`: the
  draft-drift guard can't tell it from an unpublished UI edit.
- `/publish` and `/unpublish` are the current endpoints; `/activate` and `/deactivate` still
  work but are deprecated. The CLI falls back automatically on an older instance.
- Placement works on create **and** update: `parentFolderId` on `create --folder`, or in the
  JSON you `update` with, which relocates an existing workflow. Reading it back is the gap —
  REST reports no folder for any workflow, only per-folder counts, so use the official MCP's
  `search_workflows` (it returns `parentFolderId`) to see where something lives. To move a
  *published* workflow prefer the MCP's `move_workflows_to_folder`, since a PUT republishes.

Node parameters, expressions and typeVersions are someone else's domain: the official MCP's
builder tools plus n8n's `n8n-skills` plugin, or the workflows repo's `CLAUDE.md` and
`.claude/rules/` for InfoWest's own conventions. This skill moves JSON in and out; consult
those before editing what is inside. The failure modes that bite whichever one you use —
silently ignored parameter keys, fields stripped by `displayOptions`, a full PUT flattening a
trigger back to its default — are in `references/platform-gotchas.md`.

### Push one node's prompt or Code body

```bash
python3 scripts/n8n.py set-field Ab12Cd34 --node "Main Agent" --file prompt.md --dry-run
python3 scripts/n8n.py set-field Ab12Cd34 --node "Main Agent" --file prompt.md --yes
python3 scripts/n8n.py set-field Ab12Cd34 --node "Site Lookup" --field code --file tool.js \
    --description-file tool-desc.txt --yes
```

The most common write by far is "the prompt needs one more paragraph", and a whole-workflow
PUT is a heavy and risky way to do it. `set-field` fetches the live workflow, replaces exactly
one field on one node, and writes it back through the same gate as `update` (draft check,
pre-image, post-write verification that the stored text is byte-identical).

`--field system` is the default and lands where the node type keeps it: `options.systemMessage`
on an Agent or Agent Tool, the first message value on a Basic LLM Chain. `--field user` writes
the `text` field. `--field code` writes a JavaScript Code or Code Tool body raw (a Python Code
node is refused) — code is never an expression, so it gets no `=` prefix, and a JS body is parse-checked first when `node` is on
your PATH. Prompt fields do get the `=` prefix, which is also why the command refuses a file
that introduces new `{{` sequences: in an expression field those evaluate everywhere, including
inside code fences and HTML comments, so a literal `{{` is almost always a mistake.

Before writing a Python Code body, read `references/code-node-runtime.md`: the runner rejects
imports outside this instance's allowlist (runner env) by static scan (so `try/except` can't
save them), `_items` is the only helper (in all-items mode), and `timedelta` math segfaults the runner once the node holds a
large structure — each fails the node with no Python traceback.

### Run something that the API can't trigger

```bash
python3 scripts/n8n.py probe call Ef56Gh78 --payload '{"site":"WBH"}'      # a sub-workflow tool
python3 scripts/n8n.py probe sql --credential "IW-SDI (RO)" --sql "select count(*) from sites"
python3 scripts/n8n.py probe sql --credential "Authenticate Connection" --sql "SELECT COUNT(*) FROM sites"
```

Two things are unreachable from a workstation: a sub-workflow whose only entry point is an
Execute Workflow Trigger, and a database that is only reachable through a credential n8n holds.
`probe` solves both the same way — it builds a throwaway webhook-triggered workflow in the
scratch folder, publishes it, calls it, and deletes it in a `finally` — so you can test a tool
the way iwbot calls it, or reconcile a tool's numbers against the source of truth in the same
minute.

Set `N8N_SCRATCH_FOLDER` to the **Scratch** folder (or pass `--folder`); the command refuses to
create anything without one, because a throwaway in a production folder is how leaks happen.
Teardown retries the delete, since unpublishing is asynchronous and an immediate delete loses
the race.
A run that is killed rather than exiting (a stopped background job, a closed terminal) never
reaches its teardown, so its harness stays published; one killed between unpublish and delete
leaves it unpublished. After killing one, list leftovers with `n8n.py workflows --name TEMP- --all`
(`active=yes` ones are the urgent ones). `TEMP-` also names hand-built throwaways, so check the
name and updated time match the killed run, then remove it the way teardown does:
`n8n.py unpublish <id>` if it is still published, then `n8n.py delete <id> --yes` (2026-11-22: stopping an eval run left a
published probe in Scratch). The same sweep after any probing session is in
`references/infowest-instance.md`.

Each run pays that lifecycle once: create, publish, the 2 s wait, unpublish and delete cost
5-8 s, and the delete usually needs a 409 retry. Payloads you know up front go in one run
(repeat `--payload`, or `--sql`; they share one harness). Calls generated one at a time, such as an eval
replaying an agent's tool loop, should hold one harness open for the whole run rather than probe
per call: a Caller ID replay went from ~60 s to ~19 s a case, with one create/delete per run
instead of hundreds (2026-11-22). The workflows repo's `scripts/tool_probe.py` (v1.4.0+) `Session` does this.

The harness webhook is header-authenticated: it attaches the httpHeaderAuth credential
**IWbot Eval Token** and sends `X-IWbot-Eval-Token: $IWBOT_EVAL_TOKEN`, so a harness that leaks
past teardown is not an open endpoint running SQL through a live credential. Without the token
set, or if your n8n project can't see the credential, the command refuses before creating
anything. To use your own credential, pass `--auth-credential NAME|ID`. Pass `--auth-header`
too if that credential checks a different header name, because the API can't read it back.
`--no-auth` publishes the harness open; use it only as a deliberate choice. Any temporary webhook you build by
hand follows the same rule: attach that credential (webhook `authentication: headerAuth`,
`credentials.httpHeaderAuth`) rather than leaving the path as the only secret.

`probe sql` takes a Postgres or MySQL credential and reads the engine off it — the node type
and typeVersion follow from the credential's own type, so there is no engine flag to get wrong.
That makes it the way in to a database no workstation can reach directly: the AMS `authenticate`
MySQL DB through **Authenticate Connection** (see the `ams-db` skill for the schema and the
join traps), IW-SDI and IW-VectorDB through their Postgres credentials.

Each `--sql` is one statement, sent as its own request through the same throwaway workflow;
repeat `--sql` to batch several (a write plus the read-back that proves it, say). The statements
share no transaction, and a later one still runs after an earlier one fails, so don't batch
writes that depend on each other. Stdout is that
statement's result array for a single `--sql`, and a list of arrays, one per statement, for
several; with `--json`, each entry is wrapped as `{payload, seconds, out}`. A failing statement does not fail the command: the node runs with
`continueRegularOutput`, so the database error comes back as a `{"message": ..., "error": ...}`
object inside that statement's array and the exit code is still 0. After any write or DDL, check
the output for `"message"` and re-read the state (MySQL, for example, rejects
`ALGORITHM=INSTANT, LOCK=NONE` with `ER_WRONG_USAGE`, and that surfaces only as such an object).

The guard accepts the read-only statements: `SELECT`, `WITH`, and the schema
introspection you need when you can't reach the database any other way — `SHOW` (including
`SHOW CREATE TABLE`), `DESCRIBE`/`DESC`, and `EXPLAIN`. An `EXPLAIN` is only allowed over a
`SELECT`/`WITH` or a bare table name, because Postgres `EXPLAIN ANALYZE` runs the statement it
is given. It judges only the statement's code: one left-to-right pass reads comments, `'...'`
literals (with `''`, `\'`, Postgres `E'...'` and `$tag$...$tag$`) and quoted identifiers, under
every reading the server might use (MySQL with and without backslash escapes, Postgres), and the
statement must be read-only under each. It refuses an unclosed quote or comment and MySQL
`/*! ... */` / `/*M! ... */` comments, whose contents the server runs. Treat all of it as a guard against fat fingers, not a security boundary: point
`--credential` at a read-only role, and treat `--allow-write` against a production database as
the production write it is. On a MySQL credential it additionally refuses a query carrying a
`--` or `#` comment, because the mySql node answers one with zero rows and a green node —
indistinguishable from a legitimately empty result. On either engine it refuses `$$`, `$&` and a
`$` directly before a single quote or backtick: n8n rewrites those before the database sees the
statement (`$$body$$` arrives as `$body$`). Write `$q$...$q$` (with a space after the tag if the
body starts with `'`), or `chr(36)` / `CHAR(36)`. The usual trigger is a regex end anchor:
`~ '^olt-[0-9]+$'` becomes `~ ('^olt-[0-9]+' || chr(36))`.

Schema output is not redacted the way a purpose-built DB client's is: a `SHOW CREATE TABLE` or
`DESCRIBE` on a legacy schema can hand back column DEFAULTs holding SNMP communities, PSKs or
passwords. Read it before you paste it anywhere. Keep commentary in your local file, send the bare statement.

### Migrate workflows to another user

```bash
python3 scripts/n8n.py migrate Ab12Cd34 --to dev@infowest.com                 # dry run: closure + credential plan
python3 scripts/n8n.py migrate Ab12Cd34 --to dev@infowest.com --yes           # do it
python3 scripts/n8n.py migrate --all-from main@infowest.com --to dev@infowest.com --move-credentials --yes
```

`migrate` follows every Execute Workflow / Call n8n Workflow Tool reference from the roots
and moves the whole closure, so an agent moves with its tool sub-workflows and nothing is
left calling across owners (an expression-valued `workflowId` can't be resolved and is
reported — add it by id). Workflows keep their IDs, webhooks and version history because they
are *transferred*, not copied. `migrate` was written before the Business upgrade, when
credentials couldn't be shared, so by default each credential the batch uses gets a **stub** in
the destination project (same name and type, placeholder values) and the moved workflows are re-pointed at the stubs; the owner
then fills in the secrets in the UI. `--move-credentials` transfers a credential intact
instead, but only when no workflow outside the batch uses it — the dry run's "also used by"
column shows why. For a whole-user move (`--all-from`) that means everything moves with its
secrets. `--to` takes a project id or an email; the email is matched against the project name
that credential ownership exposes, so the destination user must own at least one credential
(create any dummy one first). Always read the dry run with the user before `--yes`: it touches
production workflows and, if they're published, republishes them against the new credentials.
So a published workflow carrying an unpublished editor draft (`versionId != activeVersionId`)
is left out: the dry run lists it under "Skipped, unpublished draft", nothing is transferred or
planned for it (its credentials count as used outside the batch), and it moves on a re-run once
the draft is published or discarded. Its sub-workflows still move with the rest. If a workflow
gains a draft or a new version between the plan and its turn under `--yes`, the CLI transfers
it but skips the re-point PUT and says so; re-run `migrate` once that edit is settled.
Re-running is safe: existing same-name credentials in the destination are reused and moved
workflows are only re-pointed, so a run that stopped halfway just continues. Don't use
`migrate` for a move into a *team* project: get the credentials into that project first (share
them in the UI or, for a batch, through the internal share endpoint; transfer the ones only it
uses), then `transfer` the workflows by API. Team projects also have extra failure modes
(caller policy, data tables that can't move, error workflows), covered under "Team projects"
in `references/infowest-instance.md`. Read that section first.

### Packages: snapshot or move workflows between instances

```bash
python3 scripts/n8n.py package export --folder <folderId> -o <scratch>/snap.n8np # also -w <wfId>, --project, --agent (repeatable)
python3 scripts/n8n.py package inspect <scratch>/snap.n8np                 # offline: source version, counts, requirements, workflows
python3 scripts/n8n.py package import <scratch>/snap.n8np --project <id> --conflict-policy fail --publishing-policy unpublish-all       # preview only
python3 scripts/n8n.py package import <scratch>/snap.n8np --project <id> --conflict-policy fail --publishing-policy unpublish-all --yes
python3 scripts/n8n.py package import-selection proj.n8np --selected-project <srcProjectId> -w <wfId> --conflict-policy fail --yes
```

An `.n8np` is a gzipped tar of workflows, folders and Agents plus what they need (credential
references, variables, tags, data-table schemas), resolved on the target by policy. `export`
changes nothing on the server and defaults to a value-less snapshot, unlike the server:
`--version-policy prefer-published` (what runs, not unpublished drafts),
`--credential-export-policy no-values`, `--include-variable-values false`, and
`--dependency-policy reference-only`, which references sub-workflows outside the selection
instead of bundling them, so the package isn't self-contained. Use
`--dependency-policy include-in-package` for a restore onto an empty instance. It refuses to
overwrite `-o` without `--force`. Write it to a scratch directory, never into a repo: the
package holds full workflow definitions.

`import` is a production write with no server-side dry run, so without `--yes` it only
previews: the package summary, the exact form fields, the server defaults that create things
(credential stubs, variables, tags, data tables), and which package workflow ids already exist
on the target. `--conflict-policy` and `--publishing-policy` have no default on purpose:

- **Every import matches by source id** (`idPolicy` has one value, `source`). Importing back
  into the same instance under `new-version` writes a new version over each original, and
  `preserve-published-state` / `match-source` / `publish-all` republish them. Use
  `--conflict-policy fail` unless replacing is the point.
- `--data-table-schema-conflict-policy overwrite` drops or retypes columns, and their values,
  for every workflow using that table.
- A publication failure still returns 200; the command flags any workflow whose
  `publishing.state` is `failed`.
- Unknown policy values only warn (the API is beta); `--field K=V` passes a form field through
  verbatim.

`import-selection` takes a project package and imports chosen workflows into one project
(credentials and variables must already exist there); its preview also lists what
`--delete-workflow` would remove. It is verified offline only. The official
CLI's equivalents and every policy value are in `references/n8n-cli.md`. Promotions (git-based
promote/apply between instances) are license-gated here (`403 feat:promotions`); the same
reference covers them.

### Credentials, users, data tables, audit

```bash
python3 scripts/n8n.py credentials                          # id, name, type, project — never the secret
python3 scripts/n8n.py credential-schema postgres           # the JSON shape POST /credentials needs
python3 scripts/n8n.py raw POST /credentials --data @cred.json   # {"name":"svc-x","type":"httpHeaderAuth","data":{"name":"X-Key","value":"..."}}; a file keeps the secret off argv, delete it after
python3 scripts/n8n.py folders [--project <id>]              # folder ids + per-folder counts
python3 scripts/n8n.py users ; python3 scripts/n8n.py scopes  # scopes = what this key may do (GET /discover)
python3 scripts/n8n.py datatables ; python3 scripts/n8n.py rows <tableId> --filter '{"type":"and","filters":[{"columnName":"site","condition":"eq","value":"WBH"}]}'
python3 scripts/n8n.py rows <tableId> --cols site,status --limit 20      # only the columns you need: a wide table floods context
python3 scripts/n8n.py rows <tableId> --count-by status,createdAt:10   # counts per status per day over every row, no rows printed
python3 scripts/n8n.py audit --days 90                     # security audit: abandoned workflows, risky nodes, credential hygiene
```

Credential secrets are write-only: `GET /credentials/{id}` returns name and type, never
`data`. To rotate a secret, PATCH with a new `data` (or delete and recreate) and re-select it
in the nodes if the id changed. `projects` and `variables` answer on the Business license
(since 2026-10); Enterprise-only resources still answer `403 ... feat:<name>`. Data-table rows
page by cursor only, 250 per call at most and with no total, and the API hands back a
`nextCursor` even on the last page; `rows --all` stops on a short page for that reason. `raw POST /data-tables/<id>/rows` inserts
(body `{"data": [...]}`, up to 1000 rows a call); the spec's row update/upsert/delete/clear
and column routes exist but have not been exercised here — see `references/infowest-instance.md`
"Data tables" before relying on them.

### Anything else: raw and spec

```bash
python3 scripts/n8n.py spec                                 # every operation the running instance exposes
python3 scripts/n8n.py spec executions -v                   # parameters + body schema for matching operations
python3 scripts/n8n.py raw GET /workflows/Ab12Cd34/tags
python3 scripts/n8n.py raw GET /executions --param status=error --param workflowId=Ab12Cd34 --all
python3 scripts/n8n.py raw PUT /variables/<id> --data '{"key":"REGION","value":"stg"}'
python3 scripts/n8n.py raw POST /executions/stop --data '{"status":["running","waiting"],"workflowId":"Ab12Cd34"}'
python3 scripts/n8n.py raw DELETE /data-tables/<id>/rows/delete --param 'filter=<json>' --param dryRun=true   # preview
```

`raw DELETE` refuses without `--yes` unless it carries `--param dryRun=true`; other `raw`
methods are not gated, so read the request before you send it. `--param` values go in as
written (n8n.py URL-encodes them, so pass raw JSON, not pre-encoded); a repeated key is sent
once per value.

`workflows`, `executions`, `credentials`, `history` and `rows` stop at `--limit` (`history` has
no `--all`); a warning on stderr says when more rows exist past it.

`spec` reads the instance's own OpenAPI document (`/api/v1/docs/`), so it always matches the
running version — prefer it over memory when an endpoint or field is in doubt. The same
document, condensed to one line per operation with params and body shapes, is
`references/api-endpoints.md` (read it for endpoints the curated commands don't cover: source
control, evaluations/test runs, community packages, log streaming, promotions, roles,
SSO/LDAP settings; n8n packages have their own commands, see "Packages"). Enterprise-only features answer 403 with a `feat:`
license message on this instance — that is not a key problem. Paging is cursor-based (`limit` ≤ 250, `nextCursor`); `raw --all`
follows it for you.

## After a deploy

`update` and `set-field` verify what they wrote, but two things they can't judge are worth a
human look, because both have shipped broken to production here:

- **Read the trigger back by eye.** A full replacement flattens any node whose parameters in
  your payload were stale, and a Schedule Trigger that quietly becomes daily-midnight passes
  every automated check.
- **Confirm the published version is the one you deployed.** On a published workflow
  `versionId` should equal `activeVersionId` afterwards; if you used `--draft`, nothing you
  wrote is running yet, and a sub-workflow called by a published parent runs the published
  version, not your draft.

Then check behavior, not outcome: for anything gated on a value, look at the node's output in
the execution rather than at the run succeeding. A default that happens to agree with what you
intended hides a dead edit. If a recovery branch reads an HTTP error body, verify
`neverError` survived — without it the node discards 4xx bodies and the branch silently no-ops.

## Interpreting this instance

One self-hosted n8n behind `n8n.infowest.com` runs InfoWest's integrations: the iwbot Slack
assistant and its tool sub-workflows, Sonar ↔ CRM syncs, NetBox/SDI/Vetro/Calix syncs,
monitoring tools over Icinga and LibreNMS, call analytics, HR digests, and MCP servers exposed
to claude.ai. Business license since 2026-10, with up to 6 team projects and no project roles,
but nearly every workflow still lives in its owner's personal project, organized into folders
under the maintainer's. A sub-workflow can only be called from another project if its caller
policy allows it (see "Team projects" in the instance reference). Sub-workflows called as
tools run in `integrated` mode and show up as their own executions. Live-verified quirks
(what the API rejects, which resources 403 for license, folder mechanics, MCP exposure, the
crowdsec ban that follows a burst of API calls) are in `references/infowest-instance.md` — read it before any bulk or write
operation. The workflow JSON on the server is the source of truth; the workflows repo mirrors
it and carries the per-workflow docs.

## Data handling

Execution data is whatever the workflow processed: customer accounts, call transcripts, HR
records, credentials passed between nodes. Summarize it, don't paste it into tickets or
Slack, and delete `--save`d execution files when done. Credential and variable listings and the
audit report describe InfoWest's integration surface — keep them internal. The API key is
`N8N_API_KEY` only; a key acts as its owner in n8n's audit trail, so use your own, not a
shared one.
