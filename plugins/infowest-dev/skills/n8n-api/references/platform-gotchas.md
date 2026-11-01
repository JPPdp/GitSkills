# n8n platform gotchas that bite through any client

These are n8n behaviors, not InfoWest ones: they hit you the same through the REST API, the
official MCP, `n8n-cli` and the editor UI. They are here because each one fails *quietly* — the
write succeeds, validation passes, and the workflow does the wrong thing at runtime. Node
authoring itself belongs elsewhere (n8n's `n8n-skills` plugin, or the workflows repo's
`.claude/rules/`); this list is what to check after a deploy and what to suspect when a
workflow's behavior doesn't match its JSON.

Facts gathered from InfoWest's n8n workflows repo (`devops/n8n`, `.claude/rules/gotchas.md`,
`node-reference.md`, `n8n-migration.md`), where each was learned from a production incident.

## Silent parameter loss

| Gotcha | Why it's quiet | What to do |
|---|---|---|
| An unknown or misspelled parameter **key** is accepted and ignored | The API, the MCP and the UI all store it; the node reads its own key, finds nothing, and runs on the default. Merge's `numberInputs` mistyped as `numberOfInputs` leaves a 2-input Merge | Take key names from the node's own property list, never from memory. A `diff` of the deployed JSON against what you meant catches it; validation does not |
| Fields hidden by `displayOptions` are stripped on save | You set a field that only shows under a different mode; validation accepts it, the server drops it | Set the mode/resource field first, then the fields it reveals |
| A full PUT replaces every node verbatim | Any node whose parameters in the payload were stale or default-shaped is silently flattened to those defaults. A Schedule Trigger reverted from 10-minute to daily-midnight this way | Re-read trigger configs after every PUT. `n8n.py update` asserts the deployed graph matches what you sent |
| `$fromAI('name', …)` parameters not declared on the target's Execute Workflow Trigger are dropped | No error on either side; the model simply can't set that input | Declare every field a `$fromAI` feeds in the sub-workflow's `workflowInputs.values` (the `$fromAI` key itself can differ from the field name) |
| A backtick inside a `$fromAI` description truncates the tool schema | The description is a JS template literal; an inner backtick closes it early and the parameter disappears from the tool contract | No backticks in `$fromAI` descriptions |

**A `$fromAI` key named like a JavaScript object internal fails the tool on every call.** Not
silent, but it reads as a model mistake: each call errors `Invalid parameter key`, the agent
retries three or four times with different arguments and then gives up or falls back to another
tool. n8n's `$fromAI` resolver rejects any key on its prototype-pollution deny list
(`isSafeObjectProperty()` / `unsafeObjectProperties` in `packages/workflow/src/utils.ts`:
`caller`, `callee`, `arguments`, `constructor`, `prototype`, `binding`, `mainModule`, `_load`,
`__proto__` and a few more), and the check runs while the tool node resolves its parameters, so
it fires whatever the model sends — even a call that leaves that parameter empty. A call-search
tool with an ANI filter keyed `caller` failed every lookup, in an agent and in an MCP connector,
after an n8n upgrade added the name to the list. Rename only the `$fromAI` key (`caller_number`);
the `workflowInputs` field it maps to can keep its name, so the sub-workflow is untouched. The
list can grow on any upgrade, so re-scan every `$fromAI('<key>'` against the current `utils.ts`
after upgrading.

The same deny list applies to **any expression that reads such a property**, not just `$fromAI`
keys. `$json.body.caller` and `$json.body["caller"]` both fail in the expression sandbox. In a
field mapping on an Execute Workflow node with `onError: continueRegularOutput`, that failure is
silent: the node passes its input through. A probe harness that mapped a sub-workflow's `caller`
input that way returned its own webhook envelope for every call. Read a reserved-named value
without a property access, e.g. `Object.entries(o).find(e => e[0] === "caller")?.[1]`, or
re-key it in a Code node first (`in_caller`). `n8n.py probe call` does the former.

A **JSON number or boolean** fed into an Execute Workflow input mapped as a `string` fails the
same silent way: with `attemptToConvertTypes: false`, a payload like `{"lat": 37.05}` made the
node pass its input through in ~0.1 s and the sub-workflow never ran, while `{"lat": "37.05"}`
worked. Stringify scalars in the mapping expression (`String(v)`); `n8n.py probe call` does.
`attemptToConvertTypes: true` should also avoid it, but that path hasn't been verified live.

## Runtime behavior that differs from the editor

- **`errorWorkflow` doesn't fire on manual runs**, and `$getWorkflowStaticData` only persists on
  production ones. A manual test of an error path proves nothing about production.
- **Data Table filters default to `anyCondition` (OR), not AND.** On a delete that is the
  difference between removing one row and removing most of the table.
- **The HTTP Request node discards a 4xx body** unless `options.response.response.neverError`
  is set. A recovery branch that reads the error payload gets nothing and no-ops. This shipped
  once and no-op'd every existing-account update for about 36 hours.
- **`retryOnFail` decides from item 0 only.** A batch where the first item succeeds never
  retries, however the rest fared.
- **Sub-workflows called by a published parent run the published version, not your draft.** A
  partial update that saves a draft changes nothing about what production executes until you
  publish.
- **The Slack node's `replies` operation without Return All makes one `conversations.replies`
  call, and Slack returns a thread oldest-first.** With `limit: 10`, a thread longer than ten
  messages hands the workflow the first ten, never the newest, so an agent fed that history
  answers from the start of the thread. Set `returnAll: true` and cap to the newest messages
  in your own code (keep the root).
- **An agent prompt expression can render an extra space before a `${...}` that directly follows
  a non-space character in the expression source.** In a user prompt written as one template
  literal inside the expression, `\n${x}` was stored as newline, space, x, and `<TAG${y}>` as
  `<TAG y>` even when `y` was empty, while `Label: ${x}` did not double its space (n8n 2.41.2,
  read back from the agent's Postgres memory). Don't match rendered prompt text with exact
  whitespace; use `\s*` / `\s+`.
- **A Postgres node with `alwaysOutputData` emits a placeholder item on zero rows**, and it is
  not always the same shape: sometimes `{success: true}`, sometimes an empty `{}`. A formatter
  that filters only one form renders the other as a real row with every field undefined. SDI
  Search once reported "1 location found ... Location ID: undefined" for a UUID that doesn't
  exist, and the agent reading it treated that as a hit. Filter on a key every real row carries
  (the id column), not on the placeholder's shape.
- **The MySQL node (v2.5) binds `queryReplacement` values by occurrence order, so a reused
  placeholder misbinds.** `SELECT $1 a, $2 b, $1 c` with `["p", "q"]` returned `a=p, b=p, c=q`,
  with no error. Distinct placeholders, each used once and numbered in text order, bind
  correctly, including `$10`+, numbers, and strings with commas, quotes or backslashes
  (re-probed 2026-09-28, n8n 2.41.x). For a repeated value, repeat it in the array. When a Code
  node builds the SQL, emit each placeholder as you push its value
  (`const p = v => '$' + params.push(v)`), return `params`, and bind
  `queryReplacement: ={{ $json.params }}`. Never quote-escape model or user text into the query.

## Code nodes (n8n 2.x task runners)

`$env` is blocked — pass values in through a Set node or a credential. JavaScript is
CommonJS: `require()`, no `import`. Python is the native runner, not Pyodide: items are
`_items` and fields use bracket notation, and the old Pyodide helpers are gone. Only
allow-listed npm/pip packages are importable, and the list is a property of the runners image,
not of n8n — a Code node that works locally can fail on the server. Node built-ins are gated
separately (`references/infowest-instance.md` has what loads here). The Python allowlist, the
missing helpers (`_input`, `_('Node')`), the `timedelta` segfault at data volume and the JS
sandbox's missing `process` are in `code-node-runtime.md` in this directory — read it before
writing a Python body, since each of those fails the node with no Python traceback.

Testing a Code node body offline with `new Function(...)` from an ES-module (`.mjs`) script: the
module has no `require`, so a body that calls it throws `require is not defined`. Pass one in as
a parameter, built with `createRequire(import.meta.url)` from `node:module`.

**`$execution.mode` is `production` or `test`, never `trigger`.** In a Code node it reports
whether the run was automatic (`production`: schedule, webhook, any trigger) or started from the
editor (`test`). n8n's docs also list `evaluation`, for workflow test runs, which a
`mode !== 'production'` check treats like a manual run. The execution list's `mode` column (`trigger`,
`webhook`, `manual`, ...) is a different field. A date gate meant to let only manual runs skip
the date check tested `$execution.mode === 'trigger'`, never matched, and let every scheduled
run through, so a monthly report emailed its recipients daily (2026-11-12..14, n8n 2.48.4).
Manual tests can't catch this, because they take the other path. Check a gate on a scheduled
execution, by which branch of the IF after it received the item
(`n8n.py execution <id> --node "<IF name>"` labels them `main[0]` true / `main[1]` false).

**An all-`{}` execution may be redacted, not empty.** When a workflow uses a credential your
user can't access, every item in every node reads back as `{}` (`infowest-instance.md`,
execution data). `n8n.py execution --node` and `--data` warn when they see redaction, and
`executions --summary --find` lists the redacted executions it couldn't search. Don't diagnose
node logic from those empty items: an earlier version of this note did, concluding that a Code
node returning `[]` still passes one empty item downstream, which is not what happened.

## Data tables

Node parameters and chain wiring (`executeOnce` / `alwaysOutputData` on delete chains,
Data Table node operations) are authoring questions for n8n's `n8n-skills` plugin. What is
specific to this instance and API (observed 2026-08-27 to 2026-09-10, tens of thousands of
rows a run):

- **No row count anywhere on the node or the public API.** `GET …/rows` carries no total and
  the Data Table node has no count or offset, so a `returnAll` read can't be checked against
  an expected count and, if it truncates at scale, truncates silently. Order the bulk read by
  a monotonic column and compare it with `limit: 1` boundary probes (ASC and DESC): truncation
  of an ordered read is a prefix, so both boundaries can't survive it.
- **Node writes run at about 32 rows/s, one row per item** (1000-row upsert in 31 s, twice;
  held across an 11.4k-row insert; nothing larger timed). A 100k-row backfill is ~50 minutes
  of writes, which is where the 3600 s `executionTimeout` bites. For a bulk load from outside,
  `POST /data-tables/{id}/rows` took 1000 rows a call.
- Filters default to OR (see the `anyCondition` note above).
- Through the official MCP, `get_data_table_rows` caps at 100 rows a call (it does report the
  total `count`, which the public API doesn't) and `add_data_table_rows` takes up to 1000.

## AI nodes and execution data

An agent's or chain's LLM calls, parser output and tool invocations do **not** appear on the
node's `main` port. They live on the sub-node ports — `ai_languageModel`, `ai_outputParser`,
`ai_tool` — inside the same execution. `n8n.py execution <id> --node <name>` reads every port
and says which one the items came from; a client that only walks `data.main` will report an
AI node as having produced nothing.

**A sub-agent's tool calls are in the parent execution, not only in child executions.** When an
AI Agent calls a sub-agent (`agentTool`) that calls `toolWorkflow` tools, each of those tool
nodes appears by name in the parent's `runData`, one run per call:
`inputOverride.ai_tool[0][0].json` is the argument the model sent,
`data.ai_tool[0][0].json` is what came back, and `metadata.subExecution` holds the child's
`{executionId, workflowId}`. The child itself is listed with `mode: integrated`. So "which tools
did the sub-agent actually call, with what" is one saved execution plus `jq`; there's no need to
chase every child run. The model sub-node's `inputOverride.ai_languageModel[0][0].json.messages`
is the exact prompt the model saw, including whatever memory replayed.

**An agent run's `source[0].previousNodeRun` can point at the wrong upstream run.** On agent
runs that were resumed after tool calls (`metadata.nodeWasResumed: true`), `previousNodeRun` was
simply the agent's own run index and `previousNodeOutput` read 0 whatever output the agent is
wired to. That index is right only while every upstream run feeds the agent. As soon as one
upstream run sends nothing down the agent's branch (an IF routing an item the other way), the
two drift apart: in one Call Identifier execution the agent's four runs pointed at IF runs 0-3
while the runs that had emitted items on that branch were 1-4. Pairing agent outputs to inputs
by that index silently hands one item another item's answer. Pair by content instead: check
that the agent's tool-call arguments (for example the phone number searched) match the input
item. The latest call is at `metadata.subNodeExecutionData.actions[0].action.input`, earlier
ones at `metadata.subNodeExecutionData.metadata.previousRequests[].action.toolInput`.
(Observed 2026-11-17; every agent run in the sample was a resumed one, so whether a run with
no tool calls shows the same is not known.)

**Agent memory replays the model's own earlier turns, and what it keeps of the tool calls
depends on the n8n version.** Earlier 2.x builds kept only the LAST tool call of each turn: a
turn that ran Search → Detail → Qualifier came back as the question, one Qualifier call and its
result, and the final answer. On n8n 2.40.x (checked 2026-09-24 in a Postgres memory table), the
agent saves every tool call and result of a turn as its own message (`human, ai, tool, ai, tool,
ai`). Either way, a "remembered" fact is the model's own earlier wording or an old tool result,
not this turn's data. Over a multi-turn thread a small model starts copying that history. On
the older build, from about turn 4 of a 7-address serviceability thread, a Flash-class sub-agent called only the last tool and wrote fiber verdicts and
competitor lists that no tool had returned, all wrong. A fresh session answered the same address
correctly, and that difference is the diagnostic. Confirm it by reading run 0's
`ai_languageModel` input messages; the prior turns show a single `AI: [tool_call]` / `Tool:`
pair. Prompt rules only reduced this. Removing memory from the sub-agent fixed it, with the
parent restating the context in each handoff (the parent keeps its own memory) and the parent
told not to re-answer data facts from its memory either.

The same failure shows up on any sub-agent whose prompt says "answer follow-ups from memory when
the detail is already there": a live-record lookup agent answered "what's their email?" from its
memory, with no tool call, on every run of a replayed thread. Making every sub-agent stateless
and keeping memory only on the top agent (rule of thumb: *memory resolves references, tools
supply facts*) put every follow-up back on a fresh tool call, and cut cost where the old path
retried. The price is that the parent must carry the context, so each sub-agent's `$fromAI`
request hint says it has no memory. Word that hint as "resolve references, keep the user's
scope", not "restate the site, company, timeframe": a parent told to restate a company invented
one, turning an unscoped "any outages?" into a query across every company the tool covers. And
the top agent can still re-answer a same-subject follow-up from its own previous reply, so check
follow-up turns for a tool call, not just a correct answer. A soft rule didn't fix that; a blunt
one did: "every factual follow-up calls the owning sub-agent again, even when your previous reply
already shows the answer", with a worked example in the prompt, took a same-person directory
follow-up from 1 pass in 13 runs to 9 of 9.

**Simple Memory forgets a session after an hour idle, and its window is smaller than the setting
suggests.** `memoryBufferWindow` keeps sessions in n8n's process RAM and drops any session idle
for more than an hour (`cleanupStaleBuffers` in the node source); a restart drops them all. So a
Slack thread picked up after lunch starts with no memory, and whatever history the workflow
pastes into the prompt is the only context. `contextWindowLength` is k *interactions*, but the
window keeps the last 2k *messages*, and each tool call and each tool result is a message. At
k=10 that held about five turns that used a tool. For conversations that span hours use Postgres
Chat Memory (`memoryPostgresChat` v1.4: the same `sessionIdType` / `sessionKey` /
`contextWindowLength` keys plus `tableName` and a `postgres` credential). Create its table
yourself: LangChain's `CREATE TABLE IF NOT EXISTS` makes only `id SERIAL, session_id
VARCHAR(255), message JSONB` with no index and no timestamp, and it reads the whole session on
every call before applying the window. Add `created_at timestamptz NOT NULL DEFAULT now()` and an
index on `(session_id, id)`; the node's own CREATE is then a no-op. Clean up by deleting whole
sessions that have been idle long enough, not rows by age: a row-level cut can keep a tool result
whose tool call was deleted, which the Anthropic API rejects. The memory stores the fully
rendered user prompt of every turn, including any history block the workflow pastes in, and
every tool result, including customer data, so the table holds what the tools returned.

**Cap what the agent replays from memory with `maxTokensFromMemory`.** Because memory keeps each
turn's fully rendered prompt and every tool result, a long thread's agent prompt keeps growing
until the window slides. In one real Slack thread the top agent's prompt went from 23K to 191K
tokens. One 130K-character prompt was 43% old tool results (sub-agent reports of 10-17K
characters each), 28% remembered user prompts (the pasted thread history alone was 25%, repeated
ten times), 15% answers and 13% system prompt. The AI Agent (v3/v3.1) and AI Agent Tool (v3)
take `options.maxTokensFromMemory` (default 0 = everything). It is a hidden option, so you can
only set it through the JSON or the API. The agent's `loadMemory` runs LangChain `trimMessages`
(newest first, starting on a human message) and then drops tool messages whose tool call was
cut, so the history it sends stays valid for Anthropic. One setting caps both the repeated
history and the old tool results. Two costs: the
agent remembers fewer turns, and once a thread passes the cap, the start of the kept history
shifts every turn, so less of it is reused from the prompt cache across turns. Caching within a
turn is unaffected. (Node source, n8n 2.40.2 and 2.41.2, 2026-09-24.)

**To stop the pasted history repeating, anchor it on a watermark stored in the prompt itself.**
Measured on real sessions, the history block was 90% of each remembered user prompt and about
38% of everything the memory replayed. Two facts about `memoryPostgresChat` decide how to fix
it. The stored row is the rendered prompt verbatim, as `message->>'content'` (the JSON is
`{type, content, additional_kwargs, response_metadata}`, with no `data` wrapper). And all of a
turn's rows (the human prompt, each tool call and result, the answer) are written in one burst
when the agent finishes, milliseconds apart, while the history was fetched when the turn
started. So `created_at` can't tell you what the agent saw: a message posted during a long turn
is older than the write and in no prompt. What works: render the newest message timestamp the
prompt contains into the prompt (`<HISTORY through="<ts>">`), have a Postgres node before the
prompt-building Code node read it back from the session's latest `human` row, and send only
what was posted after it plus the thread's first message and a short recent tail (the memory cap
may already have trimmed the turn that held the older messages). Anchor the extraction regex on
a template-only neighbour such as the closing tag of the block before it, since earlier fields
(a user-editable display name) can contain a fake watermark. Omit the watermark when the history
fetch failed, or the next turn skips messages nobody saw. Keep the per-user session key: a
thread-wide key replays one user's private answers to another.

**A parent agent re-calls a sub-agent that returned something off-target, until `maxIterations`.**
Asked for a joke on a topic the joke APIs had nothing for, the top agent called the joke sub-agent
ten times, got an off-topic joke each time, then hit its iteration cap and errored. The sub-agent's
tools had side effects (each call recorded a joke as told), so the loop wrote ten rows. A parent
rule of "don't re-call a sub-agent because its result was off-target; relay what it returns"
stopped it. That is a limit on retries within one turn, not on the follow-up rule above: a new
factual question still gets a fresh call. Assert it in an eval with a max-runs check on the
sub-agent node.

**The Guardrails node fails closed when its own classifier model errors, and `retryOnFail` never
fires.** The node catches the model error (a Gemini 503, say) itself and routes the item to its
Fail output with the check marked `triggered: true, executionFailed: true`, so a harmless message
gets the refusal branch and the node never throws, which is the only thing node-level retry reacts
to. To tell an outage from a real verdict, put an IF on the Fail output that tests whether every
triggered check in `$json.checks` has `executionFailed === true`, and route that case on purpose.
Either way has a cost: failing open means the guardrail is off for as long as the classifier model
is down, and failing closed means users get refusals during the outage. Fail open only for
checks that just keep the agent on topic; keep failing closed for checks that stop attacks such as
jailbreaks or prompt injection. Deterministic gates elsewhere in the workflow are unaffected.

**The Gemini chat model node has no retry option, so use the agent's fallback model.**
`lmChatGoogleGemini` exposes no `maxRetries`, and node-level `retryOnFail` on a model sub-node is
undocumented, so a transient 503 reaches the user. The AI Agent and the AI Agent Tool (`agentTool`
v3) take `needsFallback: true` plus a second model wired to `ai_languageModel` input index 1; the
fallback runs only when the primary call errors, so it costs nothing on healthy turns. A
different vendor is the useful choice (it doesn't share the outage), and one fallback model node
can be wired to several agents. (From `get_node_types` on n8n 2.40.x; exercised by real Gemini
503s on 2026-09-24, when the fallback answered every affected turn.)

Two things that outage showed:

- **With a Gemini 3 primary, the fallback finishes the turn.** Gemini 3 requires its own
  `thought_signature` on every function call in the turn's history, and a call made by the
  fallback has none. LangChain retries the primary first on each agent iteration, so after the
  fallback's first tool call every later Gemini call fails with 400 `Function call is missing a
  thought_signature in functionCall parts`, and the fallback answers. The red errors in the
  execution are noise, not a failed turn. The same rule should also stop a Gemini 3 model from
  serving as the fallback for a non-Gemini agent once any tool has been called (inferred, not yet
  observed; Gemini 2.5 doesn't enforce signatures).
- **The fallback's answer quality is real quality.** It answers real users during an outage, and
  a smaller model can follow the prompt less closely. One iwbot fallback turn searched once,
  with the town inside the query text instead of the tool's city filter, and reported an address
  as not found when the record existed. Run the agent's eval against the fallback model too, and
  when an answer looks wrong, check which model node actually produced it.

**Anthropic prompt caching is a node option from `lmChatAnthropic` v1.5:** `options.promptCaching`
(`disabled` / `5m` / `1h`). v1.3 has no such option, and older answers that "n8n can't cache
Anthropic prompts" predate it, so bump the node's `typeVersion` first. The node adds a top-level
`cache_control: {type: "ephemeral", ttl}` to the request (automatic caching), so Anthropic caches
the longest unchanged prefix, in order: tool definitions, then the system prompt, then the
messages. Three things decide whether it pays:

- **Keep the system prompt identical between turns.** Anything that changes per request, such as
  `{{ $now }}` to the minute, a requester name or a per-message flag, makes every system prompt
  unique, so nothing after the tool definitions is reused across turns. Put those values in the
  user message instead and keep only stable ones (the date, per-user or per-channel settings) in
  the system prompt.
- **The execution can't show you a hit.** The node's token parser reports `promptTokens` =
  uncached input + cache writes + cache reads, so a cached call looks exactly like an uncached
  one in `tokenUsage` and in any cost harness built on it. Check the Anthropic Console's usage
  view. A cached iwbot call there showed 2 uncached input tokens, 16,515 cache reads and 182 cache
  writes, about 87% cheaper than the same call uncached.
- **Pick the TTL for the reuse you actually get.** A 1-hour write costs 2x the input price and a
  5-minute write 1.25x. If reuse happens only within a turn (an agent's tool-call iterations,
  seconds apart), the 1-hour cache can cost more than no cache. Use 5m unless the Console shows
  turns reusing the cache more than five minutes apart.
- **Small prompts don't cache at all.** A prefix shorter than the model's minimum cacheable
  length (4,096 tokens on Haiku 4.5) is sent uncached with no error, so turning caching on for a
  short classifier or a one-tool agent does nothing. It also costs nothing.

On v1.5 an unset `thinkingMode` leaves the field out of the request, so the model's default
applies. That is the same as v1.3 with the thinking toggle unset,
so the version bump alone doesn't change behavior. v1.6 (the latest on 2.40.x and 2.41.x) differs from v1.5
only in the model field's default and display, so the same holds for bumping to it.

**Thinking effort is settable from v1.5.** `options.thinkingMode` takes `adaptive`, `disabled` or
`manual` (Opus 4.7 and later reject `manual`); with `adaptive`, `options.effort` appears (Opus:
`low` to `max`; Sonnet and Haiku: `low` / `medium` / `high`). The dropdown shows `medium`, but that
is only n8n's default once you pick `adaptive`. A node with `thinkingMode` unset sends no effort,
so the API default applies, and that differs by model: **Claude Sonnet 5 runs at `high` and Opus
5.5 at `medium`**. An agent built on Sonnet 5 without touching this setting is paying for high
effort. On iwbot's eval suite, setting the Sonnet 5 sub-agents to `medium` and the Opus 5.5 router
to `low` kept every case passing, cut sub-agent output tokens by 13-43% and made the slowest turns
up to a third faster; model-call counts per turn didn't change. Anthropic's guidance is to lower
effort, not add prompt text, to get less thinking, and to raise it for a node that starts
answering from too few tool calls.

Other model rules that surface through this node:

- Opus 5.5 rejects `disabled` (thinking is always on).
- Sonnet 5 returns a 400 for a non-default `temperature`, `topP` or `topK`.
- Changing the effort value invalidates that node's prompt cache once.

Four things to know about the token cap:

- **`adaptive` and `manual` cap the response at `maxTokensToSample`, or 4,096 when that is unset,
  and thinking counts toward it.** Set `maxTokensToSample` whenever you set `thinkingMode`, or a long answer can
  come back cut off.
- **Thinking tokens bill as output and do show up in `completionTokens`**, unlike cache hits, so
  an eval harness can compare effort levels on cost directly.
- **Leaving `thinkingMode` unset doesn't make `maxTokensToSample` safe to leave unset.** The
  limit then falls to `@langchain/anthropic`'s per-model default. Version 1.5.6, the one n8n 2.40
  and 2.41 ship, has no `claude-sonnet-5` entry, so Sonnet 5 gets 4,096; Opus 5 gets 16,384.
  Sonnet 5 thinks by default, and a sub-agent's long report plus its thinking can reach the
  limit. The sign is a model run whose `completionTokens` equals the limit exactly, followed by
  a parent reply that says the sub-agent's answer came back cut off. Set it explicitly, under
  the roughly 21,333 that a non-streaming call allows.
- **Haiku 5.5 with adaptive thinking can spend the whole cap thinking on one large prompt.** A
  daily-summary chainLlm with a ~19K-token prompt used all 20,000 output tokens and returned
  empty text at effort `high`, and again at `medium`, so lowering effort didn't help. Sonnet 5.5
  at `medium` did the same job in 2.7K. Smaller per-call prompts were fine on Haiku `high` (2.8K
  peak). Before moving a large single-shot prompt to Haiku, run it once on the largest real input
  and read `completionTokens`. A run at the cap whose chain output is empty (the parser fails,
  or the chain errors "The AI model returned an empty response") means use Sonnet for that node.
  The model run's own `generations[0][0].text` is no help here: n8n logs it empty on every
  thinking run, successful ones included. (2026-11-12, n8n 2.41.)

A model that can't turn thinking off makes the node throw a clear error naming the setting, so a
wrong choice shows up on the first run. (Node source, n8n 2.40.2, 2026-09-24.)

**Give a Structured Output Parser's autoFix model thinking `disabled`.** With a thinking model
on the autoFix port, the repair call received `[object Object]` instead of the failed output and
could not fix anything (2026-10-26). The main model can keep thinking; only the autoFix sub-node
needs it off.

**The first message the model writes without a tool call ends the agent's turn.** The AI Agent
node returns that text as its output, so a model that pauses to report progress ("let me check
the other system...") has its status line posted as the answer. Anthropic documents this for
Opus 5.5 on long tool-calling turns. Say in the system prompt that a message without a tool call
is the final answer and is written after the tool calls it needs have returned.

**Claude sometimes calls a tool with no arguments at all.** Anthropic doesn't strictly enforce a
tool's input schema, so a small share of `tool_use` blocks arrive as `input: {}`, even for a tool
with required parameters. An n8n issue (#37916) counted 12% on one workload. The tool node's run
then errors with `Received tool input did not match expected schema ✖ Required → at <param>`,
sometimes twice in a row, between normal calls of the same tool. Gemini agents don't do this. On
the v3 agent the error goes back to the model as the tool's result and the model usually retries
correctly, so the real cost is agent iterations: a sub-agent that was already searching hard ran
out of its 10 iterations and gave no answer. n8n exposes neither of Anthropic's own fixes (`strict`
tool definitions, `disable_parallel_tool_use`) on `lmChatAnthropic` or the agent nodes (2.41.x).
What helps is headroom (raise `maxIterations` on the sub-agents that search iteratively) and one
line in the prompt: every call carries its required parameters, and a schema rejection means
resend once with every parameter filled.

**A rejected Gemini embeddings batch becomes empty vectors instead of an error.** LangChain's
`GoogleGenerativeAIEmbeddings` sends its batches with `Promise.allSettled` and fills a rejected
batch with `[]`, so the vector-store insert fails with `vector must have at least 1 dimension`
and the real API error never appears. Any earlier slices are already inserted, after whatever
upstream step cleared the table. It can be intermittent: a site-directory build failed this way
three times in a row and then succeeded unchanged, and the same documents embedded cleanly
through a direct `batchEmbedContents` HTTP call. Don't add node retry to a PGVector insert,
because a retry re-inserts slices that already landed. Re-run the whole build on a schedule
instead, and have readers check a build-log row, not a row count.

## Where this gets checked

`n8n.py update` and `n8n.py set-field` assert the deployed graph against what you sent, which
catches the silent-loss class above at deploy time. `n8n.py diff` compares a local JSON against
the server for the same reason. Neither can catch a *correct-looking* wrong value, which is
why the trigger config is worth reading back by eye after any full replacement.
