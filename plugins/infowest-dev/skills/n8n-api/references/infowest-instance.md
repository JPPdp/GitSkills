# InfoWest's n8n instance — live-verified facts

Self-hosted n8n 2.x (2.50.0 as of 2026-11-24, per a package manifest's `sourceN8nVersion`), **Business license since 2026-10** (community
before), at `https://n8n.infowest.com`, Docker, behind a reverse proxy with crowdsec. Public API enabled: Swagger playground at
`https://n8n.infowest.com/api/v1/docs/`, raw spec at `/api/v1/openapi.yml` (no auth), spec
version 1.1.1 (117 paths on 2026-11-24; 92 on 2026-09-21). 122 published workflows, 172 non-archived and 126 archived as of
2026-09-21; ~110 credentials, 27 data tables. **113 of 298 workflows have the Available in MCP
toggle on** (2026-09-21) — that ratio is what decides MCP-vs-REST for any given task, since
everything but `search_workflows` is gated on it.
Dates below are when a behavior was last confirmed; re-verify with `n8n.py spec` after an
upgrade.

## What the API rejects (write bodies)

| Behavior | Verified | Do this |
|---|---|---|
| `active` in a POST/PUT body → 400 | 2026-08-11 | Flip state only with `/publish` / `/unpublish` (`/activate` / `/deactivate` deprecated but alive) |
| `settings` keys outside the schema whitelist → 400 for the whole PUT | 2026-08-11 | Whitelist (the CLI does): `errorWorkflow, timezone, saveManualExecutions, saveExecutionProgress, saveDataErrorExecution, saveDataSuccessExecution, executionTimeout, callerPolicy, callerIds, executionOrder, binaryMode, timeSavedMode, timeSavedPerExecution, redactionPolicy, customTelemetryTags, credentialResolverId` |
| `availableInMCP` (the workflow's **Available in MCP** toggle, set in the UI) is not writable, and omitting it from a PUT does **not** clear it | 2026-09-19, 2.40.2 | Leave it out; the flag survives. Re-GET after a PUT if you need to know its state |
| Removing the last activatable trigger from a *published* workflow → rejected | 2026-08-11 | Unpublish, PUT, then publish |
| Publish validates every node: missing credential or broken config → loud per-node error, draft still saved | 2026-08-18, 2.36.0 | Read the error, fix the node, publish again |
| Publishing a parent whose Execute Workflow nodes reference an unpublished sub-workflow → `Cannot publish workflow: Node "Run Extract" references workflow … which is not published … Please publish all referenced sub-workflows first.` | 2026-09-03 (via MCP `publish_workflow`) | Publish the sub-workflows first, then the parent |
| `settings.errorWorkflow` naming a workflow with no published version → `Error workflow '…' has no published version, so n8n cannot run it when this workflow fails` | 2026-09-03 (via MCP `setWorkflowSettings`) | Publish the error workflow first (an Error Trigger alone schedules nothing, so publishing it is harmless) |
| `settings.executionTimeout` above 3600 → `executionTimeout (10800s) exceeds this instance's maximum of 3600s` | 2026-09-03 | `EXECUTIONS_TIMEOUT_MAX` is 3600 here. Leave the key unset on a long conductor and inherit the default; a run dying at exactly 60 minutes points here, and the fix is an instance setting, not a workflow edit |
| Empty POST to `/activate` without `Content-Type` → 415 (but `/deactivate` accepted it) | 2026-08-22 | Always send `Content-Type: application/json` + `{}` (the CLI does) — a script that deactivates the old workflow and then dies on the new one leaves nothing running |
| A PUT auto-republishes a published workflow (`versionId == activeVersionId` afterwards) | 2026-08-11 | That's the "atomic deploy" path; `--draft` (`?publishIfActive=false`) to avoid it |
| `publishIfActive` in the PUT **body** → 400 `Unrecognized key(s) in object: 'publishIfActive'`. It is a query parameter (`PUT /workflows/{id}?publishIfActive=false`) | 2026-11-11 | `update --draft` sends it as a query parameter since 2026-11-11 (older copies of `n8n.py` put it in the body and always failed). Verified on a published throwaway: the draft saved as a new `versionId`, `activeVersionId` unchanged |

Not a rejection, but set alongside those keys: **the instance default timezone is
`America/New_York`** (`$now.zoneName` in a workflow with no `settings.timezone`, 2026-09-03).
A Schedule Trigger written for Mountain time without a per-workflow `settings.timezone`
(`America/Denver`) fires two hours early and nothing flags it. Always set it on scheduled
workflows; Luxon resolves the IANA zone, so the local hour stays put across DST.

## License: Business (since 2026-10)

The instance moved from community to the self-hosted **Business** plan in early October 2026.
Verified 2026-10-10: `GET /projects` answers (15 rows: one per user plus the `IWbot` team
project), `GET /variables` answers, and `/source-control/*` fails request validation instead of
answering `403 feat:sourceControl`. So the license no longer gates projects or variables, and
the source-control gate is gone too (Business includes it), though no source-control call has
been made to work here yet. Notes older than 2026-10 that say these 403 here are stale. Business does
**not** include project roles beyond project admin (Editor, Viewer and custom roles are
Enterprise only), external secrets or log streaming, and it caps team projects at **6**
(personal projects don't count). A `403 Your license does not allow for feat:<name>` is still a
license message, not a key problem, for anything Enterprise-only. Promotions are one of them:
`GET /promotions/providers` answers `403 ... feat:promotions` (2026-11-24).
`POST /n8n-packages/export` answers here too: a folder-scoped export (then via `n8n-cli package export
--folderId ...`, now `n8n.py package export --folder ...`) returned a full `.n8np` on 2026-09-21, and again on
2026-11-24 (Scratch folder: 18 workflows, credentials as `{id,name,type}` only). A live import
round trip worked 2026-11-24: a throwaway exported, deleted, then `package import --folder <Scratch>
--conflict-policy fail --publishing-policy unpublish-all --yes` recreated it under its **original
id**, unpublished; a second identical import was refused with `409 ... workflow-conflict`, nothing
written. `import-selection` has not been run live.

## Team projects: what breaks when a workflow changes project

Researched 2026-10-10 against n8n 2.42 source and docs; the points marked *tested* were run on
this instance 2026-11-24 (n8n 2.50) with throwaway workflows and tables. The n8n workflows repo's
`scripts/step0_probe.py` re-runs that test and tears down after itself. Test anything still
untested on a throwaway project before a bulk move and record it here with the date.

- **Sub-workflow calls across projects are blocked by default.** The callee's "This workflow can
  be called by" setting (`settings.callerPolicy`) decides, and the runtime compares the caller's
  project with the callee's. It doesn't check whether the user can see the callee.
  - Values: `workflowsFromSameOwner` (same project; also the default when the key is unset),
    `workflowsFromAList` (only the IDs in `callerIds`, which does *not* include same-project
    callers automatically), `any`, `none`.
  - `any` was deprecated and then restored upstream in 2026-09, so prefer an ID list where one
    is maintainable.
  - The sub-workflow runs with its own project's credentials.
  - *Tested:* an Execute Workflow node and an AI Agent node's Call n8n Workflow Tool behave the
    same. Same-project policy blocks a cross-project call ("The sub-workflow (<id>) cannot be
    called by this workflow"), a `callerIds` list that includes the caller allows it, and a list
    without it blocks it. (In source, n8n's first-class Agents skip `callerIds`; the AI Agent
    node does not.)
  - Sharing a workflow (Business has it; the share gives editor rights: read, edit, publish,
    execute, export, not share/move/delete) does **not** satisfy `workflowsFromSameOwner`: the check
    reads only the project that *owns* each workflow (`SubworkflowPolicyChecker` in source,
    2026-11-24; not tested).
- **Moving a workflow doesn't touch its `callerPolicy`.** About 90 workflows here have
  `workflowsFromSameOwner` set and about 90 more have no value, which defaults to it. All of them
  worked only because caller and callee shared a personal project. Split them across projects and the calls
  fail at run time, with nothing flagged at move time. *Tested:* a moved workflow keeps its ID,
  stays active, and its webhook URL answers unchanged right after `PUT /workflows/{id}/transfer`.
  Upstream bug n8n#33040 (calls failing after an ownership transfer until the callee was set
  to `any` or recreated) did not reproduce in that test.
- **Error workflows follow the same rule at run time.** At save time n8n also requires the user
  saving to be able to read the error workflow. A central error handler therefore needs `any`
  (or a caller list) and has to live where everyone who picks it can see it.
- **Data tables belong to one project** (the list now carries `projectId`). A Data Table node can
  only reach tables in its own workflow's project and errors with "could not be found in this
  project". Keep a table with every workflow that uses it, or expose it through a callable
  sub-workflow. **Tables can't move between projects**: the UI's Move workflow dialog warns
  "Data tables can't move between projects. Recreate them in the destination project", and
  neither the public API (spec 1.1.1) nor the official MCP has a table move. Recreate the table
  in the target project and copy its rows before moving the workflows that use it (2026-11-24, n8n 2.50).
  `GET /data-tables/{id}/dependencies` lists the workflows that use a table. The moved workflows'
  Data Table nodes still point at the old table. `POST /data-tables` takes `projectId`, so the
  copy can be created in the target project by API. *Tested* on four tables (2026-11-24): `POST
  /data-tables` with `name`, `projectId` and `columns` (`{name, type}` in the source's `index`
  order), then `POST …/rows` with the source rows. n8n's own `id`, `createdAt` and `updatedAt`
  are not carried over, so match the copy on a business key, and anything that stored a row id
  now holds a stale one. Once the empty table exists, the n8n workflows repo's
  `scripts/copy_data_table.py --src <id> --dst <id> --key <cols>` copies the rows (it doesn't
  create the table) and can run again after the move to insert rows written in between (its update of
  changed rows uses the unconfirmed `PATCH …/rows/update` below and hasn't run yet). Also
  *tested:* once a table with the same name
  exists in the new project, a node that references it by **name** (`dataTableId.mode: "name"`)
  works with no edit; one that references it by **ID** (`id` or `list` mode) keeps failing until
  it is re-pointed to the new table's ID.
- **Moving a workflow or credential removes its existing sharing.** Credentials can now be shared
  into several projects, and members can use them without seeing the secret. Share them into the
  target project (next bullet), or the moved workflow fails at run time.
- **Credential access is checked per execution, by the workflow's project** (n8n source
  `credentials-permission-checker.ts`, read 2026-11-24 at tag `n8n@2.50.0`). A workflow in the
  personal project of an owner or admin skips the check (both roles hold the `credential:use`
  global scope), which is why workflows in admins' personal projects never hit it. A workflow
  in a team project may use credentials that project owns or has shared in, plus global ones.
  Anything else is retried against the run's acting user (the session user on a manual run,
  the **publisher** on a trigger run), counting only that user's own credentials and direct
  shares: in a team project an admin's global `credential:use` does not count. So **a manual run
  by the credential's owner passes where a trigger run published by someone else fails**, and a
  workflow with no publisher on record (published before n8n tracked it, or publisher deleted)
  gets no retry, so its trigger runs fail on any unshared credential until it is republished.
  A passing trigger run can still hide a missing share when the publisher owns the credential,
  so check the shares by API: `GET /credentials` rows list every project in `shared[].name`,
  `shared[].role` tells the owner (`credential:owner`) from a share, and the project id is
  `shared[].id` (a workflow's `shared[]` calls it `projectId`).
- **Sharing credentials: the UI dialog for one workflow, the internal endpoint in bulk.** The
  UI's Move workflow dialog (2.50) has an "Also share the N credentials used by this workflow"
  checkbox. It **shares**, it doesn't move:
  after the move the credentials still belong to their owner's project and list the target as an
  extra share (`Personal +1` in the UI). When an admin moves the workflow, the box also shares
  credentials owned by other users (two moves, 2026-11-24). The dialog also picks the destination folder, which
  `transfer` can't (tried on one workflow, 2026-11-24). The public
  `PUT /workflows/{id}/transfer` takes only `destinationProjectId`, and spec 1.1.1 has no
  credential-share endpoint (`PUT /credentials/{id}/transfer` moves the credential and drops its
  sharing). The official MCP has no project move at all: `move_workflows_to_folder` and
  `move_agent` (n8n Agents only) both move within one project.
  The UI's own internal endpoint does share: `PUT /rest/credentials/{id}/share` with body
  `{"shareWithIds": [<project ids>]}`. It takes a logged-in session, not the API key: call it
  with `fetch` from an n8n tab, adding the `browser-id` header the UI sends
  (`localStorage['n8n-browserId']`). It answers 200 `{}`. The body is the credential's whole
  share list, so resend every existing share with the new one and re-read the credential
  (`GET /rest/credentials/{id}`, `data.sharedWithProjects`) right before each call; that
  omitting a project removes its share is assumed from the UI's behavior, not tested. Tested
  2026-11-24 on 15 credentials (existing shares kept, owner unchanged, the public API agreed).
  It is undocumented, so re-test it after an n8n upgrade. For a bulk move: transfer the
  credentials only that project uses (`PUT /credentials/{id}/transfer`; 17 moved 2026-11-24, and
  the workflows still in the admin's personal project kept running on them), share the rest
  through this endpoint, then `transfer` the workflows by API. Transferring credentials first
  is safe only when the workflows sit in an owner's or admin's personal project, which skips the
  credential check (bullet above). From a member's personal project, the workflows' trigger runs
  fail between the two steps, so share those credentials instead, or transfer the workflows
  right after them. Don't use
  `migrate` for a move into a team project: its stubs duplicate credentials that could be shared
  instead, and `--move-credentials` takes the credential out of its owner's project (2026-11-24).
- **Audit before moving.** The n8n workflows repo's `scripts/project_deps.py` lists every
  sub-workflow call, workflow tool, error workflow and n8n-webhook call that crosses projects,
  and whether the callee's `callerPolicy` lets it through. Its `--plan <file>` option reads a
  plan's per-project checklists, so a layout can be checked before anything moves. The
  2026-10-10 layout plan is `plans/n8n-team-projects-todo.md` in that repo.

## Folders and projects

- Until the 2026-10 Business upgrade there were no team projects, so every workflow lived in
  its owner's **personal** project. That is still true for nearly all of them as of 2026-11-24, when the first team
  projects were created and the first workflow was moved into one.
  The folders (IWbot, SDI, Calls, cnHeat, Ops, Gemini, Marketing, ClickUp, KeyTerms,
  Personal, plus Scratch — 11 as of 2026-09-21) hang off the maintainer's personal project.
  `GET /projects` now lists projects directly. Ownership rows also carry them: workflow rows
  carry `shared[].projectId` (the list) or `shared[].project{id,name,type}` (single GET);
  credential rows carry `shared[].{id,name}` with the name as `First Last <email>`. `n8n.py folders`
  collects projects that way and lists each one's folders; `migrate --to <email>` resolves a
  user through the credentials they own (so a brand-new user needs one dummy credential
  before it can be a destination).
- `GET /projects/{pid}/folders` pages with **`take`/`skip`**, not the `limit`/`cursor` every
  other list endpoint uses (`limit` → 400 "Unknown query parameter"). It defaults to **10 per
  page** while reporting the real total in `count`, and an earlier note here wrongly claimed it
  returned everything in one page. That cost us: with 11 folders, the 11th (Scratch) was
  invisible to `n8n.py folders` and looked deleted. Pass `take` and compare the row count
  against `count` — `n8n.py folders` now does, and warns if they disagree (2026-09-21).
- Create new workflows **into** a folder (`create --folder <id>`) rather than leaving them at
  the project root.
- Folder membership is **write-only on the public API, but readable through the official MCP**
  (2026-09-21). The REST side reports nothing: a workflow created with `parentFolderId` into a
  known folder still reads back `parentFolder: null` on `GET /workflows/{id}`, despite the
  schema declaring the field, and `GET /workflows` has no folder filter — so per-folder
  `totalWorkflows` is all REST gives you. The official MCP's `search_workflows` **does** return
  `parentFolderId` per workflow, which is the only way to enumerate what is in a folder or
  sitting loose at the project root. An earlier note here said membership was simply
  unreadable; that is true of REST only.
- Per-folder counts are **live-only**: archiving a workflow decrements them (Scratch went 42 →
  18 across the 2026-09-21 cleanup). So `sum(folder counts)` vs your live workflow count tells
  you *how many* sit at the project root, even when REST can't tell you which.
- **Moving an existing workflow works**, two ways. A REST `PUT` carrying `parentFolderId`
  relocates it (verified 2026-09-21 by watching the destination count go 18 → 19 → 18) — but a
  PUT on a published workflow republishes it, so prefer the official MCP's
  `move_workflows_to_folder` for anything live: it is purpose-built, takes up to 20 ids at once,
  and preserves publish state. Either way the move validates the whole graph, so a workflow
  with disconnected nodes can't be moved by API (the UI drag has no such check).
- A workflow in someone else's personal project can't be foldered into yours without
  `transfer`, which changes who can see its credentials — ask first.

## Moving workflows between users

`PUT /workflows/{id}/transfer` and `PUT /credentials/{id}/transfer` (`destinationProjectId`)
are **not** license-gated here (verified 2026-09-21: bad ids answer 404 "make sure you have
the permission to move it", not a `feat:` 403), and `POST /credentials` accepts `projectId`,
so an admin key can stub a credential straight into another user's personal project. That is
what `n8n.py migrate` builds on. Transfer keeps the workflow id, so sub-workflow references
(`workflowId` resource locators, mode `list` or `id`) and webhook paths survive; a transferred
workflow whose credentials stayed behind fails at run time, hence stubs or moves
first. Verified end to end 2026-09-21 (one published workflow, a personal project → DevOps user): transfer
answers 204 and keeps `active`; `POST /credentials` with `projectId` lands the stub in the
other user's project; the re-point PUT republishes (`versionId == activeVersionId`). Two
validation rules the stubs and PUT hit: credential fields whose name contains `url` must be
valid URLs (`OAuth url is not a valid URL`), and a workflow whose `description` is `null`
is rejected on PUT (`Expected string, received null`) — `n8n.py` handles both. Re-running
`migrate` is safe: stubs are reused by name+type and an already-moved workflow is only
re-pointed. Because that PUT republishes, `migrate` leaves out a published workflow with an
unpublished draft, and skips the re-point when the versionId changed after planning (that the
transfer itself leaves versionId alone is assumed, not yet re-verified live). `POST /n8n-packages/export` is also available (400 on an empty body, not 403) for
instance-to-instance moves via `n8n.py package export/import`.

## Data tables

- The row path carries no project segment: `GET /data-tables/{id}/rows` works,
  `/projects/{pid}/data-tables/{id}/rows` is a 404 (2026-09-04).
- **Reading rows: cursor only, 250 per page, no total** (2026-09-10). `limit` above 250 →
  `400 request/query/limit must be <= 250`; default 100; `skip`/`offset` → 400. Page with
  `nextCursor` → `?cursor=`, and note the API returns a `nextCursor` even on the last page, so
  a walk that only stops on a missing cursor never terminates — stop on a short or empty page
  too (`n8n.py` `paged()` does). `filter` must be fully percent-encoded JSON, reserved
  characters included, or the answer is `400 Parameter 'filter' must be url encoded`. The
  `count` the MCP's `get_data_table_rows` reports comes from n8n's internal `/rest/` endpoint;
  the public API has no equivalent.
- **Inserting rows works** (2026-09-10): `POST /data-tables/{id}/rows` with the `{"data":
  [...]}` envelope → `200 {"success": true, "insertedRows": N}`; 1000 rows in one call went
  through. The envelope is mandatory: a bare list → `400 request/body must be object`, a bare
  object → `400 request/body must have required property 'data'`.
- **Row update/upsert/delete and column changes: the spec lists routes this instance has not
  been seen to honor.** The running instance's own spec (`/api/v1/openapi.yml`, re-read
  2026-10-09) lists `PATCH …/rows/update`, `POST …/rows/upsert`, `DELETE …/rows/clear`,
  `DELETE …/rows/delete?filter=…` (both with `dryRun`), `DELETE /data-tables/{id}`, and
  `POST`/`PATCH`/`DELETE` on `…/columns`. What was actually tried here (2026-09-04) was
  different shapes — `DELETE …/rows?filter=`, `PATCH …/rows`, `POST …/rows/delete` — and each
  answered `405 Method Not Allowed`, so the session fell back to a Data Table node in a
  throwaway workflow for every delete and update. `PATCH /data-tables/{id}` with `columns`
  → `Invalid input`, which matches the spec (that route renames the table; columns have their
  own routes). Treat the spec's routes as unconfirmed: before relying on one, probe it
  read-only with `dryRun=true` (`raw DELETE /data-tables/<id>/rows/delete --param
  'filter=<json>' --param dryRun=true`; pass raw JSON, n8n.py URL-encodes it) against a
  scratch table, and if it works, record it here with the date. Until then, the official MCP's column tools and a Data Table
  node remain the known-good paths.
- An API key needs the Data Table scope to read them; a `Forbidden` on `/data-tables` was a key
  without it (2026-07-10), not a server problem — check the key first.

## Lifecycle timing (what a script has to wait for)

| Behavior | Verified | Consequence |
|---|---|---|
| Unpublishing is **asynchronous**: a `DELETE /workflows/{id}` straight after an unpublish can answer `409 Workflow is still being unpublished` | 2026-09-19 | Retry the DELETE with backoff (2s, 4s, 6s…) or the workflow leaks. Both of the workflows repo's probe scripts leaked a scratch workflow before this was fixed; `n8n.py delete` and `n8n.py probe` retry for you |
| Publishing is not instantaneous — a webhook on a freshly published workflow can 404 for a moment | inferred, not timed | Both probe scripts in the workflows repo sleep 1.5–2 s after publish before calling the webhook, and stopped seeing the race. `n8n.py probe` does the same. Time it properly if it ever matters |
| Execution **retention is tiny**: roughly 1 retained run on the nightly syncs, ~20 on a busy MCP workflow (oldest retained run on one was 2 hours old) | 2026-09-08 | Never design attribution or reconciliation around "look up the execution from N days ago". Stamp a durable record at write time and compare current state instead |

## Scratch workspace for throwaway workflows

Probing a sub-workflow tool or running SQL through an n8n-held credential means creating a
temporary webhook-triggered workflow, calling it, and deleting it. Those belong in the
**Scratch** folder, `7f9R9BpqWNUzYnYN` in the maintainer's personal project (created
2026-08-18, 18 workflows after the 2026-09-21 cleanup) — never at the project root and never in a
production folder. Set `N8N_SCRATCH_FOLDER` to it rather than hardcoding it; `n8n.py probe`
reads that variable and refuses to create anything without it, which is deliberate.

Probe webhooks are guarded by the httpHeaderAuth credential **IWbot Eval Token**
(`KSBWLuPvUonH2Xl3`, header `X-IWbot-Eval-Token`, value in `IWBOT_EVAL_TOKEN`). The iwbot eval
trigger uses the same credential. That means anyone holding the token can also call the eval
webhook, which runs iwbot as a named user with that user's Sonar access. Treat the token like a
Sonar credential. Verified 2026-09-25: an authenticated `probe sql` returns rows, and a request
with the wrong header gets `403 Authorization data is wrong!` from n8n.

Scratch is not self-cleaning, so name throwaways `TEMP-…` and check
`n8n.py workflows --name TEMP- --all --archived` after a probing session (the same sweep
SKILL.md gives for a killed probe run; `active=yes` rows are still-published webhooks). Scratch is a mix of
deliberate scratch work, worked examples and leaked harnesses; list its contents with the
official MCP's `search_workflows` and filter on `parentFolderId`, since REST can't.
One leaked harness, `TEMP-PG-Probe-IW-VectorDB`, sat published for two days in 2026-09
before the probe scripts learned to retry teardown, exposing a webhook that ran arbitrary SQL
through a live credential. That is why the sweep is worth running.

`probe sql` verified end to end 2026-09-21 against `IW-SDI (RO)` (postgres) and
`Authenticate Connection` (mySql, the AMS `authenticate` DB): create → publish → webhook →
unpublish → delete, real rows back, nothing left behind; `DESCRIBE sites` verified on the same
credential the same day, so schema introspection works through this path too. The instance's four `postgres` and
three `mySql` credentials are the engines it covers; any other credential type is refused
before a workflow is created.

Verified 2026-11-19 on a MySQL and a Postgres credential: the node inserts the probe statement
with JavaScript replacement-pattern rules, so `$$` reaches the database as `$`, a `$` before `'`
or a backtick vanishes, and `$&` becomes the placeholder text. `$1`, `$5` and `$tag$` pass
through unchanged. `probe sql` refuses the rewritten forms.

## Code node built-ins

`require('crypto')` loads in JavaScript Code nodes (verified 2026-09-25: a production Code node
calls `randomBytes` on every run, and three other production workflows require it too). Use it for a
random token or nonce rather than `Math.random`. Other Node built-ins are unverified here; test
one in a Scratch workflow before depending on it.

## Backing store

The instance runs on SQLite in Docker, not Postgres. It has one failure mode worth knowing
from the API side: when checkpoints get starved the `-wal` file grows to rival the database
(16.2 GB on a 16.2 GB DB, 2026-08-11) and the whole instance slows down. That is a host
operation to fix (stop the container, `PRAGMA wal_checkpoint(TRUNCATE)`), not something the
API can do — escalate rather than retrying calls into it.

## Rate limiting / crowdsec

A burst of API calls (a 139-request folder move, 2026-08-18) tripped the reverse proxy's
crowdsec `http-probing` scenario and banned the source IP for a while: every request
suddenly fails at the proxy, not with an n8n error. Pace bulk loops (a short sleep per call,
serial not parallel) and stop at the first connection-level failure rather than retrying
into the ban.

## MCP Server Trigger connectors (claude.ai)

The workflows that *are* MCP servers (call-data-mcp, sdi-mcp) back the claude.ai
connectors. Verified 2026-09-29 on 2.41.x:

- **Auth is stamped by the reverse proxy, not sent by claude.ai.** call-data-mcp and sdi-mcp
  use `headerAuth`; the proxy's dedicated `mcp.` host route (path prefix `/mcp/`) adds the
  shared header to every request, so only traffic through `https://mcp.infowest.com/mcp/<uuid>`
  passes and the same path on `n8n.infowest.com` is rejected. Not every trigger uses header
  auth — check a trigger's `authentication` parameter rather than assuming.
  Either way the UUID path is the only client-side secret; keep it out of anything shared.
  Older docs that say `auth: none` for call-data-mcp / sdi-mcp predate the header.
- **Check what a connector advertises without any secret**: POST a JSON-RPC `initialize` to the
  `mcp.` URL with `Accept: application/json, text/event-stream`, echo the `mcp-session-id`
  response header, then POST `tools/list`. The descriptions it returns are what the server is
  serving right now.
- **claude.ai caches each connector's tool list.** After a `$fromAI` hint or tool-description
  deploy the server serves the new text at once, but claude.ai (and Claude Code sessions using
  the `mcp__claude_ai_*` proxy tools) keep the old list until someone clicks **Refresh tools**
  in the connector's settings. A connector reconnect alone did not refresh it. Deactivating or
  republishing the workflow is not needed. So: verify with `tools/list`, then Refresh tools,
  before judging whether a hint change worked.
- **Tool arguments of a connector call** are easiest to read from the trigger's own run:
  `runData["MCP Server Trigger"][0].data.main[0][0].json.mcpToolCall` = `{toolName, arguments}`.
  The tool node's `inputOverride.ai_tool` carries the same values with every optional field
  filled in as `""`.

## Executions

- Execution IDs are integers; the `DELETE /executions/{id}` response returns `id` as a number
  while every other endpoint returns strings.
- Execution data for chatty workflows (iwbot, call analytics) is multi-MB. Fetch metadata
  first; `--data` summary; then one `--node`. Oversized executions return without data unless
  `ignoreDataSizeLimit=true`.
- `GET /executions` applies `startedAfter`/`startedBefore` server-side (2026-11-12), although
  the bundled spec doesn't list them, so a cursor walk with a window ends at its start.
  `executions --summary` relies on this; if it regresses, the walk pulls the workflow's whole
  history.
- `GET /executions` leaves out runs still in progress unless you pass `status=running` (seen
  twice on 2026-11-21; the editor does show them). A watcher that waits until "every listed run
  has `stoppedAt`" stops early whenever a short run finishes beside a long one: a 2-second run
  ended, and a 13-minute sibling started a second later never appeared in the list. The same
  gap hits `n8n.py executions` without `--status` and the `executions --summary` status counts.
  To wait for a run, query `status=running` too, or poll `GET /executions/<id>` once you know
  the id.
- Sub-workflow tools run as `mode: integrated` executions of their own; the parent's node
  output shows only what the child returned.
- Manual-trigger workflows can't be started through the public API. Headless runs need a
  Webhook (or Schedule/Chat) trigger — the established throwaway pattern is a webhook-triggered
  copy, `GET /webhook/<path>`, then delete the copy (`n8n.py probe` does exactly this). The
  official n8n MCP's `execute_workflow` (`executionMode: "manual"`) can fire manual triggers;
  the public API can't.
- An agent's or chain's LLM calls, parser output and tool invocations are **not** on the node's
  `main` port. They sit on `ai_languageModel` / `ai_outputParser` / `ai_tool` ports of the same
  execution, reachable through `includeData=true`. A reader that only walks `data.main` reports
  an AI node as having produced nothing; `n8n.py execution <id> --node <name>` reads every port.
- An execution whose workflow uses a credential your user can't access (one owned by someone
  else and not shared to you, e.g. a Slack bot credential) comes back with every item redacted:
  `{"json": {}, "redaction": {"redacted": true, "reason": "credential_inaccessible"}}`, even on
  nodes that never touch that credential. Status and per-node timings still read normally, and
  so do item counts and which output of an IF received them (seen 2026-11-14). Verify
  the outcome from the destination instead (the Slack message, the email) — seen 2026-11-11.
- The **Microsoft Outlook account** OAuth credential (`microsoftOutlookOAuth2Api`) has mail
  scopes but not `User.Read`: an HTTP Request node using it on `GET graph.microsoft.com/v1.0/me`
  returns 403 `Authorization_RequestDenied`. To health-check the credential, call
  `/v1.0/me/mailFolders/inbox?$select=id` instead (200) — seen 2026-11-11.

## Related tooling

- The **n8n workflows repo** (`devops/n8n` on git.infowest.dev) is the
  mirror of every production workflow with per-workflow `CLAUDE.md`s, node-shape rules, and
  deploy scripts (`scripts/upload_workflow.py`, `download_workflow.py`, `apply_release.py`)
  that use these same `N8N_API_URL` / `N8N_API_KEY` vars. Server is source of truth; the repo
  is synced from it. Edit workflow *contents* with that repo's conventions and its MCP tooling.
- **Community `n8n-mcp`** (`npx -y n8n-mcp@latest`, tools `mcp__n8n-mcp__*`) exposes the same
  public API plus node documentation/validation. The workflows repo retired it in 2026-09 (its
  `.mcp.json` now carries the official server); see `n8n-mcp.md`. If you meet it elsewhere,
  never install it globally — a global bin shadows `npx @latest` and pins sessions to a stale
  version.
- **Official instance-level MCP server** (`https://n8n.infowest.com/mcp-server/http`; enabled
  2026-09; `mcp__n8n__*` in Claude Code, `mcp__claude_ai_n8n__*` in claude.ai) is n8n's own
  connector: it runs manual-trigger workflows, tests with pinned data, edits workflows with
  validation, and mutates data-table columns, which the public API can't. OAuth per user; only
  reads workflows with **Available in MCP** on; `teamProjectsEnabled: true` since the Business upgrade. Details and
  what was verified live: `n8n-mcp.md` in this directory.
- Workflows that other skills lean on: `site-directory-builder` (site name authority on
  IW-VectorDB), `netbox-ipadmin-sync` (04:00 America/Denver, writes tagged
  `changelog_message: "n8n ipadmin-sync"`), `icinga-monitoring-tool` / `librenms-monitoring-tool`
  (iwbot's NetworkStatus agent), `sonar-search-tool`, `cnheat-tool`.
