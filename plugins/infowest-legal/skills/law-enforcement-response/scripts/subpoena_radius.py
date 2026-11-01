#!/usr/bin/env python3
"""Subpoena lookups against Radiator detail logs on the BNG RADIUS boxes.

targets.csv columns: id,value,start,end
  id          unique per row; 1-32 of A-Z a-z 0-9 . _ -
  value       IPv4, IPv6, MAC, or RADIUS User-Name (e.g. 1234567@infowest.net)
  start, end  ISO 8601 with offset or Z, e.g. 2026-04-26T04:14:00-06:00
              (end may be blank for a single point in time)

  plan     targets.csv                          search window + log files per target
  patterns targets.csv --case N                 stdin payload for radius-subpoena-search
  run      targets.csv --case N --out DIR       search both boxes over SSH (needs the subpoena forced-command key)
  report   targets.csv DIR/results-*.txt        CSV of matched records + coverage verdicts

Windows: zoneinfo has no tz database there; run `pip install tzdata` first.
"""
import argparse
import csv
import ipaddress
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("America/Denver")  # detail log headers and file dates are Mountain time
PREFIX = "bng.infowest.detail."
HOSTS = ("d3cradiusbng.infowest.com", "tdcradiusbng.infowest.com")
# Same rules radius-subpoena-search applies; checked here so a bad value fails before ssh.
ID_RE = r"[A-Za-z0-9._-]{1,32}"
CASE_RE = r"[A-Za-z0-9._-]{1,64}"


def classify(value):
    """Return (kind, needles): the 'Attr = value' strings that identify a record."""
    v = value.strip()
    try:
        ip = ipaddress.ip_address(v)
    except ValueError:
        ip = None
    if ip and ip.version == 4:
        return "ipv4", [f"Framed-IP-Address = {ip}"]
    if ip:
        # Delegated prefixes are /56 today; try neighbouring lengths in case that varies.
        out = []
        for plen in (48, 52, 56, 60, 64):
            net = ipaddress.ip_network(f"{ip}/{plen}", strict=False)
            out += [f"Delegated-IPv6-Prefix = {net}", f"Framed-IPv6-Prefix = {net}"]
        return "ipv6", out
    hexmac = re.sub(r"[^0-9a-f]", "", v.lower())
    if re.fullmatch(r"[0-9A-Fa-f:.\-]+", v) and len(hexmac) == 12:
        cisco = ".".join(hexmac[i:i + 4] for i in (0, 4, 8))
        return "mac", [f"client-mac-address = {cisco}",
                       f'Calling-Station-Id = "{hexmac}"']
    return "user", [f'User-Name = "{v}"']


def parse_time(tid, s):
    t = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    if t.tzinfo is None:
        sys.exit(f"target {tid}: time {s!r} has no timezone/offset")
    return t


def load_targets(path, pad):
    targets, seen = [], set()
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            tid = row["id"].strip()
            if not re.fullmatch(ID_RE, tid):
                sys.exit(f"target id {tid!r}: use 1-32 of A-Z a-z 0-9 . _ -")
            # Records are matched back to targets by id, so a repeat would credit one
            # identifier's records to another.
            if tid in seen:
                sys.exit(f"target id {tid!r} appears more than once; ids must be unique")
            seen.add(tid)
            start = parse_time(tid, row["start"])
            end = parse_time(tid, row["end"]) if (row.get("end") or "").strip() else start
            if end < start:
                sys.exit(f"target {tid}: end is before start")
            kind, needles = classify(row["value"])
            lo, hi = start - pad, end + pad
            # File dates are local; also include the UTC dates in case rotation is UTC-based.
            dates = set()
            for tz in (LOCAL, timezone.utc):
                d = lo.astimezone(tz).date()
                while d <= hi.astimezone(tz).date():
                    dates.add(d)
                    d += timedelta(days=1)
            targets.append(dict(id=tid, value=row["value"].strip(), kind=kind, needles=needles,
                                start=start, end=end, lo=lo, hi=hi,
                                files=[f"{PREFIX}{d:%Y-%m-%d}" for d in sorted(dates)]))
    return targets


def local(dt):
    return dt.astimezone(LOCAL).strftime("%Y-%m-%d %H:%M:%S %Z")


def span(t):
    return f"{local(t['start'])} - {later(t['start'], t['end'])}"


def later(a, b, zone=True):
    """b in local time, without its date when that matches a's."""
    la, lb = local(a), local(b)
    if not zone:
        lb = lb[:19]
    return lb[11:] if la[:10] == lb[:10] else lb


def payload(targets, case):
    if not re.fullmatch(CASE_RE, case):
        sys.exit(f"--case {case!r}: use 1-64 of A-Z a-z 0-9 . _ -")
    lines = [f"CASE {case}"]
    for t in targets:
        for f in t["files"]:
            for n in t["needles"]:
                lines.append(f"{f}\t{t['id']}\t{int(t['lo'].timestamp())}\t{int(t['hi'].timestamp())}\t{n}")
    return "\n".join(lines) + "\n"


def cmd_plan(args):
    targets = load_targets(args.targets, args.pad)
    all_files = set()
    for t in targets:
        print(f"[{t['id']}] {t['kind']} {t['value']}  requested {span(t)}")
        print(f"     search {local(t['lo'])} -> {local(t['hi'])}   files: "
              + ", ".join(f[len(PREFIX):] for f in t["files"]))
        all_files.update(t["files"])
    print(f"\n{len(all_files)} files to check on each of {', '.join(HOSTS)}:")
    for f in sorted(all_files):
        print(f"    {f}.xz")


def cmd_patterns(args):
    sys.stdout.write(payload(load_targets(args.targets, args.pad), args.case))


def cmd_run(args):
    data = payload(load_targets(args.targets, args.pad), args.case).encode()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    failed = False
    for host in HOSTS:
        dest = out / f"results-{host.split('.')[0]}.txt"
        print(f"searching {host} -> {dest}", file=sys.stderr)
        with open(dest, "wb") as fh:
            rc = subprocess.run(["ssh", "-T", "-o", "BatchMode=yes", f"{args.ssh_user}@{host}"],
                                input=data, stdout=fh).returncode
        if rc != 0:
            print(f"  ssh exited {rc}", file=sys.stderr)
            failed = True
    sys.exit(1 if failed else 0)


FIELDS = {
    "status": "Acct-Status-Type", "user": "User-Name", "ipv4": "Framed-IP-Address",
    "ipv6_prefix": "Delegated-IPv6-Prefix",
    # Customer router: the DHCP client behind the radio/ONT (see SKILL.md for routed-mode caveat).
    "router_mac": "client-mac-address", "router_vendor_class": "dhcp-vendor-class",
    "ipv6_interface_id": "Framed-Interface-Id",
    # Access device: radio/ONT identity from Option 82 remote-id.
    "access_device_id": "Calling-Station-Id", "session_id": "Acct-Session-Id",
    "session_time": "Acct-Session-Time", "nas_port": "NAS-Port-Id",
    "called_station": "Called-Station-Id", "nas_ip": "NAS-IP-Address",
}


def parse_results(paths):
    rows, problems = [], []
    for path in paths:
        host, file, cur, done = "?", "?", None, False
        with open(path, errors="replace", encoding="utf-8") as fh:
            for line in fh:
                line = line.rstrip("\n")
                if line.startswith("### "):
                    tag, _, rest = line[4:].partition(" ")
                    if tag == "HOST":
                        host = rest
                    elif tag == "FILE":
                        file = rest.rsplit("/", 1)[-1]
                    elif tag == "MISSING":
                        problems.append(f"MISSING FILE: {host} {rest}")
                    elif tag == "ERROR":
                        problems.append(f"ERROR: {host} {rest}")
                    elif tag == "DONE":
                        done = True
                    elif tag == "MATCH":
                        tid, _, ts = rest.partition(" ")
                        cur = dict(target_id=tid, host=host, file=file,
                                   ts=int(ts) if ts else None, attrs={}, pairs=set())
                        rows.append(cur)
                    continue
                if not line.strip():
                    cur = None
                    continue
                if cur is None:
                    continue
                attr, sep, val = line.strip().partition(" = ")
                if sep:
                    cur["attrs"].setdefault(attr, val.strip('"'))
                    cur["pairs"].add((attr, val.strip('"')))
        if not done:
            problems.append(f"INCOMPLETE: {path} has no ### DONE marker (search cut short?)")
    for r in rows:
        r.update({k: r["attrs"].get(v, "") for k, v in FIELDS.items()})
    return rows, problems


def coverage(t, recs):
    """Decide whether one RADIUS session provably held the value for the whole requested range."""
    s, e = t["start"].timestamp(), t["end"].timestamp()
    seen, uniq = set(), []
    for r in sorted((r for r in recs if r["ts"] is not None), key=lambda r: r["ts"]):
        key = (r["ts"], r["session_id"], r["status"], r["user"])
        if key not in seen:  # both boxes usually log the same record
            seen.add(key)
            uniq.append(r)
    before = [r for r in uniq if r["ts"] <= s]
    inside = [r for r in uniq if s < r["ts"] < e]
    after = [r for r in uniq if r["ts"] >= e]
    if not before:
        return "CHECK", "no record at or before range start"
    if not after:
        return "CHECK", "no record at or after range end"
    chain = [before[-1], *inside, after[0]]
    if len({(r["session_id"], r["user"]) for r in chain}) != 1:
        return "CHECK", "session or user changes across the range: " + ", ".join(
            f"{later(t['start'], datetime.fromtimestamp(r['ts'], timezone.utc), zone=False)} {r['status']} "
            f"{r['user']} sess={r['session_id']}" for r in chain)
    if any(r["status"] == "Stop" for r in chain[:-1]):
        return "CHECK", "session stopped inside the range"
    b, a = chain[0], chain[-1]
    b_dt, a_dt = (datetime.fromtimestamp(r["ts"], timezone.utc) for r in (b, a))
    macs = sorted({r["router_mac"] for r in chain if r["router_mac"]})
    return "COVERED", (f"user={b['user']} session={b['session_id']} router_mac={'/'.join(macs) or '?'} "
                       f"({later(t['start'], b_dt)} {b['status']} -> "
                       f"{later(b_dt, a_dt)} {a['status']})")


def verify(targets, rows, problems):
    """Keep only records where a searched attribute is its own line with exactly the target value.

    The box's search is trusted only as a filter: a record never stands as evidence unless
    this re-check passes, and anything rejected is reported rather than dropped silently.
    """
    by_id = {t["id"]: t for t in targets}
    kept = []
    for r in rows:
        t = by_id.get(r["target_id"])
        where = f"{r['host']} {r['file']} target {r['target_id']} ts={r['ts']}"
        if t is None:
            problems.append(f"UNKNOWN TARGET: {where}")
        elif not any(tuple(p.strip('"') for p in n.split(" = ", 1)) in r["pairs"] for n in t["needles"]):
            problems.append(f"UNVERIFIED MATCH (dropped): {where}: {t['value']} is not an attribute of this record")
        else:
            if r["ts"] is None:
                problems.append(f"NO TIMESTAMP (kept in CSV, left out of coverage): {where}")
            kept.append(r)
    return kept


def cell(v):
    """Neutralize spreadsheet formulas: some values (dhcp-vendor-class) are set by the customer's router."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def cmd_report(args):
    targets = load_targets(args.targets, args.pad)
    rows, problems = parse_results(args.results)
    rows = verify(targets, rows, problems)

    cols = ["target_id", "target_value", "requested", "host", "file", "record_local",
            *FIELDS, "session_start_local"]
    w = csv.writer(sys.stdout)
    w.writerow(cols)
    by_id = {t["id"]: t for t in targets}
    for r in sorted(rows, key=lambda r: (r["target_id"], r["ts"] or 0, r["host"])):
        t = by_id.get(r["target_id"])
        rec = start = ""
        if r["ts"] is not None:
            rec_dt = datetime.fromtimestamp(r["ts"], timezone.utc)
            rec = local(rec_dt)
            if r["session_time"].isdigit():
                start = local(rec_dt - timedelta(seconds=int(r["session_time"])))
        w.writerow([cell(v) for v in (r["target_id"], t["value"] if t else "", span(t) if t else "",
                    r["host"], r["file"], rec, *(r[k] for k in FIELDS), start)])

    print("\nCoverage per requested range:", file=sys.stderr)
    for t in targets:
        verdict, why = coverage(t, [r for r in rows if r["target_id"] == t["id"]])
        print(f"  [{t['id']:>3}] {t['value']} {span(t)}: {verdict} {why}", file=sys.stderr)
    for p in problems:
        print(p, file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pad-hours", type=float, default=2.0,
                   help="search this many hours either side of each range (default 2; interim updates are hourly)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan").add_argument("targets")
    for name in ("patterns", "run"):
        sp = sub.add_parser(name)
        sp.add_argument("targets")
        sp.add_argument("--case", required=True, help="subpoena or case number, logged on the boxes")
    run = sub.choices["run"]
    run.add_argument("--out", required=True, help="directory for results-<host>.txt")
    run.add_argument("--ssh-user", default="subpoena")
    r = sub.add_parser("report")
    r.add_argument("targets")
    r.add_argument("results", nargs="+")
    args = p.parse_args()
    args.pad = timedelta(hours=args.pad_hours)
    {"plan": cmd_plan, "patterns": cmd_patterns, "run": cmd_run, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    main()
