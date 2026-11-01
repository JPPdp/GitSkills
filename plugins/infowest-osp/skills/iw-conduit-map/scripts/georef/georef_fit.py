"""Georeference a subdivision conduit drawing against county lots (Washington, Iron, Sevier).

Fits a similarity transform (scale + rotation + translation) from the drawing's
local CAD coordinates to real-world coordinates by registering the drawing's
closed lot boxes to the county parcel / plat-lot boundaries for the given subdivision
(geometry-to-geometry: FFT rotation/translation search + ICP with median+MAD
inlier rejection). Never matches lot labels to parcel numbers -- county LOT
numbering is spatially scrambled and label-centroid fits carry rotation error.
Method + failure modes: iw-conduit-map skill, references/georeferencing.md.

NOT stdlib-only (deliberate exception to the iw-skills rule): needs numpy, scipy,
pyproj, GDAL/OGR and matplotlib. On Windows run it with the QGIS-bundled Python
(qgis-python.cmd in this folder), which ships all of them; on Linux/macOS any
python3 with them installed works (e.g. apt python3-gdal python3-pyproj
python3-scipy python3-matplotlib, or conda-forge).

  python3 georef_fit.py --sub-code PDCN --name Paradise_Canyon --lines raw/lines_raw.shp --points raw/points_raw.shp --out .
  python3 georef_fit.py --county iron --sub-code "DAIRY GLEN PHASE III" --name Dairy_Glen_3 --lines raw/lines_raw.shp --out .
  qgis-python.cmd georef_fit.py ...   (Windows)

Options:
  --county NAME       washington (default), iron or sevier
  --sub-code CODE     the subdivision: Washington's SUB_CODE (find it via
                      Subdivisions/MapServer/1); Iron's plat name exactly as in
                      the county SubdivisionBoundary layer (a partial name with
                      --fetch-only lists the matches); Sevier's UGRC LIR
                      SUBDIV_NAME, exact or a LIKE pattern with %

Reference data by county (references/data-sources.md):
  washington  county Parcels/MapServer/0, selected by SUB_CODE.
  iron        county SubdivisionBoundary/MapServer/38 selected by plat name, then
              the Plat_Map/SubLot/MapServer/40 lot polygons whose centroid falls
              inside it. Plat lots, not tax parcels: present the day a plat is
              recorded, and free of the assessor join (owner names, taxes). The
              UGRC LIR layer is not used for Iron: its data was a year+ stale.
  sevier      UGRC Parcels_Sevier_LIR selected by SUBDIV_NAME (no county service).
  --name PREFIX       output filename prefix (default: the sub-code)
  --box-layer LAYER   CAD layer holding the closed lot boxes (default ADDRESS)
  --free-scale        let ICP fit the scale instead of locking it to 0.3048
                      (drawing units = US feet). Only to sanity-check a drawing
                      whose units are in doubt; free scale shrinks to false fits.
  --fetch-only        just download and report the county parcels, then exit.
"""
# pyproj MUST be imported before matplotlib under the QGIS Python (DLL load-order quirk)
import pyproj  # noqa: F401  (import order matters; used via CRS transforms below)

import argparse
import json
import math
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
from scipy import fft as sfft
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from osgeo import ogr, osr

ogr.UseExceptions()
osr.UseExceptions()

# county -> (parcel query URL, subdivision field), for counties selected by attribute.
# Washington's own server carries a SUB_CODE per plat; Sevier has no public county
# service, so it uses the state's (UGRC) LIR parcel layer, which names the plat in
# SUBDIV_NAME. Iron is selected spatially from the county's plat layers instead
# (fetch_lots_iron): UGRC's Iron LIR data was a year+ behind the recorded plats.
_UGRC = "https://services1.arcgis.com/99lidPhWCzftIe9K/arcgis/rest/services/"
COUNTIES = {
    "washington": ("https://agisprodvm.washco.utah.gov/arcgis/rest/services/"
                   "Parcels/MapServer/0/query", "SUB_CODE"),
    "sevier": (_UGRC + "Parcels_Sevier_LIR/FeatureServer/0/query", "SUBDIV_NAME"),
}
IRON_BASE = "https://gis.ironcounty.net/server/rest/services/"
IRON_SUBDIV_URL = IRON_BASE + "SubdivisionBoundary/MapServer/38/query"
IRON_SUBLOT_URL = IRON_BASE + "Plat_Map/SubLot/MapServer/40/query"
METRIC_EPSG = 26912          # UTM 12N -- metric working frame for the fit
OUT_EPSG = 4326              # Vetro wants WGS84
FT_TO_M = 0.3048             # initial scale guess: drawing units are feet
DENSIFY_M = 1.0              # point spacing along rings, meters
SCAFFOLD_LAYERS = {"0", "Defpoints", "-PDF", "-VIEWPORT", "-DP"}


# ---------------------------------------------------------------- county data
def fetch_parcels(sub_code, county="washington"):
    """All parcel polygons for the subdivision, as EPSG:26912 rings."""
    url, field = COUNTIES[county]
    value = sub_code.replace("'", "''")
    op = "LIKE" if "%" in value else "="
    where = f"{field} {op} '{value}'"
    rings, offset = [], 0
    while True:
        params = urllib.parse.urlencode({
            "where": where,
            "outFields": "OBJECTID",
            "outSR": METRIC_EPSG,
            "returnGeometry": "true",
            "resultOffset": offset,
            "orderByFields": "OBJECTID",   # stable order, or pages can skip/repeat
            "f": "json",
        })
        with urllib.request.urlopen(f"{url}?{params}", timeout=60) as r:
            data = json.load(r)
        if "error" in data:
            sys.exit(f"County REST error: {data['error']}")
        feats = data.get("features", [])
        for f in feats:
            for ring in f.get("geometry", {}).get("rings", []):
                rings.append(np.asarray(ring, dtype=float))
        if not data.get("exceededTransferLimit"):
            break
        offset += len(feats)
    if not rings:
        sys.exit(f"No {county} parcels returned for {where}")
    return rings


def _arcgis_post(url, params):
    """POST an ArcGIS REST query (a polygon in the query string overflows GET)."""
    params = dict(params, f="json")
    req = urllib.request.Request(url, data=urllib.parse.urlencode(params).encode())
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.load(r)
    if "error" in data:
        sys.exit(f"County REST error: {data['error']}")
    return data


def _point_in_polygon(pt, rings):
    """Even-odd test across all rings, so multipart plats and holes both work."""
    x, y = pt
    inside = False
    for ring in rings:
        for (x1, y1), (x2, y2) in zip(ring[:-1], ring[1:]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                inside = not inside
    return inside


def _signed_area(ring):
    x, y = ring[:, 0], ring[:, 1]
    return (np.dot(x[:-1], y[1:]) - np.dot(x[1:], y[:-1])) / 2


def _centroid(ring):
    """Area-weighted centroid: a vertex mean drifts toward densified curves and
    can leave an irregular lot, flipping the inside-the-plat test."""
    a = _signed_area(ring)
    if abs(a) < 1e-9:
        return ring[:-1].mean(axis=0)
    x, y = ring[:, 0], ring[:, 1]
    cross = x[:-1] * y[1:] - x[1:] * y[:-1]
    return np.array([np.dot(x[:-1] + x[1:], cross),
                     np.dot(y[:-1] + y[1:], cross)]) / (6 * a)


def fetch_lots_iron(sub_name):
    """All plat-lot polygons inside the named Iron County plat, as EPSG:26912 rings.

    Lots are selected spatially: SubLot has no subdivision attribute, and the
    tax-parcel layer's SUBDIVISION field is sparse. Intersects + centroid test,
    because esriSpatialRelWithin drops every lot that shares an edge with the
    boundary. Retired (superseded) plats and lots are skipped.
    """
    raw = sub_name.strip("%")
    pattern = raw.replace("'", "''")  # SQL-escaped for the where clause only
    data = _arcgis_post(IRON_SUBDIV_URL, {
        "where": f"UPPER(Name) LIKE '%{pattern.upper()}%'",
        "outFields": "Name,RetiredByRecord", "outSR": METRIC_EPSG,
        "returnGeometry": "true", "orderByFields": "Name",
    })
    plats = [f for f in data.get("features", [])
             if f["attributes"].get("RetiredByRecord") is None]
    names = [f["attributes"]["Name"] for f in plats]
    exact = [f for f in plats if f["attributes"]["Name"].upper() == raw.upper()]
    if len(exact) != 1:
        if not names:
            sys.exit(f"No recorded Iron County plat matches '{sub_name}'")
        print(f"  {len(names)} plats match '{sub_name}':")
        for n in names:
            print(f"    {n}")
        sys.exit("Rerun with one plat name exactly as listed")
    boundary = [np.asarray(r, dtype=float) for r in exact[0]["geometry"]["rings"]]
    acres = abs(sum(_signed_area(r) for r in boundary)) / 4046.86
    print(f"  plat '{exact[0]['attributes']['Name']}' ({acres:.1f} ac)")

    rings, offset = [], 0
    geom = json.dumps({"rings": [r.tolist() for r in boundary],
                       "spatialReference": {"wkid": METRIC_EPSG}})
    while True:
        data = _arcgis_post(IRON_SUBLOT_URL, {
            "geometry": geom, "geometryType": "esriGeometryPolygon",
            "inSR": METRIC_EPSG, "spatialRel": "esriSpatialRelIntersects",
            "outFields": "Name,RetiredByRecord", "outSR": METRIC_EPSG,
            "returnGeometry": "true", "resultOffset": offset,
            "orderByFields": "OBJECTID",
        })
        feats = data.get("features", [])
        for f in feats:
            if f["attributes"].get("RetiredByRecord") is not None:
                continue
            for ring in f.get("geometry", {}).get("rings", []):
                ring = np.asarray(ring, dtype=float)
                if _point_in_polygon(_centroid(ring), boundary):
                    rings.append(ring)
        if not data.get("exceededTransferLimit"):
            break
        offset += len(feats)
    if not rings:
        sys.exit(f"No plat lots inside '{sub_name}' (plat recorded but lots not drawn yet?)")
    return rings


# ------------------------------------------------------------- geometry utils
def densify(ring, spacing):
    """Points every `spacing` units along a ring/line given as (N,2) array."""
    out = []
    for a, b in zip(ring[:-1], ring[1:]):
        seg = b - a
        n = max(1, int(np.hypot(*seg) // spacing))
        for t in np.linspace(0.0, 1.0, n, endpoint=False):
            out.append(a + t * seg)
    out.append(ring[-1])
    return np.asarray(out)


def read_features(shp_path):
    """[(layer, text, coords(N,2))] from a raw shapefile."""
    ds = ogr.Open(str(shp_path))
    if ds is None:
        sys.exit(f"Cannot open {shp_path}")
    lyr = ds.GetLayer(0)
    feats = []
    for f in lyr:
        g = f.GetGeometryRef()
        if g is None:
            continue
        pts = np.asarray([(g.GetX(i), g.GetY(i)) for i in range(g.GetPointCount())]
                         if g.GetGeometryCount() == 0 else
                         [(p[0], p[1]) for gi in range(g.GetGeometryCount())
                          for p in g.GetGeometryRef(gi).GetPoints()])
        if len(pts) == 0:
            continue
        layer_field = f.GetField("Layer") if f.GetFieldIndex("Layer") >= 0 else ""
        text_field = f.GetField("Text") if f.GetFieldIndex("Text") >= 0 else ""
        feats.append((layer_field or "", text_field or "", pts))
    return feats


def lot_box_points(line_feats, scale, spacing, box_layer="ADDRESS"):
    """Densified points from closed polylines on box_layer (the lot boxes), scaled."""
    pts = []
    for layer, _txt, c in line_feats:
        if layer != box_layer or len(c) < 4:
            continue
        if np.hypot(*(c[0] - c[-1])) > 1.0:  # not closed (tol: 1 drawing unit)
            continue
        ring = c * scale                               # into meters
        # shoelace area, plausible lot: ~50 m^2 .. 2 ha (skips plat border boxes)
        x, y = ring[:, 0], ring[:, 1]
        area = 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
        if not (50.0 <= area <= 20000.0):
            continue
        pts.append(densify(ring, spacing))
    if not pts:
        sys.exit(f"No closed lot boxes found on layer '{box_layer}' -- check --box-layer, "
                 "or fall back to 2 ground control points (see references/georeferencing.md).")
    return np.vstack(pts)


# ---------------------------------------------------------------- transform fit
def similarity_fit(src, dst, lock_scale=None):
    """Umeyama similarity: returns (scale, R(2x2), t(2,)) mapping src -> dst."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    S, D = src - mu_s, dst - mu_d
    H = S.T @ D / len(src)
    U, sig, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    C = np.diag([1.0, d])
    R = Vt.T @ C @ U.T
    if lock_scale is None:
        s = np.trace(C @ np.diag(sig)) / S.var(axis=0).sum()
    else:
        s = lock_scale
    t = mu_d - s * R @ mu_s
    return s, R, t


def apply_sim(pts, s, R, t):
    return (s * (R @ pts.T)).T + t


CELL = 2.0  # raster cell for the FFT search, meters


def register(src, dst, lock_scale=True):
    """FFT rotation+translation search, then ICP. src pre-scaled to ~meters.

    Centroid-based initialization fails here (the drawing covers a subset of
    the parcels, so cloud centroids don't correspond, and a ~20 m offset start
    makes point-to-point ICP lock onto the wrong parallel lot lines). Instead,
    both clouds are rasterized and, for each candidate rotation (and coarse
    scale, unless locked), FFT cross-correlation finds the best translation
    globally. ICP with a median+MAD inlier mask then polishes to sub-meter.

    Returns (s, R, t) mapping pre-scaled drawing coords -> EPSG:26912.
    """
    d_org = dst.min(0) - 4 * CELL
    d_shape = tuple((np.ceil((dst.max(0) - d_org) / CELL)).astype(int) + 8)
    # robust center/radius: stray boxes far from the subdivision (title block,
    # detail views) must not inflate the search raster
    mu_s = np.median(src, axis=0)
    S0 = src - mu_s
    r_s = float(np.percentile(np.hypot(S0[:, 0], S0[:, 1]), 95)) * 1.25
    s_shape = (int(2 * r_s / CELL) + 8,) * 2
    s_org = np.array([-r_s - 4 * CELL, -r_s - 4 * CELL])
    fshape = tuple(sfft.next_fast_len(a + b) for a, b in zip(d_shape, s_shape))

    def raster(pts, origin, shape):
        ij = np.floor((pts - origin) / CELL).astype(int)
        ok = ((ij[:, 0] >= 0) & (ij[:, 0] < shape[0])
              & (ij[:, 1] >= 0) & (ij[:, 1] < shape[1]))
        img = np.zeros(shape)
        img[ij[ok, 0], ij[ok, 1]] = 1.0
        return gaussian_filter(img, 1.0)

    FD = sfft.rfft2(raster(dst, d_org, d_shape), fshape)

    def fft_best(theta_deg, scale):
        th = math.radians(theta_deg)
        c_, s_ = math.cos(th), math.sin(th)
        Rm = np.array([[c_, -s_], [s_, c_]])
        Sg = raster(scale * (S0 @ Rm.T), s_org, s_shape)
        corr = sfft.irfft2(FD * np.conj(sfft.rfft2(Sg, fshape)), fshape)
        k = np.unravel_index(int(np.argmax(corr)), corr.shape)
        d = np.array([ki if ki <= n // 2 else ki - n for ki, n in zip(k, fshape)])
        # world: q = scale*R@(p - mu_s) + (d_org - s_org + d*CELL)
        t = (d_org - s_org + d * CELL) - scale * (Rm @ mu_s)
        return float(corr[k]), scale, Rm, t

    scales = [1.0] if lock_scale else [0.95, 1.0, 1.05]
    best = max((fft_best(a, sc) for a in np.arange(0.0, 360.0, 1.0)
                for sc in scales), key=lambda r: r[0])
    a0 = math.degrees(math.atan2(best[2][1, 0], best[2][0, 0]))
    best = max((fft_best(a, best[1])
                for a in np.arange(a0 - 1.5, a0 + 1.5, 0.1)), key=lambda r: r[0])
    _, s, R, t = best

    # ICP polish with median+MAD inlier mask (a fixed trim fraction discards a
    # spatially biased chunk of good points and locks in rotation error)
    tree = cKDTree(dst)
    for _ in range(150):
        cur = apply_sim(src, s, R, t)
        dd, idx = tree.query(cur)
        med = np.median(dd)
        mask = dd < med + 3.0 * max(np.median(np.abs(dd - med)), 0.2)
        ns, nR, nt = similarity_fit(src[mask], dst[idx[mask]],
                                    lock_scale=1.0 if lock_scale else None)
        # rotation term too: rotation about a centroid near the drawing origin
        # barely moves t, so translation alone can stop ICP early
        moved = (np.hypot(*(nt - t)) + abs(ns - s) * 1e3
                 + np.linalg.norm(nR - R) * 1e3)
        s, R, t = ns, nR, nt
        if moved < 1e-5:
            break
    cur = apply_sim(src, s, R, t)
    dd, _ = tree.query(cur)
    med = float(np.median(dd))
    mask = dd < med + 3.0 * max(np.median(np.abs(dd - med)), 0.2)
    rmse = float(np.sqrt(np.mean(dd[mask] ** 2)))
    return s, R, t, rmse, med, int(mask.sum())


# -------------------------------------------------------------------- output
def write_shapefile(path, feats, geom_type, s, R, t):
    """Transform (drawing units -> 26912 -> 4326) and write SHP + .prj + .zip."""
    to_wgs = pyproj.Transformer.from_crs(METRIC_EPSG, OUT_EPSG, always_xy=True)
    drv = ogr.GetDriverByName("ESRI Shapefile")
    path = Path(path)
    if path.exists():
        drv.DeleteDataSource(str(path))
    ds = drv.CreateDataSource(str(path))
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(OUT_EPSG)
    lyr = ds.CreateLayer(path.stem, srs, geom_type)
    for field in ("Layer", "Text"):
        fd = ogr.FieldDefn(field, ogr.OFTString)
        fd.SetWidth(254)   # shapefile default is 80, which truncates notes
        lyr.CreateField(fd)
    n = 0
    for layer_name, text, coords in feats:
        if layer_name in SCAFFOLD_LAYERS:
            continue
        m = apply_sim(coords * FT_TO_M, s, R, t)
        lon, lat = to_wgs.transform(m[:, 0], m[:, 1])
        g = ogr.Geometry(geom_type)
        if geom_type == ogr.wkbPoint:
            g.AddPoint_2D(float(lon[0]), float(lat[0]))
        else:
            for x, y in zip(lon, lat):
                g.AddPoint_2D(float(x), float(y))
        f = ogr.Feature(lyr.GetLayerDefn())
        f.SetGeometry(g)
        f.SetField("Layer", layer_name)
        f.SetField("Text", text[:254] if text else None)
        lyr.CreateFeature(f)
        n += 1
    ds = None
    with zipfile.ZipFile(path.with_suffix(".zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for part in path.parent.glob(path.stem + ".*"):
            if part.suffix != ".zip":
                z.write(part, part.name)
    print(f"  wrote {path.name}: {n} features (+ .zip for Vetro)")
    return n


def preview_png(path, parcel_rings, line_feats, s, R, t, name="drawing"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(14, 14))
    for ring in parcel_rings:
        ax.plot(ring[:, 0], ring[:, 1], color="0.6", lw=0.6)
    for layer_name, _txt, c in line_feats:
        if layer_name in SCAFFOLD_LAYERS:
            continue
        m = apply_sim(c * FT_TO_M, s, R, t)
        ax.plot(m[:, 0], m[:, 1], color="red", lw=0.9)
    ax.set_aspect("equal")
    ax.set_title(f"{name} conduit (red) over county parcels (grey), EPSG:26912")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    print(f"  wrote {path}")


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines", help="raw lines shapefile (local CAD coords)")
    ap.add_argument("--points", help="raw points shapefile (local CAD coords)")
    ap.add_argument("--out", default=".", help="output folder")
    ap.add_argument("--county", choices=sorted(COUNTIES) + ["iron"], default="washington")
    ap.add_argument("--sub-code", required=True,
                    help="Washington SUB_CODE, Iron plat name, or Sevier SUBDIV_NAME (%% for LIKE)")
    ap.add_argument("--name", default=None, help="output filename prefix")
    ap.add_argument("--box-layer", default="ADDRESS",
                    help="CAD layer holding the closed lot boxes (default ADDRESS)")
    ap.add_argument("--free-scale", action="store_true",
                    help="fit scale instead of locking drawing units to US feet; "
                         "only to sanity-check a drawing whose units are in doubt")
    ap.add_argument("--fetch-only", action="store_true")
    args = ap.parse_args()
    name = args.name or re.sub(r"[^A-Za-z0-9_-]+", "_", args.sub_code).strip("_")

    if args.county == "iron":
        print(f"Fetching Iron County plat lots for '{args.sub_code}' ...")
        rings = fetch_lots_iron(args.sub_code)
    else:
        print(f"Fetching {args.county} parcels for '{args.sub_code}' ...")
        rings = fetch_parcels(args.sub_code, args.county)
    print(f"  {len(rings)} {'plat lot' if args.county == 'iron' else 'parcel'} rings")
    if args.fetch_only:
        return
    if not args.lines:
        ap.error("--lines is required unless --fetch-only")

    dst = np.vstack([densify(r, DENSIFY_M) for r in rings])
    line_feats = read_features(args.lines)
    print(f"  {len(line_feats)} line features in drawing")
    src = lot_box_points(line_feats, FT_TO_M, DENSIFY_M, args.box_layer)
    print(f"  {len(src)} lot-box registration points")

    s, R, t, rmse, med, kept = register(src, dst, lock_scale=not args.free_scale)
    rot_deg = math.degrees(math.atan2(R[1, 0], R[0, 0]))
    eff_scale = s * FT_TO_M
    print(f"Fit: rotation {rot_deg:+.2f} deg, scale {eff_scale:.4f} m/unit "
          f"(1:1 feet = 0.3048), RMSE {rmse:.2f} m, median {med:.2f} m, "
          f"{kept}/{len(src)} inliers")
    if abs(eff_scale - FT_TO_M) / FT_TO_M > 0.02 and args.free_scale:
        print("  WARNING: scale is >2% off 1:1 feet. Verify against the title "
              "block conduit total; rerun without --free-scale if it should be 1:1.")
    if rmse > 4.0:
        print("  WARNING: RMSE > 4 m -- inspect the preview before importing.")

    out = Path(args.out)
    (out / "shapefiles").mkdir(parents=True, exist_ok=True)
    (out / "preview").mkdir(parents=True, exist_ok=True)
    write_shapefile(out / "shapefiles" / f"{name}_lines.shp",
                    line_feats, ogr.wkbLineString, s, R, t)
    if args.points:
        pt_feats = read_features(args.points)
        write_shapefile(out / "shapefiles" / f"{name}_points.shp",
                        pt_feats, ogr.wkbPoint, s, R, t)
    preview_png(out / "preview" / f"{name}_over_parcels.png",
                rings, line_feats, s, R, t, name)
    print("Done. Open the preview and spot-check per-street alignment "
          "(not just the overall footprint) before importing to Vetro.")


if __name__ == "__main__":
    main()
