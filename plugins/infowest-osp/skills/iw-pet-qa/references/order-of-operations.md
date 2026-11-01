# Construction / Splice Order of Operations sheet

Set by the engineering manager 2026-10-14. Every PET-QA pass on an **LLD** job produces, or checks, a sheet in the splicing lead's layout. Changed 2026-10-14 to every LLD job, with no service-location minimum. Feasibility and HLD passes skip it entirely: no sheet, no flags, no note. The splicing lead's per-job tracker is "CONSTRUCTION /SPLICE ORDER OF OPERATIONS", Drive id `10toZpzxsMSnbFP5x0qayV71rHT7OWGZzX6fgLkjDLIs`. It lists ducts, vaults/handholes, cables and enclosures from the feed out to the end points, with the P/ splice closure branch first. The first one built was Rio Virgin Micro Trench, Vetro plan 2257, Drive id `12ibhSU_FirKPGyvTD0y65WGaBM9J7D1u6pYdKL9DgpQ`.

Never write into the splicing lead's own sheet. Each job gets its own spreadsheet.

## Generator

`scripts/build_oo.py`, read-only against Vetro:

```bash
python -I build_oo.py <plan_id> <out_dir>                      # build
python -I build_oo.py <plan_id> <out_dir> --diff <sheet.json>   # redline check
```

Build mode writes `oo_<plan>.json` with these keys:
- `gate`
- `title`: `<PLAN NAME> (VETRO <id>) - CONSTRUCTION / SPLICE ORDER OF OPERATIONS`
- `tab`
- `format_requests`: Sheets batchUpdate requests. They target sheetId 0, the first tab of a new spreadsheet.
- `value_blocks`: one `{range, values}` per column group.

The generator encodes these rules, so don't redo them by hand:
- **Feeds** are the closures the plan's cables land on that live in another plan (existing plant). P/ closures go first. If there are none, an in-plan cabinet is the feed: some designers feed closures straight from the cabinet with cables and pigtails, e.g. Richfield Phase 1 A. Failing that, the plan's own P/ closures are the feeds.
- **Stacked copies:** a plan copied from part of another plan has closures sitting on top of the other plan's copies. A cable end snaps to this plan's closure when one is within 1 ft, and only then to the nearest. Without that, the other plan's copies win ties, the gate reports cross connects with no cable, and every row comes out SPLICE ONLY.
- **Walk order:** depth-first from each feed, one enclosure per row next to the cable that feeds it.
- **Grouping:** vaults, handholes and ducts sit under their nearest enclosure, nearest first.
- **Ducts:** Vetro Build splits a duct into segments that share one ID, so each duct is listed once.
- **Enclosure columns:** feeds and a head-end cabinet are SPLICE ONLY, in-plan enclosures are NEW ENCSURE. The closure type maps to the splicing lead's dropdown. An unrecognised type is left blank and raised as a warning; a cabinet is left blank without one.
- **Cables:** backbone, distribution and pigtail (Vetro layer 16) cables are listed. Pigtails show as PIGTAIL in DISCRIPTION.
- **Status:** everything starts PENDING / PENDING CABLE. The Name "Existing" on a handhole does not mean installed: those were Vetro status Design.
- **Spellings:** dropdown values must keep the splicing lead's spellings exactly: NEW ENCSURE, DISCRIPTION, EXSISTING / NEW.

### Gate

The sheet is built only when `gate.ok` is true.
- **Not applicable:** the plan has no backbone or distribution cables, e.g. a drop-only job. Skip the sheet and say nothing.
- **Reasons that block it:**
  - a cable end not within 1 ft of a cross connect, splice closure or cabinet
  - a cable still carrying its auto ID (DIS-/BB-#####)
  - an unnumbered cross connect (`2/`)
  - a cross connect with no cable
  - no feed
  - enclosures not fed from any feed
- Each reason is a **Confirm** flag row. These are the same defects that break splicing and Validate & Build.
- **Warnings**, such as a name that doesn't match its endpoints, a loop, or an unrecognised closure type, are **Check** rows.

## Run it during an LLD pass

1. **Look for an existing sheet.** Search Drive for a title containing `(VETRO <plan_id>)` and `ORDER OF OPERATIONS`. Also check the subtask's comments for the link. If one exists, go to step 5. Never create a second sheet and never regenerate an existing one: crews and engineers edit these by hand, and a rebuild loses their statuses, footage and drum numbers.
2. **Run build mode.** If the gate passes, create the spreadsheet with Drive `create_file`:
   - title = `title`
   - `contentMimeType` `application/vnd.google-apps.spreadsheet`
   - `parentId` = `17oWzuC3sY4EaGAAnQ4SIAllKcoUoNZ9I`, the "Construction - Splice Order of Operations" folder in the engineering manager's Drive
3. **Fill it.**
   - Send `format_requests` in one `update_spreadsheet` call.
   - Send each `value_blocks` entry with `update_values`.
   - Spot-check A1:S7 with `get_values`.
   - Copying the splicing lead's TEMPLATE tab with `copy_sheet_to_another_spreadsheet` is refused by the auto-mode classifier, so don't try it. The format requests reproduce that tab.
4. **Share and post.**
   - **Link access:** the folder is set to "anyone with the link: Editor", and files created in it pick that up. Confirm with `get_file_permissions` that an `anyone` / `writer` permission is on the new file. If it isn't, say so in the report. The Drive connector can only share with a named email or group; it can't set link access itself.
   - **Comment:** post a comment on the "Engineering for ..." subtask, where the LLD PET lives. It holds the sheet link and one line, e.g. "Construction / splice order of operations (feed → end points). Anyone with the link can edit. Engineer: update this after any redline that changes cables or enclosures." The engineering manager set this posting as part of the run, so it doesn't need a separate OK.
5. **Re-check an existing sheet (redline check).**
   - Read `'<tab>'!A5:S2000` with `get_values` and save the result to a JSON file.
   - Run `--diff`. It lists, per column, IDs Vetro has that the sheet lacks (`add`) and IDs the sheet has that Vetro no longer does (`remove`), plus where each new enclosure belongs in feed order (`placement`).
   - If the diff is empty, say nothing.
   - If anything shows up, add a **Confirm** flag row: "Order of Operations out of date after redlines". Name the assignee engineer and list the add/remove/placement items. The engineer updates the sheet by hand, keeping existing statuses. Don't edit it yourself.
   - A rename shows up as one remove plus one add.
