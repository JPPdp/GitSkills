#!/usr/bin/env python3
"""Side-by-side cnHeat prequal probe for one lat/lon.

Runs building_analysis three ways (both heights, AGL only, clutter only) plus
point_analysis against one product set and prints one row per prediction so you
can see which mount height is doing the work. All four calls are free.

    python3 scripts/prequal_probe.py --lat 37.0965 --lon -113.5684
    python3 scripts/prequal_probe.py --lat 37.0965 --lon -113.5684 --product cn60 --hac 3 --hag 15

Reads credentials exactly like cnh.py (same env file, same --product routing).
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cnh  # noqa: E402

BASE_URL = os.environ.get("CNHEAT_BASE_URL", cnh.DEFAULT_BASE_URL)


def building(client: cnh.Client, lat: float, lon: float, hac: int, hag: int) -> dict:
    body = {"lat": lat, "lon": lon, "height_above_clutter(ft)": hac, "height_above_ground(ft)": hag}
    try:
        return client.request("POST", "/api/v1/prequal/building_analysis", body=body)
    except cnh.CnhError as exc:
        return {"error": str(exc).splitlines()[-1][:120]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--product", help="product slug (CNHEAT_<SLUG>_CLIENT_ID); default per cnh.py")
    ap.add_argument("--hac", type=int, default=3, help="height above clutter, ft (default 3)")
    ap.add_argument("--hag", type=int, default=12, help="height above ground, ft (default 12)")
    args = ap.parse_args(argv)

    cnh._load_infowest_env()
    try:
        cid, sec = cnh.resolve_credentials(args.product)
        client = cnh.Client(BASE_URL, cid, sec)

        runs = {
            "both": building(client, args.lat, args.lon, args.hac, args.hag),
            f"AGL{args.hag}": building(client, args.lat, args.lon, -1, args.hag),
            f"HAC{args.hac}": building(client, args.lat, args.lon, args.hac, -1),
        }
        point = client.request("GET", "/api/v1/prequal/point_analysis/",
                               params={"lat": args.lat, "lon": args.lon, "unit": "ft"})
    except cnh.CnhError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    clutter = point.get("clutter")
    print(f"point clutter: {clutter} ft" + ("  (9999 = no data)" if clutter == 9999 else ""))
    for label, r in runs.items():
        if "error" in r:
            print(f"building {label:>6}: {r['error']}")
        elif not r.get("coverage"):
            print(f"building {label:>6}: 200, empty coverage (nothing at this height)")

    # One row per prediction: building max_los/max_nlos per run, then point heights.
    rows: dict[str, dict] = {}
    for label, r in runs.items():
        for c in r.get("coverage", []) or []:
            rows.setdefault(c["name"], {})[label] = f"{c['max_los']}/{c['max_nlos']}"
    for site in point.get("sites", []):
        for p in site.get("predictions", []):
            nlos = {k: v for k, v in (p.get("nlos_heights") or {}).items() if v != 9999}
            if p.get("los_signal", -255) == -255 and not nlos and p["prediction_name"] not in rows:
                continue  # no signal at any height and no building hit: pure noise
            best_nlos = min(nlos.items(), key=lambda kv: kv[1]) if nlos else None
            los_h = p.get("los_height")
            agl = (los_h + clutter) if (los_h not in (None, 9999) and clutter not in (None, 9999)) else None
            rows.setdefault(p["prediction_name"], {})["point"] = (
                f"LOS {p.get('los_signal')} @ {los_h} ft over clutter"
                + (f" ({agl} ft AGL)" if agl is not None else "")
                + (f"; NLOS {best_nlos[0]} dBm needs {best_nlos[1]} ft AGL" if best_nlos else "")
            )

    labels = list(runs)
    print()
    print("prediction".ljust(46) + "".join(l.rjust(12) for l in labels) + "  point (los/nlos)")
    for name in sorted(rows):
        v = rows[name]
        print(name[:45].ljust(46) + "".join(v.get(l, "-").rjust(12) for l in labels) + "  " + v.get("point", "-"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
