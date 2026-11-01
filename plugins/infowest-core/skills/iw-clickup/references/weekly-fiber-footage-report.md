# Weekly Fiber Footage Report — Pull Procedure

**Owner and consumer:** Randon Anderson (Fiber Strategy and Development) requests the report. Confirm the current coordinator if ownership matters for the ask.
**Deliverable:** React JSX artifact with all data baked in — zero API calls inside the dashboard.

Say: "Please build the weekly fiber footage report for [week dates]." Optionally: attach the Friday Slack screenshot for verification.

---

## Timestamp Math

ClickUp comment timestamps are in **milliseconds UTC**, but the week runs in Mountain time, the zone crews log in. Don't compute the bounds by hand — use the bundled script:

```bash
python3 <skill-dir>/scripts/footage_window.py week-of YYYY-MM-DD
```

The script prints a JSON line with `start_ms` and `end_ms` covering Monday 00:00 through Sunday 23:59:59 America/Denver of the week containing that date. Reference values for sanity-checking (MDT, UTC-6):

| Monday | Start (ms) |
|---|---|
| Mar 23, 2026 | 1774245600000 |
| Mar 30, 2026 | 1774850400000 |
| Apr 6, 2026 | 1775455200000 |

---

## Crew IDs — Search ALL of These

Do NOT limit to a single crew member. All of these may post footage comments.

| Crew Member | ClickUp User ID | Notes |
|---|---|---|
| Tyler Buchanan | `66195484` | Primary STG/HUR/WAS conduit & fiber crew lead |
| Joey Santos | `57111467` | RCH/Northern crew lead. Also does STG customer builds |
| Mark Hansen | `32236667` | CDC conduit & fiber puller |
| Ryan Cooke | `57260191` | CDC/HUR fiber puller |
| Kellen Vernon | `60164977` | Conduit drops, planning |
| Gab Tremblay | `32233080` | Conduit drops, crew lead |
| Matt Fort | `32216923` | Splicing (footage may appear) |
| Collin Shumway | `32236655` | Splicing / fiber |
| Drew Hansen | `32216893` | Long Valley fiber |

---

## Step 1 — Discover Active Tasks (All Spaces)

Run `clickup_search` with assignees = ALL crew IDs above. **Do NOT limit to a single space.** Some tasks (e.g., Salarno Hills) live in Historic Reference space, not Infrastructure.

```
clickup_search(
  filters: {
    assignees: ["66195484","57111467","32236667","57260191","60164977","32233080","32216923","32236655","32216893"]
  },
  sort: [{ field: "updated_at", direction: "desc" }],
  count: 20
)
```

Run multiple pages if needed. Also always check:

- **Salarno Hills at Divario:** `866a2m31v` (INFRA-13342) — Historic Reference space, never appears in Infrastructure searches.

---

## Step 2 — Pull Comments From Every Task Found

For every task from Step 1:

```
clickup_get_task_comments(task_id: "[task_id]")
```

Filter each comment's `date` field (ms) to the week window: `window_start <= comment.date <= window_end`.

**Do not skip unfamiliar tasks — check all of them.**

**Batch parallel fetches in groups of ~8.** Higher parallelism has caused MCP server timeouts during real runs. If a single fetch fails, retry it serially.

Skip ClickBot comments (`user.id === -1`) — those are auto-status messages.

---

## Step 3 — Extract Footage and Materials From Comments

The full pattern catalog lives in `footage-extraction-patterns.md`. Read it before parsing — it covers fiber strand counts, drum number formats, conduit drops, couplers, vaults, splice closures, splitters, EMT hardware, and what to skip. The patterns are the same for weekly and ad-hoc pulls, so they're maintained in one place.

A few weekly-specific reminders:

- Track 12ct / 48ct / 96ct / 144ct separately. Randon's dashboard breaks them out.
- Tyler reports drum totals (waste included). Use his stated number.
- Splicing notes without a footage figure are background context, not new pulls — footage was already counted on the day it was installed.

---

## Step 4 — Joey Santos's RCH Drops (Special Case)

Joey's RCH residential/business drops (Elsinore, Monroe, etc.) are logged as **individual customer tickets** under Fiber Install Checks — not a single consolidated build task. They will NOT be found by a normal search.

- **If you have Joey's Friday Slack report:** use his stated totals and tag as `SLACK` source.
- **If no Slack report:** note in the dashboard that RCH individual drop footage may be missing.
- **Do NOT** attempt to search all individual customer tickets — there are hundreds.

---

## Step 5 — Known Recurring Task IDs

Check these first, then still run Step 1 for new tasks.

| Task ID | CID | Type |
|---|---|---|
| `86a8e5mua` | IIW-1780 | HUR fiber/144ct (Quail to Cottam) |
| `86a844up6` | IIW-2004 | WAS fiber/multi-ct (Ongoing Long Valley Construction) |
| `866a2m31v` | INFRA-13342 | SGU fiber/12ct (Salarno Hills at Divario — Historic Reference space) |
| `86aaz03mm` | IIW-1114 | HUR/SGU conduit (Black Ridge Subdivision) |
| `86afx8vvd` | IIW-3321 | WAS conduit (The Paseo — Commercial) |
| `86afwq0tk` | IIW-3316 | WAS conduit (Vineyard at Alaia) |
| `86aa72640` | IIW-1029 | SGU conduit + fiber/96ct (Crimson Ridge Dr Traffic Signal) |
| `86a3k9vtm` | IIW-326 | CDC fiber/12ct (Amber Industrial Park) |
| `86agpcupu` | IIW-3892 | CDC conduit (Cottages CDC 2800 N Lund) |
| `86ab5whuh` | IIW-1958 | CDC fiber/12ct (Maple St Apts) |
| `86afgawce` | IIW-2251 | WAS fiber/12ct+48ct (Washington Wheel Park) |
| `86agdb233` | IIW-3517 | SGU conduit (Desert Zen @ Divario) |
| `86agcft78` | IIW-3501 | SGU conduit (Mountain American CU @ Sunset) |
| `86a3kab5k` | IIW-3520 | HUR conduit (Red Sands Subdivision) |
| `86a3jkq5v` | IIW-323 | WAS conduit (Corral Hollow Subdivision) |
| `86aewjb7a` | IIW-1688 | HUR conduit (Copper Vista Hurricane) |
| `86a5c51jj` | IIW-388 | HUR conduit (Sand Hollow Conduit Crossings) |
| `86a5fw8ae` | IIW-1777 | WAS fiber (Red Cliffs Townhomes) |
| `86a952npw` | IIW-1841 | SGU fiber (Willow Bend Townhomes) |
| `86a7v8np3` | IIW-653 | HUR conduit (The Orchards) |
| `86a5a1ev9` | IIW-382 | SGU conduit (Sage Haven Desert Color) |
| `86a3kak5u` | IIW-327 | HUR conduit (Sedero Subdivision) |
| `86a3jqhg3` | IIW-324 | WAS conduit (IRON TOP @ Long Valley) |
| `86ag7fan6` | IIW-3406 | conduit (1190 North Brooklyn) |

---

## Step 6 — Build the Dashboard Artifact

Build a **React JSX artifact** with all data baked in. **Zero API calls inside the artifact.**

### Data structure

```js
const PROJECTS = [
  {
    id:      "[clickup_task_id]",
    cid:     "IIW-XXXX",
    name:    "Project Name",
    jobCode: "REGION.TYPE",
    region:  "SGU|CDC|WAS|HUR|RCH",
    url:     "https://app.clickup.com/t/[task_id]",
    type:    "fiber" | "conduit" | "note",
    crew:    "Crew Name",
    activity: [
      { date: "Apr 6", note: "Comment detail. Xft/Yct. Drum #XXXX." }  // Mountain date of comment.date
    ],
    conduit:     null | number,
    fiber_12ct:  null | number,
    fiber_48ct:  null | number,
    fiber_96ct:  null | number,
    fiber_144ct: null | number,
    slackOnly:   true | false,
  }
];
```

### Dashboard features

- Summary cards: active projects, total conduit, total fiber (by strand count if mixed)
- Fiber section (green header) + Conduit section (blue header)
- Per-project card: region badge, CID, linked project name, job code, crew, daily activity log
- Editable footage cells (click to enter, Enter to save)
- `window.storage` persistence with key `iw_weekly_[monday]` (e.g., `iw_weekly_apr6`)
- `sendPrompt()` button to pull next week
- `SLACK` badge (blue) on Slack-sourced entries
- `MISSED` badge (amber) if added after initial pull
- Grand total footer row

### Region colors

```js
const RC = {
  SGU: "#c0392b",
  CDC: "#7c3aed",
  RCH: "#1a6fab",
  WAS: "#a0195e",
  HUR: "#6b4423",
  MON: "#1a7a3e"
};
```

---

## Step 7 — Verify Against Slack (If Available)

If a Friday Slack screenshot is provided:

| Check | How |
|---|---|
| Footage totals match | Compare ClickUp-extracted footage vs Slack line items |
| Slack items not in ClickUp | Add with `slackOnly: true` badge |
| ClickUp footage not in Slack | Flag in notes — may be uncounted by crew lead |
| Quail total off by small amount | Tyler counts drum usage including waste; use Tyler's stated total |

---

## Known Gotchas

1. **Salarno Hills** is in Historic Reference space, not Infrastructure. Search keywords: "Salrano" or use task ID `866a2m31v` directly.
2. **Joey's RCH drops** don't aggregate. Never expect a single ClickUp task for "all Monroe drops this week." Use Slack.
3. **Long Valley footage** sometimes appears in ClickUp but is excluded from the Slack weekly roll-up. Flag separately — verify with the crew that it wasn't already counted in a prior week.
4. **Quail to Cottam waste:** Tyler's stated total includes drum usage (waste + installed). Use his total, not net.
5. **Multi-space search is mandatory.** Never scope to Infrastructure only. New projects appear in Signed Projects, City/Government Contracts, and other subcategories.
6. **The Paseo** is in Build Conduit Projects subcategory under Infrastructure — not a separate space, but easy to miss if only checking known task IDs.
7. **Drum drops without footage numbers** (e.g., "dropped off conduit reel, Drum #1YZ000065") = note in activity log, leave footage cell empty for Randon to fill in.

---

## Output Checklist

- [ ] Searched ALL crew IDs, not just Tyler
- [ ] Checked Historic Reference space (Salarno Hills)
- [ ] Pulled comments from EVERY task in search results (not just recognized ones)
- [ ] RCH residential drops sourced from Slack or noted as potentially missing
- [ ] Footage cells use crew's stated totals (not net of waste)
- [ ] Storage key is week-specific: `iw_weekly_[monday]` (e.g., `iw_weekly_apr6`)
- [ ] Dashboard has no API calls — all data baked in
- [ ] `sendPrompt()` button wired to pull next week
