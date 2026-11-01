#!/usr/bin/env python3
"""Read-only CLI for the BambooHR API (https://{subdomain}.bamboohr.com/api/v1).

Reads only: directory, employee records and tables, field/table metadata,
who's out, time off requests and balances, timesheet clock entries, changed
employee IDs, datasets, saved reports, company info. No creates, updates,
approvals, or deletes, even though an API key would allow whatever its owner
can do in the UI.

Auth is the API key as the HTTP Basic username (password is ignored), read
from BAMBOOHR_API_KEY; tenant from BAMBOOHR_SUBDOMAIN. Both may live in
~/.config/infowest/.env (shared InfoWest env file). The key is never printed.

A key inherits every permission of the user who created it. Fields that user
cannot see are silently omitted or nulled (no error), so `employee` reports
which requested fields did not come back.
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from typing import Any

ENV_SUBDOMAIN = "BAMBOOHR_SUBDOMAIN"
ENV_KEY = "BAMBOOHR_API_KEY"

DIRECTORY_COLUMNS = ["id", "displayName", "jobTitle", "department", "division", "location",
                     "supervisor", "workEmail", "mobilePhone", "workPhoneExtension"]
EMPLOYEE_DEFAULT_FIELDS = ["firstName", "lastName", "preferredName", "employeeNumber", "jobTitle",
                           "department", "division", "location", "supervisor", "supervisorEId",
                           "supervisorEmail", "workEmail", "workPhone", "workPhoneExtension",
                           "mobilePhone", "status", "employmentHistoryStatus", "hireDate",
                           "originalHireDate", "terminationDate", "lastChanged"]
ROSTER_COLUMNS = ["employeeId", "firstName", "lastName", "preferredName", "jobTitleName", "status",
                  "_restrictedFields"]
FIELD_COLUMNS = ["id", "alias", "name", "type"]
TIMEOFF_COLUMNS = ["id", "employeeId", "employee", "type", "status", "start", "end", "amount",
                   "unit", "created"]
WHOSOUT_COLUMNS = ["employeeId", "employee", "department", "type", "start", "end"]
BALANCE_COLUMNS = ["timeOffType", "name", "policyType", "units", "balance", "usedYearToDate", "end"]
TIMESHEET_COLUMNS = ["id", "employeeId", "employee", "date", "start_local", "end_local", "hours",
                     "timezone", "approved"]  # `note` is free text (sick days etc.): --all-columns/--json only
CHANGED_COLUMNS = ["id", "action", "lastChanged"]


class BambooError(Exception):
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
    def __init__(self, subdomain: str, api_key: str, timeout: int = 120) -> None:
        # Accept "infowest" or a full "infowest.bamboohr.com" (with or without https://): the
        # latter would otherwise become ...bamboohr.com.bamboohr.com and fail as a TLS error.
        host = subdomain.strip().rstrip("/").split("://", 1)[-1]
        if not host.endswith(".bamboohr.com"):
            host += ".bamboohr.com"
        self.base_url = f"https://{host}"
        self._auth = "Basic " + base64.b64encode(f"{api_key}:x".encode()).decode()
        self.timeout = timeout
        self._directory: list[dict[str, Any]] | None = None
        self._roster: list[dict[str, Any]] | None = None
        self._types: dict[str, str] | None = None

    def request(self, path: str, query: dict[str, Any] | None = None,
                body: Any = None) -> Any:
        """Call one API path. `path` is relative to /api/v1 unless it starts with /api/.

        Bodies are only used for the dataset and custom-report query endpoints,
        which are POSTs by design but read data.
        """
        if not path.startswith("/api/"):
            path = "/api/v1" + path
        url = self.base_url + urllib.parse.quote(path, safe="/")
        if query:
            url += "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v is not None},
                                                doseq=True)
        headers = {"Authorization": self._auth, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"  # exact value; a charset suffix breaks it
        for attempt in range(4):
            req = urllib.request.Request(url, data=data, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                    return json.loads(raw) if raw.strip() else None
            except urllib.error.HTTPError as exc:
                # Rate limiting: 429 since BambooHR's announced 2026-09-16 switch, 503 before it (and still
                # for "temporarily unavailable"). Honor Retry-After either way.
                if exc.code in (429, 503) and attempt < 3:
                    wait = exc.headers.get("Retry-After")
                    delay = int(wait) if wait and wait.isdigit() else 2 ** (attempt + 1)
                    print(f"HTTP {exc.code} (throttled), retrying in {delay}s...", file=sys.stderr)
                    time.sleep(delay)
                    continue
                self._raise(exc, path)
        raise BambooError(f"gave up on {path} after repeated throttling")

    @staticmethod
    def _raise(exc: urllib.error.HTTPError, path: str) -> None:
        msg = exc.headers.get("X-BambooHR-Error-Message") or ""
        if not msg:
            msg = exc.read()[:300].decode("utf-8", "replace").strip()
        if exc.code == 401:
            raise BambooError(f"401 unauthorized: check {ENV_KEY} (key missing, disabled, or wrong subdomain)") from None
        if exc.code == 403:
            raise BambooError(
                f"403 forbidden on {path}: {msg or 'the key owner lacks this permission'}. "
                "BambooHR keys inherit the creating user's access; see references/infowest-instance.md "
                "for what a typical InfoWest key can reach.") from None
        if exc.code == 404:
            raise BambooError(f"404 not found: {path} ({msg})") from None
        raise BambooError(f"HTTP {exc.code} on {path}: {msg}") from None

    # --- lookups -------------------------------------------------------------

    def directory(self) -> list[dict[str, Any]]:
        if self._directory is None:
            self._directory = list(self.request("/employees/directory")["employees"])
        return self._directory or []

    def roster(self) -> list[dict[str, Any]]:
        """Every employee (active and inactive) via the cursor-paginated list endpoint."""
        if self._roster is None:
            rows: list[dict[str, Any]] = []
            query: dict[str, Any] = {"page[limit]": 2500}
            while True:
                page = self.request("/employees", query)
                rows.extend(page["data"])
                cursor = (page.get("meta", {}).get("page") or {}).get("nextCursor")
                if not cursor:
                    break
                query["page[after]"] = cursor
            self._roster = rows
        return self._roster

    def timeoff_types(self) -> dict[str, str]:
        if self._types is None:
            self._types = {t["id"]: t["name"] for t in self.request("/meta/time_off/types")["timeOffTypes"]}
        return self._types

    def resolve_employee(self, who: str) -> dict[str, Any]:
        """Resolve an id, work email, or name substring to a directory-style record.

        Exact id / email first, then substring on display or preferred+last name
        (directory, then the full roster for inactive people). Ambiguous names
        list the candidates instead of guessing.
        """
        who = who.strip()
        if who.isdigit():
            for e in self.directory():
                if str(e["id"]) == who:
                    return e
            return {"id": who, "displayName": f"#{who}"}
        needle = who.lower()
        if "@" in needle:
            hits = [e for e in self.directory() if (e.get("workEmail") or "").lower() == needle]
        else:
            hits = [e for e in self.directory() if needle in _names(e)]
        if not hits:
            hits = [{"id": r["employeeId"], "displayName": f"{r.get('preferredName') or r.get('firstName')} {r.get('lastName')}",
                     "jobTitle": r.get("jobTitleName"), "status": r.get("status")}
                    for r in self.roster() if needle in _names(r)]
        if len(hits) == 1:
            return hits[0]
        if not hits:
            raise BambooError(f"no employee matches {who!r} (searched active directory and full roster)")
        names = ", ".join(f"{h['displayName']} (#{h['id']})" for h in hits[:15])
        raise BambooError(f"{len(hits)} employees match {who!r}: {names}. Use an id or a longer name.")

    def name_map(self) -> dict[str, dict[str, Any]]:
        return {str(e["id"]): e for e in self.directory()}


def _names(e: dict[str, Any]) -> str:
    parts = [e.get("displayName"), e.get("firstName"), e.get("preferredName"), e.get("lastName"),
             f"{e.get('firstName') or ''} {e.get('lastName') or ''}",
             f"{e.get('preferredName') or ''} {e.get('lastName') or ''}"]
    return " | ".join(p for p in parts if p).lower()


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


# --- helpers -----------------------------------------------------------------

def _iso(d: str | None, default: date) -> str:
    if not d:
        return default.isoformat()
    return date.fromisoformat(d).isoformat()  # validates YYYY-MM-DD


_utc_warned = False


def _local(ts: str | None, tz: str | None) -> str:
    """Render a UTC ISO timestamp in the entry's own timezone, or suffixed " UTC" when it can't be."""
    global _utc_warned
    if not ts:
        return ""
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if tz:
        try:
            from zoneinfo import ZoneInfo
            return dt.astimezone(ZoneInfo(tz)).strftime("%Y-%m-%d %H:%M")
        except (KeyError, ValueError):  # ZoneInfoNotFoundError is a KeyError: no tzdata (Windows) or unknown zone
            pass
    if not _utc_warned:
        print("warning: some times could not be converted to the entry's timezone (no timezone, or no tzdata: "
              "pip install tzdata); those are shown in UTC and end in ' UTC'", file=sys.stderr)
        _utc_warned = True
    return dt.strftime("%Y-%m-%d %H:%M UTC")


def _attach_names(c: Client, rows: list[dict[str, Any]], key: str = "employeeId") -> None:
    names = c.name_map()
    for r in rows:
        e = names.get(str(r.get(key)))
        r["employee"] = e["displayName"] if e else f"#{r.get(key)}"
        r["department"] = e.get("department") if e else None


# --- commands ----------------------------------------------------------------

def cmd_directory(c: Client, a: argparse.Namespace) -> None:
    if a.include_inactive:
        rows = c.request("/employees/directory", {"onlyCurrent": "false"})["employees"]
    else:
        rows = c.directory()
    for attr in ("department", "division", "location"):
        val = getattr(a, attr)
        if val:
            rows = [r for r in rows if (r.get(attr) or "").lower() == val.lower()]
    if a.supervisor:
        rows = [r for r in rows if a.supervisor.lower() in (r.get("supervisor") or "").lower()]
    if a.search:
        n = a.search.lower()
        rows = [r for r in rows if n in _names(r) or n in (r.get("jobTitle") or "").lower()
                or n in (r.get("workEmail") or "").lower()]
    emit(rows, a, DIRECTORY_COLUMNS)


def cmd_employee(c: Client, a: argparse.Namespace) -> None:
    e = c.resolve_employee(a.who)
    if a.table:
        rows = c.request(f"/employees/{e['id']}/tables/{a.table}")
        emit(rows, a)
        return
    fields = a.fields.split(",") if a.fields else EMPLOYEE_DEFAULT_FIELDS
    rec = c.request(f"/employees/{e['id']}", {"fields": ",".join(fields),
                                               "onlyCurrent": "false" if a.include_future else None})
    missing = [f for f in fields if f not in rec]
    if missing:
        # BambooHR returns 200 and drops fields the key can't read or that don't exist.
        print(f"not returned (no permission, empty, or unknown field): {', '.join(missing)}", file=sys.stderr)
    emit(rec, a)


def cmd_roster(c: Client, a: argparse.Namespace) -> None:
    query: dict[str, Any] = {"page[limit]": 2500}
    if a.fields:
        query["fields"] = a.fields
    if a.status:
        query["filter[status]"] = a.status
    rows: list[dict[str, Any]] = []
    while True:
        page = c.request("/employees", query)
        rows.extend(page["data"])
        cursor = (page.get("meta", {}).get("page") or {}).get("nextCursor")
        if not cursor:
            break
        query["page[after]"] = cursor
    extra = a.fields.split(",") if a.fields else []
    if rows and extra:
        # Unlike restricted fields, ones this endpoint doesn't support (department, supervisorEmail,
        # employmentHistoryStatus, ...) are dropped without a _restrictedFields entry. Supported
        # fields keep their key even when null (checked 2026-10-20), so absence means unsupported.
        seen = {k for r in rows for k in r} | {f for r in rows for f in r.get("_restrictedFields") or []}
        dropped = [f for f in extra if f not in seen]
        if dropped:
            print(f"not returned by /employees (unsupported here; try `dataset employee`): {', '.join(dropped)}",
                  file=sys.stderr)
    if a.search:
        n = a.search.lower()
        rows = [r for r in rows if n in _names(r)]
    emit(rows, a, ROSTER_COLUMNS + [f for f in extra if f not in ROSTER_COLUMNS])


def cmd_fields(c: Client, a: argparse.Namespace) -> None:
    rows = c.request("/meta/fields")
    if a.type:
        rows = [r for r in rows if r.get("type") == a.type]
    if a.search:
        n = a.search.lower()
        rows = [r for r in rows if n in (r.get("name") or "").lower() or n in (r.get("alias") or "").lower()]
    if a.aliased:
        rows = [r for r in rows if r.get("alias")]
    emit(rows, a, FIELD_COLUMNS)


def cmd_tables(c: Client, a: argparse.Namespace) -> None:
    rows = [{"alias": t["alias"], "fields": ", ".join(f.get("alias") or str(f["id"]) for f in t["fields"])}
            for t in c.request("/meta/tables")]
    emit(rows, a, ["alias", "fields"])


def cmd_timeoff_types(c: Client, a: argparse.Namespace) -> None:
    d = c.request("/meta/time_off/types")
    emit(d["timeOffTypes"], a, ["id", "name", "units", "icon"])


def cmd_whos_out(c: Client, a: argparse.Namespace) -> None:
    today = date.today()
    start = _iso(a.start, today)
    end = _iso(a.end, date.fromisoformat(start) + timedelta(days=14))
    rows: list[dict[str, Any]] = []
    query: dict[str, Any] = {"start": start, "end": end, "pageSize": 100, "page": 1}
    if a.direct_reports:
        query["directReportsOnly"] = "true"
    while True:
        page = c.request("/whos-out", query)  # the legacy /time_off/whos_out is disabled at InfoWest
        rows.extend(page["data"])
        if query["page"] >= (page.get("meta", {}).get("totalPages") or 1):
            break
        query["page"] += 1
    types = c.timeoff_types()
    _attach_names(c, rows)
    for r in rows:
        r["type"] = types.get(str(r.get("timeOffTypeId")), r.get("timeOffTypeId"))
    if a.department:
        rows = [r for r in rows if (r.get("department") or "").lower() == a.department.lower()]
    if a.employee:
        eid = str(c.resolve_employee(a.employee)["id"])
        rows = [r for r in rows if str(r.get("employeeId")) == eid]
    rows.sort(key=lambda r: (r.get("start") or "", r.get("employee") or ""))
    emit(rows, a, WHOSOUT_COLUMNS)


def cmd_timeoff(c: Client, a: argparse.Namespace) -> None:
    today = date.today()
    start = _iso(a.start, today - timedelta(days=30))
    end = _iso(a.end, today + timedelta(days=60))
    query: dict[str, Any] = {"start": start, "end": end}
    if a.status:
        query["status"] = a.status
    if a.type:
        query["type"] = a.type
    if a.employee:
        query["employeeId"] = c.resolve_employee(a.employee)["id"]
    rows = c.request("/time_off/requests", query)
    _attach_names(c, rows)
    for r in rows:
        r["type"] = (r.get("type") or {}).get("name")
        r["status"] = (r.get("status") or {}).get("status")
        amt = r.get("amount") or {}
        r["amount"], r["unit"] = amt.get("amount"), amt.get("unit")
    if a.department:
        rows = [r for r in rows if (r.get("department") or "").lower() == a.department.lower()]
    rows.sort(key=lambda r: (r.get("start") or "", r.get("employee") or ""))
    emit(rows, a, TIMEOFF_COLUMNS + (["department"] if not a.department else []))


def cmd_balance(c: Client, a: argparse.Namespace) -> None:
    e = c.resolve_employee(a.who)
    rows = c.request(f"/employees/{e['id']}/time_off/calculator", {"end": a.as_of})
    print(f"{e['displayName']} (#{e['id']}) balances as of {a.as_of or 'today'}", file=sys.stderr)
    emit(rows, a, BALANCE_COLUMNS)


def _timesheet_rows(c: Client, start: str, end: str, employees: list[str] | None) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"start": start, "end": end}
    if employees:
        query["employeeIds"] = ",".join(str(c.resolve_employee(w)["id"]) for w in employees)
    rows = c.request("/time_tracking/timesheet_entries", query)
    _attach_names(c, rows)
    for r in rows:
        r["start_local"] = _local(r.get("start"), r.get("timezone"))
        r["end_local"] = _local(r.get("end"), r.get("timezone"))
    return rows


def cmd_timesheets(c: Client, a: argparse.Namespace) -> None:
    today = date.today()
    start = _iso(a.start, today - timedelta(days=6))
    end = _iso(a.end, today)
    rows = _timesheet_rows(c, start, end, a.employee)
    if a.department:
        rows = [r for r in rows if (r.get("department") or "").lower() == a.department.lower()]
    if a.open:
        rows = [r for r in rows if not r.get("end")]
    if a.unapproved:
        rows = [r for r in rows if not r.get("approved")]
    if a.summary or a.by_day:
        agg: dict[tuple, dict[str, Any]] = {}
        for r in rows:
            key = (r["employeeId"], r["date"]) if a.by_day else (r["employeeId"],)
            s = agg.setdefault(key, {"employeeId": r["employeeId"], "employee": r["employee"],
                                     "department": r.get("department"), "date": r["date"] if a.by_day else None,
                                     "entries": 0, "hours": 0.0, "open": 0, "unapproved": 0})
            s["entries"] += 1
            s["hours"] += float(r.get("hours") or 0)
            s["open"] += 0 if r.get("end") else 1
            s["unapproved"] += 0 if r.get("approved") else 1
        out = sorted(agg.values(), key=lambda s: (s["employee"], s["date"] or ""))
        for s in out:
            s["hours"] = round(s["hours"], 2)
        cols = ["employeeId", "employee", "department"] + (["date"] if a.by_day else []) + ["entries", "hours", "open", "unapproved"]
        emit(out, a, cols)
        return
    rows.sort(key=lambda r: (r.get("employee") or "", r.get("start") or ""))
    emit(rows, a, TIMESHEET_COLUMNS)


def cmd_clocked_in(c: Client, a: argparse.Namespace) -> None:
    today = date.today()
    rows = [r for r in _timesheet_rows(c, (today - timedelta(days=1)).isoformat(), today.isoformat(), None)
            if not r.get("end")]
    if a.department:
        rows = [r for r in rows if (r.get("department") or "").lower() == a.department.lower()]
    rows.sort(key=lambda r: r.get("start") or "")
    emit(rows, a, ["employeeId", "employee", "department", "date", "start_local", "timezone"])


def cmd_changed(c: Client, a: argparse.Namespace) -> None:
    d = c.request("/employees/changed", {"since": a.since, "type": a.type})
    rows = list(d["employees"].values())
    _attach_names(c, rows, key="id")
    print(f"latest change: {d.get('latest')}", file=sys.stderr)
    emit(rows, a, CHANGED_COLUMNS + ["employee"])


def cmd_datasets(c: Client, a: argparse.Namespace) -> None:
    emit(c.request("/api/v1_2/datasets")["datasets"], a, ["name", "label"])


def cmd_dataset_fields(c: Client, a: argparse.Namespace) -> None:
    rows = c.request(f"/api/v1_2/datasets/{a.name}/fields", {"page_size": 1000})["fields"]
    if a.search:
        n = a.search.lower()
        rows = [r for r in rows if n in r["name"].lower() or n in (r.get("label") or "").lower()
                or n in (r.get("parentName") or "").lower()]
    emit(rows, a, ["name", "label", "parentName", "entityName"])


def cmd_dataset_options(c: Client, a: argparse.Namespace) -> None:
    d = c.request(f"/api/v1_2/datasets/{a.name}/field-options", body={"fields": a.field})
    rows = [{"field": f, "id": o.get("id"), "value": o.get("value")} for f, opts in d.items() for o in opts]
    emit(rows, a, ["field", "id", "value"])


def cmd_dataset(c: Client, a: argparse.Namespace) -> None:
    body: dict[str, Any] = {"fields": a.fields.split(","), "pageSize": 1000, "page": 1}
    if a.filter:
        body["filter"] = a.filter
    if a.order_by:
        body["orderBy"] = a.order_by
    rows: list[dict[str, Any]] = []
    while True:
        page = c.request(f"/api/v2/datasets/{a.name}/data", body=body)
        for r in page["data"]:
            row = dict(r["fields"])
            # The spec names unreadable fields in a per-row _restrictedFields (live behaviour unverified).
            if "_restrictedFields" in r:
                row["_restrictedFields"] = r["_restrictedFields"]
            rows.append(row)
        total = (page.get("meta") or {}).get("totalPages") or 1
        if body["page"] >= total:
            break
        if body["page"] >= a.max_pages:
            print(f"warning: stopped at {len(rows)} rows (page {body['page']} of {total}); more exist "
                  "(raise --max-pages)", file=sys.stderr)
            break
        body["page"] += 1
    restricted = ["_restrictedFields"] if any("_restrictedFields" in r for r in rows) else []
    emit(rows, a, body["fields"] + restricted)


def cmd_reports(c: Client, a: argparse.Namespace) -> None:
    emit(c.request("/custom-reports", {"page_size": 100})["reports"], a, ["id", "name"])


def cmd_report(c: Client, a: argparse.Namespace) -> None:
    rows: list[dict[str, Any]] = []
    page = 1
    while True:
        d = c.request(f"/custom-reports/{a.id}", {"page": page, "page_size": 1000})
        rows.extend(d.get("data") or [])
        pg = d.get("pagination") or {}
        if not pg.get("next_page"):
            break
        page = pg["next_page"]
    emit(rows, a, [f["name"] for f in d.get("fields", [])] or None)


def cmd_company(c: Client, a: argparse.Namespace) -> None:
    emit({"meta": c.request("/meta/company"), "info": c.request("/company_information")}, a)


def cmd_get(c: Client, a: argparse.Namespace) -> None:
    # An inline "?a=b" would be percent-encoded into the path (404 Route Not Found); merge it into -q.
    path, _, inline = a.path.partition("?")
    query = urllib.parse.parse_qs(inline, keep_blank_values=True)  # lists: repeated keys survive (doseq)
    for k, v in a.query:
        query.setdefault(k, []).append(v)
    emit(c.request(path, query or None), a)


def _kv(s: str) -> tuple[str, str]:
    k, sep, v = s.partition("=")
    if not sep or not k:
        raise argparse.ArgumentTypeError(f"expected KEY=VALUE, got {s!r}")
    return k, v


# --- CLI -----------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--json", action="store_true", help="raw JSON instead of a table")
    p.add_argument("--csv", action="store_true", help="CSV instead of a table")
    p.add_argument("--all-columns", action="store_true", help="show every field, not the curated set")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("directory", help="published employee directory (active employees)")
    s.add_argument("--search", help="substring over name, title, email")
    s.add_argument("--department")
    s.add_argument("--division")
    s.add_argument("--location")
    s.add_argument("--supervisor", help="substring of the supervisor's display name")
    s.add_argument("--include-inactive", action="store_true")
    s.set_defaults(func=cmd_directory)

    s = sub.add_parser("employee", help="one employee record (id, email, or name substring)")
    s.add_argument("who")
    s.add_argument("--fields", help="comma-separated field aliases/ids (default: identity + job + dates)")
    s.add_argument("--table", help="return this table instead (jobInfo, employmentStatus, compensation, ...)")
    s.add_argument("--include-future", action="store_true", help="onlyCurrent=false: include future-dated values")
    s.set_defaults(func=cmd_employee)

    s = sub.add_parser("roster", help="every employee incl. inactive, with _restrictedFields markers")
    s.add_argument("--fields", help="extra fields, comma-separated (e.g. hireDate,department,workEmail)")
    s.add_argument("--status", choices=["active", "inactive"])
    s.add_argument("--search", help="name substring")
    s.set_defaults(func=cmd_roster)

    s = sub.add_parser("fields", help="field metadata (578 fields incl. custom)")
    s.add_argument("--search")
    s.add_argument("--type", help="e.g. date, text, list, currency")
    s.add_argument("--aliased", action="store_true", help="only fields with a string alias")
    s.set_defaults(func=cmd_fields)
    sub.add_parser("tables", help="tabular fields (jobInfo, compensation, custom tables)").set_defaults(func=cmd_tables)
    sub.add_parser("timeoff-types", help="time off types (id -> name)").set_defaults(func=cmd_timeoff_types)

    s = sub.add_parser("whos-out", help="approved time off in a date range (default: next 14 days)")
    s.add_argument("--start", help="YYYY-MM-DD")
    s.add_argument("--end", help="YYYY-MM-DD (range max 366 days)")
    s.add_argument("--department")
    s.add_argument("--employee")
    s.add_argument("--direct-reports", action="store_true", help="only the key owner's direct reports")
    s.set_defaults(func=cmd_whos_out)

    s = sub.add_parser("timeoff", help="time off requests (default: -30d .. +60d, all statuses)")
    s.add_argument("--start", help="YYYY-MM-DD")
    s.add_argument("--end", help="YYYY-MM-DD")
    s.add_argument("--status", help="comma list: approved,denied,superceded,requested,canceled")
    s.add_argument("--type", help="time off type id (see timeoff-types)")
    s.add_argument("--employee")
    s.add_argument("--department")
    s.set_defaults(func=cmd_timeoff)

    s = sub.add_parser("balance", help="time off balances for one employee")
    s.add_argument("who")
    s.add_argument("--as-of", help="YYYY-MM-DD (default today; future dates project accruals)")
    s.set_defaults(func=cmd_balance)

    s = sub.add_parser("timesheets", help="clock entries (default: last 7 days)")
    s.add_argument("--start", help="YYYY-MM-DD (must be within the last 365 days)")
    s.add_argument("--end", help="YYYY-MM-DD")
    s.add_argument("--employee", action="append", help="repeatable")
    s.add_argument("--department")
    s.add_argument("--open", action="store_true", help="only entries with no clock-out")
    s.add_argument("--unapproved", action="store_true")
    s.add_argument("--summary", action="store_true", help="hours per employee")
    s.add_argument("--by-day", action="store_true", help="hours per employee per day")
    s.set_defaults(func=cmd_timesheets)

    s = sub.add_parser("clocked-in", help="who is on the clock right now (open entries since yesterday)")
    s.add_argument("--department")
    s.set_defaults(func=cmd_clocked_in)

    s = sub.add_parser("changed", help="employee ids changed since a timestamp")
    s.add_argument("--since", required=True, help="ISO 8601, e.g. 2026-09-01T00:00:00Z")
    s.add_argument("--type", choices=["inserted", "updated", "deleted"])
    s.set_defaults(func=cmd_changed)

    sub.add_parser("datasets", help="list reporting datasets").set_defaults(func=cmd_datasets)
    s = sub.add_parser("dataset-fields", help="fields in a dataset (names differ from employee fields)")
    s.add_argument("name")
    s.add_argument("--search")
    s.set_defaults(func=cmd_dataset_fields)
    s = sub.add_parser("dataset-options", help="valid values for options-type dataset fields")
    s.add_argument("name")
    s.add_argument("field", nargs="+")
    s.set_defaults(func=cmd_dataset_options)
    s = sub.add_parser("dataset", help="query a dataset (v2)")
    s.add_argument("name")
    s.add_argument("--fields", required=True, help="comma-separated dataset field names")
    s.add_argument("--filter", help="OData-style, e.g. \"status eq 'Active'\"")
    s.add_argument("--order-by", help="e.g. 'lastName asc'")
    s.add_argument("--max-pages", type=int, default=50)
    s.set_defaults(func=cmd_dataset)

    sub.add_parser("reports", help="saved custom reports the key can see").set_defaults(func=cmd_reports)
    s = sub.add_parser("report", help="run a saved report by id")
    s.add_argument("id")
    s.set_defaults(func=cmd_report)

    sub.add_parser("company", help="tenant name/domain and company info").set_defaults(func=cmd_company)

    s = sub.add_parser("get", help="raw GET of any path (relative to /api/v1, or full /api/... path)")
    s.add_argument("path")
    s.add_argument("-q", "--query", action="append", default=[], type=_kv, metavar="KEY=VALUE",
                   help="repeatable; repeated keys are all sent")
    s.set_defaults(func=cmd_get)
    return p


OUTPUT_FLAGS = ("--json", "--csv", "--all-columns")


def main(argv: list[str] | None = None) -> int:
    # The output flags are global; accept them after the subcommand too by hoisting them.
    argv = list(sys.argv[1:] if argv is None else argv)
    argv = [x for x in argv if x in OUTPUT_FLAGS] + [x for x in argv if x not in OUTPUT_FLAGS]
    a = build_parser().parse_args(argv)
    _load_infowest_env()
    sub, key = os.environ.get(ENV_SUBDOMAIN), os.environ.get(ENV_KEY)
    if not sub or not key:
        print(f"set {ENV_SUBDOMAIN} and {ENV_KEY} (env or ~/.config/infowest/.env)", file=sys.stderr)
        return 2
    client = Client(sub, key)
    try:
        a.func(client, a)
    except BambooError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"error: could not reach {client.base_url}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
