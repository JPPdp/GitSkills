"""Vetro Drop endpoint audit.

Flags Drop cables (layer 17) whose ends aren't snapped to a valid termination
point, producing a triage workbook for the fiber design team. Read-only: GET /v3/plans and
GET /v3/features/query only, never writes to Vetro.

Settled decisions (2026-07-21 run; see the vetro-api skill,
references/recurring-workflows.md):
  - Scope: each market's 2 Engineered, 3 Built and 5 Existing Plant projects
    (renamed 2026-12-01, same IDs): SGU 70/3/90, HUR 74/60/92, CDC 73/4/94,
    RCH 71/53/96. Existing Plant holds cabinets/backbone that drops end on, so
    leaving it out would flag good drops as floating.
  - Valid endpoints = "Scenario B": Cross Connect 9, Splice Closure 19,
    NID 96, Service Location 26, MST 10, Vault w/ Splice Closure 122.
  - Endpoint points are matched across ALL plans in the scope projects.
  - CONNECT_TOL = 1 ft (snapped); 1-25 ft = near-miss; >25 ft = floating.

Usage:
  python drop_endpoint_audit.py                 # full 12-project audit
  python drop_endpoint_audit.py --projects 53,71   # subset of projects

Token: $VETRO_API_TOKEN, auto-loaded from ~/.config/infowest/.env like the other
skill CLIs. Never printed.
Output: an .xlsx if openpyxl is installed, otherwise two CSVs (stdlib fallback).
Drop names carry street addresses: point --out at a folder outside any git repo.
"""

import argparse
import csv
import datetime as dt
import email.utils
import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


def _load_infowest_env() -> None:
    """Load KEY=VALUE lines from the shared InfoWest env file into os.environ.

    Already-set environment variables win. Path: $INFOWEST_ENV, else
    $XDG_CONFIG_HOME/infowest/.env, else ~/.config/infowest/.env.
    """
    path = os.environ.get("INFOWEST_ENV") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
        "infowest", ".env")
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, _, value = line.partition("=")
                os.environ.setdefault(name.strip(), value.strip().strip("'\""))
    except OSError:
        pass


_load_infowest_env()

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
except ImportError:  # stdlib-only fallback: CSVs instead of a formatted workbook
    Workbook = None

BASE = "https://api.vetro.io"

DEFAULT_PROJECTS = [3, 4, 53, 60, 70, 71, 73, 74, 90, 92, 94, 96]
DROP_LAYER = 17
# Scenario B (default): the literal 4 layers + MST + Vault w/ Splice Closure
DEFAULT_ENDPOINT_LAYERS = [9, 19, 96, 26, 10, 122]
# Structures a dangling end might be sitting on (context for the triage list)
ENRICH_LAYERS = [42, 41, 28, 22, 43, 27]

LAYER_LABELS = {
    9: "Cross Connect", 19: "Splice Closure", 96: "NID", 26: "Service Location",
    10: "MST", 122: "Vault w/ Splice Closure", 42: "Pedestal", 41: "Vault",
    28: "Flower Pot", 22: "Junction", 43: "Cabinet", 27: "Manhole",
}

CONNECT_TOL_FT = 1.0
NEAR_MISS_FT = 25.0
SEARCH_CAP_FT = 300.0   # stop looking for a "nearest" beyond this
PLAN_CHUNK = 40
PAGE_LIMIT = 50000
FT_PER_M = 1 / 0.3048


# ---------------------------------------------------------------- HTTP layer

def retry_delay(retry_after, attempt: int) -> float:
    """Seconds to wait: Retry-After as delta-seconds or HTTP-date, else exponential backoff."""
    if retry_after:
        try:
            return max(0.0, float(retry_after))
        except ValueError:
            try:
                return max(0.0, email.utils.parsedate_to_datetime(retry_after).timestamp() - time.time())
            except (TypeError, ValueError):
                pass
    return min(60.0, 2.0 * (2 ** attempt))


def api_get(path, params, token):
    """GET with exponential backoff (7 retries, 2s base, 60s cap, jitter)."""
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}" if params else f"{BASE}{path}"
    last_err = None
    for attempt in range(8):
        req = urllib.request.Request(url, headers={"token": token})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code == 429 or e.code >= 500:
                delay = retry_delay(e.headers.get("Retry-After"), attempt)
                time.sleep(delay + random.uniform(0, 0.5))
                continue
            body = e.read().decode("utf-8", "replace")[:500]
            raise SystemExit(f"HTTP {e.code} on {path}: {body}")
        except urllib.error.URLError as e:
            last_err = e
            time.sleep(min(60.0, 2.0 * (2 ** attempt)) + random.uniform(0, 0.5))
    raise SystemExit(f"Giving up on {path} after retries: {last_err}")


def fetch_features(plan_ids, layer_ids, token, tag):
    """All features for the given plans/layers, chunked and paginated."""
    out = []
    chunks = [plan_ids[i:i + PLAN_CHUNK] for i in range(0, len(plan_ids), PLAN_CHUNK)]
    for ci, chunk in enumerate(chunks, 1):
        offset = 0
        while True:
            page = api_get("/v3/features/query", {
                "plan_ids": ",".join(map(str, chunk)),
                "layer_ids": ",".join(map(str, layer_ids)),
                "limit": PAGE_LIMIT,
                "offset": offset,
            }, token)
            out.extend(page)
            if len(page) < PAGE_LIMIT:
                break
            offset += PAGE_LIMIT
        print(f"  {tag}: chunk {ci}/{len(chunks)} -> {len(out)} features so far")
    return out


# ------------------------------------------------------------ geometry utils

def line_ends(geom):
    """First/last coordinate of a LineString or MultiLineString, else None."""
    if not geom:
        return None
    if geom.get("type") == "LineString":
        c = geom.get("coordinates") or []
        if len(c) >= 2:
            return c[0], c[-1]
    elif geom.get("type") == "MultiLineString":
        parts = [p for p in (geom.get("coordinates") or []) if p]
        if parts:
            return parts[0][0], parts[-1][-1]
    return None


class GridIndex:
    """Uniform-grid nearest-neighbor index in a local feet frame."""

    CELL_FT = 50.0

    def __init__(self, ref_lat):
        self.ft_lat = 111320.0 * FT_PER_M          # ft per degree latitude
        self.ft_lon = 111320.0 * math.cos(math.radians(ref_lat)) * FT_PER_M
        self.cells = {}

    def _xy(self, lon, lat):
        return lon * self.ft_lon, lat * self.ft_lat

    def add(self, lon, lat, payload):
        x, y = self._xy(lon, lat)
        key = (int(x // self.CELL_FT), int(y // self.CELL_FT))
        self.cells.setdefault(key, []).append((x, y, payload))

    def nearest(self, lon, lat, cap_ft=SEARCH_CAP_FT):
        """(distance_ft, payload) of the nearest point within cap_ft, else (None, None)."""
        x, y = self._xy(lon, lat)
        cx, cy = int(x // self.CELL_FT), int(y // self.CELL_FT)
        best_d, best_p = None, None
        max_ring = int(cap_ft // self.CELL_FT) + 1
        for ring in range(max_ring + 1):
            # once a hit is confirmed closer than anything a farther ring could hold, stop
            if best_d is not None and best_d <= (ring - 1) * self.CELL_FT:
                break
            for dx in range(-ring, ring + 1):
                for dy in range(-ring, ring + 1):
                    if max(abs(dx), abs(dy)) != ring:
                        continue
                    for px, py, payload in self.cells.get((cx + dx, cy + dy), ()):
                        d = math.hypot(px - x, py - y)
                        if best_d is None or d < best_d:
                            best_d, best_p = d, payload
        if best_d is None or best_d > cap_ft:
            return None, None
        return best_d, best_p


# ----------------------------------------------------------------- the audit

def feature_name(props):
    for key in ("ID", "Name", "Label"):
        v = props.get(key)
        if v not in (None, ""):
            return str(v)
    return ""


def classify(dist):
    if dist is not None and dist <= CONNECT_TOL_FT:
        return "Snapped"
    if dist is not None and dist <= NEAR_MISS_FT:
        return "Near-miss"
    return "Floating"


def run(projects, endpoint_layers, out_dir, token):
    print("Fetching projects/plans ...")
    plans_resp = api_get("/v3/plans", None, token)
    proj_labels = {p["id"]: p["label"] for p in plans_resp.get("projects", [])}
    scope_plans = [p for p in plans_resp.get("plans", []) if p.get("project_id") in projects]
    plan_info = {p["id"]: p for p in scope_plans}
    plan_ids = sorted(plan_info)
    print(f"  {len(plan_ids)} plans across projects "
          f"{', '.join(str(p) + ' ' + proj_labels.get(p, '?') for p in projects)}")
    if not plan_ids:
        raise SystemExit("No plans found for the requested projects.")

    print("Fetching Drop cables (layer 17) ...")
    drops = [f for f in fetch_features(plan_ids, [DROP_LAYER], token, "drops")
             if line_ends(f.get("geometry"))]
    print(f"  {len(drops)} drops with usable geometry")

    print("Fetching valid endpoint points ...")
    endpoints = fetch_features(plan_ids, endpoint_layers, token, "endpoints")
    print("Fetching enrichment structures ...")
    enrich = fetch_features(plan_ids, ENRICH_LAYERS, token, "structures")

    all_lats = [f["geometry"]["coordinates"][1] for f in endpoints
                if (f.get("geometry") or {}).get("type") == "Point"]
    ref_lat = sum(all_lats) / len(all_lats) if all_lats else 37.1
    ep_index, st_index = GridIndex(ref_lat), GridIndex(ref_lat)
    for f in endpoints:
        g = f.get("geometry") or {}
        if g.get("type") == "Point":
            lon, lat = g["coordinates"][:2]
            ep_index.add(lon, lat, f["x-vetro"].get("layer_id"))
    for f in enrich:
        g = f.get("geometry") or {}
        if g.get("type") == "Point":
            lon, lat = g["coordinates"][:2]
            st_index.add(lon, lat, f["x-vetro"].get("layer_id"))

    print("Classifying drop ends ...")
    flagged = []
    counts = {"Snapped": 0, "Near-miss": 0, "Floating": 0}
    for f in drops:
        ends = line_ends(f["geometry"])
        xv = f.get("x-vetro", {})
        plan = plan_info.get(xv.get("plan_id"), {})
        row = {
            "vetro_id": xv.get("vetro_id", ""),
            "name": feature_name(f.get("properties", {})),
            "project": proj_labels.get(plan.get("project_id"), str(plan.get("project_id", ""))),
            "plan": plan.get("label", str(xv.get("plan_id", ""))),
            "ends": [],
            "worst": "Snapped",
        }
        bad = False
        for label, (lon, lat) in zip(("A", "B"), ends):
            d, ep_layer = ep_index.nearest(lon, lat)
            cat = classify(d)
            counts[cat] += 1
            end = {"end": label, "cat": cat, "dist": d, "ep_layer": ep_layer,
                   "lon": lon, "lat": lat, "on_layer": None, "on_dist": None}
            if cat != "Snapped":
                bad = True
                sd, sl = st_index.nearest(lon, lat)
                end["on_layer"], end["on_dist"] = sl, sd
            severity = {"Snapped": 0, "Near-miss": 1, "Floating": 2}
            if severity[cat] > severity[row["worst"]]:
                row["worst"] = cat
            row["ends"].append(end)
        if bad:
            flagged.append(row)

    print(f"  ends: {counts} | flagged drops: {len(flagged)}")
    path = write_workbook(flagged, counts, len(drops), projects, endpoint_layers,
                          proj_labels, out_dir)
    print(f"Wrote {path}")
    return path


# -------------------------------------------------------------- Excel output

FILL = {} if Workbook is None else {
    "Near-miss": PatternFill("solid", fgColor="FFF2CC"),   # soft yellow
    "Floating": PatternFill("solid", fgColor="F8CBAD"),    # soft orange/red
}


def write_workbook(flagged, end_counts, n_drops, projects, endpoint_layers,
                   proj_labels, out_dir):
    today = dt.date.today().isoformat()
    rows = [
        ("Vetro Drop Endpoint Audit", today),
        (),
        ("Scope projects", ", ".join(f"{p} {proj_labels.get(p, '?')}" for p in projects)),
        ("Valid endpoint layers", ", ".join(f"{l} {LAYER_LABELS.get(l, '?')}" for l in endpoint_layers)),
        ("Snapped tolerance (ft)", CONNECT_TOL_FT),
        ("Near-miss band (ft)", f"{CONNECT_TOL_FT} - {NEAR_MISS_FT}"),
        (),
        ("Drops audited", n_drops),
        ("Drops flagged", len(flagged)),
        (),
        ("Drop ends snapped", end_counts["Snapped"]),
        ("Drop ends near-miss (need snapping)", end_counts["Near-miss"]),
        ("Drop ends floating (circuit/design issue)", end_counts["Floating"]),
        (),
        ("Flagged by project", ""),
    ]
    by_proj = {}
    for row in flagged:
        by_proj[row["project"]] = by_proj.get(row["project"], 0) + 1
    rows += [(proj, n) for proj, n in sorted(by_proj.items(), key=lambda kv: -kv[1])]

    headers = ["Vetro ID", "Drop Name", "Project", "Plan", "Worst Category",
               "End A Status", "End A Dist to Valid (ft)", "End A Nearest Valid Layer",
               "End A Sits On", "End A Lat", "End A Lon",
               "End B Status", "End B Dist to Valid (ft)", "End B Nearest Valid Layer",
               "End B Sits On", "End B Lat", "End B Lon"]

    def end_cols(e):
        dist = round(e["dist"], 1) if e["dist"] is not None else ""
        ep = LAYER_LABELS.get(e["ep_layer"], "") if e["ep_layer"] else ""
        if e["cat"] == "Snapped":
            return [e["cat"], dist, ep, "", round(e["lat"], 7), round(e["lon"], 7)]
        if e["on_layer"] is not None:
            on = f"{LAYER_LABELS.get(e['on_layer'], e['on_layer'])} ({e['on_dist']:.1f} ft)"
        else:
            on = f"nothing within {SEARCH_CAP_FT:.0f} ft"
        return [e["cat"], dist if dist != "" else f">{SEARCH_CAP_FT:.0f}", ep, on,
                round(e["lat"], 7), round(e["lon"], 7)]

    order = {"Floating": 0, "Near-miss": 1}
    flagged.sort(key=lambda r: (order.get(r["worst"], 2), r["project"], r["plan"], r["name"]))
    data = [[row["vetro_id"], row["name"], row["project"], row["plan"], row["worst"]]
            + end_cols(row["ends"][0]) + end_cols(row["ends"][1]) for row in flagged]

    if Workbook is None:
        base = os.path.join(out_dir, f"Vetro_Drop_Endpoint_Audit_{today}")
        with open(base + "_summary.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(list(r) for r in rows)
        with open(base + "_flagged.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(headers)
            w.writerows(data)
        print("openpyxl not installed -- wrote CSVs instead of a workbook")
        return base + "_flagged.csv"

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    for r in rows:
        ws.append(list(r) if r else [])
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 60

    ws2 = wb.create_sheet("Flagged Drops")
    ws2.append(headers)
    for c in ws2[1]:
        c.font = Font(bold=True)
    for row, vals in zip(flagged, data):
        ws2.append(vals)
        fill = FILL.get(row["worst"])
        if fill:
            for c in ws2[ws2.max_row]:
                c.fill = fill

    ws2.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws2.max_row}"
    ws2.freeze_panes = "A2"
    widths = [38, 34, 24, 34, 14, 11, 10, 20, 26, 12, 12, 11, 10, 20, 26, 12, 12]
    for i, w in enumerate(widths, 1):
        ws2.column_dimensions[get_column_letter(i)].width = w

    path = os.path.join(out_dir, f"Vetro_Drop_Endpoint_Audit_{today}.xlsx")
    wb.save(path)
    return path


def main():
    ap = argparse.ArgumentParser(description="Audit Vetro Drop cable endpoints (read-only).")
    ap.add_argument("--projects", default=",".join(map(str, DEFAULT_PROJECTS)),
                    help="Comma-separated Vetro project IDs (default: the 12 market projects)")
    ap.add_argument("--endpoint-layers", default=",".join(map(str, DEFAULT_ENDPOINT_LAYERS)),
                    help="Comma-separated valid-endpoint layer IDs (default: Scenario B)")
    ap.add_argument("--out", default=".",
                    help="Output directory for the workbook (default: current directory; keep it outside any git repo, drop names carry street addresses)")
    args = ap.parse_args()

    token = os.environ.get("VETRO_API_TOKEN")
    if not token:
        sys.exit("VETRO_API_TOKEN is not set in the environment.")

    projects = [int(x) for x in args.projects.split(",") if x.strip()]
    endpoint_layers = [int(x) for x in args.endpoint_layers.split(",") if x.strip()]
    run(projects, endpoint_layers, args.out, token)


if __name__ == "__main__":
    main()
