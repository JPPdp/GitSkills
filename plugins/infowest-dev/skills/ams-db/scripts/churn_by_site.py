#!/usr/bin/env python3
"""Wireless churn per tower site: AMS audit log for the tower, live Sonar for status and reason.

AMS deletes a service_canopy / service_ubnt row when the service is cancelled, so the service
tables only ever show current customers. The tower a cancelled customer was on survives only in
account_changes:

  removal:     MODIFICATION 'CANOPY - SM <mac> (<sm id>) removed. (#…)'
               MODIFICATION 'UBNT - Subscriber unit <mac> (<su id>) removed. (#…)'
  assignment:  MODIFICATION 'CANOPY - SM assigned to AP <ap name>(<ap id>) (#…)'
               MODIFICATION 'UBNT - SU assigned IP [<ip>] and to AP <ap name>(<ap id>) (#…)'

For every account with a radio removal since --since (from midnight America/Denver), the tower
is the AP from its latest same-family assignment before that removal (AP id -> *_locations ->
sites). A removal is churn only if the Sonar account is now closed: an account that is still
active swapped radios, moved, or upgraded. Lead statuses and "Inactive - Failed Install" are
left out. The cancel reason is Sonar custom field 262 ("CANCELLATION | Key Decision Factor"). AMS's
sonar_account_info / sonar_custom_fields caches are stale (cancel dates stop in 2021), so
status and reason come from Sonar live, 50 accounts per GraphQL request.

Per site: subscribers now (every AMS service row on that site's APs, whatever its statusID, so
suspended and vacation services count; "subs" in the table, key "active" in JSON/CSV),
churned, churn % of (subscribers + churned), "speed/service" churn (competitor over
speed/performance, or service issues: the part better radios can fix), competitor churn of any
reason, and moved-away churn.

Usage:
    python3 churn_by_site.py
    python3 churn_by_site.py --since 2026-01-01 --min-base 80 --csv churn.csv

Needs the AMS_DB_* variables (see .env.example) and SONAR_URL / SONAR_TOKEN with READ_ACCOUNT
and READ_CUSTOM_FIELD, all from ~/.config/infowest/.env. Covers Cambium (PMP 450 and ePMP) and
Ubiquiti; cnWave 60, cnWave 28, Tachyon and fiber aren't attributed. Output is per-site counts
only; no subscriber names or addresses are printed.
"""
import argparse
import collections
import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import zoneinfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ams_query  # noqa: E402

CANCEL_REASON_FIELD = "262"
ASSIGN_RE = re.compile(r"to AP .*\((\d+)\) \(#")


def report_tz():
    """America/Denver, or UTC with a warning where tzdata is missing (Windows without the
    tzdata package). Returns (tzinfo, label)."""
    try:
        return zoneinfo.ZoneInfo("America/Denver"), "America/Denver"
    except zoneinfo.ZoneInfoNotFoundError:
        print("warning: no tz database (pip install tzdata); --since is midnight UTC", file=sys.stderr)
        return dt.timezone.utc, "UTC"


def iso_date(s):
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a YYYY-MM-DD date: {s!r}") from None


def sql(q):
    try:
        import pymysql  # noqa: F401
        cols, rows = ams_query.run_pymysql(q, os.environ.get("AMS_DB_NAME", "authenticate"))
    except ImportError:
        cols, rows = ams_query.run_mysql_client(q, os.environ.get("AMS_DB_NAME", "authenticate"))
    return [dict(zip(cols, r)) for r in rows]


def fam(desc):
    return "CANOPY" if desc.startswith("CANOPY") else "UBNT"


def sonar(doc):
    body = json.dumps({"query": doc}).encode()
    for attempt in range(3):
        req = urllib.request.Request(os.environ["SONAR_URL"], data=body, method="POST", headers={
            "Authorization": f"Bearer {os.environ['SONAR_TOKEN']}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** (attempt + 1))
                continue
            sys.exit(f"Sonar HTTP {e.code}")
        if res.get("errors"):  # Sonar reports failures as HTTP 200 + errors[]
            sys.exit(f"Sonar error: {res['errors'][0].get('message')}")
        return res["data"]
    sys.exit("Sonar: retries exhausted")


def collect(since, tz):
    ts = int(dt.datetime.combine(since, dt.time(), tzinfo=tz).timestamp())
    removals = sql(
        "SELECT accountID, timestamp, CAST(description AS CHAR) d FROM account_changes "
        f"WHERE change_name='MODIFICATION' AND timestamp >= {ts} AND "
        "(CAST(description AS CHAR) LIKE 'CANOPY - SM % removed.%' OR "
        "CAST(description AS CHAR) LIKE 'UBNT - Subscriber unit % removed.%')")
    ids = sorted({int(r["accountID"]) for r in removals if int(r["accountID"] or 0) > 0})
    assigns = collections.defaultdict(list)
    for i in range(0, len(ids), 1000):
        for r in sql(
                "SELECT accountID, timestamp, CAST(description AS CHAR) d FROM account_changes "
                f"WHERE change_name='MODIFICATION' AND accountID IN ({','.join(map(str, ids[i:i + 1000]))}) AND "
                "(CAST(description AS CHAR) LIKE 'CANOPY - SM assigned to AP %' OR "
                "CAST(description AS CHAR) LIKE 'UBNT - SU assigned % to AP %')"):
            m = ASSIGN_RE.search(r["d"])
            if m:
                assigns[int(r["accountID"])].append((int(r["timestamp"]), fam(r["d"]), int(m.group(1))))
    site_of = {}
    for f, t in (("CANOPY", "canopy"), ("UBNT", "ubnt")):
        for r in sql(f"SELECT ap.id, s.name site FROM service_{t}_aps ap "
                     f"JOIN service_{t}_locations l ON ap.location_id=l.id JOIN sites s ON l.site_id=s.id"):
            site_of[(f, int(r["id"]))] = r["site"]
    acct = {}
    for r in removals:
        a, t, f = int(r["accountID"] or 0), int(r["timestamp"]), fam(r["d"])
        if a <= 0:
            continue
        prev = [x for x in assigns.get(a, []) if x[0] <= t and x[1] == f]
        if a not in acct or t > acct[a]["ts"]:  # keep the latest removal per account
            acct[a] = {"ts": t, "site": site_of.get((f, max(prev)[2])) if prev else None}
    active = collections.Counter()
    for t, radio, fk in (("canopy", "sms", "sm_id"), ("ubnt", "sus", "su_id")):
        for r in sql(f"SELECT s.name site, COUNT(*) n FROM service_{t} sv JOIN service_{t}_{radio} rd ON sv.{fk}=rd.id "
                     f"JOIN service_{t}_aps ap ON rd.ap_id=ap.id JOIN service_{t}_locations l ON ap.location_id=l.id "
                     "JOIN sites s ON l.site_id=s.id GROUP BY s.name"):
            active[r["site"]] += int(r["n"])
    return acct, active


def classify(acct):
    ids = list(acct)
    for i in range(0, len(ids), 50):  # aliased batching; 100 fields per selection set is the hard cap
        part = ids[i:i + 50]
        data = sonar("query {" + " ".join(
            f"a{x}: accounts(id: {x}) {{ entities {{ account_status {{ name activates_account }} "
            "custom_field_data { entities { value custom_field { id } } } } }" for x in part) + "}")
        for x in part:
            e = (data.get(f"a{x}") or {}).get("entities") or []
            if not e:
                continue
            st = e[0]["account_status"] or {}
            acct[x]["status"] = st.get("name") or ""
            acct[x]["active"] = st.get("activates_account")
            acct[x]["reason"] = next((c["value"] for c in e[0]["custom_field_data"]["entities"]
                                      if str(c["custom_field"]["id"]) == CANCEL_REASON_FIELD), None)
        if i and i % 1000 == 0:
            print(f"  Sonar: {i}/{len(ids)} accounts", file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--since", type=iso_date,
                   help="start of the window, YYYY-MM-DD, from midnight America/Denver (default: one year ago)")
    p.add_argument("--min-base", type=int, default=80, help="skip sites with fewer subscribers+churned (default 80)")
    p.add_argument("--top", type=int, default=30, help="rows to print (default 30)")
    p.add_argument("--json", help="write site rows and the reason tally to this file")
    p.add_argument("--csv", help="write site rows to this CSV")
    args = p.parse_args()
    tz, tz_label = report_tz()
    if args.since is None:
        args.since = dt.datetime.now(tz).date() - dt.timedelta(days=365)

    ams_query.load_env()
    ams_query._load_infowest_env()
    missing = [v for v in ("AMS_DB_HOST", "AMS_DB_USER", "AMS_DB_PASSWORD", "SONAR_URL", "SONAR_TOKEN")
               if v not in os.environ]
    if missing:
        sys.exit(f"missing {', '.join(missing)} (see .env.example and the sonar-api skill)")

    acct, active = collect(args.since, tz)
    classify(acct)
    churned = {a: v for a, v in acct.items() if v.get("active") is False
               and not v["status"].startswith("Lead") and "Failed" not in v["status"]}
    reasons = collections.Counter(v.get("reason") or "(none)" for v in churned.values())
    ch, fix, comp, moved = (collections.Counter() for _ in range(4))
    for v in churned.values():
        if not v["site"]:
            continue
        r = v.get("reason") or ""
        ch[v["site"]] += 1
        fix[v["site"]] += ("SPEED" in r or "SERVICE ISSUES" in r)
        comp[v["site"]] += ("Competitor" in r)
        moved[v["site"]] += ("Moved to a New" in r)
    rows = []
    for s in set(active) | set(ch):
        base = active[s] + ch[s]
        if base >= args.min_base:
            rows.append({"site": s, "active": active[s], "churned": ch[s], "churn_pct": round(100 * ch[s] / base, 1),
                         "speed_service": fix[s], "speed_service_pct": round(100 * fix[s] / base, 1),
                         "competitor": comp[s], "moved": moved[s]})
    rows.sort(key=lambda r: (-r["speed_service"], -r["churn_pct"]))

    tot_a, tot_c = sum(active.values()), sum(ch.values())
    print(f"Since {args.since} 00:00 {tz_label}: {len(acct)} accounts had a radio removed; {len(churned)} are now closed "
          f"(the rest swapped, moved or upgraded); {sum(1 for v in churned.values() if v['site'])} placed on a tower.")
    print(f"Fleet: {tot_a} subscribers now (any service status), {tot_c} churned, {100 * tot_c / max(tot_a + tot_c, 1):.1f}% churn; "
          f"speed/service {sum(fix.values())}\n\nTop cancel reasons:")
    for r, n in reasons.most_common(8):
        print(f"  {n:>5}  {r}")
    print(f"\n{'subs':>6} {'churn':>5} {'%':>5} {'spd/svc':>7} {'%':>4} {'comp':>4} {'moved':>5}  site")
    for r in rows[:args.top]:
        print(f"{r['active']:>6} {r['churned']:>5} {r['churn_pct']:>5} {r['speed_service']:>7} "
              f"{r['speed_service_pct']:>4} {r['competitor']:>4} {r['moved']:>5}  {r['site']}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"since": args.since.isoformat(), "sites": rows, "reasons": dict(reasons)}, fh, indent=1)
    if args.csv and rows:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
