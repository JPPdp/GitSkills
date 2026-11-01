# Ad-Hoc Footage Pull (Daily / Custom Range)

**Trigger phrases:** "pull footage from <date> to <date>", "what did the crew log yesterday", "fiber and conduit footage for the last N days", "daily footage report", "footage and materials since <date>".

**Different from the weekly procedure:** the weekly pull (`weekly-fiber-footage-report.md`) produces a React dashboard for Randon's Friday review. An ad-hoc pull is a quick lookup — a markdown table answering "what happened on these specific days, who reported it, and what materials did they use?" No dashboard, no `window.storage`, no `sendPrompt()`.

---

## Inputs

The user will give you a date range. It might be one day, two days, or a custom range. Sometimes phrased as "yesterday and today" or "since Monday." Don't ask follow-up questions if the range is clear — just compute the bounds.

If a range isn't stated, default to **yesterday + today, Mountain time** (covers a 2-day window catching the most recent work).

---

## Step 1 — Compute the ms window (Mountain-time days)

Comment timestamps are UTC epoch milliseconds, but crews log in Mountain time, so the script's days run midnight to midnight America/Denver. A UTC day would push anything posted after 6 pm MDT (5 pm MST) into the next day. Don't do this math by hand. Use the bundled script:

```bash
python3 <skill-dir>/scripts/footage_window.py YYYY-MM-DD YYYY-MM-DD
# or
python3 <skill-dir>/scripts/footage_window.py yesterday today
# or
python3 <skill-dir>/scripts/footage_window.py week-of YYYY-MM-DD
```

It prints a single JSON line:
```json
{"start_ms": 1779084000000, "end_ms": 1779256799999, "start_iso": "...", "end_iso": "...", "days": 2, "tz": "America/Denver"}
```

Use `start_ms` and `end_ms` as the comment-date filter: keep comments where `start_ms <= comment.date <= end_ms`. If `tz` reads `UTC`, the machine has no tz database (Windows without the `tzdata` package): say the window is in UTC days, or install `tzdata` and rerun.

---

## Step 2 — Find candidate tasks

For short windows (1-3 days), most posters are field techs working a handful of active tasks. Two strategies that work in practice:

### Strategy B (primary for short windows): Spot-check known recurring task IDs

The weekly procedure has a known-recurring-task table. **For ad-hoc pulls covering a day or two, start here, not with the assignee search.** Tyler Buchanan and Mark Hansen post to those active long-running builds almost daily, and — important — posting a comment doesn't always bump the parent task's `dateUpdated`. Real runs have caught comments inside the window that an assignee-sorted-by-updated_at search missed entirely. Check the top 15-20 recurring tasks from the weekly reference.

### Strategy A (supplemental): Search by recent crew activity

After Strategy B, also run an assignee search to catch any *new* tasks that aren't in the recurring list yet. Page through results until the `dateUpdated` field on the last task drops below `start_ms` — then stop. This won't surface comments that didn't bump the parent task, but it will surface brand-new builds that the recurring list doesn't know about yet.

```
clickup_search(
  filters: {
    assignees: ["66195484","57111467","32236667","57260191","60164977","32233080","32216923","32236655","32216893"],
    asset_types: ["task"]
  },
  sort: [{ field: "updated_at", direction: "desc" }],
  count: 40
)
```

**Both strategies should be used together.** Strategy B is the workhorse for short windows; Strategy A is the safety net for new work. For windows of a week or more, run them in either order.

---

## Step 3 — Pull comments and filter

For each candidate task, call `clickup_get_task_comments` and filter `comment.date` into the window. Two practical notes:

- **Batch parallel calls in groups of ~8 at a time.** Higher parallelism has caused MCP server timeouts on at least one connector instance during real runs. If a single fetch fails, retry it serially.
- **Skip ClickBot comments** (`user.id === -1`) — those are auto-status messages.

Pull the *raw* comment text along with `user.username` and `date`. You'll parse footage and materials from the text in the next step.

---

## Step 4 — Extract footage and materials

Use the patterns in `footage-extraction-patterns.md`. For each in-window comment, build a record like this, with `date` the Mountain-time date of `comment.date` (`footage_window.py --from-ms <ms>` converts it):

```yaml
date: "2026-05-18"
submitter: "Tyler Buchanan"
task_cid: "IIW-2004"            # custom_id field, ClickUp "IT number"
task_name: "Ongoing Long Valley Construction"
task_url: "https://app.clickup.com/t/86a844up6"
region: "WAS"
fiber_12ct: 680
fiber_48ct: null
fiber_96ct: null
fiber_144ct: null
conduit_ft: null
drums: ["25167608"]
materials: ["1x 12x12 wall mount box"]
notes: "LV139-LV144; LV296-LV294"
```

The `task_cid` is what the user calls the **"IT number"** — pull it from the `custom_id` field on the task object. Most fiber jobs are prefixed `IIW-`.

---

## Step 5 — Output format

Default output is a single markdown table. Don't build a dashboard unless the user explicitly asks for one.

### Recommended table

```markdown
| Date | Submitter | IT # | Task | Region | Fiber (ct) | Conduit | Drums | Materials |
|---|---|---|---|---|---|---|---|---|
| 5/18 | Tyler Buchanan | IIW-2004 | Long Valley Construction | WAS | 680 ft / 12ct | — | 25167608 | 12x12 wall mount box |
| 5/18 | Tyler Buchanan | IIW-1777 | Red Cliffs Townhomes | WAS | 460 ft / 12ct | — | 25167608 | — |
```

Then a brief totals line:
```
Totals: 1,140 ft of 12ct fiber, 0 ft conduit, drum #25167608 (continuous run).
Submitter: Tyler Buchanan (only crew member in window).
```

### When to add a notes block

If the window is short and only one or two people posted, add a one-paragraph "what's going on" summary at the end. Helps Randon connect the dots when he's checking in mid-week.

### When to escalate to a dashboard

Only build the JSX dashboard if:
- The user explicitly asks for "a dashboard" or "a page I can re-open"
- The range is a full week or longer
- There are 10+ entries and a table gets unwieldy

Default to markdown.

---

## Step 6 — Gotchas (learned the hard way)

1. **Drum prefixes vary** between fiber lots. `25167xxx`, `22030xxx`, `22040xxx`, `23xxxxxx`, `24xxxxxx` are all fiber. Only `1YZxxxxxx` is conduit. Don't categorize by guessing.

2. **Some recently-updated tasks have no in-window comments.** A `dateUpdated` newer than `start_ms` means *something* changed on the task — could be a status change, a custom field, an attachment. Always pull comments and filter.

3. **Joey Santos's individual customer drops never aggregate.** RCH residential drops are individual customer tickets in Fiber Install Checks (~hundreds). Don't try to enumerate them. If a user is asking specifically about RCH drops, note that the source is Joey's Slack summary, not ClickUp comments.

4. **The "today" portion of a same-day pull is often empty.** Field techs log at end of shift. Don't be alarmed if today's row is blank at 11 AM — check again after 5 PM.

5. **Tyler's drum totals include waste.** If a comment says "1,720 ft / 12ct with 280ft of waste," use 1,720. The waste figure is informational.

6. **"IT number" = `custom_id` (e.g., `IIW-2004`).** Some users say "ticket number" or "task ID" interchangeably. Pull the `custom_id` field, not the raw `id`. If a task has no `custom_id` (older tasks), use the bare task ID.

---

## Output Checklist

- [ ] Used `footage_window.py` to compute bounds (no manual ms math)
- [ ] Searched both by crew assignees AND spot-checked top recurring task IDs
- [ ] Filtered comments by `comment.date` within window
- [ ] Skipped ClickBot comments
- [ ] Extracted submitter from `user.username`
- [ ] Pulled `custom_id` for each task (the IT number)
