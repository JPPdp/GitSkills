# Finding jobs that still need a busybusy project

The recurring ask is "compare busybusy with the priorities page and tell me what to
create." Done twice on 2026-11-19 (12 jobs, then 29). What worked, and what bit.

## Sources

- **busybusy side:** the project list download (Manage Projects → edit using
  spreadsheet → download). Match on `Project Number` first, then on name keywords;
  busybusy names are free-form (nicknames, abbreviations, typos), so a code
  match beats a name match and a name match needs a human eye. A budget download also
  lists every project name and is fine as a second source.
- **ClickUp side:** the Engineer Priorities doc (`dmd38-61173`). Since 2026-12-14 one
  page holds every open job: Engineer Priorities (`dmd38-14933`), sections Intake,
  one per engineer (Signed - engineering / Bids) and Ready for Review; new jobs land
  in Intake. Finished jobs are on the Complete page (`dmd38-14973`); paused bids are on Bids on Hold (`dmd38-14913`), so ask the engineering manager before creating projects for those. The old Priority
  Order and bid pages are archived. Lines carry a `(MM/DD)` added date, the task name,
  often the Sage code, usually a task link, sometimes nothing.

## Resolving a page line to a task

- `clickup_search` can return the same stale result set for every query. Don't trust
  it for this. Use `clickup_get_task` with the custom ID (`IIW-7632`), or
  `clickup_filter_tasks` on the Bidding folder (`90131228001`) sorted by created, or the
  REST API by raw task id. For lines with no link or code, the OSP team's engineering
  tracker maps names to IIW numbers; ask the OSP team for it.
- Drop lines whose task is `complete`, `rejected`, or on hold — no hours will be
  logged. Say which you dropped and why.
- A "Bid for …" task is a subtask; the busybusy project is the **parent** job. Page
  lines often link the subtask (e.g. IIW-9901 "Bid for Example Supply Co SGU.BIZ.9900"), so a
  number that isn't in busybusy may still be covered: read the code in the subtask name
  or its parent before calling it missing.
- Also list the Bidding folder (`clickup_filter_tasks` on `90131228001`, top-level only,
  ordered by created) for requests newer than the last sweep that aren't on a page yet.
  Skip non-fiber requests (Dedicated Microwave and the like).

## Fields for the create-import

- **Project Number** = the parent task's `projectID` custom field
  (`c716b047-df20-4018-8787-b1dce1917d4d`). When it is blank or starts `STG.` (never
  valid), list the job as needing a code; don't compose one unless the engineering
  manager is the one running the sweep or confirms it (SKILL.md, "Project #"). The
  provisional house pattern is `<CITY>.<MIDDLE>.<task#>` from the task's `MIDDLE` field
  and the Sage city code of the Physical Address (SGU, CDC, HUR, WAS …), or
  `<CITY>.<task#>` with no MIDDLE. Once confirmed, set it on the task and tell the user
  the code is new to Sage.
- **Address / city / zip** from the task's `Physical Address` field; it is often missing
  the city. **Customer** only when the task names one (a carrier partner, an HOA, a
  developer).
- **Latitude / Longitude are mandatory.** Never upload a row without them; the geofence
  is the point of the project. Sources in order: SDI (internal): `SDI_Search` (address mode, with city)
  to get a `location_id`, then `SDI_Location_Detail` for `location.lat/lon`. The search
  result carries no coordinates. A nearest-neighbour hit on the same street is fine for
  a geofence centre; say so in Additional Information. No SDI hit: Vetro plan centroid,
  intake comment coordinates, or a town-centre placeholder flagged as such. For a route job (conduit, undergrounding, mid-mile), use the
  route's midpoint from the Vetro plan or its source files and size the radius to cover it.
- **Radius (ft):** 200 residential drop, 300 single business, 400 business park /
  multi-tenant, 500–1000 MDU, 1000–2000 subdivision, 1500 mid-mile, 4000 cap for a large
  development. Clamp 100–4000.
- **Additional Information:** ClickUp id, stage, service type, PET basis, and any
  placeholder you used. This is where the next person learns why the pin is where it is.
- `Reminders`, `Onsite Verification`, `Onsite Verification Include Subprojects`: send
  `No`.

## Every field, every row

Fill every create-import column or have a stated reason it is blank. Preflight checks the
format, not this, so check it yourself before uploading:

| Column | Rule |
|---|---|
| Project Number | Required (see above); never blank unless the user approves |
| Project Name | `<job name> <Project Number>` |
| Customer | City, carrier, utility (RMP), HOA or developer when one is the customer; blank for a single end business |
| Address 1, City, State, Postal Code | Required. Unit numbers stay in Additional Information |
| Address 2, Phone | Blank (customer contact details stay out of busybusy) |
| Group Name | Blank for engineering jobs (groups are tower/data-centre sites) |
| Latitude, Longitude | **Required** |
| Radius | Required, by the table above, clamped 100–4000 |
| Additional Information | ClickUp id, stage, service type, code origin, GPS source |
| Reminders, Onsite Verification, Onsite Verification Include Subprojects | `No` |

A project someone else created by hand (often a bare name and nothing else) gets the
same fields, edited one at a time on its Details tab (each field opens a small editor
with an Update button). Keep any GPS pin they set unless it's obviously wrong; they
usually know where the crew is.

## Uploading through the browser

Manage Projects → ⋮ (toolbar, right) → **Import Projects** → put the CSV on the hidden
file input (don't click Upload, it opens a native picker) → check the preview rows →
**Create All** → **Create** in the "N projects will be created" confirm. **Export
Projects** in the same menu downloads a fresh list straight to Downloads. Wait for the
list to finish loading before opening ⋮, or the click lands on nothing. A narrow window
pushes ⋮ off-screen.

## Done means

Don't report a sweep finished, and don't ask the user whether to do any of these, until
all of them are true for every project you created or touched:

1. Present in a fresh export with `verify_import.py` clean.
2. Every field filled per the table above; Latitude/Longitude present.
3. Scoped (Select All, then LABOR in its own submit) **with LABOR showing in the clock-in picker**
   (budgets-and-cost-codes.md, "Scoping a project").
4. **Project ID cross-check passes** (below): the same code on the ClickUp parent task's
   `projectID`, in the busybusy project's `Project Number`, and at the end of the
   busybusy project name.
5. Budget loaded if a PET exists; otherwise say there is none.
6. Composed codes listed for Accounting to create in Sage.
7. The report to the user ends with the list of projects created or changed: name,
   Project #, ClickUp task link, and anything still open (Sage code, no PET).

## Project ID cross-check

Run it every sweep, without being asked, on every project you created or touched **and**
on any project someone else added by hand since the last sweep (compare the fresh export's
`Created On` with the last sweep's date; those often arrive with a bare name and no
Project #, like "hwy 91" on 2026-12-08).

1. Fresh export → `Project Number` and `Project Name` for each project.
2. `clickup_get_task` on each parent task (custom ID, `include: ["custom_fields"]`) →
   `projectID` (`c716b047-df20-4018-8787-b1dce1917d4d`). Never the "Bid for …" subtask.
3. Put them side by side in the report:

   | busybusy project | busybusy Project # | ClickUp task | ClickUp projectID | OK |
   |---|---|---|---|---|

4. Fix every row that isn't an exact match, then re-read both sides:
   - busybusy blank or wrong → set it on the project's Details tab (Project # editor), or by
     re-import for many rows.
   - ClickUp blank → set `projectID` (stated scope; it's a write).
   - ClickUp has a catch-all bucket (`*.FIBER.MANT`, `*.TOWERS.MANT`) on a real job → the
     job needs its own code (house pattern); say so and ask before replacing, since time may
     already be booked to the bucket.
   - The two disagree any other way → stop and ask; one of them is booking hours to the
     wrong Sage job.
5. Only report the sweep done once every row reads OK.

## After the upload

Run the checklist in `budgets-and-cost-codes.md`, then budget the jobs that have a PET.
The upload lands through **Manage Projects → Import**; the spreadsheet "upload list"
button is the re-import and rejects a create file with `Missing Required Column: DATA KEY`.
