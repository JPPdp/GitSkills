#!/usr/bin/env python3
"""Read-only CLI for the Ubiquiti UISP (UNMS) servers InfoWest and FFH run.

GET-only: devices, airMax/airFiber subscriber radios and their APs, the live
per-AP station table, OLTs and ONUs (optical power, PON port, parent OLT),
sites, outages, and a raw GET for anything else. No writes of any kind.

Instances live in INSTANCES below: four InfoWest regional servers (ovr, stg,
cdc, rch: wireless only) and Fiber Fast Homes (ffh: UBNT OLTs and ONUs,
reachable only over the FFH VPN). Each takes UISP_<SLUG>_TOKEN, an App Token
(UISP > Settings > Users > App Tokens; read-only is enough) sent as
x-auth-token. UISP_<SLUG>_URL overrides or adds an instance; for a server with
a self-signed certificate set UISP_<SLUG>_CA_FILE to its CA, or
UISP_<SLUG>_INSECURE=1 to skip verification for that instance only. All may
live in ~/.config/infowest/.env (shared InfoWest env file); tokens are never
printed.

Device payloads carry secrets (Wi-Fi keys, SNMP communities, cloud tokens)
and site contacts carry customer PII; the CLI redacts both unless
--show-secrets is given, and refuses the /vault credential routes outright.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import posixpath
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any

ENV_PREFIX = "UISP"
ENV_DEFAULT_INSTANCE = "UISP_DEFAULT_INSTANCE"
API_PREFIX = "/nms/api/v2.1"

# slug -> (default base URL, description). Not secrets; UISP_<SLUG>_URL overrides.
INSTANCES: dict[str, tuple[str, str]] = {
    "ovr": ("https://unms.ovr.infowest.com", "InfoWest Overton (wireless)"),
    "stg": ("https://unms.stg.infowest.com", "InfoWest St. George (wireless)"),
    "cdc": ("https://unms.cdc.infowest.com", "InfoWest Cedar City (wireless)"),
    "rch": ("https://unms.rch.infowest.com", "InfoWest Richfield (wireless)"),
    "ffh": ("https://172.31.1.244", "Fiber Fast Homes (UBNT OLTs/ONUs; FFH VPN only)"),
}

# Keys redacted anywhere in a payload unless --show-secrets.
SECRET_KEYS = {"key", "psk", "password", "passphrase", "cloudDeviceToken", "snmpCommunity",
               "community", "token", "apiKey", "secret"}
# Also redacted: any string value whose key ends like a secret (wifiKey, unmsKey, ...),
# since the exact names above are only the ones seen so far.
SECRET_SUFFIXES = ("key", "psk", "password", "passphrase", "token", "secret", "community")
PII_KEYS = {"contact"}  # site description.contact {name, phone, email}
# The AP live-station route per --type.
AP_STATION_ROUTES = {"airmax": "airmaxes", "airfiber": "airfibers", "wave": "waves"}

DEVICE_COLUMNS = ["id", "name", "type", "role", "model", "status", "last_seen", "signal",
                  "freq", "width", "site", "ip", "mac"]
OLT_COLUMNS = [c for c in DEVICE_COLUMNS if c not in ("freq", "width")]
STATION_COLUMNS = ["id", "name", "model", "status", "ap_id", "signal", "distance_m",
                   "dl_cap", "ul_cap", "link_score", "last_seen", "site", "mac", "authorized"]
LIVE_STATION_COLUMNS = ["name", "mac", "rx_signal", "tx_signal", "rx_mod", "tx_mod",
                        "noise_floor", "latency", "distance_m", "dl_cap", "ul_cap",
                        "link_score", "uptime"]
ONU_COLUMNS = ["id", "name", "model", "status", "olt_id", "port", "rx_dbm", "tx_dbm",
               "dying_gasp", "last_seen", "site", "serial", "mac"]
SITE_COLUMNS = ["id", "name", "type", "status", "parent", "devices", "outages"]
OUTAGE_COLUMNS = ["start", "end", "type", "in_progress", "device", "site"]


class UispError(Exception):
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


def _env(slug: str, suffix: str) -> str | None:
    return os.environ.get(f"{ENV_PREFIX}_{slug.upper().replace('-', '_')}_{suffix}")


def known_slugs() -> list[str]:
    """Built-in slugs plus any UISP_<SLUG>_URL added in the environment."""
    extra = {k[len(ENV_PREFIX) + 1:-4].lower() for k in os.environ
             if k.startswith(ENV_PREFIX + "_") and k.endswith("_URL") and len(k) > len(ENV_PREFIX) + 5}
    return sorted(set(INSTANCES) | extra)


def resolve_instance(slug: str | None) -> tuple[str, str, str, ssl.SSLContext]:
    slug = (slug or os.environ.get(ENV_DEFAULT_INSTANCE) or "").strip().lower()
    if not slug:
        have = [s for s in known_slugs() if _env(s, "TOKEN")]
        if len(have) != 1:
            raise UispError("pick an instance with --instance "
                            f"({', '.join(known_slugs())}); tokens are set for: {', '.join(have) or 'none'}")
        slug = have[0]
    url = _env(slug, "URL") or INSTANCES.get(slug, ("", ""))[0]
    token = _env(slug, "TOKEN")
    if not url:
        raise UispError(f"unknown instance {slug!r}: use one of {', '.join(known_slugs())} "
                        f"or set UISP_{slug.upper()}_URL")
    if not token:
        raise UispError(f"UISP_{slug.upper()}_TOKEN is not set (UISP > Settings > Users > "
                        "App Tokens; put it in ~/.config/infowest/.env)")
    ctx = ssl.create_default_context(cafile=_env(slug, "CA_FILE") or None)
    if (_env(slug, "INSECURE") or "").lower() in ("1", "true", "yes"):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return slug, url.rstrip("/").removesuffix(API_PREFIX), token, ctx


class Client:
    def __init__(self, slug: str, base_url: str, token: str, ctx: ssl.SSLContext,
                 timeout: int = 60) -> None:
        self.slug, self.base_url, self.token, self.ctx, self.timeout = slug, base_url, token, ctx, timeout

    def get(self, path: str, query: dict[str, Any] | None = None) -> Any:
        """GET one path relative to /nms/api/v2.1."""
        # Normalize first so ./vault or devices/../vault can't slip past the check.
        path = posixpath.normpath("/" + path.lstrip("/"))
        if path.lower().split("/")[1:2] == ["vault"]:
            raise UispError("refusing /vault: it returns device login credentials")
        url = self.base_url + API_PREFIX + urllib.parse.quote(path, safe="/:")
        if query:
            q = {k: v for k, v in query.items() if v is not None}
            if q:
                url += "?" + urllib.parse.urlencode(q)
        req = urllib.request.Request(url, headers={"x-auth-token": self.token,
                                                   "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as resp:
                return json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as exc:
            body = exc.read()[:400].decode("utf-8", "replace")
            try:
                msg = json.loads(body).get("message", body)
            except (ValueError, AttributeError):
                msg = body
            if exc.code == 401:
                raise UispError(f"401 unauthorized: check UISP_{self.slug.upper()}_TOKEN") from None
            raise UispError(f"HTTP {exc.code} on {path}: {msg}") from None
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, ssl.SSLCertVerificationError):
                raise UispError(f"TLS verification failed for {self.base_url}: set "
                                f"UISP_{self.slug.upper()}_CA_FILE (or _INSECURE=1)") from None
            hint = " (FFH UISP is only reachable over the FFH VPN)" if self.slug == "ffh" else ""
            raise UispError(f"cannot reach {self.base_url}: {reason}{hint}") from None
        except TimeoutError:
            hint = " (FFH UISP is only reachable over the FFH VPN)" if self.slug == "ffh" else ""
            raise UispError(f"timed out reaching {self.base_url}{hint}") from None


# --- shaping ----------------------------------------------------------------


def _is_secret(k: str, v: Any) -> bool:
    if k in SECRET_KEYS or k in PII_KEYS:
        return v not in (None, "", {})
    return isinstance(v, str) and v != "" and k.lower().endswith(SECRET_SUFFIXES)


def redact(obj: Any, show_secrets: bool) -> Any:
    if show_secrets:
        return obj
    if isinstance(obj, dict):
        return {k: ("<redacted>" if _is_secret(k, v) else redact(v, False)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v, False) for v in obj]
    return obj


def _g(obj: Any, dotted: str) -> Any:
    for part in dotted.split("."):
        if not isinstance(obj, dict):
            return None
        obj = obj.get(part)
    return obj


def device_row(d: dict[str, Any]) -> dict[str, Any]:
    ident = d.get("identification") or {}
    return {
        "id": ident.get("id"), "name": ident.get("name"), "type": ident.get("type"),
        "role": ident.get("role"), "model": ident.get("modelName") or ident.get("model"),
        "status": _g(d, "overview.status") or ident.get("status"),
        "last_seen": _g(d, "overview.lastSeen"), "signal": _g(d, "overview.signal"),
        "freq": _g(d, "overview.frequency"), "width": _g(d, "overview.channelWidth"),
        "site": _g(ident, "site.name"), "ip": d.get("ipAddress") or ident.get("ip"),
        "mac": ident.get("mac"), "authorized": ident.get("authorized"),
    }


def station_row(d: dict[str, Any]) -> dict[str, Any]:
    row = device_row(d)
    return {
        "id": row["id"], "name": row["name"], "model": row["model"], "status": row["status"],
        "ap_id": _g(d, "attributes.apDevice.id"), "signal": row["signal"],
        "distance_m": _g(d, "overview.distance"), "dl_cap": _g(d, "overview.downlinkCapacity"),
        "ul_cap": _g(d, "overview.uplinkCapacity"), "link_score": _g(d, "overview.linkScore.score"),
        "last_seen": row["last_seen"], "site": row["site"], "mac": row["mac"],
        "authorized": row["authorized"],
    }


def live_station_row(s: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": s.get("name") or _g(s, "deviceIdentification.name"), "mac": s.get("mac"),
        "rx_signal": s.get("rxSignal"), "tx_signal": s.get("txSignal"),
        "rx_mod": s.get("rxModulation"), "tx_mod": s.get("txModulation"),
        "noise_floor": s.get("noiseFloor"), "latency": s.get("latency"),
        "distance_m": s.get("distance"), "dl_cap": s.get("downlinkCapacity"),
        "ul_cap": s.get("uplinkCapacity"), "link_score": _g(s, "statistics.linkScore"),
        "uptime": s.get("uptime"),
    }


def onu_row(d: dict[str, Any]) -> dict[str, Any]:
    row = device_row(d)
    onu = d.get("onu") or {}
    return {
        "id": row["id"], "name": row["name"], "model": row["model"], "status": row["status"],
        "olt_id": _g(d, "attributes.parentId"), "port": onu.get("port"),
        "rx_dbm": onu.get("receivePower"), "tx_dbm": onu.get("transmitPower"),
        "dying_gasp": _g(d, "attributes.dyingGasp"), "last_seen": row["last_seen"],
        "site": row["site"], "serial": _g(d, "identification.serialNumber"), "mac": row["mac"],
    }


def site_row(s: dict[str, Any]) -> dict[str, Any]:
    ident = s.get("identification") or {}
    return {
        "id": s.get("id") or ident.get("id"), "name": ident.get("name"), "type": ident.get("type"),
        "status": ident.get("status"), "parent": _g(ident, "parent.name"),
        "devices": _g(s, "description.deviceCount"), "outages": _g(s, "description.deviceOutageCount"),
    }


def outage_row(o: dict[str, Any]) -> dict[str, Any]:
    return {
        "start": o.get("startTimestamp"), "end": o.get("endTimestamp"), "type": o.get("type"),
        "in_progress": o.get("inProgress"), "device": _g(o, "device.name"), "site": _g(o, "site.name"),
    }


def emit(rows: list[dict[str, Any]], columns: list[str], as_json: bool) -> None:
    if as_json:
        print(json.dumps(rows, indent=2, default=str))
        return
    if not rows:
        print("(no rows)")
        return
    cells = [[("" if r.get(c) is None else str(r.get(c))) for c in columns] for r in rows]
    widths = [min(max(len(c), *(len(row[i]) for row in cells)), 40) for i, c in enumerate(columns)]
    print("  ".join(c.ljust(w) for c, w in zip(columns, widths)))
    for row in cells:
        print("  ".join(v[:w].ljust(w) for v, w in zip(row, widths)))
    print(f"({len(rows)} rows)", file=sys.stderr)


# --- commands ---------------------------------------------------------------


def cmd_instances(_args: argparse.Namespace) -> int:
    default = os.environ.get(ENV_DEFAULT_INSTANCE, "")
    if not default:
        have = [s for s in known_slugs() if _env(s, "TOKEN")]
        default = have[0] if len(have) == 1 else ""
    for slug in known_slugs():
        url = _env(slug, "URL") or INSTANCES.get(slug, ("", ""))[0]
        desc = INSTANCES.get(slug, ("", "added via env"))[1]
        state = "token set" if _env(slug, "TOKEN") else "no token"
        mark = " (default)" if slug == default else ""
        print(f"{slug}\t{state}\t{url}\t{desc}{mark}")
    return 0


def _devices(c: Client, args: argparse.Namespace, dtype: str | None = None) -> list[dict[str, Any]]:
    """All devices, filtered here rather than by UISP.

    UISP's own type/role filters silently drop devices that aren't authorized
    (adopted): 124 of St. George's airMax radios on 2026-10-28.
    """
    dtype = (dtype or getattr(args, "type", None) or "").lower()
    role = (getattr(args, "role", None) or "").lower()
    rows = c.get("/devices", {"siteId": getattr(args, "site", None)}) or []
    return [d for d in rows
            if (not dtype or (_g(d, "identification.type") or "").lower() == dtype)
            and (not role or (_g(d, "identification.role") or "").lower() == role)]


def _match(rows: list[dict[str, Any]], needle: str | None) -> list[dict[str, Any]]:
    if not needle:
        return rows
    n = needle.lower()
    return [r for r in rows if n in (r.get("name") or "").lower() or n in (r.get("mac") or "").lower()
            or n in (r.get("ip") or "").lower()]


def _overlaps(row: dict[str, Any], lo: float, hi: float) -> bool:
    """Whether a radio's channel touches [lo, hi] MHz.

    /devices leaves channelWidth out for about half the airFibers, LTU included
    (St. George, 2026-12-05); those are judged on the center alone, so a wide
    channel just outside the span, or any channel around a single-MHz query, can
    be missed. `get /devices/<id>/statistics` has the width as
    frequency.channelWidth.
    """
    f, w = row.get("freq"), row.get("width")
    if not isinstance(f, (int, float)):
        return False
    half = w / 2 if isinstance(w, (int, float)) else 0
    return f - half <= hi and f + half >= lo


def _freq_span(spec: str) -> tuple[float, float]:
    """Parse MHz or LOW-HIGH; a reversed span is put in order rather than matching nothing."""
    lo, dash, hi = spec.partition("-")
    try:
        a, b = float(lo), float(hi if dash else lo)
    except ValueError:
        a = b = math.nan
    if not (math.isfinite(a) and math.isfinite(b)):
        raise UispError(f"--freq wants MHz or LOW-HIGH MHz (e.g. 5855-5895), not {spec!r}")
    return min(a, b), max(a, b)


def cmd_devices(c: Client, args: argparse.Namespace) -> None:
    rows = _match([device_row(d) for d in _devices(c, args)], args.match)
    if args.status:
        rows = [r for r in rows if r["status"] == args.status]
    if args.freq:
        lo, hi = _freq_span(args.freq)
        rows = [r for r in rows if _overlaps(r, lo, hi)]
    emit(rows, DEVICE_COLUMNS, args.json)


def cmd_stations(c: Client, args: argparse.Namespace) -> None:
    if args.ap:
        route = AP_STATION_ROUTES.get((args.type or "").lower())
        if not route:
            raise UispError(f"--ap needs --type airMax, airFiber or wave, not {args.type!r}")
        if args.status or args.site:
            raise UispError("--status and --site don't apply with --ap (the live table has "
                            "neither); use --match to filter it")
        rows = [live_station_row(s) for s in c.get(f"/devices/{route}/{args.ap}/stations") or []]
        emit(_match(rows, args.match), LIVE_STATION_COLUMNS, args.json)
        return
    devs = [d for d in _devices(c, args, args.type) if _g(d, "identification.role") == "station"]
    rows = _match([station_row(d) for d in devs], args.match)
    if args.status:
        rows = [r for r in rows if r["status"] == args.status]
    emit(rows, STATION_COLUMNS, args.json)


def cmd_olts(c: Client, args: argparse.Namespace) -> None:
    emit([device_row(d) for d in _devices(c, args, "olt")], OLT_COLUMNS, args.json)


def list_onus(c: Client, olt: str | None = None) -> list[dict[str, Any]]:
    """Every ONU (raw UISP records), or one OLT's.

    Unfiltered GET /devices/onus answers HTTP 500 on every server tried (FFH with
    2,272 ONUs included), and /devices omits the onu block (optical power, port),
    so always ask per OLT.
    """
    olt_ids = [olt] if olt else [_g(d, "identification.id")
                                 for d in c.get("/devices") or []
                                 if (_g(d, "identification.type") or "").lower() == "olt"]
    if not olt_ids:
        raise UispError(f"no OLTs on {c.slug}")
    with ThreadPoolExecutor(max_workers=6) as pool:
        return [d for batch in pool.map(lambda i: c.get("/devices/onus", {"parentId": i}) or [], olt_ids)
                for d in batch]


def cmd_onus(c: Client, args: argparse.Namespace) -> None:
    rows = _match([onu_row(d) for d in list_onus(c, args.olt)], args.match)
    if args.status:
        rows = [r for r in rows if r["status"] == args.status]
    if args.below is not None:
        rows = [r for r in rows if r["rx_dbm"] is not None and r["rx_dbm"] < args.below]
    emit(rows, ONU_COLUMNS, args.json)


def cmd_device(c: Client, args: argparse.Namespace) -> None:
    ref = args.ref
    if ":" in ref and len(ref) == 17:
        # /devices/mac/{mac} answers only {id, series, type}; fetch the device itself.
        ref = (c.get(f"/devices/mac/{ref.lower()}") or {}).get("id") or ""
        if not ref:
            raise UispError(f"no device with MAC {args.ref}")
    data = c.get(f"/devices/{ref}")
    print(json.dumps(redact(data, args.show_secrets), indent=2, default=str))


def cmd_sites(c: Client, args: argparse.Namespace) -> None:
    data = c.get("/sites/search", {"query": args.search, "count": 100, "page": 1}) if args.search \
        else c.get("/sites", {"type": args.type})
    if isinstance(data, dict):
        data = data.get("items") or data.get("data") or []
    emit([site_row(s) for s in data or []], SITE_COLUMNS, args.json)


def cmd_outages(c: Client, args: argparse.Namespace) -> None:
    if args.count < 1:
        raise UispError("--count must be 1 or more")
    query = {"count": args.count, "deviceId": args.device, "siteId": args.site,
             "inProgress": "true" if args.active else None}
    items: list[dict[str, Any]] = []
    page, prev, total = 1, None, None
    while True:
        data = c.get("/outages", {**query, "page": page})
        batch = data.get("items", []) if isinstance(data, dict) else data or []
        total = _g(data, "pagination.total")
        if page > 1 and batch and batch == prev:
            raise UispError(f"/outages page {page} repeats page {page - 1}; stopping")
        items.extend(batch)
        if not args.all or len(batch) < args.count or (total is not None and len(items) >= total):
            break
        prev, page = batch, page + 1
    # One page of exactly --count rows with no total to say otherwise may be truncated.
    if (total > len(items)) if isinstance(total, int) else len(batch) == args.count:
        reported = f" (UISP reports {total})" if isinstance(total, int) else ""
        print(f"warning: stopped at {len(items)} rows{reported}; more may exist (use --all/--count)",
              file=sys.stderr)
    emit([outage_row(o) for o in items], OUTAGE_COLUMNS, args.json)


def cmd_get(c: Client, args: argparse.Namespace) -> None:
    bad = [kv for kv in args.param or [] if "=" not in kv]
    if bad:
        raise UispError(f"--param needs key=value: {', '.join(bad)}")
    query = dict(kv.split("=", 1) for kv in args.param or [])
    print(json.dumps(redact(c.get(args.path, query), args.show_secrets), indent=2, default=str))


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--instance", help="ovr, stg, cdc, rch or ffh (default: $UISP_DEFAULT_INSTANCE, "
                                           "else the only one with a token)")
    common.add_argument("--json", action="store_true", help="JSON instead of a table")
    common.add_argument("--show-secrets", action="store_true",
                        help="don't redact Wi-Fi keys, SNMP communities, tokens or site contacts")
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0], parents=[common])
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("instances", parents=[common], help="list instances and whether a token is set")

    s = sub.add_parser("devices", parents=[common], help="list devices")
    s.add_argument("--type", help="olt, onu, airMax, airFiber, ...")
    s.add_argument("--role", help="station, ap, gpon, router, ...")
    s.add_argument("--site", help="site id")
    s.add_argument("--status", help="active, disconnected, ...")
    s.add_argument("--match", help="substring of name, MAC or IP")
    s.add_argument("--freq", help="only radios whose channel overlaps this MHz or LOW-HIGH span; "
                                  "give a span (radios with no width match on center only) and "
                                  "--role ap (stations share their AP's channel)")
    s.set_defaults(fn=cmd_devices)

    s = sub.add_parser("stations", parents=[common],
                       help="subscriber radios (airMax/airFiber), or the live table of one AP")
    s.add_argument("--ap", help="AP device id: show its live station table (signal, MCS, latency)")
    s.add_argument("--type", default="airMax",
                   help="airMax (default), airFiber or wave; with --ap, the AP's type")
    s.add_argument("--site", help="site id")
    s.add_argument("--status", help="active or disconnected")
    s.add_argument("--match", help="substring of name (the AMS login), MAC or IP")
    s.set_defaults(fn=cmd_stations, role=None)

    s = sub.add_parser("olts", parents=[common], help="list OLTs")
    s.set_defaults(fn=cmd_olts, role=None, site=None)

    s = sub.add_parser("onus", parents=[common], help="ONUs with optical power, PON port, parent OLT")
    s.add_argument("--olt", help="OLT device id")
    s.add_argument("--status", help="active, disconnected, ...")
    s.add_argument("--below", type=float, help="only ONUs with RX power below this dBm")
    s.add_argument("--match", help="substring of name, MAC or IP")
    s.set_defaults(fn=cmd_onus, role=None, site=None)

    s = sub.add_parser("device", parents=[common], help="one device by id or MAC (redacted JSON)")
    s.add_argument("ref", help="device id or MAC (aa:bb:cc:dd:ee:ff)")
    s.set_defaults(fn=cmd_device)

    s = sub.add_parser("sites", parents=[common], help="list or search sites")
    s.add_argument("--search", help="name, address, MAC or IP")
    s.add_argument("--type", help="site or endpoint")
    s.set_defaults(fn=cmd_sites)

    s = sub.add_parser("outages", parents=[common], help="outages over the last month")
    s.add_argument("--device", help="device id")
    s.add_argument("--site", help="site id")
    s.add_argument("--active", action="store_true", help="only outages still in progress")
    s.add_argument("--count", type=int, default=100, help="rows per page (default 100)")
    s.add_argument("--all", action="store_true", help="fetch every page, not just the first")
    s.set_defaults(fn=cmd_outages)

    s = sub.add_parser("get", parents=[common], help="raw GET of any /nms/api/v2.1 path (redacted)")
    s.add_argument("path", help="e.g. /devices/<id>/statistics")
    s.add_argument("--param", action="append", help="query parameter key=value (repeatable)")
    s.set_defaults(fn=cmd_get)
    p.common_flags = common  # type: ignore[attr-defined]
    return p


def main(argv: list[str] | None = None) -> int:
    _load_infowest_env()
    parser = build_parser()
    args = parser.parse_args(argv)
    # Flags given before the subcommand survive the subparser's defaults.
    seen, _ = parser.common_flags.parse_known_args(sys.argv[1:] if argv is None else argv)
    for key, value in vars(seen).items():
        if value:
            setattr(args, key, value)
    if args.cmd == "instances":
        return cmd_instances(args)
    try:
        slug, base, token, ctx = resolve_instance(args.instance)
    except UispError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"instance: {slug} ({urllib.parse.urlsplit(base).netloc})", file=sys.stderr)
    try:
        args.fn(Client(slug, base, token, ctx), args)
    except UispError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
