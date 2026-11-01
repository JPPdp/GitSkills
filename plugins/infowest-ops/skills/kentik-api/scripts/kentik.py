#!/usr/bin/env python3
"""Read-only CLI for the Kentik API: flow queries, alerts, DDoS mitigations.

Two API generations share one credential pair:
  V5 REST  https://api.kentik.com/api/v5   flow queries (topXdata), devices,
                                          interfaces, sites, saved filters,
                                          custom dimensions, legacy alarms
  V6       https://grpc.api.kentik.com    alerting v202505: alerts,
                                          mitigations, policies
Auth is the X-CH-Auth-Email / X-CH-Auth-API-Token header pair, read from
KENTIK_API_EMAIL / KENTIK_API_TOKEN (the same names the Kentik AI Advisor MCP
uses). Vars may live in ~/.config/infowest/.env (shared InfoWest env file).
The token is never printed or logged.

Read-only by construction: Kentik's list and query RPCs are POSTs, so instead
of gating on the HTTP verb every non-GET request must match READ_ONLY_POSTS.
Acks, manual mitigations, RTBH announcements and policy edits can't be sent
from here.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

REGIONS = {
    "us": ("https://api.kentik.com/api/v5", "https://grpc.api.kentik.com"),
    "eu": ("https://api.kentik.eu/api/v5", "https://grpc.api.kentik.eu"),
}
ALERTING = "/v202505"

# The only non-GET calls this CLI may make. All are reads despite the verb.
# Matched against the whole URL path, so no prefix or suffix can sneak in.
READ_ONLY_POSTS = (
    r"^/api/(next/)?v5/query/topXdata$",
    r"^/v202505/alerts$",
    r"^/v202505/policies/list$",
    r"^/v202505/suppressions/list$",
    r"^/v202505/alerts/silence/list$",
    r"^/v202505/alerts/ack/auto/list$",
)

# metric -> outsort name pattern for Kentik's auto-generated aggregates.
OUTSORT = {
    "bytes": "{agg}_bits_per_sec",
    "in_bytes": "{agg}_in_bits_per_sec",
    "out_bytes": "{agg}_out_bits_per_sec",
    "packets": "{agg}_pkts_per_sec",
    "in_packets": "{agg}_in_pkts_per_sec",
    "out_packets": "{agg}_out_pkts_per_sec",
    "fps": "{agg}_flows_per_sec",
}
SORT_AGG = {"avg": "avg", "p95": "p95th", "max": "max"}
# metric -> KDE column for explicit aggregates. Kentik only returns timeSeries
# when the query sends aggregates with "raw": true; its auto-generated ones
# come back with an empty timeSeries (live-verified 2026-10-09).
SERIES_COLUMNS = {
    "bytes": "f_sum_both_bytes",
    "in_bytes": "f_sum_in_bytes",
    "out_bytes": "f_sum_out_bytes",
    "packets": "f_sum_both_pkts",
    "in_packets": "f_sum_in_pkts",
    "out_packets": "f_sum_out_pkts",
}
SEVERITIES = ["minor", "warning", "major", "severe", "critical"]
RETRY_STATUSES = (429, 502, 503, 504)

# Compared against keys lowercased with underscores removed, so snake_case and
# camelCase (authKey, privateKey) both match. Not bare "key"/"priv": alert_key
# and PrivacyProtocol are harmless.
_SECRET_KEY_HINTS = ("community", "password", "passphrase", "secret", "privkey",
                     "privatekey", "authkey", "token", "md5")


class KentikError(Exception):
    """A user-facing error with an already-readable message."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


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


# --- HTTP ---------------------------------------------------------------------


def _credentials() -> tuple[str, str]:
    email = os.environ.get("KENTIK_API_EMAIL", "").strip()
    token = os.environ.get("KENTIK_API_TOKEN", "").strip()
    if not email or not token:
        raise KentikError("KENTIK_API_EMAIL and KENTIK_API_TOKEN must be set. Export them or "
                          "add them to ~/.config/infowest/.env (see .env.sample).")
    return email, token


def request(method: str, url: str, *, query: dict[str, Any] | None = None,
            body: Any = None, timeout: int = 120) -> Any:
    """Make one API call and return parsed JSON (or None for an empty body).

    Refuses any non-GET outside READ_ONLY_POSTS. Retries 429/502/503/504 with
    backoff: Kentik rate-limits per org, and admin APIs allow only one request
    in flight, so callers stay serial.
    """
    # urlsplit, not urlparse: urlparse would split ";params" off the path.
    path = urllib.parse.urlsplit(url).path
    if method != "GET" and not any(re.fullmatch(p, path) for p in READ_ONLY_POSTS):
        raise KentikError(f"refusing {method} {path}: this CLI is read-only and that call is "
                          f"not on its allow-list of read RPCs.")
    if query:
        url += "?" + urllib.parse.urlencode(query, doseq=True)
    email, token = _credentials()
    headers = {"X-CH-Auth-Email": email, "X-CH-Auth-API-Token": token,
               "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"

    delay = 2.0
    for attempt in range(4):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                return json.loads(raw) if raw.strip() else None
        except urllib.error.HTTPError as exc:
            status = exc.code
            detail = exc.read().decode(errors="replace").strip()[:500]
            if status in RETRY_STATUSES and attempt < 3:
                wait = exc.headers.get("Retry-After")
                time.sleep(min(float(wait), 60.0) if wait and wait.isdigit() else delay)
                delay *= 2
                continue
            if status in (401, 403):
                raise KentikError(
                    f"{status} for {path}: check KENTIK_API_EMAIL/KENTIK_API_TOKEN, that the "
                    f"user's role can read this API, and that this machine's public IP is on "
                    f"Kentik's API allow-list (Settings > Access Control). Body: {detail}",
                    status) from exc
            if status == 429:
                raise KentikError("429 rate limited after retries: Kentik limits the whole org "
                                  "(query API ~100/min, 1500/hour). Wait and retry.", status) from exc
            raise KentikError(f"{status} for {method} {path}: {detail or exc.reason}",
                              status) from exc
        except OSError as exc:  # URLError, TimeoutError, connection resets
            raise KentikError(f"network error reaching {url}: "
                              f"{getattr(exc, 'reason', None) or exc}") from exc
        except json.JSONDecodeError as exc:
            raise KentikError(f"non-JSON response from {path}") from exc
    raise KentikError("unreachable")  # pragma: no cover


def v5(args: argparse.Namespace, path: str) -> str:
    return REGIONS[args.region][0] + path


def v6(args: argparse.Namespace, path: str) -> str:
    return REGIONS[args.region][1] + path


# --- time helpers -------------------------------------------------------------

_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}


def parse_duration(text: str) -> int:
    """'90s' / '15m' / '6h' / '7d' / '2w' / bare seconds -> seconds."""
    text = text.strip().lower()
    if text.isdigit():
        return int(text)
    if len(text) >= 2 and text[-1] in _UNIT_SECONDS and text[:-1].isdigit():
        return int(text[:-1]) * _UNIT_SECONDS[text[-1]]
    raise KentikError(f"bad duration '{text}': use e.g. 30m, 6h, 7d.")


def parse_time(text: str) -> datetime:
    """ISO-ish time -> aware UTC datetime. Naive input is taken as UTC."""
    if text.strip().lower() == "now":
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise KentikError(f"bad time '{text}': use 'YYYY-MM-DD HH:MM' (UTC) or ISO-8601 "
                          f"with an offset, e.g. 2026-10-08T08:00-06:00.") from exc
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def window(args: argparse.Namespace, default: str) -> tuple[datetime, datetime]:
    """Resolve --since or --start/--end into a UTC (start, end) pair."""
    if args.end and not args.start:
        raise KentikError("--end needs --start; for a window ending now use --since.")
    if args.since and args.start:
        raise KentikError("use --since or --start/--end, not both.")
    if args.start:
        start = parse_time(args.start)
        end = parse_time(args.end) if args.end else datetime.now(timezone.utc)
    else:
        seconds = parse_duration(args.since or default)
        if seconds <= 0:
            raise KentikError("--since must be a positive duration, e.g. 30m, 6h, 7d.")
        end = datetime.now(timezone.utc)
        start = end - timedelta(seconds=seconds)
    if end <= start:
        raise KentikError("--end must be later than --start.")
    return start, end


def rfc3339(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# --- output helpers -----------------------------------------------------------


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, separators=(",", ":"))
    return str(value)


def emit(data: Any, args: argparse.Namespace) -> None:
    """Print rows as a table (default), CSV (--csv) or JSON (--json)."""
    if args.json:
        print(json.dumps(data, indent=2))
    elif args.csv:
        rows = data if isinstance(data, list) else [data]
        cols = _columns(rows)
        writer = csv.DictWriter(sys.stdout, fieldnames=cols)
        writer.writeheader()
        for row in rows:
            writer.writerow({c: _cell(row.get(c)) for c in cols})
    elif isinstance(data, list):
        print_table(data)
    else:
        print(json.dumps(data, indent=2))


def _columns(rows: list[dict[str, Any]]) -> list[str]:
    cols: list[str] = []
    for row in rows:
        for key in row:
            if key not in cols:
                cols.append(key)
    return cols


def print_table(rows: list[dict[str, Any]]) -> None:
    if not rows:
        print("(no rows)")
        return
    cols = _columns(rows)
    cells = [[_cell(r.get(c)) for c in cols] for r in rows]
    widths = [min(60, max(len(c), *(len(row[i]) for row in cells))) for i, c in enumerate(cols)]
    print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
    print("  ".join("-" * w for w in widths))
    for row in cells:
        print("  ".join(v[:w].ljust(w) for v, w in zip(row, widths)))
    print(f"\n({len(rows)} rows)")


def human_rate(value: Any, unit: str) -> Any:
    """1234567 -> '1.23 Mbps' for table output; leaves non-numbers alone."""
    if not isinstance(value, (int, float)):
        return value
    for scale, prefix in ((1e12, "T"), (1e9, "G"), (1e6, "M"), (1e3, "k")):
        if abs(value) >= scale:
            return f"{value / scale:.2f} {prefix}{unit}"
    return f"{value:.0f} {unit}"


def redact_secrets(value: Any) -> Any:
    """Mask credential-looking keys (device records carry SNMP communities,
    SNMPv3 passphrases and BGP passwords)."""
    if isinstance(value, dict):
        return {k: ("<redacted>" if any(h in k.lower().replace("_", "") for h in _SECRET_KEY_HINTS)
                    and v not in (None, "") else redact_secrets(v))
                for k, v in value.items()}
    if isinstance(value, list):
        return [redact_secrets(v) for v in value]
    return value


def extract_list(payload: Any) -> list[dict[str, Any]]:
    """Find the record list in a response: a bare list, or the first list value."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for value in payload.values():
            if isinstance(value, list):
                return value
    return []


def strip_enum(value: Any, *prefixes: str) -> Any:
    if isinstance(value, str):
        for prefix in prefixes:
            if value.startswith(prefix):
                return value[len(prefix):].lower()
    return value


# --- inventory (V5) -----------------------------------------------------------


def get_devices(args: argparse.Namespace) -> list[dict[str, Any]]:
    return redact_secrets((request("GET", v5(args, "/devices")) or {}).get("devices", []))


def resolve_device_id(args: argparse.Namespace, name_or_id: str) -> str:
    if name_or_id.isdigit():
        return name_or_id
    for dev in get_devices(args):
        if str(dev.get("device_name", "")).lower() == name_or_id.lower():
            return str(dev["id"])
    raise KentikError(f"no Kentik device named '{name_or_id}' (run `devices` for exact names).")


def cmd_devices(args: argparse.Namespace) -> None:
    devices = get_devices(args)
    if args.json:
        emit(devices, args)
        return
    emit([{
        "id": d.get("id"),
        "device_name": d.get("device_name"),
        "type": d.get("device_subtype") or d.get("device_type"),
        "site": (d.get("site") or {}).get("site_name"),
        "sample_rate": d.get("device_sample_rate"),
        "flow_type": d.get("device_flow_type"),
        "labels": ",".join(str(lb.get("name")) for lb in d.get("labels") or []),
        "status": d.get("device_status"),
    } for d in devices], args)


def cmd_interfaces(args: argparse.Namespace) -> None:
    device_id = resolve_device_id(args, args.device)
    rows = request("GET", v5(args, f"/device/{device_id}/interfaces")) or []
    if args.external:
        rows = [r for r in rows if str(r.get("network_boundary", "")).lower() == "external"]
    if args.type:
        rows = [r for r in rows if str(r.get("connectivity_type", "")).lower() == args.type.lower()]
    if args.json:
        emit(rows, args)
        return
    emit([{
        "snmp_id": r.get("snmp_id"),
        "snmp_alias": r.get("snmp_alias"),
        "description": r.get("interface_description"),
        "speed_mbps": r.get("snmp_speed"),
        "connectivity": r.get("connectivity_type"),
        "boundary": r.get("network_boundary"),
        "provider": r.get("provider"),
    } for r in rows], args)


def cmd_sites(args: argparse.Namespace) -> None:
    sites = (request("GET", v5(args, "/sites")) or {}).get("sites", [])
    emit(sites if args.json else
         [{"id": s.get("id"), "site_name": s.get("site_name")} for s in sites], args)


def cmd_saved_filters(args: argparse.Namespace) -> None:
    rows = extract_list(request("GET", v5(args, "/saved-filters/custom")))
    emit(rows if args.json else
         [{"id": r.get("id"), "filter_name": r.get("filter_name"),
           "description": r.get("filter_description")} for r in rows], args)


def cmd_custom_dimensions(args: argparse.Namespace) -> None:
    rows = (request("GET", v5(args, "/customdimensions")) or {}).get("customDimensions", [])
    emit(rows if args.json else
         [{"id": r.get("id"), "name": r.get("name"), "display_name": r.get("display_name"),
           "type": r.get("type")} for r in rows], args)


# --- flow queries (V5 topXdata) ---------------------------------------------


# Kentik's inet_* filter fields reject =, <>, << and ~ with a 400 ("does not support the
# operator"); only ILIKE / NOT ILIKE work, and a bare address must carry its prefix length.
INET_OPS = {"=": "ILIKE", "<>": "NOT ILIKE", "!=": "NOT ILIKE"}


def _filter_triple(field: str, op: str, value: str) -> dict[str, str]:
    if field.startswith("inet_"):
        op = INET_OPS.get(op, op).upper()
        if op not in ("ILIKE", "NOT ILIKE"):
            raise KentikError(f"{field} accepts only =, <>, ILIKE or NOT ILIKE (= and <> are "
                              f"sent as ILIKE / NOT ILIKE), not '{op}'.")
        if "/" not in value and "%" not in value:
            value += "/128" if ":" in value else "/32"
    return {"filterField": field, "operator": op, "filterValue": value}


def _filter_group(triples: list[list[str]], negate: bool) -> dict[str, Any]:
    return {"connector": "All", "not": negate,
            "filters": [_filter_triple(f, op, v) for f, op, v in triples]}


def build_top_body(args: argparse.Namespace) -> dict[str, Any]:
    """Build a topXdata request from CLI flags (see references/query-api.md)."""
    if args.outsort:
        outsort = args.outsort
    elif args.metric in OUTSORT:
        outsort = OUTSORT[args.metric].format(agg=SORT_AGG[args.sort])
    else:
        raise KentikError(f"metric '{args.metric}' has no default sort column; pass --outsort "
                          f"(names in references/query-api.md).")
    limit = max(1, args.limit)
    if limit > 250:
        print(f"warning: Kentik returns at most 250 rows (depth); -n {limit} gives 250.",
              file=sys.stderr)
    if getattr(args, "series", False) and limit > 40:
        print("warning: only the top 40 rows (topx) carry a time series.", file=sys.stderr)
    query: dict[str, Any] = {
        "metric": args.metric,
        "dimension": args.dimension or ["Traffic"],
        "topx": min(limit, 40),
        "depth": max(25, min(250, limit)),
        "outsort": outsort,
        "fastData": args.resolution.capitalize(),
        "hostname_lookup": args.hostnames,
        "time_format": "UTC",
        "device_name": args.device or [],
        "all_selected": not args.device,
        "saved_filters": [{"filter_id": int(i), "is_not": False} for i in args.saved_filter or []],
        "matrixBy": [],
        "descriptor": "",
        "query_title": "",
    }
    start, end = window(args, "1h")
    if args.start:
        # lookback_seconds must be 0 or it silently overrides explicit times.
        query.update(lookback_seconds=0,
                     starting_time=start.strftime("%Y-%m-%d %H:%M:00"),
                     ending_time=end.strftime("%Y-%m-%d %H:%M:00"))
    else:
        query.update(lookback_seconds=int((end - start).total_seconds()),
                     starting_time=None, ending_time=None)
    if getattr(args, "series", False):
        if args.metric not in SERIES_COLUMNS:
            raise KentikError(f"--series supports metrics {', '.join(SERIES_COLUMNS)}; for "
                              f"'{args.metric}' build the query in Data Explorer and use --body.")
        column, name = SERIES_COLUMNS[args.metric], OUTSORT[args.metric]
        query["aggregates"] = [
            {"name": name.format(agg="avg"), "column": column, "fn": "average", "raw": True,
             "sample_rate": 1},
            {"name": name.format(agg="p95th"), "column": column, "fn": "percentile", "rank": 95,
             "raw": True, "sample_rate": 1},
            {"name": name.format(agg="max"), "column": column, "fn": "max", "raw": True,
             "sample_rate": 1},
        ]
    groups = []
    if args.filter:
        groups.append(_filter_group(args.filter, False))
    if args.exclude:
        groups.append(_filter_group(args.exclude, True))
    if groups:
        query["filters_obj"] = {"connector": "All", "filterGroups": groups}
    return {"queries": [{"query": query, "bucket": "Left +Y Axis", "bucketIndex": 0,
                         "isOverlay": False}]}


def run_topx(args: argparse.Namespace, body: dict[str, Any]) -> dict[str, Any]:
    """POST topXdata. The SDKs use /api/v5, the KB /api/next/v5; try both."""
    try:
        payload = request("POST", v5(args, "/query/topXdata"), body=body)
    except KentikError as exc:
        if exc.status != 404:
            raise
        payload = request("POST", v5(args, "/query/topXdata").replace("/api/v5", "/api/next/v5"),
                          body=body)
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise KentikError(f"unexpected topXdata response: {json.dumps(payload)[:500]}")
    return payload


def _rate_unit(name: str) -> str | None:
    if name.endswith("bits_per_sec"):
        return "bps"
    if name.endswith("pkts_per_sec"):
        return "pps"
    if name.endswith("flows_per_sec"):
        return "fps"
    return None


def topx_rows(payload: dict[str, Any], limit: int, human: bool) -> list[dict[str, Any]]:
    data = (payload["results"][0].get("data") or []) if payload["results"] else []
    if len(data) > limit:
        # A --body query can ask for more rows than -n shows; say so rather than trim silently.
        print(f"warning: showing {limit} of {len(data)} rows (raise -n to see more)", file=sys.stderr)
    rows = []
    for row in data[:limit]:
        out: dict[str, Any] = {"key": row.get("key")}
        for name, value in row.items():
            if name in ("key", "timeSeries"):
                continue
            unit = _rate_unit(name)
            out[name] = human_rate(value, unit) if human and unit else value
        rows.append(out)
    return rows


def series_rows(payload: dict[str, Any], human: bool) -> list[dict[str, Any]]:
    """Flatten timeSeries into long rows: key, series, time_utc, value.

    Kentik can repeat a point, so de-duplicate per (key, series, ts). Only the
    top `topx` rows carry series. The last point may be a partial bucket.
    """
    data = (payload["results"][0].get("data") or []) if payload["results"] else []
    rows = []
    for row in data:
        for series, body in (row.get("timeSeries") or {}).items():
            seen = set()
            for point in (body or {}).get("flow") or []:
                ts_ms, value = point[0], point[1]
                if ts_ms in seen:
                    continue
                seen.add(ts_ms)
                unit = _rate_unit(series)
                rows.append({
                    "key": row.get("key"),
                    "series": series,
                    "time_utc": rfc3339(datetime.fromtimestamp(ts_ms / 1000, timezone.utc)),
                    "value": human_rate(value, unit) if human and unit else value,
                    "period_s": point[2] if len(point) > 2 else None,
                })
    return rows


def load_body(path: str) -> Any:
    """Read a --body JSON file."""
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except OSError as exc:
        raise KentikError(f"can't read --body file '{path}': {exc.strerror or exc}") from exc
    except json.JSONDecodeError as exc:
        raise KentikError(f"--body file '{path}' is not valid JSON: {exc}") from exc


def cmd_top(args: argparse.Namespace) -> None:
    if args.body:
        body = load_body(args.body)
    else:
        body = build_top_body(args)
    if args.show_body:
        print(json.dumps(body, indent=2))
        return
    payload = run_topx(args, body)
    if args.json:
        emit(payload, args)
        return
    human = not args.csv
    emit(series_rows(payload, human) if args.series else topx_rows(payload, args.limit, human),
         args)


# --- alerting (V6 v202505) ----------------------------------------------------


def list_policies(args: argparse.Namespace) -> list[dict[str, Any]]:
    """All alert policies. The list is paginated (default page ~30 rows).

    A short page isn't the end (the server may cap the page size); only an
    empty page or reaching totalCount is. totalCount is omitted when zero.
    """
    policies: list[dict[str, Any]] = []
    while True:
        body = {"pagination": {"limit": 100, "offset": len(policies), "includeTotalCount": True}}
        payload = request("POST", v6(args, f"{ALERTING}/policies/list"), body=body) or {}
        batch = payload.get("policies") or []
        policies.extend(batch)
        total = (payload.get("pagination") or {}).get("totalCount")
        if not batch or (total is not None and len(policies) >= int(total)):
            return policies


def policy_names(args: argparse.Namespace) -> dict[str, str]:
    """id -> name map for alert rows. A policy's id lives at source.id."""
    try:
        policies = list_policies(args)
    except KentikError as exc:
        print(f"warning: couldn't load policy names ({exc})", file=sys.stderr)
        return {}
    return {str((p.get("source") or {}).get("id")): p.get("name") for p in policies}


def cmd_policies(args: argparse.Namespace) -> None:
    policies = list_policies(args)
    emit(policies if args.json else [{
        "id": (p.get("source") or {}).get("id"),
        "type": strip_enum((p.get("source") or {}).get("policyType"), "POLICY_TYPE_"),
        "name": p.get("name"),
        "enabled": p.get("enabled"),
        "modified": p.get("modifiedAt"),
        "description": p.get("description"),
    } for p in policies], args)


def _key_details(details: dict[str, Any]) -> str:
    parts = []
    for dim, value in (details or {}).items():
        if isinstance(value, dict):
            label = ((value.get("device") or {}).get("name")
                     or (value.get("interface") or {}).get("snmpAlias")
                     or (value.get("interface") or {}).get("description")
                     or (value.get("site") or {}).get("name")
                     or value.get("extendedValue") or "")
        else:
            label = value
        parts.append(f"{dim}={label}")
    return "; ".join(parts)


def flatten_alert(alert: dict[str, Any], names: dict[str, str]) -> dict[str, Any]:
    source = alert.get("source") or {}
    flow = alert.get("flow") or {}
    return {
        "id": alert.get("id"),
        "severity": strip_enum(alert.get("severity"), "SEVERITY_"),
        "state": strip_enum(alert.get("state"), "ALERT_STATE_"),
        "policy": names.get(str(source.get("id"))) or source.get("id"),
        "policy_type": strip_enum(source.get("policyType"), "POLICY_TYPE_"),
        "started": alert.get("startTimeAt"),
        "ended": alert.get("endTimeAt"),
        "key": _key_details(flow.get("alertKeyDetails")),
        "metrics": ", ".join(f"{m.get('name')}={m.get('value')}"
                             for m in flow.get("metricValues") or []),
        "baseline": flow.get("baselineValue"),
        "mitigation": alert.get("mitigationId"),
        "ack": strip_enum((alert.get("acknowledgement") or {}).get("state"),
                          "ALERT_ACKNOWLEDGEMENT_"),
    }


def _warn_capped(limit: int) -> None:
    print(f"warning: stopped at {limit} rows; more may exist (raise -n/--limit)", file=sys.stderr)


def cmd_alerts(args: argparse.Namespace) -> None:
    start, end = window(args, "24h")
    filters: dict[str, Any] = {"activeAt": {"start": rfc3339(start), "end": rfc3339(end)}}
    # Kentik answers states=[ALERT_STATE_ACTIVE] with a 400 "backend request
    # error" (CLEAR works; seen 2026-10-09), so active is filtered client-side.
    if args.state == "clear":
        filters["states"] = ["ALERT_STATE_CLEAR"]
    if args.severity:
        filters["severities"] = [f"SEVERITY_{s.upper()}" for s in args.severity]
    if args.search:
        filters["contextSearch"] = args.search
    alerts: list[dict[str, Any]] = []
    fetched = 0
    exhausted = False
    while fetched < 5000 and len(alerts) < args.limit:
        body = {"pagination": {"limit": 100, "offset": fetched, "includeTotalCount": True},
                "sorting": {"fields": [{"by": "BY_START_TIME", "order": "ORDER_DESCENDING"}]},
                "filters": filters}
        payload = request("POST", v6(args, f"{ALERTING}/alerts"), body=body) or {}
        batch = payload.get("alerts") or []
        fetched += len(batch)
        if args.state == "active":
            batch = [a for a in batch if a.get("state") == "ALERT_STATE_ACTIVE"]
        alerts.extend(batch)
        total = (payload.get("pagination") or {}).get("totalCount")
        if not payload.get("alerts") or (total is not None and fetched >= int(total)):
            exhausted = True
            break
    if len(alerts) > args.limit or (not exhausted and len(alerts) == args.limit):
        _warn_capped(args.limit)
    elif not exhausted:
        # --state active filters client-side, so later pages may hold more.
        print(f"warning: stopped scanning at {fetched} alerts ({len(alerts)} matched); more may "
              f"exist (narrow --since)", file=sys.stderr)
    alerts = alerts[:args.limit]
    if args.json:
        emit(alerts, args)
        return
    names = policy_names(args) if alerts else {}
    emit([flatten_alert(a, names) for a in alerts], args)


def cmd_alert(args: argparse.Namespace) -> None:
    emit(request("GET", v6(args, f"{ALERTING}/alerts/{urllib.parse.quote(args.id, safe='')}")),
         args)


def flatten_mitigation(m: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": m.get("id"),
        "type": m.get("type"),
        "target": m.get("target"),
        "state": strip_enum(m.get("currentState"), "MITIGATION_STATE_"),
        "platform": m.get("platformId"),
        "method": m.get("methodId"),
        "started": m.get("startTimeAt"),
        "ended": m.get("endTimeAt"),
        "alarms": ",".join(str(a) for a in m.get("alarmIds") or []),
        "comment": m.get("comment"),
    }


# From kentik/api-schema-public mitigation.proto. The list endpoint hides ARCHIVED (where
# every auto mitigation ends up) unless filters.states names it, so send them all by default.
MITIGATION_STATES = [
    "ACK_REQUIRED", "ARCHIVED", "CLEARING", "CLEARING_FAIL", "END_GRACE", "END_WAIT",
    "MANUAL_CLEAR", "MANUAL_CLEARING", "MANUAL_CLEARING_FAIL", "MANUAL_MITIGATING",
    "MANUAL_STARTING", "MANUAL_STARTING_FAIL", "MITIGATING", "STARTING", "STARTING_FAIL",
    "START_WAIT",
]


def cmd_mitigations(args: argparse.Namespace) -> None:
    states = [s.upper().removeprefix("MITIGATION_STATE_") for s in args.state or []]
    bad = [s for s in states if s not in MITIGATION_STATES]
    if bad:
        raise KentikError(f"unknown mitigation state(s) {', '.join(bad)}; valid: "
                          f"{', '.join(s.lower() for s in MITIGATION_STATES)}.")
    # Omitting createdAt does not mean "all time": the server then applies a short default
    # window. A state query ("what is blackholed now?") gets the longest window Kentik
    # allows (just under 90 days); a mitigation created before that can't be listed at all.
    default = "89d" if states and not (args.since or args.start) else "7d"
    start, end = window(args, default)
    rows: list[dict[str, Any]] = []
    page = min(100, args.limit)
    exhausted = False
    while len(rows) < args.limit:
        query: dict[str, Any] = {"pagination.limit": page, "pagination.offset": len(rows)}
        query.update({"filters.createdAt.start": rfc3339(start),
                      "filters.createdAt.end": rfc3339(end),
                      "filters.states": [f"MITIGATION_STATE_{s}"
                                         for s in states or MITIGATION_STATES]})
        payload = request("GET", v6(args, f"{ALERTING}/mitigations"), query=query)
        batch = extract_list(payload)
        rows.extend(batch)
        # Same rule as list_policies: a short page may just be a server cap.
        total = ((payload if isinstance(payload, dict) else {}).get("pagination") or {}).get("totalCount")
        if not batch or (total is not None and len(rows) >= int(total)):
            exhausted = True
            break
    if len(rows) > args.limit or not exhausted:
        _warn_capped(args.limit)
    rows = rows[:args.limit]
    emit(rows if args.json else [flatten_mitigation(m) for m in rows], args)


def _scalars(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in r.items() if not isinstance(v, (dict, list))} for r in rows]


def cmd_v6_list(args: argparse.Namespace, method: str, path: str) -> None:
    payload = request(method, v6(args, path), body={} if method == "POST" else None)
    rows = redact_secrets(extract_list(payload))
    emit(rows if args.json else _scalars(rows), args)


def cmd_v5_alarms(args: argparse.Namespace) -> None:
    """Legacy V5 alarms / alarm history (fallback if V6 alerting is denied)."""
    start, end = window(args, "24h")
    query = {"startTime": start.strftime("%Y-%m-%dT%H:%M:%S"),
             "endTime": end.strftime("%Y-%m-%dT%H:%M:%S"),
             "filterBy": "None", "filterVal": "", "showMitigations": 1, "showAlarms": 1,
             "showMatches": 0, "learningMode": 0}
    path = "/alerts-active/alerts-history" if args.history else "/alerts-active/alarms"
    if args.history:
        query["sortOrder"] = "None"
    rows = extract_list(request("GET", v5(args, path), query=query))
    if args.json:
        emit(rows, args)
        return
    emit([{
        "alarm_id": r.get("alarm_id"),
        "state": r.get("new_alarm_state") or r.get("alarm_state"),
        "severity": r.get("alert_severity"),
        "policy": r.get("policy_name"),
        "dimension": r.get("alert_dimension"),
        "key": r.get("alert_key"),
        "value": r.get("alert_value"),
        "baseline": r.get("alert_baseline"),
        "start": r.get("alarm_start") or r.get("alarm_start_time"),
        # "0000-00-00 00:00:00" means still active.
        "end": None if str(r.get("alarm_end", "")).startswith("0000") else r.get("alarm_end"),
        "mitigation": r.get("mitigation_id"),
    } for r in rows], args)


def cmd_raw(args: argparse.Namespace) -> None:
    """Escape hatch for read endpoints the CLI doesn't wrap."""
    path = args.path if args.path.startswith("/") else "/" + args.path
    if path.startswith("/api/"):
        url = REGIONS[args.region][0].rsplit("/api/v5", 1)[0] + path
    elif re.match(r"/v20\d{4}|/[a-z_]+/v20\d{4}", path):
        url = v6(args, path)
    else:
        url = v5(args, path)
    body = load_body(args.body) if args.body else None
    emit(redact_secrets(request(args.method, url, body=body)), args)


# --- argparse -----------------------------------------------------------------


def _window_args(p: argparse.ArgumentParser, default: str) -> None:
    p.add_argument("--since", help=f"Relative window ending now, e.g. 30m, 6h, 7d (default {default}).")
    p.add_argument("--start", help="Window start: 'YYYY-MM-DD HH:MM' (UTC) or ISO-8601 with offset.")
    p.add_argument("--end", help="Window end (default now). Same formats as --start.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kentik", description="Read-only Kentik API client.")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--region", choices=sorted(REGIONS),
                        default=os.environ.get("KENTIK_REGION", "us").lower(),
                        help="Kentik cluster (default us, or $KENTIK_REGION).")
    fmt = common.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="Raw JSON from the API.")
    fmt.add_argument("--csv", action="store_true", help="CSV (raw numbers, spreadsheet-ready).")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("devices", parents=[common], help="Flow/SNMP devices (secrets redacted).")
    p = sub.add_parser("interfaces", parents=[common],
                       help="Interfaces of one device, with connectivity type and provider.")
    p.add_argument("device", help="Device name (exact, case-insensitive) or numeric id.")
    p.add_argument("--external", action="store_true", help="Only network_boundary=external.")
    p.add_argument("--type", help="Only this connectivity_type, e.g. transit, ix, free_pni.")
    sub.add_parser("sites", parents=[common], help="Sites.")
    sub.add_parser("saved-filters", parents=[common], help="Company saved filters (ids for --saved-filter).")
    sub.add_parser("custom-dimensions", parents=[common], help="Custom dimensions (c_* names).")

    p = sub.add_parser("top", parents=[common], help="Top-N flow query (topXdata).")
    p.add_argument("-d", "--dimension", action="append",
                   help="Group-by dimension, repeatable: AS_src, AS_dst, InterfaceID_src, "
                        "i_device_site_name, i_dst_connect_type_name, Port_dst, IP_dst, ... "
                        "Default Traffic (total).")
    p.add_argument("-m", "--metric", default="bytes",
                   help="bytes (default, reported as bits/s), in_bytes, out_bytes, packets, "
                        "fps, unique_src_ip, ...")
    p.add_argument("--sort", choices=sorted(SORT_AGG), default="avg",
                   help="Rank by avg, p95 or max rate (default avg).")
    p.add_argument("--outsort", help="Explicit outsort aggregate name (overrides --sort).")
    p.add_argument("-n", "--limit", type=int, default=10,
                   help="Rows to return (default 10, max 250; --series covers the top 40).")
    p.add_argument("--device", action="append",
                   help="Restrict to a device name (repeatable). Default: all devices.")
    p.add_argument("--filter", nargs=3, action="append", metavar=("FIELD", "OP", "VALUE"),
                   help="Include filter, ANDed, e.g. --filter i_dst_connect_type_name = transit. "
                        "OP: = <> ILIKE 'NOT ILIKE' ~ !~ > <.")
    p.add_argument("--exclude", nargs=3, action="append", metavar=("FIELD", "OP", "VALUE"),
                   help="Exclude traffic matching all of these.")
    p.add_argument("--saved-filter", action="append", help="Saved filter id (repeatable).")
    p.add_argument("--resolution", choices=["auto", "fast", "full"], default="auto",
                   help="Dataseries: auto (Fast for >=24h), full (<=72h, exact ports), fast.")
    p.add_argument("--hostnames", action="store_true", help="Reverse-DNS IP dimensions (slower).")
    p.add_argument("--series", action="store_true",
                   help="Emit the per-row time series (long format) instead of totals.")
    p.add_argument("--body", help="POST this JSON file as-is (e.g. Data Explorer > Show API Call).")
    p.add_argument("--show-body", action="store_true", help="Print the request body and exit.")
    _window_args(p, "1h")

    p = sub.add_parser("alerts", parents=[common], help="Alerts (V6), newest first.")
    p.add_argument("--state", choices=["active", "clear", "any"], default="active")
    p.add_argument("--severity", action="append", choices=SEVERITIES)
    p.add_argument("--search", action="append",
                   help="Context search (device/interface name, IP), repeatable.")
    p.add_argument("-n", "--limit", type=int, default=200)
    _window_args(p, "24h")
    p = sub.add_parser("alert", parents=[common], help="One alert with history and comments.")
    p.add_argument("id")

    p = sub.add_parser("mitigations", parents=[common], help="DDoS mitigations (RTBH/Flowspec).")
    p.add_argument("--state", action="append",
                   help="Mitigation state, e.g. mitigating, manual_mitigating, archived "
                        "(default: all states). Without --since/--start, a state query "
                        "covers the last 89 days, the most Kentik allows.")
    p.add_argument("-n", "--limit", type=int, default=200)
    _window_args(p, "7d")
    sub.add_parser("mitigation-platforms", parents=[common], help="Mitigation platforms.")
    sub.add_parser("mitigation-methods", parents=[common], help="Mitigation methods.")
    sub.add_parser("policies", parents=[common], help="Alert policies.")

    p = sub.add_parser("v5-alarms", parents=[common],
                       help="Legacy V5 alarms (fallback when V6 alerting is denied).")
    p.add_argument("--history", action="store_true", help="Alarm state-change history instead.")
    _window_args(p, "24h")

    p = sub.add_parser("raw", parents=[common], help="Any read endpoint (non-GET allow-listed).")
    p.add_argument("method", choices=["GET", "POST"])
    p.add_argument("path", help="/devices (V5), /v202505/... (V6), or /api/v5/... absolute.")
    p.add_argument("--body", help="JSON file for POST.")
    return parser


def main(argv: list[str] | None = None) -> int:
    _load_infowest_env()
    args = build_parser().parse_args(argv)
    handlers = {
        "devices": cmd_devices,
        "interfaces": cmd_interfaces,
        "sites": cmd_sites,
        "saved-filters": cmd_saved_filters,
        "custom-dimensions": cmd_custom_dimensions,
        "top": cmd_top,
        "alerts": cmd_alerts,
        "alert": cmd_alert,
        "mitigations": cmd_mitigations,
        "mitigation-platforms": lambda a: cmd_v6_list(a, "GET", f"{ALERTING}/mitigations/platforms"),
        "mitigation-methods": lambda a: cmd_v6_list(a, "GET", f"{ALERTING}/mitigations/methods"),
        "policies": cmd_policies,
        "v5-alarms": cmd_v5_alarms,
        "raw": cmd_raw,
    }
    try:
        if args.region not in REGIONS:
            raise KentikError(f"KENTIK_REGION '{args.region}' is not one of: "
                              f"{', '.join(sorted(REGIONS))}.")
        handlers[args.command](args)
    except KentikError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
