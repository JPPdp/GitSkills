---
name: review-mr
description: Review one iw-skills merge request end to end — pick the next open MR (or the one named), check it out in a scratch worktree, run the CI checks, review it against the MR's own claims and this repo's rules, then stop with a verdict. On approval, fix every finding on the contributor's branch, merge through the API, and update the installed packs. Use when the user says "review any MRs", "any MRs to review?", "review !N", or asks to look at a skill-improve contribution.
---

# Review one iw-skills MR

One MR per run. The review is read-only until the user approves; after that, fixes go on the contributor's branch and the merge reaches every installed user through autoUpdate, so the gates below are not optional.

Read `references/checklist.md` before Step 3 and `references/mechanics.md` for every command. The repo's CLAUDE.md is the source of the rules; the checklist only organizes them.

## Arguments

- none: pick the next open MR.
- `N`: review MR `!N`.
- `N --head <sha> --base <sha>`: historical, review-only run against those commits, used to re-test the skill after checklist edits. Stop at Step 4 and never push. Don't read history after `<head>` (later commits are the answer key) and don't look up the MR's later state. Differences from a normal run:
  - Step 0: skip listing and housekeeping.
  - Step 1: use `<base>` wherever the commands say `gitlab/main`. From the MR JSON, use only title, author and description; the description may have been rewritten later, so say so. Get the head's pipeline with the pipelines-by-SHA call in mechanics.md.
  - Step 2: do the correctness pass inline instead of `/code-review`, which runs as a separate agent that can't be held to the `<head>` bound.

If the user says "fix and merge" but this session has no Step 4 report, start at Step 0.

## Step 0: pick one MR

1. `git fetch gitlab --prune`, every time, including when given `N`.
2. Without `N`, list open MRs and orphan branches (`skill-improve/*`, `draft/*`, or any branch with no open or closed MR). Choose the oldest open MR, unless stacking or a README pack-table conflict means another one must merge first.
3. **Start reviewing it right away.** Mention the other open MRs in one line. Don't stop after listing them.
4. Orphan branches, MRs from skill-improve eval runs (close, never merge), and MRs superseded by another one are *housekeeping candidates*. List them in the Step 4 report; nothing gets opened, closed or commented on before approval.

## Step 1: gather

- Pull the MR JSON from the API (not `glab mr view`, which truncates long descriptions). Use the description, full head `sha`, `source_project_id`, `target_branch`, `draft`, `detailed_merge_status`, `has_conflicts`, `head_pipeline` and author.
- The source project must be this project and the target must be `main`. Stop and ask otherwise.
- Read the MR notes.
- `git log` / `git diff gitlab/main...<sha>`. Always the fetched target, never local `main`.
- Record the head SHA as the **reviewed SHA**. It stays fixed for the rest of the run.

## Step 2: check out and run the checks

- Detached worktree in the session scratchpad, pinned to the reviewed SHA. Never the primary checkout. Run every check with the worktree as the working directory.
- Run the CI set: `claude plugin validate .` (the "no version" warnings are expected), `python3 scripts/check_skills.py`, py_compile over all tracked `.py`, and a JSON parse of every `evals.json` the MR touches.
- For script changes:
  - Read the code before running any of it.
  - Exercise the new paths offline with stubs or fake clients (template in mechanics.md). Reproduce a suspected crash or bypass before reporting it.
  - Run `/code-review` on the changed scripts with the invocation in mechanics.md. It runs as a separate agent in the background: wait for its result before Step 4, and verify each of its findings yourself. If it is unavailable, do the correctness pass inline.
  - Live probes: read-only, only where credentials exist, through a scratch `probe.py` that calls the script's own `_load_infowest_env()` and prints shapes or counts, never values. A Bash command that names the .env path is blocked by the secret guard.
  - Never run `--live`, `--yes` or any write command without asking.

## Step 3: review on two axes

- **Spec.** Does the branch do what the MR title, description and any skill-improve learning say? Is the description still accurate, including later commits? Is the framing neutral, with no named person as the owner of a credential or decision?
- **Standards.** Walk `references/checklist.md`. Sort findings into three tiers:
  - **Must fix**: a repo rule broken, the MR not doing what it claims, or a write that gets past a read-only guard.
  - **Should fix**: a heuristic finding you reproduced as a real bug (a crash, a wrong answer, a guard gap with no reachable write yet).
  - **Nits**: everything else, i.e. judgment calls.
- Before reporting any issue, verify it: re-read the source, grep, or probe. Past reviews retracted "doc bugs" that a second look would have cleared.
- No licensing, terms or legal concerns without evidence you have actually read.

## Step 4: report and STOP

Use this shape, every time:

```
## !N <title> (<author>, <skill>)
**What it does**: 2–3 lines.
**What I checked**: checks run and their results; what was verified live vs. taken on the contributor's word.
**Must fix**: numbered, each with file:line and the fix.
**Should fix**: numbered, each with file:line, how you reproduced it, and the fix.
**Nits**: numbered, one line each.
**Not tested**: what couldn't be verified, and why.
**Housekeeping candidates**: orphans / eval / superseded MRs, "none", or "not scanned (MR given)".
**claude.ai re-upload**: yes (<skill>) / no.
**Verdict**: one line.
```

End with exactly one question, defaulting to **"Fix everything above and merge?"**. Push, comment, close and merge all wait for the user's answer. A bare "yes" or "fix and merge" covers this MR only. Housekeeping runs only for items the user names.

## Step 5: on approval

1. Fix **every** finding, nits included, unless the user narrows the scope.
2. Re-run the Step 2 checks in the worktree.
3. Check that `git ls-remote gitlab refs/heads/<branch>` still equals the reviewed SHA. If the branch moved, stop and review the new commits (back to Step 3).
4. Commit `<skill>: review fixes for !N (<short list of fixes>)` and push fast-forward only. Never rewrite the contributor's commits.
   - Conflict with main: merge `gitlab/main` into the branch in the worktree, resolve, re-run the checks, push.
   - Rebase or force-push only with explicit approval for this MR, using `--force-with-lease` pinned to the reviewed SHA.
   - No fixes were needed: skip commit and push. The merge SHA is the reviewed SHA.
5. If the MR is a draft, mark it ready. If the fixes changed the scope, rewrite the MR description through the API.
6. Poll until the MR `sha` and `head_pipeline.sha` both equal the SHA you pushed (or the reviewed SHA), the pipeline is `success`, and `detailed_merge_status` is `mergeable`.
   - Stop and report if `sha` settles on anything else. Never retry onto a commit you didn't review.
   - Stop and report on pipeline `failed`/`canceled`, `conflict`/`need_rebase`, or about 15 minutes without reaching mergeable.
7. Merge through the API with that full 40-char SHA and `should_remove_source_branch=true`. Report "merged" only after the API response says `state: merged`.
8. Approved housekeeping only: close with a one-line note and delete the branch; open MRs for orphan branches through the API.

## Step 6: after the merge (always, unless told to skip plugins)

1. `claude plugin marketplace update infowest`, then `claude plugin update <pack>@infowest` for each installed `infowest-*` pack. Confirm each pack's `gitCommitSha` is the merge commit; retry a spurious "already latest" once, then report any pack that still lags. Other config dirs only need the same if their `installed_plugins.json` points at a different cache or an older SHA (mechanics.md).
2. Tell the user to run `/reload-plugins`.
3. claude.ai: read the roster from the synced dirs (mechanics.md). `*-api` and DB skills are never mirrored. If the merged skill is on the roster, diff the synced copy against the repo (it may hold claude.ai-only assets), then build the `.skill` zip from the merged tree, never the primary checkout, and give its absolute path.
4. Clean up: remove this run's worktree. Fast-forward the primary checkout only if it is on `main` with no tracked changes; untracked files like `plans/` don't count and are never touched.
5. Follow-ups that belong elsewhere become a todo in that repo, or a draft message to the contributor. Write any draft assuming the contributor doesn't use git: they run their skill and then `/infowest-core:iw-skill-improve`.

## Close-out

Finish with a few lines: merged SHA, packs updated, the zip path if one was built, what wasn't tested, and anything left for the user.
