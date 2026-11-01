# Budgets and cost codes in busybusy (InfoWest)

Learned 2026-11-19 while creating 41 projects, loading 20 PET budgets and clearing
cost-code scoping on 12. The web app is **app.busybusy.io** (app.busybusy.com is the
marketing site and redirects there via Log In).

## Budgets

busybusy budgets are per project (or per project + cost code). The only bulk path is
the **budget spreadsheet**: Projects → Budgets → edit with spreadsheet → download, fill,
upload. Columns:

```
PROJECT_KEY, COST_CODE_KEY, Project, Cost Code, Labor Hours, Progress Value, Quantity
```

Facts that cost a cycle each to learn:

- **Only `Labor Hours` imports.** `Progress Value` ($) is accepted by the upload and
  silently dropped: two uploads (315 values, then 7) both came back 0 on every row.
  Don't send dollars and don't expect them back.
- **`PROJECT_KEY` exists only after the project does**, so the budget sheet must be
  downloaded *after* the create-import. The download carries every project (one row
  per project, plus one row per scoped cost code that has a budget), so merge by the
  stored `Project` name, never by position.
- Hours go on the **project row** (blank `Cost Code`). That is how the existing ~660
  budgets are kept; cost-code-level budgets are the exception (one project as of
  11/2026).
- The upload is not atomic. **Re-download and diff** against what you sent. A clean
  diff is the only proof; the UI's own confirmation is not.
- Keep the file otherwise identical to the download: same header, same row set,
  only the `Labor Hours` cells you mean to change. `scripts/budget_merge.py` does the
  merge and the post-upload diff.

### Hours basis (InfoWest convention)

PET quantities × 2026 Q4 Labor Estimator crew-hours per unit, converted to field
person-hours; installers excluded, no contingency, drill at 16 ft/crew-hr. Same basis as
the BEAD In-House Labor Timeline. Newest PET on the Engineering subtask (LLD) wins, else
the newest on the Bid / Feasibility / Pre-Engineering subtask (HLD), else a parent-task
PET (flag it). Components (main + mid-mile + cutover) add; competing options don't —
take the newest and list the rest. The rate model is the OSP team's, not part of this
skill; ask the OSP team if you need the rates.

Which jobs get a project and a budget: see the scope rule in SKILL.md.

## Cost-code scoping

Settings → Time Keeping → Cost Code Tracking turns on per-project scoping; each project
then has a **Cost Codes** tab with a **Manage** dialog.

**The InfoWest standard (engineering manager, 2026-12-08): every project is scoped to the
codes Select All loads (~500–660) plus LABOR, as part of creating it. Nobody should have to ask.** The 11/19 note
that an unscoped project allows every code was wrong in practice: on 12/08 the clock-in
picker for an unscoped project (tab reads "No Cost Codes") returned *No results* for
LABOR, and the same project offered LABOR once scoped.

### Scoping a project (browser, one project at a time)

Learned on 55 projects, 2026-12-08. Order matters: Select All **replaces** the saved list
with whatever rows the dialog has loaded (500–660), and LABOR sorts after every IT#####
code, so it is never among them. That drops LABOR even when it was already scoped.

1. Open `app.busybusy.io/project-dashboard?project_id=<PROJECT_KEY>` → **Manage** →
   **Cost Codes** tab → **Manage**. Wait ~5 s for the list.
2. **Only if the project has few or no codes** (counter under "Selected" is 0 or a
   handful): tick **Select All**, **Submit**, wait 10 s. Never use Select All on a
   project that already shows 500+ selected; clicking it there unticks everything loaded.
3. Reopen the dialog. Type `LABOR` in its search box (search works on a fresh dialog;
   after Select All in the same session it stops filtering). Tick LABOR, **Submit**,
   wait 10 s. Do this even if LABOR looks ticked or unticked: on a 500+ project the
   dialog can't show LABOR's real state, and adding a code already scoped is a no-op.
4. **Verify in the clock-in picker**, which is what crews see: My Status → **Clock In** →
   Project = the job's code → Cost Code → search `labo`. LABOR must be listed. Escape,
   then close the form with the X. **Never press Submit on the clock-in form** (that
   clocks the user in). The picker search accepts the Project # (`SGU.BIZ.9900`) and
   shows the picked project's name, so check it picked the right one.

Ticking LABOR, clearing the search, then Select All does **not** work: the tick is lost.

### What the UI hides

- **The dialog and the tab render only the first ~500 rows**, and the dialog's search
  only searches loaded rows, so the dialog can't prove what is scoped. The clock-in
  picker can.
- **Select All saves only the loaded rows** (it replaces, not adds). Always do step 3
  after it, as its own submit.
- **Scoping freezes the list**: a cost code Accounting adds later is not on existing
  projects until someone adds it. When a new code appears, it has to be added per
  project (no bulk path).
- **Adding a code that is already scoped is a no-op** that still reports success.
- Cost code **groups** (Aerial Outside Plant, Cabinet/Head End, Install, Splicing,
  Underground Outside Plant) exist but are not the standard; use all codes.
- **Clearing scoping** (rarely wanted now) removes ~500 links per Submit of an empty
  selection; read the counter, submit at 0, wait 10 s, reload, repeat until the tab
  shows No Cost Codes.
- The InfoWest busybusy CLI is read-only by design, so scoping is a browser job.

The `PROJECT_KEY` from the budget download is the `project_id` in
`app.busybusy.io/project-dashboard?project_id=<PROJECT_KEY>`, which gets you from a
spreadsheet row to the right page without searching.

## Verification checklist after a create batch

1. `scripts/verify_import.py <create.csv> <fresh project download>` — all rows present,
   no drift. Send `No` (not blank) in `Reminders`, `Onsite Verification` and
   `Onsite Verification Include Subprojects`, or the verify will list busybusy's
   default `No` as drift on every row.
2. ClickUp `projectID` read back equals the busybusy `Project Number` on every job.
3. Budget download diff clean for the rows you loaded.
4. Every project you touched is scoped to all codes and **LABOR appears in the clock-in
   picker** for it (procedure above).
