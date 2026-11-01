---
name: iw-skill-improve
description: >-
  Capture learnings from a Claude Code session and turn them into a reviewable change to an
  InfoWest skill pack — fix or extend an existing skill, or create a new one when none covers the
  need. Edits a local clone of the iw-skills repo and pushes a branch to git.infowest.dev for MR
  review; bundles its own skill-authoring guidance, so skill-creator isn't needed. Invoke
  explicitly, typically at the end of a session where an InfoWest skill gave stale, missing, or
  wrong guidance, or where a reusable workflow emerged worth capturing as a skill.
disable-model-invocation: true
---

## What this skill does

Turns "the skill should have known that" moments into merge requests. It gathers learnings
(from the current session, a transcript file, or a description), edits the affected skill in a
local clone of the iw-skills repo, and pushes a branch to git.infowest.dev for normal MR review.
When the learning is "no skill covers this at all", it creates the skill instead (Step 4b).
Merged changes reach every InfoWest user on their next plugin update (Step 6).

`references/skill-authoring.md` carries the how-to-write-a-skill guidance (structure,
descriptions and triggering, writing style, evals). Read it whenever the change is more than a
line or two, touches a description, or creates a skill.

## Step 1 — Gather the learnings

Identify the source, in order of preference:

1. **Current session**: the user just hit the problem here. Mine this conversation for what the
   skill got wrong, what was missing, and what the user had to correct manually.
2. **Transcript file**: a path to a session transcript (`.jsonl` under `~/.claude/projects/...`
   or an exported log), typically from another InfoWest user. Transcripts are large — grep or
   summarize for skill invocations, errors, and user corrections rather than reading wholesale.
3. **Freeform description**: the user simply describes the issue or improvement.

Then distill. Tie each learning to a specific moment in the source: the failed call, the
user's correction, the file Claude hunted for. Once the work is done, the middle-of-session
struggles fade and generic best practice fills the gap; drop any learning you can't point
back to, however sensible it sounds.

For each learning, classify it before touching any file:

- **Skill is wrong** — states something false or stale (an API changed, a field renamed).
  Fix the incorrect content.
- **Skill is silent** — the session needed guidance the skill never had (a workflow, a gotcha,
  an error's meaning). Add it where a future session would look for it.
- **Skill is wasteful** — the skill made the session do work that bought nothing: read a
  reference it didn't need, run a redundant check, follow text that changed no decision.
  Cut or narrow the content that caused it, and expect the diff to come out net-negative; a
  sentence explaining the cut is the same waste in new words. This is the only category
  that shrinks a skill, and every pack shares one listing budget, so take it as seriously
  as the additive ones.
- **User/environment issue** — the skill was right and the session went sideways anyway
  (missing credentials, wrong tool, one-off situation). Do NOT encode these into the skill;
  tell the user why not.
- **No skill exists** — the session worked out a repeatable InfoWest workflow (a platform,
  an API, a procedure) that no pack covers, and it would be a fit for a pack's audience.
  Create it via Step 4b rather than wedging it into an unrelated skill.
- **Skill didn't trigger** — the guidance existed but Claude never consulted it. That is a
  description problem, not a body problem; see §2 of the authoring guide.

For **wrong** and **silent** learnings, also ask whether the fix is mechanical: a fixed
argument rule, a default the API needs, a paging or ordering quirk. If the skill ships a CLI
that could absorb it (a better default, a guard that fails clearly, automatic paging), fix
the CLI rather than adding a sentence. Code that fails or self-corrects works in every
session; a gotcha in prose only works when the session reads and heeds it. A hard failure
blocks every future call, though, so make one only for a quirk confirmed beyond this one
session (live API, vendor docs, a second report); until then a warning is enough.

Generalize: the skill will run in hundreds of future sessions. Capture the durable rule, not
the one session's specifics. "The `/api/v2/sites` endpoint requires `?brief=true` above 1000
results" belongs in the skill; "a user's query on Aug 26 timed out" does not.

**Sanitize.** Session learnings often carry customer PII, CPNI, credentials, or real device
data. Skill content is readable by every InfoWest employee: rewrite examples with synthetic
placeholders (555 numbers, fake account IDs/addresses) and never copy real secret values —
reference env var names only.

**Confirm before editing.** Show the user the distilled list: each learning, its category,
the moment it came from, and where the fix would land (file, or CLI). Let them drop or
reword items before you branch. MR review would catch an unwanted learning too, but only
after a branch, a push, and the maintainer's time. When the user dictated the learning themselves, a
one-line restatement of the plan is enough.

## Step 2 — Locate the repo

Work in a real clone with push access (never in the plugin/marketplace cache under
`~/.claude/plugins/` — that copy is managed by the marketplace updater):

1. If `IW_SKILLS_REPO` is set, use that path.
2. Otherwise use `~/.cache/infowest/iw-skills`, cloning it if absent:
   `git clone git@git.infowest.dev:infowest/iw-skills.git ~/.cache/infowest/iw-skills`
3. Detect the remote that points at `git.infowest.dev` (maintainer clones often name it
   `gitlab`, fresh clones `origin`) and use it for all fetch/push below.

Sync before branching: `git fetch <remote> && git checkout main && git merge --ff-only <remote>/main`.
If the working tree is dirty or main won't fast-forward, stop and ask the user — don't stash
or reset someone's clone on your own.

## Step 3 — Read before editing

- Read the repo's `CLAUDE.md`. It is the authority on conventions (validation commands, env
  loader rules, cross-platform requirements, claude.ai zip drift, parked skills). Follow it;
  this skill deliberately does not duplicate it.
- Read the full `SKILL.md` (and any touched reference files) of the target skill. Understand
  its existing structure and voice so the change reads as native, not bolted on.
- If the learning spans multiple skills, prefer one branch per skill unless the changes are
  a single coherent story.

## Step 4 — Branch, edit, verify

1. Branch: `git checkout -b skill-improve/<skill-name>-<short-slug>` (e.g.
   `skill-improve/netbox-api-pagination-limits`).
2. Edit surgically. Put the fix where a future Claude will encounter it at the right moment
   (the table in §4 of the authoring guide): frontmatter description only if triggering was
   the problem; SKILL.md body for workflow guidance; reference files for detail; the bundled
   CLI for mechanical quirks, trimming any prose the fix makes redundant. A wasteful learning
   is a deletion or a narrower pointer, not a new caveat. Explain the
   why rather than adding capitalized MUSTs, and match the skill's existing voice. Don't
   reformat or "improve" adjacent content — reviewers should see only the learning.
   - If the session had Claude hand-write a helper script that the next session would
     plausibly write again, bundle it under the skill's `scripts/` (authoring guide §5).
   - If you change a description, sanity-check it against a few should-trigger and
     near-miss should-not-trigger queries before committing (authoring guide §2).
3. Verify with the commands in repo CLAUDE.md's "Commands" section. If the skill has an
   `evals/` directory, keep its eval JSON coherent with the behavior change.

## Step 4b — Creating a new skill

Use this instead of Step 4 when Step 1 classified the learning as **no skill exists**. Read
`references/skill-authoring.md` in full first.

1. Confirm the need with the user before scaffolding: what the skill enables, when it should
   trigger in their words, what the output looks like, and whether the output is checkable
   enough to deserve evals (authoring guide §6). Mine the current conversation for the answers
   before asking.
2. Pick the pack by audience per repo CLAUDE.md, add the skill to the README pack table, and
   leave `marketplace.json` alone unless the user wants a new pack (rare; ask).
3. Branch: `git checkout -b skill-improve/new-<skill-name>`.
4. Scaffold `plugins/<pack>/skills/<skill-name>/` with `SKILL.md` (name matching the
   directory, a pushy description carrying all the "when to use" context, a lean body that
   explains the why), plus `references/`, `scripts/`, and `evals/evals.json` with 2–3
   realistic prompts only where they earn their place. Any CLI follows the repo's env-loader
   and cross-platform rules from CLAUDE.md; copy `_load_infowest_env()` byte-for-byte from an
   existing `*-api` script.
5. Reread the draft with fresh eyes, then verify as in Step 4 and continue at Step 5.

## Step 5 — Commit, push, open the MR

1. Commit with a message that gives the reviewer provenance and rationale, sanitized:

   ```
   netbox-api: document 1000-result pagination limit

   From a NOC session on 2026-08-26: bulk device export silently
   truncated because the skill never mentioned ?brief=true paging.
   Adds the limit and the paging pattern to the query reference.
   ```

2. Push the branch with GitLab push options so the MR is opened and assigned to the
   maintainer in the same step (works without `glab`, so no branch is ever left without an MR):

   ```bash
   git push -u <remote> <branch> \
     -o merge_request.create -o merge_request.target=main \
     -o merge_request.assign=cody -o merge_request.remove_source_branch \
     -o merge_request.title="<commit subject>"
   ```

   GitLab prints the MR URL in the push output.
3. Fill in the description:
   - If `glab` is installed and authenticated: `glab mr update <branch> --description ...`
     (prefix with `GITLAB_HOST=git.infowest.dev`).
   - Otherwise, surface the MR URL and hand the user a ready-to-paste MR description.
4. Write the MR description in the maintainer's five bold-label sections, in this order, so
   every MR reads the same way in review. Keep it short; the diff carries the detail.

   ```markdown
   **Skill:** `netbox-api` (infowest-ops; Claude Code only)

   **What the session revealed:** the concrete problem, with dates, IDs and numbers
   (e.g. a 2026-08-26 bulk export stopped at 1,000 of 4,212 devices).

   **What changed:** short, per file. End with "No other content touched." when true.

   **Verified:** exactly what was run and its result: live checks, `py_compile`,
   `check_skills.py` exit code, `claude plugin validate .`. Say "Evals not changed (why)"
   when they weren't.

   **After merge:** claude.ai re-zip/re-upload if the skill is mirrored there, plugin
   update commands, and any other follow-up (n8n, a second MR).
   ```

## Step 6 — Close the loop

- Remind the user that the change lands for everyone only after MR merge. Org accounts
  pick it up through the managed marketplace auto-update; elsewhere it takes
  `claude plugin marketplace update infowest` then `claude plugin update <pack>@infowest`
  (see the README's Update section).
- If the touched skill is on the claude.ai roster in CLAUDE.md's "claude.ai copies drift"
  bullet, note in the MR description that the `.skill` zip needs a manual re-upload after merge.
- For a new skill, tell the user which pack to install (or update) to get it, and that its
  description will only prove itself in real sessions: ask them to run this skill again if it
  fails to trigger when it should.
