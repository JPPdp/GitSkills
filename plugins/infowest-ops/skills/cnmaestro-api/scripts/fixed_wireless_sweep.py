#!/usr/bin/env python3
"""One-shot review of the fixed-wireless fleet (PMP 450, ePMP, cnWave 28 GHz) on one cnMaestro instance.

Pulls GET /devices (inventory, firmware, onboarding shells) and GET /devices/statistics for
mode=ap, bts and cpe (optionally sm), classifies every AP into a band from radio.frequency,
and prints: per-band online/offline counts and SM totals, channel-width and TDD-ratio mix,
firmware mix per product, offline APs with downtime, APs generating sync in free run, APs in
DFS CAC, online APs with zero SMs, the most saturated sectors by frame utilization, and a
cnWave 28 BTS table. With --sm it adds RSSI/SNR/modulation distributions and chronic
re-registering SMs per band.

Usage:
    python3 fixed_wireless_sweep.py --instance main
    python3 fixed_wireless_sweep.py --instance main --sm --json out.json

With --sm the --json file holds every SM row, and SM names carry the customer's account and
name, so write it to a scratch directory outside any repo checkout.

Reuses cnm.py's instance registry, env loader and OAuth client; run it from anywhere.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cnm  # noqa: E402

CNWAVE28 = "cnWave 5G Fixed"
SATURATED_DL = 90  # dl_frame_utilization percent; sustained values here mean the sector needs a split
FLAP_SESSIONS = 500  # cumulative sessions_dropped on an online SM; above this = chronic re-registration


def band(freq: object) -> str:
    """Classify a radio.frequency (MHz) into InfoWest's bands; the API has no band field."""
    try:
        f = float(freq)
    except (TypeError, ValueError):
        return "unknown"
    if f == 0:
        return "reconfiguring"  # radio mid-channel-change; re-poll rather than persist
    if 3300 <= f <= 3800:
        return "3GHz-CBRS"
    if 4900 <= f <= 5925:
        return "5GHz"
    if 5925 < f <= 7125:
        return "6GHz"
    if 24000 <= f <= 30000:
        return "28GHz"
    return f"other({f:g})"


def pct(vals: list, q: float) -> object:
    vals = sorted(v for v in vals if isinstance(v, (int, float)))
    return vals[min(int(len(vals) * q), len(vals) - 1)] if vals else None


def days(seconds: object) -> str:
    return f"{(seconds or 0) / 86400:.0f}d"


def sweep(client: cnm.Client, want_sm: bool) -> dict:
    inventory = client.paginate("/devices")
    by_mac = {d["mac"]: d for d in inventory}
    shells = [d for d in inventory if d.get("product") is None]
    aps = client.paginate("/devices/statistics", params={"mode": "ap"})
    bts = client.paginate("/devices/statistics", params={"mode": "bts"})
    cpe = client.paginate("/devices/statistics", params={"mode": "cpe"})
    sms = client.paginate("/devices/statistics", params={"mode": "sm"}) if want_sm else []

    rows = []
    for a in aps:
        r = a.get("radio") or {}
        inv = by_mac.get(a["mac"], {})
        rows.append({
            "name": a.get("name"), "mac": a["mac"], "type": a.get("type"), "product": inv.get("product"),
            "sw": inv.get("software_version"), "network": a.get("network"), "tower": a.get("tower"),
            "status": a.get("status"), "status_time": a.get("status_time"), "freq": r.get("frequency"),
            "band": band(r.get("frequency")), "cw": r.get("channel_width"), "tdd": r.get("tdd_ratio"),
            "sms": a.get("connected_sms") or 0, "dl_util": r.get("dl_frame_utilization"),
            "ul_util": r.get("ul_frame_utilization"), "sync_source": r.get("sync_source"),
            "sync_state": r.get("sync_state"), "dfs": r.get("dfs_status"), "temp": a.get("temperature"),
        })
    return {"inventory": inventory, "shells": shells, "aps": rows, "bts": bts, "cpe": cpe, "sms": sms}


def report(data: dict) -> None:
    C = collections.Counter
    aps, inventory, shells = data["aps"], data["inventory"], data["shells"]
    online = [r for r in aps if r["status"] == "online"]

    print(f"Inventory: {len(inventory)} devices; {len(shells)} are pre-claimed shells (product null, never connected)")
    print("\n== APs by family / band (online, offline, SMs on online sectors)")
    for key in sorted({(r["type"], r["band"]) for r in aps}, key=lambda k: tuple(map(str, k))):
        grp = [r for r in aps if (r["type"], r["band"]) == key]
        on = [r for r in grp if r["status"] == "online"]
        print(f"  {str(key[0]):16} {key[1]:14} online={len(on):3} offline={len(grp) - len(on):3} sms={sum(r['sms'] for r in on):5}")

    print("\n== channel width x TDD ratio (online APs)")
    for k, v in sorted(C((r["type"], r["band"], str(r["cw"]), str(r["tdd"])) for r in online).items(),
                       key=lambda kv: tuple(map(str, kv[0]))):
        print(f"  {v:4} {k}")

    print("\n== firmware mix per product (all APs)")
    for k, v in sorted(C((r["product"], r["sw"]) for r in aps).items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        print(f"  {v:4} {k[0]} {k[1]}")

    print("\n== offline APs (downtime)")
    for r in sorted((r for r in aps if r["status"] != "online"), key=lambda r: -(r["status_time"] or 0)):
        print(f"  {days(r['status_time']):>6} {r['band']:12} {str(r['network']):12} | {r['name']}")

    print("\n== PMP APs generating sync in free run (self-interference risk)")
    for r in online:
        if "Free Run" in str(r["sync_state"]):
            print(f"  {r['band']:12} {str(r['network']):12} | {r['name']} | source={r['sync_source']}")

    print("\n== APs in DFS channel-availability check right now")
    for r in online:
        if "Checking" in str(r["dfs"]):
            print(f"  {r['band']:12} {r['freq']} | {r['name']}")

    print("\n== online APs with zero SMs")
    for r in online:
        if r["sms"] == 0:
            print(f"  {str(r['type']):5} {r['band']:12} {str(r['network']):12} f={r['freq']} | {r['name']}")

    print(f"\n== saturated sectors (dl_frame_utilization >= {SATURATED_DL})")
    for r in sorted((r for r in online if (r["dl_util"] or 0) >= SATURATED_DL), key=lambda r: -(r["dl_util"] or 0)):
        print(f"  dl{r['dl_util']:>4} ul{str(r['ul_util']):>4} sms{r['sms']:>3} {r['band']:10} {r['cw']} {r['tdd']} | {r['name']}")

    if data["bts"]:
        print("\n== cnWave 28 GHz BTS")
        for b in sorted(data["bts"], key=lambda b: str(b.get("name"))):
            r = b.get("radio") or {}
            print(f"  {str(b.get('status')):7} {str(b.get('network')):10} f={r.get('frequency')} bw={r.get('bandwidth')} "
                  f"pol={str(r.get('polarization'))[:1]} dlU={r.get('dl_frame_util')} ulU={r.get('ul_frame_util')} "
                  f"cpe={b.get('connected_cpe')}/{b.get('registered_cpe')} | {b.get('name')}")
        cpe_on = [c for c in data["cpe"] if c.get("status") == "online"]
        rx = [(c.get("radio") or {}).get("dl_rx_power") for c in cpe_on]
        print(f"  CPE online={len(cpe_on)} offline={len(data['cpe']) - len(cpe_on)} "
              f"dl_rx_power p10/med/p90 = {pct(rx, .1)}/{pct(rx, .5)}/{pct(rx, .9)} dBm")

    if data["sms"]:
        sms_on = [s for s in data["sms"] if s.get("status") == "online"]
        print(f"\n== SM RF distributions ({len(sms_on)} online of {len(data['sms'])})")
        for key in sorted({(s["type"], band((s.get("radio") or {}).get("frequency"))) for s in sms_on},
                          key=lambda k: tuple(map(str, k))):
            grp = [s for s in sms_on if (s["type"], band((s.get("radio") or {}).get("frequency"))) == key]
            rad = [s.get("radio") or {} for s in grp]
            rssi = [r.get("dl_rssi") for r in rad]
            snr = [r.get("dl_snr") if r.get("dl_snr") is not None else r.get("dl_snr_v") for r in rad]
            print(f"  {str(key[0]):5} {key[1]:10} n={len(grp):5} dl_rssi p10/med/p90={pct(rssi, .1)}/{pct(rssi, .5)}/{pct(rssi, .9)} "
                  f"dl_snr p10/med={pct(snr, .1)}/{pct(snr, .5)} "
                  f"weak(<-75dBm)={sum(1 for v in rssi if isinstance(v, (int, float)) and v < -75)}")
            mod = C(r.get("dl_modulation") or r.get("dl_mcs") for r in rad)
            print(f"        dl modulation/mcs: {mod.most_common(6)}")
        flappers = [s for s in sms_on if ((s.get("radio") or {}).get("sessions_dropped") or 0) > FLAP_SESSIONS]
        print(f"\n== SMs with sessions_dropped > {FLAP_SESSIONS} (chronic re-registration): {len(flappers)}")
        for s in sorted(flappers, key=lambda s: -s["radio"]["sessions_dropped"])[:15]:
            print(f"  {s['radio']['sessions_dropped']:>5} {str(s.get('network')):12} {str(s.get('tower'))[:24]:24} "
                  f"rssi={s['radio'].get('dl_rssi')} ap={s.get('ap_mac')}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instance", help="instance slug, see `cnm.py instances` (default: CNMAESTRO_DEFAULT_INSTANCE)")
    ap.add_argument("--sm", action="store_true", help="also pull every SM's statistics (~16 MB on main)")
    ap.add_argument("--json", help="write the raw sweep data to this file")
    ap.add_argument("--insecure", action="store_true", help="skip TLS verification (self-signed on-prem)")
    args = ap.parse_args(argv)

    try:
        base_url, client_id, client_secret = cnm.resolve_instance(args)
        client = cnm.Client(base_url, client_id, client_secret, insecure=args.insecure)
        data = sweep(client, args.sm)
    except cnm.CnmError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    report(data)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1)
        print(f"\nraw data written to {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
