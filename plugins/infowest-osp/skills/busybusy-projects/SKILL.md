---
name: busybusy-projects
description: >-
  Bulk-create and bulk-edit projects in InfoWest's busybusy (field time clock) by CSV import,
  load PET labor-hour budgets, and fix cost-code scoping. Use for busybusy project import or
  export, renaming, cost buckets, projects from Vetro plans, priorities-page sweeps, Project #
  (the Sage ID), geofence radius, budgets, LABOR missing after Select All, and import errors:
  "Invalid Column", "Root project already exists", "Duplicate project path", or an upload that
  seemed to do nothing (a failed upload still commits the rows that passed). NOT for time entries or members via the API
  (busybusy-api), ClickUp tasks (iw-clickup), or Vetro features (vetro-api).
---

# busybusy project imports

busybusy is InfoWest's field time-tracking app. Crews clock into *projects*, so the
project list is the cost structure for a build: whatever granularity the projects
have is the granularity any labour report can ever have.

Projects are managed in bulk by CSV. There are **two separate flows** with different
schemas and different powers, and picking the wrong one wastes a cycle.

This skill is the web app only: the project importer, the budget spreadsheet, and the
per-project cost-code scoping dialog. To read projects, members or time entries
programmatically, use the `busybusy-api` skill (infowest-dev). busybusy's API does accept
writes, including project create and update, but InfoWest's CLI is read-only by design, so
the CSV importer is the supported path for creating and editing projects in bulk. The web
app is `app.busybusy.io`; `app.busybusy.com` is the marketing site.

## Which flow

| | Create-import | Re-import / update |
|---|---|---|
| Where | Manage Projects → Import | Download project list → edit → upload |
| Identity key | project **name** path | **`DATA KEY`** (UUID) column |
| Can add projects | yes | no |
| Can edit existing | **no** — rejects them | yes, in place |
| Can rename / renumber | no | **yes** — this is the only way |
| Can create hierarchy | yes, via `Project Name Lvl 2..7` | no |
| Can re-parent / un-nest | no | no — `Path` edits are silently ignored |

The consequence worth internalising: **changing an existing project's parent is
impossible by import.** Restructuring a nested tree means deleting the projects and
recreating them, which loses any logged time. Decide the shape before importing.

### Create-import schema

Header = the project export's header **minus `Created On` and `Last Edited`**. Those
two are export-only; leaving them in gets `Invalid Column: Created On`. Everything
else carries over verbatim. Leave created/edited to the server rather than trying to
backdate.

Hierarchy comes from `Project Name` (the root) plus `Project Name Lvl 2..7`. A row
with `Lvl 2` filled defines a subproject; a row with all Lvl columns empty defines a
root.

### Re-import schema

Different columns: `DATA KEY`, a read-only `Path` showing `Parent / Child`, and a
single `Project Name` holding that node's own name. No `Lvl 2..7`. Never edit
`DATA KEY` — it is the row's identity.

## The workflow

1. **Export the current project list first.** It is the source of truth for the
   header and for what names are already taken. Never hand-build a header.
2. **Build the CSV** (`Project Number` is the job's Sage project ID; see "InfoWest specifics"),
   then run preflight against a fresh export:
   ```bash
   python3 <skill-dir>/scripts/preflight.py my_import.csv --export busybusy-project-export-....csv
   ```
   It catches the things the importer's own messages describe badly or not at all.
3. **Upload.** Fix whatever it rejects and re-upload.
4. **Re-download the project list and verify** — never trust the upload's own report:
   ```bash
   python3 <skill-dir>/scripts/verify_import.py my_import.csv busybusy-project-export-....csv
   ```
   It reports missing rows, unexpected rows, and per-field drift between what you
   sent and what busybusy stored. Send `No`, not blank, in `Reminders`, `Onsite
   Verification` and `Onsite Verification Include Subprojects`; busybusy stores `No`
   for a blank and the verify would list that as drift on every row.

Step 4 is not optional ceremony. See "partial commits" below.

When the job list comes from the ClickUp Engineer Priorities doc rather than a
spreadsheet, read [references/priorities-sweep.md](references/priorities-sweep.md)
first: which pages to read, how to resolve a page line to its task without the
unreliable ClickUp search, where each create-import field comes from (SDI for
coordinates), and the radius conventions. A sweep isn't done until every item in its
**Done means** list holds (GPS on every row, every field, cost codes with LABOR,
and the Project ID cross-check: same code in ClickUp `projectID`, busybusy Project # and
project name); do those without asking.

## Budgets and cost codes

Both live outside the importer and both have traps; the full notes are in
[references/budgets-and-cost-codes.md](references/budgets-and-cost-codes.md).

- **Budgets** go in by the budget spreadsheet (Projects → Budgets → edit with
  spreadsheet). Only `Labor Hours` imports; `Progress Value` is silently dropped.
  Download the sheet *after* the projects exist (it carries `PROJECT_KEY`), merge by
  stored project name with `scripts/budget_merge.py merge`, upload, then
  `scripts/budget_merge.py verify` against a re-download. Hours come from the newest
  PET (field person-hours at Labor Estimator rates, installers excluded, no
  contingency); jobs with no PET get no budget.
- **Cost codes: scope every new project, unasked.** An unscoped project ("No Cost
  Codes") does **not** offer LABOR in the clock-in picker (seen 2026-12-08), so crews
  can't clock in. On every project you create or touch: Manage → **Select All** →
  Submit → wait 10 s (only when the project has few or no codes; on one already showing
  500+ selected, Select All unticks them); then reopen, search `LABOR`, tick it, Submit
  again. Select All replaces the saved list with the ~500–660 loaded rows (not every
  active code) and LABOR sorts last, so it is always dropped by Select All and must be
  added in its own submit. Proof is the
  clock-in picker (My Status → Clock In → project → search `labo`), never the dialog;
  close the form without submitting. Never ask whether to do this. Full steps in
  references/budgets-and-cost-codes.md.

## Importer behaviour that will bite

**Partial commits on error.** A rejected upload still creates every row that did not
error, while presenting as a wholesale failure. A 191-row upload that errored on all
39 root lines had nonetheless created those 39 roots. A 153-row upload rejected on
line 2 created the other 152. It is not consistent, though: on 2026-10-06 a 13-row upload rejected on line 3
("Root project already exists") committed nothing. So after *any* error, re-download before you act — the
work may already be done, and re-uploading will then collide with itself.

**Roots are deduplicated by name and rejected, not updated.** `Root project already
exists on the following lines: ...` means those names are taken. Rows with `Lvl 2`
filled are exempt from this check. Archiving a project does **not** free its name;
only deleting or renaming does.

**"Duplicate project path" is not trustworthy.** Encountered on subproject rows whose
paths provably did not exist (confirmed against a same-minute export). It hit exactly
19 of 38 areas, the same 19 every time, in files of different sizes, while the other
19 imported fine. Ruled out: in-file duplicate paths exact and normalised, parent
strings not matching the stored root byte-for-byte, duplicate root names, every
per-field value, and every truncation or normalisation key function tried. Cause never
established. If this appears, the pragmatic response is to stop diagnosing and flatten
the structure — no paths means nothing to collide. Report it to busybusy support with
the ruled-out list rather than re-deriving it.

**Radius is clamped to 100–4000 ft.** Below-floor and above-cap values are stored
silently adjusted, which shows up as "drift" on verification. Clamp when generating so
sent and stored agree.

**` / ` is the path separator.** Keep slashes out of project names or the path parser
has to guess. Replace them when generating (`Summit / Parowan` → `Summit-Parowan`).

**Subprojects are not separate list entries.** They nest under the parent in the UI,
so "I added them but can't see them" is usually correct behaviour — expand the parent.
Confirm existence from a re-download, not from the list view.

## Choosing structure: flat or nested

Nested (root per job, subprojects for cost buckets) gives per-job roll-up: one parent
totals its children. Flat (every bucket its own top-level project) gives none — a
per-job total means selecting each bucket by hand.

Nested is the better shape on paper and it is what to reach for first. But it is also
where every importer failure above lives, and it cannot be un-nested later without
deleting. Flat trades roll-up for robustness; a shared prefix keeps a long flat list
filterable. If an import fights back on paths, flat is the escape hatch rather than a
defeat.

## InfoWest specifics

**Project # is the job's Sage project ID**, which Accounting calls the Market ID
(`SGU.MDU.2509`, `CDC.FIBER.MANT`); Accounting books job cost against it, so a wrong one
puts hours on the wrong job. Take it from the job's parent ClickUp task: its `projectID`
field and the code at the end of the task name, which should agree. Check it against the
newest **Markets Hierarchy export** Accounting posts in the accounting/engineering
project-code group DM (the code or its parent must be there; ask the user for the file,
and never commit it or share it further, since it names customers). Never invent one:

- No ClickUp ID, the two disagree, it starts `STG.` (the old region code, never valid),
  or it isn't in the export: ask the engineering manager or Accounting before importing.
- A blank `Project Number` filled in later by re-import (which can renumber) beats a
  wrong one, though whether the create-import accepts a blank is unverified.

IDs look like `<CITY>.<TYPE or SUBDIVISION>[.<id or phase>]`. City prefixes: ANA BVR CDC
ELS ENO HUR LEE MON NHY PNV RCH SCL SGU TOQ VIR WAS; programme prefixes such as `BEAD.`
also exist. Use that to sanity-check a number you were given, not to compose one.

**Temporary rule (engineering manager, 2026-11-16, until finance automates ClickUp to
busybusy):** designers don't create busybusy projects. The engineering manager creates each
one from the posted job before crews clock in. No permitting or other sub-projects:
permitting time logs to the main job, and BEAD buckets stay separate. When a job has no
descriptive code yet, the engineering manager may use the provisional house pattern
`<CITY>.<MIDDLE>.<ClickUp task number>` (e.g. `SGU.BIZ.7632`, with `MIDDLE` from the
task's `MIDDLE` field) or `<CITY>.<task number>` when there is no MIDDLE
(e.g. `SGU.7450`), set it on the task's `projectID`, and Accounting then creates it in
Sage. That is the one case where a code is composed, and it is not the importer's call.
iw-pet-qa holds the matching review check.

**Scope rule (engineering manager, 2026-11-19):** every job hours will be logged on gets
a project, bids included; since 2026-12-14 every open job, bids and Intake included, is on the one Engineer Priorities page, so sweep all of it.
Budget the ones that have a PET; with no PET, skip the budget rather than guess.

Read [references/bead-projects.md](references/bead-projects.md) for the BEAD project
structure as actually built and the generator that produces it from Vetro. Read it
before regenerating or extending BEAD projects, or before building a comparable
structure for another programme — the decisions there were expensive to arrive at. Its
`BEAD.<area>.<bucket>` numbers were chosen as a filtering convention; check new ones
against the Markets Hierarchy export like any other code.
