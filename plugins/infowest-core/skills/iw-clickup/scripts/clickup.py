#!/usr/bin/env python3
"""Direct ClickUp REST API (v2) CLI for InfoWest's workspace — for what the MCP connector
can't do, or when it isn't connected.

Reads: who the token is, a task (custom ids like IIW-2004 work), every task in a list (paged
to the end), a list's statuses, workspace members (optionally with each one's role —
Enterprise-only endpoint), webhooks, and any GET.

Writes are dry-run by default and need --yes: create a task, comment on one, close one (with
the list's own "closed" status), or send any other request. There is no dedicated delete
command on purpose (`request DELETE` exists for the rare case); prefer deleting in the ClickUp
UI, where trash is recoverable.

Auth is a personal API token (pk_..., sent as `Authorization: <token>`, no "Bearer") from
CLICKUP_API_TOKEN; the workspace from CLICKUP_TEAM_ID (default InfoWest's 14300264). Both may
live in ~/.config/infowest/.env (shared InfoWest env file). The token carries every permission
of its user and is never printed; webhook secrets are redacted from output.

Docs: https://developer.clickup.com/reference — getauthorizeduser, gettask, gettasks (100 per
page, `page` from 0 until `last_page`), getlist (`statuses[].type`), getworkspaceseats,
getuser (Enterprise), getwebhooks, createtask, createtaskcomment, updatetask.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

ENV_TOKEN = "CLICKUP_API_TOKEN"
ENV_TEAM = "CLICKUP_TEAM_ID"
DEFAULT_TEAM = "14300264"
API = "https://api.clickup.com/api/v2"
ROLES = {1: "owner", 2: "admin", 3: "member", 4: "guest"}
CUSTOM_ID = re.compile(r"^[A-Za-z]+-\d+$")  # e.g. IIW-2004: needs custom_task_ids + team_id


class CUError(Exception):
    """A user-facing error with an already-readable message."""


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


class Client:
    def __init__(self, token: str, team: str, timeout: int = 60) -> None:
        self.token, self.team, self.timeout = token.strip(), str(team).strip(), timeout

    def request(self, method: str, path: str, query: dict[str, Any] | None = None,
                body: Any = None) -> Any:
        if not path.startswith("/"):
            path = "/" + path
        path = re.sub(r"^/api/v2(?=/)", "", path)  # accept full paths as the docs print them
        # An inline "?a=b" would otherwise be percent-encoded into the path; pairs keep repeats.
        path, _, inline = path.partition("?")
        pairs = urllib.parse.parse_qsl(inline, keep_blank_values=True)
        for k, v in (query or {}).items():
            if v is not None:
                pairs += [(k, x) for x in v] if isinstance(v, (list, tuple)) else [(k, v)]
        url = API + urllib.parse.quote(path, safe="/{}")
        if pairs:
            url += "?" + urllib.parse.urlencode(pairs)
        headers = {"Authorization": self.token, "Accept": "application/json"}
        data = None
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        for attempt in range(5):
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                    return json.loads(raw) if raw.strip() else {}
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 4:
                    reset = exc.headers.get("X-RateLimit-Reset") or ""
                    delay = int(reset) - time.time() if reset.isdigit() else 2 ** (attempt + 1)
                    delay = min(max(delay, 1), 60)
                    print(f"HTTP 429 (rate limited), retrying in {delay:.0f}s...", file=sys.stderr)
                    time.sleep(delay)
                    continue
                detail = exc.read().decode("utf-8", "replace")[:300]
                hint = (" — check CLICKUP_API_TOKEN, and that its user can see this"
                        if exc.code in (401, 403) else "")
                raise CUError(f"{method} {path}: HTTP {exc.code} {detail}{hint}") from None
        raise CUError(f"{method} {path}: still rate-limited after 5 tries")

    def get(self, path: str, **query: Any) -> Any:
        return self.request("GET", path, query or None)

    def task_query(self, task_id: str) -> dict[str, Any]:
        return ({"custom_task_ids": "true", "team_id": self.team}
                if CUSTOM_ID.match(task_id) else {})

    def closed_status(self, list_id: str) -> str:
        statuses = self.get(f"/list/{list_id}").get("statuses") or []
        closed = [s["status"] for s in statuses if s.get("type") == "closed"]
        if not closed:
            raise CUError(f"list {list_id} has no status of type 'closed'")
        return closed[0]


def _mountain():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("America/Denver")
    except Exception:  # no tz database on this platform (Windows without tzdata)
        print("warning: America/Denver unavailable (install tzdata); using UTC midnight",
              file=sys.stderr)
        return timezone.utc


# --- output -----------------------------------------------------------------------------

def _ms(value: Any) -> str:
    if value in (None, "", "0", 0):
        return ""
    return datetime.fromtimestamp(int(value) / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M")


def _table(rows: list[dict[str, Any]], cols: list[str]) -> None:
    if not rows:
        print("(none)")
        return
    widths = {c: min(max(len(c), *(len(str(r.get(c, ""))) for r in rows)), 60) for c in cols}
    print("  ".join(c.ljust(widths[c]) for c in cols))
    for r in rows:
        print("  ".join(str(r.get(c, ""))[:60].ljust(widths[c]) for c in cols))


def _emit(args: argparse.Namespace, data: Any, rows: list[dict[str, Any]], cols: list[str]):
    if args.json:
        print(json.dumps(data, indent=2, default=str))
    else:
        _table(rows, cols)


def _redact(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: ("‹redacted›" if k == "secret" else _redact(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact(v) for v in obj]
    return obj


def _write(args: argparse.Namespace, method: str, path: str, body: Any) -> Any:
    if not args.yes:
        print(f"DRY RUN — would send {method} {path}")
        if body is not None:
            print(json.dumps(body, indent=2))
        print("Re-run with --yes to send it.")
        return None
    return args.client.request(method, path, body=body)


# --- commands -----------------------------------------------------------------------------

def cmd_whoami(a):
    user = (a.client.get("/user").get("user") or {})
    teams = a.client.get("/team").get("teams") or []
    rows = [{"team_id": t.get("id"), "workspace": t.get("name"),
             "members": len(t.get("members") or [])} for t in teams]
    print(f"Token acts as: {user.get('username')} <{user.get('email')}> (id {user.get('id')})")
    _emit(a, {"user": user, "teams": [{k: t.get(k) for k in ("id", "name")} for t in teams]},
          rows, ["team_id", "workspace", "members"])


def cmd_get(a):
    query: dict[str, list[str]] = {}
    for q in a.query or []:
        k, sep, v = q.partition("=")
        if not sep or not k:
            raise CUError(f"-q expects K=V, got {q!r}")
        query.setdefault(k, []).append(v)    # repeated keys (statuses[]=a&statuses[]=b) survive
    print(json.dumps(_redact(a.client.request("GET", a.path, query or None)), indent=2,
                     default=str))


def cmd_request(a):
    body = json.loads(a.data) if a.data else None
    if a.method.upper() == "GET":
        raise CUError("use `get` for reads")
    result = _write(a, a.method.upper(), a.path, body)
    if result is not None:
        print(json.dumps(_redact(result), indent=2, default=str))


def cmd_task(a):
    t = a.client.get(f"/task/{a.task_id}", **a.client.task_query(a.task_id),
                     include_markdown_description="true")
    if a.json:
        print(json.dumps(t, indent=2, default=str))
        return
    print(f"{t.get('custom_id') or t.get('id')}  {t.get('name')}")
    print(f"  status: {(t.get('status') or {}).get('status')}  "
          f"list: {(t.get('list') or {}).get('name')} ({(t.get('list') or {}).get('id')})")
    print(f"  assignees: {', '.join(x.get('username', '') for x in t.get('assignees') or [])}")
    print(f"  created {_ms(t.get('date_created'))}  updated {_ms(t.get('date_updated'))}  "
          f"due {_ms(t.get('due_date'))}")
    print(f"  {t.get('url')}")
    if t.get("markdown_description") or t.get("description"):
        print("\n" + (t.get("markdown_description") or t.get("description")))


def cmd_tasks(a):
    query: dict[str, Any] = {"include_closed": str(a.include_closed).lower(),
                             "subtasks": str(a.subtasks).lower(), "order_by": "updated"}
    if a.status:
        query["statuses[]"] = a.status
    if a.updated_since:   # midnight Mountain time, the zone the rest of the skill reasons in
        since = datetime.strptime(a.updated_since, "%Y-%m-%d").replace(tzinfo=_mountain())
        query["date_updated_gt"] = int(since.timestamp() * 1000)
    tasks, page = [], 0
    while True:                      # 100 per page; keep going until ClickUp says last_page
        body = a.client.get(f"/list/{a.list_id}/task", page=page, **query)
        tasks.extend(body.get("tasks") or [])
        if body.get("last_page") or not body.get("tasks"):
            break
        page += 1
    rows = [{"id": t.get("custom_id") or t.get("id"), "status": (t.get("status") or {}).get(
        "status"), "updated": _ms(t.get("date_updated")), "name": t.get("name")} for t in tasks]
    print(f"{len(tasks)} task(s) over {page + 1} page(s)", file=sys.stderr)
    _emit(a, tasks, rows, ["id", "status", "updated", "name"])


def cmd_statuses(a):
    body = a.client.get(f"/list/{a.list_id}")
    rows = [{"status": s.get("status"), "type": s.get("type"), "order": s.get("orderindex")}
            for s in body.get("statuses") or []]
    print(f"List {body.get('name')} ({a.list_id})", file=sys.stderr)
    _emit(a, body.get("statuses"), rows, ["status", "type", "order"])


def cmd_members(a):
    team = next((t for t in a.client.get("/team").get("teams") or []
                 if str(t.get("id")) == a.client.team), None)
    if team is None:
        raise CUError(f"workspace {a.client.team} isn't visible to this token")
    rows = []
    for m in team.get("members") or []:
        u = m.get("user") or {}
        row = {"id": u.get("id"), "username": u.get("username"), "email": u.get("email"),
               "role": ROLES.get(u.get("role"), u.get("role") or "")}
        if a.roles:   # Enterprise-only endpoint, one call per member
            d = (a.client.get(f"/team/{a.client.team}/user/{u['id']}",
                              include_shared="false").get("member") or {}).get("user") or {}
            row.update(role=ROLES.get(d.get("role"), d.get("role")),
                       custom_role=(d.get("custom_role") or {}).get("name") or "",
                       last_active=_ms(d.get("last_active")))
        rows.append(row)
    cols = ["id", "username", "email", "role"] + (["custom_role", "last_active"] if a.roles
                                                  else [])
    print(f"{len(rows)} member(s) in {team.get('name')}", file=sys.stderr)
    _emit(a, rows, rows, cols)


def cmd_webhooks(a):
    hooks = a.client.get(f"/team/{a.client.team}/webhook").get("webhooks") or []
    rows = [{"id": h.get("id"), "endpoint": h.get("endpoint"),
             "events": ",".join(h.get("events") or []),
             "health": (h.get("health") or {}).get("status"),
             "fails": (h.get("health") or {}).get("fail_count")} for h in hooks]
    print("Only webhooks created by this token's user are listed (ClickUp's rule).",
          file=sys.stderr)
    _emit(a, _redact(hooks), rows, ["id", "health", "fails", "endpoint", "events"])


def cmd_create_task(a):
    body: dict[str, Any] = {"name": a.name}
    if a.description:
        body["markdown_content"] = a.description
    if a.status:
        body["status"] = a.status
    result = _write(a, "POST", f"/list/{a.list_id}/task", body)
    if result:
        print(f"created {result.get('id')}  {result.get('url')}")


def cmd_comment(a):
    path = f"/task/{a.task_id}/comment"
    q = a.client.task_query(a.task_id)
    if q:
        path += "?" + urllib.parse.urlencode(q)
    if _write(a, "POST", path, {"comment_text": a.text, "notify_all": False}) is not None:
        print("comment added")


def cmd_close(a):
    t = a.client.get(f"/task/{a.task_id}", **a.client.task_query(a.task_id))
    status = a.client.closed_status((t.get("list") or {})["id"])
    task_id = t["id"]       # the internal id: no custom-id query needed from here on
    if a.comment:
        _write(a, "POST", f"/task/{task_id}/comment",
               {"comment_text": a.comment, "notify_all": False})
    if _write(a, "PUT", f"/task/{task_id}", {"status": status}) is not None:
        print(f"{t.get('custom_id') or task_id} → {status}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_):
        s = sub.add_parser(name, help=help_)
        s.set_defaults(func=fn)
        s.add_argument("--json", action="store_true", help="raw JSON instead of a table")
        return s

    add("whoami", cmd_whoami, "the token's user and the workspaces it sees")
    s = add("get", cmd_get, "any GET, e.g. /list/901234567890 or /team/14300264/seats")
    s.add_argument("path")
    s.add_argument("-q", "--query", action="append", metavar="K=V")
    s = add("request", cmd_request, "any write (POST/PUT/DELETE); dry run without --yes")
    s.add_argument("method")
    s.add_argument("path")
    s.add_argument("--data", help="JSON body")
    s.add_argument("--yes", action="store_true")
    s = add("task", cmd_task, "one task (internal id or custom id like IIW-2004)")
    s.add_argument("task_id")
    s = add("tasks", cmd_tasks, "every task in a list, paged to the end")
    s.add_argument("list_id")
    s.add_argument("--status", action="append", help="repeatable status filter")
    s.add_argument("--include-closed", action="store_true")
    s.add_argument("--subtasks", action="store_true")
    s.add_argument("--updated-since", metavar="YYYY-MM-DD", help="from midnight Mountain time")
    s = add("statuses", cmd_statuses, "a list's statuses and their types")
    s.add_argument("list_id")
    s = add("members", cmd_members, "workspace members")
    s.add_argument("--roles", action="store_true",
                   help="add role, custom role and last active (Enterprise; 1 call/member)")
    add("webhooks", cmd_webhooks, "webhooks this token's user created (secrets redacted)")
    s = add("create-task", cmd_create_task, "create a task in a list (dry run without --yes)")
    s.add_argument("list_id")
    s.add_argument("--name", required=True)
    s.add_argument("--description", help="markdown body")
    s.add_argument("--status")
    s.add_argument("--yes", action="store_true")
    s = add("comment", cmd_comment, "comment on a task (dry run without --yes)")
    s.add_argument("task_id")
    s.add_argument("--text", required=True)
    s.add_argument("--yes", action="store_true")
    s = add("close", cmd_close, "move a task to its list's closed status (dry run without --yes)")
    s.add_argument("task_id")
    s.add_argument("--comment", help="add this comment first")
    s.add_argument("--yes", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _load_infowest_env()
    token = os.environ.get(ENV_TOKEN)
    if not token:
        print(f"set {ENV_TOKEN} (env or ~/.config/infowest/.env)", file=sys.stderr)
        return 2
    args.client = Client(token, os.environ.get(ENV_TEAM) or DEFAULT_TEAM)
    try:
        args.func(args)
    except CUError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"error: could not reach api.clickup.com: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
