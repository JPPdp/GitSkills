---
name: iw-pet-finalize
description: >-
  Get a raw Vetro Plan Estimate export ready to post to ClickUp as an InfoWest PET: add the
  Admin & PM 15% row, raise contingency to 20%, fill passings, add labor hours by crew
  (Construction / Drill / Splicers / Installers), name the file to the posting standard and
  verify it. Use whenever a designer hands over a raw PET or plan estimate export
  (`PET__<project>__<plan>.xlsx`) or says "finalize this PET", "get the PET ready to post",
  "add admin and contingency", "add labor hours to the PET", or asks whether a PET is
  post-ready. NOT for reviewing the design or bid itself (iw-pet-qa) or Vetro API mechanics
  (vetro-api).
---

# PET finalize — raw Vetro export to post-ready PET

A raw Vetro Plan Estimate is not a PET: it has 10% contingency, no Admin & PM row, passings of 0, no
cached values and a default file name. Finance pulls PETs straight from ClickUp, so every one of those
is a posting miss (rules set 2026-10-08, in effect since 2026-10-12). This skill turns the export into the
file that gets posted, in one step, and adds the labor hours that finance and the field schedule need.

Vetro cannot hold hours. Every dollar on a labor line is `crew-hours per unit × crew rate` from the Labor
Estimator, so the hours are a lookup on the template name. `scripts/labor_hours_rates.json` is that
lookup, version-stamped. It is generated from the Labor Estimator workbook outside this repo; the engineering
manager regenerates it when the estimator changes, so never hand-edit it.

## Inputs to collect before running

Ask for anything the user didn't give. Don't guess a stage or a code.

1. **The raw export**: a file path, or a Vetro plan id (the script fetches the estimate itself; needs
   `VETRO_API_TOKEN` in the environment or `~/.config/infowest/.env`).
2. **Stage**: `HLD` with `Preliminary`, `Feasibility` or `Final`, or `LLD` (signed job, detailed design).
   Preliminary and Feasibility PETs never go to contract; a quote needs a Final.
3. **Job name + project code** as on the parent ClickUp task, e.g. `Peach Spring Estates HUR.PEACH`.
   The code must be Sage-valid (city prefix such as `SGU`, never `STG`; see iw-pet-qa for the check).
4. **Option or component**: what this file prices ("Aerial", "Underground", "Midmile", "UDOT Cutover",
   "Internal", "Phase 2"). One PET per component.
5. **Passings**: residential and business counts, matching the plan's service locations by type. A
   midmile or feed PET counts only the homes the main build PET doesn't. The script prints a hint from
   the Service Location materials (U4XG = residential ONT, 1100G = commercial); use it to ask, not to decide.
6. **Replaces an earlier file?** Needed for the caption.
7. **Drop runs, when the PET has both a service-install line and a per-each drop-run line** (Underground /
   Aerial Fiber / Optitap Drop Run CPC). Since 2026-12-14 each drop alongside Install Standard / Above
   Standard carries its own drop-run line and hours (1.8 / 1.5 / 1.0 crew-hrs per drop, from the rates file),
   so the standard case needs nothing from the script. A drop-run line next to an On Curb or On Site package
   is a double count (the package covers the drop): send it back to the designer to remove before
   finalizing (iw-pet-qa, "Service location pricing"). Ask every time: "Are any of these drops abnormally
   long or odd enough to carry extra cost?" The standard answer is **no**. If **yes**, ask for the extra
   installer crew-hours in total for those drops and the reason, and pass `--drop-exception-hours N
   --drop-exception-note "why"`; the extra hours are added on top of each drop's standard hours and the
   override lands on the Labor Hours sheet with its basis. The hours are spread evenly over every per-each
   drop-run line on the PET, so if only some drops are abnormal, say which in the note. The designer then
   adds the exception price by hand to the drop-run line (template price + extra crew-hrs × the installer
   rate) before posting. `--check` warns when that line is $0, and when it carries $ asks you to confirm
   the exception price was added on top of the template price. Legacy drop-run lines (per-foot, or the
   pre-2026 per-each names) cannot carry the exception; the script refuses and says so.

## Run

```
python scripts/finalize_pet.py <plan_id | raw.xlsx> --residences N --businesses N \
    --out "PET - HLD - Final - <Job name + code> - <Option> - <YYYY-MM-DD>.xlsx"
python scripts/finalize_pet.py <plan_id | raw.xlsx> --residences N --businesses N \
    --out "PET - LLD - <Job name + code> - <Component> - <YYYY-MM-DD>.xlsx"
```

Needs `pip install openpyxl`. LibreOffice (`C:\Program Files\LibreOffice\program\soffice.exe`)
recalculates the output so the values are cached (it works while LibreOffice is open); without it the script says so, and the designer opens
the file in Excel and saves once before posting. The script is safe to re-run on a finished PET: it keeps
the cost summary and rebuilds the hours block. A drop-run exception lives in the flags, so a re-run of a
PET that carries one stops until you repeat `--drop-exception-hours N --drop-exception-note "why"`, or
pass `--drop-exception-hours 0` to remove it.

`python scripts/finalize_pet.py --check <pet.xlsx>` verifies any PET (exit 0 = post-ready), including that the
hours add up. NO RATE lines are a warning, not a failure: they don't stop posting. Use it when
someone asks whether a file is ready, and as the last step of a finalize. A PET finalized before the
J2:O11 block (2026-11-17) fails with "re-run finalize_pet.py": re-run it on that file, then check again.

## What the script adds

Plan Estimate sheet:
- E7 `Admin & PM Costs` = 15% of subtotal, E8 `20% Contingency`, E9 `Total with Contingency`.
- C4 / C5 passings from the flags.
- J1 rates version; J2:O11 **Labor Hours by Crew**: rows Construction (incl. 1-man tasks), Drill,
  Splicers, Installers, Contractor (no in-house hours), **Labor $ with no hours** (in-house lines that are
  priced but carry no hours, with the NO RATE count in the label), Total, With 20% contingency; columns
  crew-hrs, person-hrs, crew-days at 8 h, **Labor $** (crew rows count only lines that carry hours) and the
  implied **$ / person-hr**. A crew whose $/person-hr is far from the others, or a large no-hours $, is the
  gap to tell the engineering manager about.
- Labor table columns J Crew, K Crew-hrs, L Person-hrs, M $ / person-hr (reads "$ with no hours" on a priced
  line with none), N Rate key, O Confidence | hours basis: INDEX/MATCH formulas on the `Labor Hours` sheet, so
  an edited quantity or a copied row keeps correct hours. Lines Vetro labels twice (pull fiber, fiber blower:
  the export adds " (1)" to the second) and drop-duct lines whose Q4 and legacy templates share a name and a
  per-foot unit (Trench, Open Trench, Drill Drop Duct) are keyed on the template id in column C, not the label. Subtotal and
  Total Labor rows carry hour sums.

`Labor Hours` sheet: the rate table the formulas read (label, crew, unit, crew-hrs/unit, crew size,
confidence, basis), with the estimator version in B2.

Hours are raw crew-hours with no contingency, the same basis as the BEAD and Active Jobs capacity sheets.
On 2026 Q4 Labor lines the hours are the ones the template $ were built from. On pre-2026 (legacy) lines
they are not: the $ come from the old template price and the hours from the 2026 estimator, two models, so
their $ / person-hr will not match the Q4 rates. J1 says how many lines are legacy; tell the designer when
it is most of them. Legacy names are mapped line by line and say so in the basis column; a legacy per-foot
drop-run line carries 0 hours (use the Q4 per-each drop-run line instead; iw-pet-qa flags the per-foot one). The basis column
also carries the rate's confidence (Install Standard and Above Standard are "Med"; the On Curb and On Site
packages are "Study"): a PET whose hours sit mostly on low-confidence lines is worth saying so.

## Report back, then the designer posts

Give the designer, in this order:

1. The output path and the check result (PASS lines, or what failed).
2. The by-crew table from the check output (hours, labor $, $/person-hr) and the cost total. Name the
   "Labor $ with no hours" figure when it is more than a few percent of labor $: that is work the hours
   don't cover.
3. **NO RATE lines**, if any: name them and say the hours are short by those lines. Four Q4 lines are known
   to have no rate yet (Pothole under Curb, the three Coring-under-sidewalk lines); they go to the
   engineering manager, not the designer. A label that isn't in the rates file at all also goes to them.
4. **Where to post**: HLD on the **Bid for …** subtask, LLD on the **Engineering for …** subtask. A PET on
   the parent task only doesn't count. Don't name an unsigned bid LLD or put it on Engineering.
5. **A caption** to paste with the upload, built from the inputs:
   `PET - <stage> - <job + code> - <option/component>, <date>. Passings: <N> residential / <N> business
   (<what they cover, e.g. "internal only, midmile homes excluded">). Replaces <earlier file> | New.
   Labor hours by crew included (2026 Q4 Labor Estimator).` When a drop-run exception was declared, add
   one sentence: "Drop runs priced as an exception: <N> extra crew-hrs, <why>." Add the shared-backbone line when the
   option uses plant another bid also prices: "Backbone cost can be shared if both are built."

Do not upload to ClickUp or edit the task unless the user says to; the designer posts. If they ask you
to, attach the file to the named subtask with the caption as the comment and nothing else.

## Things that are not this skill's call

- Whether the design is right, footage reconciles, circuits are posted, dependency subtasks exist: iw-pet-qa.
- The hours rates themselves. The drill rate, splice bands and install times are the Labor Estimator's.
  If a number looks off, say so to the engineering manager; don't edit `labor_hours_rates.json` here.
- Cabinets: the estimator doesn't price the Vetro Cabinet layer, so a cabinet shows $0 and 0 hours by
  design; say "cabinet cost comes from the tower crew separately" rather than flagging it.
- Collection: PETs built on the legacy labor collection still finalize and get hours through the legacy
  map, but new bids should use the current `2026 Q4 Labor` collection once it is the Vetro default.
