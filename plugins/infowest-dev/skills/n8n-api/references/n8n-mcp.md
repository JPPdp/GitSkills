# The official n8n MCP server (instance-level MCP)

n8n's built-in MCP server, served by the instance itself at
`https://n8n.infowest.com/mcp-server/http` (streamable HTTP). It is the same server behind the
claude.ai "n8n" connector, so what claude.ai can do, Claude Code can do once connected. It is
**not** the same thing as the community `n8n-mcp` npm package the n8n workflows repo used until
2026-09, and not the same as an MCP Server Trigger node inside a workflow — see "Three things called
'n8n MCP'" at the bottom before assuming which one a session has.

Tool names below are shown without the `mcp__<server>__` prefix; the server name depends on
how it was added (`n8n` when added by hand as below, `plugin_n8n-skills_n8n-mcp` when the
n8n-skills plugin added it). `ToolSearch("+n8n")` loads the deferred schemas.

## Connecting from Claude Code

Prerequisite (done on this instance): **Settings > Instance-level MCP > Enable MCP access**,
owner/admin only. Then, per user:

```bash
claude mcp add --transport http n8n https://n8n.infowest.com/mcp-server/http   # then /mcp → n8n → Authenticate
```

- **OAuth** (recommended, what the command above uses): browser sign-in as your n8n user; the
  grant is a "connected client" the owner can review and revoke under Settings > Instance-level
  MCP > Connected clients. The MCP acts as *you* — it sees your personal project, the
  workflows you can view, and nothing the OAuth grant didn't include.
- **API key** tab in the same "Connect a client" dialog: a personal bearer token for clients
  that can't do OAuth. It is a **different secret from the public-API key** (`N8N_API_KEY`,
  `X-N8N-API-KEY`); the two are not interchangeable, and rotating one doesn't touch the other.
  Never put it in a repo; `claude mcp add ... --header "Authorization: Bearer ..."` stores it in
  `~/.claude.json`.
- Scope it to the project you do n8n work in (`claude mcp add` defaults to local/project
  scope) rather than globally — the tool list is ~60 tools and costs context in every
  session where it's enabled.

The **n8n docs MCP** (kapa.ai: docs + community forum + blog) is worth adding next to it:

```bash
claude mcp add --transport http n8n-kapa https://n8n.mcp.kapa.ai     # one tool: search_n8n_knowledge_sources
```

Use it for "how does node X / expression Y / setting Z work" instead of memory or a web
search: it returns doc chunks with source URLs and it knows the current release. It is not
InfoWest-aware and it can't see the instance. (A GitBook-only variant exists at
`https://docs.n8n.io/~gitbook/mcp` if the forum noise is unwanted.)

## What the MCP does that the public API can't

| Capability | MCP tool(s) | Public API / `n8n.py` |
|---|---|---|
| Build or edit a workflow with node-aware tooling | `get_workflow_sdk_reference`, `search_nodes`, `get_node_types`, `explore_node_resources`, `validate_node_config`, `validate_workflow`, `create_workflow_from_code`, `update_workflow` (atomic partial ops) | Only a blind PUT of whole JSON, no validation |
| Run a workflow headlessly — **Schedule, Webhook, Form and Chat triggers only** | `execute_workflow` (`executionMode: "manual"` runs the current draft, `"production"` the published version), `test_workflow` + `prepare_workflow_pin_data` (pins triggers, credentialed nodes and HTTP Request; everything else runs for real). Because `test_workflow` pins HTTP Request, it can't prove a credential works — use `execute_workflow` in manual mode on a throwaway Manual Trigger → HTTP Request to exercise, say, an OAuth2 token exchange for real | Can't start executions; needs a Webhook/Schedule trigger |
| Run a **sub-workflow tool** (Execute Workflow Trigger) | **nothing — the MCP refuses these**, see the trap below | `n8n.py probe call` is the only way to run one |
| Version history diff/restore | `get_workflow_history`, `get_workflow_version`, `get_workflow_versions_diff`, `restore_workflow_version` | `history`/`version` read only |
| Data table **schema** changes | `add_data_table_column`, `rename_data_table_column`, `delete_data_table_column`, `rename_data_table` | The spec lists `/columns` routes, but they are unconfirmed here (`infowest-instance.md`, "Data tables"); the MCP tools are the known-good path |
| Folder create/rename/move, workflow → folder | `create_folder`, `update_folder`, `move_workflows_to_folder` (≤20 ids, keeps publish state), `search_folders` | Can create folders and set `parentFolderId` on create/update, but a PUT republishes a live workflow |
| **Read** which folder a workflow is in | `search_workflows` returns `parentFolderId` per row | Nothing — REST reports no folder membership at all, only per-folder counts (verified 2026-09-21) |
| First-class n8n **Agents** (preview) | `create_agent` … `publish_agent`, `call_agent` | Nothing |
| n8n's own best-practice text | `get_workflow_best_practices`, `get_workflow_sdk_reference` | — |


`validate_node_config` is schema-level and **does not catch an unknown parameter key**: a Merge
carrying `numberOfInputs` (the real property is `numberInputs`), a Set v3.4 written in the legacy
`fields.values[]` shape, and an IF using the non-existent `isNotEmpty` operator all returned
`valid: true` (2026-09-21). `get_node_types` is the guard for that class — it returns the exact
property names, and it is cheap. Don't read a green validation as "the parameters are right".

## What only the public API / `n8n.py` / `n8n-cli` can do

Users, the security **audit**, credential **create/update/delete/transfer** and
`credential-schema`, tag rename/delete, folder delete, **execution retry/stop/delete**,
data-table row **update/upsert/delete** (MCP has `add_data_table_rows`, up to 1000 rows a call,
and `get_data_table_rows`, capped at 100 rows a call though it reports the total `count`;
whether the public API's update/delete routes work here is itself unconfirmed — see
`infowest-instance.md`), variables, projects CRUD, source control, `package export/import`, promotions (license-gated here), `transfer`/`migrate`,
raw access to any endpoint, and anything scripted or bulk (the MCP has no cursor for
`search_workflows` beyond `limit ≤ 200`). Full-JSON round trips (`workflow --save` → edit →
`update`) also stay on the API: `update_workflow` wants ops, not a replacement document.

## Choosing, in practice

- **Reading the instance to answer a question** ("why did it fail", "what's published",
  "which workflows use credential X"): either. `n8n.py` keeps big execution data out of
  context and pages everything; `get_workflow_execution` is metadata-only unless
  `includeData: true`, and then `nodeNames` + `truncateData` are the equivalent of `--node
  --items`. Don't pull `includeData` on iwbot or call-analytics executions without filtering.
- **Changing what's inside a workflow**: MCP. Pull the SDK reference once per session, get
  node types before configuring anything, `validate_workflow` → create/update →
  `get_workflow_details` to check `connections` → `test_workflow` → `publish_workflow`. That
  ordering is n8n's own; the n8n-skills plugin (below) enforces it with hooks.
- **Running a sub-workflow tool** (anything with an Execute Workflow Trigger — every `*-tool`
  workflow here): `n8n.py probe call`. The MCP cannot, and neither could the community package;
  this gap did not close.
- **Deploying JSON the workflows repo already holds**: `n8n.py update` (or the repo's own
  upload script). The MCP's builder would re-author it.
- **Admin, secrets, cross-user moves, bulk, CI**: `n8n.py` / `n8n-cli`.
- **Everything else the MCP lacks**: it's the same instance, so mix freely in one session —
  `n8n.py create` a workflow, then `execute_workflow` it through the MCP.

Writes through the MCP are production changes exactly like API writes: `publish_workflow`
turns triggers on, `execute_workflow` in production mode fires real downstream nodes, and
`test_workflow` still runs Code, Data Table and sub-workflow nodes for real. Same rule as the
API: show what a write touches and get a go-ahead first.

## Live-verified on n8n.infowest.com (2026-09-21, n8n 2.40.x, OAuth as an owner)

- `search_workflows` previews **every** non-archived workflow the user can see, MCP-enabled or
  not (209 rows; `availableInMCP` is a column). Everything else is gated: `get_workflow_details`
  on a workflow with the toggle off errors `Workflow is not available in MCP. Enable MCP access
  from the workflow card in the workflows list, or from the workflow settings.` That error, not
  a missing workflow, is what "the MCP can't see it" looks like here — ask the owner to flip
  **Available in MCP** (workflow settings, or the card menu, or a folder-level bulk toggle),
  don't rebuild. Workflows created *through* the MCP are exposed by default.
- `search_projects` returns the caller's personal project plus the team projects they belong
  to, with `teamProjectsEnabled: true` since the 2026-10 Business upgrade (2026-10-10: the
  maintainer saw their personal project and `IWbot`). It was `false` under the community
  license. Pass `projectId` when creating into a team project; folder tools need the project id
  from that call.
- The folder tools are present, so the instance counts as registered; `search_folders` needs a
  `projectId`.
- `search_workflows` rows carry **`parentFolderId`** (null = project root), which makes the MCP
  the only way to answer "which folder is this in" or "what is sitting loose at the root" — the
  public API cannot (2026-09-21, 172 rows in one `limit: 200` call). `move_workflows_to_folder`
  then relocates up to 20 at a time and keeps `active` intact; verified on four published SDI
  sync workflows. Note the query argument is a *filter*: passing a word that matches nothing
  returns an empty set, so omit it to list everything.
- `search_workflow_executions` accepts all eight statuses (incl. `crashed`, `new`), a
  `startedAfter`/`startedBefore` window, `workflowId`, and `lastId` paging.
- `list_credentials` returns id/name/type/scopes/homeProject, never `data`. There is no
  credential create through the MCP.
- The tool list differs slightly from n8n's published skill text (`list_n8n_gateway_services`
  here vs `list_n8n_connect_services` in the n8n-skills meta-skill; the Agent tools *are*
  registered). Trust the live tool list over any document, including this one.

## Editing traps (verified against the live tool schemas 2026-09-21)

Learned the hard way on InfoWest workflows through the claude.ai connector, which is the same
server. The op list and parameters below were re-checked against the running instance's tool
schemas on 2026-09-21; the behavioral notes carry the date they were observed.

- **`setNodeParameter` cannot edit anything inside an array.** Its `path` is a JSON Pointer
  *relative to `parameters`*, not to the node. A `/parameters/...`-prefixed path self-nests: the
  call reports success and writes an orphan `parameters.parameters.…` while the real value is
  untouched. The correctly-relative path into an array element errors instead. Net effect on a
  Set node's assignment list or a Code node's body: no path form works (2026-08-18, 2.36.0).
- **Use `updateNodeParameters`, and know that it merges.** `replace` defaults to `false`, so a
  partial object leaves the other keys — including orphan junk from a failed `setNodeParameter`
  — in place. Pass the complete parameters object, or `replace: true`, and re-read afterwards.
  A full REST PUT (`n8n.py update`) is the reliable way to clean residue.
- **To test a temporary change without publishing it, edit the draft and run it with
  `execute_workflow(executionMode: "manual")`**, which runs the draft. Then put the draft back
  byte-identical, because deploy gates (e.g. the workflows repo's `apply_release.py`) refuse a
  target whose draft differs from the published version. Reverting op by op can leave residue:
  `setNodeSettings` with `executeOnce: false` writes the key rather than removing it. Instead,
  `restore_workflow_version(<activeVersionId>)`, compare the draft's nodes to the published ones,
  then `publish_workflow` (2026-09-28, 2.41.x).
- **Read the draft back before publishing.** Applied-operation counts and a new version prove
  the call was accepted, not that the value landed. `get_workflow_details` is the check. For
  behavior gated on a value, verify the run's node output rather than the run's outcome — a
  default that happens to agree hides a dead edit.
- **The MCP cannot run a sub-workflow tool at all.** `get_workflow_details(detailLevel:
  "execution")` on a workflow whose only trigger is an Execute Workflow Trigger answers *"This
  workflow's trigger(s) are not supported for direct execution through MCP: When Executed by
  Another Workflow. Only Schedule, Webhook, Form, and Chat triggers can be executed directly
  through MCP."* `test_workflow` can *pin* that trigger, but pinning is not running, and it pins
  every credentialed node with it — on a DB-backed tool that replaces the queries the tool exists
  to perform with fabricated rows, so a correct-looking result proves nothing about the SQL. Use
  `n8n.py probe call` (2026-09-21, 2.40.x). Don't infer executability from a node appearing in
  `prepare_workflow_pin_data`; ask the instance with `detailLevel: "execution"`.
- **Read `validationWarnings` on every write response, not just `appliedOperations`.**
  `update_workflow` returns non-blocking warnings and still applies the ops — e.g.
  `INVALID_INPUT_INDEX: "Merge node 'X' has a connection to input index 2 but 'numberInputs' is
  2"`, which names the correct property and is the one automated catch for that silent
  data-loss bug. Warnings from earlier edits reappear tagged `preExisting: true`, so a clean
  response means clean, and a repeat is not noise (2026-09-21).
- **`addNode` can bind a credential you did not ask for.** Adding an
  `lmChatOpenAi` node with `parameters: {}` came back with
  `autoAssignedCredentials: [{nodeName, credentialName: "OpenAi account", credentialType:
  "openAiApi", source: "user"}]` — a real production credential attached automatically. Check that
  array on every create/update response and confirm the binding was intended before publishing
  (2026-09-21).
- **`execute_workflow` returns an execution id immediately and does not wait.** Poll
  `get_workflow_execution` for the result. `executionMode` is required (`manual` runs the
  current draft, `production` the published version), and `triggerNodeName` is required
  whenever you pass `inputs` or the workflow has more than one trigger.
- **`get_workflow_details` can blow past the tool-result limit** — roughly 185 KB for a 31-node
  workflow, which lands in a file you then have to `jq`. Pass `detailLevel: "execution"` when
  all you need is the trigger shape to run it.
- **The MCP Server Trigger node doesn't see incoming request headers** (tested 2026-08-18 on
  2.36.0 against a full REST dump: the trigger's run object carries only the tool call and
  message id). Workflow-side validation of a proxy-stamped token isn't possible yet — re-test
  on a later release before designing around it.

## n8n's own skills plugin (`n8n-io/skills`)

n8n publishes a Claude Code plugin, `n8n-skills@n8n-io`, built for this MCP: a SessionStart
hook that injects a meta-skill with the full tool cheat-sheet, PreToolUse hooks before
`create_workflow_from_code` / `update_workflow` / `validate_workflow` / `execute_workflow` /
`test_workflow`, and 13 capability skills (expressions, node configuration, loops, agents,
error handling, credentials, data tables, sub-workflows, debugging, lifecycle, …). It is the
authoring guidance this skill deliberately doesn't carry.

Recommendation: **install it alongside this skill, don't vendor it.** It is Apache-2.0,
versioned by its own marketplace (auto-updates like ours), and tracks n8n releases faster than
we would copy it.

```
/plugin marketplace add n8n-io/skills
/plugin install n8n-skills@n8n-io        # prompts for the instance URL: https://n8n.infowest.com (base only)
/reload-plugins ; /mcp → n8n-mcp → Authenticate
```

Two things to know when both are installed:

- The plugin bundles its own MCP entry named `n8n-mcp` (`<url>/mcp-server/http`). If you already
  added the server by hand as `n8n`, disable one in `/mcp` or the tool list doubles.
- Its guidance is generic n8n. InfoWest specifics — which folder a workflow belongs in, what
  the Business license still lacks (project roles beyond admin, more than 6 team projects),
  crowdsec, iwbot's tool sub-workflow conventions, what the public API rejects — come from this
  skill and from the workflows repo's `CLAUDE.md` / `.claude/rules/`. Where they disagree (e.g.
  n8n Cloud credits), InfoWest's facts win.
- Its meta-skill is injected at session start (~200 lines) in every project where the plugin
  is enabled; enable it per project, not globally, for the same reason as the MCP itself.

The plugin is pinned in `UPSTREAM.md`; when n8n ships a new version, re-read its
`using-n8n-skills-official` meta-skill and refresh the tool tables here rather than copying it.

## Three things called "n8n MCP"

| Name | What it is | Tools look like | Auth |
|---|---|---|---|
| **Official instance-level MCP** (this file) | Built into n8n, `https://n8n.infowest.com/mcp-server/http`; also what the claude.ai "n8n" connector uses (`mcp__claude_ai_n8n__*`) | `search_workflows`, `create_workflow_from_code`, `execute_workflow`, `get_node_types` | OAuth as your n8n user, or the MCP-tab bearer token |
| **Community `n8n-mcp`** (czlonkowski) — *retired here 2026-09* | npm package run locally (`npx -y n8n-mcp@latest`); was configured in the n8n workflows repo's `.mcp.json` until it was swapped for the official server. Node docs/validation from its own bundled database plus the public API | `mcp__n8n-mcp__n8n_list_workflows`, `n8n_update_partial_workflow`, `search_nodes` with `nodes-base.*` ids, `n8n_health_check` | `N8N_API_URL` / `N8N_API_KEY` (the public-API key) |
| **MCP Server Trigger node** | A workflow that *is* an MCP server (e.g. `SDI-MCP`, `call-data-mcp`), exposing its tool sub-workflows to claude.ai | Whatever the workflow defines | Header credential on the trigger, stamped by the proxy at InfoWest; claude.ai caches its tool list (see `infowest-instance.md` "MCP Server Trigger connectors") |

The workflows repo's rules were written for the community package (tool names, the
`nodes-base.` prefix duality, "never install n8n-mcp globally"); they don't apply to the
official server, whose node ids are the workflow-JSON `n8n-nodes-base.*` form.

**Which to reach for now.** The official server plus this skill's CLI cover almost everything the
community package did, so don't add `n8n-mcp` to a new project: the official MCP authors and
validates, `n8n.py` handles admin, bulk, secrets and full-JSON round trips, and neither needs an
npm install. **The workflows repo retired it in 2026-09** — its `.mcp.json` now carries the
official `n8n` server plus the kapa docs MCP — so `mcp__n8n-mcp__*` tool names are dead there; you
may still meet them in an older transcript, in another repo, or in that repo's own prose until its
migration finishes. Two capabilities have no replacement: the template library
(`search_templates` / `get_template`), still the only source if a task genuinely needs community
templates, and `validate_node profile:"strict"`, which caught unknown parameter keys that
`validate_node_config` does not (see the validation note above).
