---
name: iw-conduit-map
description: >-
  Turn a Rocky Mountain Power (RMP / PacifiCorp) design map, civil construction-drawing set, site plan or plat PDF into an InfoWest
  11x17 conduit map PDF (Dairy Glenn style) with footages, hubs, stub-ups, tie-in, match lines and
  APPROX. CONDUIT TOTAL, plus an AutoCAD DXF; then georeference a conduit-map DWG/DXF against county
  parcels into WGS84 shapefiles for Vetro import. Use whenever the user wants a conduit map, layout
  or footage for a subdivision phase ("make the map from this RMP plan"), or a drafting CAD drawing
  georeferenced, turned into shapefiles or put into Vetro; also for Southern Utah parcel, imagery
  and rock/plow soil-tier data. NOT for Vetro API work (vetro-api).
---

# InfoWest conduit map from an RMP / site-plan PDF

Produces the 11x17 InfoWest conduit map used for new-construction subdivisions (reference: Dairy Glenn Phase 3 and Phase 4, Enoch). Input is usually a Rocky Mountain Power (RMP / PacifiCorp) design map PDF, but any PDF drawing that shows lots, streets and the joint utility trench works (developer site plans, plats, other utility designs).

## 1. Gather inputs (ask only for what is missing)

- Source plan PDF(s). All pages.
- Project coordinates (lat, long) — cannot be read from the PDF.
- Project name (RMP plans only show the customer, e.g. "Example Dev LLC"), city, contact (default "---"), date (default today, M/D/YY).
- A previous InfoWest conduit map PDF if one exists for an earlier phase: needed to find the tie-in stub, and its embedded logo is the title-block logo (`pdfimages -png old_map.pdf logo` → the 1026x513 "InfoWest / The Internet People" image). If none is available, ask the user to attach the logo image.

## 2. Read the plan

1. Render every page: `pdftoppm -r 80 -png plan.pdf p` and look at them. Use 150-200 dpi crops for detail.
2. Get text positions: `pdftotext -bbox-layout plan.pdf bbox.html` (coordinates in PDF points, top-left origin). RMP equipment numbers (10, 20, 30... transformers; 12, 42, 44... pedestals) usually come through as text; lot labels and linework are often vector only — read those from the renders (point = pixel x 72 / dpi).
3. Scale: from the title block ("1\" = 100'") → `ft_per_pt = feet_per_inch / 72`. Check it before measuring: scale a lot the county parcels also show (a neighbouring recorded subdivision works when the phase isn't recorded yet) and compare width and depth. Aventura's 1" = 50' plan matched a county lot to within 1'. A miss of more than a few percent means the sheet was printed off-scale, so measure from the parcels instead.
4. Multi-page plans: put everything in one coordinate frame. Find an equipment number that appears on two pages and offset the second page by the difference in its y (and x if needed).
5. Note, in plan coordinates: street right-of-way lines, curbs, lot lines and lot numbers, the RMP joint trench / primary route (green or pink dashed line), each transformer and pedestal and which lot line it sits on, and the end of the previous phase.

**Civil construction-drawing sets** (no separate RMP design map; e.g. Indigo @ Firelight Phase 1) follow power the same way. The RMP layout is on the dry utility sheets: the power is pink or red, hexagon point numbers mark transformers, sec boxes and switchgear, and RMP CREW NOTES sit beside the title block. These sets are often scanned, with no text layer, multi-sheet and rotated, at 1"=30' with an overall 1"=150' plan. Read [references/construction-drawings.md](references/construction-drawings.md) before reading one. It covers putting every sheet in real-world coordinates from section monuments, the registration traps, and the georeferenced faded-aerial background.

## 3. Routing rules (how InfoWest lays out the conduit)

- New conduit follows the RMP joint trench on the **lot side** of the trench line, inside the 10' PUE. Draw the trench as a gold line for reference.
- **Hub** at every transformer location on the trench side, on the lot line. The circled number on a hub = number of conduits meeting there (chain in + chain out + one per lateral).
- **Stub-up "1"** at every pedestal:
  - pedestal on the trench side → stub at that lot line on the trench;
  - pedestal across the street → a straight crossing to the far frontage at that lot line. Measure the crossing (typically 60-70').
- Each stub gets its own home-run lateral from a hub, run parallel to the chain. Put crossing laterals closest to the trench line and the hub-to-hub chain outermost, so no conduit crosses another.
- **Group the lots in eights around one hub.** Fiber reaches these lots through a 1:8 splitter, so one splitter location serves up to 8 lots. Before routing laterals, split the phase's lots into clusters of 8 or fewer adjacent lots (both sides of the street count) and give each cluster one hub, the transformer hub nearest the cluster's middle. Run every stub in the cluster to that hub rather than to whichever hub is nearest, so the cluster's conduit converges on one spot that the drops can fan out from. A cluster whose laterals land on three different hubs needs three splitter locations or long drops. Label that spot **"HUB <RMP #>"** (or central), never "cross connect" or "XC": a transformer isn't a cross connect, and InfoWest picks cross connect locations only once the whole area is done. The hub-to-hub chain is unchanged by this. Break the rule only when it costs real conduit: a cluster of 9 or 10 is fine when the alternative is a crossing that wouldn't otherwise exist or laterals that run back past several lots (the 8-lot layout adding more than about 200 ft of conduit over the natural layout is "drastically more"; a percentage would scale with the plan, and an extra lateral costs the same on a big phase as a small one); a short cluster of 3 or 4 at the end of a phase is fine too, don't stretch it to reach 8. Say in the notes where you broke it and why.
- **Townhomes and other multi-unit buildings** (one meter bank per building instead of a pedestal per lot): give each building one stub-up on the power line at the middle of its frontage, fed only by its own **express conduit** back to its cluster's hub. Stubs can sit anywhere along the power trench, because RMP runs the power, shades it, and lets InfoWest lay conduit in before the full backfill. Count units, not buildings, toward the 8, using the RMP meter counts per transformer.
- The chain runs hub to hub and ties into the previous phase's existing stub (draw a short thin EXST conduit and a note "EXST. STUB - <PREVIOUS PHASE> - TIE IN"). Don't add new conduits to an existing stub unless told to.
- No previous phase: check Vetro for existing InfoWest plant (duct, backbone, vaults) near the phase edge where the RMP feed comes in. Use the vetro-api skill's read-only `vetro_query.py`, then `GET /v3/plans/{id}/details` for the plan and project names. Only **built** plant counts. A hit in a pre-engineering project (e.g. `Hurricane (HUR) 1 Pre-Engineering`), or in a plan still in the Design phase, doesn't exist yet, even when its duct says Construction Status "Installed". In that case stop the chain at the phase edge with "INFOWEST TIE-IN TBD" and name where the RMP primary continues. Tell the user what you found either way.
- The chain lands only at hubs. It passes building and lot stubs without stubbing up there, so each non-hub stub is a "1" fed by its own lateral or express conduit (Aventura review: a chain that stubbed up at every building read as a daisy-chained express).
- Pass-through hubs ("2") are fine where the chain meets a pedestal on the trench itself.
- Footages: measure each conduit on the plan along the trench, not along the offset line drawn to keep parallel conduits apart, and round each segment up to the next 10'. Cross-check chain segments against RMP crew-note primary footages (should agree within about 5%). The sheet total is "APPROX. CONDUIT TOTAL" = the sum of every new conduit, counting parallel conduits separately.
- Every lot in the phase must sit on a hub or stub lot line. Check the list before rendering.
- Use correct lot numbers on every lot (the Phase 3 sheet had copy-paste lot labels; don't repeat that).
- Stop at the last lot of the phase. If the RMP trench continues past it toward a future phase, run the chain along the trench to the last RMP point inside the phase and end it with a stub-up labelled "STUB UP - FUTURE PHASE n (RMP #)". Don't draw conduit past the phase line.

## 4. Sheets

- Split long runs into several sheets at a lot line where no lateral crosses the split. Each split is its own sheet with a full title block ("SHEET n OF N").
- Label the split "MATCH LINE 1 - SEE SHEET 2" at the bottom of sheet 1 and "MATCH LINE 1 - SEE SHEET 1" at the top of sheet 2 (MATCH LINE 2 for the next split, and so on). A phase that sprawls east-west can split side by side instead, using the sheet keys `match_left` / `match_right`.
- Every sheet shows the whole-project APPROX. CONDUIT TOTAL. No per-sheet totals; the split is only to make it easier to read in the field.
- Scale is NTS. The renderer uses one scale for all sheets.

## 5. Build and render

1. Write `layout.json` in plan coordinates (schema in the header of `scripts/render_conduit_map.py`): `sheets`, background `lines` (style `lot`, `curb`, or `trench`), `labels` (lot numbers, street names, notes), `conduits` (polyline, `ft`, label position and angle, `kind` new/exst) and `symbols` (hub/stub circles with their count). Generate it with a short Python script that computes positions and footages instead of typing coordinates by hand.
2. Run the bundled renderer: `python3 scripts/render_conduit_map.py layout.json "<Project> Conduit Map.pdf" logo.png` (needs `pip install reportlab`; the plan-reading steps need Poppler's `pdftoppm`/`pdftotext`/`pdfimages`, or PyMuPDF where Poppler isn't installed).
   - **Aerial background** (when the user asks for the map georeferenced, or "Esri faded behind it" to help crews find their spot): build plan coordinates as real feet from UTM, make one `scripts/basemap.py` image per sheet, and set it as the sheet's `basemap`. Fade the aerial to **25% strength** (the default). 55% and 35% were both too loud against the red conduit. Draw the plan's own linework on top in dark grey so lot lines, lot numbers and street names read, and label each hub and stub with its RMP point and lots ("SB 82  LOTS 10,11"), because plan lot numbers are small at sheet scale. The renderer prints the Esri imagery credit in the frame corner. `basemap.py` needs `pip install numpy scipy pyproj pillow`. Details are in references/construction-drawings.md.
3. Space parallel runs so a crew can follow each one at a glance. Pull laterals and express conduits well off the trench line (about 8 plan points), stagger runs that share a stretch so the longer one sits outside, ease each one into its hub circle, and put each stub circle on the end of its own line. Then a run that passes another building's stub visibly keeps going to the hub. This offset is drawing-only. Footage is still measured along the trench, and Vetro ducts stay on the trench line (section 7).
4. Verify: render the PDF to PNG and look at every sheet at 200 dpi. Fix overlapping footage labels (put first-lateral labels on the street side of the trench, chain and second-lateral labels on the lot side), check that the hub counts match the conduits drawn, that no cluster of lots on one hub exceeds 8 unless the notes say why, and that the printed total equals the sum of segments.
5. Deliver the PDF. Tell the user the assumptions: project name, tie-in point, where the run ends, crossing length, and that footages are scaled estimates to verify before a crew uses them.
6. **Cluster decisions write-up** (tuning aid while the 200 ft cutoff is being calibrated; expect this step to be dropped once it is). Deliver a short Markdown note alongside the PDF, `<Project> Cluster Decisions.md`, with one table of every cluster: cluster number, lots, hub (RMP equipment number and the lot line it sits on), sheet, lateral footage. Then a section for every place the 8-lot grouping was given up or exceeded: which lots, where on the plan (street, lot range, sheet, and the nearest RMP equipment number so the reader can find it), the footage the 8-lot layout would have added versus what was drawn, and which rule tipped it (new crossing, laterals running back past lots, end-of-phase remainder). Say "none" if the rule held everywhere. This is how the cutoff gets tuned, so keep the numbers, not just the verdict.
7. If they want to edit in AutoCAD, add `"ft_per_pt"` (from step 2.3) to layout.json and run `python3 scripts/layout_to_dxf.py layout.json "<Project> Conduit Map.dxf"` (needs `pip install ezdxf`) instead of hand-redrawing. It draws on `assets/infowest-start.dxf`, a DXF save of the drafters' `INFOWEST START FILE.dwt` (also in `assets/`), so conduit lands on the NEW/EXT CONDUIT layers with the CON linetype and the SHEET 1 title block and total are filled in. The title-block logo is an external image reference (`..\..\Docs\InfoWest_logo.jpg`) that doesn't ship, so the DXF opens with a missing-image frame: tell the user to re-path or re-attach the logo in AutoCAD's External References palette before plotting. The model is in real feet. SHEET 1's viewport frames the first sheet; tell the user to copy that layout in AutoCAD for each match-line sheet. If the drafters change the .dwt, re-save it as DXF (AutoCAD `DXFOUT`) over the bundled copy.

## 6. Georeference for Vetro

Conduit maps, whether drafted in AutoCAD by the drafting team or exported with `scripts/layout_to_dxf.py`, are in local CAD feet with no real-world CRS. Getting one into Vetro means solving a transform against county GIS, not tagging a CRS. Read [references/georeferencing.md](references/georeferencing.md) before running or writing any fitting code: setup on Windows and Linux/macOS, the full pipeline, and two failure modes that shipped wrong deliverables. County parcel, street, imagery, soils/rock and SDI endpoints are in [references/data-sources.md](references/data-sources.md).

1. **DWG → DXF**: AutoCAD LT's `accoreconsole` or ODA File Converter (QGIS/GDAL only reads R2000 DWG).
2. **DXF → raw shapefiles**: `ogr2ogr` split into lines and points, keeping `Layer` + `Text`. On Windows, `scripts/georef/run_dwg_to_shp.ps1` does steps 1–2.
3. **Georeference**: `scripts/georef/georef_fit.py [--county iron|sevier] --sub-code <CODE>` registers the closed lot boxes on `ADDRESS` against county lot boundaries (Washington parcels by SUB_CODE; Iron plat lots by the county's recorded plat name; Sevier by the state LIR layer's SUBDIV_NAME) (FFT search + ICP), scale locked to 1:1 feet (0.3048) unless `--free-scale`. Geometry to geometry only: never match lot labels to county LOT numbers. Main-road maps and 2-control-point fits still need per-job scripting from the reference.
4. **Output & verify**: WGS84 shapefiles, one .zip each for Vetro import. Check the parcel and aerial overlays street by street, not just the overall footprint, and record transform, RMSE and caveats in the job README. Expect ~2 m (planning grade, not survey grade).

A DXF from `layout_to_dxf.py` is already DXF in real feet, so start at step 2. It registers only if each lot is a closed ring (first point repeated last) of style `lot` in layout.json, which the exporter writes to `ADDRESS`; lot lines generated as separate segments won't register.

## 7. Publish: Vetro plan and ClickUp post

Ask before each step, since both are visible to the team.

1. **Vetro** (vetro-api skill): always create a new plan, even when the team already has one with the same name, so it's clear which plans Claude made. Put it in the market's Pre-Engineering project (e.g. `Cedar City (CDC) 1 Pre-Engineering` 63, `St. George (SGU) 1 Pre-Engineering` 45) and name it the project title plus " CM", e.g. "Dairy Glenn Phase 4 CM". Add each conduit as a Duct (layer 40) on the trench line, with `Build` "Yes", `Duct_Bid_Type` "Open Trench" (the crew lays it in the open power trench) and `Total Length`. Add each stub-up and hub as a Conduit Stub Up (layer 345), with `Stub Up Amount` set to the circled count. Georeference the plan from county parcels first (section 6, or a similarity fit on a few lot corners). Don't load field-crew pin drops into Vetro, because they're only a reference.
2. **ClickUp**: attach the PDF to the job's Build Conduit Projects task, then post this comment and nothing more (field crews skip long posts):

   ```
   <Project name>

   Cords: <lat>, <long>
   Contact: <onsite contact>; <phone>
   Conduit apx. <feet left to drop>

   [<Project> Conduit Map.pdf](<attachment url>)
   ```

   Take the contact from the JUC planner's comment or the task description (the site or excavator foreman, not the developer). Leave the line out if there's none. "Conduit apx." is what's left to drop: the map total minus anything already built. Caveats go to the user in chat, not in the post. When the map changes, attach the new PDF and edit the comment's footage and link rather than posting again.

## Title block constants

435 E. Tabernacle St., St. George, UT 84770 · 435.216.7578 · juc@infowest.com. Legend, notes and typical joint trench detail are reproduced verbatim from the Dairy Glenn template by the renderer (its VALUT / CABNINET legend typos corrected).
