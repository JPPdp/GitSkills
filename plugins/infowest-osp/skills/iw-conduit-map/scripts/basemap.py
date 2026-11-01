#!/usr/bin/env python3
"""Faded Esri World Imagery basemap for a georeferenced conduit-map sheet.

usage: python3 basemap.py XMIN YMIN XMAX YMAX out.jpg [--res 0.3] [--fade 0.25] [--epsg 26912]
                          [--zoom 19] [--ink plan_ink.png] [--source site.jpg SX0 SY0 SX1 SY1]

Builds a north-up image of the bbox (metres in --epsg, UTM 12N by default) at --res m/px:
Esri World Imagery tiles (cached Web Mercator tiles, more reliable than the MapServer/export
endpoint), resampled to the grid and faded to --fade strength (0.25 = 25% aerial, 75% white,
the default operators settled on: anything stronger is loud against the red conduit).

--ink: an L-mode image on the same grid (plan linework warped into the frame, white = no ink)
       composited on top in dark grey, with solid fills (section-callout triangles, hatch) knocked
       back so the lot lines, lot numbers and street names stay readable.
--source: if the tile server is down, resample an earlier export of a larger area instead
       (its bbox in the same CRS).

Put the result in layout.json as a sheet's "basemap" with its extent in plan coordinates.
Needs numpy, scipy, pyproj, Pillow.
"""
import argparse, io, math, os, time, urllib.request
import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy import ndimage

ap = argparse.ArgumentParser()
ap.add_argument("bbox", nargs=4, type=float)
ap.add_argument("out")
ap.add_argument("--res", type=float, default=0.3)
ap.add_argument("--fade", type=float, default=0.25)
ap.add_argument("--epsg", type=int, default=26912)
ap.add_argument("--zoom", type=int, default=19)
ap.add_argument("--ink")
ap.add_argument("--source", nargs=5)
a = ap.parse_args()
x0, y0, x1, y1 = a.bbox
W, H = int(round((x1 - x0) / a.res)), int(round((y1 - y0) / a.res))
URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def from_tiles():
    to_ll = Transformer.from_crs(a.epsg, 4326, always_xy=True)
    E, N = np.meshgrid(x0 + (np.arange(W) + 0.5) * a.res, y1 - (np.arange(H) + 0.5) * a.res)
    lon, lat = to_ll.transform(E, N)
    n = 2 ** a.zoom
    tx = (lon + 180) / 360 * n
    ty = (1 - np.log(np.tan(np.radians(lat)) + 1 / np.cos(np.radians(lat))) / math.pi) / 2 * n
    X0, X1, Y0, Y1 = int(tx.min()), int(tx.max()), int(ty.min()), int(ty.max())
    mos = Image.new("RGB", ((X1 - X0 + 1) * 256, (Y1 - Y0 + 1) * 256))
    for j in range(Y0, Y1 + 1):
        for i in range(X0, X1 + 1):
            for attempt in range(3):
                try:
                    req = urllib.request.Request(URL.format(z=a.zoom, y=j, x=i), headers={"User-Agent": "Mozilla/5.0"})
                    mos.paste(Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=60).read())).convert("RGB"),
                              ((i - X0) * 256, (j - Y0) * 256))
                    break
                except Exception:
                    time.sleep(2 + 2 * attempt)
            else:
                raise RuntimeError("Esri tile %d/%d/%d failed" % (a.zoom, j, i))
    M = np.asarray(mos).astype(float)
    py, px = (ty - Y0) * 256 - 0.5, (tx - X0) * 256 - 0.5
    return np.stack([ndimage.map_coordinates(M[..., c], [py, px], order=1) for c in range(3)], -1)


def from_source():
    path, sx0, sy0, sx1, sy1 = a.source[0], *map(float, a.source[1:])
    src = Image.open(path).convert("RGB"); r = (sx1 - sx0) / src.size[0]
    box = ((x0 - sx0) / r, (sy1 - y1) / r, (x1 - sx0) / r, (sy1 - y0) / r)
    return np.asarray(src.transform((W, H), Image.EXTENT, box, resample=Image.BICUBIC)).astype(float)


try:
    img = from_tiles()
except Exception as e:
    if not a.source:
        raise SystemExit("%s - Esri tile server unavailable; rerun with --source <earlier export>" % e)
    print("tiles failed (%s); using --source" % e)
    img = from_source()
img = img * a.fade + 255 * (1 - a.fade)
if a.ink:
    ink = np.asarray(Image.open(a.ink).convert("L").resize((W, H))).astype(float)
    k = np.clip((150 - ink) / 150, 0, 1)
    blob = int(round(2.4 / a.res))                       # fills thicker than ~2.4 m are callouts/hatch
    solid = ndimage.binary_dilation(ndimage.binary_opening(ink < 140, structure=np.ones((blob, blob))), iterations=2)
    k[solid] *= 0.2
    k = k[..., None] * 0.85
    img = img * (1 - k) + 35 * k
Image.fromarray(img.clip(0, 255).astype(np.uint8)).save(a.out, quality=90)
print(a.out, W, H)
