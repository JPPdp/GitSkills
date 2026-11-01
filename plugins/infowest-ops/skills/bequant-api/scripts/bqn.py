#!/usr/bin/env python3
"""Read-only CLI for the Bequant BQN REST API (traffic optimizer / QoE appliance).

GET requests only: the client refuses any other method, so nothing here can change
a rate policy, subscriber or group on the BQN. API reference: https://bqn-api-rest.readme.io
(spec R5.3-4169-1; checked live against InfoWest's BQN on R5.4.1).

InfoWest's BQN is built in (INSTANCES below). Auth is HTTP Basic. Credentials come from
the environment or ~/.config/infowest/.env:

  BQN_USER, BQN_PASSWORD                    the built-in BQN
  BQN_URL                                   optional: use another address instead
  BQN_<SLUG>_URL / _USER / _PASSWORD        another BQN, picked with --instance <slug>
  BQN_CA_BUNDLE (or BQN_<SLUG>_CA_BUNDLE)   CA file, for a BQN with its own certificate
  BQN_INSECURE=1                            last resort: skip TLS verification

Bequant's factory certificate is accepted by fingerprint, so it needs no setting.

The password is never printed or logged.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import os
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

API_PREFIX = "/api/v1"
DEFAULT_PORT = 3443

# Built-in BQNs, slug -> base URL; BQN_<SLUG>_URL in the env adds or overrides one.
INSTANCES: dict[str, str] = {"tdc": "https://bqn-tdc.infowest.com:3443"}
# Used when no --instance is given. It also accepts the unslugged BQN_* names.
DEFAULT_INSTANCE = "tdc"

# SHA-256 of the certificate Bequant ships (CN=bequant.com, no SAN, expires 2028-01-29).
# Its name never matches a BQN's address, so normal verification can't pass even with it
# as the CA. Other BQNs may well carry the same key, so this is weaker than a real cert.
FACTORY_CERT_SHA256 = "db4f3ce62f6c2532c41f3dfc16afda089947fe3b534431bbf88613267a1cfb86"
# Built-in BQNs still serving it. Take a BQN out once it has its own certificate, or
# whoever holds the factory key can keep impersonating it.
FACTORY_CERT_INSTANCES = {"tdc"}

# Per-resource time-series: CLI name -> path suffix. Which scopes offer it.
SERIES = {
    "bandwidth": ("bandwidth", {"ip", "id"}),
    "congestion": ("congestion", {"ip", "id", "group", "node"}),
    "dpi-down": ("dpiDownlink", {"ip", "id", "node"}),
    "dpi-up": ("dpiUplink", {"ip", "id", "node"}),
    "flows": ("flows", {"ip", "id", "group", "node"}),
    "latency": ("latency", {"ip", "id", "group", "node"}),
    "retransmission": ("retransmission", {"ip", "id", "group", "node"}),
    "max-speed": ("trafficAtMaxSpeed", {"ip", "id", "group", "node"}),
    "volume": ("volume", {"ip", "id", "group", "node"}),
}
# Column labels per series field: (label, unit).
FIELD_LABELS = {
    "bandwidth": {"dataDownlink": "down_mbps", "dataUplink": "up_mbps"},
    "congestion": {"dataDownlink": "congestion_pct"},
    "flows": {"flowsCreated": "flows_created", "flowsActive": "flows_active"},
    "latency": {"dataDownlink": "access_ms", "dataUplink": "internet_ms"},
    "retransmission": {"dataDownlink": "access_rtx_pct", "dataUplink": "internet_rtx_pct"},
    "max-speed": {"dataDownlink": "at_max_speed_pct"},
    "volume": {"dataDownlink": "down_mb", "dataUplink": "up_mb"},
}
# Series columns where a total over the window means something (per-interval amounts).
# flows_active is a gauge of open flows, so summing it across points is meaningless.
SUMMED_LABELS = {"down_mb", "up_mb", "flows_created"}

BULK_METRICS = ["accessRtx", "inetRtx", "accessRttMin", "accessRttMed", "accessRttP80",
                "inetRttMin", "accessCongestion", "upVolume", "dnVolume"]
# Volumes are summed across the window; every other bulk metric is averaged.
BULK_SUMMED = {"upVolume", "dnVolume"}
BULK_SCOPES = {"subscribers": ("subscribers", "subscriberIp"),
               "ids": ("subscriberIds", "subscriberId"),
               "groups": ("subscriberGroups", "subscriberGroupName")}
# The docs say subscriberGroupName; R5.4.1 sends subscriberGroup.
KEY_ALIASES = {"subscriberGroupName": ("subscriberGroupName", "subscriberGroup")}

# Group kinds, read from the name (the API's own type is just "generic" for most).
# account and dual-stack groups are one customer each, so group listings hide them
# unless asked for.
GROUP_KINDS = ["site", "bng", "account", "dual-stack", "all-subscribers", "other"]
CUSTOMER_KINDS = {"account", "dual-stack"}


class BqnError(Exception):
    """A user-facing error with an already-readable message."""


class NotFound(BqnError):
    """The BQN answered 404."""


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


# --- connection ----------------------------------------------------------------

def _env(slug: str | None, suffix: str) -> str:
    if slug:
        return os.environ.get(f"BQN_{slug.upper()}_{suffix}", "")
    return os.environ.get(f"BQN_{suffix}", "")


def resolve_instance(slug: str | None) -> tuple[str, str, str, str]:
    """Return (base_url, user, password, ca_bundle) for the default BQN or a named one."""
    slug = (slug or os.environ.get("BQN_DEFAULT_INSTANCE") or DEFAULT_INSTANCE).lower()
    default = slug == DEFAULT_INSTANCE

    def setting(suffix: str) -> str:
        # Only the default BQN falls back to the unslugged names: another BQN must never
        # be sent this one's password.
        return _env(slug, suffix) or (_env(None, suffix) if default else "")

    url = setting("URL") or INSTANCES.get(slug, "")
    user, password = setting("USER"), setting("PASSWORD")
    ca = _env(slug, "CA_BUNDLE") or _env(None, "CA_BUNDLE")
    prefix = "BQN_" if default else f"BQN_{slug.upper()}_"
    missing = [prefix + n for n, v in (("URL", url), ("USER", user), ("PASSWORD", password)) if not v]
    if missing:
        raise BqnError(f"missing {', '.join(missing)}: set them in ~/.config/infowest/.env "
                       "(see the skill's .env.sample)")
    parsed = urllib.parse.urlsplit(url if "://" in url else "https://" + url)
    if parsed.scheme != "https":
        raise BqnError(f"{prefix}URL must be https (the BQN REST API is HTTPS-only)")
    try:
        port = parsed.port
    except ValueError:
        raise BqnError(f"{prefix}URL has a bad port; write an IPv6 address in brackets, "
                       "e.g. [2001:db8::1]:3443") from None
    if not parsed.hostname:
        raise BqnError(f"{prefix}URL has no host")
    netloc = parsed.netloc if port else f"{parsed.hostname}:{DEFAULT_PORT}"
    if ":" in parsed.hostname and not port:
        netloc = f"[{parsed.hostname}]:{DEFAULT_PORT}"
    return f"https://{netloc}", user, password, ca


def _base_context(cafile: str | None = None, cadata: bytes | None = None) -> ssl.SSLContext:
    """Default context plus the plain-RSA AES-GCM suites, the best the BQN offers (TLS 1.2
    only). Many Python 3.10+ builds leave them out and can't connect without this."""
    ctx = ssl.create_default_context(cafile=cafile, cadata=cadata)
    ctx.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20:AES256-GCM-SHA384:AES128-GCM-SHA256")
    return ctx


def ssl_context(ca: str, insecure: bool) -> ssl.SSLContext:
    # Prefer a CA bundle over disabling verification.
    ctx = _base_context(cafile=ca or None)
    if insecure or os.environ.get("BQN_INSECURE") == "1":
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


def factory_cert_allowed(base_url: str, ca: str) -> bool:
    """The factory certificate counts only for the listed BQNs, and never once a CA bundle
    says what to trust instead."""
    return not ca and base_url in {INSTANCES[slug] for slug in FACTORY_CERT_INSTANCES}


def factory_cert_context(base_url: str) -> ssl.SSLContext | None:
    """Return a context trusting exactly the BQN's factory certificate, or None if the
    server presents anything else. No credentials are sent to find out."""
    parsed = urllib.parse.urlsplit(base_url)
    peek = _base_context()
    peek.check_hostname = False
    peek.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((parsed.hostname or "", parsed.port or DEFAULT_PORT), 10) as raw, \
                peek.wrap_socket(raw, server_hostname=parsed.hostname) as tls:
            der = tls.getpeercert(binary_form=True) or b""
    except (OSError, ValueError):
        return None
    if hashlib.sha256(der).hexdigest() != FACTORY_CERT_SHA256:
        return None
    ctx = _base_context(cadata=der)
    ctx.check_hostname = False  # the certificate itself is the identity here
    # Python 3.13 turns on strict X.509 checks that old certificates can fail.
    ctx.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
    return ctx


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib would resend the Basic auth header to wherever a 3xx points (another host,
    plain http); the BQN API never redirects, so surface the 3xx as an error instead."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def split_raw_path(path: str) -> tuple[str, dict[str, str]]:
    """Split a user-given API path into (path, inline query); refuse anything that could
    leave /api/v1 (.., encoded slashes or dots, //, a full URL, a #fragment)."""
    if "#" in path or "://" in path:
        raise BqnError(f"raw takes an /api/v1 path, not a URL or #fragment: {path!r}")
    path, _, qs = path.partition("?")
    low = path.lower()
    segments = path.split("/")
    if "%2f" in low or "%2e" in low or "%5c" in low or "\\" in path or "//" in path \
            or any(s in (".", "..") for s in segments):
        raise BqnError(f"refusing path {path!r}: no '.', '..', '//' or encoded / . \\ segments")
    # Encode spaces and the like (group names have them); keep existing %XX escapes.
    path = urllib.parse.quote(path, safe="/%:@!$&'()*+,;=-._~")
    return path, dict(urllib.parse.parse_qsl(qs, keep_blank_values=True))


class Client:
    def __init__(self, base_url: str, user: str, password: str, ctx: ssl.SSLContext,
                 timeout: int = 120, allow_factory_cert: bool = False) -> None:
        self.base_url = base_url.rstrip("/")
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self._auth = f"Basic {token}"
        self.timeout = timeout
        self.allow_factory_cert = allow_factory_cert
        self._use_context(ctx)

    def _use_context(self, ctx: ssl.SSLContext) -> None:
        self._opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx),
                                                   _NoRedirect())

    def _open(self, req: urllib.request.Request) -> bytes:
        """Send the request; if the certificate fails normal checks, retry once trusting
        the BQN factory certificate when that is what the server has."""
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError:
            raise
        except urllib.error.URLError as exc:
            if not self.allow_factory_cert or not isinstance(exc.reason, ssl.SSLCertVerificationError):
                raise
            ctx = factory_cert_context(self.base_url)
            if ctx is None:
                raise
        self._use_context(ctx)
        with self._opener.open(req, timeout=self.timeout) as resp:
            return resp.read()

    def get(self, path: str, query: dict[str, Any] | None = None) -> Any:
        return self._request("GET", path, query)

    def _request(self, method: str, path: str, query: dict[str, Any] | None) -> Any:
        if method != "GET":
            # The skill is read-only by design; BQN writes change customer service.
            raise BqnError(f"refusing {method}: this CLI only reads from the BQN")
        if not path.startswith("/"):
            path = "/" + path
        if path.startswith(API_PREFIX + "/"):
            path = path[len(API_PREFIX):]
        url = self.base_url + API_PREFIX + path
        q = {k: v for k, v in (query or {}).items() if v is not None and v != ""}
        if q:
            url += "?" + urllib.parse.urlencode(q)
        req = urllib.request.Request(url, method="GET", headers={
            "Authorization": self._auth, "Accept": "application/json"})
        try:
            raw = self._open(req)
        except urllib.error.HTTPError as exc:
            if 300 <= exc.code < 400:
                raise BqnError(f"HTTP {exc.code} redirect on {path} to {exc.headers.get('Location')!r}; "
                               "not followed (it would resend the credentials). Check BQN_URL") from None
            detail = _error_detail(exc)
            if exc.code == 401:
                raise BqnError(f"401 on {path}: wrong user/password, the REST API is disabled on "
                               "this BQN, or this client IP isn't in its allowed list") from None
            if exc.code == 404:
                raise NotFound(f"404 on {path}: not found{detail}") from None
            if exc.code == 400:
                raise BqnError(f"400 on {path}: bad parameter{detail}") from None
            if exc.code == 500 and "duration" in q:
                hint = ("the BQN gives up after 10 seconds: use a shorter --duration, a longer "
                        "--interval or a more recent --from" if "expired" in detail else
                        "check that --from isn't in the future or older than about 30 days, "
                        "then try a shorter --duration")
                raise BqnError(f"500 on {path}{detail}; {hint}") from None
            if exc.code == 500 and "expired" in detail:
                raise BqnError(f"500 on {path}{detail}; the BQN gives up after 10 seconds: use a "
                               "shorter --period") from None
            raise BqnError(f"HTTP {exc.code} on {path}{detail}") from None
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, ssl.SSLCertVerificationError):
                if reason.verify_code == 10:  # X509_V_ERR_CERT_HAS_EXPIRED
                    raise BqnError(f"the certificate on {self.base_url} has expired (Bequant's factory "
                                   "one does on 2028-01-29). The BQN needs a new certificate; "
                                   "--insecure is the last resort") from None
                raise BqnError(f"TLS verification failed for {self.base_url}: {reason.verify_message}. "
                               "If this BQN has its own certificate, set BQN_CA_BUNDLE to its CA; "
                               "--insecure is the last resort") from None
            hint = ("; the BQN management address is only reachable on the InfoWest network/VPN"
                    if isinstance(reason, (TimeoutError, socket.timeout, ConnectionRefusedError)) else "")
            raise BqnError(f"cannot reach {self.base_url}: {reason}{hint}") from None
        except (TimeoutError, socket.timeout):
            raise BqnError(f"timed out after {self.timeout}s on {path}; try a shorter window") from None
        return json.loads(raw) if raw else None


def _error_detail(exc: urllib.error.HTTPError) -> str:
    try:
        body = json.loads(exc.read() or b"{}")
    except (ValueError, OSError):
        return ""
    # The docs show the fields at the top level; the BQN wraps them in "error".
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        body = body["error"]
    if isinstance(body, dict) and body.get("message"):
        return f" ({body['message']}, subCode {body.get('subCode')})"
    return ""


# --- formatting ------------------------------------------------------------------

def fmt_ts(ts: Any, utc: bool) -> str:
    try:
        n = float(ts)
    except (TypeError, ValueError):
        return str(ts)
    if n > 1e12:  # milliseconds
        n /= 1000
    dt = datetime.fromtimestamp(n, tz=timezone.utc)
    if not utc:
        dt = dt.astimezone()
    return dt.strftime("%Y-%m-%d %H:%M")


def na(v: Any) -> Any:
    return None if isinstance(v, (int, float)) and v == -1 else v


def rnd(v: Any) -> Any:
    return round(v, 2) if isinstance(v, float) else v


def emit(rows: list[dict[str, Any]], fmt: str, columns: list[str] | None = None) -> None:
    if fmt == "json":
        print(json.dumps(rows, indent=2))
        return
    if not rows:
        print("(no results)")
        return
    cols = columns or list(dict.fromkeys(k for r in rows for k in r))

    def cell(v: Any) -> str:
        if v is None:
            return ""
        if isinstance(v, (list, dict)):
            return json.dumps(v)
        return str(rnd(v))

    if fmt == "csv":
        w = csv.writer(sys.stdout, lineterminator="\n")
        w.writerow(cols)
        for r in rows:
            w.writerow([cell(r.get(c)) for c in cols])
        return
    table = [[cell(r.get(c)) for c in cols] for r in rows]
    widths = [min(60, max(len(c), *(len(t[i]) for t in table))) for i, c in enumerate(cols)]
    print("  ".join(c.ljust(widths[i]) for i, c in enumerate(cols)))
    print("  ".join("-" * w for w in widths))
    for t in table:
        # The last column can run long without breaking the alignment.
        print("  ".join(v if i == len(t) - 1 else v[:60].ljust(widths[i]) for i, v in enumerate(t)))


def out_fmt(args: argparse.Namespace) -> str:
    return "json" if args.json else "csv" if args.csv else "table"


# --- subscriber groups -----------------------------------------------------------

def group_kind(name: str) -> str:
    """Classify a group by its name; InfoWest's come from the RADIUS NAS-ID."""
    if name == "all-subscribers":
        return "all-subscribers"
    if name.startswith("DS-"):
        return "dual-stack"
    bare = name.strip('"')
    if re.search(r"(^|;)account[=-]", bare):  # before site: "site=1;account=2" is one customer
        return "account"
    if re.match(r"site[=-]\d", bare):
        return "site"
    if re.search(r"ASR\d", bare):
        return "bng"
    return "other"


def group_name(name: str) -> str:
    """Accept 540 or site=540 for the BQN's "site=540", whose quotes are part of the name."""
    name = name.strip()
    if name.isdigit():
        name = f"site={name}"
    return f'"{name}"' if re.match(r"(site|account)[=-]\d", name) else name


def pick_kinds(arg: str | None) -> set[str]:
    if not arg:
        return set(GROUP_KINDS) - CUSTOMER_KINDS
    if arg == "any":
        return set(GROUP_KINDS)
    kinds = {k.strip() for k in arg.split(",")}
    bad = kinds - set(GROUP_KINDS)
    if bad:
        raise BqnError(f"unknown --kind {', '.join(sorted(bad))}; choose from "
                       f"{', '.join(GROUP_KINDS)} or any")
    return kinds


def filter_groups(items: list[dict[str, Any]], arg: str | None) -> list[dict[str, Any]]:
    kinds = pick_kinds(arg)
    kept = [i for i in items if group_kind(str(item_key(i, "subscriberGroupName"))) in kinds]
    if not arg and len(kept) < len(items):
        print(f"note: hid {len(items) - len(kept)} single-customer groups; --kind any shows them",
              file=sys.stderr)
    return kept


def item_key(item: dict[str, Any], key: str) -> Any:
    return next((item[k] for k in KEY_ALIASES.get(key, (key,)) if k in item), None)


# --- commands --------------------------------------------------------------------

def scope_path(args: argparse.Namespace) -> tuple[str, str]:
    """Return (scope, path prefix) from --ip/--id/--group/--node."""
    if args.ip:
        return "ip", "/subscribers/" + urllib.parse.quote(args.ip, safe="")
    if args.id:
        return "id", "/subscriberIds/" + urllib.parse.quote(args.id, safe="")
    if args.group:
        return "group", "/subscriberGroups/" + urllib.parse.quote(group_name(args.group), safe="")
    return "node", "/node"


def cmd_subscriber(c: Client, args: argparse.Namespace) -> None:
    if args.ip:
        data = [c.get("/subscribers/" + urllib.parse.quote(args.ip, safe=""))]
    else:
        data = (c.get("/subscriberIds/" + urllib.parse.quote(args.id, safe="") + "/subscribers")
                or {}).get("items", [])
    if out_fmt(args) == "json":
        print(json.dumps(data, indent=2))
        return
    for i, sub in enumerate(data):
        if i:
            print()
        for k, v in sub.items():
            print(f"{k:18} {json.dumps(v) if isinstance(v, (dict, list)) else v}")


SUB_COLS = ["subscriberIp", "subscriberId", "userName", "policyRate", "policyAssignedBy",
            "subscriberBlock", "subscriberGroups"]


def cmd_subscribers(c: Client, args: argparse.Namespace) -> None:
    group = group_name(args.group) if args.group else None
    items = (c.get("/subscribers", {"subscriberGroup": group}) or {}).get("items", [])
    if group and not items:
        # The BQN answers an unknown group with an empty list; this 404s if it's a typo.
        c.get("/subscriberGroups/" + urllib.parse.quote(group, safe=""))
    if args.policy:
        items = [s for s in items if s.get("policyRate") == args.policy]
    if args.blocked:
        items = [s for s in items if s.get("subscriberBlock")]
    if args.count:
        print(len(items))
        return
    emit(items, out_fmt(args), None if args.json else SUB_COLS)


def cmd_groups(c: Client, args: argparse.Namespace) -> None:
    if args.name is not None:
        data = c.get("/subscriberGroups/" + urllib.parse.quote(group_name(args.name), safe="")) or {}
        if out_fmt(args) == "json":
            print(json.dumps(data, indent=2))
            return
        for k, v in data.items():
            if isinstance(v, list) and len(v) > 20 and not args.full:
                v = f"[{len(v)} entries; --full or --json to list]"
            print(f"{k:22} {json.dumps(v) if isinstance(v, (dict, list)) else v}")
        return
    items = (c.get("/subscriberGroups") or {}).get("items", [])
    if args.type:
        items = [g for g in items if g.get("subscriberGroupType") == args.type]
    # An explicit --type dual-stack already asks for customer groups; "generic" doesn't,
    # since account groups share that type with sites.
    items = filter_groups(items, args.kind or ("dual-stack" if args.type == "dual-stack" else None))
    if args.json:
        print(json.dumps(items, indent=2))
        return
    rows = [{"name": g.get("subscriberGroupName"), "kind": group_kind(str(g.get("subscriberGroupName"))),
             "type": g.get("subscriberGroupType"),
             "policyRate": g.get("policyRate"), "members": len(g.get("subscriberAll") or []),
             "ranges": len(g.get("subscriberRanges") or []), "vlanIds": g.get("vlanIds")}
            for g in items]
    emit(sorted(rows, key=lambda r: str(r["name"])), out_fmt(args))


def cmd_policies(c: Client, args: argparse.Namespace) -> None:
    if args.name is not None:
        items = [c.get("/policies/rate/" + urllib.parse.quote(args.name, safe=""))]
    else:
        items = (c.get("/policies/rate", {"policyId": args.policy_id}) or {}).get("items", [])
    if args.json:
        print(json.dumps(items, indent=2))
        return
    rows = []
    for p in items:
        dn, up = p.get("rateLimitDownlink") or {}, p.get("rateLimitUplink") or {}
        rows.append({"policyName": p.get("policyName"), "policyId": p.get("policyId"),
                     "down_kbps": dn.get("rate"), "down_burst_kbps": dn.get("burstRate"),
                     "up_kbps": up.get("rate"), "up_burst_kbps": up.get("burstRate"),
                     "congestionMgmt": dn.get("congestionMgmt"), "flowLimit": p.get("flowLimit")})
    emit(sorted(rows, key=lambda r: str(r["policyName"])), out_fmt(args))


def cmd_series(c: Client, args: argparse.Namespace) -> None:
    scope, prefix = scope_path(args)
    suffix, scopes = SERIES[args.metric]
    if scope not in scopes:
        raise BqnError(f"'{args.metric}' isn't available per {scope}; it is for: "
                       + ", ".join(sorted(scopes)))
    data = c.get(f"{prefix}/{suffix}", {"interval": args.interval, "period": args.period}) or {}
    if scope != "node" and not has_data(data):
        # An unknown IP, ID or group gets a 200 full of -1. The plain lookup does 404.
        try:
            c.get(prefix + ("/subscribers" if scope == "id" else ""))
        except NotFound:
            raise BqnError(f"the BQN has no such {scope}, and no data under it for this period") from None
        print(f"note: the {scope} exists but has no {args.metric} data in this period", file=sys.stderr)
    if args.json:
        print(json.dumps(data, indent=2))
        return
    ts = data.get("timestamp") or []
    if args.metric.startswith("dpi"):
        # Total MB per category over the window, biggest first.
        totals = [{"category": category(cat.get("name")),
                   "mbytes": sum(x for x in (cat.get("usage") or []) if isinstance(x, (int, float)) and x > 0)}
                  for cat in data.get("categories") or []]
        grand = sum(t["mbytes"] for t in totals) or 1
        for t in totals:
            t["share_pct"] = 100 * t["mbytes"] / grand
        totals.sort(key=lambda t: -t["mbytes"])
        emit(totals[: args.top] if args.top else totals, out_fmt(args))
        return
    labels = FIELD_LABELS[args.metric]
    rows = []
    for i, t in enumerate(ts):
        row: dict[str, Any] = {"time": fmt_ts(t, args.utc)}
        for field, label in labels.items():
            arr = data.get(field) or []
            v = arr[i] if i < len(arr) else None
            row[label] = na(v)
        rows.append(row)
    if args.summary:
        rows = summarize(rows, list(labels.values()))
    emit(rows, out_fmt(args))


def has_data(series: dict[str, Any]) -> bool:
    """True if any value in a series response is real. DPI marks "no data" by having no
    categories or only zeros."""
    if "categories" in series:
        return any(x and x > 0 for cat in series["categories"] or [] for x in cat.get("usage") or [])
    return any(v is not None and v != -1 for k, arr in series.items()
               if k != "timestamp" and isinstance(arr, list) for v in arr)


def category(name: Any) -> Any:
    # Bequant calls the remainder "REST", which reads like the REST API.
    return "(other/unclassified)" if name == "REST" else name


def summarize(rows: list[dict[str, Any]], cols: list[str]) -> list[dict[str, Any]]:
    out = []
    for col in cols:
        vals = [r[col] for r in rows if isinstance(r.get(col), (int, float))]
        if not vals:
            out.append({"field": col, "points": 0})
            continue
        s = {"field": col, "points": len(vals), "min": min(vals), "avg": sum(vals) / len(vals),
             "max": max(vals)}
        if col in SUMMED_LABELS:
            s["total"] = sum(vals)
        out.append(s)
    return out


def cmd_bulk_metrics(c: Client, args: argparse.Namespace) -> None:
    path, key = BULK_SCOPES[args.scope]
    metrics = args.metrics.split(",") if args.metrics else BULK_METRICS
    bad = [m for m in metrics if m not in BULK_METRICS]
    if bad:
        raise BqnError(f"unknown metric(s) {', '.join(bad)}; choose from {', '.join(BULK_METRICS)}")
    if args.sort and args.sort not in metrics:
        raise BqnError(f"--sort {args.sort} must be one of the requested metrics")
    if args.min_mb is not None and "dnVolume" not in metrics:
        raise BqnError("--min-mb filters on dnVolume; add it to --metrics")
    # One point for the whole window: the BQN aggregates it itself, several times faster.
    data = c.get(f"/metrics/{path}", {"from": args.start, "duration": args.duration,
                                      "metrics": ",".join(metrics),
                                      "interval": args.interval or args.duration}) or {}
    if args.scope == "groups":
        data["items"] = filter_groups(data.get("items") or [], args.kind)
    ranked = []  # (row, API item) pairs, so --json gets the same filter, order and cut
    for item in data.get("items") or []:
        row: dict[str, Any] = {key: item_key(item, key)}
        for m in metrics:
            vals = [v for v in item.get(m) or [] if isinstance(v, (int, float)) and v != -1]
            if not vals:
                row[m] = None
            elif m in BULK_SUMMED:
                row[m] = sum(vals)
            else:
                row[m] = sum(vals) / len(vals)
        ranked.append((row, item))
    if args.min_mb is not None:
        ranked = [x for x in ranked if (x[0]["dnVolume"] or 0) >= args.min_mb]
    if args.sort:
        ranked.sort(key=lambda x: (x[0].get(args.sort) is None, -(x[0].get(args.sort) or 0)))
    if args.top:
        ranked = ranked[: args.top]
    if args.json:
        print(json.dumps({**data, "items": [item for _, item in ranked]}, indent=2))
        return
    emit([row for row, _ in ranked], out_fmt(args), [key] + metrics)


def cmd_bulk_dpi(c: Client, args: argparse.Namespace) -> None:
    path, key = BULK_SCOPES[args.scope]
    field, vol_field = ("upDpi", "upVolume") if args.uplink else ("dnDpi", "dnVolume")
    window = {"from": args.start, "duration": args.duration,
              "interval": args.interval or 60}
    data = c.get(f"/dpi/{path}", {**window, "metrics": field, "categories": args.categories}) or {}
    if args.scope == "groups":
        data["items"] = filter_groups(data.get("items") or [], args.kind)
    # The DPI volume is a tiny sample (about 0.06% of traffic on R5.4.1), but its percentages
    # match the per-subscriber series. So take real volumes from /metrics and apply the shares
    # hour by hour; one point for the window would weight the hours by the sample instead.
    metrics = c.get(f"/metrics/{path}", {**window, "metrics": vol_field}) or {}
    if data.get("items") and metrics.get("timestamp") != data.get("timestamp"):
        raise BqnError("the BQN returned DPI and volume on different time grids, so the shares can't be "
                       "applied; start --from on the hour")
    real = {item_key(i, key): [v if isinstance(v, (int, float)) and v > 0 else 0
                               for v in i.get(vol_field) or []]
            for i in metrics.get("items") or []
            if args.scope != "groups"
            or group_kind(str(item_key(i, key))) in pick_kinds(args.kind)}
    sampled = {item_key(i, key): i for i in data.get("items") or []}
    if args.json:
        names = sorted(sampled, key=lambda n: -sum(real.get(n, [])))[: args.top or None]
        print(json.dumps({**data, "items": [sampled[n] for n in names]}, indent=2))
        return
    rows = []
    for name, vol in real.items():
        dpi = (sampled.get(name) or {}).get(field) or {}
        hit = [isinstance(v, (int, float)) and v > 0 for v in dpi.get("volume") or []]
        cats = []
        for cat in dpi.get("categories") or []:
            mb = sum(vol[i] * p / 100 for i, p in enumerate(cat.get("percent") or [])
                     if i < len(vol) and isinstance(p, (int, float)) and p > 0)
            if cat.get("name") != "REST":
                cats.append((cat.get("name"), mb))
        total = sum(vol)
        # Hours with no DPI sample say nothing about apps, so keep them out of the remainder.
        unsampled = sum(v for i, v in enumerate(vol) if i >= len(hit) or not hit[i])
        rest = max(0.0, total - unsampled - sum(mb for _, mb in cats))
        seen = any(hit)
        cats = sorted([*cats, (category("REST"), rest), ("(not sampled)", unsampled)],
                      key=lambda x: -x[1])
        top = "; ".join(f"{n} {100 * mb / total:.0f}%" for n, mb in cats[:5] if total and mb > 0)
        rows.append({key: name, "mbytes": total, "top_categories": top if seen else "(no app data)"})
    rows.sort(key=lambda r: -r["mbytes"])
    if args.top:
        rows = rows[: args.top]
    emit(rows, out_fmt(args))


def cmd_raw(c: Client, args: argparse.Namespace) -> None:
    query = {}
    for kv in args.query or []:
        k, sep, v = kv.partition("=")
        if not sep:
            raise BqnError(f"--query takes key=value, got {kv!r}")
        query[k] = v
    path, inline = split_raw_path(args.path)
    print(json.dumps(c.get(path, {**inline, **query}), indent=2))


# --- argument parsing --------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--instance", default=None,
                        help=f"BQN slug (default {DEFAULT_INSTANCE}; others read BQN_<SLUG>_URL/_USER/_PASSWORD)")
    common.add_argument("--insecure", action="store_true",
                        help="skip TLS verification (or BQN_INSECURE=1); prefer BQN_CA_BUNDLE")
    common.add_argument("--timeout", type=int, default=120, help="seconds per request (default 120)")
    g = common.add_mutually_exclusive_group()
    g.add_argument("--json", action="store_true", help="raw JSON")
    g.add_argument("--csv", action="store_true", help="CSV")

    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("subscriber", parents=[common], help="one subscriber's info by IP or ID")
    who = s.add_mutually_exclusive_group(required=True)
    who.add_argument("--ip", help="subscriber IPv4/IPv6")
    who.add_argument("--id", help="subscriberId")
    s.set_defaults(func=cmd_subscriber)

    s = sub.add_parser("subscribers", parents=[common], help="list subscribers (all, or one group)")
    s.add_argument("--group", help="only members of this subscriber group")
    s.add_argument("--policy", help="only subscribers on this rate policy (filtered locally)")
    s.add_argument("--blocked", action="store_true", help="only blocked subscribers")
    s.add_argument("--count", action="store_true", help="print the count only")
    s.set_defaults(func=cmd_subscribers)

    s = sub.add_parser("groups", parents=[common], help="list subscriber groups, or show one")
    s.add_argument("name", nargs="?", help="group to show; 540 or site=540 works for a site")
    s.add_argument("--type", help="filter by the BQN's subscriberGroupType (generic, dual-stack, ...)")
    s.add_argument("--kind", help="comma list of site, bng, account, dual-stack, all-subscribers, other, or any; "
                        "the default leaves out account and dual-stack (one customer each)")
    s.add_argument("--full", action="store_true", help="print long member lists in full")
    s.set_defaults(func=cmd_groups)

    s = sub.add_parser("policies", parents=[common], help="rate policies (list, or one by name)")
    s.add_argument("name", nargs="?", help="policy name")
    s.add_argument("--policy-id", help="filter by policyId")
    s.set_defaults(func=cmd_policies)

    s = sub.add_parser("series", parents=[common],
                       help="time series for one subscriber, group, or the whole node")
    s.add_argument("metric", choices=sorted(SERIES))
    who = s.add_mutually_exclusive_group()
    who.add_argument("--ip", help="subscriber IP")
    who.add_argument("--id", help="subscriberId")
    who.add_argument("--group", help="subscriber group name; 540 or site=540 works for a site")
    who.add_argument("--node", action="store_true", help="whole BQN (the default)")
    s.add_argument("--interval", type=int, default=60, help="minutes per point (default 60)")
    s.add_argument("--period", type=int, default=24, help="hours back (default 24, max 2232)")
    s.add_argument("--summary", action="store_true", help="min/avg/max (and totals) instead of points")
    s.add_argument("--top", type=int, help="dpi: show only the N biggest categories")
    s.add_argument("--utc", action="store_true", help="show times in UTC instead of local time")
    s.set_defaults(func=cmd_series)

    for name, func, helptext in (
            ("bulk-metrics", cmd_bulk_metrics, "QoE metrics for every subscriber/ID/group in one call"),
            ("bulk-dpi", cmd_bulk_dpi, "DPI app mix for every subscriber/ID/group in one call")):
        s = sub.add_parser(name, parents=[common], help=helptext)
        s.add_argument("scope", choices=sorted(BULK_SCOPES))
        s.add_argument("--from", dest="start", required=True,
                       help="start, YYYY-MM-DDTHH:MM[:SS][TZ]; no TZ = the BQN's local time")
        s.add_argument("--duration", type=int, default=60,
                       help="minutes (default 60; min 10, or 60 for bulk-dpi; about a day at most "
                            "before the BQN times out)")
        s.add_argument("--top", type=int, help="keep the first N rows after sorting")
        s.add_argument("--kind", help="groups only: comma list of site, bng, account, dual-stack, all-subscribers, other, or any; "
                        "the default leaves out account and dual-stack (one customer each)")
        s.add_argument("--interval", type=int,
                       help="minutes per point (default: bulk-metrics the whole window, bulk-dpi 60)")
        if name == "bulk-metrics":
            s.add_argument("--metrics", help="comma list, default all: " + ",".join(BULK_METRICS))
            s.add_argument("--min-mb", type=float, metavar="MB",
                           help="drop rows with less downlink than this, so idle ones don't top the ranking")
            s.add_argument("--sort", help="sort descending by this metric (e.g. accessRttP80)")
        else:
            s.add_argument("--categories", type=int, default=10, help="categories per item, 1-50 (default 10)")
            s.add_argument("--uplink", action="store_true", help="uplink DPI instead of downlink")
        s.set_defaults(func=func)

    s = sub.add_parser("raw", parents=[common], help="GET any /api/v1 path (read-only)")
    s.add_argument("path", help="e.g. /subscriberGroups or /node/latency")
    s.add_argument("--query", action="append", metavar="KEY=VALUE")
    s.set_defaults(func=cmd_raw)
    return p


def validate(args: argparse.Namespace) -> None:
    # An empty value would otherwise drop the scope silently (e.g. --group "" -> whole node).
    for opt in ("ip", "id", "group", "name", "policy", "policy_id", "type", "kind"):
        v = getattr(args, opt, None)
        if v is not None and not v.strip():
            raise BqnError(f"{'--' + opt.replace('_', '-') if opt != 'name' else 'name'} is empty")
    if args.cmd == "series":
        if args.interval < 1 or not 1 <= args.period <= 2232:
            raise BqnError("--interval must be >= 1 minute and --period 1..2232 hours")
        dpi = args.metric.startswith("dpi")
        if dpi and args.summary:
            raise BqnError("--summary doesn't apply to dpi metrics (they already print totals per app)")
        if args.top is not None and not dpi:
            raise BqnError("--top applies only to dpi-down / dpi-up")
    if args.cmd in ("bulk-metrics", "bulk-dpi"):
        floor = 10 if args.cmd == "bulk-metrics" else 60
        if not floor <= args.duration <= 133920:
            raise BqnError(f"--duration must be {floor}..133920 minutes for {args.cmd}")
        if args.kind and args.scope != "groups":
            raise BqnError("--kind applies only to the groups scope")
        if args.interval is not None and args.interval < floor:
            raise BqnError(f"--interval must be >= {floor} minutes for {args.cmd}")
        if args.cmd == "bulk-dpi" and not 1 <= args.categories <= 50:
            raise BqnError("--categories must be 1..50")


def main(argv: list[str] | None = None) -> int:
    _load_infowest_env()
    args = build_parser().parse_args(argv)
    try:
        validate(args)
        base, user, password, ca = resolve_instance(args.instance)
        client = Client(base, user, password, ssl_context(ca, args.insecure), timeout=args.timeout,
                        allow_factory_cert=factory_cert_allowed(base, ca))
        args.func(client, args)
    except BqnError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
