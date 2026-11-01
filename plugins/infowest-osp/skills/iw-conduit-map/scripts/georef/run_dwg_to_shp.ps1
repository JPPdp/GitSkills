# DWG -> DXF -> raw shapefiles (still in local CAD coords). Steps 1-2 of the
# conduit-map georeferencing pipeline (references/georeferencing.md);
# georef_fit.py does steps 3-4.
#
# Usage (PowerShell):
#   .\run_dwg_to_shp.ps1 -Dwg "H:\My Drive\Vetro\incoming\Some_Map.dwg" -JobName Some_Map -WorkDir "H:\My Drive\Vetro"
#
# -WorkDir is your Vetro working folder; the job lands in <WorkDir>\DWG_to_SHP_<JobName>.
# -Acore / -TmpDir default to the paths verified on one install (2026-08-12);
# -Qgis defaults to QGIS_HOME, else the newest "C:\Program Files\QGIS <version>".
# Override them if yours differ.

param(
    [Parameter(Mandatory)] [string]$Dwg,
    [Parameter(Mandatory)] [string]$JobName,
    [Parameter(Mandatory)] [string]$WorkDir,
    [string]$Acore  = "C:\Program Files\Autodesk\AutoCAD LT 2026\accoreconsole.exe",
    [string]$Qgis   = $env:QGIS_HOME,
    [string]$TmpDir = "C:\Temp\conduit_georef"
)

$ErrorActionPreference = "Stop"

if (-not $Qgis) {
    # [version] sort, so 3.44.12 beats 3.44.2 (a name sort gets that wrong)
    $Qgis = Get-ChildItem -Directory -Path $env:ProgramFiles -Filter "QGIS *" -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^QGIS \d+(\.\d+)+$' } |
        Sort-Object { [version]($_.Name.Substring(5)) } |
        Select-Object -Last 1 -ExpandProperty FullName
}
if (-not $Qgis) { throw "No QGIS install found under $env:ProgramFiles (pass -Qgis or set QGIS_HOME)" }

$Work    = Join-Path $WorkDir "DWG_to_SHP_$JobName"
$Raw     = Join-Path $Work "raw"
$OgrInfo = Join-Path $Qgis "bin\ogrinfo.exe"
$Ogr2Ogr = Join-Path $Qgis "bin\ogr2ogr.exe"

# The DXF must be written to a SPACE-FREE path: in a .scr, a space acts as
# Enter, so a target under "H:\My Drive\..." truncates at the space and the
# DXFOUT silently goes wrong. Write to the temp dir, then move into the job folder.
if ($TmpDir -match " ") { throw "-TmpDir must not contain spaces (a space acts as Enter inside a .scr): $TmpDir" }
$TmpDxf = Join-Path $TmpDir "$JobName.dxf"
$Dxf    = Join-Path $Raw "$JobName.dxf"

if (-not (Test-Path $Dwg)) { throw "DWG not found: $Dwg" }
if (-not (Test-Path $Acore)) { throw "accoreconsole not found: $Acore (pass -Acore)" }
if (-not (Test-Path $Ogr2Ogr)) { throw "ogr2ogr not found under $Qgis (pass -Qgis)" }
New-Item -ItemType Directory -Force -Path $Raw, $TmpDir | Out-Null

# --- Step 1: DWG -> DXF (accoreconsole; bundled GDAL can't read post-R2000 DWG) ---
# Script must be CRLF with forward-slash paths.
$Scr = Join-Path $TmpDir "$JobName.scr"
$lines = @("FILEDIA", "0", "DXFOUT", ($TmpDxf -replace "\\", "/"), "16", "QUIT", "Y")
[IO.File]::WriteAllText($Scr, ($lines -join "`r`n") + "`r`n")

if (Test-Path $TmpDxf) { Remove-Item $TmpDxf }
& $Acore /i $Dwg /s $Scr
if (-not (Test-Path $TmpDxf)) { throw "accoreconsole did not produce $TmpDxf -- check its console output" }
Move-Item -Force $TmpDxf $Dxf
Write-Host "DXF written: $Dxf"

# --- Inspect CAD layers (sanity check: expect NEW/EXT CONDUIT, ADDRESS, ...) ---
& $OgrInfo -ro -so $Dxf entities
& $OgrInfo -ro -q -sql "SELECT DISTINCT Layer FROM entities" $Dxf

# --- Step 2: DXF -> raw shapefiles, split by geometry, keep Layer + Text, drop Z ---
# Keep ALL CAD layers here (georeferencing needs the lot boxes); scaffolding
# layers (-PDF, -VIEWPORT, Defpoints, 0, -DP) are dropped at final export.
$LinesShp  = Join-Path $Raw "lines_raw.shp"
$PointsShp = Join-Path $Raw "points_raw.shp"
& $Ogr2Ogr -f "ESRI Shapefile" $LinesShp  $Dxf -dim XY -nlt LINESTRING `
    -sql "SELECT Layer, Text FROM entities WHERE OGR_GEOMETRY='LINESTRING'"
& $Ogr2Ogr -f "ESRI Shapefile" $PointsShp $Dxf -dim XY `
    -sql "SELECT Layer, Text FROM entities WHERE OGR_GEOMETRY='POINT'"

foreach ($shp in @($LinesShp, $PointsShp)) {
    & $OgrInfo -ro -so -al $shp | Select-String "Feature Count"
}
Write-Host ""
Write-Host "Raw shapefiles ready in $Raw (local CAD coordinates -- NOT georeferenced yet)."
Write-Host "Next: .\qgis-python.cmd georef_fit.py --sub-code <CODE> --name $JobName --lines `"$LinesShp`" --points `"$PointsShp`" --out `"$Work`""
