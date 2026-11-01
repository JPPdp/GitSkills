#!/usr/bin/env python3
"""Read-only CLI for the Samsara fleet API (InfoWest).

Reads only: org info, vehicles and where they are now, nearest vehicle to a
point, drivers, tags, addresses (geofences), trips, idling events, safety
events, GPS breadcrumbs, routes, and a raw GET. It sends GET requests only, so
nothing in Samsara can be changed from here even if the token allowed it.

Auth is a Samsara API token sent as `Authorization: Bearer <token>`, read from
SAMSARA_API_KEY (may live in ~/.config/infowest/.env, the shared InfoWest env
file). The token is never printed.

Samsara times are RFC 3339 UTC; the CLI shows them in America/Denver unless
--tz says otherwise. Lists are cursor-paged (`after` / pagination.endCursor)
and fetched to the end. HTTP 429 is retried after the Retry-After header.
"""

from __future__ import annotations

import argparse
import csv
import http.client
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable
from zoneinfo import ZoneInfo

ENV_TOKEN = "SAMSARA_API_KEY"
ENV_URL = "SAMSARA_API_URL"
ENV_ORG = "SAMSARA_ORG_ID"
DEFAULT_URL = "https://api.samsara.com"     # EU: api.eu.samsara.com, CA: api.ca.samsara.com
INFOWEST_ORG_ID = "11005944"                # `samsara.py me` warns if the token is another org's
DEFAULT_TZ = "America/Denver"
ROAD_FACTOR = 1.3                           # straight-line -> road miles, rule of thumb
AVG_MPH = 35.0
MAX_RETRIES = 5
STALE_HOURS = 24                            # `near` ranks fixes older than this last
TRIP_WINDOW_MS = 90 * 86400 * 1000          # /v1/fleet/trips per-call window

VEHICLE_COLUMNS = ["name", "tags", "make", "model", "year", "licensePlate", "vin", "driver", "id"]
WHERE_COLUMNS = ["vehicle", "engine", "fix_time", "age", "mph", "location", "latitude", "longitude"]
NEAR_COLUMNS = ["vehicle", "engine", "age", "straight_mi", "est_road_mi", "est_min", "location"]
DRIVER_COLUMNS = ["name", "username", "tags", "vehicle", "status", "id"]
TAG_COLUMNS = ["name", "parent", "vehicles", "drivers", "addresses", "id"]
ADDRESS_COLUMNS = ["name", "formattedAddress", "geofence", "tags", "latitude", "longitude", "id"]
TRIP_COLUMNS = ["vehicle", "driver", "start", "end", "minutes", "miles", "fuel_gal", "from", "to"]
TRIP_SUMMARY = ["vehicle", "trips", "miles", "drive_min", "fuel_gal"]
IDLE_COLUMNS = ["vehicle", "start", "minutes", "fuel_gal", "pto", "latitude", "longitude"]
IDLE_SUMMARY = ["vehicle", "events", "idle_min", "fuel_gal"]
SAFETY_COLUMNS = ["vehicle", "driver", "time", "behavior", "max_g", "coaching", "latitude", "longitude"]
TRACK_COLUMNS = ["vehicle", "time", "mph", "heading", "location", "latitude", "longitude"]
ROUTE_COLUMNS = ["name", "vehicle", "driver", "scheduled_start", "actual_start", "stops", "done", "skipped", "id"]


class SamsaraError(Exception):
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
    def __init__(self, base_url: str, token: str, timeout: int = 60, verbose: bool = False) -> None:
        self.base = base_url.rstrip("/")
        self._token = re.sub(r"(?i)^bearer\s+", "", token.strip())
        self.timeout = timeout
        self.verbose = verbose

    def get(self, path: str, query: dict[str, Any] | None = None) -> Any:
        if "#" in path or ".." in path.split("/") or any(ord(c) < 32 for c in path):
            raise SamsaraError(f"refusing odd path: {path!r}")
        path, _, inline = path.partition("?")
        pairs = urllib.parse.parse_qsl(inline, keep_blank_values=True)
        for k, v in (query or {}).items():
            if v is None or v == "" or (isinstance(v, (list, tuple)) and not v):
                continue
            pairs.append((k, ",".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)))
        url = self.base + "/" + path.lstrip("/") + ("?" + urllib.parse.urlencode(pairs) if pairs else "")
        req = urllib.request.Request(url, method="GET", headers={
            "Authorization": f"Bearer {self._token}", "Accept": "application/json",
            "User-Agent": "infowest-samsara-cli/1.0"})
        for attempt in range(MAX_RETRIES + 1):
            if self.verbose:
                print(f"GET {url}", file=sys.stderr)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    body = resp.read()
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")[:500]
                if exc.code == 429 and attempt < MAX_RETRIES:
                    wait = _retry_after(exc.headers.get("Retry-After"), attempt)
                    print(f"rate limited (429), waiting {wait:.1f}s", file=sys.stderr)
                    time.sleep(wait)
                    continue
                if exc.code in (502, 503, 504) and attempt < MAX_RETRIES:
                    time.sleep(2 ** attempt)
                    continue
                raise SamsaraError(_http_message(exc.code, path, detail)) from None
            except urllib.error.URLError as exc:
                raise SamsaraError(f"cannot reach {self.base}: {exc.reason}") from None
            except (OSError, http.client.HTTPException) as exc:
                # timeout or dropped connection mid-read: transient, like a 502
                if attempt < MAX_RETRIES:
                    time.sleep(2 ** attempt)
                    continue
                raise SamsaraError(f"GET {path}: {type(exc).__name__}: {exc}") from None
            try:
                return json.loads(body) if body else None
            except ValueError:
                raise SamsaraError(f"GET {path}: response is not JSON: {body[:200]!r}") from None
        raise SamsaraError(f"GET {path}: gave up after {MAX_RETRIES} retries")

    def paged(self, path: str, query: dict[str, Any] | None = None, limit: int | None = None) -> list[dict]:
        """Follow pagination.endCursor while hasNextPage (pages may be short or empty)."""
        q = dict(query or {})
        if limit:
            q["limit"] = limit
        rows: list[dict] = []
        while True:
            resp = self.get(path, q) or {}
            if not isinstance(resp, dict):
                raise SamsaraError(f"{path} is not cursor-paged (top level is not an object); drop --all-pages")
            rows.extend(resp.get("data") or [])
            page = resp.get("pagination") or {}
            if not page.get("hasNextPage") or not page.get("endCursor"):
                break
            q["after"] = page["endCursor"]
        return rows


def _retry_after(value: str | None, attempt: int) -> float:
    try:
        return max(float(value), 0.2)
    except (TypeError, ValueError):
        return min(2 ** attempt, 30)


def _http_message(code: int, path: str, detail: str) -> str:
    try:
        msg = json.loads(detail).get("message") or detail
    except (ValueError, AttributeError):
        msg = detail
    hint = {
        401: "the token is invalid, revoked or regenerated; make a new one in Samsara > Settings > "
             "API Tokens and update SAMSARA_API_KEY (an EU/CA org needs SAMSARA_API_URL too)",
        403: "the token lacks the read scope for this endpoint; add it in Settings > API Tokens",
        404: "no such endpoint or id",
    }.get(code, "")
    return f"HTTP {code} on {path}: {msg}" + (f"\n  hint: {hint}" if hint else "")


# --- time helpers --------------------------------------------------------------

def parse_rfc3339(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def rfc3339(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def time_range(args: argparse.Namespace, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """--hours N, or --start/--end local days (inclusive; default today)."""
    if getattr(args, "hours", None) is not None:
        if args.start or args.end:
            raise SamsaraError("use --hours or --start/--end, not both")
        if args.hours <= 0:
            raise SamsaraError("--hours must be more than 0")
        end = datetime.now(timezone.utc)
        return end - timedelta(hours=args.hours), end
    if args.end and not args.start:
        raise SamsaraError("--end needs --start")
    try:
        start_day = date.fromisoformat(args.start) if args.start else datetime.now(tz).date()
        end_day = date.fromisoformat(args.end) if args.end else start_day
    except ValueError:
        raise SamsaraError("--start/--end must be YYYY-MM-DD") from None
    if end_day < start_day:
        raise SamsaraError("--end is before --start")
    start = datetime.combine(start_day, datetime.min.time(), tz)
    end = min(datetime.combine(end_day + timedelta(days=1), datetime.min.time(), tz),
              datetime.now(timezone.utc))
    return start, end


def fmt_time(dt: datetime | None, tz: ZoneInfo) -> str:
    return dt.astimezone(tz).strftime("%Y-%m-%d %H:%M") if dt else ""


def fmt_age(dt: datetime | None) -> str:
    if not dt:
        return ""
    secs = (datetime.now(timezone.utc) - dt).total_seconds()
    if secs < 120:
        return f"{int(secs)}s"
    if secs < 7200:
        return f"{int(secs // 60)}m"
    if secs < 172800:
        return f"{secs / 3600:.1f}h"
    return f"{secs / 86400:.1f}d"


def haversine_mi(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def parse_point(text: str) -> tuple[float, float]:
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", text)
    if not m:
        raise SamsaraError(f"expected LAT,LON, got {text!r}")
    return float(m.group(1)), float(m.group(2))


# --- lookups ---------------------------------------------------------------------

def names(items: Iterable[dict] | None) -> str:
    return ", ".join(i.get("name", "") for i in items or [] if i.get("name"))


def tag_ids(client: Client, tag_text: str | None) -> list[str]:
    """Tag name substring(s) or ids -> tag ids. Comma-separated for several."""
    if not tag_text:
        return []
    tags = client.paged("/tags", limit=512)
    out = []
    for want in [t.strip() for t in tag_text.split(",") if t.strip()]:
        hits = [t for t in tags if t["id"] == want] or \
               [t for t in tags if want.lower() in (t.get("name") or "").lower()]
        if not hits:
            raise SamsaraError(f"no tag matches {want!r} (see `samsara.py tags`)")
        out.extend(t["id"] for t in hits)
    return out


def all_vehicles(client: Client, tags: list[str] | None = None) -> list[dict]:
    return client.paged("/fleet/vehicles", {"tagIds": tags}, limit=512)


def pick_vehicles(client: Client, wanted: str | None, tags: list[str] | None = None) -> list[dict]:
    """Vehicle id or name substring (comma-separated for several); None = all."""
    vehicles = all_vehicles(client, tags)
    if not wanted:
        return vehicles
    out: list[dict] = []
    for want in [w.strip() for w in wanted.split(",") if w.strip()]:
        token = re.compile(rf"(?<!\w){re.escape(want)}(?!\w)", re.I)
        hits = [v for v in vehicles if v["id"] == want] or \
               [v for v in vehicles if token.search(v.get("name") or "")] or \
               [v for v in vehicles if want.lower() in (v.get("name") or "").lower()] or \
               [v for v in vehicles if want.lower() == (v.get("vin") or "").lower()]
        if not hits:
            raise SamsaraError(f"no vehicle matches {want!r} (see `samsara.py vehicles`)")
        out.extend(h for h in hits if h not in out)
    return out


def current_stats(client: Client, vehicle_ids: list[str] | None, tags: list[str]) -> list[dict]:
    return client.paged("/fleet/vehicles/stats",
                        {"types": "gps,engineStates", "vehicleIds": vehicle_ids, "tagIds": tags})


def _first(stat: Any) -> dict:
    """Snapshot stats are objects; tolerate a one-element list too."""
    if isinstance(stat, list):
        return stat[-1] if stat else {}
    return stat or {}


def where_row(s: dict, tz: ZoneInfo) -> dict:
    gps = _first(s.get("gps"))
    eng = _first(s.get("engineState") or s.get("engineStates"))
    fix = parse_rfc3339(gps.get("time"))
    loc = (gps.get("address") or {}).get("name") or (gps.get("reverseGeo") or {}).get("formattedLocation", "")
    return {"vehicle": s.get("name", ""), "engine": eng.get("value", ""),
            "fix_time": fmt_time(fix, tz), "age": fmt_age(fix), "_fix": fix,
            "mph": round(gps.get("speedMilesPerHour", 0) or 0), "location": loc,
            "latitude": gps.get("latitude"), "longitude": gps.get("longitude"), "id": s.get("id")}


# --- commands ------------------------------------------------------------------

def cmd_me(client: Client, args, tz) -> list[dict]:
    me = (client.get("/me") or {}).get("data") or {}
    expected = os.environ.get(ENV_ORG) or INFOWEST_ORG_ID
    if me and str(me.get("id")) != expected:
        print(f"WARNING: token belongs to org {me.get('id')} ({me.get('name')}), "
              f"not {expected}", file=sys.stderr)
    return [me]


def cmd_vehicles(client: Client, args, tz) -> list[dict]:
    rows = []
    for v in all_vehicles(client, tag_ids(client, args.tag)):
        rows.append({**v, "tags": names(v.get("tags")),
                     "driver": (v.get("staticAssignedDriver") or {}).get("name", "")})
    return sorted(rows, key=lambda r: (r.get("name") or "").lower())


def cmd_where(client: Client, args, tz) -> list[dict]:
    tags = tag_ids(client, args.tag)
    ids = [v["id"] for v in pick_vehicles(client, args.vehicle, tags)] if args.vehicle else None
    rows = [where_row(s, tz) for s in current_stats(client, ids, tags)]
    if args.stale_hours:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=args.stale_hours)
        rows = [r for r in rows if not r["_fix"] or r["_fix"] < cutoff]
    return sorted(rows, key=lambda r: r["vehicle"].lower())


def cmd_near(client: Client, args, tz) -> list[dict]:
    lat, lon = parse_point(args.point)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=STALE_HOURS)
    rows = []
    for s in current_stats(client, None, tag_ids(client, args.tag)):
        r = where_row(s, tz)
        if r["latitude"] is None:
            continue
        d = haversine_mi(lat, lon, r["latitude"], r["longitude"])
        r.update(straight_mi=round(d, 1), est_road_mi=round(d * ROAD_FACTOR, 1),
                 est_min=round(d * ROAD_FACTOR / AVG_MPH * 60))
        rows.append(r)
    rows.sort(key=lambda r: (not r["_fix"] or r["_fix"] < cutoff, r["straight_mi"]))
    return rows[: args.limit]


def cmd_drivers(client: Client, args, tz) -> list[dict]:
    status = "deactivated" if args.deactivated else "active"
    rows = []
    for d in client.paged("/fleet/drivers", {"driverActivationStatus": status,
                                              "tagIds": tag_ids(client, args.tag)}, limit=512):
        rows.append({**d, "tags": names(d.get("tags")), "status": d.get("driverActivationStatus", ""),
                     "vehicle": (d.get("staticAssignedVehicle") or {}).get("name", "")})
    return sorted(rows, key=lambda r: (r.get("name") or "").lower())


def cmd_tags(client: Client, args, tz) -> list[dict]:
    rows = []
    for t in client.paged("/tags", limit=512):
        rows.append({**t, "parent": (t.get("parentTag") or {}).get("name", ""),
                     "vehicles": len(t.get("vehicles") or []), "drivers": len(t.get("drivers") or []),
                     "addresses": len(t.get("addresses") or [])})
    return sorted(rows, key=lambda r: (r["parent"].lower(), (r.get("name") or "").lower()))


def cmd_addresses(client: Client, args, tz) -> list[dict]:
    rows = []
    for a in client.paged("/addresses", {"tagIds": tag_ids(client, args.tag)}, limit=512):
        g = a.get("geofence") or {}
        fence = (f"circle {g['circle'].get('radiusMeters')}m" if g.get("circle")
                 else f"polygon {len((g.get('polygon') or {}).get('vertices') or [])} pts" if g.get("polygon")
                 else "")
        rows.append({**a, "geofence": fence, "tags": names(a.get("tags"))})
    if args.search:
        s = args.search.lower()
        rows = [r for r in rows if s in (r.get("name") or "").lower()
                or s in (r.get("formattedAddress") or "").lower()]
    return sorted(rows, key=lambda r: (r.get("name") or "").lower())


def cmd_trips(client: Client, args, tz) -> list[dict]:
    """Legacy /v1/fleet/trips: unlike /trips/stream it returns distance, fuel and addresses.
    One call per vehicle, at most 90 days each."""
    start, end = time_range(args, tz)
    vehicles = pick_vehicles(client, args.vehicle, tag_ids(client, args.tag))
    drivers = {str(d["id"]): d.get("name", "") for status in ("active", "deactivated")
               for d in client.paged("/fleet/drivers", {"driverActivationStatus": status}, limit=512)}
    s_ms, e_ms = int(start.timestamp() * 1000), int(end.timestamp() * 1000)
    rows = []
    seen: set[tuple] = set()     # a trip crossing a 90-day window edge can come back twice
    for v in vehicles:
        cur = s_ms
        while cur < e_ms:
            stop = min(cur + TRIP_WINDOW_MS, e_ms)
            resp = client.get("/v1/fleet/trips", {"vehicleId": v["id"], "startMs": cur, "endMs": stop}) or {}
            for t in resp.get("trips") or []:
                ongoing = t.get("endMs", 0) >= 2 ** 62
                if (ongoing and not args.in_progress) or (v["id"], t["startMs"]) in seen:
                    continue
                seen.add((v["id"], t["startMs"]))
                s = datetime.fromtimestamp(t["startMs"] / 1000, timezone.utc)
                e = None if ongoing else datetime.fromtimestamp(t["endMs"] / 1000, timezone.utc)
                ml = t.get("fuelConsumedMl")
                rows.append({"vehicle": v.get("name", v["id"]), "driver": drivers.get(str(t.get("driverId")), ""),
                             "start": fmt_time(s, tz), "end": fmt_time(e, tz) if e else "(driving)",
                             "minutes": round((e - s).total_seconds() / 60) if e else "",
                             "miles": round((t.get("distanceMeters") or 0) / 1609.344, 1),
                             "fuel_gal": round(ml / 3785.41, 2) if ml else "",
                             "from": t.get("startLocation", ""), "to": t.get("endLocation", ""), "_s": s})
            cur = stop
    rows.sort(key=lambda r: (r["vehicle"].lower(), r["_s"]))
    if args.summary:
        agg: dict[str, dict] = {}
        for r in rows:
            a = agg.setdefault(r["vehicle"], {"vehicle": r["vehicle"], "trips": 0, "miles": 0.0,
                                              "drive_min": 0, "fuel_gal": 0.0})
            a["trips"] += 1
            a["miles"] = round(a["miles"] + r["miles"], 1)
            a["drive_min"] += r["minutes"] or 0
            a["fuel_gal"] = round(a["fuel_gal"] + (r["fuel_gal"] or 0), 2)
        return sorted(agg.values(), key=lambda a: -a["miles"])
    return rows


def cmd_idling(client: Client, args, tz) -> list[dict]:
    start, end = time_range(args, tz)
    tags = tag_ids(client, args.tag)
    vehicles = pick_vehicles(client, args.vehicle, tags)
    by_id = {v["id"]: v.get("name", v["id"]) for v in vehicles}
    q = {"startTime": rfc3339(start), "endTime": rfc3339(end), "tagIds": tags,
         "assetIds": list(by_id) if args.vehicle else None,
         "minDurationMilliseconds": int(args.min_minutes * 60000) if args.min_minutes else None}
    rows = []
    for ev in client.paged("/idling/events", q, limit=200):
        s = parse_rfc3339(ev.get("startTime"))
        ml = ev.get("fuelConsumedMilliliters")
        vid = str((ev.get("asset") or {}).get("id") or "")   # idling returns a number
        rows.append({"vehicle": by_id.get(vid, vid), "start": fmt_time(s, tz),
                     "minutes": round((ev.get("durationMilliseconds") or 0) / 60000, 1),
                     "fuel_gal": round(ml / 3785.41, 2) if ml else "", "pto": ev.get("ptoState", ""),
                     "latitude": ev.get("latitude"), "longitude": ev.get("longitude"), "_s": s})
    rows.sort(key=lambda r: (r["vehicle"].lower(), r["_s"] or start))
    if args.summary:
        agg: dict[str, dict] = {}
        for r in rows:
            a = agg.setdefault(r["vehicle"], {"vehicle": r["vehicle"], "events": 0, "idle_min": 0.0, "fuel_gal": 0.0})
            a["events"] += 1
            a["idle_min"] = round(a["idle_min"] + r["minutes"], 1)
            a["fuel_gal"] = round(a["fuel_gal"] + (r["fuel_gal"] or 0), 2)
        return sorted(agg.values(), key=lambda a: -a["idle_min"])
    return rows


def cmd_safety(client: Client, args, tz) -> list[dict]:
    start, end = time_range(args, tz)
    tags = tag_ids(client, args.tag)
    ids = [v["id"] for v in pick_vehicles(client, args.vehicle, tags)] if args.vehicle else None
    rows = []
    for ev in client.paged("/fleet/safety-events", {"startTime": rfc3339(start), "endTime": rfc3339(end),
                                                     "vehicleIds": ids, "tagIds": tags}):
        loc = ev.get("location") or {}
        rows.append({"vehicle": (ev.get("vehicle") or {}).get("name", ""),
                     "driver": (ev.get("driver") or {}).get("name", ""),
                     "time": fmt_time(parse_rfc3339(ev.get("time")), tz),
                     "behavior": ", ".join(b.get("name") or b.get("label", "") for b in ev.get("behaviorLabels") or []),
                     "max_g": ev.get("maxAccelerationGForce", ""), "coaching": ev.get("coachingState", ""),
                     "latitude": loc.get("latitude"), "longitude": loc.get("longitude"), "id": ev.get("id")})
    if args.summary:
        agg: dict[tuple, int] = {}
        for r in rows:
            for b in (r["behavior"] or "unlabeled").split(", "):
                agg[(r["vehicle"], b)] = agg.get((r["vehicle"], b), 0) + 1
        return [{"vehicle": v, "behavior": b, "events": n}
                for (v, b), n in sorted(agg.items(), key=lambda kv: -kv[1])]
    return sorted(rows, key=lambda r: r["time"])


def cmd_track(client: Client, args, tz) -> list[dict]:
    start, end = time_range(args, tz)
    vehicles = pick_vehicles(client, args.vehicle)
    rows = []
    for s in client.paged("/fleet/vehicles/stats/history", {
            "types": "gps", "vehicleIds": [v["id"] for v in vehicles],
            "startTime": rfc3339(start), "endTime": rfc3339(end)}):
        for p in s.get("gps") or []:
            t = parse_rfc3339(p.get("time"))
            rows.append({"vehicle": s.get("name", ""), "time": fmt_time(t, tz),
                         "mph": round(p.get("speedMilesPerHour", 0) or 0),
                         "heading": p.get("headingDegrees", ""),
                         "location": (p.get("address") or {}).get("name")
                         or (p.get("reverseGeo") or {}).get("formattedLocation", ""),
                         "latitude": p.get("latitude"), "longitude": p.get("longitude"), "_t": t})
    rows.sort(key=lambda r: (r["vehicle"].lower(), r["_t"] or start))
    if args.moving:
        rows = [r for r in rows if r["mph"] > 0]
    return rows


def cmd_routes(client: Client, args, tz) -> list[dict]:
    start, end = time_range(args, tz)
    rows = []
    for r in client.paged("/fleet/routes", {"startTime": rfc3339(start), "endTime": rfc3339(end),
                                             "tagIds": tag_ids(client, args.tag)}, limit=512):
        stops = r.get("stops") or []
        done = sum(1 for s in stops if s.get("state") in ("arrived", "departed"))
        skipped = sum(1 for s in stops if s.get("state") == "skipped")
        rows.append({**r, "vehicle": (r.get("vehicle") or {}).get("name", ""),
                     "driver": (r.get("driver") or {}).get("name", ""),
                     "scheduled_start": fmt_time(parse_rfc3339(r.get("scheduledRouteStartTime")), tz),
                     "actual_start": fmt_time(parse_rfc3339(r.get("actualRouteStartTime")), tz),
                     "stops": len(stops), "done": done, "skipped": skipped})
    return rows


def cmd_get(client: Client, args, tz) -> Any:
    bad = [kv for kv in args.query or [] if "=" not in kv]
    if bad:
        raise SamsaraError(f"-q takes key=value, got {bad[0]!r}")
    query = dict(kv.split("=", 1) for kv in args.query or [])
    if args.all_pages:
        return client.paged(args.path, query)
    return client.get(args.path, query)


# --- output ----------------------------------------------------------------------

def emit(rows: Any, columns: list[str], args) -> None:
    if args.json or not isinstance(rows, list):
        clean = _strip_private(rows)
        json.dump(clean, sys.stdout, indent=2, default=str)
        print()
        if isinstance(rows, list):
            print(f"{len(rows)} rows", file=sys.stderr)
        return
    if args.all_columns and rows:
        columns = sorted({k for r in rows for k in r if not k.startswith("_")})
    flat = [{c: _cell(r.get(c)) for c in columns} for r in rows]
    if args.csv:
        w = csv.DictWriter(sys.stdout, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(flat)
    else:
        widths = {c: min(max([len(c)] + [len(f[c]) for f in flat]), 48) for c in columns}
        print("  ".join(c.ljust(widths[c]) for c in columns))
        print("  ".join("-" * widths[c] for c in columns))
        for f in flat:
            print("  ".join(f[c][:widths[c]].ljust(widths[c]) for c in columns))
    print(f"{len(rows)} rows", file=sys.stderr)


def _cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.5f}".rstrip("0").rstrip(".") if abs(v) < 1000 else f"{v:.1f}"
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=str)
    return str(v)


def _strip_private(obj: Any) -> Any:
    if isinstance(obj, list):
        return [_strip_private(o) for o in obj]
    if isinstance(obj, dict):
        return {k: _strip_private(v) for k, v in obj.items() if not k.startswith("_")}
    return obj


# --- CLI -------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="samsara.py", description=__doc__.split("\n\n")[0])
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="raw JSON (all fields)")
    common.add_argument("--csv", action="store_true", help="CSV of the table columns")
    common.add_argument("--all-columns", action="store_true", help="table/CSV with every field")
    common.add_argument("--tz", default=DEFAULT_TZ, help=f"display zone (default {DEFAULT_TZ})")
    common.add_argument("-v", "--verbose", action="store_true", help="print each request URL to stderr")

    rng = argparse.ArgumentParser(add_help=False)
    rng.add_argument("--start", help="first local day YYYY-MM-DD (default today)")
    rng.add_argument("--end", help="last local day YYYY-MM-DD, inclusive (default --start)")
    rng.add_argument("--hours", type=float, help="the last N hours instead of --start/--end")

    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("me", parents=[common], help="org the token belongs to (checks it is InfoWest)")
    s.set_defaults(fn=cmd_me, cols=["id", "name", "carrierSettings"])

    s = sub.add_parser("vehicles", parents=[common], help="vehicle list")
    s.add_argument("--tag", help="tag name substring or id (comma-separated)")
    s.set_defaults(fn=cmd_vehicles, cols=VEHICLE_COLUMNS)

    s = sub.add_parser("where", parents=[common], help="where each vehicle is now (GPS + engine state)")
    s.add_argument("--vehicle", help="name substring, id or VIN (comma-separated)")
    s.add_argument("--tag", help="tag name substring or id")
    s.add_argument("--stale-hours", type=float, help="only vehicles with no GPS fix in N hours")
    s.set_defaults(fn=cmd_where, cols=WHERE_COLUMNS)

    s = sub.add_parser("near", parents=[common], help=f"closest vehicles to LAT,LON now (fixes over {STALE_HOURS}h old rank last)")
    s.add_argument("point", help="LAT,LON")
    s.add_argument("--tag", help="tag name substring or id")
    s.add_argument("--limit", type=int, default=10)
    s.set_defaults(fn=cmd_near, cols=NEAR_COLUMNS)

    s = sub.add_parser("drivers", parents=[common], help="driver list")
    s.add_argument("--tag")
    s.add_argument("--deactivated", action="store_true", help="deactivated drivers instead of active")
    s.set_defaults(fn=cmd_drivers, cols=DRIVER_COLUMNS)

    s = sub.add_parser("tags", parents=[common], help="tags (groups) with member counts")
    s.set_defaults(fn=cmd_tags, cols=TAG_COLUMNS)

    s = sub.add_parser("addresses", parents=[common], help="addresses / geofences")
    s.add_argument("--tag")
    s.add_argument("--search", help="substring of name or address")
    s.set_defaults(fn=cmd_addresses, cols=ADDRESS_COLUMNS)

    s = sub.add_parser("trips", parents=[common, rng], help="trips per vehicle (miles, minutes, from/to)")
    s.add_argument("--vehicle")
    s.add_argument("--tag")
    s.add_argument("--summary", action="store_true", help="totals per vehicle")
    s.add_argument("--in-progress", action="store_true", help="include trips still under way")
    s.set_defaults(fn=cmd_trips, cols=TRIP_COLUMNS, summary_cols=TRIP_SUMMARY)

    s = sub.add_parser("idling", parents=[common, rng], help="idling events (2+ minutes), with fuel used")
    s.add_argument("--vehicle")
    s.add_argument("--tag")
    s.add_argument("--min-minutes", type=float, help="only idles at least this long (min 2)")
    s.add_argument("--summary", action="store_true", help="totals per vehicle")
    s.set_defaults(fn=cmd_idling, cols=IDLE_COLUMNS, summary_cols=IDLE_SUMMARY)

    s = sub.add_parser("safety", parents=[common, rng], help="safety events (harsh braking, speeding, ...)")
    s.add_argument("--vehicle")
    s.add_argument("--tag")
    s.add_argument("--summary", action="store_true", help="counts per vehicle and behavior")
    s.set_defaults(fn=cmd_safety, cols=SAFETY_COLUMNS, summary_cols=["vehicle", "behavior", "events"])

    s = sub.add_parser("track", parents=[common, rng], help="GPS breadcrumbs for a vehicle")
    s.add_argument("vehicle", help="name substring, id or VIN")
    s.add_argument("--moving", action="store_true", help="only points with speed > 0")
    s.set_defaults(fn=cmd_track, cols=TRACK_COLUMNS)

    s = sub.add_parser("routes", parents=[common, rng], help="dispatch routes in the range")
    s.add_argument("--tag")
    s.set_defaults(fn=cmd_routes, cols=ROUTE_COLUMNS)

    s = sub.add_parser("get", parents=[common], help="raw GET (read-only); prints JSON")
    s.add_argument("path", help="e.g. /fleet/vehicles/stats")
    s.add_argument("-q", "--query", action="append", help="key=value (repeatable)")
    s.add_argument("--all-pages", action="store_true", help="follow pagination, return data rows")
    s.set_defaults(fn=cmd_get, cols=[])
    return p


def main(argv: list[str] | None = None) -> int:
    _load_infowest_env()
    args = build_parser().parse_args(argv)
    token = os.environ.get(ENV_TOKEN)
    if not token:
        print(f"error: set {ENV_TOKEN} (in ~/.config/infowest/.env or the environment)", file=sys.stderr)
        return 2
    try:
        tz: Any = ZoneInfo(args.tz)
    except Exception:  # unknown zone, or no tz database (Windows without the tzdata package)
        if args.tz != DEFAULT_TZ:
            print(f"error: unknown time zone {args.tz!r} (or no tz database: pip install tzdata)",
                  file=sys.stderr)
            return 2
        print(f"warning: {DEFAULT_TZ} unavailable (pip install tzdata); days and times are UTC",
              file=sys.stderr)
        tz = timezone.utc
    client = Client(os.environ.get(ENV_URL) or DEFAULT_URL, token, verbose=args.verbose)
    try:
        rows = args.fn(client, args, tz)
    except SamsaraError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    cols = args.summary_cols if getattr(args, "summary", False) else args.cols
    if args.cmd == "get":
        args.json = True
    emit(rows, cols, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
