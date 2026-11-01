#!/usr/bin/env python3
"""Read-only CLI for the Preseem API (https://api.preseem.com).

Covers the three Preseem APIs, GET paths only (plus the non-mutating usage
report job). Auth is HTTP Basic with the API key as the username and an empty
password; the key is read from the PRESEEM_API_KEY environment variable (a
./.env in the working directory may supply PRESEEM_API_KEY only). Vars may also
live in ~/.config/infowest/.env (shared InfoWest env file). The key is never
printed or logged.

Scopes the key needs:
  network-metadata-read  -> model inventory + scores
  network-metrics-read   -> metrics bytes + usage reports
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
from typing import Any

DEFAULT_BASE_URL = "https://api.preseem.com"
ENV_KEY = "PRESEEM_API_KEY"

# Model list endpoints: subcommand -> path segment. Each supports list + get-by-id.
MODEL_LIST_ENDPOINTS = {
    "sites": "sites",
    "access-points": "access_points",
    "accounts": "accounts",
    "packages": "packages",
    "services": "services",
    "routers": "routers",
    "olts": "olts",
}
# Score endpoints are list-only (no get-by-id, no pagination params documented).
SCORE_ENDPOINTS = {
    "access-point-scores": "access_point_scores",
    "cpe-radio-scores": "cpe_radio_scores",
}


class PreseemError(Exception):
    """A user-facing error with an already-readable message."""


# Only the key is taken from a cwd ./.env: a project's .env setting PRESEEM_BASE_URL (or
# INFOWEST_ENV/XDG_CONFIG_HOME, which redirect the shared loader) would send the key elsewhere.
_DOTENV_ALLOWED = {ENV_KEY}


def load_dotenv() -> None:
    """Load PRESEEM_API_KEY from ./.env into os.environ if not already set.

    Keeps the dependency surface at zero. Existing environment values win, so a
    real shell export always overrides the file. Other names in the file are
    ignored; PRESEEM_BASE_URL belongs in an export or the shared env file.
    """
    path = os.path.join(os.getcwd(), ".env")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            name = name.strip()
            if name not in _DOTENV_ALLOWED:
                if name == "PRESEEM_BASE_URL":
                    print("warning: ignoring PRESEEM_BASE_URL from ./.env; export it or set it in "
                          "~/.config/infowest/.env", file=sys.stderr)
                continue
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(name, value)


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


def auth_header(api_key: str) -> str:
    """Build the Basic auth header value: base64('<key>:')."""
    token = base64.b64encode(f"{api_key}:".encode()).decode()
    return f"Basic {token}"


def _scope_for(path: str) -> str:
    """Best-effort scope name for a 401 message, based on the path."""
    if path.startswith("/metrics") or path.startswith("/job/v1/usage"):
        return "network-metrics-read"
    return "network-metadata-read"


def request(
    method: str,
    base_url: str,
    path: str,
    api_key: str,
    *,
    query: dict[str, str] | None = None,
    body: dict[str, Any] | None = None,
    timeout: int = 60,
) -> tuple[int, dict[str, str], bytes]:
    """Make one HTTP request. Returns (status, headers, raw_body).

    Raises PreseemError with a readable message for the common failure codes so
    callers don't have to decode HTTPError everywhere.
    """
    url = base_url.rstrip("/") + path
    if query:
        url += "?" + urllib.parse.urlencode(query)

    data = None
    headers = {"Authorization": auth_header(api_key), "Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        if status == 401:
            raise PreseemError(
                f"401 Unauthorized: the API key lacks the '{_scope_for(path)}' scope "
                f"(or is invalid) for {path}."
            ) from exc
        if status == 404:
            raise PreseemError(f"404 Not Found: {path}") from exc
        if status == 400:
            detail = exc.read().decode(errors="replace").strip()
            raise PreseemError(f"400 Bad Request for {path}: {detail or 'check params'}") from exc
        if status == 429:
            raise PreseemError(
                "429 Too Many Requests: hit the 10-pending-job limit. "
                "Wait for in-flight usage jobs to finish."
            ) from exc
        raise PreseemError(f"{status} error for {path}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise PreseemError(f"Network error reaching {url}: {exc.reason}") from exc


def get_json(base_url: str, path: str, api_key: str, query: dict[str, str] | None = None) -> Any:
    """GET a path and parse JSON."""
    _, _, raw = request("GET", base_url, path, api_key, query=query)
    return json.loads(raw) if raw else None


def paginate(
    base_url: str, path: str, api_key: str, *, limit: int = 500
) -> list[dict[str, Any]]:
    """Walk every page of a Model list endpoint and return the combined data.

    Preseem wraps list results in {"data": [...], "paginator": {page, page_count, ...}}.
    """
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        payload = get_json(base_url, path, api_key, {"page": str(page), "limit": str(limit)})
        data = (payload or {}).get("data", [])
        items.extend(data)
        paginator = (payload or {}).get("paginator", {})
        page_count = paginator.get("page_count", page)
        if page >= page_count or not data:
            break
        page += 1
    return items


# --- interval / point-count guardrails for the Metrics API -------------------

_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}


def interval_to_seconds(interval: str) -> int:
    """Parse a Preseem interval like '15s' / '5m' / '1h' into seconds."""
    interval = interval.strip()
    if len(interval) < 2 or interval[-1] not in _UNIT_SECONDS or not interval[:-1].isdigit():
        raise PreseemError(
            f"Invalid interval '{interval}'. Use <number><unit> with unit in s/m/h/d/w, e.g. 15s, 5m, 1h."
        )
    return int(interval[:-1]) * _UNIT_SECONDS[interval[-1]]


def check_metrics_query(start: str, end: str, interval: str | None) -> None:
    """Validate the documented Metrics constraints before calling the API.

    Surfaces a clear message instead of a raw 400:
      - interval must be a multiple of 10s
      - interval > 2h must be a multiple of 5m
      - at most 500 points per query
      - interval must be smaller than (end - start)
    """
    if interval is None:
        return
    secs = interval_to_seconds(interval)
    if secs < 10 or secs % 10 != 0:
        raise PreseemError(f"Interval '{interval}' must be a multiple of 10s (minimum 10s).")
    if secs > 7200 and secs % 300 != 0:
        raise PreseemError(f"Interval '{interval}' is over 2h, so it must be a multiple of 5m.")

    try:
        from datetime import datetime

        start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
        end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
    except ValueError:
        return  # let the server validate exotic formats
    if (start_dt.tzinfo is None) != (end_dt.tzinfo is None):
        raise PreseemError("`start` and `end` must both carry a UTC offset (e.g. Z) or both omit it.")
    span = (end_dt - start_dt).total_seconds()
    if span <= 0:
        raise PreseemError("`end` must be later than `start`.")
    if secs >= span:
        raise PreseemError("Interval must be smaller than the (end - start) window.")
    points = span / secs
    if points > 500:
        raise PreseemError(
            f"This query would produce ~{int(points)} points; the API cap is 500. "
            f"Widen the interval or shorten the time range."
        )


# --- output helpers ----------------------------------------------------------


def emit(data: Any, as_json: bool, as_csv: bool = False) -> None:
    """Print results: pretty JSON when --json, CSV when --csv, else a compact table."""
    if as_json:
        print(json.dumps(data, indent=2))
        return
    if as_csv:
        write_csv(data)
        return
    if isinstance(data, list):
        print_table(data)
    elif isinstance(data, dict) and "columns" in data and "values" in data:
        print_columns_values(data)
    else:
        print(json.dumps(data, indent=2))


def print_table(rows: list[dict[str, Any]]) -> None:
    """Print a list of flat dicts as an aligned text table."""
    if not rows:
        print("(no rows)")
        return
    cols: list[str] = []
    for row in rows:
        for key in row:
            if key not in cols:
                cols.append(key)
    widths = {c: max(len(c), *(len(str(r.get(c, ""))) for r in rows)) for c in cols}
    print("  ".join(c.ljust(widths[c]) for c in cols))
    print("  ".join("-" * widths[c] for c in cols))
    for row in rows:
        print("  ".join(str(row.get(c, "")).ljust(widths[c]) for c in cols))
    print(f"\n({len(rows)} rows)")


def write_csv(data: Any) -> None:
    """Write results as CSV to stdout: a row list, a single object, or a
    metrics {columns, values} payload. Nested values are JSON-encoded so the
    row stays one line per object."""
    if isinstance(data, dict) and "columns" in data and "values" in data:
        writer = csv.writer(sys.stdout)
        writer.writerow(data["columns"])
        writer.writerows(data["values"])
        return
    rows = data if isinstance(data, list) else [data]
    if not rows:
        return
    cols: list[str] = []
    for row in rows:
        for key in row:
            if key not in cols:
                cols.append(key)
    writer = csv.DictWriter(sys.stdout, fieldnames=cols)
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {c: json.dumps(v) if isinstance(v, (dict, list)) else v
             for c, v in ((c, row.get(c)) for c in cols)}
        )


def print_columns_values(payload: dict[str, Any]) -> None:
    """Print a metrics {columns, values} payload as a table."""
    cols = payload.get("columns", [])
    print("  ".join(str(c) for c in cols))
    print("  ".join("-" * len(str(c)) for c in cols))
    for values in payload.get("values", []):
        print("  ".join(str(v) for v in values))
    print(f"\n({len(payload.get('values', []))} points)")


# --- subcommand handlers -----------------------------------------------------


def cmd_model_list(args: argparse.Namespace, segment: str) -> None:
    """List or get-by-id for a Model object type."""
    base, key = args.base_url, args.api_key
    if args.id:
        data = get_json(base, f"/model/v1/{segment}/{urllib.parse.quote(args.id, safe='')}", key)
        emit(data, args.json, args.csv)
        return
    if args.page is not None:
        payload = get_json(base, f"/model/v1/{segment}", key,
                           {"page": str(args.page), "limit": str(args.limit)})
        emit(payload if args.json else (payload or {}).get("data", []), args.json, args.csv)
    else:
        emit(paginate(base, f"/model/v1/{segment}", key, limit=args.limit), args.json, args.csv)


def _norm_mac(mac: str | None) -> str:
    """Normalize a MAC for matching: lowercase, hyphens to colons."""
    return (mac or "").lower().replace("-", ":").strip()


def account_by_mac(base_url: str, api_key: str) -> dict[str, str]:
    """Map normalized CPE MAC -> account id, built from service attachments.

    The scores endpoints carry no account field; the CPE-to-account link lives
    in /model/v1/services (attachment cpe_mac -> service account). Coverage is
    partial and the misses are structural: PPPoE, dedicated and GoFiber services
    are synced with no cpe_mac, so they never match (references/infowest-model.md).
    """
    mac_to_account: dict[str, str] = {}
    for svc in paginate(base_url, "/model/v1/services", api_key):
        account = svc.get("account")
        for att in svc.get("attachments") or []:
            mac = _norm_mac(att.get("cpe_mac"))
            if mac:
                mac_to_account[mac] = account
    return mac_to_account


def warn_if_paged(payload: Any, rows: Any) -> None:
    """Warn on stderr if an unpaged score fetch got only the first of several pages.

    The score endpoints document no pagination, so the CLI fetches them once; if the API ever
    starts paging them, say so rather than return a silently short list.
    """
    paginator = payload.get("paginator") if isinstance(payload, dict) else None
    if isinstance(paginator, dict) and (paginator.get("page_count") or 1) > 1:
        n = len(rows) if isinstance(rows, list) else 0
        print(f"warning: stopped at {n} rows; more may exist (API reports page_count "
              f"{paginator['page_count']}, and score endpoints are fetched unpaged)", file=sys.stderr)


def cmd_scores(args: argparse.Namespace, segment: str) -> None:
    """List a scores endpoint (no pagination params, no get-by-id).

    For cpe-radio-scores, `--with-account` joins each radio to its account id
    via service attachments (matched on MAC).
    """
    payload = get_json(args.base_url, f"/model/v1/{segment}", args.api_key)
    rows = payload.get("data", payload) if isinstance(payload, dict) else payload
    warn_if_paged(payload, rows)

    if getattr(args, "with_account", False) and isinstance(rows, list):
        mac_map = account_by_mac(args.base_url, args.api_key)
        for row in rows:
            row["account"] = mac_map.get(_norm_mac(row.get("system_mac_address")))

    emit(payload if args.json else rows, args.json, args.csv)


_SECRET_KEY_HINTS = ("community", "password", "passphrase", "priv_key", "auth_key", "secret")


def redact_secrets(value: Any) -> Any:
    """Recursively mask values whose key looks like a credential (SNMP
    community, SNMPv3 auth/priv keys). The config stays useful for checking
    shaper rates without leaking creds into terminals or transcripts."""
    if isinstance(value, dict):
        return {
            k: ("<redacted>"
                if any(h in k.lower() for h in _SECRET_KEY_HINTS) and v not in (None, "")
                else redact_secrets(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_secrets(v) for v in value]
    return value


def cmd_ap_config(args: argparse.Namespace) -> None:
    """Read one access point's config sub-resource (shaper rates + SNMP)."""
    path = f"/model/v1/access_points/{urllib.parse.quote(args.id, safe='')}/config"
    data = get_json(args.base_url, path, args.api_key)
    if not args.show_secrets:
        data = redact_secrets(data)
    emit(data, args.json, args.csv)


def cmd_metrics(args: argparse.Namespace) -> None:
    """Fetch byte time-series for an access point or account."""
    kind = "access_points" if args.target == "ap" else "accounts"
    check_metrics_query(args.start, args.end, args.interval)
    query = {"start": args.start, "end": args.end}
    if args.interval:
        query["interval"] = args.interval
    if args.tz:
        query["tz"] = args.tz
    path = f"/metrics/v1/{kind}/{urllib.parse.quote(args.id, safe='')}/bytes"
    emit(get_json(args.base_url, path, args.api_key, query), args.json, args.csv)


def cmd_usage(args: argparse.Namespace) -> None:
    """Run the usage report job: submit -> poll status -> fetch data.

    The submit POST is non-mutating; it generates a read report that expires in
    24h. Returns CSV or JSON depending on --format.
    """
    base, key = args.base_url, args.api_key
    # Checked before the submit so a mismatch doesn't burn one of the 10 pending-job slots.
    if args.json and args.format != "json":
        raise PreseemError("--json needs --format json (--format csv prints the report's raw CSV).")
    body: dict[str, Any] = {"start": args.start, "format": args.format}
    if args.end:
        body["end"] = args.end

    status_code, _, raw = request("POST", base, f"/job/v1/usage/{args.target}", key, body=body)
    token = json.loads(raw)["token"]
    print(f"Submitted usage job, token {token}. Polling...", file=sys.stderr)

    deadline = time.monotonic() + args.timeout
    delay = 2.0
    while True:
        status = get_json(base, f"/job/v1/usage/status/{urllib.parse.quote(token, safe='')}", key)
        state = status.get("status")
        if state == "DONE":
            break
        if state in ("FAILED", "NOT_FOUND"):
            raise PreseemError(f"Usage job {state}: {status.get('message', '')}".strip())
        if time.monotonic() > deadline:
            raise PreseemError(f"Usage job still {state} after {args.timeout}s; aborting poll.")
        time.sleep(delay)
        delay = min(delay * 1.5, 15.0)

    _, _, data = request("GET", base, f"/job/v1/usage/data/{urllib.parse.quote(token, safe='')}", key)
    text = data.decode(errors="replace")
    if args.format == "json":
        emit(json.loads(text), args.json, args.csv)
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")


def build_parser() -> argparse.ArgumentParser:
    """Assemble the argparse command tree."""
    parser = argparse.ArgumentParser(prog="preseem", description="Read-only Preseem API client.")
    # Shared options live on a parent parser so they work *after* the subcommand
    # (e.g. `preseem sites --json`), which is how people naturally type them.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--base-url", default=os.environ.get("PRESEEM_BASE_URL", DEFAULT_BASE_URL),
                        help=argparse.SUPPRESS)
    fmt = common.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="Emit raw JSON instead of a table.")
    fmt.add_argument("--csv", action="store_true",
                     help="Emit CSV instead of a table (spreadsheet-ready; nested values JSON-encoded).")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in MODEL_LIST_ENDPOINTS:
        p = sub.add_parser(name, parents=[common], help=f"List {name} (or one by id).")
        p.add_argument("id", nargs="?", help="Fetch a single object by id.")
        p.add_argument("--limit", type=int, default=500, help="Per-page limit (100-1000).")
        p.add_argument("--page", type=int, default=None,
                       help="Fetch one page only (default: auto-paginate all).")

    for name in SCORE_ENDPOINTS:
        sp = sub.add_parser(name, parents=[common], help=f"List {name} (QoE/health, read-only).")
        if name == "cpe-radio-scores":
            sp.add_argument("--with-account", action="store_true",
                            help="Annotate each radio with its account id by joining "
                                 "/model/v1/services on cpe_mac (~68%% coverage; adds account PII).")

    pc = sub.add_parser("ap-config", parents=[common],
                        help="Read one AP's config (shaper rates; SNMP creds redacted by default).")
    pc.add_argument("id")
    pc.add_argument("--show-secrets", action="store_true",
                    help="Include SNMP community/v3 credentials instead of <redacted>.")

    pm = sub.add_parser("metrics", parents=[common], help="Byte time-series for an AP or account.")
    pm.add_argument("target", choices=["ap", "account"])
    pm.add_argument("id")
    pm.add_argument("--start", required=True, help="RFC3339, e.g. 2026-05-22T00:00:00Z")
    pm.add_argument("--end", required=True, help="RFC3339")
    pm.add_argument("--interval", help="Bucket size, e.g. 15s, 5m, 1h (multiple of 10s).")
    pm.add_argument("--tz", help="IANA tz, e.g. America/Denver (default UTC).")

    pu = sub.add_parser("usage", parents=[common], help="Bulk usage report (submit/poll/fetch).")
    pu.add_argument("target", choices=["accounts", "ips"])
    pu.add_argument("--start", required=True, help="RFC3339")
    pu.add_argument("--end", help="RFC3339 (defaults to now).")
    pu.add_argument("--format", choices=["csv", "json"], default="csv",
                    help="Report format (default csv, printed raw; --json requires --format json).")
    pu.add_argument("--timeout", type=int, default=300, help="Max seconds to poll.")
    return parser


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    _load_infowest_env()
    parser = build_parser()
    args = parser.parse_args(argv)

    api_key = os.environ.get(ENV_KEY, "").strip()
    if not api_key:
        print(f"error: {ENV_KEY} is not set. Export it or add it to ~/.config/infowest/.env "
              f"(see .env.sample).", file=sys.stderr)
        return 2
    args.api_key = api_key

    try:
        if args.command in MODEL_LIST_ENDPOINTS:
            cmd_model_list(args, MODEL_LIST_ENDPOINTS[args.command])
        elif args.command in SCORE_ENDPOINTS:
            cmd_scores(args, SCORE_ENDPOINTS[args.command])
        elif args.command == "ap-config":
            cmd_ap_config(args)
        elif args.command == "metrics":
            cmd_metrics(args)
        elif args.command == "usage":
            cmd_usage(args)
    except PreseemError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
