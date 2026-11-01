#!/usr/bin/env python3
"""CLI for the Icinga 2 REST API (https://icinga.master.tdc.infowest.com:5665/v1).

Queries: current problems, hosts, services, downtimes, comments, host/service
groups, daemon status, object types, plus a raw passthrough for any /v1 path.
Actions: acknowledge / remove acknowledgement, schedule / remove downtime,
reschedule check, add / remove comment. Every action lists the objects it
would touch (remove-downtime / remove-comment only echo the name given) and
refuses to run without --yes; so does a non-GET or /actions/* `raw`.

Auth is HTTP basic (an Icinga ApiUser), read from ICINGA_USER / ICINGA_PASSWORD,
base URL from ICINGA_URL. All may live in ~/.config/infowest/.env (shared
InfoWest env file). The password is never printed or logged.

TLS: the master uses Icinga's own CA. Point ICINGA_CA_BUNDLE at a copy of its
ca.crt to verify properly; ICINGA_INSECURE=1 (or --insecure) disables
verification as a fallback.
"""

from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import json
import os
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

ENV_URL = "ICINGA_URL"
ENV_USER = "ICINGA_USER"
ENV_PASSWORD = "ICINGA_PASSWORD"
ENV_CA = "ICINGA_CA_BUNDLE"
ENV_INSECURE = "ICINGA_INSECURE"
DEFAULT_URL = "https://icinga.master.tdc.infowest.com:5665"
API_PREFIX = "/v1"

HOST_STATES = {0: "UP", 1: "DOWN", 2: "UNREACHABLE"}
SERVICE_STATES = {0: "OK", 1: "WARNING", 2: "CRITICAL", 3: "UNKNOWN"}
SERVICE_STATE_ARG = {"ok": 0, "warning": 1, "critical": 2, "unknown": 3}

# attrs requested for each object type. `output` is NOT a queryable attr on
# this instance; check output lives in last_check_result.output.
HOST_ATTRS = ["name", "display_name", "address", "state", "state_type", "last_state_change",
              "last_hard_state_change", "last_check", "next_check", "last_check_result",
              "acknowledgement", "downtime_depth", "check_command", "groups", "vars"]
SERVICE_ATTRS = ["name", "display_name", "host_name", "state", "state_type", "last_state_change",
                 "last_hard_state_change", "last_check", "next_check", "last_check_result",
                 "acknowledgement", "downtime_depth", "check_command", "groups", "vars"]
SERVICE_JOINS = ["host.name", "host.display_name", "host.state", "host.downtime_depth",
                 "host.acknowledgement", "host.vars"]
DOWNTIME_ATTRS = ["__name", "host_name", "service_name", "author", "comment", "start_time",
                  "end_time", "duration", "fixed", "trigger_time", "triggered_by", "entry_time"]
COMMENT_ATTRS = ["__name", "host_name", "service_name", "author", "text", "entry_time",
                 "entry_type", "expire_time", "persistent"]

PROBLEM_COLUMNS = ["type", "host", "service", "state", "since", "acked", "downtime",
                   "contact_group", "site_id", "output"]
HOST_COLUMNS = ["host", "display_name", "address", "state", "since", "acked", "downtime",
                "contact_group", "site_id", "output"]
SERVICE_COLUMNS = ["host", "service", "state", "since", "acked", "downtime", "check_command",
                   "output"]
DOWNTIME_COLUMNS = ["name", "host_name", "service_name", "author", "start_time", "end_time",
                    "fixed", "active", "comment"]
COMMENT_COLUMNS = ["name", "host_name", "service_name", "author", "entry_time", "expire_time",
                   "text"]


SECRET_VAR_RE = re.compile(r"^(ARG\d+|.*community.*|.*pass.*|.*secret.*)$", re.I)
SECRET_OUTPUT_RE = re.compile(r'(community\s*[:=]\s*)"?[^"\s,)]+"?', re.I)


def redact(results: list[dict[str, Any]], show_secrets: bool) -> list[dict[str, Any]]:
    """Blank SNMP communities and similar from attrs.vars / joins.host.vars and check output."""
    if show_secrets:
        return results
    for r in results:
        for holder in (r.get("attrs") or {}, (r.get("joins") or {}).get("host") or {}):
            v = holder.get("vars")
            if isinstance(v, dict):
                for k in list(v):
                    if SECRET_VAR_RE.match(k):
                        v[k] = "<redacted>"
            lcr = holder.get("last_check_result")
            if isinstance(lcr, dict) and isinstance(lcr.get("output"), str):
                lcr["output"] = SECRET_OUTPUT_RE.sub(r"\1<redacted>", lcr["output"])
    return results


class IcingaError(Exception):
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


def ssl_context(insecure: bool = False) -> ssl.SSLContext:
    # Prefer a custom CA bundle (ICINGA_CA_BUNDLE) over disabling verification.
    ca = os.environ.get(ENV_CA)
    ctx = ssl.create_default_context(cafile=ca or None)
    if insecure or os.environ.get(ENV_INSECURE) == "1":
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


class Client:
    def __init__(self, base_url: str, user: str, password: str, ctx: ssl.SSLContext,
                 timeout: int = 60) -> None:
        self.base_url = base_url.rstrip("/")
        self.ctx = ctx
        self.timeout = timeout
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self._headers = {"Authorization": f"Basic {token}", "Accept": "application/json"}
        self.override_ok: bool | None = None  # learned on first query()
        self.show_secrets = False

    # --- transport -----------------------------------------------------

    def request(self, method: str, path: str, body: dict[str, Any] | None = None,
                params: list[tuple[str, str]] | None = None,
                override: str | None = None) -> Any:
        """One HTTP call against /v1. Returns parsed JSON; raises IcingaError."""
        url = self.base_url + API_PREFIX + urllib.parse.quote(path, safe="/!")
        if params:
            url += "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
        headers = dict(self._headers)
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        if override:
            headers["X-HTTP-Method-Override"] = override
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            detail = _error_detail(raw)
            if exc.code == 401:
                raise IcingaError(f"401 unauthorized: check {ENV_USER} / {ENV_PASSWORD}") from None
            if exc.code == 403:
                raise IcingaError(
                    f"403 forbidden on {method} {path}: the ApiUser lacks a permission "
                    f"(objects/query/<Type>, actions/<name>, status/query, filter-expression). {detail}") from None
            if exc.code == 404:
                if "No objects found" in detail and path.startswith("/objects/"):
                    return {"results": []}   # an empty filter match, not an error
                if "No objects found" in detail:
                    # Icinga reports a missing permission as an empty match; name the one it needs.
                    why = "The ApiUser most likely lacks"
                    if path.startswith("/actions/"):
                        perm = f"the actions/{path.rsplit('/', 1)[-1]} permission"
                        why = "The dry run matched, so the ApiUser most likely lacks"
                    elif path.startswith("/status"):
                        perm = "the status/query permission"
                    elif path.startswith("/types"):
                        perm = "the types permission"
                    else:
                        perm = "a permission for this path"
                    raise IcingaError(
                        f"404 on {method} {path}: Icinga found no object it may act on. {why} "
                        f"{perm} (check with: raw 'objects/apiusers?attrs=permissions')") from None
                raise IcingaError(f"404 on {method} {path}: unknown path or object. {detail}") from None
            raise IcingaError(f"HTTP {exc.code} on {method} {path}: {detail}") from None
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, ssl.SSLCertVerificationError):
                raise IcingaError(
                    f"TLS verification failed for {self.base_url}: set {ENV_CA} to the master's "
                    f"ca.crt, or {ENV_INSECURE}=1 / --insecure as a fallback") from None
            hint = ("; port 5665 only answers over the InfoWest VPN, even from the office, so connect the VPN"
                    if isinstance(reason, (TimeoutError, socket.timeout)) else "")
            raise IcingaError(f"cannot reach {self.base_url}: {reason}{hint}") from None
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except ValueError:
            raise IcingaError(f"{path} returned non-JSON: {raw[:200]!r}") from None

    def query(self, path: str, filter: str | None = None,
              filter_vars: dict[str, Any] | None = None,
              attrs: list[str] | None = None, joins: list[str] | None = None) -> list[dict[str, Any]]:
        """Query objects. Prefers POST + X-HTTP-Method-Override: GET (JSON body, so
        filter_vars keep user input out of the filter string); falls back to a GET
        query string if the override is refused, inlining filter_vars as JSON literals."""
        body: dict[str, Any] = {}
        if filter:
            body["filter"] = filter
        if filter_vars:
            body["filter_vars"] = filter_vars
        if attrs:
            body["attrs"] = attrs
        if joins:
            body["joins"] = joins
        if self.override_ok is not False:
            try:
                data = self.request("POST", path, body=body, override="GET")
                self.override_ok = True
                return redact(data.get("results", []), self.show_secrets)
            except IcingaError as exc:
                if self.override_ok or not re.match(r"^(404|405|HTTP 4\d\d)", str(exc)):
                    raise
                self.override_ok = False
        params: list[tuple[str, str]] = []
        if filter:
            params.append(("filter", _inline_vars(filter, filter_vars or {})))
        for a in attrs or []:
            params.append(("attrs", a))
        for j in joins or []:
            params.append(("joins", j))
        return redact(self.request("GET", path, params=params).get("results", []), self.show_secrets)

    def action(self, name: str, body: dict[str, Any]) -> list[dict[str, Any]]:
        return self.request("POST", f"/actions/{name}", body=body).get("results", [])


def _error_detail(raw: bytes) -> str:
    text = raw[:600].decode("utf-8", "replace")
    try:
        data = json.loads(text)
    except ValueError:
        return text.strip()
    if isinstance(data, dict):
        if "results" in data and data["results"]:
            r = data["results"][0]
            return " ".join(str(x) for x in ([r.get("status")] + list(r.get("errors") or [])) if x)
        return str(data.get("status") or data.get("error") or text.strip())
    return text.strip()


def _inline_vars(filter: str, filter_vars: dict[str, Any]) -> str:
    # One pass, so an inserted literal is never rescanned for another variable's name. A name
    # next to '.' is an attribute path (`--var host=x` must not touch `host.name`), and text
    # inside "string literals" is left alone.
    if not filter_vars:
        return filter
    names = "|".join(re.escape(n) for n in sorted(filter_vars, key=len, reverse=True))
    pattern = rf'"(?:[^"\\]|\\.)*"|(?<![\w.])(?:{names})(?![\w.])'
    return re.sub(pattern, lambda m: m.group(0) if m.group(0).startswith('"')
                  else json.dumps(filter_vars[m.group(0)]), filter)


# --- formatting -------------------------------------------------------------


def ts(value: Any) -> str:
    """Epoch seconds -> local ISO minute; empty for 0/None."""
    if not value:
        return ""
    return dt.datetime.fromtimestamp(float(value)).strftime("%Y-%m-%d %H:%M")


def age(value: Any) -> str:
    if not value:
        return ""
    secs = int(dt.datetime.now().timestamp() - float(value))
    if secs < 0:
        return "future"
    d, rem = divmod(secs, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m}m"
    return f"{m}m"


def parse_time(text: str) -> int:
    """'now', epoch seconds, 'YYYY-MM-DD[ HH:MM]' (local), or '+2h'/'+30m'/'+1d' from now."""
    text = text.strip()
    if text == "now":
        return int(dt.datetime.now().timestamp())
    if text.isdigit():
        return int(text)
    if text.startswith("+"):
        return int(dt.datetime.now().timestamp()) + parse_duration(text[1:])
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return int(dt.datetime.strptime(text, fmt).timestamp())
        except ValueError:
            continue
    raise IcingaError(f"cannot parse time {text!r}: use now, +2h, epoch, or YYYY-MM-DD HH:MM")


def parse_duration(text: str) -> int:
    m = re.fullmatch(r"(\d+)([smhd]?)", text.strip())
    if not m:
        raise IcingaError(f"cannot parse duration {text!r}: use e.g. 90m, 2h, 1d")
    return int(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2)]


def _output(attrs: dict[str, Any]) -> str:
    lcr = attrs.get("last_check_result") or {}
    return (lcr.get("output") or "").split("\n", 1)[0]


def _vars(attrs: dict[str, Any], joins: dict[str, Any] | None = None) -> dict[str, Any]:
    # A service's own vars (its ARGs) must not hide the joined host's site_id and
    # contact_groups, so layer them over the host vars instead of choosing one.
    host_v = ((joins or {}).get("host") or {}).get("vars") or {}
    return {**host_v, **(attrs.get("vars") or {})}


def _contact_group(v: dict[str, Any]) -> str:
    groups = v.get("contact_groups")
    if isinstance(groups, list) and groups:
        return str(groups[0])
    return str(groups or "")


def host_row(r: dict[str, Any]) -> dict[str, Any]:
    a = r.get("attrs", {})
    v = _vars(a)
    return {
        "type": "Host", "host": a.get("name") or r.get("name"), "service": "",
        "display_name": a.get("display_name"), "address": a.get("address"),
        "state": HOST_STATES.get(int(a.get("state") or 0), a.get("state")),
        "state_type": "HARD" if a.get("state_type") == 1 else "SOFT",
        "since": age(a.get("last_hard_state_change") or a.get("last_state_change")),
        "since_ts": ts(a.get("last_hard_state_change") or a.get("last_state_change")),
        "last_check": ts(a.get("last_check")),
        "acked": bool(a.get("acknowledgement")), "downtime": int(a.get("downtime_depth") or 0),
        "check_command": a.get("check_command"), "groups": a.get("groups"),
        "contact_group": _contact_group(v), "site_id": v.get("site_id"),
        "output": _output(a),
    }


def service_row(r: dict[str, Any]) -> dict[str, Any]:
    a = r.get("attrs", {})
    j = r.get("joins", {}) or {}
    v = _vars(a, j)
    host = a.get("host_name") or (j.get("host") or {}).get("name") or str(r.get("name", "")).split("!")[0]
    return {
        "type": "Service", "host": host, "service": a.get("name") or str(r.get("name", "")).split("!")[-1],
        "display_name": a.get("display_name"),
        "state": SERVICE_STATES.get(int(a.get("state") or 0), a.get("state")),
        "state_type": "HARD" if a.get("state_type") == 1 else "SOFT",
        "since": age(a.get("last_hard_state_change") or a.get("last_state_change")),
        "since_ts": ts(a.get("last_hard_state_change") or a.get("last_state_change")),
        "last_check": ts(a.get("last_check")),
        "acked": bool(a.get("acknowledgement")), "downtime": int(a.get("downtime_depth") or 0),
        "host_state": HOST_STATES.get(int((j.get("host") or {}).get("state") or 0), ""),
        "check_command": a.get("check_command"), "groups": a.get("groups"),
        "contact_group": _contact_group(v), "site_id": v.get("site_id"),
        "output": _output(a),
    }


def downtime_row(r: dict[str, Any]) -> dict[str, Any]:
    a = r.get("attrs", {})
    now = dt.datetime.now().timestamp()
    return {
        "name": a.get("__name") or r.get("name"), "host_name": a.get("host_name"),
        "service_name": a.get("service_name") or "", "author": a.get("author"),
        "start_time": ts(a.get("start_time")), "end_time": ts(a.get("end_time")),
        "duration": a.get("duration"), "fixed": a.get("fixed"),
        "active": float(a.get("trigger_time") or 0) > 0 and float(a.get("end_time") or 0) > now,
        "comment": a.get("comment"), "entry_time": ts(a.get("entry_time")),
    }


def comment_row(r: dict[str, Any]) -> dict[str, Any]:
    a = r.get("attrs", {})
    return {
        "name": a.get("__name") or r.get("name"), "host_name": a.get("host_name"),
        "service_name": a.get("service_name") or "", "author": a.get("author"),
        "entry_time": ts(a.get("entry_time")), "expire_time": ts(a.get("expire_time")),
        "entry_type": a.get("entry_type"), "persistent": a.get("persistent"), "text": a.get("text"),
    }


def emit(rows: list[dict[str, Any]], args: argparse.Namespace,
         columns: list[str] | None = None) -> None:
    if args.json:
        json.dump(rows, sys.stdout, indent=2, default=str)
        sys.stdout.write("\n")
        return
    if columns and not args.all_columns:
        rows = [{c: r.get(c) for c in columns} for r in rows]
    if args.csv:
        if not rows:
            return
        writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for r in rows:
            writer.writerow({k: (json.dumps(v) if isinstance(v, (dict, list)) else v)
                             for k, v in r.items()})
        return
    if not rows:
        print("(no rows)")
        return
    keys = list(rows[0].keys())
    cells = [[_cell(r.get(k)) for k in keys] for r in rows]
    widths = [max(len(k), *(len(c[i]) for c in cells)) for i, k in enumerate(keys)]
    print("  ".join(k.ljust(w) for k, w in zip(keys, widths)))
    for c in cells:
        print("  ".join(v.ljust(w) for v, w in zip(c, widths)))
    print(f"({len(rows)} rows)", file=sys.stderr)


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value)
    text = str(value).replace("\n", " ")
    return text if len(text) <= 70 else text[:67] + "..."


# --- filter building ----------------------------------------------------------


def _match_clause(prefix: str, glob: str, var: str, fv: dict[str, Any]) -> str:
    fv[var] = glob if any(ch in glob for ch in "*?") else f"*{glob}*"
    return f"match({var}, {prefix}.name) || match({var}, {prefix}.display_name)"


def _list_match_clause(prefix: str, a: argparse.Namespace, fv: dict[str, Any]) -> str:
    """--match for problems/services: a service also matches on its host's name, so
    `problems --match "*cedar*"` keeps the CRITICAL services on cedar hosts. Not when --host
    already pins the host, where a pattern hitting the host name would return every service."""
    clause = _match_clause(prefix, a.match, "pat", fv)
    if prefix == "service" and not getattr(a, "host", None):
        clause += " || " + _match_clause("host", a.match, "pat", fv)
    return clause


def _common_filters(prefix: str, a: argparse.Namespace, fv: dict[str, Any]) -> list[str]:
    parts: list[str] = []
    if getattr(a, "soft", False) is False:
        parts.append(f"{prefix}.state_type == 1")
    if not getattr(a, "include_acked", False):
        parts.append(f"{prefix}.acknowledgement == 0")
    if not getattr(a, "include_downtime", False):
        parts.append(f"{prefix}.downtime_depth == 0")
        if prefix == "service":
            parts.append("host.downtime_depth == 0")
    if getattr(a, "group", None):
        fv["grp"] = a.group
        parts.append(f"grp in {prefix}.groups")
    if getattr(a, "site_id", None) is not None:
        fv["site"] = str(a.site_id)   # stored as a string in host.vars
        parts.append("host.vars.site_id == site")
    if getattr(a, "match", None):
        parts.append("(" + _list_match_clause(prefix, a, fv) + ")")
    if getattr(a, "host", None) and prefix == "service":
        fv["hn"] = a.host
        parts.append("host.name == hn")
    return parts


def _and(parts: list[str]) -> str | None:
    return " && ".join(parts) if parts else None


# --- commands -----------------------------------------------------------------


def cmd_problems(c: Client, a: argparse.Namespace) -> None:
    """Hosts DOWN plus services not OK, hard state, unacked, not in downtime (by default)."""
    fv: dict[str, Any] = {}
    hparts = ["host.state != 0"] + _common_filters("host", a, fv)
    hosts = c.query("/objects/hosts", _and(hparts), fv or None, HOST_ATTRS)
    fv = {}
    sparts = ["service.state != 0"] + _common_filters("service", a, fv)
    if not a.include_down_hosts:
        sparts.append("host.state == 0")   # services on a DOWN host are cascade noise
    services = c.query("/objects/services", _and(sparts), fv or None, SERVICE_ATTRS, SERVICE_JOINS)
    rows = [host_row(r) for r in hosts] + [service_row(r) for r in services]
    order = {"DOWN": 0, "UNREACHABLE": 0, "CRITICAL": 1, "UNKNOWN": 2, "WARNING": 3}
    rows.sort(key=lambda r: (order.get(str(r["state"]), 9), r["host"], r["service"]))
    if a.fresh:
        cutoff = dt.datetime.now().timestamp() - parse_duration(a.fresh)
        rows = [r for r in rows if not r["since_ts"] or
                dt.datetime.strptime(r["since_ts"], "%Y-%m-%d %H:%M").timestamp() >= cutoff]
    emit(rows, a, PROBLEM_COLUMNS)


def cmd_hosts(c: Client, a: argparse.Namespace) -> None:
    fv: dict[str, Any] = {}
    parts: list[str] = []
    if a.down:
        parts.append("host.state != 0")
        parts += _common_filters("host", a, fv)
    else:
        if a.group:
            fv["grp"] = a.group
            parts.append("grp in host.groups")
        if a.site_id is not None:
            fv["site"] = str(a.site_id)
            parts.append("host.vars.site_id == site")
        if a.match:
            parts.append("(" + _match_clause("host", a.match, "pat", fv) + ")")
    rows = [host_row(r) for r in c.query("/objects/hosts", _and(parts), fv or None, HOST_ATTRS)]
    rows.sort(key=lambda r: (r["state"] == "UP", r["host"]))
    emit(rows, a, HOST_COLUMNS)


def cmd_host(c: Client, a: argparse.Namespace) -> None:
    """One host (exact name, else unique glob match) with all attrs and its services."""
    fv: dict[str, Any] = {"hn": a.host}
    res = c.query("/objects/hosts", "host.name == hn", fv, HOST_ATTRS if not a.all_columns else None)
    if not res:
        fv = {}
        res = c.query("/objects/hosts", _match_clause("host", a.host, "pat", fv), fv, HOST_ATTRS)
        if len(res) > 1:
            print(f"error: {a.host!r} matches {len(res)} hosts:", file=sys.stderr)
            for r in res[:30]:
                print(f"  {r['attrs'].get('name')}  ({r['attrs'].get('display_name')})", file=sys.stderr)
            raise IcingaError("be more specific")
    if not res:
        raise IcingaError(f"no host matches {a.host!r}")
    if a.json:
        emit(res, a)
        return
    row = host_row(res[0])
    for k, v in row.items():
        if k in ("type", "service"):
            continue
        print(f"{k:14} {_cell(v) if k != 'output' else v}")
    name = row["host"]
    services = c.query("/objects/services", "host.name == hn", {"hn": name}, SERVICE_ATTRS)
    rows = [service_row(r) for r in services]
    rows.sort(key=lambda r: (r["state"] == "OK", r["service"]))
    print()
    emit(rows, a, ["service", "state", "state_type", "since", "acked", "downtime", "output"])


def cmd_services(c: Client, a: argparse.Namespace) -> None:
    fv: dict[str, Any] = {}
    parts: list[str] = []
    if a.state:
        fv["st"] = SERVICE_STATE_ARG[a.state]
        parts.append("service.state == st")
    if a.problems:
        parts.append("service.state != 0")
        parts += _common_filters("service", a, fv)
    else:
        if a.host:
            fv["hn"] = a.host
            parts.append("host.name == hn")
        if a.group:
            fv["grp"] = a.group
            parts.append("grp in service.groups")
        if a.match:
            parts.append("(" + _list_match_clause("service", a, fv) + ")")
    if not parts and not a.all:
        raise IcingaError("refusing to dump every service; pass --host, --state, --match, --group, --problems, or --all")
    rows = [service_row(r) for r in c.query("/objects/services", _and(parts), fv or None,
                                            SERVICE_ATTRS, SERVICE_JOINS)]
    rows.sort(key=lambda r: (r["state"] == "OK", r["host"], r["service"]))
    emit(rows, a, SERVICE_COLUMNS)


def cmd_service(c: Client, a: argparse.Namespace) -> None:
    fv = {"hn": a.host, "sn": a.service}
    res = c.query("/objects/services", "host.name == hn && service.name == sn", fv,
                  None if a.all_columns else SERVICE_ATTRS, SERVICE_JOINS)
    if not res:
        raise IcingaError(f"no service {a.host}!{a.service} (service names are exact; list them with `host {a.host}`)")
    if a.json:
        emit(res, a)
        return
    row = service_row(res[0])
    for k, v in row.items():
        print(f"{k:14} {_cell(v) if k != 'output' else v}")
    lcr = res[0]["attrs"].get("last_check_result") or {}
    if lcr.get("performance_data"):
        print(f"{'perfdata':14} {' '.join(map(str, lcr['performance_data']))}")
    if lcr.get("output") and "\n" in lcr["output"]:
        print("--- full output ---")
        print(lcr["output"])


def cmd_downtimes(c: Client, a: argparse.Namespace) -> None:
    fv: dict[str, Any] = {}
    parts: list[str] = []
    if a.host:
        fv["hn"] = a.host
        parts.append("downtime.host_name == hn")
    rows = [downtime_row(r) for r in c.query("/objects/downtimes", _and(parts), fv or None, DOWNTIME_ATTRS)]
    if a.active:
        rows = [r for r in rows if r["active"]]
    rows.sort(key=lambda r: r["start_time"])
    emit(rows, a, DOWNTIME_COLUMNS)


def cmd_comments(c: Client, a: argparse.Namespace) -> None:
    fv: dict[str, Any] = {}
    parts: list[str] = []
    if a.host:
        fv["hn"] = a.host
        parts.append("comment.host_name == hn")
    rows = [comment_row(r) for r in c.query("/objects/comments", _and(parts), fv or None, COMMENT_ATTRS)]
    rows.sort(key=lambda r: r["entry_time"], reverse=True)
    emit(rows, a, COMMENT_COLUMNS)


def cmd_groups(c: Client, a: argparse.Namespace) -> None:
    path = "/objects/hostgroups" if a.kind == "hostgroups" else "/objects/servicegroups"
    res = c.query(path, attrs=["__name", "display_name", "groups"])
    rows = [{"name": r["attrs"].get("__name") or r.get("name"),
             "display_name": r["attrs"].get("display_name")} for r in res]
    rows.sort(key=lambda r: r["name"])
    emit(rows, a)


def cmd_status(c: Client, a: argparse.Namespace) -> None:
    path = "/status" + (f"/{a.type}" if a.type else "")
    data = c.request("GET", path)
    if not data.get("results"):
        raise IcingaError("status returned nothing: the ApiUser lacks the status/query permission")
    if a.json or a.type:
        json.dump(data, sys.stdout, indent=2, default=str)
        sys.stdout.write("\n")
        return
    rows = []
    for r in data.get("results", []):
        st = r.get("status") or {}
        rows.append({"name": r.get("name"), "keys": ", ".join(sorted(st.keys()))[:120]})
    emit(rows, a)
    print("(use `status <Type>` e.g. CIB, IcingaApplication, ApiListener for detail)", file=sys.stderr)


def cmd_types(c: Client, a: argparse.Namespace) -> None:
    data = c.request("GET", "/types" + (f"/{a.type}" if a.type else ""))
    if not data.get("results"):
        raise IcingaError("types returned nothing: the ApiUser lacks the types permission")
    if a.type or a.json:
        json.dump(data, sys.stdout, indent=2, default=str)
        sys.stdout.write("\n")
        return
    rows = [{"name": r.get("name"), "base": r.get("base"), "abstract": r.get("abstract"),
             "fields": len(r.get("fields") or {})} for r in data.get("results", [])]
    rows.sort(key=lambda r: str(r["name"]))
    emit(rows, a)


def _safe_path(path: str) -> str:
    """Collapse // and /./ in a user-given path; refuse what would make the path checked
    here differ from the one Icinga acts on (a '#' fragment, '..', encoded '.' or '/')."""
    if "#" in path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        raise IcingaError(f"refusing path with '#' or a control character: {path!r}")
    if re.search(r"%2[ef]", path, re.I):
        raise IcingaError(f"refusing path with a percent-encoded '.' or '/': {path}")
    p, sep, query = path.partition("?")
    if ".." in p.split("/"):
        raise IcingaError(f"refusing path with '..': {path}")
    parts = [seg for seg in p.split("/") if seg not in ("", ".")]
    trail = "/" if parts and (p.endswith("/") or p.endswith("/.")) else ""
    return "/" + "/".join(parts) + trail + sep + query


def cmd_raw(c: Client, a: argparse.Namespace) -> None:
    """Any /v1 path. Method defaults to GET; with --data that becomes POST +
    X-HTTP-Method-Override: GET (a query with a JSON body). Pass --method POST for
    /v1/actions/* or object modification, PUT to create, DELETE to delete. Anything but
    a GET, and any /v1/actions/* path, is a dry run until --yes."""
    path, _, query = _safe_path(a.path).partition("?")
    params = urllib.parse.parse_qsl(query, keep_blank_values=True) if query else None
    body = json.loads(a.data) if a.data else None
    method = a.method or "GET"
    # Gate on the method the user asked for: GET + --data goes out as POST with an override
    # of GET, which is still a read. Case-folded so /v1/Actions/... can't slip past.
    gated = method != "GET" or path.lower().split("/")[1:2] == ["actions"]
    override = None
    if body is not None and method in ("GET", "DELETE"):
        method, override = "POST", method
    if gated and not a.yes:
        sent = f"{method} {API_PREFIX}{path}" + (f"?{query}" if query else "")
        if override:
            sent += f" (X-HTTP-Method-Override: {override})"
        print(f"dry run: would send {sent}" + (f" with body {json.dumps(body)}" if body is not None else ""),
              file=sys.stderr)
        print("dry run: re-run with --yes to send it", file=sys.stderr)
        return
    data = c.request(method, path, body=body, params=params, override=override)
    if isinstance(data, dict) and isinstance(data.get("results"), list):
        redact(data["results"], c.show_secrets)
    json.dump(data, sys.stdout, indent=2, default=str)
    sys.stdout.write("\n")


# --- actions ----------------------------------------------------------------


def _target(a: argparse.Namespace) -> tuple[str, str, dict[str, Any]]:
    """Resolve --host/--service/--filter/--var into (type, filter, filter_vars)."""
    fv: dict[str, Any] = {}
    for kv in a.var or []:
        k, _, v = kv.partition("=")
        if not k or not _:
            raise IcingaError(f"--var expects key=value (string) or key:=json, got {kv!r}")
        if k.endswith(":"):   # httpie-style k:=raw JSON (numbers, bools, lists)
            try:
                fv[k[:-1]] = json.loads(v)
            except ValueError:
                raise IcingaError(f"--var {k}= value is not valid JSON: {v!r}") from None
        else:
            fv[k] = v
    if a.filter:
        if a.host or a.service:
            raise IcingaError("give --filter or --host/--service, not both")
        typ = a.type or ("Service" if "service." in a.filter else "Host")
        return typ, a.filter, fv
    if not a.host:
        raise IcingaError("give a target: --host H [--service S], or --filter EXPR [--var k=v]")
    fv["hn"] = a.host
    if a.service:
        fv["sn"] = a.service
        return "Service", "host.name == hn && service.name == sn", fv
    return "Host", "host.name == hn", fv


def _preview(c: Client, typ: str, filt: str, fv: dict[str, Any], a: argparse.Namespace) -> int:
    path = "/objects/hosts" if typ == "Host" else "/objects/services"
    attrs = HOST_ATTRS if typ == "Host" else SERVICE_ATTRS
    res = c.query(path, filt, fv or None, attrs, SERVICE_JOINS if typ == "Service" else None)
    rows = [host_row(r) if typ == "Host" else service_row(r) for r in res]
    print(f"{a.cmd}: {len(rows)} {typ.lower()}(s) match", file=sys.stderr)
    emit(rows, argparse.Namespace(json=False, csv=False, all_columns=False),
         ["host", "service", "state", "since", "acked", "downtime", "output"])
    return len(rows)


def _run_action(c: Client, a: argparse.Namespace, name: str, extra: dict[str, Any]) -> None:
    typ, filt, fv = _target(a)
    n = _preview(c, typ, filt, fv, a)
    if n == 0:
        raise IcingaError("nothing matched; no action taken")
    if n > a.max_objects:
        raise IcingaError(f"{n} objects exceed --max-objects {a.max_objects}; narrow the filter or raise the limit")
    if not a.yes:
        print(f"dry run: re-run with --yes to {name} these {n} object(s)", file=sys.stderr)
        return
    body: dict[str, Any] = {"type": typ, "filter": filt}
    if fv:
        body["filter_vars"] = fv
    body.update({k: v for k, v in extra.items() if v is not None})
    results = c.action(name, body)
    if not results:
        raise IcingaError(f"{name} returned no results; check the ApiUser's actions/{name} permission")
    for r in results:
        code = int(r.get("code", 0))
        print(f"{'ok ' if 200 <= code < 300 else 'ERR'} {code} {r.get('status')}"
              + (f"  name={r['name']}" if r.get("name") else ""))
    if any(int(r.get("code", 0)) >= 300 for r in results):
        raise IcingaError("one or more actions failed")


def cmd_ack(c: Client, a: argparse.Namespace) -> None:
    extra: dict[str, Any] = {"author": a.author, "comment": a.comment, "sticky": a.sticky,
                             "notify": a.notify, "persistent": a.persistent}
    if a.expiry:
        extra["expiry"] = parse_time(a.expiry)
    _run_action(c, a, "acknowledge-problem", extra)


def cmd_unack(c: Client, a: argparse.Namespace) -> None:
    _run_action(c, a, "remove-acknowledgement", {"author": a.author})


def cmd_downtime(c: Client, a: argparse.Namespace) -> None:
    start = parse_time(a.start)
    if a.end:
        end = parse_time(a.end)
    elif a.duration:
        end = start + parse_duration(a.duration)
    else:
        raise IcingaError("give --end or --duration")
    if end <= start:
        raise IcingaError("end must be after start")
    extra: dict[str, Any] = {"author": a.author, "comment": a.comment, "start_time": start,
                             "end_time": end, "fixed": not a.flexible}
    if a.flexible:
        extra["duration"] = parse_duration(a.duration) if a.duration else end - start
    if a.all_services:
        extra["all_services"] = True
    if a.child_options:
        extra["child_options"] = a.child_options
    print(f"downtime window: {ts(start)} -> {ts(end)} ({age(start) if start < dt.datetime.now().timestamp() else 'starts ' + ts(start)})",
          file=sys.stderr)
    _run_action(c, a, "schedule-downtime", extra)


def cmd_recheck(c: Client, a: argparse.Namespace) -> None:
    extra: dict[str, Any] = {"force": True}
    if a.at:
        extra["next_check"] = parse_time(a.at)
    _run_action(c, a, "reschedule-check", extra)


def cmd_comment(c: Client, a: argparse.Namespace) -> None:
    extra: dict[str, Any] = {"author": a.author, "comment": a.comment}
    if a.expiry:
        extra["expiry"] = parse_time(a.expiry)
    _run_action(c, a, "add-comment", extra)


def cmd_remove_named(c: Client, a: argparse.Namespace) -> None:
    """remove-downtime / remove-comment by full object name (host!service!uuid)."""
    key = "downtime" if a.cmd == "remove-downtime" else "comment"
    if not a.yes:
        print(f"dry run: re-run with --yes to remove {key} {a.name}", file=sys.stderr)
        return
    body: dict[str, Any] = {key: a.name}
    if a.author:
        body["author"] = a.author
    results = c.action(f"remove-{key}", body)
    for r in results:
        print(f"{r.get('code')} {r.get('status')}")
    if any(int(r.get("code", 0)) >= 300 for r in results):
        raise IcingaError("remove failed")


# --- parser -------------------------------------------------------------------


def _add_target_args(s: argparse.ArgumentParser) -> None:
    s.add_argument("--host", help="host object name (exact)")
    s.add_argument("--service", help="service name on that host (exact); omit to target the host")
    s.add_argument("--filter", help="Icinga filter expression instead of --host/--service")
    s.add_argument("--var", action="append", metavar="K=V",
                   help="filter_vars for --filter (repeatable). k=v is a string; k:=v is raw JSON "
                        "(numbers/bools). Note host.vars.site_id is a string: --var site=11")
    s.add_argument("--type", choices=["Host", "Service"], help="object type for --filter (guessed if omitted)")
    s.add_argument("--yes", action="store_true", help="actually perform the action (default is a dry run)")
    s.add_argument("--max-objects", type=int, default=25,
                   help="refuse if the filter matches more than this many objects (default 25)")


def _add_author_args(s: argparse.ArgumentParser, comment_required: bool = True) -> None:
    s.add_argument("--author", required=True, help="who is doing this (your name / login)")
    s.add_argument("--comment", required=comment_required, help="why")


def _common_parser(suppress: bool) -> argparse.ArgumentParser:
    """Global flags. Subcommands get a suppressed-default copy so a flag given before the
    subcommand name (`--timeout 10 hosts`) isn't reset to its default by the subparser."""
    def d(value: Any) -> Any:
        return argparse.SUPPRESS if suppress else value
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=d(False), help="raw JSON output")
    common.add_argument("--csv", action="store_true", default=d(False), help="CSV output")
    common.add_argument("--all-columns", action="store_true", default=d(False),
                        help="show every field, not the curated set")
    common.add_argument("--show-secrets", action="store_true", default=d(False),
                        help="do not redact SNMP communities in host vars / check output")
    common.add_argument("--base-url", default=d(None), help=f"override {ENV_URL}")
    common.add_argument("--insecure", action="store_true", default=d(False),
                        help=f"disable TLS verification (or set {ENV_INSECURE}=1); prefer {ENV_CA}")
    common.add_argument("--timeout", type=int, default=d(60), help="HTTP timeout seconds (default 60)")
    return common


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, parents=[_common_parser(False)],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    _add = sub.add_parser
    common = _common_parser(True)

    def add_parser(name, **kw):
        return _add(name, parents=[common], conflict_handler="resolve", **kw)
    sub.add_parser = add_parser

    s = sub.add_parser("problems", help="hosts DOWN + services not OK (hard, unacked, no downtime)")
    s.add_argument("--include-acked", action="store_true")
    s.add_argument("--include-downtime", action="store_true")
    s.add_argument("--include-down-hosts", action="store_true",
                   help="also list services whose host is DOWN (cascade noise, hidden by default)")
    s.add_argument("--soft", action="store_true", help="include SOFT states (default HARD only)")
    s.add_argument("--group", help="host/service group name")
    s.add_argument("--site-id", help="host.vars.site_id (AMS sites.id)")
    s.add_argument("--match", help="glob or substring over host/service name and display_name "
                                   "(a service also matches on its host's name)")
    s.add_argument("--fresh", metavar="DUR", help="only problems that started within e.g. 48h, 7d")
    s.set_defaults(fn=cmd_problems)

    s = sub.add_parser("hosts", help="list hosts")
    s.add_argument("--down", action="store_true", help="only hosts not UP (hard, unacked, no downtime)")
    s.add_argument("--include-acked", action="store_true")
    s.add_argument("--include-downtime", action="store_true")
    s.add_argument("--soft", action="store_true")
    s.add_argument("--group", help="hostgroup name")
    s.add_argument("--site-id")
    s.add_argument("--match", help="glob or substring over name/display_name")
    s.set_defaults(fn=cmd_hosts)

    s = sub.add_parser("host", help="one host with all attrs and its services")
    s.add_argument("host", help="exact host name, or a unique glob/substring")
    s.set_defaults(fn=cmd_host)

    s = sub.add_parser("services", help="list services")
    s.add_argument("--host", help="exact host name")
    s.add_argument("--state", choices=list(SERVICE_STATE_ARG))
    s.add_argument("--problems", action="store_true", help="not OK, hard, unacked, no downtime")
    s.add_argument("--include-acked", action="store_true")
    s.add_argument("--include-downtime", action="store_true")
    s.add_argument("--soft", action="store_true")
    s.add_argument("--group", help="servicegroup name")
    s.add_argument("--match", help="glob or substring over service name/display_name, or the host's "
                                   "(host part skipped with --host)")
    s.add_argument("--all", action="store_true", help="really list every service")
    s.set_defaults(fn=cmd_services)

    s = sub.add_parser("service", help="one service with full check output and perfdata")
    s.add_argument("host")
    s.add_argument("service")
    s.set_defaults(fn=cmd_service)

    s = sub.add_parser("downtimes", help="list downtimes")
    s.add_argument("--host")
    s.add_argument("--active", action="store_true", help="only started and not yet ended")
    s.set_defaults(fn=cmd_downtimes)

    s = sub.add_parser("comments", help="list comments (acks create one too)")
    s.add_argument("--host")
    s.set_defaults(fn=cmd_comments)

    s = sub.add_parser("groups", help="host or service groups")
    s.add_argument("kind", nargs="?", default="hostgroups", choices=["hostgroups", "servicegroups"])
    s.set_defaults(fn=cmd_groups)

    s = sub.add_parser("status", help="/v1/status (daemon + component stats)")
    s.add_argument("type", nargs="?", help="e.g. CIB, IcingaApplication, ApiListener, IdoMysqlConnection")
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser("types", help="/v1/types object types and fields")
    s.add_argument("type", nargs="?")
    s.set_defaults(fn=cmd_types)

    s = sub.add_parser("raw", help="any /v1 path, e.g. 'objects/hostgroups' or 'status/CIB'")
    s.add_argument("path")
    s.add_argument("--data", help="JSON body; with GET/DELETE it is sent via X-HTTP-Method-Override")
    s.add_argument("--method", choices=["GET", "POST", "PUT", "DELETE"])
    s.add_argument("--yes", action="store_true",
                   help="send a non-GET or /actions/* request (default is a dry run)")
    s.set_defaults(fn=cmd_raw)

    s = sub.add_parser("ack", help="acknowledge a problem")
    _add_target_args(s)
    _add_author_args(s)
    s.add_argument("--expiry", help="auto-remove at: +2h, YYYY-MM-DD HH:MM, epoch")
    s.add_argument("--sticky", action="store_true", help="stay acked across state changes until OK")
    s.add_argument("--notify", action="store_true", help="send acknowledgement notification")
    s.add_argument("--persistent", action="store_true", help="keep the ack comment after recovery")
    s.set_defaults(fn=cmd_ack)

    s = sub.add_parser("unack", help="remove an acknowledgement")
    _add_target_args(s)
    s.add_argument("--author", help="who is doing this")
    s.set_defaults(fn=cmd_unack)

    s = sub.add_parser("downtime", help="schedule a downtime")
    _add_target_args(s)
    _add_author_args(s)
    s.add_argument("--start", default="now", help="now (default), +30m, epoch, or YYYY-MM-DD HH:MM")
    s.add_argument("--end", help="same formats as --start")
    s.add_argument("--duration", help="e.g. 2h, 90m, 1d (instead of --end); with --flexible, how long it "
                                         "lasts once triggered (default end - start)")
    s.add_argument("--flexible", action="store_true", help="flexible downtime (starts on first problem)")
    s.add_argument("--all-services", action="store_true", help="host target: also downtime all its services")
    s.add_argument("--child-options", choices=["DowntimeNoChildren", "DowntimeTriggeredChildren",
                                               "DowntimeNonTriggeredChildren"])
    s.set_defaults(fn=cmd_downtime)

    s = sub.add_parser("remove-downtime", help="remove a downtime by its full name (see `downtimes`)")
    s.add_argument("name")
    s.add_argument("--author")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_remove_named)

    s = sub.add_parser("recheck", help="force an immediate recheck")
    _add_target_args(s)
    s.add_argument("--at", help="schedule for a time instead of now")
    s.set_defaults(fn=cmd_recheck)

    s = sub.add_parser("comment", help="add a comment")
    _add_target_args(s)
    _add_author_args(s)
    s.add_argument("--expiry")
    s.set_defaults(fn=cmd_comment)

    s = sub.add_parser("remove-comment", help="remove a comment by its full name (see `comments`)")
    s.add_argument("name")
    s.add_argument("--author")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_remove_named)

    return p


def main(argv: list[str] | None = None) -> int:
    _load_infowest_env()
    args = build_parser().parse_args(argv)
    base = args.base_url or os.environ.get(ENV_URL) or DEFAULT_URL
    user = os.environ.get(ENV_USER)
    password = os.environ.get(ENV_PASSWORD)
    if not user or not password:
        print(f"error: set {ENV_USER} and {ENV_PASSWORD} (see .env.sample)", file=sys.stderr)
        return 2
    if args.cmd == "raw" and not args.path.startswith("/"):
        args.path = "/" + args.path
    try:
        client = Client(base, user, password, ssl_context(args.insecure), timeout=args.timeout)
        client.show_secrets = args.show_secrets
        args.fn(client, args)
    except IcingaError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
