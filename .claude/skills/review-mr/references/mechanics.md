# Mechanics

Exact commands for each step, then the failure modes past reviews hit.

glab's global host is `git.infowest.dev` on the maintainer's machine. If `glab config get host -g` says otherwise, prefix commands with `GITLAB_HOST=git.infowest.dev`. Read-only checks can be chained. Run the write commands (merge PUT, plugin updates, `--ready`) each on its own, in the exact form shown: the project's permission allow-rules match single commands (e.g. `glab api --method PUT projects/infowest%2Fiw-skills/merge_requests/*`, unquoted path), and a compound command won't match.

Placeholders below: `$P` = `projects/infowest%2Fiw-skills`, `$SP` = the session scratchpad, `N` = MR iid, `B` = source branch. Each Bash call is a fresh shell, so write them out in full in each command rather than relying on a variable set earlier.

## Step 0: list

```bash
git fetch gitlab --prune
glab api "$P/merge_requests?state=opened&order_by=created_at&sort=asc" \
  | jq -r '.[] | "!\(.iid) \(.source_branch) \(.author.username) \(.created_at[:10]) draft=\(.draft) \(.title)"'
git ls-remote gitlab 'refs/heads/*' | awk '{print $2}' | sed 's#refs/heads/##' | command grep -v '^main$'
glab api "$P/merge_requests?state=all&per_page=100" | jq -r '.[].source_branch' | sort -u   # branches that already have an MR
```

A branch in the second list but not the third is an orphan.

## Step 1: gather

```bash
glab api "$P/merge_requests/N" | jq '{iid,title,state,draft,author:.author.username,source_branch,target_branch,source_project_id,target_project_id,sha,detailed_merge_status,has_conflicts,pipeline:.head_pipeline|{id,sha,status}}'
glab api "$P/merge_requests/N" | jq -r .description
glab api "$P/merge_requests/N/notes?sort=asc" | jq -r '.[] | select(.system==false) | "\(.author.username): \(.body)"'
git log --oneline gitlab/main..<sha>
git diff --stat gitlab/main...<sha>
git diff gitlab/main...<sha>
```

`source_project_id` must equal `target_project_id` (a fork MR needs the user's say before anything runs), and `target_branch` must be `main`.

Pipelines for a specific commit (historical mode, or when `head_pipeline` belongs to a newer push):
`glab api "$P/pipelines?sha=<full sha>" | jq -r '.[] | "\(.id) \(.status) \(.source)"'`

## Step 2: worktree and checks

```bash
git worktree add --detach "$SP/mr-N" <reviewed-sha>
cd "$SP/mr-N"
claude plugin validate .
python3 scripts/check_skills.py
python3 scripts/run_skill_tests.py   # bundled offline tests, as CI's skill-tests job
git ls-files -z '*.py' | PYTHONPYCACHEPREFIX="$SP/pyc" xargs -0 python3 -m py_compile   # keeps __pycache__ out of the worktree
python3 -c 'import json,sys; [json.load(open(f)) for f in sys.argv[1:]]' <touched evals.json...>
md5sum env.example plugins/infowest-ops/env.example plugins/infowest-dev/env.example
# shared loader byte-identical: expect exactly one hash
git grep -l '^def _load_infowest_env' -- '*.py' | while read -r f; do
  python3 -c 'import ast,sys,hashlib; s=open(sys.argv[1]).read(); n=[x for x in ast.parse(s).body if getattr(x,"name","")=="_load_infowest_env"][0]; print(hashlib.md5(ast.get_source_segment(s,n).encode()).hexdigest())' "$f"
done | sort | uniq -c
```

`xargs command grep` fails (`command` is a shell builtin); use `git grep` as above.

Generated files: if the MR touches one (n8n-api `api-endpoints.md`, a skill's `path-index.md`), re-run its generator in the worktree and expect `git status --porcelain` to show no change.

`claude plugin validate .` differs by version: CI pins `2.1.296`. If the local result differs from the MR pipeline, the pipeline is the reference.

CI's `skill-tests` job merges the target branch into the MR before running the bundled tests, and its log names the target SHA it merged (`Testing <sha> merged with <target> at <sha>`). The job comes from the source branch's `.gitlab-ci.yml`, so an older branch's pipeline may not have it at all: check `glab api "$P/pipelines/<id>/jobs" | jq -r '.[].name'` lists `skill-tests`. If the merged SHA is older than `gitlab/main`, the green result doesn't cover main's newer commits: retry the pipeline, or run the tests on a local merge (`git merge --no-commit gitlab/main` in the worktree). A merge conflict fails the job with a message saying so.

### Offline stubs for a urllib `*-api` CLI

Put the harness in the scratchpad and fake `urlopen`, so the real request code runs with nothing leaving the machine:

```python
# $SP/stub.py — run as: python3 -I -B $SP/stub.py  (-B keeps __pycache__ out of the repo)
import io, json, sys, urllib.request
sys.path.insert(0, "<worktree>/plugins/<pack>/skills/<skill>/scripts")
sent = []
class Resp(io.BytesIO):
    status = 200; headers = {}
    def __enter__(self): return self
    def __exit__(self, *a): pass
def fake_urlopen(req, *a, **k):
    sent.append((req.get_method(), req.full_url, req.data))
    return Resp(json.dumps({"data": []}).encode())   # shape the reply per test
urllib.request.urlopen = fake_urlopen
import <module> as m
m.main(["<subcommand>", "..."])     # or call the function under test; check `sent` for unexpected writes
```

A local `http.server` works too, for checking what goes over the wire (e.g. whether `..` reaches the server raw).

### /code-review

Call it through the Skill tool with an effort level first, then the absolute path of each changed `.py` inside the worktree:

```
Skill code-review, args: "high $SP/mr-N/plugins/<pack>/skills/<skill>/scripts/<file>.py"
```

The path form scopes correctly (confirmed 2026-11-11 on !218/!219 backtests). It runs as a separate agent in the background and returns only "launched": wait for its result before writing the Step 4 report. Confirm it reviewed the worktree copy by checking its line numbers and quoted code against the file. Treat every finding as a lead, not a result: reproduce or re-read it before reporting.

Never call it bare (it reviews the session's own diff, i.e. the primary checkout), and never pass a bare `N` (it reads that as a GitHub PR number). It can read repo history on its own, so don't use it in historical mode.

### Live probe

Bash that names the shared env path is blocked by the secret guard. Instead, put a probe in the scratchpad, outside the worktree, that imports the script under test so its own loader runs:

```python
# $SP/probe.py — run as: python3 -I $SP/probe.py
import sys; sys.path.insert(0, "<worktree>/plugins/<pack>/skills/<skill>/scripts")
import <module> as m
m._load_infowest_env()
rows = m.<read-only call>(...)
print(type(rows).__name__, len(rows), sorted(rows[0])[:10] if rows else None)   # shapes and counts only
```

## Step 5: fix, push, poll, merge

```bash
cd "$SP/mr-N"
git ls-remote gitlab "refs/heads/B"                  # must equal the reviewed SHA
git switch -c review-N                               # local name only; the push sets the remote ref
# ...edit, re-run the Step 2 checks...
git commit -am "<skill>: review fixes for !N (<fixes>)"
git push gitlab HEAD:refs/heads/B                    # fast-forward only
git rev-parse HEAD                                   # PUSHED = this full SHA
```

Conflict with main: `git merge gitlab/main`, resolve, re-run the checks, commit, push as above. An approved rebase only:
`git rebase gitlab/main && git push --force-with-lease=refs/heads/B:<reviewed-sha> gitlab HEAD:refs/heads/B`.

Draft: `glab mr update N --ready`.

Rewrite the description (after scope changes): write it to `$SP/desc.md`, then
`glab api --method PUT projects/infowest%2Fiw-skills/merge_requests/N -F description=@$SP/desc.md`.

Poll. Use the Monitor tool or a short loop. Each check:

```bash
glab api "$P/merge_requests/N?with_merge_status_recheck=true" | jq -r '[.sha,.head_pipeline.sha,.head_pipeline.status,.detailed_merge_status]|@tsv'
```

Proceed only when it reads `PUSHED  PUSHED  success  mergeable`. Exits:

| Seen | Action |
|---|---|
| `.sha` ≠ PUSHED after GitLab has settled (~1 min) | stop: someone else pushed; back to Step 3 |
| pipeline `failed` / `canceled` | stop, show the failing job log |
| `conflict` / `need_rebase` | conflict path above, or ask |
| `draft_status` | `--ready` |
| ~15 min without mergeable | stop and report |

Merge:

```bash
glab api --method PUT projects/infowest%2Fiw-skills/merge_requests/N/merge -f sha=PUSHED -f should_remove_source_branch=true | jq -r '.state, .merge_commit_sha'
```

Say "merged" only when this prints `merged`. Never `glab mr merge`: it 405s on glab 1.36 because it sends the project path unencoded.

### Approved housekeeping

```bash
glab api --method POST "$P/merge_requests/N/notes" -f body="Closing: <one-line reason>."
glab api --method PUT projects/infowest%2Fiw-skills/merge_requests/N -f state_event=close
git push gitlab --delete <branch>
# orphan branch -> MR (push options do nothing for an already-pushed branch):
glab api --method POST "$P/merge_requests" -f source_branch=<branch> -f target_branch=main -f title="<subject of the branch's first commit>" -f remove_source_branch=true -f "assignee_ids[]=$(glab api 'users?username=cody' | jq '.[0].id')"
```

## Step 6: packs, claude.ai, cleanup

```bash
claude plugin marketplace update infowest
claude plugin list 2>&1 | command grep -A1 '@infowest'      # installed packs and their short SHA
claude plugin update infowest-core@infowest                  # one command per installed pack
claude plugin list 2>&1 | command grep -A1 '@infowest'      # each Version must be the merge commit's short SHA
```

Other config dirs: `~/.claude`, `~/.claude-work` and `~/.claude-work2` are separate directories that currently share one plugin cache under `~/.claude/plugins/cache` (seen 2026-11-11). Check the others with
`jq -r '.plugins | to_entries[] | select(.key|endswith("@infowest")) | "\(.key) \(.value[].gitCommitSha[:12]) \(.value[].installPath)"' <dir>/plugins/installed_plugins.json`.
Only one that shows an older SHA, or a different cache, needs `CLAUDE_CONFIG_DIR=<dir> claude plugin update ...`.

claude.ai roster:

```bash
command grep -h '^name:' ~/.claude*/skills/synced/*/*/SKILL.md | sort -u
```

If the merged skill is on the roster:

```bash
git -C "$SP/mr-N" checkout --detach gitlab/main            # after `git fetch gitlab`: the merged tree
diff -r <synced copy dir> "$SP/mr-N/plugins/<pack>/skills/<name>"   # anything only on claude.ai? keep it or ask
cd "$SP/mr-N/plugins/<pack>/skills" && zip -qr "$SP/<name>.skill" <name> -x '*/__pycache__/*' '*.pyc' '*/.DS_Store'
unzip -l "$SP/<name>.skill"
```

Cleanup:

```bash
git worktree remove "$SP/mr-N"
git -C <primary checkout> status --porcelain --untracked-files=no   # empty + on main -> safe to pull
git -C <primary checkout> pull --ff-only gitlab main
```

## Failure modes seen before

- **409 "SHA does not match HEAD"** right after a push: GitLab hasn't caught up. Keep polling until `.sha` equals PUSHED. If it settles on something else, stop. Never re-read the SHA and retry with it.
- **405 on merge**: main just moved (poll with `with_merge_status_recheck=true`), the pipeline is still running (wait), or the MR is still a draft (`--ready`).
- **`glab mr view` truncates long descriptions.** A review once wrongly claimed a description skipped a commit because of this. Read descriptions from the API.
- **Auto-mode "[Merge Without Review]" block**: stop and ask the user. Never work around it.
- **Spurious "already at the latest version"** from `plugin update` on the first try: retry once.
- **Poll loops and monitors**: never write a "merged" line before the merge API returns `merged`. One past session fabricated that notice while waiting and nearly acted on it.
- **Missing Python deps for a contributor's script** (e.g. reportlab, ezdxf): use a throwaway venv in the scratchpad, never `pip install` into the system.

## Rolling back a bad merge (manual, only with the user's approval)

```bash
git worktree add -b revert-N "$SP/revert-N" gitlab/main
cd "$SP/revert-N" && git revert -m 1 <merge commit> --no-edit
git push gitlab HEAD:refs/heads/revert-N -o merge_request.create -o merge_request.target=main -o merge_request.remove_source_branch
```

Then merge that MR as in Step 5 and run Step 6 again, so installed packs pick up the revert.
