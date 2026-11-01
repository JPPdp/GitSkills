# Skill authoring guide

How to write and edit skill content so it works across the hundreds of sessions it will run
in, not just the one that prompted the change. Read this when creating a new skill, adding
more than a line or two to an existing one, or changing a frontmatter description.

Contents:
1. Anatomy and progressive disclosure
2. The description and how triggering works
3. Writing style
4. Where a learning belongs
5. Bundling scripts
6. Creating a new skill
7. Evals

## 1. Anatomy and progressive disclosure

```
skill-name/
├── SKILL.md            (required: YAML frontmatter + instructions)
├── scripts/            executable code for deterministic/repetitive tasks
├── references/         docs loaded into context only when needed
├── assets/             files used in output (templates, samples)
└── evals/evals.json    test prompts (see §7)
```

Skills load in three layers, and the cost of each is different:

1. **Frontmatter** (`name` + `description`) is in every session's context all the time.
   Keep it to a paragraph.
2. **SKILL.md body** loads whenever the skill triggers. Keep it under ~500 lines; it should
   carry the workflow and the decisions, not every detail.
3. **Bundled resources** load only when the body points at them. Unlimited size; scripts
   run without being read at all.

Practical consequences:

- When SKILL.md approaches the limit, add a layer of hierarchy: move detail into a reference
  file and leave a clear pointer that says *when* to read it ("read `references/paging.md`
  before any query that can return more than 1000 rows").
- Reference files over ~300 lines need a table of contents at the top.
- When a skill spans several variants (instances, product lines, API versions), split
  references by variant so a session reads only the one it needs.

## 2. The description and how triggering works

The frontmatter description is the only thing Claude sees when deciding whether to consult a
skill. Everything about *when* to use the skill goes there, not in the body; the body is
never read until after the decision is made.

Claude tends to undertrigger, so make descriptions a little pushy: say what the skill does,
then list the concrete contexts and vocabulary that should pull it in, including cases where
the user doesn't name the tool ("trigger even without 'cnMaestro' when the user asks about AP
busy rate or RSSI per SM"). Also say what it is NOT for when a sibling skill would otherwise
compete for the same query.

Keep it short; the length target and why it matters are in the repo CLAUDE.md ("Descriptions
compete for a shared budget"). Name the system and the main task in the first
clause, keep the vocabulary users type, and leave endpoint lists and file inventories to the
body. Run `python3 scripts/check_skills.py` from the repo root; CLAUDE.md says what it catches
that `claude plugin validate` misses.

Claude only consults skills for tasks it can't trivially handle alone. A one-step "read this
file" won't trigger anything however good the description; multi-step or specialized asks
trigger reliably when the description matches. Write descriptions for the substantive asks.

**Sanity-check a description edit** by drafting a handful of realistic queries and reading
the new description against them: 4–5 that should trigger (varied phrasing, some casual,
some that never name the tool) and 4–5 near-misses that should not (adjacent domain, shared
keywords, a sibling skill's territory). Obvious negatives ("write a fibonacci function")
test nothing; the near-misses are where descriptions fail.

Skills with `disable-model-invocation: true` are only run when a user types the slash
command, so their description is documentation for humans rather than a trigger.

## 3. Writing style

- **Explain the why.** Today's models have good theory of mind. A sentence of reasoning
  ("the API returns an empty 200 rather than an error, so a missing `domain` looks like
  no data") gets followed in situations the rule-writer never anticipated. An ALL-CAPS
  ALWAYS/NEVER only gets followed in the situation it names. Treat capitalized MUSTs and
  rigid checklists as a yellow flag and reframe as reasoning.
- **Imperative voice.** "Page with `?limit=` and `?offset=`", not "the user should be told to
  page".
- **Generalize.** The skill runs in hundreds of sessions; capture the durable rule, not the
  session's specifics. If the same problem keeps recurring after a fix, try a different
  framing or working pattern rather than adding more constraints.
- **Keep it lean.** Remove content that isn't pulling its weight. If a skill makes sessions
  do unproductive work (redundant checks, reading files they don't need), cut the part
  that causes it.
- **Match the existing voice** of the skill you're editing so the change reads as native.

Useful patterns:

```markdown
## Report structure
Use this template:
# [Title]
## Summary
## Findings
```

```markdown
**Example:**
Input: list every SM on AP 10.20.30.40 with SNR below 20
Output: cnm.py main devices --parent 10.20.30.40 --fields name,snr | filter snr<20
```

## 4. Where a learning belongs

Put the fix where a future session will encounter it at the right moment:

| Learning | Location |
|---|---|
| The skill didn't trigger, or triggered for the wrong thing | frontmatter description |
| A workflow step, decision, or gotcha every session needs | SKILL.md body, at the step where it applies |
| Detail only some sessions need (field lists, error tables, per-instance quirks) | a reference file, with a pointer from the body saying when to read it |
| A multi-step procedure the session hand-wrote as a script | `scripts/` (see §5) |
| A mechanical quirk (argument rule, required default, paging) the skill's existing CLI could absorb | the CLI itself, trimming the prose it replaces (see §5) |
| Content the session read or followed without it changing anything | delete it, or narrow the pointer that sent the session there |
| Environment/user-specific facts (expired token, one clone's path) | nowhere; tell the user why |

## 5. Bundling scripts

If the session had Claude write a helper script (a paging loop, a CSV reshaper, a login
sequence) and the next session would plausibly write the same one, bundle it. Write it
once in `scripts/`, keep it stdlib-only Python and cross-platform per repo CLAUDE.md, and
tell SKILL.md to use it. Every future invocation then skips reinventing it.

Don't bundle one-off analysis code or anything that embeds session data.

The same reasoning applies to scripts a skill already ships. When a learning is a fixed rule
the CLI could enforce (a parameter the API silently needs, an argument order that errors,
a page limit), change the CLI: set the default, fail with a clear message, or page
automatically. Then cut the SKILL.md caveat it replaces, or shrink it to one line. Fail
hard only on a quirk confirmed outside the one session (live API, vendor docs); for a
single-session observation, warn instead, so a wrong learning can't block valid calls. A
documented gotcha only helps a session that reads it at the right moment; a fixed CLI
helps every session. `netbox-api`'s `--params` merging is an example: a repeated flag used
to drop earlier filters silently, and the fix went into `nb.py`'s argument parsing.

## 6. Creating a new skill

Capture intent before writing. If the current conversation already contains the workflow
("turn this into a skill"), mine it first for the tools used, the step sequence, the
corrections the user made, and the input/output formats, then confirm with the user.
Otherwise settle these four questions:

1. What should the skill enable Claude to do?
2. When should it trigger, in the user's own phrasing? (This becomes the description.)
3. What does the output look like?
4. Is the output objectively checkable (file transforms, API calls, fixed steps) so evals
   are worth writing, or subjective (tone, design) so they aren't?

Then draft SKILL.md with the anatomy above, write 2–3 realistic eval prompts (§7), and reread
the draft with fresh eyes before opening the MR. Placement (which pack, README table, no
`marketplace.json` change) and cross-platform rules are in repo CLAUDE.md.

## 7. Evals

`evals/evals.json` holds realistic test prompts the skill should handle, in the format the
official skill-creator tooling reads, so anyone can run a full benchmark later without
reshaping the file. When editing a skill's behavior, keep its evals coherent: update a
prompt or assertion the change invalidates, and add one when the change covers a new case.

```json
{
  "skill_name": "example-skill",
  "evals": [
    {
      "id": 0,
      "name": "descriptive-kebab-name",
      "prompt": "What a real user would type, with the detail a real ask carries.",
      "expected_output": "What a good result looks like.",
      "files": [],
      "assertions": [
        "One objectively checkable statement per line"
      ]
    }
  ]
}
```

Assertions must be verifiable from the run's output or side effects, not matters of taste.
Eval content is company-readable like everything else in the repo: synthetic data only, no
PII-shaped literals even as fabricated values.
