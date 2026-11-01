# Weekly Build Conduit Projects digest

Posts a Slack message to the JUC weekly update group DM (channel `C0C5SSEA1FC`) summarizing
every task created in the ClickUp list *Build Conduit Projects* (`901322779644`, Infrastructure
space) in the last 7 days. It runs as a Claude desktop scheduled task (cron Monday 09:00). Two
things about that runner: it only fires while the desktop app is open, so missed weeks need a
catch-up run with a wider window; and `update_scheduled_task` cannot change the task's working
directory, so after a drive or folder move delete the task and recreate it from a session
rooted in the right folder.

Run unattended: do not ask questions; if a field is missing say "not given".

## Steps

1. `clickup_filter_tasks` with `list_ids ["901322779644"]`, `order_by "created"`,
   `subtasks false`, `include_closed true`. Then `clickup_get_task` on each candidate from the
   top until `date_created` (ms epoch) is older than now minus 7 days (or the catch-up window).
2. For each kept task, `clickup_get_task_comments`. The intake data is in the first comment,
   with lines like `Owner/Developer:`, `Parcel Count:`, `Address:` or `Coords:` /
   `Approximate Coordinates:`, sometimes `Excavator Contact:` or `Plan Preparer:`. Later
   comments often add a phone or email. Also read the task description
   (`include ["description"]`); some tasks put contact info there. Custom fields are blank.
3. Commercial vs residential: parcel-count wording `Business`/`Businesses` (any spelling) is
   Commercial; `Lots`/`Units`/`Homes` is Residential. A task name containing `BIZ` is
   Commercial, `MDU` Residential. Otherwise say "unclear".
4. Units: the number in Parcel Count (`26 Lots`, `48 Units`, `One Business` = 1).
5. Location and fiber distance via SDI:
   - Coordinates given (decimal or DMS; convert DMS): `SDI_Search` function `nearest_point`,
     `lat`, `lon`, `limit 1`, `available_vendor "Calix"`. Report the distance in metres and
     feet plus the address it hit. Call `nearest_point` again without the vendor filter for the
     nearest city name. Add a Google Maps link `https://maps.google.com/?q=LAT,LON`.
   - Address only: `SDI_Search` function `address` (`query` = street, `city` = city), then
     `SDI_Location_Detail` with that `location_id`. Report `fiber_status` (`near_net`,
     `serviceable`) and whether a GPON product is listed. A null `fiber_status` means "no fiber
     product at this address per SDI (wireless only)". SDI does not return coordinates for an
     address, so no distance is possible here.
   - Neither: "location not given".
   The distance is SDI's nearest Calix-served address, not a Vetro line measurement; the
   footer says so.
6. Contacts: developer/owner name and company, phone, email, plus any excavator or plan
   preparer. Include them verbatim; the channel is internal and needs them.

## Message format (Slack markdown)

```
**New Build Conduit Projects, week of <start> - <end>** (<N> new)

**1. <Task name>** (<custom_id>) - <Commercial|Residential>, <units>
- Location: <address or city + coords> (<maps link if coords>)
- Fiber: <distance to nearest fiber-served address | near-net per SDI | no fiber product ...>
- Developer: <name, company - phone, email>; other contacts on the same line
- Task: <task url>
```

Repeat per project, newest first. Finish with:
`_Source: the intake comment on each task. Fiber distance is SDI's nearest Calix-served address, not a Vetro line measurement._`

Zero tasks in the window: post one line,
`No new Build Conduit Projects this week (<start> - <end>).`

Send with `slack_send_message` (not a draft). Keep the message under 5000 characters; if it
would exceed that, post the header as one message and the rest as thread replies.
