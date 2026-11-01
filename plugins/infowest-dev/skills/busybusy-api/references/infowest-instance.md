# InfoWest's busybusy org

Verified 2026-10-09. Update the date when you re-confirm a fact; don't just re-assert it.

## Who uses it

Infrastructure Ops field staff (installers, splicers, drill and construction crews) clock in
with busybusy. When they moved over in July 2026, BambooHR time tracking was disabled for them,
so for these people **busybusy is the source of truth for hours** and BambooHR receives hours
from busybusy, not from the BambooHR time clock. Office staff still clock in through BambooHR
(see the bamboohr-api skill), so a company-wide hours question needs both systems.

Scale: about 48 active members; roughly 2,900 time entries and 330 breaks change in a 100-day
window. ProComm's weekly-paid staff are in busybusy too, even though the org's pay period is
semimonthly (below), so use each person's BambooHR pay schedule, not busybusy's, to group
their hours.

## Org settings that affect hours (checked 2026-10-12)

- Pay period: semimonthly, 1st and 16th. Overtime: Standard Settings on a Sunday-to-Saturday
  week, which is also ProComm's pay week. Time rounding: off.
- Project and cost code required on every entry; cost codes are scoped per project.
- Digital signatures on, **supervisor signatures off**, lock time card on approval off: only
  employees sign, and cards stay editable after signing.
- Daily sign-off: the time-accuracy question is on (it asks why when the answer is no), the
  safety question is on, the break-policy question is off.
- **No automatic breaks**: every position's `break_settings` is null and the org's
  `break_policy` is off. The "default break duration" of 15 minutes only pre-fills breaks
  people record by hand. So an unpaid lunch comes off a shift only when someone records a
  break, and busybusy's own automatic breaks (30 minutes only) can't express anything shorter.

## The BusyBusy to BambooHR n8n workflow

Workflow `ldkfjGS8ls5g6sTH` (published, Schedule Trigger at 23:59 instance time, Mountain). Use the n8n-api skill to read it: it isn't exposed to the n8n MCP server, so
`n8n.py workflow ldkfjGS8ls5g6sTH --save wf.json` is the way in.

What it does:

1. Pulls members, time entries and breaks (100-day `updated_on` lookback), plus the BambooHR
   directory.
2. Matches each busybusy member to a BambooHR employee **by email first, then by
   `member_number` = BambooHR employee number**. Unmatched members are reported and skipped,
   so a missing or mistyped email or member number in either system means hours don't post.
3. Computes net hours (unpaid breaks out) per local work day, splitting shifts at midnight.
4. Posts to BambooHR's payroll records (`timetracking/record`), which works without BambooHR
   time-tracking enrollment. That endpoint upserts on a deterministic `timeTrackingId` built
   from the employee and work day, so reruns and late edits update a record instead of
   duplicating it.
5. Posts a preview or success summary to Slack.

Posting schedule (which work days each run posts; it lags to give supervisors time to correct
entries, since supervisor signatures are off and there's no formal approval step):

| Run day | Posts work from |
|---|---|
| Monday | Thursday |
| Tuesday | Friday, Saturday, Sunday |
| Wednesday | Monday |
| Thursday | Tuesday |
| Friday | Wednesday |
| Saturday, Sunday | nothing |

So "why aren't yesterday's hours in BambooHR" is usually just the schedule. Changing the
workflow is a production n8n write: go through the n8n-api skill's gated update and get the
owner's go-ahead.

## Projects

Projects map to InfoWest work, including BEAD build areas (several projects per BEAD area, per
the construction team's convention). Before reporting hours by project, check `projects` for
duplicates or stray projects someone created outside that convention.

Projects and jobs originate in Sage Intacct, and a busybusy project's **Project #** is its Sage
project ID (Accounting calls it the Market ID): dotted codes such as `SGU.MDU.2509` or
`CDC.FIBER.MANT`. Accounting says these are the values it puts in `GLENTRY_PROJECTID` on
journal entries; that match hasn't been checked against Intacct itself. GET `project` doesn't
return the field; read it from `project-info.number` (set on 662 of 665 active projects on
2026-11-16) or the payroll export's `ProjectNumber` (on 2026-10-15, 93 of 95 rows for one day
had it). Sub-project numbers are in the export's sub-project columns per the
vendor spec, not yet seen live. Don't take job IDs from titles. Some titles start with an
`X9-999 Name` prefix (152 of 429 top-level projects on 2026-10-14) and most have no ID at all;
neither is the Sage ID. Cost codes look like Intacct item IDs (an `IT`-prefixed code, unit
"Each"), not labor categories, so confirm with Accounting before mapping labor cost to
Intacct by cost code.

Creating or bulk-editing projects is by CSV import in the web app: see the `busybusy-projects`
skill (infowest-osp pack).

## Location data

Clock-in GPS is available through the REST API (`member-location`, resolved from each entry's
location ids). Clock-in locations are what HR uses to check that people clocked in from the
job or office they should have. Entries from the web app have no location, and members may
not be required to share one (`time_location_required`). See SKILL.md "Clock-in locations" for how to audit
first/last entries per day and weigh GPS accuracy. The job sites to compare against are in
`project-info` (`latitude`, `longitude`, `location_radius`, address), but only about a fifth
of the projects crews log time to have coordinates, a quarter with the parent fallback (15 of 78 in the 14 days to 2026-11-16, 20
of 78 falling back to the top-level parent's), and `location_radius` is 4000 m on 198 of 833
projects, so don't treat it as the fence. busybusy also raises its own geofence flags
(punches outside the project's location) that managers authorize in busybusy; those flags and
their review status are only reachable through busybusy's Zapier app, not the REST API.
