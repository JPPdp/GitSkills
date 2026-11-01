# Georeferencing a conduit map for Vetro

Conduit maps are drafted in AutoCAD by the drafting team, traced over construction-drawing PDFs, or exported from a layout with `scripts/layout_to_dxf.py`. Either way they sit in **local CAD coordinates with no real-world CRS**, so they need actual georeferencing — solving a similarity transform (scale + rotation + translation) against authoritative county GIS — not just a CRS tag. Fit in a metric frame (UTM 12N, EPSG:26912); deliver WGS84 shapefiles for Vetro.

Validated end-to-end 2026-07-15 on the Divario and Skyline jobs. That job's README (in one engineer's Vetro working folder, `H:\My Drive\Vetro\DWG_to_SHP_Divario_Skyline\README.md`) is the template for the per-job README; ask OSP engineering for a copy if you don't have Drive access to it.

## Setup

The scripts live in `scripts/georef/` (see its README). `georef_fit.py` is deliberately not stdlib-only: it needs numpy, scipy, pyproj, GDAL/OGR and matplotlib.

**Windows** (verified on one install 2026-08-12; adjust paths to yours):

- AutoCAD LT 2026: `C:\Program Files\Autodesk\AutoCAD LT 2026\accoreconsole.exe`. Without AutoCAD, use ODA File Converter (below).
- QGIS (3.44.12 verified): `C:\Program Files\QGIS <version>` — GDAL, `bin\ogr2ogr.exe`, and a bundled Python with every dependency. The scripts use `QGIS_HOME` if set, else the newest `C:\Program Files\QGIS *` folder.
- Run `georef_fit.py` through `scripts/georef/qgis-python.cmd`, which calls `<QGIS>\bin\python-qgis-ltr.bat` (or `python-qgis.bat` on a non-LTR install) to set the full OSGeo4W DLL environment. Calling `apps\Python312\python.exe` directly needs manual `PATH` setup (`<QGIS>\bin` + `<QGIS>\apps\qgis-ltr\bin`) and still hits intermittent pyproj DLL failures. Don't pip-install the stack into a separate Python.
- Under the QGIS Python, **import `pyproj` BEFORE `matplotlib`** or pyproj's `_context` DLL fails to load (`georef_fit.py` already does).
- Job-folder convention: a subfolder per job in your Vetro working folder, e.g. `<Vetro>\DWG_to_SHP_<job>` (the originating install uses `H:\My Drive\Vetro`; older notes say `G:\My Drive\Vetro`, the same Drive before a remount).

**Linux / macOS**: plain `python3` works.

- Debian/Ubuntu: `sudo apt install gdal-bin python3-gdal python3-pyproj python3-scipy python3-matplotlib` (`gdal-bin` provides `ogr2ogr`/`ogrinfo`).
- macOS or a venv: conda-forge is the least painful route (`conda install -c conda-forge gdal pyproj scipy matplotlib`); `pip install gdal` only works against a matching system GDAL.
- DWG → DXF without AutoCAD: ODA File Converter (free, Windows/Linux/macOS) — `ODAFileConverter <in_dir> <out_dir> ACAD2018 DXF 0 1 "*.dwg"` (input folder, output folder, output version, output type, recurse, audit, filter). Not yet exercised at InfoWest; a headless Linux box may need it run under `xvfb-run`.
- `run_dwg_to_shp.ps1` is PowerShell; run its `ogr2ogr` commands (step 2) directly instead.

## Pipeline

`run_dwg_to_shp.ps1` covers steps 1–2 on Windows; `georef_fit.py` covers steps 3–4.

### 1. DWG → DXF

Skip this step for a DXF exported by `layout_to_dxf.py`.

QGIS's bundled GDAL only reads DWG R2000; modern DWGs (AC1021 = 2007+) fail. Down-convert with ODA File Converter (above) or the AutoCAD LT console:

```
"C:\Program Files\Autodesk\AutoCAD LT 2026\accoreconsole.exe" /i in.dwg /s script.scr
```

`script.scr` (**CRLF line endings, forward-slash paths**):

```
FILEDIA
0
DXFOUT
C:/path/to/out.dxf
16
QUIT
Y
```

From Git Bash, prefix with `MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL="*"` or the `/i` `/s` flags get mangled into paths. (PowerShell doesn't have this problem.)

**The DXF target path must contain no spaces** — in a `.scr`, a space acts as Enter, so a path under `H:\My Drive\...` truncates at the space. Write to a space-free temp folder (`C:\Temp\conduit_georef\` by default), then move the DXF into the job folder.

### 2. DXF → raw shapefiles (GDAL/OGR)

Split by geometry type (lines vs points), keep only the `Layer` + `Text` attributes, drop Z. Verify the layer names actually present first (`ogrinfo -ro -so job.dxf entities`) — drawings vary.

```bash
ogr2ogr -f "ESRI Shapefile" raw/lines_raw.shp job.dxf -dim XY -nlt LINESTRING \
  -sql "SELECT Layer, Text FROM entities WHERE OGR_GEOMETRY='LINESTRING'"
ogr2ogr -f "ESRI Shapefile" raw/points_raw.shp job.dxf -dim XY \
  -sql "SELECT Layer, Text FROM entities WHERE OGR_GEOMETRY='POINT'"
```

Keep every CAD layer at this stage. The layers that matter in the drafting team's drawings: `NEW CONDUIT`, `EXT CONDUIT`, `BB`, `DIS`, `DROP`, `ADDRESS`, `STREET`, `XCONNECT` (plus `NOTES`). `ADDRESS` holds the lot boxes/labels — they drive georeferencing and QC even if they don't ship to Vetro. CAD scaffolding layers (`-PDF` title block/legend, `-VIEWPORT`, `Defpoints`, `0`, `-DP`) are dropped at final export.

**A `layout_to_dxf.py` DXF** registers only if its lots are closed rings on `ADDRESS`: the exporter puts layout lines of style `lot` on `ADDRESS`, but `georef_fit.py` accepts a ring only when its first and last points are within 1 drawing unit and it encloses ~50 m²–2 ha, so lot lines generated as separate segments won't register. Emit each lot as a closed ring (first point repeated last) in layout.json, or draw the lot boxes on `ADDRESS` in AutoCAD, before exporting. Its footage labels and hub/stub symbols sit on scaffold layers (`0`, `-PDF`) and don't reach the shapefiles.

### 3. Georeference

`georef_fit.py` handles the common case — a subdivision map with lot boxes, in Washington, Iron or Sevier County:

```bash
python3 georef_fit.py --sub-code XXXX --name Some_Map --lines raw/lines_raw.shp --points raw/points_raw.shp --out .
python3 georef_fit.py --county iron --sub-code "DAIRY GLEN PHASE III" --name Dairy_Glen_3 --lines raw/lines_raw.shp --out .
python3 georef_fit.py --county sevier --sub-code "SOME SUBDIVISION PHASE 1" --fetch-only
```

(`qgis-python.cmd georef_fit.py ...` on Windows.) In Washington County find the SUB_CODE first by querying `Subdivisions/MapServer/1` on the county server. In Iron, `--sub-code` is the plat name exactly as recorded in the county's `SubdivisionBoundary` layer; run `--fetch-only` with a partial name (`"DAIRY GLEN"`) and the script lists every matching plat, then rerun with the exact one (phases are separate plats, e.g. `... SUBDIVISION PHASE 1` vs `... PHASE II A`). In Sevier, `--sub-code` is the UGRC LIR `SUBDIV_NAME` (exact, or a `LIKE` pattern with `%`). `--fetch-only` confirms lots exist. Scale is locked to 1:1 feet (0.3048 m per unit) by default; `--free-scale` lets ICP fit it, only as the sanity check described under failure modes. `--box-layer` (default `ADDRESS`) names the layer holding the closed lot boxes.

The Iron reference is the county's **plat lots** (`Plat_Map/SubLot`), selected spatially inside the named plat boundary, not tax parcels: plat lots exist the day the plat is recorded (Dairy Glen Phase III and IV were there months before the assessor split the parcels and over a year before UGRC's LIR layer caught up), and the county tax-parcel layer is joined to the assessor database, which returns owner names and tax balances unless you restrict `outFields`. Sevier has no county service, so the script uses the state's UGRC LIR parcels (see [data-sources.md](data-sources.md)); LIR lags new plats by months to a year or more, so a brand-new Sevier phase may not be there yet. Main-road maps and 2-control-point fits still need per-job scripting from the method below.

#### The method that works: geometry-to-geometry registration

1. **Initialize scale at 0.3048** (drawings are traced in feet; meters per foot). Verify below.
2. **Global rotation + translation search by FFT cross-correlation**: rasterize both point clouds; for each candidate rotation (1° sweep, then refine ±1.5° at 0.1°), FFT cross-correlate to find the best translation globally. Do NOT seed ICP from cloud centroids: the drawing usually covers a subset of the subdivision, so centroids don't correspond, and a ~20 m-off start makes ICP lock onto the wrong parallel lot lines (converges confidently ~2 m off with a residual rotation).
3. **ICP polish with a median+MAD inlier mask**: iterate closest-point matching between densified drawing points and reference vertices, re-solving the similarity (Umeyama) each round, keeping points with residual < median + 3·MAD. A fixed trim fraction (e.g. "keep best 80%") discards a spatially biased chunk of good points and locks in rotation error — use the robust mask instead.

`georef_fit.py` implements exactly this (validated on synthetic transforms over real county parcel geometry: rotation recovered to ±0.01°, robust to 15% junk boxes).

Match **geometry to geometry**, choosing the pairing by map type:

| Drawing type | Match | Reference | Expected RMSE |
|---|---|---|---|
| Subdivision map (has lot boxes) | `ADDRESS` closed rectangles (lot boxes) | County parcel / plat-lot boundary vertices for that subdivision | ~0.8–1.7 m |
| Main-road / backbone map | Conduit + `DIS` lines | County street centerlines | ~4.6 m |

#### Failure modes (both produced wrong deliverables before being caught)

**Do NOT match lot-label centroids to parcel-group centroids.** County `LOT` numbering is spatially scrambled relative to plat lot numbers (even though numeric LOT = plat lot + 3000 in Washington County), so grouped centroids are smeared. The resulting fit carries a several-degree rotation error that looks fine zoomed out but is visibly off street-by-street. Skyline's first export had an ~8.8° rotation from exactly this.

**Do NOT let ICP free-fit the scale.** Free-scale ICP will shrink the drawing to force a false fit. **Lock scale from the drawing's title block**: e.g. "APPROX. CONDUIT TOTAL" footage ≈ computed `NEW CONDUIT` length confirms 1:1 feet → lock scale = 0.3048 (the script's default). If the title block gives nothing, run once with `--free-scale` and sanity-check the best-fit scale against 0.3048 (a few % off is plausible for PDF-traced drawings — Divario best-fit 0.295–0.3005; tens of % off means the fit is wrong).

#### Special cases

- **Bare main-road maps** (few features, e.g. Divario): can't reach ~2 m. Match `NEW CONDUIT` to the **single named arterial only** — including private/side streets pulls the fit sideways. Expect ~road-width accuracy. Remember the drawing traces the *design* centerline, which can differ from as-built/county GIS (Divario's realigned Gap Canyon Pkwy didn't exist in any reference layer). When the reference genuinely doesn't show the new alignment, ask the operator for **2 ground control points** (run start + end) and solve a 2-point similarity transform — endpoints land exactly, interior ~10 m.
- **New subdivisions** may be absent from county `Streets` centerlines (query returns 0). Fall back to parcel boundaries; brand-new plats may be missing from parcels too — check `Subdivisions` (Washington), `--fetch-only` with a partial name (Iron, lists recorded plats) or `--fetch-only` (Sevier) first to confirm the plat exists.
- **County aerial imagery needs a token**; use ESRI World Imagery for basemap previews (URL in [data-sources.md](data-sources.md)), noting it may predate current grading.

### 4. Output & verify

- Deliver WGS84 (EPSG:4326) shapefiles with `.prj`, zipped per shapefile — **Vetro's import wants each shapefile's parts packaged in one .zip**. `georef_fit.py` writes these to `<out>/shapefiles/` and a parcel overlay to `<out>/preview/`.
- Verify all three, every time:
  1. Overlay the output on **county parcels** — lot boxes inside their parcels, conduit in the road corridors.
  2. Check **per-street alignment**, not just the overall footprint — a several-degree rotation error looks fine zoomed out.
  3. Overlay on **aerial imagery** — cul-de-sacs in cul-de-sacs, no conduit through houses.
- Save previews to the job folder (`preview/`) and write a short README recording transform parameters, RMSE (report the median too — a few outliers inflate RMSE), and caveats (the Divario/Skyline README is the template).

#### Accuracy expectations (set them up front)

- Subdivision map matched to parcels: ~2 m. Main-road map matched to centerlines: ~5 m / road-width.
- 2-point operator control: endpoints exact, interior ~10 m.
- None of this is survey-grade; deliverables are planning references, so say so. If survey-grade is needed, the clean path is the road **design alignment in real coordinates** from the design engineer (the civil firm that stamped the plans) — re-fit takes minutes once that exists.
