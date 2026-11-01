#!/usr/bin/env python3
"""Flap history and onset detection for one cnWave 60 GHz link.

A flapping link is diagnosed from the `link_up` counter in the per-link /performance series,
not from its current state: the counter climbs while the link holds and resets to a small
value on every re-ignition, so a run of monotonically increasing samples is a stable period
and each decrease is one flap. That makes it possible to say when the trouble started, which
is usually the question behind "it's been bouncing lately".

Prints per-day flap counts, median SNR/MCS, the modal beam index, the timestamp of the first
flap in the window, and — with --siblings — the same flap counts for every other link on the
same node, which separates "this link is sick" from "this radio/sector is sick".

Usage:
    python3 cnwave60_link_flaps.py --instance cnwave60 --network E2E-WCO-Example --link SITEA-SITEB
    python3 cnwave60_link_flaps.py --instance cnwave60 --network E2E-WCO-Example --link SITEA-SITEB --days 30
    python3 cnwave60_link_flaps.py --instance cnwave60 --network E2E-WCO-Example --link SITEA-SITEB --siblings
    python3 cnwave60_link_flaps.py --instance cnwave60 --network E2E-WCO-Example --list

Reuses cnm.py's instance registry, env loader and OAuth client; run it from anywhere.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import statistics
import sys
import zoneinfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cnm  # noqa: E402

# Per-day buckets are operator days, not the server's: stamps carry the server offset (-06:00).
try:
    DAY_TZ, DAY_TZ_NAME = zoneinfo.ZoneInfo("America/Denver"), "America/Denver"
except zoneinfo.ZoneInfoNotFoundError:  # Windows without the tzdata package
    DAY_TZ, DAY_TZ_NAME = datetime.timezone.utc, "UTC"


def _rows(resp: object) -> list:
    """Unwrap {"data": [...]}; --all-style paginate() already returns a bare list."""
    if isinstance(resp, dict):
        return resp.get("data") or []
    return resp or []


def window(days: int) -> tuple[str, str]:
    """ISO-8601 start/stop with an explicit local offset (/performance misreads naive stamps as UTC)."""
    now = datetime.datetime.now().astimezone()
    return (now - datetime.timedelta(days=days)).isoformat(timespec="seconds"), now.isoformat(timespec="seconds")


def node_macs(client: cnm.Client, nid: str) -> dict:
    """Map node name -> device MAC. Link rows carry per-sector MACs (first octet 12:/22:),
    but /performance and /links/{name}/... want the device's base MAC, so resolve by name."""
    return {d["name"]: d["mac"] for d in _rows(client.paginate("/devices", params={"network": nid})) if d.get("mac")}


def link_series(client: cnm.Client, mac: str, link: str, start: str, stop: str) -> list:
    """Time series for one link, oldest-first, as one list per end.

    /performance returns two rows per timestamp — one per direction — but unlike /statistics it
    carries no `direction` field, so the ends are told apart by their order within a timestamp,
    which the API keeps stable. Grouping on anything else (beam index, EIRP) shatters the series,
    because those are exactly the values that move on a link worth investigating.
    """
    rows = _rows(client.paginate(
        f"/cnwave60/devices/{mac}/links/{link}/performance",
        params={"start_time": start, "stop_time": stop},
    ))
    by_ts: dict = collections.defaultdict(list)
    for r in rows:
        by_ts[r.get("ts") or ""].append(r)
    ends: list = []
    for ts in sorted(by_ts):
        for slot, r in enumerate(by_ts[ts]):
            while len(ends) <= slot:
                ends.append([])
            ends[slot].append(r)
    return ends


def flaps(series: list) -> list:
    """Timestamps where link_up reset, i.e. the link re-ignited since the previous sample."""
    out, prev = [], None
    for r in series:
        up = r.get("link_up")
        if up is None:
            continue
        if prev is not None and up < prev:
            out.append(r.get("ts"))
        prev = up
    return out


def day_of(ts: str) -> str:
    """Calendar day of a server timestamp in DAY_TZ; a stamp without an offset keeps its own date."""
    try:
        t = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return ts[:10]
    return t.astimezone(DAY_TZ).date().isoformat() if t.tzinfo else ts[:10]


def summarize(series: list) -> list:
    """One row per day: flap count, median SNR/MCS, modal beam index."""
    days: dict = collections.defaultdict(list)
    for r in series:
        days[day_of(r.get("ts") or "")].append(r)
    flap_days = collections.Counter(day_of(ts) for ts in flaps(series) if ts)
    rows = []
    for day in sorted(days):
        rs = days[day]
        snr = [r["snr"] for r in rs if r.get("snr") is not None]
        mcs = [r["rx_mcs"] for r in rs if r.get("rx_mcs") is not None]
        beams = [round(r["rx_beam_index"]) for r in rs if r.get("rx_beam_index") is not None]
        rows.append({
            "day": day,
            "flaps": flap_days.get(day, 0),
            "snr": statistics.median(snr) if snr else None,
            "mcs": statistics.median(mcs) if mcs else None,
            "beam": collections.Counter(beams).most_common(1)[0][0] if beams else None,
            "samples": len(rs),
        })
    return rows


def fmt(v: object, spec: str = "") -> str:
    return "-" if v is None else format(v, spec)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Flap history and onset detection for one cnWave 60 GHz link.")
    p.add_argument("--instance", help="instance slug (normally cnwave60)")
    p.add_argument("--network", required=True, help="E2E network id, e.g. E2E-WCO-StGeorgeEast")
    p.add_argument("--link", help="link name or a substring of it")
    p.add_argument("--list", action="store_true", help="list the network's links and exit")
    p.add_argument("--days", type=int, default=14, help="lookback window in days (default 14)")
    p.add_argument("--siblings", action="store_true", help="also flap-count every other link on the same node")
    p.add_argument("--insecure", action="store_true", help="disable TLS verification")
    p.add_argument("--timeout", type=float, default=30.0)
    args = p.parse_args(argv)

    if not args.link and not args.list:
        p.error("--link is required unless --list is given")

    try:
        base, cid, secret = cnm.resolve_instance(args)
        client = cnm.Client(base, cid, secret, insecure=args.insecure, timeout=args.timeout)
        links = _rows(client.paginate(f"/cnwave60/networks/{args.network}/links"))

        if args.list:
            for l in sorted(links, key=lambda x: x.get("name", "")):
                print(f"{l.get('status','?'):8} {l.get('type',''):9} ign={l.get('ignition_attempts',0):<6} {l.get('name')}")
            return 0

        matches = [l for l in links if args.link.lower() in (l.get("name") or "").lower()]
        if not matches:
            raise cnm.CnmError(f"no link on {args.network} matching {args.link!r} (try --list)")
        if len(matches) > 1:
            raise cnm.CnmError("ambiguous --link; matched:\n  " + "\n  ".join(m["name"] for m in matches))
        link = matches[0]
        if link.get("type") == "Wired":
            print(f"note: {link['name']} is a Wired link (DN-to-DN cable); RF fields will be empty.", file=sys.stderr)

        macs = node_macs(client, args.network)
        # Remember which end resolved: --siblings must query the node the MAC belongs to.
        node = next((n for n in (link.get("a_node_name"), link.get("z_node_name")) if macs.get(n)), None)
        mac = macs.get(node)
        if not mac:
            raise cnm.CnmError(f"could not resolve a device MAC for either end of {link['name']}")

        start, stop = window(args.days)
        ends = link_series(client, mac, link["name"], start, stop)
    except cnm.CnmError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print(f"{link['name']}")
    print(f"  {link.get('a_node_name')} <-> {link.get('z_node_name')}   {link.get('distance')} m   "
          f"status={link.get('status')}  up={link.get('link_status_time_in_sec')}s  "
          f"ignition_attempts={link.get('ignition_attempts')}")
    if DAY_TZ_NAME == "UTC":
        print("warning: tzdata missing (pip install tzdata); days are bucketed in UTC", file=sys.stderr)
    print(f"  window: {start} .. {stop}   days: {DAY_TZ_NAME}\n")

    # A drop takes both directions down, so flap counts come from one end; RF differs per end.
    for i, series in enumerate(ends):
        beams = [round(r["rx_beam_index"]) for r in series if r.get("rx_beam_index") is not None]
        label = f"end {i + 1}" + (f" (modal beam {collections.Counter(beams).most_common(1)[0][0]})" if beams else "")
        print(f"  {label} — /statistics on this link names the two directions")
        print(f"    {'day':12}{'flaps':>6}{'snr':>7}{'mcs':>7}{'beam':>6}{'samples':>9}")
        for r in summarize(series):
            print(f"    {r['day']:12}{r['flaps']:>6}{fmt(r['snr'], '>7.1f')}{fmt(r['mcs'], '>7.1f')}"
                  f"{fmt(r['beam'], '>6')}{r['samples']:>9}")
        first = flaps(series)
        print(f"    first flap in window: {first[0] if first else 'none — link held the whole window'}\n")

    if args.siblings:
        # Same-node comparison: if the siblings are clean, the fault is this path, not the radio.
        sibs = [l for l in links
                if l.get("name") != link["name"] and l.get("type") != "Wired"
                and node in (l.get("a_node_name"), l.get("z_node_name"))]
        print(f"  siblings on {node} ({len(sibs)}):")
        for s in sibs:
            try:
                ss = link_series(client, mac, s["name"], start, stop)
            except cnm.CnmError as e:
                print(f"    {s['name'][:58]:58} ! {str(e).splitlines()[0]}")
                continue
            n = len(flaps(ss[0])) if ss else 0
            snr = [r["snr"] for v in ss for r in v if r.get("snr") is not None]
            print(f"    {s['name'][:58]:58} flaps={n:<5} medSNR={statistics.median(snr):.1f}" if snr
                  else f"    {s['name'][:58]:58} flaps={n:<5} medSNR=-")
    return 0


if __name__ == "__main__":
    sys.exit(main())
