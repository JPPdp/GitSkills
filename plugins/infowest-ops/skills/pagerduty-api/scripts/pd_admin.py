#!/usr/bin/env python3
"""PagerDuty configuration CLI for InfoWest: services, escalation policies,
schedules, overrides, integrations, maintenance windows. Stdlib only; reuses
pd.py (same directory) for auth, paging and the dry-run write guard.

Every write prints the request and stops unless --yes. Times must carry an
offset (2026-11-10T18:00:00-07:00 or ...Z); PD reads naive times as UTC.

  pd_admin.py service show|delete <svc>
  pd_admin.py service create --name N --ep EP [URGENCY] [--description D]
  pd_admin.py service update <svc> [--name] [--ep] [URGENCY] [--description] [--status active|disabled]
      URGENCY: --urgency high|low|severity_based          constant rule (clears support hours)
               --urgency support-hours --hours 07:00-17:30 [--days daily|weekdays|1,2,..7] [--tz]
                   high inside the hours, low outside, plus a "morning bump" that raises open
                   low incidents to high at the start of support hours (--no-morning-bump to skip)
               update only: --hours/--days/--tz change the window; --morning-bump/--no-morning-bump
  pd_admin.py service integrations <svc> [--show-keys]
  pd_admin.py service add-integration <svc> --type events|email [--name N] [--email LOCALPART]

  pd_admin.py ep show|delete <ep>
  pd_admin.py ep create --name N --level TARGETS [--level TARGETS ...] [--delay MIN] [--loops N]
  pd_admin.py ep update <ep> [--name] [--loops N] [--description]
  pd_admin.py ep add-level <ep> --level TARGETS [--at N] [--delay MIN]
  pd_admin.py ep set-level <ep> N [--level TARGETS] [--delay MIN]
  pd_admin.py ep remove-level <ep> N
      TARGETS: comma-separated schedule:<name|ID> / user:<email|ID>

  pd_admin.py schedule show <sched> [--since] [--until]          default: next 7 days
  pd_admin.py schedule create --name N --users a@x,b@x --start ISO --rotation daily|weekly|SECONDS [--tz]
  pd_admin.py schedule edit-layer <sched> [--layer N] [--users ...] [--add-user U] [--remove-user U] [--rotation R]
  pd_admin.py schedule delete <sched>
      Shift-based (v3) schedules are show-only here: their shifts come from /oncalls (at most
      3 months per request), and edits, overrides and EP levels for them go through the web UI.

  pd_admin.py override list <sched> [--since] [--until]          default: next 14 days
  pd_admin.py override add <sched> --user U --start ISO --end ISO
  pd_admin.py override delete <sched> <override ID>

  pd_admin.py maint list [--service S] [--filter open|ongoing|future|past|all]
  pd_admin.py maint create --service S [--service S ...] --start ISO --end ISO --description D
  pd_admin.py maint delete <window ID>
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # survives python -I / -P
import pd  # noqa: E402  sibling CLI: call, list_all, write, resolvers, PD_ID, when

ROTATIONS = {"daily": 86_400, "weekly": 604_800}


# --- resolution --------------------------------------------------------------

def service(ref: str) -> dict:
    return pd.call("GET", f"/services/{pd.one_service_id(ref)}")["service"]


def ep(ref: str) -> dict:
    if pd.PD_ID.match(ref):
        try:
            return pd.call("GET", f"/escalation_policies/{ref}")["escalation_policy"]
        except pd.NotFound:
            pass
    hits = pd.list_all("/escalation_policies", "escalation_policies", [("query", ref)])
    exact = [e for e in hits if e["name"].lower() == ref.lower()]
    hits = exact or hits
    if len(hits) != 1:
        lines = "\n".join(f"  {e['id']}  {e['name']}" for e in hits) or "  (none)"
        sys.exit(f"{ref!r} must match exactly one escalation policy; matches:\n{lines}")
    return pd.call("GET", f"/escalation_policies/{hits[0]['id']}")["escalation_policy"]


def v3_schedule(sid: str, params: list[tuple[str, str]] | None) -> dict:
    """A v3 schedule plus, given a window, who it puts on call (from /oncalls, one row per EP
    using it, so deduplicated). v3 has no rendered final schedule like /schedules does."""
    s = pd.call("GET", f"/v3/schedules/{sid}")["schedule"]
    if params:
        try:
            rows = pd.list_all("/oncalls", "oncalls", [("schedule_ids[]", sid), ("time_zone", s["time_zone"])] + params)
        except SystemExit as e:
            if "greater than 3 months" not in str(e):
                raise
            sys.exit(f"{s['name']} is a shift-based (v3) schedule: its shifts come from /oncalls, which "
                     "takes at most 3 months per request. Narrow --since/--until.")
        # Keyed on the user ID: two people can share a display name.
        seen = {(r["user"]["id"], r.get("start"), r.get("end")): r["user"]["summary"] for r in rows}
        s["oncalls"] = [{"user": name, "user_id": uid, "start": a, "end": b}
                        for (uid, a, b), name in sorted(seen.items(), key=lambda kv: (kv[0][1] or "", kv[1]))]
    return s


def require_v2(s: dict, instead: str) -> None:
    if s.get("type") == "schedule_v3":
        sys.exit(f"{s['name']} is a shift-based (v3) schedule; pd_admin.py can only show it. "
                 f"{instead} in the PagerDuty web UI.")


def schedule(ref: str, params: list[tuple[str, str]] | None = None) -> dict:
    sid = ref
    if not pd.PD_ID.match(ref):
        # Classic and shift-based (v3) names are matched together, so an exact v3 name can't lose
        # to a classic fragment match and an ambiguous fragment lists both kinds.
        hits = pd.list_all("/schedules", "schedules", [("query", ref)])
        hits += [{"id": s["id"], "name": s["summary"]} for s in pd.v3_schedules()
                 if ref.lower() in s["summary"].lower()]
        exact = [s for s in hits if s["name"].lower() == ref.lower()]
        hits = exact or hits
        if len(hits) != 1:
            lines = "\n".join(f"  {s['id']}  {s['name']}" for s in hits) or "  (none)"
            sys.exit(f"{ref!r} must match exactly one schedule; matches:\n{lines}")
        sid = hits[0]["id"]
    try:
        return pd.call("GET", f"/schedules/{sid}", params)["schedule"]
    except pd.ShiftBased:
        return v3_schedule(sid, params)


def user_ref(ref: str) -> dict:
    if pd.PD_ID.match(ref):
        return {"id": ref, "type": "user_reference"}
    hits = pd.list_all("/users", "users", [("query", ref)])
    exact = [u for u in hits if u["email"].lower() == ref.lower()]
    hits = exact or hits
    if len(hits) != 1:
        lines = "\n".join(f"  {u['id']}  {u['name']}" for u in hits) or "  (none)"
        sys.exit(f"{ref!r} must match exactly one user (use the login email); matches:\n{lines}")
    return {"id": hits[0]["id"], "type": "user_reference"}


def targets(spec: str) -> list[dict]:
    out = []
    for part in spec.split(","):
        kind, _, ref = part.strip().partition(":")
        if kind == "user":
            out.append(user_ref(ref))
        elif kind == "schedule":
            s = schedule(ref)
            require_v2(s, "Add it to the escalation level")
            out.append({"id": s["id"], "type": "schedule_reference"})
        else:
            sys.exit(f"Target {part!r}: use schedule:<name|ID> or user:<email|ID>")
    return out


when = pd.when  # rejects naive timestamps (PD reads them as UTC)


def window(args, days: int) -> list[tuple[str, str]]:
    now = dt.datetime.now(dt.timezone.utc)
    since = when(args.since) if args.since else now.isoformat()
    until = when(args.until) if args.until else (now + dt.timedelta(days=days)).isoformat()
    return [("since", since), ("until", until)]


def rotation_seconds(value: str) -> int:
    if value in ROTATIONS:
        return ROTATIONS[value]
    if value.isdigit():
        return int(value)
    sys.exit(f"--rotation is daily, weekly, or a number of seconds, not {value!r}")


def webhook_warning(service_id: str) -> None:
    subs = pd.list_all("/webhook_subscriptions", "webhook_subscriptions")
    if any(w["filter"].get("id") == service_id for w in subs):
        print(f"WARNING: a webhook subscription watches {service_id} (n8n pagerduty-clickup-sync). "
              "Re-pointing its EP or deleting it also needs the n8n maps updated.")


# --- printers ---------------------------------------------------------------

def show_ep(e: dict) -> None:
    print(f"{e['id']}  {e['name']}  loops={e.get('num_loops', 0)}")
    for n, rule in enumerate(e["escalation_rules"], 1):
        names = ", ".join(f"{t['type'].replace('_reference', '')}:{t['summary']}" for t in rule["targets"])
        print(f"  L{n}  after {rule['escalation_delay_in_minutes']} min  {names}")
    for s in e.get("services", []):
        print(f"  used by service {s['id']}  {s['summary']}")


def show_schedule(s: dict) -> None:
    print(f"{s['id']}  {s['name']}  tz={s['time_zone']}")
    if s.get("type") == "schedule_v3":
        events = sum(len(r.get("events", [])) for r in s.get("rotations", []))
        print(f"  shift-based (v3): {len(s.get('rotations', []))} rotation(s), {events} shift event(s); "
              "edit in the web UI")
        for e in s.get("oncalls", []):
            print(f"  {(e['start'] or 'open')[:16]} -> {(e['end'] or 'open')[:16]}  {e['user']}")
        if not s.get("oncalls"):
            print("  no on-call entries in this window")
        return
    for n, layer in enumerate(s["schedule_layers"], 1):
        users = ", ".join(u["user"]["summary"] for u in layer["users"])
        end = layer.get("end") or "open"
        print(f"  layer {n} {layer['id']} '{layer['name']}'  every {layer['rotation_turn_length_seconds']}s "
              f"from {layer['rotation_virtual_start'][:16]}  end {end[:16]}  [{users}]")
    for e in (s.get("final_schedule") or {}).get("rendered_schedule_entries", []):
        print(f"  {e['start'][:16]} -> {e['end'][:16]}  {e['user']['summary']}")


# --- commands ---------------------------------------------------------------

BUMP = {"type": "urgency_change", "at": {"type": "named_time", "name": "support_hours_start"},
        "to_urgency": "high"}


def parse_days(value: str) -> list[int]:
    if value == "daily":
        return [1, 2, 3, 4, 5, 6, 7]
    if value == "weekdays":
        return [1, 2, 3, 4, 5]
    try:
        days = sorted({int(d) for d in value.split(",")})
    except ValueError:
        days = []
    if not days or not all(1 <= d <= 7 for d in days):
        sys.exit(f"--days is daily, weekdays, or 1-7 comma-separated (1 = Monday), not {value!r}")
    return days


def parse_hours(value: str) -> tuple[str, str]:
    try:
        start, end = (dt.time.fromisoformat(t.strip()) for t in value.split("-"))
    except ValueError:
        sys.exit(f"--hours is HH:MM-HH:MM in the service's time zone, not {value!r}")
    if start == end:
        sys.exit("--hours start and end can't be equal")
    return start.strftime("%H:%M:%S"), end.strftime("%H:%M:%S")


def urgency_fields(a, current: dict | None) -> dict:
    """Service urgency settings. Verified 2026-11-08: PD rejects a PUT that changes support
    hours or scheduled actions unless the rule, support_hours and scheduled_actions all come
    together, and rejects scheduled_actions alongside a constant rule. A constant rule goes
    alone, and PD clears the other two itself."""
    window_flags = a.hours or a.days or a.tz
    if a.urgency and a.urgency != "support-hours":
        if window_flags or a.bump is not None:
            sys.exit("--hours/--days/--tz/--morning-bump only apply with --urgency support-hours")
        return {"incident_urgency_rule": {"type": "constant", "urgency": a.urgency}}
    cur = current or {}
    on_hours = cur.get("incident_urgency_rule", {}).get("type") == "use_support_hours"
    if a.urgency != "support-hours" and not on_hours:
        if window_flags or a.bump is not None:
            sys.exit("This service has no support hours; pass --urgency support-hours --hours ...")
        return {} if current else {"incident_urgency_rule": {"type": "constant", "urgency": "high"}}
    if a.urgency != "support-hours" and not window_flags and a.bump is None:
        return {}  # nothing urgency-related asked for
    rule = cur["incident_urgency_rule"] if on_hours and a.urgency != "support-hours" else {
        "type": "use_support_hours",
        "during_support_hours": {"type": "constant", "urgency": "high"},
        "outside_support_hours": {"type": "constant", "urgency": "low"}}
    old = (cur.get("support_hours") or {}) if on_hours else {}
    hours = parse_hours(a.hours) if a.hours else (old.get("start_time"), old.get("end_time"))
    if not all(hours):
        sys.exit("--urgency support-hours needs --hours HH:MM-HH:MM")
    support = {"type": "fixed_time_per_day",
               "time_zone": a.tz or old.get("time_zone") or "America/Denver",
               "days_of_week": parse_days(a.days) if a.days else
               old.get("days_of_week") or [1, 2, 3, 4, 5, 6, 7],
               "start_time": hours[0], "end_time": hours[1]}
    if a.bump is not None:
        actions = [BUMP] if a.bump else []
    elif on_hours:
        actions = [{k: x[k] for k in ("type", "at", "to_urgency")}
                   for x in cur.get("scheduled_actions") or []]
    else:
        actions = [BUMP]
    return {"incident_urgency_rule": rule, "support_hours": support, "scheduled_actions": actions}


def describe_urgency(s: dict) -> str:
    rule = s["incident_urgency_rule"]
    if rule["type"] != "use_support_hours":
        return f"urgency {rule.get('urgency')} (constant)"
    h = s.get("support_hours") or {}
    days = {"1,2,3,4,5,6,7": "daily", "1,2,3,4,5": "Mon-Fri"}.get(
        ",".join(map(str, h.get("days_of_week", []))), str(h.get("days_of_week")))
    bump = any(x.get("type") == "urgency_change" for x in s.get("scheduled_actions") or [])
    return (f"urgency {rule['during_support_hours'].get('urgency')} in support hours "
            f"{h.get('start_time', '')[:5]}-{h.get('end_time', '')[:5]} {days} {h.get('time_zone')}, "
            f"{rule['outside_support_hours'].get('urgency')} outside; morning bump "
            f"{'on' if bump else 'off'}")


def cmd_service(a) -> None:
    if a.action == "create":
        if not (a.name and a.ep):
            sys.exit("service create needs --name and --ep")
        body = {"type": "service", "name": a.name,
                "escalation_policy": {"id": ep(a.ep)["id"], "type": "escalation_policy_reference"},
                **urgency_fields(a, None)}
        if a.description:
            body["description"] = a.description
        return pd.write(a, "POST", "/services", {"service": body})
    s = service(need(a.ref, "a service"))
    if a.action == "show":
        print(json.dumps(s, indent=2) if a.json else
              f"{s['id']}  {s['name']}  {s['status']}  EP {s['escalation_policy']['summary']} "
              f"({s['escalation_policy']['id']})\n  {describe_urgency(s)}\n"
              f"  integrations: {', '.join(i['summary'] for i in s['integrations']) or 'none'}")
    elif a.action == "update":
        body: dict = {"type": "service"}
        if a.name:
            body["name"] = a.name
        if a.description:
            body["description"] = a.description
        if a.status:
            body["status"] = a.status
        if a.ep:
            body["escalation_policy"] = {"id": ep(a.ep)["id"], "type": "escalation_policy_reference"}
        body.update(urgency_fields(a, s))
        if len(body) == 1:
            sys.exit("service update: nothing to change")
        webhook_warning(s["id"])
        pd.write(a, "PUT", f"/services/{s['id']}", {"service": body})
    elif a.action == "delete":
        webhook_warning(s["id"])
        pd.write(a, "DELETE", f"/services/{s['id']}", None)
    elif a.action == "integrations":
        for i in s["integrations"]:
            full = pd.call("GET", f"/services/{s['id']}/integrations/{i['id']}")["integration"]
            key = full.get("integration_key") or full.get("integration_email") or ""
            shown = key if a.show_keys or "@" in key else (key[:4] + "..." if key else "")
            print(f"{full['id']}  {full['type']}  {full['name']}  {shown}")
    elif a.action == "add-integration":
        if a.type == "events":
            body = {"type": "events_api_v2_inbound_integration", "name": a.name or "Events API V2"}
        elif a.type == "email":
            if not a.email:
                sys.exit("--type email needs --email <local part> (becomes <local>@infowest.pagerduty.com)")
            body = {"type": "generic_email_inbound_integration", "name": a.name or "Email",
                    "integration_email": f"{a.email}@infowest.pagerduty.com"}
        else:
            sys.exit("add-integration needs --type events|email")
        path = f"/services/{s['id']}/integrations"
        if not a.yes:
            return pd.write(a, "POST", path, {"integration": body})
        made = pd.call("POST", path, body={"integration": body})["integration"]
        key = made.get("integration_key") or made.get("integration_email")
        if made.get("integration_key") and not a.show_keys:
            key = key[:4] + "... (masked; `service integrations --show-keys` reveals it)"
        print(f"Created {made['id']}  {made['type']}  {key}")


def ep_rules(e: dict) -> list[dict]:
    return [{"escalation_delay_in_minutes": r["escalation_delay_in_minutes"],
             "targets": [{"id": t["id"], "type": t["type"]} for t in r["targets"]]}
            for r in e["escalation_rules"]]


def level_index(rules: list[dict], n: str) -> int:
    if not n.isdigit() or not 1 <= int(n) <= len(rules):
        sys.exit(f"Level must be 1..{len(rules)}, got {n!r}")
    return int(n) - 1


def cmd_ep(a) -> None:
    if a.action == "create":
        if not (a.name and a.level):
            sys.exit("ep create needs --name and at least one --level")
        rules = [{"escalation_delay_in_minutes": a.delay, "targets": targets(t)} for t in a.level]
        body = {"type": "escalation_policy", "name": a.name, "num_loops": a.loops or 0,
                "escalation_rules": rules}
        return pd.write(a, "POST", "/escalation_policies", {"escalation_policy": body})
    e = ep(need(a.ref, "an escalation policy"))
    if a.action == "show":
        return print(json.dumps(e, indent=2)) if a.json else show_ep(e)
    if a.action == "delete":
        return pd.write(a, "DELETE", f"/escalation_policies/{e['id']}", None)
    show_ep(e)
    rules = ep_rules(e)
    body: dict = {"type": "escalation_policy"}
    if a.action == "update":
        if a.name:
            body["name"] = a.name
        if a.loops is not None:
            body["num_loops"] = a.loops
        if a.description:
            body["description"] = a.description
        if len(body) == 1:
            sys.exit("ep update: nothing to change")
    else:
        # PD replaces escalation_rules wholesale, so edit the current list and send all of it.
        if a.action == "add-level":
            if not a.level:
                sys.exit("add-level needs --level")
            at = level_index(rules + [{}], a.at) if a.at else len(rules)
            rules.insert(at, {"escalation_delay_in_minutes": a.delay, "targets": targets(a.level[0])})
        elif a.action == "set-level":
            i = level_index(rules, need(a.n, "a level number"))
            if not (a.level or a.delay_set):
                sys.exit("ep set-level: nothing to change (pass --level and/or --delay)")
            if a.level:
                rules[i]["targets"] = targets(a.level[0])
            if a.delay_set:
                rules[i]["escalation_delay_in_minutes"] = a.delay
        elif a.action == "remove-level":
            if len(rules) == 1:
                sys.exit("An escalation policy needs at least one level.")
            rules.pop(level_index(rules, need(a.n, "a level number")))
        body["escalation_rules"] = rules
    pd.write(a, "PUT", f"/escalation_policies/{e['id']}", {"escalation_policy": body})


def cmd_schedule(a) -> None:
    if a.action == "create":
        if not (a.name and a.users and a.start and a.rotation):
            sys.exit("schedule create needs --name, --users, --start and --rotation")
        start = when(a.start)
        layer = {"name": "Layer 1", "start": start, "rotation_virtual_start": start,
                 "rotation_turn_length_seconds": rotation_seconds(a.rotation),
                 "users": [{"user": user_ref(u)} for u in a.users.split(",")]}
        body = {"type": "schedule", "name": a.name, "time_zone": a.tz or "America/Denver", "schedule_layers": [layer]}
        return pd.write(a, "POST", "/schedules", {"schedule": body})
    s = schedule(need(a.ref, "a schedule"), window(a, 7) if a.action == "show" else None)
    if a.action == "show":
        return print(json.dumps(s, indent=2)) if a.json else show_schedule(s)
    require_v2(s, "Edit or delete it")
    if a.action == "delete":
        return pd.write(a, "DELETE", f"/schedules/{s['id']}", None)
    # edit-layer: PUT the whole schedule back with one layer changed.
    show_schedule(s)
    layers = s["schedule_layers"]
    i = level_index(layers, a.layer or "1")
    layer = layers[i]
    users = [u["user"]["id"] for u in layer["users"]]
    if a.users:
        users = [user_ref(u)["id"] for u in a.users.split(",")]
    for u in a.add_user:
        users.append(user_ref(u)["id"])
    for u in a.remove_user:
        uid = user_ref(u)["id"]
        if uid not in users:
            sys.exit(f"{u} is not in layer {i + 1}")
        users.remove(uid)
    if not users:
        sys.exit("A layer needs at least one user.")
    layer["users"] = [{"user": {"id": u, "type": "user_reference"}} for u in users]
    if a.rotation:
        layer["rotation_turn_length_seconds"] = rotation_seconds(a.rotation)
    body = {"type": "schedule", "name": s["name"], "time_zone": s["time_zone"],
            "schedule_layers": layers}
    print("Edits the layer in place (same ID and start), so the rotation is recomputed from its start "
          "and who is on call right now can change. Run `schedule show` afterwards.")
    pd.write(a, "PUT", f"/schedules/{s['id']}", {"schedule": body})


def cmd_override(a) -> None:
    s = schedule(need(a.ref, "a schedule"))
    require_v2(s, "Manage its overrides")
    if a.action == "list":
        rows = pd.call("GET", f"/schedules/{s['id']}/overrides", window(a, 14))["overrides"]
        for o in rows:
            print(f"{o['id']}  {o['start'][:16]} -> {o['end'][:16]}  {o['user']['summary']}")
        print(f"{len(rows)} override(s) on {s['name']}")
    elif a.action == "add":
        if not (a.user and a.start and a.end):
            sys.exit("override add needs --user, --start and --end")
        body = {"overrides": [{"start": when(a.start), "end": when(a.end), "user": user_ref(a.user)}]}
        resp = pd.write(a, "POST", f"/schedules/{s['id']}/overrides", body)
        if not a.yes:
            return
        # PD answers 2xx with a per-item {status, errors, override} list, so a rejected
        # override (overlap, bad user) still comes back as a successful HTTP call.
        items = resp.get("overrides") if isinstance(resp, dict) else resp
        items = [o if isinstance(o, dict) else {} for o in items or []]
        bad = [o for o in items if o.get("status") != 201]
        if bad or not items:
            why = "; ".join(", ".join(map(str, o.get("errors") or [])) or f"status {o.get('status')}"
                            for o in bad) or "no per-item status in the response"
            sys.exit(f"PD did not create the override: {why}")
    elif a.action == "delete":
        pd.write(a, "DELETE", f"/schedules/{s['id']}/overrides/{need(a.n, 'an override ID')}", None)


def cmd_maint(a) -> None:
    if a.action == "list":
        params = [("filter", a.filter)] + [("service_ids[]", pd.one_service_id(x)) for x in a.service]
        for m in pd.list_all("/maintenance_windows", "maintenance_windows", params):
            svcs = ", ".join(x["summary"] for x in m["services"])
            print(f"{m['id']}  {m['start_time'][:16]} -> {m['end_time'][:16]}  [{svcs}]  {m.get('description') or ''}")
    elif a.action == "create":
        if not (a.service and a.start and a.end and a.description):
            sys.exit("maint create needs --service, --start, --end and --description")
        body = {"type": "maintenance_window", "start_time": when(a.start), "end_time": when(a.end),
                "description": a.description,
                "services": [{"id": pd.one_service_id(x), "type": "service_reference"} for x in a.service]}
        print("During the window PD opens no incidents from these services' integrations, so nobody is paged.")
        pd.write(a, "POST", "/maintenance_windows", {"maintenance_window": body})
    elif a.action == "delete":
        mid = need(a.ref, "a maintenance window ID")
        print("Deleting an ongoing window ends it now; past windows can't be deleted.")
        pd.write(a, "DELETE", f"/maintenance_windows/{mid}", None)


def need(value: str | None, what: str) -> str:
    if not value:
        sys.exit(f"This action needs {what}.")
    return value


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area", choices=["service", "ep", "schedule", "override", "maint"])
    ap.add_argument("action")
    ap.add_argument("ref", nargs="?", help="service / EP / schedule name or ID")
    ap.add_argument("n", nargs="?", help="level number or override ID")
    ap.add_argument("--name")
    ap.add_argument("--description")
    ap.add_argument("--ep")
    ap.add_argument("--urgency", choices=["high", "low", "severity_based", "support-hours"])
    ap.add_argument("--hours", help="support hours HH:MM-HH:MM (with --urgency support-hours)")
    ap.add_argument("--days", help="support-hour days: daily, weekdays, or 1-7 list (1 = Monday)")
    ap.add_argument("--morning-bump", dest="bump", action="store_true", default=None)
    ap.add_argument("--no-morning-bump", dest="bump", action="store_false")
    ap.add_argument("--status", choices=["active", "disabled"])
    ap.add_argument("--type", choices=["events", "email"])
    ap.add_argument("--email")
    ap.add_argument("--show-keys", action="store_true")
    ap.add_argument("--level", action="append", default=[], help="TARGETS for one EP level")
    ap.add_argument("--delay", type=int, help="minutes before escalating past a level (default 30)")
    ap.add_argument("--at", help="add-level: insert at this level number")
    ap.add_argument("--loops", type=int)
    ap.add_argument("--users")
    ap.add_argument("--add-user", action="append", default=[])
    ap.add_argument("--remove-user", action="append", default=[])
    ap.add_argument("--layer")
    ap.add_argument("--rotation")
    ap.add_argument("--tz", help="IANA time zone (default America/Denver)")
    ap.add_argument("--user")
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--service", action="append", default=[])
    ap.add_argument("--filter", default="open", choices=["open", "ongoing", "future", "past", "all"])
    ap.add_argument("--from", dest="from_", help="From header (PD login email); only for account tokens")
    ap.add_argument("--yes", action="store_true", help="actually send a write")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    pd.FROM = a.from_
    a.delay_set = a.delay is not None
    a.delay = 30 if a.delay is None else a.delay
    actions = {
        "service": ("show", "create", "update", "delete", "integrations", "add-integration"),
        "ep": ("show", "create", "update", "delete", "add-level", "set-level", "remove-level"),
        "schedule": ("show", "create", "edit-layer", "delete"),
        "override": ("list", "add", "delete"),
        "maint": ("list", "create", "delete"),
    }
    if a.action not in actions[a.area]:
        ap.error(f"{a.area} actions: {', '.join(actions[a.area])}")
    {"service": cmd_service, "ep": cmd_ep, "schedule": cmd_schedule,
     "override": cmd_override, "maint": cmd_maint}[a.area](a)


if __name__ == "__main__":
    main()
