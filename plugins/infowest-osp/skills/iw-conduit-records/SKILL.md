---
name: iw-conduit-records
description: >-
  Confirm whether InfoWest conduit is really in the ground at a development or road, who
  placed it, and what the evidence is, checking Vetro, ClickUp, Slack and SDI in the right
  order; rank conduit build targets (built homes, curb conduit, no fiber yet); run the weekly
  Build Conduit Projects digest. Use for "confirm conduit redlines/as-builts", "was duct
  dropped this week or outside the Vetro plan", "conduit ClickUps with activity", "existing
  conduit nearest backbone", or "what conduit do we have at X". NOT for drawing or georeferencing a
  conduit map (iw-conduit-map), Vetro API mechanics (vetro-api), or
  footage by IT number (iw-clickup).
---

# Conduit records: is it in the ground, and how do we know

InfoWest drops conduit into developer joint trenches years before fiber is pulled, and the
record of that work is spread across four systems that each tell part of the story. A Vetro
plan can show conduit that was never built; a ClickUp comment can be the only record of
conduit that was built but never drawn. This skill is the order to check them in, the traps
each one sets, and how to rank the resulting "conduit but no fiber" developments as build
targets.

## 1. Where the evidence lives (check in this order)

| Source | What it holds | Why it is only partial |
|---|---|---|
| **Vetro** project 43 *Unused Infrastructure* | Duct (layer 40) and Conduit Stub Up (345) features for dropped conduit, one plan per development in theory | Plan 26 *Unused Conduit* (and 423) is a catch-all that hides whole neighborhoods, and some conduit sits in archived or engineered plans instead. Being drawn is not being built: read `Duct_Bid_Type` and `Construction_Status` on every duct. |
| **ClickUp** job task (`IIW-####`) comments | The crew's drop record: date, drum number, footage, who dropped it, plus "fix" tasks (re-plumbed vaults, missing vaults) | Comments only; nothing is in custom fields. A fix task is often a separate IIW with no link to the build task, so search the development name across tasks, not one task. |
| **ClickUp** list *Build Conduit Projects* (`901322779644`, Infrastructure space) | Intake of new developer requests. The intake comment (Owner/Developer, Parcel Count, Address or Coords) is the only populated data | Build Category, Contact, Units, Location and `projectID` custom fields are blank on nearly every task, and `Location` defaults to STG. Nothing here says the conduit was ever dropped. |
| **Slack** weekly-numbers channel | Crews post the week's drops and scheduled drops | Posts lag and skip weeks; a quiet week means nobody posted, not that nothing was dropped. Confirm against the IIW comment. |
| **Slack** field-count group DM | Drive-by counts as "X Homes, Y Lots" per development | Homes = built or being built (usable for cost per home). The lots figure is unreliable; passings come from the PET or the plan, never from field homes + lots. |
| **SDI** | `fiber_status` (serviceable / near_net), GPON products, FCC BSL flag, active customers | Tells you whether the address is *served*, not whether conduit exists. The BSL flag and active customers are the reliable "built" signal when the assessor lags. |
| **Email** | Developer or contractor correspondence, outside bids | Last resort; bids often went to someone else's mailbox. |

Search each source by the development name *and* the street names, because the task, the
plan and the Slack post often use different labels for the same subdivision.

## 2. Traps

- **Unused Infrastructure does not mean in the ground.** A duct with `Duct_Bid_Type = Drilled`
  and no `Construction_Status` is a planned drill, not existing conduit. Several plans in
  project 43 are entirely planned; check bid type and status before calling anything
  existing.
- **Duct `Total Length` is in metres**, even though everything else at InfoWest is in feet.
  Compute length from the geometry instead of trusting the attribute.
- **Lit plans still sit in Unused Infrastructure.** Before calling a site unserved, check SDI
  for GPON at a few addresses in it.
- **Assessor data lags.** UGRC LIR parcels (`BUILT_YR`, `PROP_CLASS`) run a year or more
  behind in Iron County and months behind in Washington and Sevier, so new subdivisions read
  as vacant. Confirm "built" with SDI, not the assessor alone.
- **Conduit dropped but never drawn.** When the only record is an IIW comment (date, drum,
  footage) and a source map on the task, draw an approximate plan in project 43 from the map
  distances laid on the aerial road edge, name it with the drop date, and say in the plan name
  and the note that it is approximate. Replace it when a field as-built exists. Never present
  that geometry as an as-built.
- **Who placed it decides the PET.** Developer-placed conduit (dropped into the open trench
  on the developer's side) comes off the PET as existing. InfoWest-placed conduit, even years
  earlier, stays in the PET as the job's own cost. If the record does not say who placed it,
  ask once rather than assume.
- **Stacked joint-trench ducts overcount footage.** Several duct features drawn on one route
  (one per company or per conduit) sum to many times the trench length. Labor footage is the
  route length; materials are per-conduit.
- **Project codes.** Build Conduit Projects tasks usually carry no `projectID` and a `Location`
  of STG. When you create or touch one, set the job's Sage project ID (`SGU.`, `HUR.`, `CDC.`,
  never `STG.`) so BusyBusy and job costing follow. Check it the way iw-pet-qa's
  "Project ID matches Sage" rule does: against Accounting's newest Markets Hierarchy export
  (ask the user for it; never bundle or copy it), not Intacct, which OSP can't reach.

## 3. Conduit build targets

A target is a development where conduit was dropped to the curb for the whole subdivision,
the homes are built, and fiber has not been pulled. Hybrid builds with an aerial section are
fine. New-construction subdivisions where sales is still chasing a developer agreement are a
separate "pre-install" bucket, not targets.

To find and rank them:

1. Start from every plan in project 43 *and* the plan 26 catch-all *and* any engineered or
   archived plan whose ducts carry a `Construction_Status`. Drop planned-drill plans (§2).
2. Mark "built" from SDI (BSL flag, active customers) with the assessor as a secondary check.
3. Mark "served" from SDI GPON products; served developments drop out.
4. Distance to backbone: measure from the development's duct extent to the nearest Backbone
   (layer 14) or Distribution (101) geometry in Vetro. SDI's `nearest_point` with the Calix
   vendor filter returns the distance to the nearest *served address*, which is a proxy for
   "fiber is close", not a line measurement; label it as such if you use it.
5. Cost per passing comes from any recent bid in ClickUp (engineering, final or older bids
   found by searching attachments for "<name> PET"), falling back to a Vetro plan estimate
   only when ClickUp has none. Passings are the lots on that PET or drawn in the plan.
6. Hand the list to the user as rows they can edit. County home counts are known to be off,
   so expect verified counts to be filled in by hand or from the field-count DM. If a tracker
   sheet already exists, append rows to it in place; never regenerate it.

## 4. Weekly Build Conduit Projects digest

A Monday digest of tasks created in the Build Conduit Projects list goes to the JUC weekly
update group DM. The full procedure (task window, intake-comment parsing, commercial vs
residential rule, SDI distance method, message format) is in
[references/weekly-digest.md](references/weekly-digest.md). Read it before running or
re-creating the digest.

## 5. Output for an evidence check

One table per development, then a verdict:

| Source | What it says | Date | Confidence |
|---|---|---|---|
| Vetro plan 1234 | 23 ducts, `Duct_Bid_Type` Trench, `Construction_Status` Installed | 2025-07 | high |
| ClickUp IIW-#### comment | 3,530 ft dropped, drum listed, crew named | 2025-07-16 | high |
| Slack weekly numbers | no post for that week | n/a | n/a |
| SDI | 18 of 24 addresses BSL, no GPON product | today | medium |

**Verdict:** in the ground / planned only / unknown, followed by one line on what would settle
it (a field as-built, the crew's drum log, a walk). Keep developer and resident names out of
anything that leaves the InfoWest tools.
