#!/usr/bin/env python3
"""Roll Preseem's per-AP scores up to one row per tower site.

Reads /model/v1/access_point_scores once (every vendor: Cambium PMP/ePMP and Ubiquiti alike,
which cnMaestro can't show) and, for each site with online APs, reports subscribers,
subscribers on APs with ap_health_score below the cut-off, sectors with no subscriber capacity
left, sectors short on airtime, summed subscriber_capacity (negative = oversold), mean latency,
and the band mix. Sites are ranked by a score that weights churn risk, blocked sales and size:

    50 x (share of subs on unhealthy APs) + 30 x (share of sectors full) + 20 x min(subs, 600)/600

These are Preseem's current scores, not a busy-hour history; pair with cnmaestro-api's
busy_rate.py for Cambium sectors. Usage:

    python3 site_rollup.py
    python3 site_rollup.py --min-subs 60 --top 25 --csv sites.csv
    python3 site_rollup.py --site "Webb Hill"      # per-AP detail for matching sites

Reuses preseem.py's env loading and HTTP client; run it from anywhere.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import preseem  # noqa: E402

HEALTH_CUTOFF = 5.0  # ap_health_score is 0-10; below 5 Preseem rates the AP poor
LOW_AIRTIME = 40.0   # airtime_remaining_tx percent; below this the sector is close to full


def num(v: object, default: float | None = None) -> float | None:
    # default only for a missing value; `num(v) or default` would turn a real 0 into the default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def band(a: dict) -> str:
    f = num(a.get("frequency"))
    return "?" if f is None else "3G" if f < 4000 else "5G"


def fmt(v: object, spec: str) -> str:
    """Format a score, or '-' when Preseem has none (so it can't pass for a real 0)."""
    n = num(v)
    return "-".rjust(len(format(0.0, spec))) if n is None else format(n, spec)


def rollup(aps: list, min_subs: int) -> list:
    by_site = collections.defaultdict(list)
    for a in aps:
        if a.get("status") == "Online":
            by_site[a.get("site_name") or "(no site)"].append(a)
    rows = []
    for site, L in by_site.items():
        subs = sum(int(a.get("connections") or 0) for a in L)
        if subs < min_subs:
            continue
        unhealthy = sum(int(a.get("connections") or 0) for a in L
                        if num(a.get("ap_health_score"), 10) < HEALTH_CUTOFF)
        # an unscored sector (no subscriber_capacity) is not counted as full
        full = sum(1 for a in L if num(a.get("subscriber_capacity"), 1) <= 0)
        lat = [v for v in (num(a.get("latency")) for a in L) if v is not None]
        bands = collections.Counter(band(a) for a in L)
        # subs is 0 only with --min-subs 0 (every online AP at the site has no connections)
        score = (50 * unhealthy / subs if subs else 0) + 30 * full / len(L) + 20 * min(subs, 600) / 600
        rows.append({
            "site": site, "aps": len(L), "subs": subs, "unhealthy_subs": unhealthy, "full_sectors": full,
            "low_airtime_sectors": sum(1 for a in L if num(a.get("airtime_remaining_tx"), 100) < LOW_AIRTIME),
            "capacity_headroom": sum(int(num(a.get("subscriber_capacity")) or 0) for a in L),
            "latency_ms": round(statistics.mean(lat)) if lat else None,
            "bands": " ".join(f"{k}:{v}" for k, v in sorted(bands.items())), "score": round(score, 1),
        })
    return sorted(rows, key=lambda r: -r["score"])


def detail(aps: list, match: str) -> None:
    hits = [a for a in aps if match.lower() in (a.get("site_name") or "").lower() and a.get("status") == "Online"]
    for site in sorted({a["site_name"] for a in hits}):
        print(f"== {site}")
        for a in sorted((a for a in hits if a["site_name"] == site), key=lambda a: num(a.get("ap_health_score"), 10)):
            print(f"  health {fmt(a.get('ap_health_score'), '4.1f')}  rf {fmt(a.get('rf_score'), '4.1f')}  "
                  f"air {fmt(a.get('airtime_remaining_tx'), '3.0f')}%  cap {a.get('subscriber_capacity')!s:>4}  "
                  f"subs {a.get('connections')!s:>3}  {a.get('frequency')} MHz  {a.get('model_name')}  {a.get('name')}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min-subs", type=int, default=60, help="skip sites with fewer subscribers (default 60)")
    ap.add_argument("--top", type=int, default=30, help="rows to print (default 30)")
    ap.add_argument("--site", help="print per-AP detail for sites whose name contains this text")
    ap.add_argument("--json", help="write all site rows to this file")
    ap.add_argument("--csv", help="write all site rows to this CSV")
    args = ap.parse_args(argv)

    preseem.load_dotenv()
    preseem._load_infowest_env()
    key = os.environ.get(preseem.ENV_KEY, "").strip()
    if not key:
        print(f"error: {preseem.ENV_KEY} is not set (see .env.sample)", file=sys.stderr)
        return 2
    base = os.environ.get("PRESEEM_BASE_URL", preseem.DEFAULT_BASE_URL)
    try:
        payload = preseem.get_json(base, "/model/v1/access_point_scores", key)
    except preseem.PreseemError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    aps = payload.get("data", payload) if isinstance(payload, dict) else payload
    preseem.warn_if_paged(payload, aps)

    if args.site:
        detail(aps, args.site)
        return 0
    rows = rollup(aps, args.min_subs)
    print(f"{len(rows)} sites with >= {args.min_subs} subscribers on online APs; "
          f"unhealthy = ap_health_score < {HEALTH_CUTOFF:g}, full = subscriber_capacity <= 0\n")
    print(f"{'score':>5} {'subs':>5} {'unhl':>5} {'full':>7} {'head':>5} {'lat':>4}  site (bands)")
    for r in rows[:args.top]:
        print(f"{r['score']:>5} {r['subs']:>5} {r['unhealthy_subs']:>5} {r['full_sectors']:>3}/{r['aps']:<3} "
              f"{r['capacity_headroom']:>5} {'-' if r['latency_ms'] is None else r['latency_ms']:>4}  {r['site']} ({r['bands']})")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, indent=1)
        print(f"\nJSON written to {args.json}")
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["site"])
            w.writeheader()
            w.writerows(rows)
        print(f"CSV written to {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
