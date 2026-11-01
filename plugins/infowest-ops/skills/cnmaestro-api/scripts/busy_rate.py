#!/usr/bin/env python3
"""Busy rate per sector and per tower from cnMaestro's hourly AP performance history.

cnMaestro's UI shows a "Busy Index" (share of hours over 90% frame utilization) that the API
doesn't expose. This derives it: for every online AP with SMs (PMP 450 and ePMP; cnWave 28 BTSs
have no utilization series), pull the last N days of GET /devices/{mac}/performance (hourly,
paged; walked with paginate), and count the hours with radio.dl_frame_utilization (and
ul_frame_utilization, where the AP reports it) at or above the threshold. Towers are ranked by
SM-weighted busy %, so a busy sector with 80 SMs counts for more than one with 5.

Usage:
    python3 busy_rate.py --instance main
    python3 busy_rate.py --instance main --days 7 --tower "Webb Hill" --csv busy.csv

About 300 APs over 14 days takes ~1 minute with 4 workers. Run it any time of day: it reads
history, not the live reading fixed_wireless_sweep.py samples. Reuses cnm.py's instance
registry, env loader and OAuth client; run it from anywhere.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import csv
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cnm  # noqa: E402

MIN_HOURS = 48  # fewer hourly samples than this (new or long-offline AP) isn't scored
GHOST_MESSAGE = "Requested data not found."  # the ghost-AP 422, verbatim (production-integration-lessons.md §1)


def iso(t: dt.datetime) -> str:
    # /performance rejects epoch and reads a zone-less time as UTC, so always send Z
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def is_ghost(e: cnm.CnmError) -> bool:
    """True for the known ghost-AP 422, which means an empty series, not a failed pull."""
    if e.status != 422:
        return False
    try:
        return (json.loads(e.body).get("error") or {}).get("message") == GHOST_MESSAGE
    except (ValueError, AttributeError):
        return False


def score(rows: list, threshold: float) -> dict | None:
    dl = [r["radio"]["dl_frame_utilization"] for r in rows
          if (r.get("radio") or {}).get("dl_frame_utilization") is not None]
    ul = [r["radio"]["ul_frame_utilization"] for r in rows
          if (r.get("radio") or {}).get("ul_frame_utilization") is not None]
    if len(dl) < MIN_HOURS:
        return None
    s = sorted(dl)
    return {
        "hours": len(dl),
        "busy_dl": round(100 * sum(v >= threshold for v in dl) / len(dl), 1),
        "busy_ul": round(100 * sum(v >= threshold for v in ul) / len(ul), 1) if ul else None,  # ePMP 4600 has no UL series
        "p95_dl": s[max(int(0.95 * len(s)) - 1, 0)],
        "median_dl": s[len(s) // 2],
    }


def run(client: cnm.Client, days: int, threshold: float, tower: str | None, workers: int) -> list:
    aps = [a for a in client.paginate("/devices/statistics", params={"mode": "ap"})
           if a.get("status") == "online" and (a.get("connected_sms") or 0) > 0]
    if tower:
        aps = [a for a in aps if tower.lower() in f"{a.get('tower') or ''} {a.get('name') or ''}".lower()]
    stop = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    params = {"start_time": iso(stop - dt.timedelta(days=days)), "stop_time": iso(stop)}

    def one(a: dict) -> dict:
        try:
            s = score(client.paginate(f"/devices/{a['mac']}/performance", params=dict(params)), threshold)
        except cnm.CnmError as e:
            s, err = None, (None if is_ghost(e) else " ".join(str(e).split())[:200])
        else:
            err = None
        r = a.get("radio") or {}
        # an empty tower field is common; fall back to the name before " AP"
        return {"tower": a.get("tower") or (a.get("name") or "").rsplit(" AP", 1)[0], "name": a.get("name"),
                "mac": a["mac"], "type": a.get("type"), "freq": r.get("frequency"),
                "sms": a.get("connected_sms") or 0, "score": s, "error": err}

    out = []
    with cf.ThreadPoolExecutor(workers) as ex:
        for i, row in enumerate(ex.map(one, aps), 1):
            out.append(row)
            if i % 50 == 0:
                print(f"  {i}/{len(aps)} APs", file=sys.stderr)
    return out


def towers(rows: list) -> list:
    t = collections.defaultdict(list)
    for r in rows:
        if r["score"]:
            t[r["tower"]].append(r)
    res = []
    for name, L in t.items():
        sms = sum(r["sms"] for r in L)
        res.append({"tower": name, "aps": len(L), "sms": sms,
                    "weighted_busy_dl": round(sum(r["score"]["busy_dl"] * r["sms"] for r in L) / sms, 1) if sms else 0,
                    "aps_busy_25": sum(r["score"]["busy_dl"] >= 25 for r in L),
                    "worst_sector": max(L, key=lambda r: r["score"]["busy_dl"])["name"]})
    # rank by busy subscriber-hours, which favours big towers that are busy over tiny ones that are
    return sorted(res, key=lambda x: -x["weighted_busy_dl"] * x["sms"])


def report(rows: list, top: int, days: int, threshold: float) -> None:
    scored = sorted((r for r in rows if r["score"]), key=lambda r: -r["score"]["busy_dl"])
    skipped = [r for r in rows if not r["score"] and not r["error"]]
    failed = [r for r in rows if r["error"]]
    print(f"Busy rate = % of hours with frame utilization >= {threshold:g}%, last {days} days, "
          f"{len(scored)} APs scored, {len(skipped)} skipped (<{MIN_HOURS} h of data), {len(failed)} failed\n")
    print(f"== busiest sectors (top {top})")
    print(f"  {'busyDL':>6} {'busyUL':>6} {'p95':>4} {'SMs':>4}  sector")
    for r in scored[:top]:
        s = r["score"]
        ul = "-" if s["busy_ul"] is None else f"{s['busy_ul']:g}%"
        print(f"  {s['busy_dl']:>5g}% {ul:>6} {s['p95_dl']:>4.0f} {r['sms']:>4}  {r['name']}")
    print(f"\n== towers by SM-weighted busy % (top {top})")
    print(f"  {'wBusy':>6} {'SMs':>4} {'APs':>3} {'>=25%':>5}  tower (worst sector)")
    for t in towers(rows)[:top]:
        print(f"  {t['weighted_busy_dl']:>5g}% {t['sms']:>4} {t['aps']:>3} {t['aps_busy_25']:>5}  "
              f"{t['tower']} ({t['worst_sector']})")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instance", help="instance slug, see `cnm.py instances` (default: CNMAESTRO_DEFAULT_INSTANCE)")
    ap.add_argument("--days", type=int, default=14, help="history window in days (default 14; the UI uses 7)")
    ap.add_argument("--threshold", type=float, default=90, help="busy threshold, percent frame utilization (default 90)")
    ap.add_argument("--tower", help="only APs whose tower or name contains this text")
    ap.add_argument("--workers", type=int, default=4, help="concurrent /performance pulls (default 4; keep it low on prod)")
    ap.add_argument("--top", type=int, default=30, help="rows per table (default 30)")
    ap.add_argument("--json", help="write per-AP rows and the tower roll-up to this file")
    ap.add_argument("--csv", help="write one row per AP to this CSV")
    ap.add_argument("--insecure", action="store_true", help="skip TLS verification (self-signed on-prem)")
    args = ap.parse_args(argv)

    try:
        base_url, client_id, client_secret = cnm.resolve_instance(args)
        client = cnm.Client(base_url, client_id, client_secret, insecure=args.insecure)
        rows = run(client, args.days, args.threshold, args.tower, args.workers)
    except cnm.CnmError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if not rows:
        print("error: no online APs with SMs" + (f" matching --tower {args.tower!r}" if args.tower else ""),
              file=sys.stderr)
        return 1
    failed = [r for r in rows if r["error"]]
    if failed:
        print(f"warning: /performance failed for {len(failed)} of {len(rows)} APs; first: "
              f"{failed[0]['name']}: {failed[0]['error']}", file=sys.stderr)
    if len(failed) == len(rows):
        print("error: every /performance pull failed; nothing to report", file=sys.stderr)
        return 1
    report(rows, args.top, args.days, args.threshold)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"aps": rows, "towers": towers(rows)}, fh, indent=1)
        print(f"\nJSON written to {args.json}")
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["tower", "sector", "mac", "type", "freq", "sms", "hours", "busy_dl", "busy_ul", "p95_dl", "median_dl",
                        "error"])
            for r in rows:
                s = r["score"] or {}
                w.writerow([r["tower"], r["name"], r["mac"], r["type"], r["freq"], r["sms"], s.get("hours"),
                            s.get("busy_dl"), s.get("busy_ul"), s.get("p95_dl"), s.get("median_dl"), r["error"]])
        print(f"CSV written to {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
