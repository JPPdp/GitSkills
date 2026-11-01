# PET / bid QA — per-job lessons

Accumulated misses and the checks that now catch them. Newest first. Entry format:

```
## YYYY-MM-DD — <job / source>
**Miss:** what went wrong or was nearly missed.
**Check now:** the concrete thing to verify on future reviews.
```

Seeded 2026-08-12 from the 2026-07 post-mortem batches (BIZ37/81/73, then BIZ57/74/PEC — details in `H:\My Drive\Vetro\Vetro_Labor_Estimator\` handoffs and MEETING_NOTES) and standing facts.

## 2026-12-14 — Standing: no drop, drop run, drop duct or NID cost with an On Curb / On Site package; drop runs priced again with Install Standard
**Miss:** on 2026-12-09 the three Q4 drop run templates (167-169) were zeroed on the theory that the drop run sits inside every install line. The engineering manager undid that on 2026-12-14: Install Standard / Above Standard ($150 / $250) are the CTO's minimum prices for the install itself, and the drop run is its own cost on those jobs. At the time of the change 36 plans had a drop run template on a drop; about $22k raw of it sat on plans that also price an On Curb or On Site package, i.e. the drop was paid twice.
**Check now:** the On Curb and On Site packages bundle labor and materials and cover the drop path, the drop and the NID. On a package job those features carry no labor template: a priced drop, drop run, drop duct or NID is a **Likely** flag, fix "remove the template from those features and re-export" (or switch the location to Install Standard + drawn drop if the package doesn't fit). On an Install Standard / Above Standard job, each drop takes the Q4 per-each drop run line and drawn drop duct takes its per-foot line; a missing drop run is a **Likely** flag. Hours for the packages come from the install labor study and for Install Standard / Above from the 2.5 / 5.0 hr actuals, never from price ÷ crew rate. Flower Pot Install CPP is back at the 20-minute field price ($17.84); a PET exported 12/09-12/14 carries $43 per pot, below the materiality bar on most jobs (mention, don't re-export for it alone).

## 2026-12-09 — Standing: On Curb and On Site are legacy-priced packages again; no drop duct or drop run line with them
**Miss:** the 2026-07 rebuild turned the Q4 On Curb lines into install labor only ($66.52-$106.43, "price the drop path with a drop duct line") and re-costed On Site as bundles with materials ($334.96-$471.69). This file and SKILL.md kept treating On Curb Variable as the bundle that absorbs the drop path, so On Curb bids got neither the bundle nor a drop duct line. A 12/01 review even asked the designer to move 21 doors from the legacy $695 line to the $106.43 Q4 line, about $12k raw too low.
**Check now:** the engineering manager restored all eleven Q4 templates (ids 181-191) to the legacy prices and descriptions on 2026-12-09. Every On Curb and On Site line is a per-door package that includes the path to the unit and the drop (SKILL.md, "Service location pricing"). A drop duct or drop run line on the same service location is a double count (**Likely**). A PET exported on an On Curb or On Site Q4 line between 10/05 and 12/09 is a **Confirm** with the fix "re-export on Q4". Per-foot drop duct lines go with Install Standard / Install Above Standard only. The legacy On Curb Variable (Trench) template (id 97, $695) is still in the Q4 collection; it now prices the same as the Q4 one, so either is acceptable.

## 2026-12-09 — Standing: off-network bids carry the termination-and-test lines
**Miss:** an off-network job (fiber that doesn't tie into our network, e.g. dark fiber or point-to-point between a customer's own sites, ending on termination panels instead of our electronics) needs end-of-line work that no Labor Estimator template prices (the only OTDR line is splitter verification). Unless the designer enters it by hand, the bid goes out short.
**Check now** (the engineering manager's "Off Network Bid pricing" Google Sheet, `1jbYdNLc8HLnzkzDC9dx_nJGxcX7dGiUu711GrFMYwW8`, scoped 2026-12-09):

| Line | How it gets on the PET | Qty | Unit cost |
|---|---|---|---|
| Per-strand splice | assigned in Vetro to **each splice location** | strands spliced at that location | $19.25 |
| Termination panel assembly labor | entered manually | 1 per end location where we add a rack-mount panel | $300 |
| OTDR testing & documentation | entered manually | 1 | $144 |
| OTDR per-shot | entered manually | 1 per fiber strand | $10 |

- **Recognise it:** the scope narrative says off-network, dark fiber or point-to-point, or the Vetro plan doesn't splice into our plant and ends on termination panels. If you can't tell, it's a **Check** to the designer ("is this off-network?"), not a pass.
- **Missing line:** a **Confirm** flag naming the line and its quantity for this job (strand count, splice locations, end locations getting a rack mount; a two-ended run with a rack mount at each end is 2). A splice location without the per-strand splice is a missing line too. Quantities that are present but off follow the normal materiality rule.
- The three manual lines have no Vetro template, so that is not a flag. They go on before iw-pet-finalize so contingency and Admin & PM apply to them; one added after finalizing is a **Confirm** ("re-run finalize_pet.py").
- **Not checked:** the sheet's other rows (termination panel material, LC/APC patch cables, splice trays per closure). The engineering manager said to ignore them; don't flag them present or absent.

## 2026-12-07 — Stone Point Patio Homes SGU.MDU.7165 (HLD Final): per-door pricing is fine on an MDU Final
**Miss:** the review flagged an HLD Final priced with the per-door `On Curb Variable Install (Trench)` line as wrong for the stage and estimated an itemized re-price (~+$8.5k) for drops, drop duct and NIDs. The engineering manager overruled it: per-door is fine as long as the plant up to the cross connects is priced.
**Check now:** on an MDU HLD Final, `On Curb Variable` per-door pricing is **not** a stage flag. Instead, check that every feature from the feed to the cross connects carries a template (duct, distribution/backbone, vaults, flower pots, closures, cross connects, plus the re-entry on layer 780 where it ties into existing plant). Flag any untemplated feature on that side at the normal materiality bar. Drops, drop duct and NIDs stay unpriced (see the per-door standing entry below). This narrows SKILL.md's "Service location pricing" bullet for MDU Finals. A single-customer or commercial HLD Final still prices On Curb Fixed or On Site.

## 2026-11-19 — Standing: the engineering training has run; every training rule is a flag now
**Miss:** none yet. The engineering manager confirmed on 2026-11-19 that the catch-up training (2026 Q4 labor, submission requirements, dependency subtasks, the served polygon, labor hours, the Claude self-check, the busybusy rule) has run, and asked for all of it to be mandatory in this skill.
**Check now:** nothing in this file or SKILL.md is gated on "the training date" any more (stage and mode limits on individual items still apply). The four 2026-11-18 entries below are flags; the follow-up-subtask rule is a Confirm at every stage, bid included; a PET priced on the legacy labor collection is a Confirm with the fix "re-export on 2026 Q4 Labor"; template selection by method and stage is a Likely flag (SKILL.md, "The engineering training has run"). The no-training entry further down is closed and kept as history. If a designer says they weren't at the session, the flag stands and the review links this entry.

## 2026-11-18 — Standing: BusyBusy jobs come from the engineering manager, so the posted job must carry what that needs
**Miss:** by 2026-11-16 about ten people could create BusyBusy projects, and finance found projects with no location, no budget, permitting sub-tasks that Sage can't book, duplicates, and blank `Project #` (the 2026-11-18 fill found two jobs taken in this month with no code anywhere).
**Check now** (temporary rule from the engineering manager, 2026-11-16, until finance automates ClickUp to BusyBusy): designers don't create BusyBusy projects. The engineering manager creates each one before crews clock in, a day ahead, from the posted job: the bid PET is the budget until the engineering PET replaces it. So the review checks that the posted job carries the inputs: a Sage code in `projectID` (house pattern `<CITY>.<MIDDLE>.<ClickUp task number>`, e.g. `SGU.BIZ.7632`, or `<CITY>.<ClickUp task number>`, `SGU.7450` / `WAS.7451`, when the task has no MIDDLE; used when no descriptive code exists; Accounting creates it in Sage; its Sage parent is `<CITY>.<MIDDLE>` or the city code; blank is never acceptable), a location, and the labor-hours block. No permitting or other sub-tasks in BusyBusy (permitting logs to the main job, out of admin); BEAD buckets stay separate. A missing location is a **Check** to the designer; a blank or mismatched code is a **Confirm**; a pattern code Accounting hasn't confirmed is a **Check** owned by Accounting; a missing labor-hours block follows the labor-hours entry below (HLD Final and LLD, a **Confirm**).

## 2026-11-18 — Standing: a served / ready-to-serve polygon in every engineered plan
**Miss:** plans reach the Engineered project with nothing that says which addresses they serve. Availability (Z-Manager zones on layer 44, SDI, the CSR "green is good" rule) and the passings tallies are worked from polygons, not cables, so a finished build with no polygon gives them nothing to start from.
**Check now** (set by the engineering manager 2026-11-18; a flag since the training, 2026-11-19): every plan we engineer carries one polygon, drawn **in the plan** on **Homes Passed (layer 748)**, that encloses every service location the plan serves or makes ready to serve once built. `Name` = the plan name, `Primary Construction Method` set, `Commercial` set on business areas. Draw it for the HLD Final, redraw it at LLD if the footprint changed, and it moves with the plan into the market's Engineered project. **Confirm** flag when the polygon is missing, leaves out service locations that are in the plan, or takes in homes the plan can't serve. Layer 748 is the engineering manager's call; if the instance gets a dedicated layer, this entry changes, not the rule.
**Amended 2026-12-14** (engineering manager, after two commercial jobs were flagged for having it on Cross Connect Areas): the polygon may be on **Homes Passed (748) or Cross Connect Areas (231)**; either clears the check and neither is required over the other. Layer 231 has no `Name` / `Commercial` / `Primary Construction Method` fields, so on 231 check only that the plan's XC Area polygon(s) cover every service location the plan serves and nothing it can't. Don't ask for a copy on the other layer, and don't flag a 231 polygon for missing 748 attributes.

## 2026-11-18 — Standing: labor hours by crew on every HLD Final and LLD PET
**Miss:** finance (2026-11-16 ask) needs crew hours per job for job costing and for busybusy budgets, and Vetro templates carry only $/unit. A PET posted without hours can't be budgeted, so the budget gets typed by hand or not at all.
**Check now** (a flag since the training, 2026-11-19): every **HLD Final and LLD** PET carries the iw-pet-finalize output: the "Labor Hours by Crew" block at J2:O11 on `Plan Estimate` and the `Labor Hours` sheet, which is what `finalize_pet.py --check` verifies (exit 0 = post-ready). A PET with no block, or one finalized before the 2026-11-17 layout, is a **Confirm** flag with the fix "re-run finalize_pet.py". Preliminary and Feasibility PETs get a heads-up only. NO RATE lines are a warning, never a flag. On a PET that has both an install line and per-each drop-run lines, a drop-run exception warning from `--check` (an exception that is unpriced or needs its $ confirmed) is a **Check**. The Labor Hours sheet records a drop exception only when one was declared, so a sheet that doesn't mention one means none was taken.

## 2026-11-18 — Standing: the designer runs the Claude self-check before the PET is posted to ClickUp
**Miss:** bids arrive at manager review with misses the designer's own pass would have caught (passings at 0, raw Vetro exports, default file names, drops ending on closures), so the manager pass is rework instead of a visual check.
**Check now** (since the training, 2026-11-19): a bid or design is posted to ClickUp (PET on the Bid/Engineering subtask, then the line moved to Ready for Review on the priorities doc) only after the designer has run this skill's **designer self-check** on it and fixed, or captioned why not, everything it found. The upload caption says `self-check <date>`, or the self-check summary is posted as a comment on the same subtask. In manager batch mode, no self-check evidence on the subtask is a **Confirm** flag and the first row of the review; it doesn't excuse the rest of the pass. In designer self-check mode it is a reminder to add the caption, not a flag. Dependency subtasks are created when the dependency is found and don't wait for the self-check. The self-check is the same checklist as the manager pass, so a clean one should make the manager's pass a visual check.

## 2026-10-20 — Standing: pass-through outdoor NIDs are fine
**Miss:** the 10/14 and 10/20 passes flagged a designer's outdoor NIDs that sit mid-drop with no line ending on them as strays: Pointe West (79, ~$5.3k marked up), Skin Institute NAP-00005702, SWUH Cedar City NAP-00009044.
**Check now:** the engineering manager ruled 2026-10-20 that a pass-through NID is fine and priced as drawn. Don't flag a NID with zero line ends when a drop passes through it. The "stray NID" mention in the drop-endpoint entry below now applies only to a NID with no drop at or through it. NID fan-out (more than 1 in and 1 out) is still a flag.

## 2026-10-20 — Fact: INDATEL Walmart (plan 1717) is our drill
**Fact (engineering manager):** the 1717 route is a drill InfoWest has to do regardless. A bid tying into 1717 (Dixie Power Brigham Rd, Bloomington Dental) doesn't get a "feeds off unbuilt plant" flag for it. The 10/14 entry still applies: Vetro lags the field route, so confirm the tie-in point with the construction lead.

## 2026-10-20 — Fact: Beaver has its own Sage parent
Accounting created `BVR` (`BVR.UETN`, `BVR.BIZ`, …) on 2026-10-20, and it is now in the SKILL.md city-prefix list. Beaver jobs coded `RCH.` are now wrong, both in ClickUp `projectID` + name and in the BusyBusy Project #. The RHC FY27 Beaver bids use `BVR.BIZ.<parent id>`. An older Markets Hierarchy export won't have parents like this, so always ask for the newest one from the group DM.

## 2026-10-15 — Standing: Project IDs must match Sage, and BusyBusy follows ClickUp
**Miss:** in the week after the 10/08 accounting meeting, new jobs came through with no `projectID`, with codes only in the task name, or with `STG.` prefixes (e.g. `STG.BIZ.7039`). accounting found BusyBusy projects missing `Project #` and still on STG while preparing job costing.
**Check now:** see the SKILL.md "Project ID matches Sage" bullet. Validate against the newest Markets Hierarchy export from the group DM, otherwise against the city-prefix list plus a question to Accounting. Treat any ClickUp ID error as a BusyBusy error too, and ask for both to be fixed. Corrections go to the engineering manager directly, not to the group DM. Build Conduit Projects tasks are the usual offenders: they carry no `projectID` value, and `Location` is left on STG.

## 2026-10-14 — Standing: shared backbone stays at full cost in every bid, with a "can be shared" caption
**Miss:** the 10/14 drafts asked the designer to split the Canyon View HS trunk out of SWUH Cedar City as a shared midmile, the way another designer split the Beaver midmile (plan 2432) 50/50. Engineering manager: if we split the cost and then only build one, we've underbid.
**Check now:** when two or more bids use the same backbone or midmile, **each bid carries the full cost**. The caption must say the backbone cost can be shared if we build both, ideally with the incremental figure. That makes it an incentive to do both and covers us if we only do one. Flag a bid that **splits or discounts** shared plant (50/50 shares, "only our half"). A bid that carries the full cost with no caption gets a caption ask only. This supersedes the 10/12 acceptance of the Beaver 50/50 split.

## 2026-10-14 — Standing: unconfirmed developer conduit must be walked or priced
**Miss:** 10/14 bids carried developer conduit as unpriced on assumption: 1289 S Interstate (574 ft "Unconfirmed DC"), Innovative Concrete (245 ft), Bear Lake RV (103 ft), Hyatt House (137 ft "Future DC") and Bloomington Dental (55 ft). The draft treated "state the assumption on the quote" as acceptable. Engineering manager: no.
**Check now:** unpriced DC (no template, `Developer Conduit` / `Unconfirmed DC` / `Future DC`) is only acceptable when a **walk** confirms it, i.e. the walker has posted that the DC is there and good. Otherwise:
- **Drop in the bucket:** have the designer **add the placement cost to the bid** rather than send someone to walk it. Price it at the drill rate for an existing site, or the trench rate for open ground or new construction. If the DC exists, the cost becomes margin.
- **Big relative to the bid:** it needs a walk before the quote goes out. Examples: 1289 S Interstate, ~$11.4k on a $7.3k bid; Innovative Concrete, ~$4.9k on $2k.
A quote caption saying "assumes customer DC" does not satisfy this.

## 2026-10-14 — Hyatt House: SH003-005 conduit near McDonald's is full
**Fact (engineering manager):** Hyatt House and Hyatt Place feed off existing plant. The conduit near McDonald's that the SH003-005 cable uses can't take more fiber. Any job fed through that path has to fit within the existing cable's strands, so the ask is to **confirm free strands/ports**, not to add cable. Don't read an archived-plan XC near SH005 (plan 1199 Black Bear) as "unbuilt feed" here.

## 2026-10-14 — Bloomington Dental / INDATEL Walmart: Vetro lags the field route
**Fact (engineering manager):** plan 1717 (INDATEL Walmart) isn't done, and Vetro doesn't match the route being built. Bids tying into 1717 (Bloomington Dental BR111) need the designer to get the current route from the construction lead and re-check the tie-in, not just a "depends on 1717" caption.

## 2026-10-14 — Standing: existing conduit comes off the PET only when GO Fiber placed it
**Miss:** on 10/12 Pointe West (IIW-7038) the QA flagged ~$6.0k of 2023 open-trench conduit as "existing conduit priced as new". The designer declined because InfoWest pulled that conduit, and the engineering manager confirmed on 2026-10-14 that the designer is right. This settles the open question from the 10/05 designer-response sweep ("designers keep existing plant in on purpose").
**Check now:** before flagging existing conduit as priced-as-new, find out **who placed it**.
- **GO Fiber / developer-placed** conduit (dropped into the open trench by the developer side) comes off the PET. Flag it if it's priced.
- **InfoWest-placed** conduit (our crews, our cost, even years earlier) **stays in the PET** as the job's own cost. Don't flag it.
- If you can't tell who placed it, ask once as a Check. Don't assume it's an error.
This narrows the "Existing conduit mapped from construction redlines" entry below and the Dairy Glen 9/21 precedent.

## 2026-10-08 — Standing: how a PET has to be posted (engineering's commitments to finance)
**Miss:** finance (accounting, Project Scorecard PET Data tab) pulls PETs from ClickUp and couldn't tell HLD from LLD, versions from options, or final from preliminary. A blind test of the pet-lookup skill found raw Vetro exports posted as PETs (Willa Haven LLD midmile: 10% contingency, no Admin & PM, formulas never calculated), PETs living only on the parent task, midmile PETs repeating the main build's homes (Mangata HLD midmile 161 = Phase 1-5's 161; Willa Haven midmile counted its 62 internal homes again), and same-name files that were really different options (Scenic Point, Sedero). These rules were set by the engineering manager 2026-10-08 and are written up in the PET guide for accounting (ask the engineering manager for it).
**Check now**, at every stage:
- **File name** starts `PET - HLD - <Preliminary|Feasibility|Final> - [job] - [option] - [date].xlsx` or `PET - LLD - [job] - [component] - [date].xlsx`. It must start with "PET", or the finance weekly search won't find it. A Vetro default name (`PET__<project>__<plan>.xlsx`) means the file was never renamed or tagged. The option or component names the piece ("Aerial", "Underground", "Midmile", "UDOT Cutover").
- **Proper subtask.** The PET is attached to the "Bid for ..." (HLD) or "Engineering for ..." (LLD) subtask. A PET only on the parent task means the design isn't complete. Parent copies are reference only.
- **Finished PET.** 20% contingency plus 15% Admin & PM, and values that calculated (open it with cached values; blank cells mean the formulas never ran). A "10% Contingency" line with no Admin row is a raw Vetro export: **Confirm** flag, and it gets re-posted.
- **Passings reported separately.** A midmile/feed PET counts only the homes the main build PET doesn't. Split it as internal vs external if needed. A midmile whose passings equal or include the main build's is a **Confirm** flag, because finance will double-count it. This extends the 2026-09-29 passings entry.
- **Posted with a caption.** The comment posted with the file says what it is: which option or component, and whether it replaces an earlier file. Same-name files are told apart only by their caption.
- **One current PET per component on Engineering.** If the old file is still attached, the caption on the new one says it replaces it.
- **Preliminary and Feasibility PETs are never used to contract.** A bid going to the customer needs a Final.
**Severity:** announced in #team-engineer on 2026-10-08, effective **Monday 2026-10-12**. PETs posted on or after 10/12 get **flag rows** for every item above. PETs posted before then: naming, captions and subtask placement are heads-up lines only ("older PETs stay as they are"). Unfinished PETs and double-counted passings are wrong numbers, so they're flag rows at any date.

## 2026-10-05 — Standing: drops terminate on SL / NID / XC only; NID is 1 in, 1 out
**Miss:** the 10/05 UETN pass cleared four plans whose drop started directly on a splice closure: Valley Academy UG (DR-00026414 on VA008), Bloomington Hills (DR-00031908 on SC-00004546, an OFDC A-4 clamshell drawn on the Splice Closure layer), Canyon View (DR-00026257 on SC-00003926) and Beaver UG (DR-Beaver High School on SC-00004544).
**Check now:** set by the engineering manager 2026-10-05.
- **Both ends of every Drop (layer 17) land on a Service Location (26), NID (96) or Cross Connect (9)**, within 1 ft (the drop-audit CONNECT_TOL). Check cross connects in other plans too, since a drop can start on an existing XC. Anything else under the end (splice closure, vault, MST, junction, nothing) is a flag. Give the drop ID, which end, and what it sits on.
- **A NID carries at most one line in and one drop out.** Count line ends (layers 14, 101, 17) on each NID. More than two, or two drops leaving toward different locations, is a flag: the NID is being used as a splitter.
- The usual fix is a cross connect (clamshell) where the drop leaves the distribution. A clamshell drawn on the Splice Closure layer gets moved to the Cross Connect layer. Flag these even when the cost is under the materiality threshold, since this is a design rule and not a pricing question.
- A NID with no lines on it is a stray. Mention it once, since it may still be priced.
- Method: for each drop endpoint, look for a layer 26/96 point in the plan, or a layer-9 point in any plan, within 1 ft. Then count line ends on each NID.

## 2026-09-29 — Standing: residential and commercial passings are mandatory
**Miss:** passings weren't a required field, so bids could post without them. Starting 2026-09-29 they're required.
**Where:** `Plan Estimate` sheet, top left: **C4** `Residences Passed`, **C5** `Businesses Passed`, **C6** `Addresses Passed` (the sum, which feeds the column-H `Per Address Passed ($)` figures). Checked 2026-09-29 against four PETs on Drive; all four use this layout.
**Check now:** at every stage (Feasibility, HLD, LLD), read C4 and C5 and check them against the Vetro plan's service locations, split residential vs commercial (see the ONT entry below). The template fills both cells with **0 by default**, so a 0 can't be told apart from "never filled in":
- **Both 0, or C6 empty** → **Confirm** flag. Column H shows `N/A`/0, which is the tell.
- **One count 0 while the plan has that type** → **Confirm** flag. Example: B9-018 *Hurricane Industrial* has 16 residences and 0 businesses. Check whether the plan really has no commercial locations.
- **Count doesn't match the plan's service locations** → flag with both numbers.
- **Midmile/backbone jobs that truly pass nothing** → 0/0 may be correct. Mark it **Check** and ask; don't auto-flag it. This overrides two older entries: the bid-stage entry's "custom fields are satisfied by a PET being posted," and the no-training rule. The engineering manager made passings mandatory, so a missing count is a real flag, not a process nitpick.

## Standing — ONT by customer type: commercial = 1100G, residential = U4XG
**Miss:** 2026-09-28 batch flagged Zao's 1100G as the odd one out against Point S / Bridger Hall's U4XG — backwards.
**Check now:** commercial (BIZ, incl. UETN schools) service locations get the **Calix 1100G**; residential gets the **U4XG**. A commercial job carrying a U4XG is the finding (small $, but it's the wrong device installed).

## Standing — Developer conduit: the walker certifies it in the notes; no re-walk to prove it
**Miss:** on Zao's (2026-09-28) the draft asked to rod/mandrel developer conduit before the pull because the walk notes didn't say it was proven.
**Check now:** if a job was walked, the ask is for the walker to **post that the conduit should be good**, not a re-walk. Going forward the walker states in the walk notes whether the conduit looks good. Developer plans already used successfully on the site count as evidence.

## 2026-09-28 — Westview & South Mtn: the 9/16 "no PET" finding was wrong
The PET had been on Engineering subtask IIW-6339 since 8/20. The "midmile still needs a PET" rule below stands; the job example doesn't. Search every subtask (Engineering, MidMile Engineering, Bid) before calling a PET missing.

## Standing — Tone of the delivered post: warm and constructive, not an audit finding
**Miss:** the first Sage Views ClickUp draft read as a findings table — a numbered list of the designer's mistakes, posted somewhere the whole team can see. Engineering manager: "this seems like I'm publicly highlighting mistakes."
**Check now:** the ClickUp comment gets the SAME warmth as the Slack DM. Concretely: open by name and lead with what's genuinely good in the plan (name the specific things that reconciled — footage, contingency/Admin, ONT counts, conduit-vs-placement), then frame the redlines as "a few things to pick up before we call it final" in a plain bulleted list, not a numbered defect register. Write next-time guidance as guidance ("worth knowing for next time"), not correction. When the corrected number goes over contract, say plainly that it isn't something the designer did wrong and that surfacing it now beats finding it at invoicing — "I'd rather we get ahead of it together." Close with thanks. **The substance does not soften** — every redline and every dollar figure stays exactly as found; only the framing changes.

## Standing — Every delivered pass ends with the Vetro lifecycle move
**Check now:** close both the ClickUp comment and the Slack DM with a line telling the designer that once the redlines are updated, they move the plan into the market's **Engineering/Engineered** project in Vetro (`St. George (SGU) 2 Engineered` 70, `Cedar City (CDC) 2 Engineered` 73, `Hurricane (HUR) 2 Engineered` 74, `Richfield (RCH) 2 Engineered` 71 — out of the matching `… 1 Pre-Engineering` project; names changed 2026-12-01, IDs did not). This is standard on every pass, not a per-job ask.

## Standing, CLOSED 2026-11-19 — No engineering training has happened yet: don't flag process/selection items against designers
**Miss:** on Sage Views (IIW-6625) opened flag rows against the designer for drop duct, the molding→EMT method change, labor-vs-material selection mismatches (clamshell/showme/NID/splitter), a missing permit follow-up subtask, and architecture drift from the signed design. Engineering manager: "there hasn't been an engineering training yet" — pull all of those back.
**Closed 2026-11-19: the training has run.** Follow-up subtasks, the 2026-11-18 entries, legacy-collection pricing and template-selection hygiene are flags now (SKILL.md, "The engineering training has run"). One part survives: deviation from a signed design where the designer was told to change it is still not a designer miss. The text below is history, kept so the Sage Views rows make sense.
**Check then (history):** until the engineering training had run, the review reported **numbers that are wrong and things that need a decision**, not adherence to checklist process the designers have never been taught. Specifically do NOT flag: follow-up subtasks, labor/material template-selection hygiene, deviation from the signed design where the designer was told to change it, or anything that reads as a process violation. Route those to the engineering manager/PM as actions, or leave them out. What still belongs in the table: missing or over-applied cost lines, internal inconsistencies, and contract-variance.

## Standing — Sage Views facts that generalize
**Drop duct on MDUs:** conduit gets trenched whether or not units sign up — an MDU PET with no Drop Duct line is not a gap.
**Service Location install labor:** `On Site Install CPC` ($205 legacy) or `On Site Install (EMT) CPC` ($310 legacy) must be on every service location. The **(EMT)** variant bundles the EMT — when it's used, do NOT also price the mapped EMT feature. Preferred going forward because it removes the double-count question. EMT Install at $2.50/ft is light (legacy capture itself notes "raw estimate not supported by data"; 2026 Q3 = $3.65/ft).
**Splitters vs circuits:** more splitters priced than the circuits use is a **pricing** defect to correct, not a signal that more circuits are needed. Check the splitter count in materials/labor against the splitters actually appearing in the circuit reports.

## 2026-09-16 — Westview & South Mtn to Hwy 91 (CDC.MIDMILE.6310): midmile still needs a PET
**Miss:** asked whether backbone/midmile builds intentionally skip the PET. They do not.
**Check now:** a **midmile / backbone** build needs a PET like any other job. If IIW-#### is a Fiber Build in Backbone Builds and no PET is attached to the Engineering subtask, that is a real flag, not a convention. Everything else on that job reconciled off the Vetro plan alone — footage, vault and closure counts, drill vs trench split — so the absence of a PET is the finding, not a blocker to reporting the rest.

## 2026-09-16 — Westview & South Mtn (CDC.MIDMILE.6310): more findings that are NOT flags
**Miss:** opened four flag rows the engineering manager struck: (a) construction status running ahead of an open Engineering subtask and open Permitting subtask; (b) task past due and ~3 weeks stale; (c) plan `phase_id` null where sibling plans are phase 1 Design; (d) Vetro Link custom field blank on a build in construction.
**Check now:** none of these are flags. Construction **normally** runs ahead of the engineering and permitting subtasks closing — the gates are not sequential in practice. Task age/due date and plan-level metadata (`phase_id`, Vetro Link, other empty build custom fields) are not the reviewer's business. Extends the "cosmetic findings" list below: keep the table to things that change the number, the materials, or the build.

## 2026-09-16 — Westview & South Mtn (CDC.MIDMILE.6310): template splits go to the designer as a check
**Miss:** framed a labor-template split across three otherwise-identical backbone segments (`labor_template_id` 46 on one, 35 on the other two) as a defect to rank.
**Check now:** when sibling features on one layer carry **different material or labor templates**, don't adjudicate which is right — hand it to the designer as an explicit "confirm materials and labor match across all of these" item. Same for an attribute filled on some siblings and blank on others (e.g. `Backbone_or_Distribution`): it corroborates that one feature was drawn or copied separately, and goes to the designer as a check, not a verdict.

## Standing — Head-end/cabinet equipment is out of the PET by design; confirm the E7 card with the CTO instead
**Miss:** on Industrial Brush (SGU.BIZ.6153) the splice plan's "add e7 at FPICAB / add PPA at FPICAB" was ranked as the top finding — an unpriced material gap. It isn't. **Cabinets, E7s, PPAs and any head-end or cabinet equipment are intentionally excluded from the PET**, same as the Cabinet layer.
**Check now:** never flag head-end/cabinet gear as a PET omission. Instead, when a plan references a **new cabinet or new E7**, the designer must **confirm the planned E7 and its card size with the CTO and record that confirmation in ClickUp** (comment on the Engineering subtask). Absence of that confirmation IS the flag; absence of the cost is not. Extends the Cabinet-layer entry below.

## Standing — Drop duct is curb-to-home; the drop itself runs to the nearest XC
**Miss:** flagged drop run 8,877 ft against drop duct 2,499 ft across 88 drops as ~6,400 ft of unpriced drop path (IIW-3626).
**Check now:** **Drop Duct** covers only curb-to-home. The **Drop** runs all the way back to the closest cross connect, which can be down the street, through the shared duct network. A drop run several times its drop-duct length is correct by design — don't reconcile the two.

## Standing — Existing conduit mapped from construction redlines
**Miss:** flagged 2,683 ft of conduit carrying material but no trench/bore labor as a ~$46k understatement (IIW-3626). It was existing conduit mapped from construction redlines and walked (no photos taken).
**Check now:** before flagging conduit-without-placement-labor, look for a **Historic Reference** task for the property (conduit map PDF, DWG, crew-logged footage — e.g. INFRA-22181 for Twin Lakes) and ask whether the segments are existing. If they are, the only residue is the new-conduit **material** priced on an existing path (pennies/ft — mention once, don't rank it). Do reconcile documented existing footage against the unpriced footage and flag only the unexplained remainder.

## Standing — Bid-stage scope: process artifacts that are NOT required yet
**Miss:** opened flag rows on IIW-3626 for absent follow-up subtasks (conduit/pole/permit/private-property), an empty Planner-notes subtask, and blank PET Total / Cost per Passing / projectID custom fields.
**Check now:** follow-up subtasks **are** required at bid stage since the training (2026-11-19): a dependency found at bid gets its subtask then, and a missing one is a Confirm (SKILL.md follow-up-subtask bullet). The pre-training "bid only" leniency is history. A planner-notes subtask is not needed on every job. Custom fields are satisfied by **a PET being posted**; blank PET Total/Cost per Passing/projectID is not a flag. **Exception (2026-09-29):** residential and commercial passings are mandatory; see the entry at the top. **And Project ID (2026-10-08):** a blank or wrong `projectID` is a flag on jobs created from that date; see the SKILL.md "Project ID matches Sage" bullet. Scope narrative living in the subtask rather than the parent is a note at most.

## Standing — The Service Location per-door price covers Drop, Drop Duct AND NID
**Miss:** on Crimson Trails (WAS.CRTL) opened a top flag that Drop (224 features / 15,272 ft), Drop Duct (112 / 2,575 ft) and NID (224) carried **no** labor or material line anywhere in the PET.
**Check now:** that is correct by design for every On Curb and On Site package (corrected 2026-12-09: On Curb Fixed and On Site also include the drop path and take no drop duct line; SKILL.md, "Service location pricing"). `Service Location — On Curb Variable Install (Trench) CPC` is an **averaged per-door price assuming trenching**, and it absorbs the drop, the drop duct and the NIDs. Those three layers carry no template and should show nothing in the PET — not in `Plan Estimate` and not in the Raw sheets. Do not flag them as unpriced, and do not reconcile drop footage against anything. Corollary: if a NID or Drop line ever *does* appear in a PET, that is the defect — it double-costs against the grouped price and must be removed.

## Standing — Circuit count rule: 1 in Vetro per 2/ splitter, 1 posted in ClickUp per primary
**Miss:** flagged "only 1 circuit report for 16 splitters" against Submission 5.1 as if one circuit per splitter were required.
**Check now (standard set 2026-09-21):** the bigger the job, the fewer circuits are needed. Identify splitters by their ID prefix, not by ratio or position:
- **Vetro must hold 1 circuit for every splitter whose ID starts `2/`** (secondary). Count `2/` IDs in the splitter layer, count circuits in Vetro, they must match.
- **ClickUp only needs 1 posted circuit for every splitter whose ID starts `P/`** (primary). A posted circuit must be a *primary's* circuit, not a secondary's and not a service address.
- **Minimum one posted circuit per job**, regardless of splitter count. A job with no `P/` splitter (single-splitter or direct-fed design) still posts one circuit. Zero posted circuits is always a flag.
- **Any irregular circuit path must also be posted in ClickUp**, on top of the per-primary set. Irregular means the path deviates from the plain cab → P/ → 2/ → service run: a splitter fed from a different cab or cross connect than its neighbors, a pass-through or express fiber, a split feeding two cross connects, a loop or ring, or anything hand-drawn to get around a physical obstacle. If you can't tell the path from the posted circuits, ask for it rather than assuming it's regular.

Crimson Trails as the worked example: 14x `2/` 1:8 at the cross connects and 2x `P/` 1:12 off the RCT cab, so 14 in Vetro and 2 posted, plus any irregular paths. Count `2/` and `P/` separately before flagging a circuit-count defect.

## Standing — Joint trench is not a follow-up-subtask trigger
**Miss:** on Crimson Trails flagged the absence of a follow-up subtask for the developer joint-trench arrangement (`Crimson Trails Phase 1-2 JT.dwg`, Quality Excavation) under the "shared-trench arrangements" trigger.
**Check now:** a JT on a new-construction subdivision is just arranging the open trench so we can place conduit in it. **The cost is already on the conduit line** (Open Trench Duct) and no subtask is owed. Reserve the follow-up-subtask triggers for genuine outside-entity conduit deals, out-of-easement work, pole attachments and permits.

## Standing — Redline subtasks: the only thing that matters is conduit redlines vs stub-ups
**Miss:** flagged stale "Upload/Update Redlines" subtasks as a generic MV-3 process gap.
**Check now:** don't flag the subtask status. Flag the substance: **have conduit redlines come back, and do they show the conduit was dropped where we expected?** If there are no redlines, or they look questionable, the remedy is to **send the construction lead out to walk it and confirm the stub-ups are in the right spots** before construction commits. Write the flag that way.

## Standing — More cosmetic findings not worth a flag row
**Miss:** on Crimson Trails opened rows for blank `Construction Order` on Cross Connect Area polygons, and for 111 of 112 Service Locations having no address.
**Check now:** `Construction Order` on XC Areas is irrelevant — never flag it. Blank addresses on a **new-construction** plat are expected (the addresses do not exist yet) — disregard, even at LLD stage. See also the earlier cosmetic-findings entry.

## 2026-09-17 — Crimson Trails (WAS.CRTL): geometry flags must name locations, not counts
**Miss:** first pass reported "311 of 643 duct segments under 5 ft" — an over-broad threshold that swept in legitimate short bends and gave the designer nothing to act on.
**Check now:** use **sub-1 ft** as the degenerate-vertex threshold (matches the 1 ft CONNECT_TOL used by the drop endpoint audit), and report geometry defects as a **named list the designer can navigate**: feature `ID` (e.g. `DU-00028581`), lat/long, and a location description. Crimson Trails reduced to 11 duct features / 66 sub-1 ft segments, with one true 0.1 ft ghost feature to delete outright. A count alone is not actionable.

## 2026-09-08 — Twin Lakes HOA (STG.MDU.3626): pole owner token on the labor line
**Miss:** nearly reported the low pole cost as a make-ready pricing gap; the real defect was the **owner** on the labor selection — "Pole Make-Ready **RMP** CPP" x10 against a material line of "3 Hole Clamp Install - **City Owned**". These are City poles.
**Check now:** read the owner token in the pole **labor** description against the pole **material** description. A mismatch is a designer selection error worth flagging by itself (wrong attachment process downstream), separate from the make-ready cost gap — which is a pending estimator gap, not a designer miss.

## Standing — Close the pass: post the result to the designer in ClickUp
**Miss:** on IIW-6521 the review ended in chat; the designer had no record the bid had cleared Manager Verification.
**Check now:** a completed pass is delivered to **two** destinations, not one — a comment on the ClickUp **Bid subtask** *and* a Slack DM to the designer. "Draft a message to send to <designer> and post in ClickUp" means both; don't collapse it into the ClickUp post alone. Keep the DM short and link it to the ClickUp comment so the detail isn't duplicated. The ClickUp comment goes on the Bid subtask (where the designer posted the PET, screenshot, and construction notes) — not the parent task. Address the designer by name, state the outcome plainly ("reviewed, no redlines" or the redlines themselves), and list what was actually verified — footage/plan reconciliation, templates assigned, contingency + Admin/PM, totals — so it reads as a real review rather than a rubber stamp. Don't assign the comment when no action is needed from the designer. Cleared items from the flag pass do not belong in the post.

## Standing — Aerial runs: riser + vault IS the standard (not a missing-conduit defect)
**Miss:** flagged an Aerial Riser + Vault with no conduit/trench/bore as an internal inconsistency (IIW-6521).
**Check now:** InfoWest does **not** place aerial splice closures — for aerial runs the cable comes down a riser into a vault (too many property owners/jurisdictions won't allow aerial closures). Riser + vault + zero conduit on an all-aerial plan is correct by design. Do not flag it, and do not infer a missing underground segment from it.

## Standing — Strand may run past the last cable attachment (anchor placement)
**Miss:** flagged ~142 ft of strand and the end pole sitting south of the last cable attachment as trimmable scope (IIW-6521).
**Check now:** strand routinely extends beyond the last attachment to reach a **suitable anchor location**. Surplus strand past the final cable tie-off is expected, not waste. Don't price it as a saving.

## Standing — Commercial bid flow + "rejected" Security subtask are both normal
**Miss:** flagged (a) a commercial bid advancing to *Bid Ready for Customer* off the Initial Bid with no Final Bid/Manager Verification, and (b) a Security subtask in `rejected` status (IIW-6521).
**Check now:** on **commercial** jobs, going customer-ready from the Initial Bid is fine — don't treat the Final Bid → Manager Verification gate as mandatory there. A Security subtask in `rejected` is the **designed outcome** and means the process ran; it is not a missing review. Neither is a flag.

## Standing — Known pending estimator gaps: name them as context, never as designer misses
**Miss:** three of the top flags on IIW-6521 (unpriced existing-closure tie-in splice, absent mobilization/TCP allowance, RMP pole-attachment & utility make-ready cost) were written as findings against the designer's bid. All three are **known gaps the engineering manager is still working through — not yet introduced as standards.**
**Check now:** these three are not yet standard, so a PET that omits them is not defective. If they're material to a job, mention them once as *known estimator gaps, owner the engineering manager* — do not bill them to the designer or rank them as top findings. Re-check whether they've become standard before flagging. Supersedes the framing in the Fire Station #5 / AFCU and small-job fixed-cost entries below.

## Standing — Cosmetic findings not worth a flag row
**Miss:** padded a 13-row flag table on IIW-6521 with items the engineering manager explicitly does not care about, burying the four that mattered.
**Check now:** do **not** open flag rows for: the PET per-mile column's mixed denominators (`G4=F4/C9` vs `G5=F5/C8` — inaccurate, nobody uses it); inconsistent `status_id` across features in a bid plan; features missing an `ID`; stray ID prefixes; BIZ-vs-residences classification mismatch; empty `Fiber Technology`. Sub-5 ft "degenerate" vertices are worth a one-line mention at most (they were checked and fine on IIW-6521). Anything deferred to the **engineering phase** — served-parcel/address confirmation, Vetro labeling, splitter-port and planned-drop attributes — is out of scope at bid stage; don't raise it. Keep the table to findings that change the number or the commitment.

## Standing — Cabinet layer is unpriced (by design)
**Miss:** cabinets/hubs show $0 in every PET; readers assume it's an error or, worse, assume the bid covers it.
**Check now:** if the plan contains a Cabinet (Vetro layer 43), state explicitly that cabinet cost is handled separately by the CTO/tower crew and is not in the PET. Not a sheet defect.

## 2026-07-30 — AFCU (SGU.BIZ.74): PET-version baseline
**Miss:** variance was computed against a smaller engineering PET ($1,361) instead of the signed-contract PET ($2,453) — "243% over" was an artifact of the wrong baseline.
**Check now:** confirm WHICH PET is the baseline before any plan-vs-actual statement. The signed-contract PET is the reference. If multiple PET versions exist on the task, say so.

## 2026-07-30 — Pecan (SGU.MDU.PEC): under-scoped bid
**Miss:** bid signed on an under-scoped design — unapproved equipment substitution (outdoor ONT over existing Cat5 instead of fiber-to-unit) and ~$500 of common-space power omitted (real cost ~$3k+ subbed); job re-engineered last minute.
**Check now:** on MDU bids, verify the connection technology per unit is the approved standard (not a substitution nobody signed off), and that common-space power provisioning appears in the costs.

## 2026-07-16 — BIZ73: PET scope vs actual plan
**Miss:** PET was built on a ~1,458 ft scope; the actual build was 3,025 ft — the PET never matched the plan it supposedly priced.
**Check now:** reconcile PET footage/counts against the Vetro plan (plan details give feature counts; footage from the design). A PET that doesn't match its plan invalidates every downstream comparison.

## 2026-07 — post-mortems (both batches): small-job fixed costs
**Miss:** small and pole-heavy jobs ran ~2–3x the model on man-hours across every crew — mobilization, travel, setup, return trips, TCP dominate and the linear per-ft model doesn't carry them.
**Check now:** on small jobs (short footage, pole-heavy aerial, multi-visit), flag that the per-ft PET likely understates labor; look for a mobilization/TCP allowance or say it's absent.

## 2026-07-29 — Fire Station #5 / AFCU: mid-mile tie-in splice
**Miss:** ring-cut / mid-mile tie-in splice work at an existing closure had no home in the per-job PET (Fire: ~40 h of splice hours with nothing priced against them).
**Check now:** if the feed requires entering an existing closure (tie-in rather than new terminal), check a Service Tie-In splice line is priced (Service Tie-In selections exist in the estimator, but as of 2026-09-08 this is **not yet a standard** — see the pending-estimator-gaps entry above before flagging).

## 2026-07-29 — PEC: drill pricing
**Miss:** reworked speed-derived drill rate ($2.75/ft) was ~19% of actual (~$13.6/ft); legacy $14.40/ft was right all along.
**Check now:** drill/bore lines priced far below ~$14/ft are suspect. (Estimator fixed 2026-07-30 to ~$14/ft; older PETs may still carry the low rate.)

## Standing — logged hours are unreliable for calibration
**Miss:** post-job "actuals" both under-log (BIZ73/81) and over-/mis-log (AFCU splice hours tagged from other jobs).
**Check now:** don't treat ClickUp logged hours as ground truth in plan-vs-actual arguments without sanity checks (completion comments, who was on site, the crew schedule). Frame anomalies as data-quality questions, not accusations.

## 2026-09-16 — Industrial Brush (SGU.BIZ.6153): conduit label numbers are COUNTS, not diameters
**Miss:** read Vetro conduit labels `3" Drilled` / `2" Drilled` / `1" Trench` as conduit **diameters** and flagged the PET's uniform `IT00984 1.25" Conduit CPP` as a size mismatch worth ~$1-2k. The numbers are **conduit counts**; InfoWest uses 1.25" throughout.
**Check now:** treat a bare number on a conduit label as a duct **count**. Two consequences: (a) never flag it as a diameter/material mismatch, and (b) if the count is >1, check the conduit **material quantity** — the estimator prices one conduit's footage per segment, so a 3-count run needs ~3x the material feet. Also flag the label itself as ambiguous (reads like a size) and any count that disagrees between the drill map and the plan view.

## 2026-09-16 — Industrial Brush (SGU.BIZ.6153): Open Trench Duct is not a standard placement here
**Miss:** flagged 160.43 ft of `Open Trench Duct CPP` only for having no conduit material assigned (~$45). The real answer: **there should be no open-trench conduit on that plan at all** — the labor line itself was the error.
**Check now:** when `Open Trench Duct CPP` appears, don't just reconcile its material — ask whether open trench belongs on the job at all. A duct segment with placement labor but zero conduit material is a strong tell that the segment's placement type is simply wrong in Vetro.

## 2026-09-16 — Industrial Brush (SGU.BIZ.6153): drop building-entry details belong to the planner walk
**Miss:** framed "312.52 ft of drop run with no Drop Duct line" as a possible missing cost.
**Check now:** building entry / curb-to-home path is a **planner walk** item, not a PET arithmetic item. The redline is "confirm it's included in the planner walk, or have it walked" — addressed to the designer, not priced.
