# Conduit-map georeferencing scripts

Reusable pieces of the conduit map → georeferenced shapefile pipeline (method, setup and gotchas: `../../references/georeferencing.md`; step numbers match it and the SKILL.md "Georeference for Vetro" section). `georef_fit.py` runs anywhere its dependencies are installed (QGIS-bundled Python on Windows; `python3` with GDAL/pyproj/scipy/matplotlib on Linux/macOS). The `.ps1` and `.cmd` helpers are Windows-only.

| File | What |
|---|---|
| `run_dwg_to_shp.ps1` | Steps 1–2: DWG → DXF (accoreconsole, space-free temp path) → raw line/point shapefiles with Layer+Text. `-Dwg <path> -JobName <name> -WorkDir <Vetro folder>`; `-Acore`, `-Qgis`, `-TmpDir` override the install paths (`-Qgis` defaults to `QGIS_HOME`, else the newest `C:\Program Files\QGIS *`) |
| `georef_fit.py` | Steps 3–4: fits the drawing's closed lot boxes (`--box-layer`, default `ADDRESS`) to county parcel / plat-lot boundaries (`--county washington|iron|sevier`) (FFT rotation/translation search + ICP, median+MAD inliers), scale locked to 1:1 feet unless `--free-scale`; writes WGS84 shapefiles + zips + parcel-overlay preview + transform report |
| `qgis-python.cmd` | Windows wrapper for the QGIS-bundled Python (`python-qgis-ltr.bat`, else `python-qgis.bat`, sets the DLL env; bare `python.exe` hits intermittent pyproj DLL failures). Uses `QGIS_HOME` if set, else the newest `C:\Program Files\QGIS *` |

Typical run on Windows (from this folder, PowerShell):

```powershell
.\run_dwg_to_shp.ps1 -Dwg "H:\My Drive\Vetro\incoming\Some_Map.dwg" -JobName Some_Map -WorkDir "H:\My Drive\Vetro"
.\qgis-python.cmd georef_fit.py --sub-code XXXX --name Some_Map --lines "H:\My Drive\Vetro\DWG_to_SHP_Some_Map\raw\lines_raw.shp" --points "H:\My Drive\Vetro\DWG_to_SHP_Some_Map\raw\points_raw.shp" --out "H:\My Drive\Vetro\DWG_to_SHP_Some_Map"
```

On Linux/macOS, run step 2's `ogr2ogr` commands from the reference (after converting any DWG with ODA File Converter), then `python3 georef_fit.py ...` with the same arguments. A DXF from `../layout_to_dxf.py` starts at step 2.

Find the subdivision first: Washington's SUB_CODE via `Subdivisions/MapServer/1` on the county server; for `--county iron`, the recorded plat name (`--fetch-only` with a partial name lists the matches); for `--county sevier`, the UGRC LIR `SUBDIV_NAME` (`%` for LIKE). `--fetch-only` confirms lots exist. Keep the default locked scale once the title block confirms 1:1 feet; use `--free-scale` only to sanity-check a drawing whose units are in doubt.

Provenance: `georef_fit.py`'s registration engine was validated 2026-08-12 against real PDCN (Paradise Canyon) parcel geometry using synthetic drawings with known transforms — recovers rotation to ±0.01° and scale to ±0.01%, robust to 15% junk boxes. First real end-to-end run 2026-10-21 on the Skyline @ Long Valley Ph 1-2 DWG (Windows, SKLV): rotation −0.30°, locked scale, RMSE 0.78 m. The Iron path was validated the same day on a synthetic drawing built from the real Dairy Glen Phase III plat lots (12.5° rotation, 15% of lots dropped): recovered −12.51°, RMSE 0.49 m. Sevier is untested on a real job. Check the preview per-street regardless.

Scope: subdivision maps with lot boxes, Washington, Iron or Sevier County. Main-road maps (street-centerline matching) and 2-control-point fits still need per-job scripting — see `../../references/georeferencing.md`.
