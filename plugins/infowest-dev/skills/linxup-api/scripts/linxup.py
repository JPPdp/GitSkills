#!/usr/bin/env python3
"""Read-only CLI for the Linxup fleet-tracking API (Fiber Fast Homes).

Reads only: vehicles (trackers) and where they are now, drivers, groups, trips,
stops, daily drive/idle activity, alerts, the safety report card, customer
visits, geofence activity, GPS breadcrumbs, and a Sonar job check that matches
scheduled jobs to the stops the tech's truck actually made. No job, geofence,
customer, user, tracker or push-config changes.

Auth is a Linxup API token sent as `Authorization: Bearer <token>`, read from
FFH_LINXUP_API_TOKEN (may live in ~/.config/infowest/.env, the shared InfoWest
env file). The token is never printed.

Linxup timestamps are true UTC epoch milliseconds. History endpoints accept at
most 48 hours per call, so longer ranges are fetched in 48-hour chunks and
de-duplicated. Each vehicle's local time comes from its Linxup group (see
GROUP_TZ); --tz forces one zone for every row.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

ENV_TOKEN = "FFH_LINXUP_API_TOKEN"
ENV_URL = "FFH_LINXUP_API_URL"
DEFAULT_URL = "https://app02.linxup.com"   # the company's apiHost (GET /company)
API_PATH = "/ibis/rest/api/v2"
WINDOW_MS = 48 * 3600 * 1000               # history endpoints' per-call cap
SAFETY_MAX_DAYS = 93
DEFAULT_TZ = "America/New_York"            # most of the FFH fleet (Florida)
# Linxup group name (lowercased substring) -> IANA zone. Anything else is Eastern.
GROUP_TZ = [
    ("austin", "America/Chicago"), ("dallas", "America/Chicago"), ("texas", "America/Chicago"),
    ("colorado", "America/Denver"), ("arizona", "America/Phoenix"),
    ("california", "America/Los_Angeles"),
]
FIXED_OFFSETS = {"America/New_York": -5, "America/Chicago": -6, "America/Denver": -7,
                 "America/Phoenix": -7, "America/Los_Angeles": -8}
ROAD_FACTOR = 1.3      # straight-line -> road miles, rule of thumb (see SKILL.md)
AVG_MPH = 30.0
SECRET_KEYS = {"bearertoken", "token", "password", "apitoken"}

# POST endpoints that only read (Linxup uses POST for date-range queries), exactly as
# references/api-guide.md lists them; fullmatch against the normalized path that is sent.
READ_POSTS = re.compile(r"/(locations(/all|/uuid/[^/#?]+|/[^/#?]+)?"
                        r"|(stops|trips|advancedTrips|alerts|usagehours)(/(IMEI|UUID|SERIAL_NUMBER)/[^/#?]+)?"
                        r"|job/get/[^/#?]+|customers/visits|geofences/activity|safety-report-card)")

VEHICLE_COLUMNS = ["vehicle", "group", "status", "last_fix", "age", "speed", "latitude", "longitude",
                   "make", "model", "year", "imei"]
DRIVER_COLUMNS = ["userName", "email", "userType", "group", "vehicle", "userId"]
TRIP_COLUMNS = ["vehicle", "start", "end", "minutes", "miles", "from", "to", "authorized"]
TRIP_SUMMARY = ["vehicle", "trips", "miles", "trip_min", "unauthorized_miles"]  # trip_min includes idling
STOP_COLUMNS = ["vehicle", "type", "start", "end", "minutes", "address", "geofence"]
DAY_COLUMNS = ["vehicle", "date", "first_move", "last_move", "span_h", "drive_min", "idle_min",
               "parked_min", "miles", "drives", "idle_pct"]
ALERT_COLUMNS = ["vehicle", "time", "code", "description", "fence"]
NEAR_COLUMNS = ["vehicle", "group", "status", "age", "straight_mi", "est_road_mi", "est_min",
                "latitude", "longitude"]
SAFETY_COLUMNS = ["name", "score", "grade", "milesDriven", "formattedDriveTime", "formattedIdleTime",
                  "speedingEventCount", "majorSpeedingEventCount", "highSpeedEventCount",
                  "harshAccelerationEventCount", "harshBrakingEventCount", "phoneUseEventCount",
                  "topSpeed", "unauthorizedMilesDriven"]
VISIT_COLUMNS = ["trackerName", "customerName", "address", "start", "end", "minutes", "customerGroupName"]
JOB_COLUMNS = ["job_id", "job_type", "tech", "vehicle", "scheduled", "arrived", "left", "on_site_min",
               "late_min", "checked_in", "result"]


class LinxupError(Exception):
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


# --- client ------------------------------------------------------------------

class Client:
    def __init__(self, base_url: str, token: str, timeout: int = 120) -> None:
        self.base = base_url.rstrip("/") + API_PATH
        self._token = re.sub(r"(?i)^bearer\s+", "", token.strip())
        self.timeout = timeout

    def call(self, method: str, path: str, body: Any = None,
             query: dict[str, Any] | list[tuple[str, str]] | None = None) -> Any:
        # READ_POSTS is the only write guard on an admin token, so the path it checks must be
        # the path sent: refuse a '#' fragment (urllib drops it), control characters, '..'
        # and percent-encoded '.' or '/', then collapse // and /./.
        if "#" in path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
            raise LinxupError(f"refusing path with '#' or a control character: {path!r}")
        if re.search(r"%2[ef]", path, re.I):
            raise LinxupError(f"refusing path with a percent-encoded '.' or '/': {path}")
        if method == "POST" and "?" in path:
            raise LinxupError(f"POST {path} is not a read endpoint; this CLI is read-only")
        # An inline ?query joins the query argument (repeated keys kept), so the path is one '?'.
        path, _, inline = path.partition("?")
        if ".." in path.split("/"):
            raise LinxupError(f"refusing path with '..': {path}")
        pairs = urllib.parse.parse_qsl(inline, keep_blank_values=True)
        pairs += list(query.items()) if isinstance(query, dict) else list(query or [])
        path = "/" + "/".join(seg for seg in path.split("/") if seg not in ("", "."))
        if method == "POST" and not READ_POSTS.fullmatch(path):
            raise LinxupError(f"POST {path} is not a read endpoint; this CLI is read-only")
        if method not in ("GET", "POST"):
            raise LinxupError("this CLI is read-only (GET and read-only POSTs)")
        url = self.base + path + ("?" + urllib.parse.urlencode(pairs, doseq=True) if pairs else "")
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        for attempt in range(4):
            req = urllib.request.Request(url, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                break
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 502, 503, 504) and attempt < 3:
                    wait = exc.headers.get("Retry-After")
                    delay = int(wait) if wait and wait.isdigit() else 2 ** (attempt + 1)
                    print(f"HTTP {exc.code}, retrying in {delay}s...", file=sys.stderr)
                    time.sleep(delay)
                    continue
                snippet = exc.read()[:400].decode("utf-8", "replace").strip()
                if exc.code in (401, 403):
                    raise LinxupError(f"HTTP {exc.code} on {path}: check {ENV_TOKEN} (missing, "
                                      f"revoked, or not allowed this data). Body: {snippet}") from None
                raise LinxupError(f"HTTP {exc.code} on {method} {path}: {snippet}") from None
            except (urllib.error.URLError, TimeoutError) as exc:
                raise LinxupError(f"cannot reach {self.base}: {getattr(exc, 'reason', exc)}") from None
        else:
            raise LinxupError(f"gave up on {path} after repeated throttling")
        parsed = json.loads(raw or b"null")
        # Many endpoints wrap results as {responseType, data}; errors arrive as HTTP 200
        # with responseType "Error" and data.message (e.g. "supported date range is within 48 hours").
        if isinstance(parsed, dict) and "responseType" in parsed:
            if str(parsed["responseType"]).lower() == "error":
                msg = (parsed.get("data") or {}).get("message") if isinstance(parsed.get("data"), dict) else parsed.get("data")
                raise LinxupError(f"Linxup error on {method} {path}: {msg}")
            return parsed.get("data")
        return parsed

    def history(self, path: str, key: str, start_ms: int, end_ms: int) -> list[dict[str, Any]]:
        """Rows from a {fromDate,toDate} POST endpoint over any range, in 48-hour chunks."""
        rows: list[dict[str, Any]] = []
        t = start_ms
        while t < end_ms:
            u = min(t + WINDOW_MS, end_ms)
            data = self.call("POST", path, {"fromDate": t, "toDate": u})
            rows.extend((data or {}).get(key) or [])
            t = u
        return rows

    def window_get(self, path: str, start_ms: int, end_ms: int) -> list[dict[str, Any]]:
        """Rows from a GET ?start=&end= endpoint capped at 48 hours, in chunks."""
        rows: list[dict[str, Any]] = []
        t = start_ms
        while t < end_ms:
            u = min(t + WINDOW_MS, end_ms)
            rows.extend(self.call("GET", path, query={"start": t, "end": u}) or [])
            t = u
        return rows


def _dedupe(rows: list[dict[str, Any]], *keys: str) -> list[dict[str, Any]]:
    seen: set[tuple[Any, ...]] = set()
    out = []
    for r in rows:
        k = tuple(r.get(x) for x in keys)
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


# --- time --------------------------------------------------------------------

_TZ_CACHE: dict[str, Any] = {}
_TZ_WARNED: set[str] = set()


def _zone(name: str) -> Any:
    if name not in _TZ_CACHE:
        try:
            from zoneinfo import ZoneInfo
            _TZ_CACHE[name] = ZoneInfo(name)
        except Exception:  # no tz database (Windows without the tzdata package)
            hours = FIXED_OFFSETS.get(name, -5)
            if name not in _TZ_WARNED:
                print(f"no tz database for {name}; using fixed UTC{hours:+d} (standard time)",
                      file=sys.stderr)
                _TZ_WARNED.add(name)
            _TZ_CACHE[name] = timezone(timedelta(hours=hours))
    return _TZ_CACHE[name]


def _to_local(ms: Any, tz: str) -> datetime | None:
    if ms in (None, "", 0):
        return None
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).astimezone(_zone(tz))


def _fmt(dt: datetime | None) -> str:
    return dt.strftime("%Y-%m-%d %H:%M") if dt else ""


def _midnight_ms(d: date, tz: str) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=_zone(tz)).timestamp() * 1000)


def _age(ms: Any) -> str:
    if not ms:
        return ""
    mins = (time.time() * 1000 - int(ms)) / 60000
    if mins < 60:
        return f"{int(mins)}m"
    if mins < 48 * 60:
        return f"{mins / 60:.0f}h"
    return f"{mins / 1440:.0f}d"


class Range:
    """A date range in local days (clamped per vehicle zone) or the last N hours."""

    def __init__(self, a: argparse.Namespace) -> None:
        self.forced_tz = a.tz
        tz = a.tz or DEFAULT_TZ
        now = int(time.time() * 1000)
        if getattr(a, "hours", None):
            if a.start or a.end:
                raise LinxupError("use --hours or --start/--end, not both")
            self.start_d = self.end_d = None
            self.from_ms, self.to_ms = now - int(a.hours * 3600 * 1000), now
            return
        today = datetime.now(_zone(tz)).date()
        self.start_d = date.fromisoformat(a.start) if a.start else today
        self.end_d = date.fromisoformat(a.end) if a.end else (self.start_d if a.start else today)
        if self.start_d > self.end_d:
            raise LinxupError(f"--start {self.start_d} is after --end {self.end_d}")
        if a.tz:
            self.from_ms = _midnight_ms(self.start_d, a.tz)
            self.to_ms = _midnight_ms(self.end_d + timedelta(days=1), a.tz)
        else:  # widest span across the fleet's zones; rows are clamped per vehicle afterwards
            self.from_ms = _midnight_ms(self.start_d, "America/New_York")
            self.to_ms = _midnight_ms(self.end_d + timedelta(days=1), "America/Los_Angeles")
        self.to_ms = min(self.to_ms, now)

    def keep(self, ms: Any, tz: str) -> bool:
        if self.start_d is None:
            return True
        dt = _to_local(ms, tz)
        return bool(dt) and self.start_d <= dt.date() <= self.end_d


# --- fleet (trackers, groups, users) ----------------------------------------

class Fleet:
    def __init__(self, c: Client, forced_tz: str | None = None) -> None:
        self.c = c
        self.forced_tz = forced_tz
        self.groups = {g["groupId"]: g for g in c.call("GET", "/groups") or []}
        self.trackers = c.call("GET", "/tracker") or []
        self.by_key: dict[str, dict[str, Any]] = {}
        for t in self.trackers:
            t["_name"] = vehicle_name(t)
            t["_group"] = (self.groups.get(t.get("groupId")) or {}).get("groupName", "")
            for k in ("imei", "deviceUUID"):
                if t.get(k):
                    self.by_key[str(t[k])] = t

    def tz(self, t: dict[str, Any] | None) -> str:
        if self.forced_tz:
            return self.forced_tz
        g = ((t or {}).get("_group") or "").lower()
        return next((z for k, z in GROUP_TZ if k in g), DEFAULT_TZ)

    def find(self, row: dict[str, Any]) -> dict[str, Any] | None:
        for k in ("deviceUUID", "imei", "deviceNbr", "deviceNumber"):
            v = row.get(k)
            if v and str(v) in self.by_key:
                return self.by_key[str(v)]
        return None

    def select(self, vehicles: list[str] | None, groups: list[str] | None) -> list[dict[str, Any]]:
        """Trackers matching --vehicle (imei, uuid or name substring) and --group (name substring)."""
        chosen = self.trackers
        if groups:
            gs = [g.lower() for g in groups]
            chosen = [t for t in chosen if any(g in t["_group"].lower() for g in gs)]
            if not chosen:
                raise LinxupError(f"no vehicles in group(s) {groups}; groups: "
                                  + ", ".join(sorted(g["groupName"] for g in self.groups.values())))
        if vehicles:
            picked: list[dict[str, Any]] = []
            for v in vehicles:
                needle = v.strip().lower()
                exact = [t for t in chosen if needle in (str(t.get("imei")), str(t.get("deviceUUID")).lower(),
                                                         t["_name"].lower())]
                hits = exact or [t for t in chosen if needle in t["_name"].lower()]
                if not hits:
                    raise LinxupError(f"no vehicle matches {v!r} (try `vehicles` for names)")
                if len(hits) > 1 and len({t["_name"] for t in hits}) > 1:
                    raise LinxupError(f"{v!r} is ambiguous: " + "; ".join(t["_name"] for t in hits))
                # Same name on several trackers (an old unit left in the account): keep them all.
                picked.extend(hits)
            chosen = picked
        return chosen


def vehicle_name(t: dict[str, Any]) -> str:
    name = " ".join(p for p in (t.get("firstName"), t.get("lastName")) if p and p.strip()).strip()
    if not name or name.lower() == "unassigned":
        tail = str(t.get("imei") or t.get("deviceUUID") or "")[-4:]
        model = " ".join(str(p) for p in (t.get("make"), t.get("model")) if p)
        return f"Unassigned {model} …{tail}".replace("  ", " ")
    return name


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


# --- geo ---------------------------------------------------------------------

def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(x))


def _latlon(s: str) -> tuple[float, float]:
    try:
        lat, lon = (float(x) for x in s.replace(" ", "").split(","))
    except ValueError:
        raise LinxupError(f"expected LAT,LON, got {s!r}") from None
    return lat, lon


# --- output ------------------------------------------------------------------

def _redact(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: ("<redacted>" if k.lower() in SECRET_KEYS and v else _redact(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact(x) for x in obj]
    return obj


def emit(rows: Any, a: argparse.Namespace, columns: list[str] | None = None) -> None:
    rows = _redact(rows)
    if a.json or not isinstance(rows, list):
        json.dump(rows, sys.stdout, indent=2, default=str)
        print()
        return
    if not rows:
        print("(no rows)", file=sys.stderr)
        return
    rows = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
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
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".")
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=str)
    return str(v)


# --- commands ----------------------------------------------------------------

def cmd_company(c: Client, a: argparse.Namespace) -> None:
    emit(c.call("GET", "/company"), a)


def cmd_groups(c: Client, a: argparse.Namespace) -> None:
    rows = [{"groupId": g["groupId"], "groupName": g.get("groupName"), "vehicles": len(g.get("trackers") or []),
             "drivers": len(g.get("drivers") or []), "groupDesc": g.get("groupDesc")}
            for g in c.call("GET", "/groups") or []]
    emit(sorted(rows, key=lambda r: r["groupName"] or ""), a)


def _current(c: Client, f: Fleet) -> dict[str, dict[str, Any]]:
    data = c.call("GET", "/locations") or {}
    locs = data.get("locations") if isinstance(data, dict) else data
    out = {}
    for loc in locs or []:
        t = f.find(loc)
        if t:
            out[t["deviceUUID"]] = loc
    return out


def cmd_vehicles(c: Client, a: argparse.Namespace) -> None:
    f = Fleet(c, a.tz)
    cur = _current(c, f)
    rows = []
    for t in f.select(a.vehicle, a.group):
        loc = cur.get(t["deviceUUID"]) or {}
        rows.append({**t, "vehicle": t["_name"], "group": t["_group"], "status": loc.get("status"),
                     "last_fix": _fmt(_to_local(loc.get("date"), f.tz(t))), "age": _age(loc.get("date")),
                     "_age_ms": loc.get("date") or 0,
                     "speed": loc.get("speed"), "latitude": loc.get("latitude"),
                     "longitude": loc.get("longitude"), "fuelLevel": loc.get("fuelLevel"),
                     "battery": loc.get("battery"), "odometer": loc.get("trueOdo") or loc.get("virtualOdo")})
    if a.stale_days is not None:
        cutoff = time.time() * 1000 - a.stale_days * 86400000
        rows = [r for r in rows if r["_age_ms"] < cutoff]
    rows.sort(key=lambda r: (r["group"], r["vehicle"]))
    emit(rows, a, VEHICLE_COLUMNS)


def cmd_drivers(c: Client, a: argparse.Namespace) -> None:
    f = Fleet(c, a.tz)
    rows = []
    for u in c.call("GET", "/users") or []:
        t = f.by_key.get(str(u.get("assignedVehicle") or ""))
        rows.append({**u, "group": (f.groups.get(u.get("assignedGroup")) or {}).get("groupName", ""),
                     "vehicle": t["_name"] if t else (u.get("assignedVehicle") or "")})
    emit(sorted(rows, key=lambda r: r.get("userName") or ""), a, DRIVER_COLUMNS)


def cmd_near(c: Client, a: argparse.Namespace) -> None:
    lat, lon = _latlon(a.point)
    f = Fleet(c, a.tz)
    cur = _current(c, f)
    rows = []
    for t in f.select(a.vehicle, a.group):
        loc = cur.get(t["deviceUUID"])
        if not loc or loc.get("latitude") is None:
            continue
        if a.max_age_hours and (time.time() * 1000 - (loc.get("date") or 0)) > a.max_age_hours * 3600000:
            continue
        mi = haversine_m(lat, lon, loc["latitude"], loc["longitude"]) / 1609.344
        rows.append({"vehicle": t["_name"], "group": t["_group"], "status": loc.get("status"),
                     "age": _age(loc.get("date")), "straight_mi": round(mi, 1),
                     "est_road_mi": round(mi * a.road_factor, 1),
                     "est_min": round(mi * a.road_factor / a.mph * 60),
                     "latitude": loc["latitude"], "longitude": loc["longitude"], "imei": t.get("imei")})
    rows.sort(key=lambda r: r["straight_mi"])
    emit(rows[: a.top], a, NEAR_COLUMNS)


def _tagged(f: Fleet, rng: Range, rows: list[dict[str, Any]], when: str,
            only: list[dict[str, Any]] | None) -> list[tuple[dict[str, Any], dict[str, Any], str]]:
    """(row, tracker, tz) for rows in the selected vehicles whose local start date is in range."""
    ids = {t["deviceUUID"] for t in only} if only is not None else None
    out = []
    for r in rows:
        t = f.find(r)
        if ids is not None and (not t or t["deviceUUID"] not in ids):
            continue
        tz = f.tz(t)
        if rng.keep(r.get(when), tz):
            out.append((r, t, tz))
    return out


def _vname(t: dict[str, Any] | None, r: dict[str, Any]) -> str:
    return t["_name"] if t else (r.get("personName") or r.get("driverName") or r.get("imei") or "?")


def _selected(f: Fleet, a: argparse.Namespace) -> list[dict[str, Any]] | None:
    return f.select(a.vehicle, a.group) if (a.vehicle or a.group) else None


def cmd_trips(c: Client, a: argparse.Namespace) -> None:
    rng = Range(a)
    f = Fleet(c, a.tz)
    raw = _dedupe(c.history("/trips", "trips", rng.from_ms, rng.to_ms), "tripUUID", "imei", "startDateTime")
    rows = []
    for r, t, tz in _tagged(f, rng, raw, "startDateTime", _selected(f, a)):
        rows.append({**r, "vehicle": _vname(t, r), "start": _fmt(_to_local(r.get("startDateTime"), tz)),
                     "end": _fmt(_to_local(r.get("endDateTime"), tz)), "minutes": r.get("durationMinutes"),
                     "miles": r.get("distanceMilesDetailed"), "from": r.get("startAddress"),
                     "to": r.get("endAddress"), "authorized": r.get("authorized")})
    rows.sort(key=lambda r: (r["vehicle"], r["start"]))
    if a.summary:
        agg: dict[str, dict[str, Any]] = defaultdict(lambda: {"trips": 0, "miles": 0.0, "trip_min": 0,
                                                             "unauthorized_miles": 0.0})
        for r in rows:
            s = agg[r["vehicle"]]
            s["trips"] += 1
            s["miles"] += r.get("miles") or 0
            s["trip_min"] += r.get("minutes") or 0
            s["unauthorized_miles"] += r.get("unauthorizedMilesDetailed") or 0
        rows = [{"vehicle": k, **{x: round(y, 1) if isinstance(y, float) else y for x, y in v.items()}}
                for k, v in sorted(agg.items())]
        emit(rows, a, TRIP_SUMMARY)
        return
    emit(rows, a, TRIP_COLUMNS)


def _stops(c: Client, f: Fleet, rng: Range, a: argparse.Namespace,
           only: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    raw = _dedupe(c.history("/stops", "stops", rng.from_ms, rng.to_ms), "imei", "beginDate", "stopType")
    rows = []
    for r, t, tz in _tagged(f, rng, raw, "beginDate", only):
        rows.append({**r, "vehicle": _vname(t, r), "type": r.get("stopType"),
                     "start": _fmt(_to_local(r.get("beginDate"), tz)),
                     "end": _fmt(_to_local(r.get("endDate"), tz)),
                     "minutes": round((r["endDate"] - r["beginDate"]) / 60000) if r.get("endDate") else None,
                     "address": ", ".join(str(x) for x in (r.get("street"), r.get("city"), r.get("stateCode")) if x),
                     "geofence": r.get("geofenceName"), "_t": t, "_tz": tz})
    return rows


def cmd_stops(c: Client, a: argparse.Namespace) -> None:
    rng = Range(a)
    f = Fleet(c, a.tz)
    rows = _stops(c, f, rng, a, _selected(f, a))
    cols = list(STOP_COLUMNS)
    if a.type:
        want = a.type.replace("-", " ").lower()
        rows = [r for r in rows if (r.get("type") or "").lower() == want]
    if a.min_minutes:
        rows = [r for r in rows if (r.get("minutes") or 0) >= a.min_minutes]
    if a.near:
        lat, lon = _latlon(a.near)
        for r in rows:
            r["dist_m"] = round(haversine_m(lat, lon, r["latitude"], r["longitude"])) if r.get("latitude") is not None else None
        rows = [r for r in rows if r["dist_m"] is not None and r["dist_m"] <= a.radius_m]
        cols.append("dist_m")
    rows.sort(key=lambda r: (r["vehicle"], r["start"]))
    emit(rows, a, cols)


def cmd_day(c: Client, a: argparse.Namespace) -> None:
    """Per vehicle per local day from advancedTrips: workday span, drive, idle and parked time."""
    rng = Range(a)
    f = Fleet(c, a.tz)
    raw = _dedupe(c.history("/advancedTrips", "advancedTrips", rng.from_ms, rng.to_ms),
                  "rowLabel", "rowType", "startDateTime")
    agg: dict[tuple[str, str], dict[str, Any]] = {}
    for r, t, tz in _tagged(f, rng, raw, "startDateTime", _selected(f, a)):
        if r.get("rowType") not in ("driving", "idling"):
            continue
        start = _to_local(r.get("startDateTime"), tz)
        end = _to_local(r.get("endDateTime"), tz) or start
        midnight = datetime.combine(start.date() + timedelta(days=1), datetime.min.time(), start.tzinfo)
        end = min(end, midnight)  # a drive past midnight counts to its start day only up to midnight
        k = (_vname(t, r), start.date().isoformat())
        s = agg.setdefault(k, {"first": start, "last": end, "drive": 0.0, "idle": 0.0, "miles": 0.0, "drives": 0})
        s["first"], s["last"] = min(s["first"], start), max(s["last"], end)
        mins = (end - start).total_seconds() / 60
        if r["rowType"] == "driving":
            s["drive"] += mins
            s["miles"] += r.get("distanceMilesDetailed") or 0
            s["drives"] += 1
        else:
            s["idle"] += mins
    rows = []
    for (veh, d), s in sorted(agg.items()):
        span = (s["last"] - s["first"]).total_seconds() / 60
        on = s["drive"] + s["idle"]
        rows.append({"vehicle": veh, "date": d, "first_move": s["first"].strftime("%H:%M"),
                     "last_move": "24:00" if s["last"].date().isoformat() > d else s["last"].strftime("%H:%M"),
                     "span_h": round(span / 60, 1),
                     "drive_min": round(s["drive"]), "idle_min": round(s["idle"]),
                     "parked_min": round(max(span - on, 0)), "miles": round(s["miles"], 1),
                     "drives": s["drives"], "idle_pct": round(100 * s["idle"] / on) if on else 0})
    emit(rows, a, DAY_COLUMNS)


def cmd_alerts(c: Client, a: argparse.Namespace) -> None:
    rng = Range(a)
    f = Fleet(c, a.tz)
    raw = _dedupe(c.history("/alerts", "alerts", rng.from_ms, rng.to_ms), "alertUUID")
    codes = {x.strip().upper() for x in a.code.split(",")} if a.code else None
    rows = []
    for r, t, tz in _tagged(f, rng, raw, "alertDateTime", _selected(f, a)):
        if codes and (r.get("alertCode") or "").upper() not in codes:
            continue
        rows.append({**r, "vehicle": _vname(t, r), "time": _fmt(_to_local(r.get("alertDateTime"), tz)),
                     "code": r.get("alertCode"), "description": r.get("alertDesc"), "fence": r.get("fenceName")})
    rows.sort(key=lambda r: (r["vehicle"], r["time"]))
    if a.summary:
        counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        allc: set[str] = set()
        for r in rows:
            code = r["code"] or "(none)"
            counts[r["vehicle"]][code] += 1
            allc.add(code)
        cols = ["vehicle"] + sorted(allc)
        emit([{"vehicle": v, **{k: n.get(k, 0) for k in allc}} for v, n in sorted(counts.items())], a, cols)
        return
    emit(rows, a, ALERT_COLUMNS)


def cmd_safety(c: Client, a: argparse.Namespace) -> None:
    tz = a.tz or DEFAULT_TZ
    end_d = date.fromisoformat(a.end) if a.end else datetime.now(_zone(tz)).date()
    start_d = date.fromisoformat(a.start) if a.start else end_d - timedelta(days=a.days - 1)
    if (end_d - start_d).days + 1 > SAFETY_MAX_DAYS:
        raise LinxupError(f"safety report card covers at most {SAFETY_MAX_DAYS} days")
    start_ms = _midnight_ms(start_d, tz)
    end_ms = min(_midnight_ms(end_d + timedelta(days=1), tz), int(time.time() * 1000))
    base = {"start": start_ms, "end": end_ms}
    rows = []
    if a.by == "fleet":
        rows.append({"name": "Fleet", **c.call("GET", "/safety-report-card", query=base)})
    elif a.by == "group":
        for g in c.call("GET", "/groups") or []:
            if g.get("trackers"):
                rows.append({"name": g["groupName"], **c.call("POST", "/safety-report-card",
                                                              {**base, "fleetIds": [g["groupId"]]})})
    elif a.by == "vehicle":
        f = Fleet(c, a.tz)
        for t in f.select(a.vehicle, a.group):
            if not t.get("driverId"):  # an unknown ID silently returns fleet totals
                print(f"skipping {t['_name']}: tracker has no driverId", file=sys.stderr)
                continue
            # trackerIds takes the tracker's internal id (TrackerInfo.driverId), not the IMEI.
            rows.append({"name": t["_name"], **c.call("POST", "/safety-report-card",
                                                      {**base, "trackerIds": [t["driverId"]]})})
    else:  # user
        # An ID the API doesn't recognize returns the fleet totals silently (api-guide.md), so a
        # card matching the fleet's miles is dropped rather than shown under that user's name.
        fleet_miles = (c.call("GET", "/safety-report-card", query=base) or {}).get("milesDriven")
        users = c.call("GET", "/users") or []
        for u in users:
            card = c.call("POST", "/safety-report-card", {**base, "userIds": [u["userId"]]})
            if fleet_miles and card.get("milesDriven") == fleet_miles:
                print(f"skipping {u.get('userName')}: card equals the fleet totals (user ID ignored)",
                      file=sys.stderr)
                continue
            rows.append({"name": u.get("userName"), **card})
        if users and not rows:
            raise LinxupError("every user's card equals the fleet totals; the API ignored the user IDs")
    if a.by != "fleet":
        rows = [r for r in rows if r.get("milesDriven")] or rows
    print(f"safety {start_d}..{end_d} ({tz})", file=sys.stderr)
    emit(sorted(rows, key=lambda r: r.get("score") or 0), a, SAFETY_COLUMNS)


def cmd_visits(c: Client, a: argparse.Namespace) -> None:
    rng = Range(a)
    raw = _dedupe(c.window_get("/customers/visits", rng.from_ms, rng.to_ms), "customerVisitId")
    tz = a.tz or DEFAULT_TZ
    rows = [{**r, "start": _fmt(_to_local(r.get("startDate"), tz)), "end": _fmt(_to_local(r.get("endDate"), tz)),
             "minutes": round(r.get("visitDuration") or 0)} for r in raw if rng.keep(r.get("startDate"), tz)]
    emit(sorted(rows, key=lambda r: r["start"]), a, VISIT_COLUMNS)


def cmd_geofence_activity(c: Client, a: argparse.Namespace) -> None:
    rng = Range(a)
    start_ms, end_ms = rng.from_ms, rng.to_ms
    if rng.start_d is not None:
        # Rows aren't clamped per vehicle afterwards, so bound the days in one zone instead of
        # Range's fleet-wide Eastern-to-Pacific span.
        tz = a.tz or DEFAULT_TZ
        start_ms = _midnight_ms(rng.start_d, tz)
        end_ms = min(_midnight_ms(rng.end_d + timedelta(days=1), tz), int(time.time() * 1000))
        days = (rng.end_d - rng.start_d).days + 1
    else:
        days = a.hours / 24
    if days > SAFETY_MAX_DAYS:
        raise LinxupError(f"geofence activity covers at most {SAFETY_MAX_DAYS} days")
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:  # limit <= 1000 lifts the 48-hour cap to 93 days
        page = c.call("GET", "/geofences/activity", query={"start": start_ms, "end": end_ms,
                                                          "offset": offset, "limit": 1000}) or []
        rows.extend(page)
        if len(page) < 1000:
            break
        offset += 1000
    emit(rows, a)


def cmd_track(c: Client, a: argparse.Namespace) -> None:
    rng = Range(a)
    f = Fleet(c, a.tz)
    # select() keeps every tracker sharing the name (an old unit left in the account); an
    # unplugged one simply contributes no points.
    rows = []
    for t in f.select([a.vehicle_id], None):
        tz = f.tz(t)
        raw = c.history(f"/locations/uuid/{t['deviceUUID']}", "locations", rng.from_ms, rng.to_ms)
        rows += [{**r, "time": _fmt(_to_local(r.get("date"), tz))} for r in _dedupe(raw, "date")
                 if rng.keep(r.get("date"), tz)]
    rows.sort(key=lambda r: r.get("date") or 0)
    emit(rows, a, ["time", "latitude", "longitude", "speed", "heading", "speeding"])


def _sonar_jobs(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if isinstance(doc, dict):
        doc = doc.get("data", doc)
        doc = doc.get("jobs", doc) if isinstance(doc, dict) else doc
        doc = doc.get("entities", doc) if isinstance(doc, dict) else doc
    if not isinstance(doc, list):
        raise LinxupError("expected the jobs board JSON from sonar.py ({jobs:{entities:[...]}}) or a list of jobs")
    return doc


def _parse_iso(s: str) -> datetime:
    s = re.sub(r"\.\d+", "", s.replace("Z", "+00:00"))
    return datetime.fromisoformat(s)


VISIT_GAP_MS = 20 * 60000   # stops near a site this close together are one visit


def _visits(stops: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """Merge stops near one site into visits: (begin_ms, end_ms), gaps <= VISIT_GAP_MS joined."""
    out: list[list[int]] = []
    for s in sorted(stops, key=lambda s: s["beginDate"]):
        b, e = s["beginDate"], s.get("endDate") or s["beginDate"]
        if out and b - out[-1][1] <= VISIT_GAP_MS:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([b, e])
    return [(b, e) for b, e in out]


def cmd_job_check(c: Client, a: argparse.Namespace) -> None:
    """Match Sonar jobs to the stops each assigned tech's truck made near the job address."""
    jobs = [j for j in _sonar_jobs(a.sonar_jobs) if j.get("scheduled_datetime")]
    if not jobs:
        raise LinxupError("no jobs with scheduled_datetime in the file")
    f = Fleet(c, a.tz)
    alias: dict[str, list[dict[str, Any]]] = {}
    for m in a.map or []:
        sonar_name, _, veh = m.partition("=")
        alias[_norm(sonar_name)] = f.select([veh], None)
    by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in f.trackers:
        by_name[_norm(t["_name"])].append(t)

    def trucks_for(name: str) -> list[dict[str, Any]]:
        if _norm(name) in alias:
            return alias[_norm(name)]
        if by_name.get(_norm(name)):
            return by_name[_norm(name)]
        # e.g. "Jonathan Doe" in Sonar vs "Jon Doe" in Linxup: same last name and first initial.
        parts = name.lower().split()
        if len(parts) < 2:
            return []
        cands = {t["_name"]: t for t in f.trackers
                 if len(t["_name"].split()) >= 2 and t["_name"].lower().split()[-1] == parts[-1]
                 and t["_name"].lower()[0] == parts[0][0]}
        return [t for t in f.trackers if t["_name"] in cands] if len(cands) == 1 else []

    times = [_parse_iso(j["scheduled_datetime"]) for j in jobs]
    start_ms = int(min(times).timestamp() * 1000) - 4 * 3600000
    end_ms = min(int(max(times).timestamp() * 1000) + 30 * 3600000, int(time.time() * 1000))
    stops = _dedupe(c.history("/stops", "stops", start_ms, end_ms), "imei", "beginDate", "stopType")
    by_dev: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in stops:
        t = f.find(s)
        if t:
            by_dev[t["deviceUUID"]].append(s)
    rows = []
    for j, sched in zip(jobs, times):
        addr = j.get("address") or {}
        users = ((j.get("users") or {}).get("entities")) or [{"id": None, "name": "(unassigned)"}]
        checkins = {ci.get("user_id"): ci for ci in ((j.get("job_check_ins") or {}).get("entities") or [])}
        for u in users:
            name = u.get("name") or ""
            trucks = trucks_for(name)
            t = trucks[0] if trucks else None
            tz = f.tz(t) if t else (a.tz or DEFAULT_TZ)
            ci = checkins.get(u.get("id")) or {}
            row = {"job_id": j.get("id"), "job_type": (j.get("job_type") or {}).get("name"), "tech": name,
                   "vehicle": t["_name"] if t else "", "scheduled": _fmt(sched.astimezone(_zone(tz))),
                   "length_min": j.get("length_in_minutes"), "complete": j.get("complete"),
                   "checked_in": _fmt(_parse_iso(ci["check_in_datetime"]).astimezone(_zone(tz)))
                   if ci.get("check_in_datetime") else ""}
            if not t:
                row["result"] = "no Linxup vehicle named for this tech (use --map)"
            elif addr.get("latitude") is None:
                row["result"] = "job has no address coordinates"
            else:
                lat, lon = float(addr["latitude"]), float(addr["longitude"])
                day = sched.astimezone(_zone(tz)).date()
                near = [s for tr in trucks for s in by_dev.get(tr["deviceUUID"], [])
                        if s.get("latitude") is not None
                        and haversine_m(lat, lon, s["latitude"], s["longitude"]) <= a.radius_m
                        and _to_local(s["beginDate"], tz).date() == day]
                if not near:
                    row["result"] = ("not reached yet" if sched.timestamp() > time.time()
                                     else f"no stop within {a.radius_m:g} m that day")
                else:
                    visits = _visits(near)
                    s_ms = sched.timestamp() * 1000
                    e_ms = s_ms + (j.get("length_in_minutes") or 0) * 60000
                    # The visit closest in time to the job's window, not simply the day's first:
                    # trucks parked overnight or between jobs near a site would otherwise win.
                    b, e = min(visits, key=lambda v: max(v[0] - e_ms, s_ms - v[1], 0))
                    arrived, left = _to_local(b, tz), _to_local(e, tz)
                    row.update({"arrived": _fmt(arrived), "left": _fmt(left), "on_site_min": round((e - b) / 60000),
                                "late_min": round((arrived - sched).total_seconds() / 60),
                                "visits_that_day": len(visits),
                                "result": "on site" if len(visits) == 1 else f"on site ({len(visits)} visits that day)"})
            rows.append(row)
    rows.sort(key=lambda r: (r["scheduled"], r["tech"]))
    emit(rows, a, JOB_COLUMNS)


def cmd_get(c: Client, a: argparse.Namespace) -> None:
    bad = [kv for kv in a.q or [] if "=" not in kv]
    if bad:
        raise LinxupError(f"-q takes KEY=VALUE, got {bad[0]!r}")
    query = [tuple(kv.split("=", 1)) for kv in a.q or []]  # a list keeps repeated keys
    emit(c.call("GET", a.path, query=query or None), a)


def cmd_post(c: Client, a: argparse.Namespace) -> None:
    try:
        body = json.loads(a.body)
    except json.JSONDecodeError as exc:
        raise LinxupError(f"--body is not valid JSON: {exc}") from None
    emit(c.call("POST", a.path, body), a)


# --- argument parsing --------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    out = argparse.ArgumentParser(add_help=False)
    out.add_argument("--json", action="store_true", help="raw JSON")
    out.add_argument("--csv", action="store_true", help="CSV to stdout")
    out.add_argument("--all-columns", action="store_true", help="every field, not the curated columns")
    out.add_argument("--tz", help="force one IANA zone for every row (default: per vehicle group)")
    sel = argparse.ArgumentParser(add_help=False)
    sel.add_argument("--vehicle", action="append", help="imei, device UUID or name substring (repeatable)")
    sel.add_argument("--group", action="append", help="Linxup group name substring (repeatable)")
    rng = argparse.ArgumentParser(add_help=False)
    rng.add_argument("--start", help="first local date YYYY-MM-DD (default today)")
    rng.add_argument("--end", help="last local date YYYY-MM-DD (default --start)")
    rng.add_argument("--hours", type=float, help="instead of dates: the last N hours")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("company", parents=[out], help="account info and apiHost").set_defaults(fn=cmd_company)
    sub.add_parser("groups", parents=[out], help="Linxup groups (markets)").set_defaults(fn=cmd_groups)
    s = sub.add_parser("vehicles", parents=[out, sel], help="trackers with current location and status")
    s.add_argument("--stale-days", type=float, help="only vehicles with no GPS fix for N+ days")
    s.set_defaults(fn=cmd_vehicles)
    sub.add_parser("drivers", parents=[out], help="Linxup users/drivers").set_defaults(fn=cmd_drivers)
    s = sub.add_parser("near", parents=[out, sel], help="vehicles closest to LAT,LON right now")
    s.add_argument("point", help="LAT,LON (e.g. from a Sonar job address)")
    s.add_argument("--top", type=int, default=5)
    s.add_argument("--max-age-hours", type=float, default=24, help="skip vehicles with older fixes (0 = keep all)")
    s.add_argument("--road-factor", type=float, default=ROAD_FACTOR)
    s.add_argument("--mph", type=float, default=AVG_MPH)
    s.set_defaults(fn=cmd_near)
    s = sub.add_parser("trips", parents=[out, sel, rng], help="trips (ignition on to off)")
    s.add_argument("--summary", action="store_true", help="totals per vehicle")
    s.set_defaults(fn=cmd_trips)
    s = sub.add_parser("stops", parents=[out, sel, rng], help="stops (engine off or idling)")
    s.add_argument("--near", help="LAT,LON: only stops within --radius-m")
    s.add_argument("--radius-m", type=float, default=150)
    s.add_argument("--min-minutes", type=float)
    s.add_argument("--type", choices=["engine-off", "idling"])
    s.set_defaults(fn=cmd_stops)
    sub.add_parser("day", parents=[out, sel, rng],
                   help="per vehicle per day: first/last move, drive, idle, parked, miles").set_defaults(fn=cmd_day)
    s = sub.add_parser("alerts", parents=[out, sel, rng], help="speeding, idle, geofence, harsh-driving alerts")
    s.add_argument("--code", help="comma list, e.g. SPEEDING,HIGH_SPEED,HARSH_BRAKING")
    s.add_argument("--summary", action="store_true", help="counts per vehicle and code")
    s.set_defaults(fn=cmd_alerts)
    s = sub.add_parser("safety", parents=[out, sel], help="safety report card (up to 93 days)")
    s.add_argument("--by", choices=["fleet", "group", "vehicle", "user"], default="vehicle")
    s.add_argument("--start")
    s.add_argument("--end")
    s.add_argument("--days", type=int, default=30, help="window ending --end/today (default 30)")
    s.set_defaults(fn=cmd_safety)
    sub.add_parser("visits", parents=[out, rng], help="Linxup customer visits").set_defaults(fn=cmd_visits)
    sub.add_parser("geofence-activity", parents=[out, rng],
                   help="geofence enter/exit activity (up to 93 days)").set_defaults(fn=cmd_geofence_activity)
    s = sub.add_parser("track", parents=[out, rng], help="GPS breadcrumbs for one vehicle")
    s.add_argument("vehicle_id", help="imei, device UUID or name substring")
    s.set_defaults(fn=cmd_track)
    s = sub.add_parser("job-check", parents=[out], help="Sonar jobs vs where the tech's truck stopped")
    s.add_argument("--sonar-jobs", required=True, help="jobs board JSON saved from sonar.py (see SKILL.md)")
    s.add_argument("--radius-m", type=float, default=200)
    s.add_argument("--map", action="append", help="'Sonar Tech Name=vehicle' when names differ (repeatable)")
    s.set_defaults(fn=cmd_job_check)
    s = sub.add_parser("get", parents=[out], help="raw GET of any endpoint path")
    s.add_argument("path")
    s.add_argument("-q", action="append", help="KEY=VALUE query parameter (repeatable)")
    s.set_defaults(fn=cmd_get)
    s = sub.add_parser("post", parents=[out], help="raw POST to a read-only endpoint")
    s.add_argument("path")
    s.add_argument("--body", required=True, help='JSON body, e.g. \'{"fromDate":..,"toDate":..}\'')
    s.set_defaults(fn=cmd_post)
    return p


def main(argv: list[str] | None = None) -> int:
    _load_infowest_env()
    a = build_parser().parse_args(argv)
    token = os.environ.get(ENV_TOKEN, "").strip()
    if not token:
        print(f"{ENV_TOKEN} is not set (add it to ~/.config/infowest/.env; see SKILL.md Setup)", file=sys.stderr)
        return 2
    c = Client(os.environ.get(ENV_URL) or DEFAULT_URL, token)
    try:
        a.fn(c, a)
    except LinxupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
