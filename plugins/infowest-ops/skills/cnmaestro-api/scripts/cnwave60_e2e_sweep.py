#!/usr/bin/env python3
"""Fleet-wide health sweep of every cnWave 60 GHz E2E controller on one cnMaestro instance.

For each network returned by GET /networks it pulls the controller record, the controller
configuration, all links (paged), all devices (paged) and the firmware inventory, then prints
one row per controller: version, sync state, deployment type, node/link counts, offline
counts, parked links (linkAutoIgnite=false), chronic flappers, and the firmware mix.

Usage:
    python3 cnwave60_e2e_sweep.py --instance cnwave60            # table
    python3 cnwave60_e2e_sweep.py --instance cnwave60 --json out.json
    python3 cnwave60_e2e_sweep.py --instance cnwave60 --network E2E-WCO-StGeorgeEast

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

FLAP_THRESHOLD = 100  # ignition_attempts above this on an offline link = chronic, not today's outage


def _data(resp: dict | list) -> object:
    """Unwrap the {"data": ...} envelope; some endpoints (controller/configuration) have none."""
    if isinstance(resp, dict) and "data" in resp:
        return resp["data"]
    return resp


def sweep_network(client: cnm.Client, nid: str) -> dict:
    row: dict = {"network": nid, "errors": {}}

    try:
        ctl = _data(client.request("GET", f"/cnwave60/networks/{nid}/controller"))
        ctl = ctl.get("controller") if isinstance(ctl, dict) else None
    except cnm.CnmError as e:
        ctl, row["errors"]["controller"] = None, str(e).splitlines()[0]
    # "default" and other placeholder networks come back with no controller object at all.
    if not ctl:
        row["placeholder"] = True
        return row
    row.update(
        version=ctl.get("version"),
        deployment=ctl.get("deployment"),
        sync=ctl.get("topology_sync_status"),
        last_sync=ctl.get("last_topology_sync_time"),
        clock=ctl.get("system_clock"),
        mgmt=ctl.get("management_address"),
        ipv6=ctl.get("ipv6_address"),
        seed_prefix=ctl.get("seed_prefix"),
        prefix_alloc=ctl.get("prefix_allocation"),
    )

    # Config is the raw controller JSON (no envelope). A dead controller 500s with
    # "E2E Controller is offline"; keep the row and record the error instead of aborting.
    try:
        cfg = _data(client.request("GET", f"/cnwave60/networks/{nid}/controller/configuration"))
        cfg = cfg if isinstance(cfg, dict) else {}
    except cnm.CnmError as e:
        cfg, row["errors"]["configuration"] = {}, str(e).splitlines()[0]
    auto = cfg.get("ignitionParams", {}).get("linkAutoIgnite", {}) or {}
    row["parked_links"] = sorted(k for k, v in auto.items() if v is False)
    row["enabled_channels"] = cfg.get("topologyParams", {}).get("enabledChannels")
    row["golden_image"] = cfg.get("upgradeParams", {}).get("goldenImage", {}).get("enabled")

    try:
        links = client.paginate(f"/cnwave60/networks/{nid}/links")
    except cnm.CnmError as e:
        links, row["errors"]["links"] = [], str(e).splitlines()[0]
    offline_links = [l for l in links if l.get("status") != "online"]
    row["links"] = len(links)
    row["links_wired"] = sum(1 for l in links if l.get("type") == "Wired")
    row["links_offline"] = [l.get("name") for l in offline_links]
    row["links_flapping"] = [
        l.get("name") for l in offline_links if (l.get("ignition_attempts") or 0) > FLAP_THRESHOLD
    ]

    try:
        devs = client.paginate(
            "/devices",
            params={"network": nid, "fields": "name,mac,mode,online,status_time,software_version,product,site"},
        )
    except cnm.CnmError as e:
        devs, row["errors"]["devices"] = [], str(e).splitlines()[0]
    row["dn"] = sum(1 for d in devs if d.get("mode") == "DN")
    row["cn"] = sum(1 for d in devs if d.get("mode") == "CN")
    row["pops_by_name"] = sorted(d["name"] for d in devs if str(d.get("name", "")).upper().endswith("-POP"))
    row["offline_nodes"] = sorted(
        ({"name": d.get("name"), "mode": d.get("mode"), "status_time": d.get("status_time")} for d in devs if not d.get("online")),
        key=lambda x: x["status_time"] or 0,
    )
    row["software_versions"] = dict(collections.Counter(d.get("software_version") for d in devs).most_common())
    row["products"] = dict(collections.Counter(d.get("product") for d in devs).most_common())

    # Firmware inventory 500s ("Internal error ...") on networks with no devices.
    try:
        sw = _data(client.request("GET", f"/cnwave60/networks/{nid}/software_images"))
        sw = sw if isinstance(sw, dict) else {}
        row["recommended_version"] = sw.get("recommended_version")
        row["latest_image"] = (sw.get("latest_image") or {}).get("version")
    except cnm.CnmError as e:
        row["errors"]["software_images"] = str(e).splitlines()[0]
    return row


def print_table(rows: list[dict]) -> None:
    hdr = f"{'network':32}{'ctl':7}{'deploy':16}{'sync':9}{'DN':>4}{'CN':>5}{'off':>5}{'links':>6}{'loff':>5}{'park':>5}{'flap':>5}  versions"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        if r.get("placeholder"):
            print(f"{r['network']:32}(no controller object; skipped)")
            continue
        vers = ", ".join(f"{v}:{n}" for v, n in r.get("software_versions", {}).items())
        print(
            f"{r['network']:32}{str(r.get('version')):7}{str(r.get('deployment')):16}{str(r.get('sync')):9}"
            f"{r.get('dn', 0):>4}{r.get('cn', 0):>5}{len(r.get('offline_nodes', [])):>5}{r.get('links', 0):>6}"
            f"{len(r.get('links_offline', [])):>5}{len(r.get('parked_links', [])):>5}{len(r.get('links_flapping', [])):>5}  {vers}"
        )
        if r["errors"]:
            for ep, err in r["errors"].items():
                print(f"{'':32}  ! {ep}: {err}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Fleet-wide health sweep of every cnWave 60 GHz E2E controller on one cnMaestro instance.")
    p.add_argument("--instance", help="instance slug (normally cnwave60)")
    p.add_argument("--network", action="append", help="limit to this network id (repeatable)")
    p.add_argument("--json", help="also write full per-network detail to this file")
    p.add_argument("--insecure", action="store_true", help="disable TLS verification")
    p.add_argument("--timeout", type=float, default=30.0)
    args = p.parse_args(argv)

    try:
        base, cid, secret = cnm.resolve_instance(args)
        client = cnm.Client(base, cid, secret, insecure=args.insecure, timeout=args.timeout)
        nets = client.paginate("/networks")
        nids = [n["id"] for n in nets if n.get("type") == "e2e"]
        if args.network:
            nids = [n for n in nids if n in set(args.network)]
        rows = []
        for nid in nids:
            print(f"sweeping {nid} ...", file=sys.stderr)
            rows.append(sweep_network(client, nid))
    except cnm.CnmError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print_table(rows)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2)
        print(f"\ndetail written to {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
