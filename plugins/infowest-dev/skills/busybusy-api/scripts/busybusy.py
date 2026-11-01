#!/usr/bin/env python3
"""Read-only CLI for the busybusy REST API (https://api.busybusy.io).

Reads only: members, projects, time entries, breaks, worked hours, and any other
resource through `list` / `get`. No creates, updates, approvals, or deletes.

Auth is the API key in a `api-key` request header, read from
BUSYBUSY_API_KEY (may live in ~/.config/infowest/.env, the shared InfoWest env
file). The key is never printed. Every request carries `_version=3.2`, the API
version InfoWest's n8n integration is built against.

busybusy's time-entry and break `start_time`/`end_time` are org-local wall-clock
seconds (local time encoded as if it were UTC), not true UTC: read them as UTC
and they are already local. Never add the entry's `offset` (that shifts them a
second time) and never apply a client-side timezone conversion. Only "today" (the default end
of a date range) comes from the clock, read in America/Denver.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

ENV_KEY = "BUSYBUSY_API_KEY"
ENV_URL = "BUSYBUSY_API_URL"
ENV_VERSION = "BUSYBUSY_API_VERSION"
DEFAULT_URL = "https://api.busybusy.io"
DEFAULT_VERSION = "3.2"
ORG_TZ = "America/Denver"
NULL = "_-NULL-_"  # busybusy's query token for "field is null"
PAGE_SIZE = 1000

MEMBER_COLUMNS = ["id", "first_name", "last_name", "email", "username", "member_number",
                  "time_location_required", "archived_on"]
PROJECT_COLUMNS = ["id", "title", "parent_project_id", "depth", "archived_on"]
ENTRY_COLUMNS = ["id", "member", "date", "start_local", "end_local", "hours", "unpaid_break_h",
                 "project_id", "cost_code_id", "start_location_id", "end_location_id"]
LOCATION_COLUMNS = ["start_lat", "start_lon", "start_acc_m", "end_lat", "end_lon", "end_acc_m"]
BREAK_COLUMNS = ["id", "time_entry_id", "start_local", "end_local", "minutes", "paid_break"]
SUMMARY_COLUMNS = ["member", "email", "member_number", "entries", "hours"]
BYDAY_COLUMNS = ["member", "date", "entries", "hours"]


class BusyError(Exception):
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
    def __init__(self, base_url: str, api_key: str, version: str, timeout: int = 120) -> None:
        self.base_url = base_url.rstrip("/")
        self.version = version
        self._key = api_key
        self.timeout = timeout
        self._members: dict[str, dict[str, Any]] | None = None

    def _open(self, url: str) -> dict[str, Any]:
        headers = {"api-key": self._key, "Accept": "application/json"}
        for attempt in range(4):
            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    body = json.loads(resp.read() or b"{}")
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 503) and attempt < 3:
                    wait = exc.headers.get("Retry-After")
                    delay = int(wait) if wait and wait.isdigit() else 2 ** (attempt + 1)
                    print(f"HTTP {exc.code} (throttled), retrying in {delay}s...", file=sys.stderr)
                    time.sleep(delay)
                    continue
                self._raise(exc, url)
            # A 200 can still carry success:false with error codes in `code`.
            if isinstance(body, dict) and body.get("success") is False:
                raise BusyError(f"busybusy returned success:false (code={body.get('code')}) for {_redact(url)}")
            return body
        raise BusyError(f"gave up on {_redact(url)} after repeated throttling")

    @staticmethod
    def _raise(exc: urllib.error.HTTPError, url: str) -> None:
        snippet = exc.read()[:300].decode("utf-8", "replace").strip()
        if exc.code == 401:
            raise BusyError(f"401 unauthorized: check {ENV_KEY} (missing, revoked, or wrong org). "
                            f"Body: {snippet}") from None
        if exc.code == 404:
            raise BusyError(f"404 not found: {_redact(url)} (unknown resource name? see "
                            "references/api-guide.md for the routes that exist)") from None
        raise BusyError(f"HTTP {exc.code} on {_redact(url)}: {snippet}") from None

    def url(self, resource: str, query: list[tuple[str, str]] | None = None) -> str:
        q = [("_version", self.version)] + list(query or [])
        return f"{self.base_url}/{resource.strip('/')}?{urllib.parse.urlencode(q)}"

    def page(self, resource: str, query: list[tuple[str, str]] | None = None) -> dict[str, Any]:
        return self._open(self.url(resource, query))

    def all(self, resource: str, query: list[tuple[str, str]] | None = None,
            max_pages: int = 200, strict: bool = False) -> list[dict[str, Any]]:
        """Every record, following the absolute `next` URL until it is absent.

        Hitting max_pages warns and returns what was read, or raises when `strict`
        (callers computing totals, which would otherwise come out silently short).
        """
        q = list(query or [])
        if not any(k == "page_size" for k, _ in q):
            q.append(("page_size", str(PAGE_SIZE)))
        url: str | None = self.url(resource, q)
        rows: list[dict[str, Any]] = []
        pages = 0
        while url:
            body = self._open(url)
            rows.extend(body.get("data") or [])
            url = body.get("next") or None
            # The key goes out with every request, so never follow `next` off the configured API.
            if url and not url.startswith(self.base_url + "/"):
                raise BusyError(f"refusing to follow `next` outside {self.base_url}: {_redact(url)}")
            pages += 1
            if pages >= max_pages and url:
                msg = f"stopped after {max_pages} pages; more data exists (raise --max-pages)"
                if strict:
                    raise BusyError(f"{msg}; totals would be incomplete")
                print(msg, file=sys.stderr)
                break
        return rows

    def members(self) -> dict[str, dict[str, Any]]:
        """Active and archived members by id (archived people still own old time entries)."""
        if self._members is None:
            self._members = {m["id"]: m for m in self.all("member")}
        return self._members


def _redact(url: str) -> str:
    return url.split("?", 1)[0]


# --- output ------------------------------------------------------------------

def emit(rows: Any, a: argparse.Namespace, columns: list[str] | None = None) -> None:
    if a.json or not isinstance(rows, list):
        json.dump(rows, sys.stdout, indent=2, default=str)
        print()
        return
    if not rows:
        print("(no rows)", file=sys.stderr)
        return
    if columns is None or a.all_columns:
        columns = []
        for r in rows:
            columns.extend(k for k in r if k not in columns)
    if a.csv:
        w = csv.DictWriter(sys.stdout, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    else:
        cells = [[_cell(r.get(c)) for c in columns] for r in rows]
        widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(columns)]
        print("  ".join(c.ljust(widths[i]) for i, c in enumerate(columns)))
        for row in cells:
            print("  ".join(v.ljust(widths[i]) for i, v in enumerate(row)).rstrip())
    print(f"{len(rows)} rows", file=sys.stderr)


def _cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=str)
    return str(v)


# --- time helpers ------------------------------------------------------------

def _local(epoch: Any) -> datetime | None:
    """Org-local wall clock as a naive datetime; entry/break times are already local."""
    if epoch in (None, ""):
        return None
    return datetime.fromtimestamp(int(epoch), tz=timezone.utc).replace(tzinfo=None)


def _fmt(dt: datetime | None) -> str:
    return dt.strftime("%Y-%m-%d %H:%M") if dt else ""


def _today() -> date:
    """The org's current date (America/Denver), not the machine's."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(ORG_TZ)).date()
    except Exception:  # no tzdata (Windows without the tzdata package)
        # Fixed MST: during daylight time, 00:00-01:00 local still reads as yesterday.
        print(f"no tz database for {ORG_TZ}; assuming UTC-7 for today's date", file=sys.stderr)
        return (datetime.now(timezone.utc) - timedelta(hours=7)).date()


def _day_bounds(start: str | None, end: str | None, default_days: int) -> tuple[date, date]:
    end_d = date.fromisoformat(end) if end else _today()
    start_d = date.fromisoformat(start) if start else end_d - timedelta(days=default_days - 1)
    if start_d > end_d:
        raise BusyError(f"--start {start_d} is after --end {end_d}")
    return start_d, end_d


def _midnight(d: date) -> int:
    """Local midnight of d in local seconds, the space entry times and _local() use."""
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())


def _epoch_floor(d: date) -> int:
    # One day of slack before local midnight covers any UTC offset; the local-day
    # overlap test afterwards is what actually decides membership.
    return _midnight(d) - 86400


def _member_label(m: dict[str, Any] | None, member_id: str) -> str:
    if not m:
        return f"#{member_id[:8]}"
    name = " ".join(p for p in (m.get("first_name"), m.get("last_name")) if p)
    return name or m.get("email") or m.get("username") or f"#{member_id[:8]}"


def resolve_members(c: Client, whos: list[str] | None) -> set[str] | None:
    """Member ids for id / email / username / name-substring arguments (None = everyone)."""
    if not whos:
        return None
    ids: set[str] = set()
    members = c.members()
    for who in whos:
        needle = who.strip().lower()
        if needle in members:
            ids.add(needle)
            continue
        exact = [m for m in members.values()
                 if needle in ((m.get("email") or "").lower(), (m.get("username") or "").lower(),
                               str(m.get("member_number") or "").lower())]
        hits = exact or [m for m in members.values()
                         if needle in f"{m.get('first_name') or ''} {m.get('last_name') or ''}".lower()]
        if len(hits) == 1:
            ids.add(hits[0]["id"])
        elif not hits:
            raise BusyError(f"no member matches {who!r}")
        else:
            names = ", ".join(_member_label(h, h["id"]) for h in hits[:15])
            raise BusyError(f"{len(hits)} members match {who!r}: {names}. Use an email or longer name.")
    return ids


# --- time entries and hours ----------------------------------------------------

def fetch_entries(c: Client, start_d: date, end_d: date, member_ids: set[str] | None,
                  max_pages: int, strict: bool = False
                  ) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Entries overlapping org-local days [start_d, end_d], plus their breaks.

    Overlap rather than start date, so a shift that began the night before start_d is
    included (callers count only its in-range part). Open entries are included if they
    started by end_d.

    Server-side filtering uses `_gte[updated_on]`, the filter InfoWest's production sync
    relies on: an entry is last updated at or after its clock-out, so one that runs into
    the range (even from the night before) can't have been last updated before it, and
    this misses nothing; entries updated later for earlier days are dropped by the
    local-date clamp. Breaks get the same treatment.
    """
    floor = str(_epoch_floor(start_d))
    lo, hi = _midnight(start_d), _midnight(end_d + timedelta(days=1))
    q = [("_gte[updated_on]", floor), ("deleted_on", NULL), ("_asc[]", "updated_on")]
    entries = []
    for t in c.all("time-entry", q, max_pages, strict):
        if t.get("deleted_on") or t.get("start_time") in (None, ""):
            continue
        if member_ids is not None and t.get("member_id") not in member_ids:
            continue
        ls = int(t["start_time"])
        le = int(t["end_time"]) if t.get("end_time") else None
        if ls < hi and (ls >= lo or le is None or le > lo):
            entries.append(t)
    wanted = {t["id"] for t in entries}
    breaks: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if wanted:
        for b in c.all("time-entry-break", q, max_pages, strict):
            if b.get("time_entry_id") in wanted and not b.get("deleted_on"):
                breaks[b["time_entry_id"]].append(b)
    return entries, breaks


def worked_by_day(t: dict[str, Any], bks: list[dict[str, Any]]) -> dict[date, int]:
    """Net worked seconds of a closed entry per org-local day, split at local midnight.

    In local seconds (entry times are already local), remove closed unpaid breaks
    clamped to the entry, then cut what's left at each midnight, so a break comes off the
    day it was taken. Paid breaks count as worked time. Because the times are local wall
    clock, an entry spanning a DST change is an hour long or short.
    """
    s0, e0 = int(t["start_time"]), int(t["end_time"])
    spans = sorted((max(int(b["start_time"]), s0), min(int(b["end_time"]), e0))
                   for b in bks if b.get("paid_break") is False and b.get("end_time"))
    worked, cursor = [], s0
    # Overlapping breaks merge via the cursor, so a double-logged break isn't deducted twice.
    for s, e in [sp for sp in spans if sp[1] > sp[0]] + [(e0, e0)]:
        if s > cursor:
            worked.append((cursor, s))
        cursor = max(cursor, e)
    days: dict[date, int] = defaultdict(int)
    for s, e in worked:
        while s < e:
            cut = min(e, (s // 86400 + 1) * 86400)
            days[datetime.fromtimestamp(s, tz=timezone.utc).date()] += cut - s
            s = cut
    return dict(days)


def entry_row(t: dict[str, Any], bks: list[dict[str, Any]], members: dict[str, dict[str, Any]]) -> dict[str, Any]:
    ls = _local(t.get("start_time"))
    le = _local(t.get("end_time"))
    brk, hours = 0, None
    if t.get("end_time"):
        net = sum(worked_by_day(t, bks).values())
        brk = int(t["end_time"]) - int(t["start_time"]) - net
        hours = round(net / 3600, 2)
    row = dict(t)
    row.update({
        "member": _member_label(members.get(t.get("member_id")), t.get("member_id", "")),
        "date": ls.date().isoformat() if ls else "",
        "start_local": _fmt(ls), "end_local": _fmt(le),
        "hours": hours, "unpaid_break_h": round(brk / 3600, 2) if brk else 0,
    })
    return row


def add_locations(c: Client, rows: list[dict[str, Any]]) -> None:
    """Resolve start/end_location_id through member-location (one request per id, cached)."""
    cache: dict[str, dict[str, Any] | None] = {}

    def loc(lid: str | None) -> dict[str, Any] | None:
        if not lid:
            return None
        if lid not in cache:
            cache[lid] = next(iter(c.page("member-location", [("id", lid)]).get("data") or []), None)
        return cache[lid]

    for r in rows:
        for side in ("start", "end"):
            l = loc(r.get(f"{side}_location_id"))
            r[f"{side}_lat"] = l.get("latitude") if l else None
            r[f"{side}_lon"] = l.get("longitude") if l else None
            acc = l.get("horizontal_accuracy") if l else None
            r[f"{side}_acc_m"] = round(acc) if acc is not None else None


def cmd_time_entries(c: Client, a: argparse.Namespace) -> None:
    start_d, end_d = _day_bounds(a.start, a.end, 7)
    entries, breaks = fetch_entries(c, start_d, end_d, resolve_members(c, a.member), a.max_pages,
                                    strict=a.summary or a.by_day)
    members = c.members()
    if a.open:
        entries = [t for t in entries if not t.get("end_time")]
    if a.project:
        entries = [t for t in entries if t.get("project_id") == a.project]
    open_n = sum(1 for t in entries if not t.get("end_time"))
    if open_n and not a.open:
        print(f"{open_n} entries still open (no clock-out); hours blank and excluded from totals",
              file=sys.stderr)
    if a.summary or a.by_day:
        agg: dict[tuple, dict[str, Any]] = {}
        for t in entries:
            if not t.get("end_time"):
                continue
            # Only the in-range part of a shift crossing midnight at either end of the range.
            days = {d: s for d, s in worked_by_day(t, breaks.get(t["id"], [])).items()
                    if start_d <= d <= end_d}
            if a.summary:
                days = {None: sum(days.values())} if days else {}
            mid = t.get("member_id", "")
            for d, secs in days.items():
                g = agg.get((mid, d))
                if g is None:
                    m = members.get(mid) or {}
                    g = agg[(mid, d)] = {"member": _member_label(members.get(mid), mid),
                                         "email": m.get("email"), "member_number": m.get("member_number")}
                    if d is not None:
                        g["date"] = d.isoformat()
                    g.update(entries=0, seconds=0)
                g["entries"] += 1
                g["seconds"] += secs
        out = sorted(agg.values(), key=lambda g: (g["member"], g.get("date", "")))
        for g in out:  # sum seconds, round once
            g["hours"] = round(g.pop("seconds") / 3600, 2)
        emit(out, a, SUMMARY_COLUMNS if a.summary else BYDAY_COLUMNS)
        return
    rows = [entry_row(t, breaks.get(t["id"], []), members) for t in entries]
    rows.sort(key=lambda r: (r["member"], r["start_local"]))
    if a.locations:
        add_locations(c, rows)
        missing = sum(1 for r in rows if r["start_lat"] is None)
        if missing:
            print(f"{missing} entries have no start location (mostly mid-shift project/cost-code "
                  "switches; see SKILL.md 'Clock-in locations')", file=sys.stderr)
        emit(rows, a, ENTRY_COLUMNS[:9] + LOCATION_COLUMNS)
        return
    emit(rows, a, ENTRY_COLUMNS)


def cmd_breaks(c: Client, a: argparse.Namespace) -> None:
    start_d, end_d = _day_bounds(a.start, a.end, 7)
    entries, breaks = fetch_entries(c, start_d, end_d, resolve_members(c, a.member), a.max_pages)
    rows = []
    for tid, bks in breaks.items():
        for b in bks:
            ls = _local(b.get("start_time"))
            le = _local(b.get("end_time"))
            row = dict(b)
            row.update({"start_local": _fmt(ls), "end_local": _fmt(le),
                        "minutes": round((int(b["end_time"]) - int(b["start_time"])) / 60)
                        if b.get("end_time") else None})
            rows.append(row)
    rows.sort(key=lambda r: r["start_local"])
    emit(rows, a, BREAK_COLUMNS)


def cmd_clocked_in(c: Client, a: argparse.Namespace) -> None:
    today = _today()
    entries, breaks = fetch_entries(c, today - timedelta(days=a.days), today, None, a.max_pages)
    members = c.members()
    rows = [entry_row(t, breaks.get(t["id"], []), members) for t in entries if not t.get("end_time")]
    rows.sort(key=lambda r: r["start_local"])
    emit(rows, a, ["member", "start_local", "project_id", "cost_code_id", "start_location_id"])


# --- directory-style resources -------------------------------------------------

def cmd_members(c: Client, a: argparse.Namespace) -> None:
    q = [] if a.include_archived else [("archived_on", NULL)]
    rows = c.all("member", q, a.max_pages)
    if a.search:
        n = a.search.lower()
        rows = [m for m in rows if n in " ".join(str(m.get(k) or "") for k in
                ("first_name", "last_name", "email", "username", "member_number")).lower()]
    rows.sort(key=lambda m: ((m.get("last_name") or "").lower(), (m.get("first_name") or "").lower()))
    emit(rows, a, MEMBER_COLUMNS)


def cmd_projects(c: Client, a: argparse.Namespace) -> None:
    q = [] if a.include_archived else [("archived_on", NULL)]
    rows = c.all("project", q, a.max_pages)
    if a.search:
        n = a.search.lower()
        rows = [p for p in rows if n in " ".join(str(v) for v in p.values() if isinstance(v, str)).lower()]
    rows.sort(key=lambda p: (p.get("title") or "").lower())
    emit(rows, a, PROJECT_COLUMNS)


def _parse_query(pairs: list[str]) -> list[tuple[str, str]]:
    out = []
    for p in pairs:
        if "=" not in p:
            raise BusyError(f"-q expects KEY=VALUE, got {p!r}")
        k, _, v = p.partition("=")
        out.append((k, NULL if v.lower() in ("null", NULL.lower()) else v))
    return out


def _split_inline(path: str, pairs: list[str]) -> tuple[str, list[str]]:
    # `get member?archived_on=null` would otherwise percent-encode into the route.
    if "?" in path:
        path, _, qs = path.partition("?")
        pairs = [f"{k}={v}" for k, v in urllib.parse.parse_qsl(qs, keep_blank_values=True)] + pairs
    return path, pairs


def _redact_keys(rows: Any) -> Any:
    # GET api-key returns every Integration Key's secret in `key`; never print them.
    # Redact `key` on every resource: matching the path misses `./api-key`, `Api-Key`,
    # `api%2Dkey` and the like, which the server may still route to api-key.
    for r in rows if isinstance(rows, list) else [rows]:
        if isinstance(r, dict) and isinstance(r.get("key"), str) and r["key"]:
            r["key"] = r["key"][:4] + "...(redacted)"
    return rows


def cmd_list(c: Client, a: argparse.Namespace) -> None:
    path, pairs = _split_inline(a.resource, a.query)
    emit(_redact_keys(c.all(path, _parse_query(pairs), a.max_pages)), a)


def cmd_get(c: Client, a: argparse.Namespace) -> None:
    path, pairs = _split_inline(a.path, a.query)
    body = c.page(path, _parse_query(pairs))
    # Redact first: without a `data` envelope the record itself is the metadata.
    data = _redact_keys(body.get("data", body))
    meta = {k: v for k, v in body.items() if k != "data"}
    print(json.dumps(meta, default=str), file=sys.stderr)
    emit(data, a)


# --- argparse ----------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="busybusy.py", description=__doc__.split("\n\n")[0])
    p.add_argument("--json", action="store_true", help="raw JSON")
    p.add_argument("--csv", action="store_true", help="CSV of the table columns")
    p.add_argument("--all-columns", action="store_true", help="every field, not the curated columns")
    sub = p.add_subparsers(dest="cmd", required=True)

    def paged(s: argparse.ArgumentParser) -> argparse.ArgumentParser:
        s.add_argument("--max-pages", type=int, default=200, help="safety cap on pages fetched")
        return s

    s = paged(sub.add_parser("members", help="members (employees); active only unless --include-archived"))
    s.add_argument("--search", help="substring over name/email/username/member_number")
    s.add_argument("--include-archived", action="store_true")
    s.set_defaults(func=cmd_members)

    s = paged(sub.add_parser("projects", help="projects (jobs); active only unless --include-archived"))
    s.add_argument("--search", help="substring over any text field (title, number, ...)")
    s.add_argument("--include-archived", action="store_true")
    s.set_defaults(func=cmd_projects)

    for name, func, helptext in (
            ("time-entries", cmd_time_entries, "time entries by org-local work date (default: last 7 days)"),
            ("breaks", cmd_breaks, "breaks on the time entries in a date range")):
        s = paged(sub.add_parser(name, help=helptext))
        s.add_argument("--start", help="YYYY-MM-DD, org-local work date")
        s.add_argument("--end", help="YYYY-MM-DD, inclusive (default today)")
        s.add_argument("--member", action="append", help="id, email, username, member_number or name; repeatable")
        if name == "time-entries":
            s.add_argument("--project", help="project id")
            s.add_argument("--open", action="store_true", help="only entries with no clock-out")
            # Each picks a different output shape, so they can't combine.
            shape = s.add_mutually_exclusive_group()
            shape.add_argument("--summary", action="store_true", help="net hours per member")
            shape.add_argument("--by-day", action="store_true", help="net hours per member per day")
            shape.add_argument("--locations", action="store_true",
                               help="add start/end lat, lon, accuracy (one member-location call per id)")
        s.set_defaults(func=func)

    s = paged(sub.add_parser("clocked-in", help="who is on the clock now, incl. forgotten clock-outs"))
    s.add_argument("--days", type=int, default=7,
                   help="look back N days (default 7); an open entry untouched for longer is missed")
    s.set_defaults(func=cmd_clocked_in)

    s = paged(sub.add_parser("list", help="every record of any resource, all pages (e.g. cost-code, member-location)"))
    s.add_argument("resource")
    s.add_argument("-q", "--query", action="append", default=[], metavar="KEY=VALUE",
                   help="filters, e.g. archived_on=null, '_gte[updated_on]=1759300000', id=<uuid>")
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("get", help="one raw page of any resource; envelope metadata to stderr")
    s.add_argument("path")
    s.add_argument("-q", "--query", action="append", default=[], metavar="KEY=VALUE")
    s.set_defaults(func=cmd_get)
    return p


OUTPUT_FLAGS = ("--json", "--csv", "--all-columns")


def main(argv: list[str] | None = None) -> int:
    # The output flags are global; accept them after the subcommand too by hoisting them.
    argv = list(sys.argv[1:] if argv is None else argv)
    argv = [x for x in argv if x in OUTPUT_FLAGS] + [x for x in argv if x not in OUTPUT_FLAGS]
    a = build_parser().parse_args(argv)
    _load_infowest_env()
    key = os.environ.get(ENV_KEY)
    if not key:
        print(f"set {ENV_KEY} (env or ~/.config/infowest/.env)", file=sys.stderr)
        return 2
    client = Client(os.environ.get(ENV_URL) or DEFAULT_URL, key,
                    os.environ.get(ENV_VERSION) or DEFAULT_VERSION)
    try:
        a.func(client, a)
    except BusyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"error: could not reach {client.base_url}: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
