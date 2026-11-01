#!/usr/bin/env python3
"""PagerDuty REST API v2 CLI for InfoWest. Stdlib only.

Auth: PAGERDUTY_API_TOKEN (shared ~/.config/infowest/.env). Never printed.

Reads:
  pd.py open [--service NAME|ID ...]         triggered + acknowledged, all time (date_range=all
                                             unless --since/--until is given)
  pd.py incidents [--status S ...] [--service ...] [--since ISO] [--until ISO] [--all-time]
  pd.py incident <ID|number> [--log] [--notes]
  pd.py oncall <service/EP name or ID>       who is on call, every escalation level
  pd.py services [--query TEXT] | eps | priorities | schedules | webhooks
  pd.py get /path [--params k=v ...] [--all]

Writes (print the request and stop unless --yes):
  pd.py ack|resolve <ID> [--resolution TEXT]
  pd.py note <ID> "text"
  pd.py reassign <ID> <service/EP name or ID>
  pd.py priority <ID> CRIT|HIGH|MED|LOW|INFO
  pd.py create --service NAME|ID --title T [--priority P] [--urgency high|low] [--key K]
  pd.py post|put|delete /path [--data JSON]

--json prints raw API JSON instead of the summary lines. Names and IDs resolve
live (GET /services, /escalation_policies, /priorities), so nothing here goes
stale when a team or service changes in PD.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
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

BASE = "https://api.pagerduty.com"
PD_ID = re.compile(r"^P[A-Z0-9]{6}$")
MAX_WINDOW = 10_000  # PD rejects offset+limit beyond this with 400 / code 2002
FROM: str | None = None


class NotFound(SystemExit):
    """HTTP 404 from call(). Resolvers catch only this, so auth/rate-limit/5xx errors still exit."""


class ShiftBased(SystemExit):
    """HTTP 400 code 3005 from call(): a shift-based (v3) schedule asked for through /schedules."""


def call(method: str, path: str, params: list[tuple[str, str]] | None = None,
         body: dict | None = None) -> dict:
    token = os.environ.get("PAGERDUTY_API_TOKEN")
    if not token:
        sys.exit("PAGERDUTY_API_TOKEN is not set (add it to ~/.config/infowest/.env).")
    url = BASE + "/" + path.lstrip("/")
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    headers = {"Authorization": f"Token token={token}",
               "Accept": "application/vnd.pagerduty+json;version=2"}
    if FROM:
        headers["From"] = FROM
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    for attempt in range(4):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                time.sleep(min(int(e.headers.get("ratelimit-reset") or 5), 60))
                continue
            detail = e.read().decode(errors="replace")
            hint = ""
            if '"code":2011' in detail or '"code":1008' in detail:
                hint = "\nThis write needs a requester: pass --from <your PD login email>."
            msg = f"HTTP {e.code} on {method} {path}\n{detail}{hint}"
            if e.code == 404:
                raise NotFound(msg)
            if e.code == 400 and '"code":3005' in detail:
                raise ShiftBased(msg)
            sys.exit(msg)
        except (urllib.error.URLError, TimeoutError) as e:
            # Not retried: a write may already have reached PD, and a second send can page twice.
            sys.exit(f"cannot reach {BASE}: {getattr(e, 'reason', e)}")
    sys.exit(f"Still rate-limited after retries on {method} {path}")


def list_all(path: str, key: str, params: list[tuple[str, str]] | None = None,
             cap: int | None = None) -> list[dict]:
    """Classic offset paging until `more` is false (or `cap` rows, warning if more exist)."""
    rows: list[dict] = []
    offset, limit = 0, 100
    while True:
        if offset + limit > MAX_WINDOW:
            sys.exit(f"Stopped at {len(rows)} rows: PD caps offset+limit at {MAX_WINDOW}. "
                     "Narrow with --since/--until or --service and walk the windows.")
        page = call("GET", path, (params or []) + [("limit", str(limit)), ("offset", str(offset))])
        rows.extend(page.get(key, []))
        if cap is not None and len(rows) >= cap:
            if len(rows) > cap or page.get("more"):
                print(f"warning: stopped at {cap} rows; more may exist (use --limit)", file=sys.stderr)
            return rows[:cap]
        if not page.get("more"):
            return rows
        offset += limit


def v3_schedules() -> list[dict]:
    """Shift-based (v3) schedules as references (id, summary). /schedules neither lists them nor
    returns them (400, code 3005), though EPs target them as schedule_v3_reference."""
    return list_all("/v3/schedules", "schedules")


def when(value: str) -> str:
    """Reject naive timestamps: PD treats them as UTC, which is 6-7 h off for Utah."""
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        sys.exit(f"Not an ISO 8601 time: {value!r}")
    if parsed.tzinfo is None:
        sys.exit(f"{value!r} has no UTC offset; write e.g. {value}-07:00 (MST) or -06:00 (MDT).")
    return parsed.isoformat()


def parse_params(pairs: list[str]) -> list[tuple[str, str]]:
    out = []
    for p in pairs:
        if "=" not in p:
            sys.exit(f"--params expects key=value, got {p!r}")
        k, v = p.split("=", 1)
        out.append((k, v))
    return out


# --- name resolution -------------------------------------------------------

def find_services(name_or_id: str) -> list[dict]:
    if PD_ID.match(name_or_id):
        try:
            return [call("GET", f"/services/{name_or_id}")["service"]]
        except NotFound:
            return []
    found = list_all("/services", "services", [("query", name_or_id)])
    exact = [s for s in found if s["name"].lower() == name_or_id.lower()]
    return exact or found


def resolve_eps(name_or_id: str) -> list[tuple[str, str, str]]:
    """Return [(ep_id, ep_name, via)] for an EP ID, a service ID, or a name fragment."""
    if PD_ID.match(name_or_id):
        try:
            ep = call("GET", f"/escalation_policies/{name_or_id}")["escalation_policy"]
            return [(ep["id"], ep["name"], "escalation policy")]
        except NotFound:
            pass  # maybe a service ID; try that next
    out: dict[str, tuple[str, str, str]] = {}
    for s in find_services(name_or_id):
        ep = s["escalation_policy"]
        out.setdefault(ep["id"], (ep["id"], ep["summary"], f"service {s['name']} ({s['id']})"))
    if not out:
        for ep in list_all("/escalation_policies", "escalation_policies", [("query", name_or_id)]):
            out[ep["id"]] = (ep["id"], ep["name"], "escalation policy")
    if not out:
        sys.exit(f"No service or escalation policy matches {name_or_id!r}.")
    return list(out.values())


def one_ep(name_or_id: str) -> tuple[str, str, str]:
    eps = resolve_eps(name_or_id)
    if len(eps) > 1:
        lines = "\n".join(f"  {e[0]}  {e[1]}  (via {e[2]})" for e in eps)
        sys.exit(f"{name_or_id!r} matches several escalation policies; pass an ID:\n{lines}")
    return eps[0]


def one_service_id(name_or_id: str) -> str:
    svcs = find_services(name_or_id)
    if len(svcs) != 1:
        lines = "\n".join(f"  {s['id']}  {s['name']}" for s in svcs) or "  (none)"
        sys.exit(f"{name_or_id!r} must match exactly one service; matches:\n{lines}")
    return svcs[0]["id"]


def priority_ref(name: str) -> dict:
    prios = call("GET", "/priorities")["priorities"]
    for p in prios:
        if p["name"].lower() == name.lower() or p["id"] == name:
            return {"id": p["id"], "type": "priority_reference"}
    sys.exit(f"Unknown priority {name!r}; account has: {', '.join(p['name'] for p in prios)}")


def incident_id(ref: str) -> str:
    """Accept the PD ID (Q...) or the incident number shown in the UI."""
    if ref.isdigit():
        return call("GET", f"/incidents/{ref}")["incident"]["id"]
    return ref


# --- output ----------------------------------------------------------------

def emit(data, as_json: bool, summarize) -> None:
    if as_json:
        print(json.dumps(data, indent=2))
    else:
        summarize(data)


def incident_line(i: dict) -> str:
    who = ", ".join(a["assignee"]["summary"] for a in i.get("assignments", [])) or "-"
    prio = (i.get("priority") or {}).get("summary") or "-"
    return (f"#{i['incident_number']}  {i['id']}  {i['status']:<12} {i['urgency']:<4} {prio:<4} "
            f"{i['created_at'][:16]}  [{i['service']['summary']}]  {i['title'][:90]}  -> {who}")


def print_incidents(rows: list[dict]) -> None:
    for i in rows:
        print(incident_line(i))
    print(f"{len(rows)} incident(s)")


# --- writes ----------------------------------------------------------------

def write(args, method: str, path: str, body: dict | None,
          current: dict | None = None) -> dict | list | None:
    """Print the request; send it only with --yes. Returns the response, or None on a dry run."""
    if current:
        print(f"Current: {incident_line(current)}")
    print(f"{method} {path}" + (f"  From: {FROM}" if FROM else "  (requester: the token's user)"))
    if body is not None:
        print(json.dumps(body, indent=2))
    if not args.yes:
        print("Dry run. Re-run with --yes to send. Writes can page people or change who gets paged.")
        return None
    resp = call(method, path, body=body)
    print(json.dumps(resp, indent=2))
    return resp


def incident_update(args, fields: dict) -> None:
    iid = incident_id(args.target)
    current = call("GET", f"/incidents/{iid}")["incident"]
    # Verified 2026-11-08: PD answers 400/2001 ("Invalid Status Provided" or "Incident
    # Already Resolved") to any status or EP change on a resolved incident. It can't be
    # reopened, so fail early with the way forward instead of sending a doomed write.
    if current["status"] == "resolved" and ("status" in fields or "escalation_policy" in fields):
        sys.exit(f"#{current['incident_number']} is resolved; PD can't reopen, re-resolve or reassign "
                 "it. Create a new incident instead (pd.py create).")
    write(args, "PUT", f"/incidents/{iid}", {"incident": {"type": "incident", **fields}}, current)


def main() -> None:
    global FROM
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["open", "incidents", "incident", "oncall", "services", "eps",
                                    "priorities", "schedules", "webhooks", "get", "ack", "resolve",
                                    "note", "reassign", "priority", "create",
                                    "post", "put", "delete"])
    ap.add_argument("target", nargs="?", help="incident ID/number, name, or API path")
    ap.add_argument("value", nargs="?", help="note text, team, or priority name")
    ap.add_argument("--service", action="append", default=[], help="service name or ID (repeatable)")
    ap.add_argument("--status", action="append", default=[], choices=["triggered", "acknowledged", "resolved"])
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--all-time", action="store_true",
                    help="incidents: date_range=all (ignores PD's 1-month default; `open` does this "
                         "unless --since/--until is given)")
    ap.add_argument("--limit", type=int, default=100, help="max incidents for `incidents` (default 100; "
                    "warns on stderr when more exist)")
    ap.add_argument("--query")
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--notes", action="store_true")
    ap.add_argument("--params", nargs="*", action="extend", default=[], help="raw query params key=value (repeat key[] for arrays)")
    ap.add_argument("--all", action="store_true", help="get: follow `more` paging; needs the list key to be guessable")
    ap.add_argument("--data", help="JSON body for post/put/delete")
    ap.add_argument("--title")
    ap.add_argument("--priority")
    ap.add_argument("--urgency", choices=["high", "low"])
    ap.add_argument("--key", help="create: incident_key (dedup; NOC-Dispatch uses the ClickUp task ID)")
    ap.add_argument("--resolution", help="resolve: text recorded on the resolve log entry")
    ap.add_argument("--from", dest="from_", help="From header (PD login email) for writes")
    ap.add_argument("--yes", action="store_true", help="actually send a write")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.limit < 1:
        ap.error("--limit must be at least 1")
    FROM = args.from_
    c = args.cmd

    def need(what: str) -> str:
        if not args.target:
            ap.error(f"{c} needs {what}")
        return args.target

    if c in ("open", "incidents"):
        params: list[tuple[str, str]] = [("sort_by", "created_at:desc")]
        statuses = args.status or (["triggered", "acknowledged"] if c == "open" else [])
        params += [("statuses[]", s) for s in statuses]
        for s in args.service:
            params.append(("service_ids[]", one_service_id(s)))
        if args.since:
            params.append(("since", when(args.since)))
        if args.until:
            params.append(("until", when(args.until)))
        # Verified 2026-11-12: PD's 1-month default window applies to `open` too (82 open in the
        # window vs 754 all-time), and long-acknowledged alerts are most of what's open.
        if args.all_time or (c == "open" and not (args.since or args.until)):
            params.append(("date_range", "all"))
        rows = list_all("/incidents", "incidents", params, None if c == "open" else args.limit)
        emit(rows, args.json, print_incidents)
    elif c == "incident":
        iid = incident_id(need("an incident ID or number"))
        inc = call("GET", f"/incidents/{iid}", [("include[]", "first_trigger_log_entries")])["incident"]
        out = {"incident": inc}
        if args.log:
            out["log_entries"] = list_all(f"/incidents/{iid}/log_entries", "log_entries",
                                          [("is_overview", "true")])
        if args.notes:
            out["notes"] = call("GET", f"/incidents/{iid}/notes")["notes"]

        def show(o):
            i = o["incident"]
            print(incident_line(i))
            print(f"  incident_key: {i.get('incident_key')}  EP: {i['escalation_policy']['summary']} "
                  f"({i['escalation_policy']['id']})  {i['html_url']}")
            for e in o.get("log_entries", []):
                print(f"  {e['created_at'][:19]}  {e['type'].replace('_log_entry', ''):<14} {e.get('summary', '')}")
            for n in o.get("notes", []):
                print(f"  note {n['created_at'][:19]}  {n['user']['summary']}: {n['content'][:200]}")
        emit(out, args.json, show)
    elif c == "oncall":
        result = []
        for ep_id, ep_name, via in resolve_eps(need("a service/EP name or ID")):
            rows = list_all("/oncalls", "oncalls", [("escalation_policy_ids[]", ep_id)])
            result.append({"escalation_policy": ep_id, "name": ep_name, "via": via, "oncalls": rows})

        def show_oncall(res):
            for r in res:
                print(f"{r['name']} ({r['escalation_policy']}) via {r['via']}")
                if not r["oncalls"]:
                    print("  nobody on call (an incident here would fail: code 1015)")
                for o in sorted(r["oncalls"], key=lambda o: o["escalation_level"]):
                    sched = (o.get("schedule") or {}).get("summary") or "direct"
                    until = (o.get("end") or "always")[:16]
                    print(f"  L{o['escalation_level']}  {o['user']['summary']:<24} {sched}  until {until}")
        emit(result, args.json, show_oncall)
    elif c == "services":
        rows = list_all("/services", "services", [("query", args.query)] if args.query else None)
        emit(rows, args.json, lambda rs: [print(f"{s['id']}  {s['status']:<9} EP {s['escalation_policy']['id']}  {s['name']}") for s in rs])
    elif c == "eps":
        rows = list_all("/escalation_policies", "escalation_policies")
        emit(rows, args.json, lambda rs: [print(f"{e['id']}  levels {len(e['escalation_rules'])}  {e['name']}") for e in rs])
    elif c == "priorities":
        rows = call("GET", "/priorities")["priorities"]
        emit(rows, args.json, lambda rs: [print(f"{p['id']}  {p['name']:<5} {p.get('description') or ''}") for p in rs])
    elif c == "schedules":
        rows = list_all("/schedules", "schedules") + v3_schedules()
        emit(rows, args.json, lambda rs: [print(
            f"{s['id']}  {s.get('name') or s['summary']}"
            + ("  (v3, shift-based)" if s["type"] == "schedule_v3_reference" else "")) for s in rs])
    elif c == "webhooks":
        rows = list_all("/webhook_subscriptions", "webhook_subscriptions")
        emit(rows, args.json, lambda rs: [print(
            f"{w['id']}  active={w['active']}  {w['filter'].get('type')} {w['filter'].get('id', '')}  "
            f"{len(w['events'])} events  {w['delivery_method'].get('url', '')}") for w in rs])
    elif c == "get":
        path = need("an API path")
        params = parse_params(args.params)
        if args.all:
            key = path.strip("/").split("/")[-1].split("?")[0]
            print(json.dumps(list_all(path, key, params), indent=2))
        else:
            print(json.dumps(call("GET", path, params), indent=2))
    elif c in ("ack", "resolve"):
        need("an incident ID or number")
        fields = {"status": "acknowledged" if c == "ack" else "resolved"}
        if c == "resolve" and args.resolution:
            fields["resolution"] = args.resolution
        incident_update(args, fields)
    elif c == "reassign":
        need("an incident ID or number")
        if not args.value:
            ap.error("reassign needs a service/EP name or ID")
        ep_id, ep_name, via = one_ep(args.value)
        print(f"Target EP: {ep_name} ({ep_id}) via {via}")
        incident_update(args, {"escalation_policy": {"id": ep_id, "type": "escalation_policy_reference"}})
    elif c == "priority":
        need("an incident ID or number")
        if not args.value:
            ap.error("priority needs a priority name")
        incident_update(args, {"priority": priority_ref(args.value)})
    elif c == "note":
        iid = incident_id(need("an incident ID or number"))
        if not args.value:
            ap.error("note needs the note text")
        write(args, "POST", f"/incidents/{iid}/notes", {"note": {"content": args.value}})
    elif c == "create":
        if not (args.service and args.title):
            ap.error("create needs --service and --title")
        if len(args.service) > 1:
            ap.error("create takes one --service")
        inc = {"type": "incident", "title": args.title,
               "service": {"id": one_service_id(args.service[0]), "type": "service_reference"}}
        if args.priority:
            inc["priority"] = priority_ref(args.priority)
        if args.urgency:
            inc["urgency"] = args.urgency
        if args.key:
            inc["incident_key"] = args.key
        write(args, "POST", "/incidents", {"incident": inc})
    else:  # raw post / put / delete
        path = need("an API path")
        body = json.loads(args.data) if args.data else None
        if c in ("post", "put") and body is None:
            ap.error(f"{c} needs --data")
        write(args, c.upper(), path, body)


if __name__ == "__main__":
    main()
