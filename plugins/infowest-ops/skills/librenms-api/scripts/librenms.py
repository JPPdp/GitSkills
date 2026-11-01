#!/usr/bin/env python3
"""Read-only CLI for the LibreNMS instances InfoWest's NOC monitors (iw / ab / ffh).

GET-only: devices, ports, sensors, wireless RF sensors, PON OLT ports and
ONTs, alerts, rules, device groups, outages, availability, event/alert logs,
neighbor links, IPs, VLANs, FDB, ARP, MAC trace, BGP, OSPF, inventory,
locations. No edits, deletes, or alert acks. The one write is `add-device`
(POST /devices), which is explicit, operator-confirmed, and never implied by
any other subcommand.

Auth is an API token sent as X-Auth-Token. Pick the instance with --instance
<slug> (or LIBRENMS_DEFAULT_INSTANCE); its URL and token come from
LIBRENMS_<SLUG>_URL / LIBRENMS_<SLUG>_TOKEN. Bare LIBRENMS_URL / LIBRENMS_TOKEN
mean the iw instance. All may live in ~/.config/infowest/.env (shared InfoWest
env file). Tokens are never printed or logged.

A LibreNMS token carries its owner's full rights, so device records include
SNMP community strings and v3 credentials; this CLI redacts them unless
--show-secrets is given.
"""

from __future__ import annotations

import argparse
import csv
import ipaddress
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any

ENV_PREFIX = "LIBRENMS"
ENV_URL = "LIBRENMS_URL"      # bare vars: legacy spelling of the iw instance
ENV_TOKEN = "LIBRENMS_TOKEN"
ENV_DEFAULT_INSTANCE = "LIBRENMS_DEFAULT_INSTANCE"
DEFAULT_INSTANCE = "iw"
API_PREFIX = "/api/v0"

SECRET_FIELDS = ("community", "authname", "authpass", "cryptopass")
# GET routes refused like a write (references/endpoint-catalog.md), matched
# case-insensitively against the normalized path relative to /api/v0. discover "queues a
# rediscovery: a write in effect"; oxidized/config returns whole running configs, whose
# communities, hashes and keys no field-name redaction can find in free text.
REFUSED_GETS = {
    r"devices/[^/]+/discover": "this route has a side effect (it queues a device rediscovery), "
                               "and this CLI is read-only",
    r"oxidized/config(/.*)?": "it returns full device configurations, credentials included; "
                              "use 'config <device> --section/--grep', which masks them, "
                              "or 'config-search <text>' to find which devices mention something",
}

DEVICE_COLUMNS = ["device_id", "hostname", "sysName", "os", "hardware", "version",
                  "status", "uptime", "location"]
PORT_COLUMNS = ["port_id", "ifName", "ifAlias", "ifAdminStatus", "ifOperStatus", "ifSpeed",
                "ifInOctets_rate", "ifOutOctets_rate", "ifInErrors_delta", "ifOutErrors_delta"]
SENSOR_COLUMNS = ["sensor_id", "device_id", "sensor_class", "sensor_descr", "sensor_current",
                  "sensor_limit_low", "sensor_limit", "sensor_alert", "lastupdate"]
ALERT_COLUMNS = ["id", "device_id", "hostname", "name", "severity", "state", "timestamp", "note"]
RULE_COLUMNS = ["id", "name", "severity", "disabled", "notes"]
LINK_COLUMNS = ["local_device_id", "local_port_id", "protocol", "remote_hostname",
                "remote_port", "remote_platform", "remote_device_id", "active"]
EVENT_COLUMNS = ["datetime", "device_id", "hostname", "sysName", "type", "message", "severity"]
BGP_COLUMNS = ["device_id", "bgpPeerIdentifier", "bgpPeerRemoteAs", "astext", "bgpPeerState",
               "bgpPeerAdminStatus", "bgpPeerFsmEstablishedTime", "bgpPeerLastErrorText"]
OSPF_COLUMNS = ["device_id", "port_id", "ospfNbrIpAddr", "ospfNbrRtrId", "ospfNbrState",
                "ospfNbrEvents", "ospfNbrLsRetransQLen", "context_name"]
WIRELESS_COLUMNS = ["sensor_id", "sensor_class", "sensor_descr", "sensor_current", "sensor_prev",
                    "sensor_limit_low", "sensor_limit", "sensor_alert", "lastupdate"]
ARP_COLUMNS = ["device_id", "port_id", "ipv4_address", "mac_address", "context_name"]
MAC_COLUMNS = ["mac_address", "hostname", "sysName", "ifName", "ifAlias", "ipv4_address", "last_seen"]
ONT_COLUMNS = ["ont", "oper", "admin", "ont_rx_dbm", "ont_tx_dbm", "olt_rx_dbm", "eth_up",
               "eth_ports", "in_bps", "out_bps", "lastupdate"]
PON_COLUMNS = ["pon", "status", "rx_dbm", "tx_dbm", "temp_c", "voltage", "tx_bias_ma", "in_bps",
               "out_bps", "lastupdate"]
INVENTORY_COLUMNS = ["entPhysicalIndex", "entPhysicalClass", "entPhysicalName",
                     "entPhysicalDescr", "entPhysicalModelName", "entPhysicalSerialNum",
                     "entPhysicalSoftwareRev"]

ALERT_STATES = {"active": "1", "acked": "2", "cleared": "0"}


class LibreNMSError(Exception):
    """A user-facing error with an already-readable message; `status` is the HTTP code, if any."""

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


def _env_slug(slug: str) -> str:
    return slug.upper().replace("-", "_")


def configured_instances() -> dict[str, dict[str, bool]]:
    """Scan the environment for LIBRENMS_<SLUG>_URL / _TOKEN pairs.

    Returns {slug_lowercase: {"url": set?, "token": set?}}. The bare
    LIBRENMS_URL / LIBRENMS_TOKEN count as the iw instance.
    """
    out: dict[str, dict[str, bool]] = {}
    for key in os.environ:
        for suffix, field in (("_URL", "url"), ("_TOKEN", "token")):
            if key.startswith(ENV_PREFIX + "_") and key.endswith(suffix):
                slug = key[len(ENV_PREFIX) + 1:-len(suffix)]
                if slug:  # skip the bare names
                    out.setdefault(slug.lower(), {"url": False, "token": False})[field] = bool(os.environ[key])
    if os.environ.get(ENV_URL) or os.environ.get(ENV_TOKEN):
        iw = out.setdefault(DEFAULT_INSTANCE, {"url": False, "token": False})
        iw["url"] = iw["url"] or bool(os.environ.get(ENV_URL))
        iw["token"] = iw["token"] or bool(os.environ.get(ENV_TOKEN))
    return out


def resolve_instance(slug: str | None, base_override: str | None) -> tuple[str, str, str]:
    """Return (slug, base_url, token) for the selected instance.

    Slug: --instance, else LIBRENMS_DEFAULT_INSTANCE, else iw. Per-slug vars win;
    the bare LIBRENMS_URL / LIBRENMS_TOKEN are honored for iw only, so a token can
    never be sent to a host it was not issued for. --base-url replaces the URL but
    never changes which token is used.
    """
    slug = (slug or os.environ.get(ENV_DEFAULT_INSTANCE) or DEFAULT_INSTANCE).strip().lower()
    es = _env_slug(slug)
    url_var, tok_var = f"{ENV_PREFIX}_{es}_URL", f"{ENV_PREFIX}_{es}_TOKEN"
    url, token = os.environ.get(url_var), os.environ.get(tok_var)
    if slug == DEFAULT_INSTANCE:
        url = url or os.environ.get(ENV_URL)
        token = token or os.environ.get(ENV_TOKEN)
        url_var, tok_var = f"{url_var} (or {ENV_URL})", f"{tok_var} (or {ENV_TOKEN})"
    url = base_override or url
    missing = [name for name, value in ((url_var, url), (tok_var, token)) if not value]
    if missing:
        known = ", ".join(sorted(configured_instances())) or "none"
        raise LibreNMSError(f"instance {slug!r}: set {' and '.join(missing)} (see .env.sample). "
                            f"Configured instances: {known}")
    return slug, url, token  # type: ignore[return-value]


class Client:
    def __init__(self, base_url: str, token: str, timeout: int = 120) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._devices_cache: list[dict[str, Any]] | None = None

    def post(self, path: str, body: dict[str, Any]) -> Any:
        """POST JSON to one API path. Only the explicit write subcommand (add-device) uses it."""
        url = self.base_url + API_PREFIX + urllib.parse.quote(path, safe="/")
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"X-Auth-Token": self.token, "Accept": "application/json",
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as exc:
            body_txt = exc.read()[:800].decode("utf-8", "replace")
            try:
                msg = json.loads(body_txt).get("message", body_txt)
            except ValueError:
                msg = body_txt
            raise LibreNMSError(f"{exc.code} on POST {path}: {msg}") from None
        except urllib.error.URLError as exc:
            raise LibreNMSError(f"cannot reach {self.base_url}: {exc.reason}") from None

    def get(self, path: str, query: dict[str, str] | None = None,
            _config_ok: bool = False, _search_ok: bool = False) -> Any:
        """GET one API path (relative to /api/v0). Path segments are URL-quoted.

        _config_ok lets one device's config (oxidized/config/<host>) through for cmd_config
        alone, which redacts the text before printing it. _search_ok lets the search route
        (oxidized/config/search/<text>) through for cmd_config_search alone, which prints
        node names only. raw sets neither."""
        path = _safe_path(path)
        bare = path.strip("/")
        config_ok = _config_ok and re.fullmatch(r"oxidized/config/[^/]+", bare, re.I)
        search_ok = _search_ok and re.fullmatch(r"oxidized/config/search/[^/]+", bare, re.I)
        for rx, why in REFUSED_GETS.items():
            if re.fullmatch(rx, bare, re.I) and not (config_ok or search_ok):
                raise LibreNMSError(f"refusing GET {path}: {why}")
        url = self.base_url + API_PREFIX + urllib.parse.quote(path, safe="/")
        if query:
            url += "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v is not None})
        req = urllib.request.Request(url, headers={"X-Auth-Token": self.token,
                                                   "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            body = exc.read()[:500].decode("utf-8", "replace")
            try:
                msg = json.loads(body).get("message", body)
            except ValueError:
                msg = body
            if exc.code == 401:
                raise LibreNMSError(f"401 unauthorized: check {ENV_TOKEN}", 401) from None
            if exc.code == 404:
                raise LibreNMSError(f"404 not found: {path} ({msg})", 404) from None
            if exc.code == 500:
                raise LibreNMSError(
                    f"500 from LibreNMS on {path}: {msg}. Some per-device routes "
                    "(arp, parents, services, devices/<id>/eventlog) 500 on this "
                    "version; see references/librenms-api.md for the working alternative.", 500) from None
            raise LibreNMSError(f"HTTP {exc.code} on {path}: {msg}", exc.code) from None
        except urllib.error.URLError as exc:
            raise LibreNMSError(f"cannot reach {self.base_url}: {exc.reason}") from None
        try:
            data = json.loads(raw)
        except ValueError:
            raise LibreNMSError(f"{path} returned non-JSON (graph endpoints return PNG)") from None
        if isinstance(data, dict) and data.get("status") == "error":
            raise LibreNMSError(f"{path}: {data.get('message')}")
        return data

    # --- devices -------------------------------------------------------

    def all_devices(self) -> list[dict[str, Any]]:
        if self._devices_cache is None:
            self._devices_cache = self.get("/devices", {"type": "all"})["devices"]
        return self._devices_cache

    def resolve_device(self, ref: str) -> dict[str, Any]:
        """Turn a device_id, hostname/IP, sysName, or unique substring into a device row.

        LibreNMS itself only accepts device_id or the exact hostname in URLs
        (InfoWest hostnames are management IPs), so names are resolved here.
        """
        if ref.isdigit():
            return self.get(f"/devices/{ref}")["devices"][0]
        try:
            return self.get(f"/devices/{ref}")["devices"][0]
        except LibreNMSError as exc:
            # 404 just means ref isn't an exact hostname; a 401/500 is a real failure.
            if exc.status not in (None, 404):
                raise
        needle = ref.lower()
        devices = self.all_devices()
        exact = [d for d in devices if (d.get("sysName") or "").lower() == needle
                 or (d.get("display") or "").lower() == needle]
        if len(exact) == 1:
            return exact[0]
        try:
            ip = ipaddress.ip_address(ref)
        except ValueError:
            ip = None
        if ip is not None:
            # An IP is matched exactly or on an interface, never as a substring: 10.40.128.25
            # is inside another device's management IP 10.40.128.250.
            dev = self._device_by_interface_ip(ip)
            if dev:
                return dev
            raise LibreNMSError(f"no device matches {ref!r}")
        partial = [d for d in devices if needle in (d.get("sysName") or "").lower()
                   or needle in (d.get("display") or "").lower()
                   or needle in (d.get("hostname") or "").lower()]
        if len(partial) == 1:
            return partial[0]
        if not partial:
            raise LibreNMSError(f"no device matches {ref!r}")
        names = ", ".join(f"{d['device_id']}={d.get('sysName') or d['hostname']}" for d in partial[:10])
        raise LibreNMSError(f"{len(partial)} devices match {ref!r}; be specific: {names}")

    def _device_by_interface_ip(self, ip: ipaddress.IPv4Address | ipaddress.IPv6Address
                                ) -> dict[str, Any] | None:
        """Find the device that has ip on one of its interfaces.

        A router is in LibreNMS under one management IP but sends traps, syslog and
        flows from another (often Loopback0), so an IP that matches no hostname may
        still belong to a monitored device. Prints which interface carries it.
        """
        family = "ipv4" if ip.version == 4 else "ipv6"
        try:
            data = self.get(f"/resources/ip/addresses/{family}")
        except LibreNMSError as exc:
            # An instance with no addresses of this family answers 404 ("IPv6 Addresses do not exist").
            if exc.status == 404:
                return None
            raise
        rows = next((v for v in data.values() if isinstance(v, list)), []) if isinstance(data, dict) else []
        matches: list[tuple[bool, int]] = []
        for r in rows:
            pid = r.get("port_id")
            if not pid:
                continue
            try:
                if ipaddress.ip_address(r.get(f"{family}_address") or "") != ip:
                    continue
            except ValueError:
                continue
            matches.append((str(r.get(f"{family}_prefixlen")) == str(ip.max_prefixlen), int(pid)))
        # A host route (/32, /128) wins over link rows, so a loopback beats the same address
        # elsewhere, as in config-search.
        if any(host for host, _ in matches):
            matches = [m for m in matches if m[0]]
        found: dict[int, str] = {}
        for pid in sorted({pid for _, pid in matches}):
            try:
                port = self.get(f"/ports/{pid}").get("port") or [{}]
            except LibreNMSError as exc:
                if exc.status == 404:
                    continue  # stale IP-table row for a deleted port
                raise
            port = port[0] if isinstance(port, list) else port
            if not port.get("device_id"):
                continue
            found.setdefault(port["device_id"], port.get("ifName") or port.get("ifDescr") or f"port {pid}")
            if len(found) > 1:
                break  # ambiguous already; a common address could mean hundreds of lookups
        if not found:
            return None
        if len(found) > 1:
            by_id = {d.get("device_id"): d for d in self.all_devices()}
            names = ", ".join(f"{d}={by_id.get(d, {}).get('sysName') or by_id.get(d, {}).get('hostname')} ({i})"
                              for d, i in found.items())
            raise LibreNMSError(f"{ip} is on interfaces of more than one device; name one: {names}")
        device_id, ifname = next(iter(found.items()))
        dev = self.get(f"/devices/{device_id}")["devices"][0]
        print(f"note: {ip} is not a device hostname; it is on {ifname} of "
              f"{dev.get('sysName') or dev['hostname']} ({dev['hostname']})", file=sys.stderr)
        return dev


def _safe_path(path: str) -> str:
    """Collapse // and /./; refuse what would make the checked path differ from the one
    LibreNMS routes: control characters, '..', an encoded '.' or '/'. A '#' or '?' is safe
    here: get() percent-encodes both, so a port-search term keeps them literally."""
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        raise LibreNMSError(f"refusing path with a control character: {path!r}")
    if re.search(r"%2[ef]", path, re.I):
        raise LibreNMSError(f"refusing path with a percent-encoded '.' or '/': {path}")
    if ".." in path.split("/"):
        raise LibreNMSError(f"refusing path with '..': {path}")
    parts = [seg for seg in path.split("/") if seg not in ("", ".")]
    lead = "/" if path.startswith("/") else ""
    trail = "/" if parts and (path.endswith("/") or path.endswith("/.")) else ""
    return (lead + "/".join(parts) + trail) or lead


# --- output -----------------------------------------------------------------


def _redact_value(value: Any) -> Any:
    """Blank SECRET_FIELDS at any depth: alertlog `details` nests full device rows."""
    if isinstance(value, dict):
        return {k: "<redacted>" if k in SECRET_FIELDS and v else _redact_value(v)
                for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_value(v) for v in value]
    return value


def redact(rows: list[dict[str, Any]], show_secrets: bool) -> list[dict[str, Any]]:
    if show_secrets:
        return rows
    return [_redact_value(row) for row in rows]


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
    if isinstance(value, (dict, list)):
        value = json.dumps(value)
    text = str(value).replace("\n", " ")
    return text if len(text) <= 60 else text[:57] + "..."


# --- commands -----------------------------------------------------------------


def cmd_instances(a: argparse.Namespace) -> int:
    """List instances found in the environment. URLs are shown (a typo there is what
    this command exists to catch); tokens never are."""
    found = configured_instances()
    if not found:
        print(f"no LibreNMS instances configured: set {ENV_PREFIX}_<SLUG>_URL and "
              f"{ENV_PREFIX}_<SLUG>_TOKEN (see .env.sample)", file=sys.stderr)
        return 1
    default = (os.environ.get(ENV_DEFAULT_INSTANCE) or DEFAULT_INSTANCE).strip().lower()
    for slug in sorted(found):
        es = _env_slug(slug)
        url = os.environ.get(f"{ENV_PREFIX}_{es}_URL") or (os.environ.get(ENV_URL) if slug == DEFAULT_INSTANCE else "")
        token = "token set" if found[slug]["token"] else f"token MISSING ({ENV_PREFIX}_{es}_TOKEN)"
        mark = " (default)" if slug == default else ""
        print(f"{slug}{mark}: {url or f'url MISSING ({ENV_PREFIX}_{es}_URL)'}; {token}")
    if default not in found:
        print(f"warning: {ENV_DEFAULT_INSTANCE}={default} but no such instance is configured", file=sys.stderr)
    return 0


def cmd_system(c: Client, a: argparse.Namespace) -> None:
    emit(c.get("/system")["system"], a)


def cmd_devices(c: Client, a: argparse.Namespace) -> None:
    if a.group:
        ids = {d["device_id"] for d in c.get(f"/devicegroups/{a.group}")["devices"]}
        rows = [d for d in c.all_devices() if d["device_id"] in ids]
    elif a.os or a.location:
        kind, q = ("os", a.os) if a.os else ("location", a.location)
        rows = c.get("/devices", {"type": kind, "query": q})["devices"]
    else:
        rows = c.get("/devices", {"type": a.type})["devices"]
    if a.type != "all" and (a.group or a.os or a.location):
        want = {"down": lambda d: d["status"] == 0, "up": lambda d: d["status"] == 1,
                "disabled": lambda d: d["disabled"] == 1, "ignored": lambda d: d["ignore"] == 1}
        rows = [d for d in rows if want[a.type](d)]
    if a.search:
        n = a.search.lower()
        rows = [d for d in rows if any(n in str(d.get(f) or "").lower()
                                       for f in ("hostname", "sysName", "display", "ip",
                                                 "location", "hardware", "sysDescr"))]
    if a.summarize:
        fields = [f.strip() for f in a.summarize.split(",") if f.strip()]
        counts: dict[tuple, int] = {}
        for d in redact(rows, a.show_secrets):
            key = tuple(d.get(f) for f in fields)
            counts[key] = counts.get(key, 0) + 1
        rows = [dict(zip(fields, key), count=n)
                for key, n in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))]
        emit(rows, a)
        return
    emit(redact(rows, a.show_secrets), a, DEVICE_COLUMNS)


def cmd_device(c: Client, a: argparse.Namespace) -> None:
    emit(redact([c.resolve_device(a.device)], a.show_secrets), a)


def cmd_ports(c: Client, a: argparse.Namespace) -> None:
    if a.device:
        dev = c.resolve_device(a.device)
        try:
            rows = c.get(f"/devices/{dev['device_id']}/ports", {"columns": ",".join(PORT_COLUMNS)})["ports"]
        except LibreNMSError as exc:
            # PDUs, UPSs and generic SNMP devices have no interface table; LibreNMS
            # answers 404 "No ports found" rather than an empty list.
            if "No ports found" in str(exc):
                rows = []
            else:
                raise
    else:
        rows = c.get("/ports", {"columns": ",".join(["device_id"] + PORT_COLUMNS)})["ports"]
    if a.state:
        rows = [p for p in rows if p.get("ifOperStatus") == a.state]
    if a.search:
        n = a.search.lower()
        rows = [p for p in rows if n in str(p.get("ifName") or "").lower()
                or n in str(p.get("ifAlias") or "").lower()]
    emit(rows, a, (["device_id"] if not a.device else []) + PORT_COLUMNS)


def cmd_port_search(c: Client, a: argparse.Namespace) -> None:
    try:
        ports = c.get(f"/ports/search/{a.text}")["ports"]
    except LibreNMSError as exc:
        # LibreNMS answers a search with no matches as a 404 "No ports found": that's an empty
        # result, not a failure. Any other error still raises.
        if getattr(exc, "status", None) == 404 and "No ports found" in str(exc):
            ports = []
        else:
            raise
    emit(ports, a)


def cmd_sensors(c: Client, a: argparse.Namespace) -> None:
    if a.device:
        dev = c.resolve_device(a.device)
        classes = [a.sensor_class] if a.sensor_class else [
            g["name"].removeprefix("device_") for g in c.get(f"/devices/{dev['device_id']}/health")["graphs"]]
        rows = []
        for cls in classes:
            for s in c.get(f"/devices/{dev['device_id']}/health/{cls}")["graphs"]:
                rows.extend(c.get(f"/devices/{dev['device_id']}/health/{cls}/{s['sensor_id']}")["graphs"])
        _add_sensor_ports(c, dev, rows)
        columns = SENSOR_COLUMNS[:4] + ["port"] + SENSOR_COLUMNS[4:]
    else:
        columns = SENSOR_COLUMNS
        print("fetching every sensor in LibreNMS (tens of MB on the larger instances)...", file=sys.stderr)
        try:
            rows = c.get("/resources/sensors")["sensors"]
        except LibreNMSError as exc:
            if "500 from LibreNMS" not in str(exc):
                raise
            # /resources/sensors 500s on some builds (ffh at the time of writing); per-device
            # mode walks the health routes instead and is unaffected.
            raise LibreNMSError("fleet-wide sensor mode is unavailable on this instance "
                                "(/resources/sensors returned 500); use `sensors <device>` per device, "
                                "or `alerts --rule Sensor` for what is already out of limits") from exc
        if a.sensor_class:
            rows = [s for s in rows if s.get("sensor_class") == a.sensor_class]
        if not a.include_stale:
            rows = [s for s in rows if not s.get("sensor_deleted")]
    if a.alerting:
        rows = [s for s in rows if _out_of_limits(s)]
    emit(rows, a, columns)


def _add_sensor_ports(c: Client, dev: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    """Set `port` on transceiver sensors to the interface the measured entity carries.

    Transceiver sensors name the transceiver ("Subslot 0/0 Transceiver 1 Rx Power"), and the slot
    number is not always the port: on a copper/SFP combo port running copper, the interface
    entity sits on the module, not in the transceiver. ENTITY-MIB containment is the reliable
    link: take the entity itself or the only interface inside it, whichever has an ifIndex.
    Empty when neither does (an optic that carries no interface, or a module holding many
    ports). Processor, storage and mempool rows are left alone: their entity is often a module
    with one management port, which is not what they measure.
    """
    if not any(r.get("entPhysicalIndex") for r in rows):
        return
    try:
        inv = c.get(f"/inventory/{dev['hostname']}/all")["inventory"]
    except LibreNMSError as exc:
        print(f"note: inventory unavailable, port column left empty ({exc})", file=sys.stderr)
        return
    # Sensor rows carry entPhysicalIndex as a string, inventory rows as an int: key by str.
    by_idx = {str(e.get("entPhysicalIndex")): e for e in inv}
    ports_in: dict[str, list[dict[str, Any]]] = {}
    for e in inv:
        if e.get("ifIndex"):
            ports_in.setdefault(str(e.get("entPhysicalContainedIn")), []).append(e)
    inside = {k: v[0] for k, v in ports_in.items() if len(v) == 1}
    for r in rows:
        # Every row gets the key, so --all-columns tables and CSV keep a consistent header.
        r["port"] = None
        ent = by_idx.get(str(r.get("entPhysicalIndex")))
        if ent is None or not r.get("sensor_class"):
            continue
        port = next((e for e in (ent, inside.get(str(ent.get("entPhysicalIndex"))))
                     if e and e.get("ifIndex")), None)
        if port:
            r["port"] = port.get("entPhysicalName")


def _out_of_limits(s: dict[str, Any]) -> bool:
    cur = s.get("sensor_current")
    if cur is None or not s.get("sensor_alert"):
        return False
    hi, lo = s.get("sensor_limit"), s.get("sensor_limit_low")
    return (hi is not None and cur > hi) or (lo is not None and cur < lo)


def cmd_alerts(c: Client, a: argparse.Namespace) -> None:
    if a.state == "all":
        rows = []
        for st in ALERT_STATES.values():
            rows.extend(c.get("/alerts", {"state": st})["alerts"])
    else:
        rows = c.get("/alerts", {"state": ALERT_STATES[a.state]})["alerts"]
    if a.severity:
        rows = [r for r in rows if r.get("severity") == a.severity]
    if a.rule:
        n = a.rule.lower()
        rows = [r for r in rows if n in (r.get("name") or "").lower()]
    if a.resolve:
        names = {d["device_id"]: d.get("sysName") or d["hostname"] for d in c.all_devices()}
        for r in rows:
            r["sysName"] = names.get(r["device_id"])
    rows.sort(key=lambda r: ({"critical": 0, "warning": 1, "ok": 2}.get(r.get("severity"), 3),
                             r.get("timestamp") or ""))
    emit(rows, a, ALERT_COLUMNS + (["sysName"] if a.resolve else []))


def cmd_alert(c: Client, a: argparse.Namespace) -> None:
    emit(c.get(f"/alerts/{a.id}")["alerts"], a)


def cmd_rules(c: Client, a: argparse.Namespace) -> None:
    if a.id:
        emit(c.get(f"/rules/{a.id}")["rules"], a)
    else:
        emit(c.get("/rules")["rules"], a, RULE_COLUMNS)


def cmd_groups(c: Client, a: argparse.Namespace) -> None:
    if a.name:
        ids = {d["device_id"] for d in c.get(f"/devicegroups/{a.name}")["devices"]}
        rows = [d for d in c.all_devices() if d["device_id"] in ids]
        emit(redact(rows, a.show_secrets), a, DEVICE_COLUMNS)
    else:
        emit(c.get("/devicegroups")["groups"], a, ["id", "name", "type", "desc"])


def cmd_outages(c: Client, a: argparse.Namespace) -> None:
    dev = c.resolve_device(a.device)
    rows = c.get(f"/devices/{dev['device_id']}/outages")["outages"]
    from datetime import datetime, timezone
    for r in rows:
        for k in ("going_down", "up_again"):
            if r.get(k):
                r[k + "_utc"] = datetime.fromtimestamp(r[k], tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        if r.get("going_down") and r.get("up_again"):
            r["duration_s"] = r["up_again"] - r["going_down"]
    emit(rows, a)


def cmd_availability(c: Client, a: argparse.Namespace) -> None:
    dev = c.resolve_device(a.device)
    emit(c.get(f"/devices/{dev['device_id']}/availability")["availability"], a)


def cmd_eventlog(c: Client, a: argparse.Namespace) -> None:
    # API quirk: "start" is a row offset for paging; the datetime bounds are "from"/"to".
    # Without sortorder the server returns oldest-first, so --asc just omits it. Newest-first
    # with only --start never reaches the start of a busy window: the iw instance logs
    # thousands of events an hour, so --limit rows are the newest ones, not the window's.
    q = {"limit": str(a.limit)}
    if not a.asc:
        q["sortorder"] = "DESC"
    if a.start:
        q["from"] = a.start
    if a.end:
        q["to"] = a.end
    if a.device:
        dev = c.resolve_device(a.device)
        data = c.get(f"/logs/eventlog/{dev['hostname']}", q)
    else:
        data = c.get("/logs/eventlog", q)
    rows = data["logs"]
    if a.type:
        rows = [r for r in rows if r.get("type") == a.type]
    print(f"total events on server: {data.get('total')}", file=sys.stderr)
    emit(rows, a, EVENT_COLUMNS)


def cmd_alertlog(c: Client, a: argparse.Namespace) -> None:
    q = {"limit": str(a.limit)}
    if a.device:
        dev = c.resolve_device(a.device)
        data = c.get(f"/logs/alertlog/{dev['hostname']}", q)
    else:
        data = c.get("/logs/alertlog", q)
    rows = data["logs"]
    for r in rows:
        r.pop("details", None)  # embeds full device rows incl. SNMP creds; use --json on `alert` instead
    emit(rows, a, ["id", "time_logged", "device_id", "hostname", "sysName", "rule_id", "state"])


def cmd_links(c: Client, a: argparse.Namespace) -> None:
    if a.device:
        dev = c.resolve_device(a.device)
        rows = c.get(f"/devices/{dev['device_id']}/links")["links"]
    else:
        rows = c.get("/resources/links")["links"]
    for r in rows:
        r.pop("remote_version", None)
    emit(rows, a, LINK_COLUMNS)


def cmd_ips(c: Client, a: argparse.Namespace) -> None:
    dev = c.resolve_device(a.device)
    emit(c.get(f"/devices/{dev['device_id']}/ip")["addresses"], a)


def cmd_vlans(c: Client, a: argparse.Namespace) -> None:
    dev = c.resolve_device(a.device)
    emit(c.get(f"/devices/{dev['device_id']}/vlans")["vlans"], a)


def cmd_fdb(c: Client, a: argparse.Namespace) -> None:
    dev = c.resolve_device(a.device)
    emit(c.get(f"/devices/{dev['device_id']}/fdb")["ports_fdb"], a)


def cmd_bgp(c: Client, a: argparse.Namespace) -> None:
    rows = c.get("/bgp")["bgp_sessions"]
    if a.device:
        dev = c.resolve_device(a.device)
        rows = [r for r in rows if r["device_id"] == dev["device_id"]]
    if a.down:
        rows = [r for r in rows if r.get("bgpPeerState") != "established"
                and r.get("bgpPeerAdminStatus") == "start"]
    emit(rows, a, BGP_COLUMNS)


def cmd_ospf(c: Client, a: argparse.Namespace) -> None:
    rows = c.get("/ospf")["ospf_neighbours"]
    if not a.include_stale:
        # Rows with context_name NULL predate a schema change and never refresh.
        rows = [r for r in rows if r.get("context_name") is not None]
    if a.device:
        dev = c.resolve_device(a.device)
        rows = [r for r in rows if r["device_id"] == dev["device_id"]]
    if a.down:
        rows = [r for r in rows if r.get("ospfNbrState") != "full"]
    if a.resolve:
        names = {d["device_id"]: d.get("sysName") or d["hostname"] for d in c.all_devices()}
        for r in rows:
            r["sysName"] = names.get(r["device_id"])
    emit(rows, a, OSPF_COLUMNS + (["sysName"] if a.resolve else []))


# --- PON: OLT ports and ONTs ---------------------------------------------------
#
# LibreNMS models a PON as sensors on the OLT device. Calix AXOS (os `axos`) gives, per ONT,
# state sensors "ONT <name> Oper Status" / "Admin Status" and dbm sensors "ONT <name> RX Power"
# (light at the ONT), "ONT <name> TX Power", and "ONT <name> OLT RX Signal Level" (that ONT's
# upstream light as received by the OLT); the ONT's Ethernet ports are ordinary interfaces
# named "<name>/g1", "<name>/x1". Ubiquiti UFiber (os `edgeosolt`) gives, per ONU, dbm "ONU
# <name> RX Power" / "TX Power" and a state "ONU <name> Connection State"; no per-ONU ports.
# PON ports are "1/1/xp1"-style (AXOS: Status, Rx/Tx Power, Temperature, Voltage, TX Bias) or
# "pon1" state sensors (UFiber). The ONT <name> is whatever the operator provisioned (an ONT
# id, a Sonar item id, a lot/street) and on some OLTs it is a subscriber's name — CPNI.

ONT_RE = re.compile(r"^ONT (?P<name>.+?) (?P<what>Oper Status|Admin Status|RX Power|TX Power|OLT RX Signal Level)$")
ONU_RE = re.compile(r"^ONU (?P<name>.+?) (?P<what>RX Power|TX Power|Connection State)$")
PON_AXOS_RE = re.compile(r"^(?P<port>\d+/\d+/[xg]p\d+) (?P<what>Status|Rx Power|Tx Power|Temperature|Voltage|TX Bias)$")
PON_UBNT_RE = re.compile(r"^(?P<port>pon\d+|sfp\d+)$")
PON_STATE = {1: "up", 2: "down"}  # axosOntOperStatus / axosOltPonPortStatus / ubntOnusTable / ubntSfpsTable


def device_sensors(c: Client, device_id: int, want) -> list[dict[str, Any]]:
    """Full rows for the sensors on one device whose description passes `want`.

    Walks /devices/<id>/health/<class> (which lists sensor_id + desc) and fetches only the
    matching sensors, 8 at a time. That keeps a 1,000-sensor OLT to a few seconds and works
    on instances where the fleet-wide /resources/sensors route 500s.
    """
    todo: list[tuple[str, Any]] = []
    for g in c.get(f"/devices/{device_id}/health")["graphs"]:
        cls = g["name"].removeprefix("device_")
        if cls in ("processor", "storage", "mempool"):
            continue
        todo += [(cls, s["sensor_id"]) for s in c.get(f"/devices/{device_id}/health/{cls}")["graphs"]
                 if want(str(s.get("desc") or ""))]
    with ThreadPoolExecutor(8) as pool:
        batches = pool.map(lambda t: c.get(f"/devices/{device_id}/health/{t[0]}/{t[1]}")["graphs"], todo)
    return [row for batch in batches for row in batch]


def _dbm(value: Any) -> float | None:
    """PON optics live between about -40 and +10 dBm; UFiber reports thousands for an unlit
    ONU, AXOS -60 or exactly 0 for no light. Keep the real readings, drop the sentinels."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return round(v, 2) if -45 <= v <= 15 and v != 0 else None


def _device_ports(c: Client, device_id: int) -> list[dict[str, Any]]:
    try:
        return c.get(f"/devices/{device_id}/ports",
                     {"columns": "ifName,ifOperStatus,ifSpeed,ifInOctets_rate,ifOutOctets_rate"})["ports"]
    except LibreNMSError as exc:
        if "No ports found" in str(exc):
            return []
        raise


def _pon_os(dev: dict[str, Any]) -> str:
    os_ = dev.get("os")
    if os_ not in ("axos", "edgeosolt"):
        raise LibreNMSError(f"{dev.get('sysName') or dev.get('hostname')} is os={os_}; onts/olt read "
                            "Calix AXOS (axos) and Ubiquiti UFiber (edgeosolt) OLTs only")
    return os_


def cmd_onts(c: Client, a: argparse.Namespace) -> None:
    dev = c.resolve_device(a.device)
    os_ = _pon_os(dev)
    pattern = ONT_RE if os_ == "axos" else ONU_RE
    onts: dict[str, dict[str, Any]] = {}
    ont = a.ont.lower() if a.ont is not None else None

    def want(desc: str) -> bool:
        # Names are in the sensor list, so filter here: one ONT costs about a dozen requests
        # (the class lists, its own sensors, the port table), not ~5 per ONT on the OLT.
        m = pattern.match(desc)
        if not m:
            return False
        if ont is not None and m["name"].lower() != ont:
            return False
        return not a.search or a.search.lower() in m["name"].lower()

    for s in device_sensors(c, dev["device_id"], want):
        m = pattern.match(str(s.get("sensor_descr") or ""))
        if not m:
            continue
        row = onts.setdefault(m["name"], {k: None for k in ONT_COLUMNS} | {"ont": m["name"]})
        what, v = m["what"], s.get("sensor_current")
        if what in ("Oper Status", "Connection State"):
            row["oper"] = PON_STATE.get(v, v)
        elif what == "Admin Status":
            row["admin"] = PON_STATE.get(v, v)
        elif what == "RX Power":
            row["ont_rx_dbm"] = _dbm(v)
        elif what == "TX Power":
            row["ont_tx_dbm"] = _dbm(v)
        elif what == "OLT RX Signal Level":
            row["olt_rx_dbm"] = _dbm(v)
        row["lastupdate"] = max(str(row["lastupdate"] or ""), str(s.get("lastupdate") or "")) or None
    if a.ont is not None and not onts:
        # An exact lookup that finds nothing is a typo or the wrong OLT, not an empty answer.
        raise LibreNMSError(f"no ONT named {a.ont!r} on {dev.get('sysName') or dev.get('hostname')}; "
                            "try --search <fragment>, or port-search <fragment> to find its OLT")
    if os_ == "axos":  # ONT Ethernet ports are interfaces named "<ont>/g1", "<ont>/x1"
        for p in _device_ports(c, dev["device_id"]):
            name, _, _ = str(p.get("ifName") or "").rpartition("/")
            if name in onts:
                row = onts[name]
                row["eth_ports"] = (row["eth_ports"] or 0) + 1
                row["eth_up"] = (row["eth_up"] or 0) + (p.get("ifOperStatus") == "up")
                row["in_bps"] = (row["in_bps"] or 0) + int(p.get("ifInOctets_rate") or 0) * 8
                row["out_bps"] = (row["out_bps"] or 0) + int(p.get("ifOutOctets_rate") or 0) * 8
    rows = list(onts.values())
    if a.down:
        rows = [r for r in rows if r["oper"] != "up"]
    if a.rx_below is not None:
        rows = [r for r in rows if r["ont_rx_dbm"] is not None and r["ont_rx_dbm"] < a.rx_below]
    rows.sort(key=lambda r: (r["oper"] == "up", r["ont_rx_dbm"] if r["ont_rx_dbm"] is not None else 99, r["ont"]))
    up = sum(1 for r in onts.values() if r["oper"] == "up")
    scope = " matching the name filter" if (a.ont is not None or a.search) else ""
    print(f"{dev.get('sysName') or dev.get('hostname')}: {len(onts)} ONTs{scope}, {up} up, {len(onts) - up} down", file=sys.stderr)
    emit(rows, a, ONT_COLUMNS)


def cmd_olt(c: Client, a: argparse.Namespace) -> None:
    dev = c.resolve_device(a.device)
    os_ = _pon_os(dev)
    pattern = PON_AXOS_RE if os_ == "axos" else PON_UBNT_RE
    pons: dict[str, dict[str, Any]] = {}
    for s in device_sensors(c, dev["device_id"], lambda d: pattern.match(d) is not None):
        m = pattern.match(str(s.get("sensor_descr") or ""))
        if not m:
            continue
        row = pons.setdefault(m["port"], {k: None for k in PON_COLUMNS} | {"pon": m["port"]})
        what = m.groupdict().get("what") or "Status"
        v = s.get("sensor_current")
        field = {"Status": "status", "Rx Power": "rx_dbm", "Tx Power": "tx_dbm", "Temperature": "temp_c",
                 "Voltage": "voltage", "TX Bias": "tx_bias_ma"}[what]
        row[field] = PON_STATE.get(v, v) if field == "status" else (_dbm(v) if field.endswith("dbm") else v)
        row["lastupdate"] = s.get("lastupdate")
    for p in _device_ports(c, dev["device_id"]):
        row = pons.get(str(p.get("ifName")))
        if row is not None:
            row["in_bps"] = int(p.get("ifInOctets_rate") or 0) * 8
            row["out_bps"] = int(p.get("ifOutOctets_rate") or 0) * 8
            if row["status"] is None:
                row["status"] = p.get("ifOperStatus")
    rows = sorted(pons.values(), key=lambda r: r["pon"])
    emit(rows, a, PON_COLUMNS)


def cmd_wireless(c: Client, a: argparse.Namespace) -> None:
    """Numeric RF values (rssi, snr, power, frequency, mse, clients...) per radio."""
    dev = c.resolve_device(a.device)
    query = {"class": a.sensor_class} if a.sensor_class else None
    try:
        rows = c.get(f"/devices/{dev['device_id']}/wireless-sensors", query)["wireless_sensors"]
    except LibreNMSError as exc:
        if exc.status == 404 and "No wireless sensors found" in str(exc):
            rows = []
        else:
            raise
    if not a.include_stale:
        rows = [r for r in rows if not r.get("sensor_deleted")]
    emit(rows, a, WIRELESS_COLUMNS)


def _norm_mac(mac: str) -> str:
    """12 bare hex chars — what the FDB routes want."""
    return re.sub(r"[^0-9a-f]", "", mac.lower())


def _colon_mac(mac: str) -> str:
    """aa:bb:cc:dd:ee:ff — the ARP route only matches separated MACs (bare hex returns [])."""
    m = _norm_mac(mac)
    return ":".join(m[i:i + 2] for i in range(0, 12, 2))


def cmd_arp(c: Client, a: argparse.Namespace) -> None:
    """ARP by IP, CIDR, MAC, or --device (all entries a device has learned)."""
    if a.device:
        dev = c.resolve_device(a.device)
        rows = c.get("/resources/ip/arp/all", {"device": str(dev["device_id"])})["arp"]
    elif not a.query:
        raise LibreNMSError("arp needs an IP, CIDR, MAC, or --device <device>")
    else:
        q = a.query
        if re.fullmatch(r"[0-9a-fA-F:.-]{12,17}", q) and not re.fullmatch(r"[\d.]+", q):
            q = _colon_mac(q)
        rows = c.get(f"/resources/ip/arp/{q}")["arp"]
    emit(rows, a, ARP_COLUMNS)


def cmd_mac(c: Client, a: argparse.Namespace) -> None:
    """Where is this MAC? FDB detail (switch, port, alias, last seen) + ARP IPs."""
    mac = _norm_mac(a.mac)
    try:
        rows = c.get(f"/resources/fdb/{mac}/detail")["ports_fdb"]
    except LibreNMSError as exc:
        if exc.status == 404:
            rows = []
        else:
            raise
    try:
        ips = sorted({r["ipv4_address"] for r in c.get(f"/resources/ip/arp/{_colon_mac(mac)}")["arp"]})
    except LibreNMSError as exc:
        # With no FDB rows either, a failed ARP read would print a false "(no rows)".
        if exc.status != 404 and not rows:
            raise
        if exc.status != 404:
            print(f"warning: ARP lookup failed, IPs not shown: {exc}", file=sys.stderr)
        ips = []
    for r in rows:
        r["mac_address"] = mac
        r["ipv4_address"] = ", ".join(ips) or None
    if not rows and ips:
        rows = [{"mac_address": mac, "ipv4_address": ", ".join(ips)}]
    emit(rows, a, MAC_COLUMNS)


def cmd_inventory(c: Client, a: argparse.Namespace) -> None:
    dev = c.resolve_device(a.device)
    rows = c.get(f"/inventory/{dev['hostname']}/all")["inventory"]
    if not a.all_columns:
        rows = [r for r in rows if r.get("entPhysicalSerialNum") or r.get("entPhysicalModelName")]
    emit(rows, a, INVENTORY_COLUMNS)


def cmd_locations(c: Client, a: argparse.Namespace) -> None:
    rows = c.get("/resources/locations")["locations"]
    if a.search:
        n = a.search.lower()
        rows = [r for r in rows if n in (r.get("location") or "").lower()]
    emit(rows, a, ["id", "location", "lat", "lng"])


def cmd_raw(c: Client, a: argparse.Namespace) -> None:
    """GET any /api/v0 path; the escape hatch for endpoints without a subcommand."""
    if "#" in a.path:
        # get() would send it as %23, not drop it as a fragment; refuse the ambiguity.
        raise LibreNMSError(f"refusing raw path with '#': {a.path!r}")
    path, _, qs = a.path.partition("?")
    data = c.get(path, dict(urllib.parse.parse_qsl(qs)) or None)
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                emit(redact(v, a.show_secrets), a)
                return
    if not a.show_secrets:
        data = _redact_value(data)
    json.dump(data, sys.stdout, indent=2, default=str)
    sys.stdout.write("\n")


# --- device configs (Oxidized) ------------------------------------------------

# Config text is free-form, so field-name redaction can't find secrets in it. Redaction here
# is a keyword denylist over IOS / IOS-XE / IOS-XR syntax: everything after a credential
# keyword is masked to the end of the line, which over-masks harmlessly (an ACL name after an
# SNMP community) rather than leaking. A credential keyword missing from this list would print
# in the clear; add it here when one turns up.
_CONFIG_SECRET = re.compile(
    r"(?ix)"
    r"(\bsnmp-server\s+(?:community|user|group|host)\b"  # communities, v3 users and hosts
    r"|^\s+host\s+\S+"                                   # XR 'snmp-server vrf' child hosts
    r"|\bsnmp\s+mib\s+community-map\b"
    r"|\b(?:password|secret|key-string|md5|sha|encrypted|pre-shared-key|authentication-key"
    r"|message-digest-key|key|auth-password|priv-password|private-key|authentication"
    r"|server-key|psk|wpa-psk)\b(?!-)"
    r"|\baccount=)"                                          # nas-identifier account=<Sonar id>
)
# A bare 'key chain <name>' declaration is the one 'key' line safe to show whole.
_CONFIG_KEY_CHAIN = re.compile(r"\s*key\s+chain\s+\S+(?:\s+macsec)?\s*", re.I)
_CONFIG_HASH = re.compile(r"\$\d+\$\S+")  # crypt-style hashes wherever they sit
# Greedy to the last @ on the line: passwords may hold @ or /, and over-masking a path is harmless.
_CONFIG_URL_CRED = re.compile(r"(://[^\s/@:]+:)\S*@")  # scp://user:pass@host (archive, EEM)
# Long mixed letter+digit runs (type-7 / XR encrypted blobs, base64 keys) that sit after a
# keyword this list doesn't know yet. Interface names (TenGigabitEthernet0/0/24) are exempt.
_CONFIG_BLOB = re.compile(r"(?<![\w-])(?![A-Za-z]+\d+(?:/\d+)+(?![A-Za-z0-9+/=]))"
                          r"(?=[A-Za-z0-9+/=]*\d)(?=[A-Za-z0-9+/=]*[A-Za-z])"
                          r"[A-Za-z0-9+/=]{24,}(?![\w-])")
# The masking was audited against IOS, IOS-XE and IOS-XR configs only; other platforms'
# syntax (key=value, JSON) would pass a keyword list built for Cisco.
CONFIG_OS = ("ios", "iosxe", "iosxr")


def redact_config_line(line: str) -> str:
    """Mask one config line: everything after the first credential keyword, plus crypt
    hashes, URL passwords and long letter+digit blobs anywhere on it."""
    m = None if _CONFIG_KEY_CHAIN.fullmatch(line) else _CONFIG_SECRET.search(line)
    if m:
        line = line[:m.end()] + " <redacted>"
    line = _CONFIG_URL_CRED.sub(r"\1<redacted>@", _CONFIG_HASH.sub("<redacted>", line))
    return _CONFIG_BLOB.sub("<redacted>", line)


_PEM_BEGIN = re.compile(r"-----BEGIN ([^-]+)-----", re.I)


def redact_config(lines: list[str]) -> list[str]:
    """Mask credential lines, and the whole body of any PEM-style BEGIN/END block.

    A BEGIN marker anywhere on a line (quoted, after a keyword) opens a block and masks the
    rest of that line; only the matching END marker closes it, and an unclosed block stays
    masked to the end of the output (with a warning on stderr). Masked lines keep their
    indentation so --section still sees them as children."""
    out: list[str] = []
    end_marker: re.Pattern[str] | None = None
    for line in lines:
        if end_marker:
            indent = line[:len(line) - len(line.lstrip())]
            m = end_marker.search(line)
            if m:
                end_marker = None
                out.append(indent + m.group(0))  # drop key material before the marker
            else:
                out.append(indent + "<redacted>")
            continue
        m = _PEM_BEGIN.search(line)
        if m:
            end_marker = re.compile(r"-----END " + re.escape(m.group(1)) + r"-----", re.I)
            head = redact_config_line(line[:m.start()]) + m.group(0)
            if end_marker.search(line, m.end()):
                end_marker = None
            out.append(head + (" <redacted>" if line[m.end():].strip() else ""))
            continue
        out.append(redact_config_line(line))
    if end_marker:
        print("warning: a -----BEGIN block never closed; everything after it is masked",
              file=sys.stderr)
    return out


def _config_sections(lines: list[str], pattern: re.Pattern[str]) -> list[str]:
    """Top-level blocks whose header matches: the header plus its indented children.
    IOS and IOS-XR both nest by indentation; a column-0 line ends the block."""
    out: list[str] = []
    keep = False
    for line in lines:
        if line[:1] not in (" ", "\t", ""):
            keep = bool(pattern.search(line))
            if keep and out:
                out.append("")
        if keep:
            out.append(line)
    return out


def cmd_config(c: Client, a: argparse.Namespace) -> None:
    """Oxidized's last backup of a device config, credentials masked, scoped by
    --section / --grep (or --full)."""
    if not (a.section or a.grep or a.full):
        raise LibreNMSError("pass --section REGEX, --grep REGEX, or --full: a whole config "
                            "is thousands of lines.")
    if a.context and not a.grep:
        raise LibreNMSError("-C only applies to --grep.")
    if a.context < 0:
        raise LibreNMSError("-C must be 0 or more.")
    try:
        section_rx = re.compile(a.section, re.I) if a.section else None
        grep_rx = re.compile(a.grep, re.I) if a.grep else None
    except re.error as exc:
        raise LibreNMSError(f"bad --section/--grep regex: {exc}") from None
    dev = c.resolve_device(a.device)
    if (dev.get("os") or "").lower() not in CONFIG_OS:
        raise LibreNMSError(f"config masking is only audited for {', '.join(CONFIG_OS)}; "
                            f"{dev['hostname']} is os={dev.get('os')!r}.")
    data = c.get(f"/oxidized/config/{dev['hostname']}", _config_ok=True)
    text = data.get("config") if isinstance(data, dict) else data
    if not text:
        raise LibreNMSError(f"Oxidized has no config for {dev['hostname']} (empty reply: "
                            f"not backed up, or the node name differs; see 'raw oxidized').")
    raw_lines = text if isinstance(text, list) else str(text).splitlines()
    lines = redact_config([str(l).rstrip("\r\n") for l in raw_lines])
    # Matching runs on the masked text on purpose: matching raw lines would let a --grep
    # pattern test a secret's value.
    if section_rx:
        lines = _config_sections(lines, section_rx)
    if grep_rx:
        hits = [i for i, l in enumerate(lines) if grep_rx.search(l)]
        keep = sorted({j for i in hits for j in range(max(0, i - a.context),
                                                     min(len(lines), i + a.context + 1))})
        out: list[str] = []
        for n, j in enumerate(keep):
            if a.context and n and j != keep[n - 1] + 1:
                out.append("--")
            out.append(lines[j])
        lines = out
    print(f"device: {dev.get('sysName') or dev['hostname']} ({dev['hostname']}); "
          f"Oxidized backup, age unknown; credentials masked", file=sys.stderr)
    if not lines:
        print("(no matching lines)", file=sys.stderr)
    for line in lines:
        print(line)


def _device_for_port(c: Client, port_id: int) -> Any:
    """device_id behind one port, or None when the port lookup fails (stale IP-table row)."""
    try:
        return (c.get(f"/ports/{port_id}").get("port") or [{}])[0].get("device_id")
    except LibreNMSError:
        return None


def cmd_config_search(c: Client, a: argparse.Namespace) -> None:
    """Which devices' Oxidized configs contain a string: device names only, never config text.

    Answers "which router has this customer's /30 or static route" when ARP is empty
    (routed blocks and static subscribers never ARP). Grep the hits with 'config'."""
    text = a.text.strip()
    if not text or text in (".", ".."):
        raise LibreNMSError("config-search needs text to look for, e.g. an IP or 'tunnel-te'.")
    if "/" in text:
        raise LibreNMSError("config-search text can't contain '/': search the network "
                            "address alone (192.0.2.0, not 192.0.2.0/24).")
    # Oxidized matches the raw, unmasked config, so a search on a credential keyword or
    # secret-shaped text would answer yes/no about a secret that 'config' masks.
    if _CONFIG_SECRET.search(text) or _CONFIG_HASH.search(text) or _CONFIG_BLOB.search(text):
        raise LibreNMSError("refusing config-search on credential keywords or secret-shaped "
                            "text: the search runs on unmasked configs. Use 'config <device> "
                            "--grep' instead, which matches masked text.")
    # Oxidized treats the text as a Ruby regex: escape it so it matches literally (a bare
    # '.' matched any character, and an invalid pattern came back as a no-match 404).
    pattern = re.escape(text)
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", text):
        # Bound an IPv4 address so 192.0.2.1 doesn't also hit 192.0.2.10-199 or 10.192.0.2.1.
        pattern = rf"(?<![\d.]){pattern}(?!\d)"
    try:
        data = c.get(f"/oxidized/config/search/{pattern}", _search_ok=True)
    except LibreNMSError as exc:
        # LibreNMS answers a search with no hits as 404 "Received no data from Oxidized";
        # any other 404 (route missing, no global read) is an error, not "no match".
        if exc.status != 404 or "Received no data" not in str(exc):
            raise
        print(f"no Oxidized config contains {text!r} (LibreNMS answers 404 for this; "
              f"if a common string such as 'hostname' also 404s, Oxidized is unreachable)",
              file=sys.stderr)
        data = {"nodes": []}
    nodes = data.get("nodes") if isinstance(data, dict) else None
    if nodes is None:
        raise LibreNMSError("Oxidized search returned no node list (could not read, "
                            "not 'no matches').")
    by_host = {d.get("hostname"): d for d in c.all_devices()}
    by_id = {d.get("device_id"): d for d in c.all_devices()}
    ip_ports: dict[str, set[int]] | None = None
    rows: dict[Any, dict[str, Any]] = {}
    for n in nodes:
        # Only the node name is read: a newer Oxidized could put config text in other fields.
        node = n.get("node") if isinstance(n, dict) else None
        if not node:
            continue
        d = by_host.get(node)
        if d is None:
            # Oxidized can list a router under its Lo0 as well as its mgmt IP; map the
            # address through the IP table, preferring /32 rows so a loopback wins.
            if ip_ports is None:
                best: dict[str, tuple[bool, set[int]]] = {}
                for r in c.get("/resources/ip/addresses").get("ip_addresses") or []:
                    addr, port = r.get("ipv4_address"), r.get("port_id")
                    if not (addr and port):
                        continue
                    is32 = str(r.get("ipv4_prefixlen")) == "32"
                    cur = best.get(addr)
                    if cur is None or is32 > cur[0]:
                        best[addr] = (is32, {int(port)})
                    elif is32 == cur[0]:
                        cur[1].add(int(port))
                ip_ports = {addr: ports for addr, (_, ports) in best.items()}
            # An address on several devices (anycast, reused RFC1918) stays unresolved
            # rather than naming one of them at random.
            devs = {_device_for_port(c, p) for p in ip_ports.get(node, ())} - {None}
            if len(devs) == 1:
                d = by_id.get(devs.pop())
        key = d["device_id"] if d else node
        rows.setdefault(key, {"device_id": d["device_id"] if d else None,
                              "sysName": d.get("sysName") if d else None,
                              "hostname": d["hostname"] if d else node,
                              "os": d.get("os") if d else None})
    emit(sorted(rows.values(), key=lambda r: r.get("sysName") or r["hostname"]), a,
         ["device_id", "sysName", "hostname", "os"])


def cmd_add_device(c: Client, a: argparse.Namespace) -> None:
    """POST /devices: the one write this CLI performs. LibreNMS checks SNMP reachability
    itself and answers 500 'Could not connect' when the device refuses (wrong community, SNMP
    off, an APC-style NMS access list); --force skips that check and adds a dead device."""
    # --<secret>-env names a variable, so the secret itself never sits in argv (ps, transcripts).
    for field in ("community", "authpass", "cryptopass"):
        var = getattr(a, f"{field}_env")
        if var:
            if not os.environ.get(var):
                raise LibreNMSError(f"--{field}-env: {var} is not set or is empty")
            setattr(a, field, os.environ[var])
    body: dict[str, Any] = {"hostname": a.hostname, "snmpver": a.snmp_version, "port": a.port,
                            "transport": a.transport, "port_association_mode": a.port_assoc}
    if a.snmp_version == "v3":
        if not (a.authname and a.authpass):
            raise LibreNMSError("v3 needs --authname and --authpass (plus --cryptopass for authPriv)")
        body.update(authlevel=a.authlevel, authname=a.authname, authpass=a.authpass,
                    authalgo=a.authalgo, cryptopass=a.cryptopass, cryptoalgo=a.cryptoalgo)
    else:
        if not a.community:
            raise LibreNMSError("--community is required for v1/v2c")
        body["community"] = a.community
    if a.poller_group is not None:
        body["poller_group"] = a.poller_group
    if a.location:
        body["location"] = a.location
    if a.display:
        body["display"] = a.display
    if a.force:
        body["force_add"] = True
    body = {k: v for k, v in body.items() if v is not None}
    if a.dry_run:
        print("would POST /devices", json.dumps(redact([body], a.show_secrets)[0]))
        return
    # Checked after the dry-run exit, so a preview never needs --yes.
    if not a.yes:
        raise LibreNMSError("refusing to POST /devices without --yes (preview with --dry-run first)")
    out = c.post("/devices", body)
    devs = out.get("devices") or []
    if devs:
        d = devs[0]
        print(f"added device_id={d.get('device_id')} hostname={d.get('hostname')} snmp={d.get('snmpver')}")
    else:
        json.dump(out, sys.stdout, indent=2, default=str)
        sys.stdout.write("\n")


# --- main ---------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    # Output flags live on a shared parent so they work before OR after the subcommand.
    # argparse lets the subparser's defaults overwrite a flag given BEFORE the subcommand
    # (`--json raw system` used to print the table), so main() re-reads the flags from the
    # full argv with this parent and applies any that were set.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="raw JSON output")
    common.add_argument("--csv", action="store_true", help="CSV output")
    common.add_argument("--all-columns", action="store_true", help="show every field, not the curated set")
    common.add_argument("--show-secrets", action="store_true",
                        help="do not redact SNMP community/v3 credentials in device rows")
    common.add_argument("--instance", default=None, metavar="SLUG",
                        help=f"LibreNMS instance: iw (default), ab, ffh, or any LIBRENMS_<SLUG>_URL; "
                             f"overrides {ENV_DEFAULT_INSTANCE}")
    common.add_argument("--base-url", default=None,
                        help="override the selected instance's URL (its token is still used)")
    p = argparse.ArgumentParser(description=__doc__, parents=[common],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.common_flags = common  # type: ignore[attr-defined]
    sub = p.add_subparsers(dest="cmd", required=True)
    _add = sub.add_parser

    def add_parser(name, **kw):
        return _add(name, parents=[common], conflict_handler="resolve", **kw)
    sub.add_parser = add_parser

    sub.add_parser("instances", help="list LibreNMS instances configured in the environment").set_defaults(fn=None)
    sub.add_parser("system", help="LibreNMS version info").set_defaults(fn=cmd_system)

    s = sub.add_parser("devices", help="list devices")
    s.add_argument("--type", default="all", choices=["all", "up", "down", "disabled", "ignored"])
    s.add_argument("--os", help="LibreNMS os slug, e.g. iosxe, pmp, siklu, netonix, axos")
    s.add_argument("--group", help="device group name")
    s.add_argument("--location", help="location substring (server-side)")
    s.add_argument("--search", help="client-side substring over hostname/sysName/ip/location/hardware")
    s.add_argument("--summarize", metavar="FIELDS",
                   help="count devices per distinct combination of these fields, e.g. hardware,version")
    s.set_defaults(fn=cmd_devices)

    s = sub.add_parser("device", help="one device, all fields")
    s.add_argument("device", help="device_id, hostname/IP, sysName, or unique substring")
    s.set_defaults(fn=cmd_device)

    s = sub.add_parser("ports", help="ports for one device, or fleet-wide")
    s.add_argument("device", nargs="?")
    s.add_argument("--state", choices=["up", "down"], help="filter on ifOperStatus")
    s.add_argument("--search", help="substring over ifName/ifAlias")
    s.set_defaults(fn=cmd_ports)

    s = sub.add_parser("port-search", help="server-side search of ifAlias/ifName/ifDescr")
    s.add_argument("text")
    s.set_defaults(fn=cmd_port_search)

    s = sub.add_parser("sensors", help="health sensors (temperature, dbm, voltage, state...)")
    s.add_argument("device", nargs="?", help="omit for fleet-wide (slow, large)")
    s.add_argument("--class", dest="sensor_class", help="sensor_class filter")
    s.add_argument("--alerting", action="store_true", help="only sensors outside their limits")
    s.add_argument("--include-stale", action="store_true", help="keep sensor_deleted rows (fleet mode)")
    s.set_defaults(fn=cmd_sensors)

    s = sub.add_parser("alerts", help="alerts (default: active)")
    s.add_argument("--state", default="active", choices=["active", "acked", "cleared", "all"])
    s.add_argument("--severity", choices=["critical", "warning", "ok"])
    s.add_argument("--rule", help="substring of rule name")
    s.add_argument("--resolve", action="store_true", help="add sysName per device (one extra call)")
    s.set_defaults(fn=cmd_alerts)

    s = sub.add_parser("alert", help="one alert by id")
    s.add_argument("id")
    s.set_defaults(fn=cmd_alert)

    s = sub.add_parser("rules", help="alert rules")
    s.add_argument("id", nargs="?")
    s.set_defaults(fn=cmd_rules)

    s = sub.add_parser("groups", help="device groups, or members of one")
    s.add_argument("name", nargs="?")
    s.set_defaults(fn=cmd_groups)

    for name, fn, hlp in [("outages", cmd_outages, "outage history for a device"),
                          ("availability", cmd_availability, "1d/7d/30d/1y availability %%"),
                          ("ips", cmd_ips, "IP addresses on a device"),
                          ("vlans", cmd_vlans, "VLANs on a device"),
                          ("fdb", cmd_fdb, "MAC forwarding table on a device (CPNI-adjacent)"),
                          ("inventory", cmd_inventory, "entPhysical inventory (serials, modules)")]:
        s = sub.add_parser(name, help=hlp)
        s.add_argument("device")
        s.set_defaults(fn=fn)

    s = sub.add_parser("eventlog", help="event log, fleet-wide or per device")
    s.add_argument("device", nargs="?")
    s.add_argument("--limit", type=int, default=50)
    s.add_argument("--start", help="ISO datetime lower bound, e.g. 2026-09-01 or '2026-09-01 14:00:00'")
    s.add_argument("--end", help="ISO datetime upper bound; with --start bounds a window instead of 'since'")
    s.add_argument("--asc", "--oldest-first", dest="asc", action="store_true",
                   help="oldest rows first (default newest first); use with --start/--end to walk a window")
    s.add_argument("--type", help="event type: interface, sensor, reboot, up, down, ...")
    s.set_defaults(fn=cmd_eventlog)

    s = sub.add_parser("alertlog", help="alert transition log")
    s.add_argument("device", nargs="?")
    s.add_argument("--limit", type=int, default=50)
    s.set_defaults(fn=cmd_alertlog)

    s = sub.add_parser("links", help="CDP/LLDP neighbor links")
    s.add_argument("device", nargs="?")
    s.set_defaults(fn=cmd_links)

    s = sub.add_parser("bgp", help="BGP sessions")
    s.add_argument("device", nargs="?")
    s.add_argument("--down", action="store_true", help="only non-established sessions that are admin up")
    s.set_defaults(fn=cmd_bgp)

    s = sub.add_parser("ospf", help="OSPF neighbors")
    s.add_argument("device", nargs="?")
    s.add_argument("--down", action="store_true", help="only neighbors not in FULL state")
    s.add_argument("--resolve", action="store_true", help="add sysName per device (one extra call)")
    s.add_argument("--include-stale", action="store_true", help="keep legacy rows (context_name NULL) that never refresh")
    s.set_defaults(fn=cmd_ospf)

    s = sub.add_parser("wireless", help="wireless RF sensors on a radio: rssi, snr, power, frequency, mse...")
    s.add_argument("device")
    s.add_argument("--class", dest="sensor_class",
                   help="server-side filter: clients, rssi, snr, mcs, frequency, capacity, distance, quality, ...")
    s.add_argument("--include-stale", action="store_true", help="keep sensor_deleted rows")
    s.set_defaults(fn=cmd_wireless)

    s = sub.add_parser("onts", help="ONTs/ONUs on a Calix AXOS or UFiber OLT: state, ONT rx/tx dBm, OLT-side rx dBm, ONT eth ports")
    s.add_argument("device", help="the OLT")
    s.add_argument("--down", action="store_true", help="only ONTs not operationally up")
    s.add_argument("--search", help="substring of the ONT name (id, Sonar item, lot/street...)")
    s.add_argument("--ont", metavar="NAME", help="one ONT by exact name, any case (7218 does not match 72180); exits 1 when the OLT has none")
    s.add_argument("--rx-below", type=float, metavar="DBM", help="only ONTs whose RX power is below this, e.g. -27")
    s.set_defaults(fn=cmd_onts)

    s = sub.add_parser("olt", help="PON ports on an OLT: status, optic rx/tx dBm, temperature, voltage, bias, traffic")
    s.add_argument("device", help="the OLT")
    s.set_defaults(fn=cmd_olt)

    s = sub.add_parser("arp", help="ARP table by IP, CIDR, MAC, or --device")
    s.add_argument("query", nargs="?", help="IP, CIDR (10.12.0.0/24), or MAC")
    s.add_argument("--device", help="all ARP entries learned by this device")
    s.set_defaults(fn=cmd_arp)

    s = sub.add_parser("mac", help="trace a MAC: switch/port from FDB plus ARP IPs (CPNI-adjacent)")
    s.add_argument("mac")
    s.set_defaults(fn=cmd_mac)

    s = sub.add_parser("locations", help="location table")
    s.add_argument("--search")
    s.set_defaults(fn=cmd_locations)

    s = sub.add_parser("add-device", help="WRITE: add a device (POST /devices; needs --yes); SNMP must answer unless --force")
    s.add_argument("hostname", help="IP or DNS name (InfoWest convention: the management IP)")
    s.add_argument("--community", help="SNMP v1/v2c community (prefer --community-env; never a literal in a transcript)")
    s.add_argument("--community-env", metavar="VAR", help="read the community from env var VAR (keeps it out of ps)")
    s.add_argument("--snmp-version", choices=["v1", "v2c", "v3"], default="v2c")
    s.add_argument("--port", type=int, default=161)
    s.add_argument("--transport", choices=["udp", "udp6", "tcp", "tcp6"], default="udp")
    s.add_argument("--port-assoc", default="ifIndex", help="port association mode (ifIndex|ifName|ifDescr|ifAlias)")
    s.add_argument("--authlevel", choices=["noAuthNoPriv", "authNoPriv", "authPriv"], default="authPriv")
    s.add_argument("--authname")
    s.add_argument("--authpass", help="v3 auth passphrase (prefer --authpass-env; never a literal in a transcript)")
    s.add_argument("--authpass-env", metavar="VAR", help="read the v3 auth passphrase from env var VAR")
    s.add_argument("--authalgo", default="SHA")
    s.add_argument("--cryptopass", help="v3 privacy passphrase (prefer --cryptopass-env; never a literal in a transcript)")
    s.add_argument("--cryptopass-env", metavar="VAR", help="read the v3 privacy passphrase from env var VAR")
    s.add_argument("--cryptoalgo", default="AES")
    s.add_argument("--poller-group", type=int)
    s.add_argument("--location")
    s.add_argument("--display", help="display name")
    s.add_argument("--force", action="store_true", help="force_add: skip LibreNMS's SNMP reachability check")
    s.add_argument("--dry-run", action="store_true", help="print the payload (credentials redacted), do not POST")
    s.add_argument("--yes", action="store_true", help="confirm the POST (a dry run never needs it)")
    s.set_defaults(fn=cmd_add_device)

    s = sub.add_parser("config", help="device config from Oxidized, credentials masked; needs --section, --grep or --full")
    s.add_argument("device", help="device_id, hostname/IP, sysName, or unique substring")
    s.add_argument("--section", metavar="REGEX", help="top-level blocks whose header matches, e.g. 'router bgp|route-policy'")
    s.add_argument("--grep", metavar="REGEX", help="matching lines (within --section, if given)")
    s.add_argument("-C", "--context", type=int, default=0, help="lines of context around --grep hits")
    s.add_argument("--full", action="store_true", help="the whole config (still masked)")
    s.set_defaults(fn=cmd_config)

    s = sub.add_parser("config-search", help="which devices' Oxidized configs contain TEXT (device names only)")
    s.add_argument("text", help="literal text (matched exactly, not as a regex), e.g. an IP, a description fragment, 'tunnel-te'")
    s.set_defaults(fn=cmd_config_search)

    s = sub.add_parser("raw", help="GET any /api/v0 path, e.g. 'resources/vlans' or 'oxidized'")
    s.add_argument("path")
    s.set_defaults(fn=cmd_raw)
    return p


def main(argv: list[str] | None = None) -> int:
    _load_infowest_env()
    parser = build_parser()
    args = parser.parse_args(argv)
    # Flags given before the subcommand survive the subparser's defaults (see build_parser).
    seen, _ = parser.common_flags.parse_known_args(sys.argv[1:] if argv is None else argv)
    for key, value in vars(seen).items():
        if value:
            setattr(args, key, value)
    if args.cmd == "instances":
        return cmd_instances(args)
    try:
        slug, base, token = resolve_instance(args.instance, args.base_url)
    except LibreNMSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    # Three hosts now answer this CLI; say which one did so a transcript can't
    # pass off iw data as AireBeam's. Stderr keeps --json/--csv stdout clean.
    print(f"instance: {slug} ({urllib.parse.urlsplit(base).netloc})", file=sys.stderr)
    if args.cmd == "raw" and not args.path.startswith("/"):
        args.path = "/" + args.path
    try:
        args.fn(Client(base, token), args)
    except LibreNMSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
