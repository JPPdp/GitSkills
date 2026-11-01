#!/usr/bin/env python3
"""telemetry.py — read Tarana telemetry from InfluxDB 1.x (no TCS API quota).

BNs stream gNMI telemetry (their own metrics plus every connected RN's link
metrics) to InfoWest's gNMIc collector, which writes to InfluxDB. This CLI reads
it back. It never writes: every request is GET /query (InfluxDB 1.x refuses
writes and SELECT INTO over GET), and `query` accepts only a single SELECT or
SHOW statement without INTO.

Env (from ~/.config/infowest/.env or the environment):
    TARANA_INFLUX_USER, TARANA_INFLUX_PASSWORD   required
    TARANA_INFLUX_URL   default https://influxdb.infowest.com:8086
    TARANA_INFLUX_DB    default tarana

Devices are given by serial or hostname, whole or in part (every word must match; numbers
match whole). Examples:
    telemetry.py bns
    telemetry.py rns BN-EXAMPLE-PEAK-1
    telemetry.py bn S111F1202200226
    telemetry.py rn RN-EXAMPLE-1001
    telemetry.py history RN-EXAMPLE-1001 dl-snr --since 24h --every 15m
    telemetry.py worst dl-snr --n 10
    telemetry.py down
    telemetry.py mac 00:00:5e:00:53:01
    telemetry.py query 'SHOW MEASUREMENTS'
    telemetry.py metrics

Stdlib only.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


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


_load_infowest_env()

DEFAULT_URL = "https://influxdb.infowest.com:8086"
DEFAULT_DB = "tarana"

C = "/connections/connection"
RN_TAG = '"connection_device-id"'

RN_STATUS = {1: "UP", 2: "DOWN", 3: "CONNECTED", 10: "UNKNOWN", 11: "CONNECTION_ATTEMPT"}
RADIO_STATUS = {1: "UP", 2: "DOWN", 5: "CALIBRATING", 11: "SPECTRUM_ACQ", 13: "WAIT_ALL_CARRIERS",
                14: "SPECTRUM_SCAN", 15: "CAC", 99: "UNKNOWN"}
GPS_LOCK = {0: "UNKNOWN", 1: "UNLOCKED", 2: "LOCKED2D", 3: "LOCKED3D"}
CLOCK = {0: "UNKNOWN", 1: "FREERUN", 2: "HOLDOVER", 3: "LOCKED", 4: "GPS3D_LOCKED"}
UPGRADE = {0: "IDLE", 1: "DOWNLOAD_IN_PROGRESS", 2: "DOWNLOAD_FAILED", 3: "HASH_CHECK_FAILED",
           4: "INSTALL_IN_PROGRESS", 5: "INSTALL_FAILED", 6: "SOFTWARE_UPGRADE_COMPLETE",
           7: "DOWNLOAD_COMPLETE"}

# name: (scope, field path, unit, group-by tags, higher_is_worse)
# scope "rn" fields live in the BN's measurement, filtered by connection_device-id.
METRICS = {
    "dl-snr": ("rn", f"{C}/state/dl-snr", "dB", "", False),
    "ul-snr": ("rn", f"{C}/state/ul-snr", "dB", "", False),
    "path-loss": ("rn", f"{C}/state/path-loss", "dB", "", True),
    "dl-rate": ("rn", f"{C}/state/counters/dl-rate", "Kbps", "", None),
    "ul-rate": ("rn", f"{C}/state/counters/ul-rate", "Kbps", "", None),
    "dl-peak-rate": ("rn", f"{C}/state/counters/dl-peak-rate", "Kbps", "", None),
    "ul-peak-rate": ("rn", f"{C}/state/counters/ul-peak-rate", "Kbps", "", None),
    "dl-per": ("rn", f"{C}/state/counters/dl-packet-error-rate", "0-1", "", True),
    "ul-per": ("rn", f"{C}/state/counters/ul-packet-error-rate", "0-1", "", True),
    "link-uptime": ("rn", f"{C}/state/uptime", "s", "", None),
    "rf-range": ("rn", f"{C}/state/rf-range", "m", "", None),
    # Software 4.x+ path; history switches to ALIGN_PRE4 for an RN on older software.
    "align-metric": ("rn", f"{C}/radios/global/state/align-metric/instant", "dB", "", None),
    "rn-rx-level": ("rn", f"{C}/radios/radio/state/rx-signal-level/avg", "dBm", '"radio_frequency"', False),
    "rn-inr": ("rn", f"{C}/radios/radio/state/interference-noise-ratio/max", "dB", '"radio_frequency"', True),
    # Unit not documented; Kbps assumed (matches the rate fields, ~200 Mbps per 40 MHz carrier).
    "dl-capacity": ("rn", f"{C}/radios/radio/state/potential-capacity/dl/avg", "Kbps", '"radio_frequency"', None),
    "ul-capacity": ("rn", f"{C}/radios/radio/state/potential-capacity/ul/avg", "Kbps", '"radio_frequency"', None),
    "rn-temperature": ("rn", f"{C}/platform/state/temperature/avg", "C", "", True),
    "rn-cpu": ("rn", f"{C}/system/cpus/cpu/state/total/avg", "%", "", True),
    "rn-memory": ("rn", f"{C}/platform/state/memory/utilized", "%", "", True),
    "sector-dl": ("bn", "/connections/global/state/dl-subscriber-rate", "Kbps", "", None),
    "sector-ul": ("bn", "/connections/global/state/ul-subscriber-rate", "Kbps", "", None),
    "active-connections": ("bn", "/connections/global/state/active-connections", "count", "", None),
    "utilization": ("bn", "/connections/global/state/resource-utilization/avg", "%", "", True),
    "rx-level": ("bn", "/radios/radio/state/rx-signal-level/avg", "dBm", '"radio_id"', None),
    "inr": ("bn", "/radios/radio/state/interference-noise-ratio/max", "dB", '"radio_id"', True),
    "bn-uptime": ("bn", "/system/state/uptime", "s", "", None),
    "bn-cpu": ("bn", "/system/cpus/cpu/state/total/avg", "%", '"cpu_index"', True),
    "bn-temperature": ("bn", "/platform/components/component/state/temperature/avg", "C",
                       '"component_name"', True),
    "bn-memory": ("bn", "/platform/components/component/state/memory/utilized", "%",
                  '"component_name"', True),
    "psu-voltage": ("bn", "/platform/components/component/power-supply/state/output-voltage", "V",
                    '"component_name"', None),
}

# Alignment metric below software 4.x (the app note moved it in 4.x). Older RNs also send
# the 4.x path, with values (~126 observed) that don't mean the same thing.
ALIGN_PRE4 = f"{C}/state/alignment-metric/instant"
# A carrier silent this long while its RN still reports has been dropped or retuned.
CARRIER_STALE_S = 300


def software_major(version: str | None) -> int | None:
    """Major release from a version like SYS.A3.R10.XXX.4.330.001.00 -> 4."""
    m = re.search(r"(\d+)\.\d+\.\d+\.\d+$", str(version or ""))
    return int(m.group(1)) if m else None


def bearing_distance(a: tuple, b: tuple) -> tuple[float, float]:
    """Great-circle (bearing in degrees, distance in m) from point a to b, each (lat, lon)."""
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    dl = lo2 - lo1
    dist = 2 * 6371000 * math.asin(math.sqrt(math.sin((la2 - la1) / 2) ** 2
                                             + math.cos(la1) * math.cos(la2) * math.sin(dl / 2) ** 2))
    brg = math.degrees(math.atan2(math.sin(dl) * math.cos(la2),
                                  math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(dl)))
    return brg % 360, dist


def angle_diff(a: float, b: float) -> float:
    """Signed a - b in degrees, in [-180, 180)."""
    return (a - b + 180) % 360 - 180


class InfluxError(RuntimeError):
    pass


class NotStreaming(LookupError):
    pass


def check_read_only(q: str) -> str:
    """Allow one SELECT or SHOW statement, never INTO. Raises ValueError otherwise.

    Checks the raw text on purpose: skipping quoted spans let a quote inside a /regex/
    hide INTO or a second statement. A name or string holding ';' or 'into' is refused too.
    """
    q = q.strip().rstrip(";").strip()
    if ";" in q:
        raise ValueError("one statement per query (';' is refused anywhere in the text)")
    if not re.match(r"(?i)^(select|show)\b", q):
        raise ValueError("only SELECT and SHOW are allowed")
    if re.search(r"(?i)\binto\b", q):
        raise ValueError("SELECT ... INTO writes data and is not allowed ('into' is refused anywhere)")
    return q


def sq(value: str) -> str:
    """Single-quote a tag value for InfluxQL."""
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def dq(name: str) -> str:
    """Double-quote an identifier for InfluxQL."""
    return '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Client:
    def __init__(self):
        self.url = (os.environ.get("TARANA_INFLUX_URL") or DEFAULT_URL).rstrip("/")
        self.db = os.environ.get("TARANA_INFLUX_DB") or DEFAULT_DB
        user = os.environ.get("TARANA_INFLUX_USER", "")
        password = os.environ.get("TARANA_INFLUX_PASSWORD", "")
        if not user or not password:
            raise InfluxError("TARANA_INFLUX_USER and TARANA_INFLUX_PASSWORD must be set "
                              "(in ~/.config/infowest/.env); see the skill's .env.sample")
        # Basic auth header, not u=/p= params: passwords may hold URL-special characters.
        self.auth = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()

    def query(self, q: str) -> list[dict]:
        """Run one read-only statement; return its series list (may be empty)."""
        q = check_read_only(q)
        params = urllib.parse.urlencode({"db": self.db, "q": q, "epoch": "s"})
        req = urllib.request.Request(f"{self.url}/query?{params}", method="GET",
                                     headers={"Authorization": self.auth})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.load(resp)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            raise InfluxError(f"HTTP {exc.code}: {detail}") from None
        except urllib.error.URLError as exc:
            raise InfluxError(f"cannot reach {self.url}: {exc.reason}") from None
        except json.JSONDecodeError:
            raise InfluxError(f"{self.url} answered with something other than JSON "
                              "(a proxy or login page?)") from None
        except OSError as exc:  # includes read timeouts, which aren't URLError
            raise InfluxError(f"request to {self.url} failed: {exc}; a shorter --since may help") from None
        if body.get("error"):
            raise InfluxError(body["error"])
        result = (body.get("results") or [{}])[0]
        if result.get("error"):
            raise InfluxError(result["error"])
        return result.get("series") or []


def rows(series: dict) -> list[dict]:
    cols = series["columns"]
    return [dict(zip(cols, v)) for v in series["values"]]


def fmt(value, unit=""):
    if value is None:
        return "-"
    if unit == "s" and isinstance(value, (int, float)):
        d, rem = divmod(int(value), 86400)
        h, rem = divmod(rem, 3600)
        return f"{d}d{h:02d}h{rem // 60:02d}m"
    if isinstance(value, float):
        return f"{value:.3f}" if unit == "0-1" else f"{value:.1f}"
    return str(value)


def age(ts) -> str:
    return "-" if ts is None else fmt(max(0, time.time() - ts), "s")


def table(header: list[str], body: list[list]):
    widths = [max(len(str(x)) for x in col) for col in zip(header, *body)] if body else [len(h) for h in header]
    for line in [header] + body:
        print("  ".join(str(x).ljust(w) for x, w in zip(line, widths)).rstrip())


# ---- device directory -------------------------------------------------------

def bn_directory(cl: Client, since: str) -> list[dict]:
    """BNs with a hostname point in the window: [{serial, hostname, seen}]."""
    out = []
    for s in cl.query(f'SELECT last("/system/state/hostname") FROM /.*/ WHERE time > now() - {since}'):
        r = rows(s)[0]
        out.append({"serial": s["name"], "hostname": r["last"], "seen": r["time"]})
    return sorted(out, key=lambda d: str(d["hostname"]))


def rn_directory(cl: Client, since: str, bn: str | None = None) -> list[dict]:
    """RNs with a hostname point in the window: [{serial, hostname, bn, seen}].

    Fleet-wide, an RN that moved to another BN in the window has a series under each;
    only the most recent is kept, so `bn` is the BN it's on now.
    """
    frm = dq(bn) if bn else "/.*/"
    latest = {}
    for s in cl.query(f'SELECT last("{C}/system/state/hostname") FROM {frm} '
                      f"WHERE time > now() - {since} GROUP BY {RN_TAG}"):
        r = rows(s)[0]
        d = {"serial": s["tags"]["connection_device-id"], "hostname": r["last"], "bn": s["name"], "seen": r["time"]}
        if d["serial"] not in latest or d["seen"] > latest[d["serial"]]["seen"]:
            latest[d["serial"]] = d
    return sorted(latest.values(), key=lambda d: str(d["hostname"]))


def moved_away(rns: dict, bn: str, serial: str) -> bool:
    """True for an RN's leftover series on a BN it has since left."""
    return serial in rns and rns[serial]["bn"] != bn


def norm(text) -> str:
    """Lowercase with whitespace collapsed: TCS hostnames carry stray and trailing spaces."""
    return " ".join(str(text or "").split()).lower()


def words(text) -> list[str]:
    """norm()'s words with punctuation as spacing too, so '1001-rn' and '1001 - RN' compare equal."""
    return [w for w in re.split(r"[\W_]+", norm(text)) if w]


def word_in(w: str, text: str) -> bool:
    """A number must match a whole number ('1002' is not in '100234'); anything else may be a fragment."""
    if w.isdigit():
        return re.search(rf"(?<![0-9]){w}(?![0-9])", text) is not None
    return w in text


def match_devices(items, name: str, partial: bool = True) -> list[dict]:
    """Devices whose serial or hostname equals `name`; failing that (if `partial`), those
    whose hostname or serial contains every word of it, e.g. '1001' or 'example 1001' finds
    'RN-EXAMPLE-1001'. Case, spacing and punctuation are ignored; numbers match whole."""
    q = norm(name)
    if not q:
        return []
    exact = [d for d in items if q in (norm(d["serial"]), norm(d["hostname"]))]
    qw = words(name)
    if exact or not partial or not qw:
        return exact
    texts = [(d, " ".join(words(d["hostname"]) + words(d["serial"]))) for d in items]
    return [d for d, text in texts if all(word_in(w, text) for w in qw)]


def resolve(cl: Client, name: str, since: str, kind: str, items: list[dict] | None = None) -> dict:
    """Find a BN or RN by serial or hostname, exact or partial (see match_devices). `items` is
    the directory of `kind` when the caller already holds it."""
    if items is None:
        items = bn_directory(cl, since) if kind == "bn" else rn_directory(cl, since)
    hits = match_devices(items, name)
    if len(hits) > 1:
        shown = ", ".join(f"{str(d['hostname']).strip()!r} ({d['serial']})" for d in hits[:10])
        more = f" and {len(hits) - 10} more" if len(hits) > 10 else ""
        raise ValueError(f"{name!r} matches {len(hits)} {kind.upper()}s: {shown}{more}; "
                         "give more of the name, or the serial")
    if not hits:
        other = "rn" if kind == "bn" else "bn"
        alt = bn_directory(cl, since) if other == "bn" else rn_directory(cl, since)
        # Exact only: a fragment found among the other kind says nothing about this device.
        if match_devices(alt, name, partial=False):
            raise ValueError(f"{name!r} is a{'n' if other == 'rn' else ''} {other.upper()}, not a"
                             f"{'n' if kind == 'rn' else ''} {kind.upper()}; pick a command or metric "
                             f"for {other.upper()}s (`telemetry.py metrics` lists each metric's scope)")
        raise NotStreaming(f"no {kind.upper()} {name!r} in telemetry for the last {since}. It may not be "
                           "streaming yet (telemetry is enabled per sector/region in TCS). Check the device "
                           "in the TCS portal.")
    hit = hits[0]
    if norm(name) not in (norm(hit["serial"]), norm(hit["hostname"])):
        print(f"matched {str(hit['hostname']).strip()!r} ({hit['serial']}) by partial name", file=sys.stderr)
    return hit


# ---- commands ---------------------------------------------------------------

def last_values(cl: Client, frm: str, fields: dict, where: str, since: str, group: str = "") -> list[dict]:
    sel = ", ".join(f'last("{path}") AS {dq(alias)}' for alias, path in fields.items())
    w = f"{where} AND " if where else ""
    g = f" GROUP BY {group}" if group else ""
    series = cl.query(f"SELECT {sel} FROM {dq(frm)} WHERE {w}time > now() - {since}{g}")
    if not series and not group:
        # One row of Nones keeps snapshot callers simple when nothing matched.
        return [{"columns": ["time", *fields], "values": [[None] * (len(fields) + 1)]}]
    return series


def cmd_bns(cl, args):
    items = bn_directory(cl, args.since)
    if args.json:
        return print(json.dumps(items, indent=2))
    table(["hostname", "serial", "last seen"], [[d["hostname"], d["serial"], age(d["seen"])] for d in items])
    print(f"\n{len(items)} BN(s) streaming in the last {args.since}", file=sys.stderr)


def cmd_rns(cl, args):
    bn = resolve(cl, args.bn, args.since, "bn")
    stale = parse_duration(args.stale)
    # Fleet-wide, so an RN that moved to another BN is recognised and its leftover series skipped.
    rns = {d["serial"]: d for d in rn_directory(cl, args.since)}
    fields = {"status": f"{C}/state/status", "dl_snr": f"{C}/state/dl-snr", "ul_snr": f"{C}/state/ul-snr",
              "path_loss": f"{C}/state/path-loss", "dl_per": f"{C}/state/counters/dl-packet-error-rate",
              "ul_per": f"{C}/state/counters/ul-packet-error-rate", "dl_rate": f"{C}/state/counters/dl-rate",
              "ul_rate": f"{C}/state/counters/ul-rate", "uptime": f"{C}/state/uptime"}
    out = []
    for s in last_values(cl, bn["serial"], fields, "", args.since, RN_TAG):
        sn = s["tags"]["connection_device-id"]
        if moved_away(rns, bn["serial"], sn):
            continue
        r = rows(s)[0]
        d = rns.get(sn, {})
        # `seen` (the directory's single-selector last()) is the real last point; the
        # multi-selector row time isn't.
        stopped = d.get("seen") is not None and time.time() - d["seen"] > stale
        out.append({"hostname": d.get("hostname"), "serial": sn, "status": RN_STATUS.get(r["status"], r["status"]),
                    **{k: r[k] for k in fields if k != "status"}, "seen": d.get("seen"),
                    "stopped_reporting": stopped})
    out.sort(key=lambda d: str(d["hostname"]))
    if args.json:
        return print(json.dumps({"bn": bn, "rns": out}, indent=2))
    print(f"BN {bn['hostname']} ({bn['serial']})")
    table(["hostname", "serial", "status", "dl_snr", "ul_snr", "path_loss", "dl_per", "ul_per",
           "dl_kbps", "ul_kbps", "link_up", "seen"],
          [[d["hostname"] or "-", d["serial"], f"{d['status']} (stale)" if d["stopped_reporting"] else d["status"],
            fmt(d["dl_snr"]), fmt(d["ul_snr"]),
            fmt(d["path_loss"]), fmt(d["dl_per"], "0-1"), fmt(d["ul_per"], "0-1"), fmt(d["dl_rate"]),
            fmt(d["ul_rate"]), fmt(d["uptime"], "s"), age(d["seen"])] for d in out])
    n = sum(d["stopped_reporting"] for d in out)
    if n:
        print(f"\n{n} RN(s) marked (stale) stopped reporting over {args.stale} ago; their values are the "
              "last they sent, not current", file=sys.stderr)


def cmd_bn(cl, args):
    bn = resolve(cl, args.bn, args.since, "bn")
    sn = bn["serial"]
    one = rows(last_values(cl, sn, {
        "uptime": "/system/state/uptime", "active_connections": "/connections/global/state/active-connections",
        "sector_dl_kbps": "/connections/global/state/dl-subscriber-rate",
        "sector_ul_kbps": "/connections/global/state/ul-subscriber-rate",
        "utilization_pct": "/connections/global/state/resource-utilization/avg",
        "gps_lock": "/system/clock/state/gps/lock-status", "clock": "/system/clock/state/status",
        "upgrade": "/system/software/state/upgrade-status",
        "boot_reason": "/system/software/state/boot-reason"}, "", args.since)[0])[0]
    one["gps_lock"] = GPS_LOCK.get(one["gps_lock"], one["gps_lock"])
    one["clock"] = CLOCK.get(one["clock"], one["clock"])
    one["upgrade"] = UPGRADE.get(one["upgrade"], one["upgrade"])
    carriers = [{"radio_id": s["tags"]["radio_id"], "status": RADIO_STATUS.get(r["status"], r["status"]),
                 "frequency_khz": r["freq"], "rx_level_dbm": r["rx"], "inr_db": r["inr"]}
                for s in last_values(cl, sn, {"status": "/radios/radio/state/status",
                                               "freq": "/radios/radio/state/operating-frequency",
                                               "rx": "/radios/radio/state/rx-signal-level/avg",
                                               "inr": "/radios/radio/state/interference-noise-ratio/max"},
                                     "", args.since, '"radio_id"') for r in rows(s)]
    comps = {s["tags"]["component_name"]: rows(s)[0] for s in last_values(
        cl, sn, {"software": "/platform/components/component/state/software-version",
                 "temp_c": "/platform/components/component/state/temperature/avg",
                 "memory_pct": "/platform/components/component/state/memory/utilized",
                 "psu_v": "/platform/components/component/power-supply/state/output-voltage"},
        "", args.since, '"component_name"')}
    comps = {k: {f: v for f, v in r.items() if f != "time" and v is not None} for k, r in comps.items()}
    comps = {k: v for k, v in comps.items() if v}
    one.pop("time", None)
    if args.json:
        return print(json.dumps({**bn, **one, "carriers": carriers, "components": comps}, indent=2))
    print(f"BN {bn['hostname']} ({sn}), last seen {age(bn['seen'])} ago")
    for k, v in one.items():
        print(f"  {k:20s} {fmt(v, 's' if k == 'uptime' else '')}")
    print("carriers:")
    table(["  radio", "status", "freq_khz", "rx_dbm", "inr_db"],
          [[f"  {c['radio_id']}", c["status"], c["frequency_khz"], fmt(c["rx_level_dbm"]), fmt(c["inr_db"])]
           for c in carriers])
    print("components:")
    for k, v in comps.items():
        print(f"  {k:12s} " + "  ".join(f"{f}={fmt(x)}" for f, x in v.items()))


def cmd_rn(cl, args):
    rn = resolve(cl, args.rn, args.since, "rn")
    where = f"{RN_TAG} = {sq(rn['serial'])}"
    one = rows(last_values(cl, rn["bn"], {
        "status": f"{C}/state/status", "last_change_reason": f"{C}/state/last-change-reason-display-message",
        "link_uptime": f"{C}/state/uptime", "rn_uptime": f"{C}/system/state/uptime",
        "dl_snr_db": f"{C}/state/dl-snr", "ul_snr_db": f"{C}/state/ul-snr", "path_loss_db": f"{C}/state/path-loss",
        "rf_range_m": f"{C}/state/rf-range", "dl_per": f"{C}/state/counters/dl-packet-error-rate",
        "ul_per": f"{C}/state/counters/ul-packet-error-rate", "dl_kbps": f"{C}/state/counters/dl-rate",
        "ul_kbps": f"{C}/state/counters/ul-rate", "sla_profile": f"{C}/state/sla-profile",
        "sla_dl_peak_mbps": f"{C}/sla/state/dl-peak-rate", "sla_ul_peak_mbps": f"{C}/sla/state/ul-peak-rate",
        "align_metric_db": f"{C}/radios/global/state/align-metric/instant", "align_pre4": ALIGN_PRE4,
        "temp_c": f"{C}/platform/state/temperature/avg", "memory_pct": f"{C}/platform/state/memory/utilized",
        "software": f"{C}/platform/state/software-version",
        "azimuth_deg": f"{C}/system/install/state/azimuth", "tilt_deg": f"{C}/system/install/state/tilt",
        "height_agl_m": f"{C}/system/install/state/height-agl",
        "lat": f"{C}/system/install/state/latitude", "lon": f"{C}/system/install/state/longitude"},
        where, args.since)[0])[0]
    one.pop("time", None)
    one["status"] = RN_STATUS.get(one["status"], one["status"])
    pre4 = one.pop("align_pre4")
    major = software_major(one["software"])
    if major is not None and major < 4:
        one["align_metric_db"] = pre4
    elif major is None:
        print("(software version unknown: align_metric_db is the 4.x field, meaningless below 4.x)",
              file=sys.stderr)

    bn = rows(last_values(cl, rn["bn"], {
        "hostname": "/system/state/hostname", "azimuth": "/system/install/state/azimuth",
        "lat": "/system/install/state/latitude", "lon": "/system/install/state/longitude"}, "", args.since)[0])[0]
    bn_name = bn["hostname"] or rn["bn"]
    # last() over the window keeps a carrier the RN has since dropped, so check each
    # carrier's real last point (single selector) against when the RN last reported.
    carrier_seen = {(x.get("tags") or {}).get("radio_frequency"): rows(x)[0]["time"] for x in cl.query(
        f'SELECT last("{C}/radios/radio/state/rx-signal-level/avg") FROM {dq(rn["bn"])} '
        f'WHERE {where} AND time > now() - {args.since} GROUP BY "radio_frequency"')}
    dropped = []
    carriers = []
    for s in last_values(cl, rn["bn"], {
            "rx_dbm": f"{C}/radios/radio/state/rx-signal-level/avg",
            "path_loss_db": f"{C}/radios/radio/state/path-loss/instant",
            "inr_max_db": f"{C}/radios/radio/state/interference-noise-ratio/max",
            "potential_dl_kbps": f"{C}/radios/radio/state/potential-capacity/dl/avg",
            "potential_ul_kbps": f"{C}/radios/radio/state/potential-capacity/ul/avg"},
            where, args.since, '"radio_frequency"'):
        freq = (s.get("tags") or {}).get("radio_frequency")
        r = rows(s)[0]
        r.pop("time", None)
        seen = carrier_seen.get(freq)
        if freq and seen is not None and rn["seen"] - seen > CARRIER_STALE_S:
            dropped.append(f"{float(freq) / 1000:g}")
        elif freq and any(v is not None for v in r.values()):
            carriers.append({"frequency_mhz": float(freq) / 1000, **r})
    carriers.sort(key=lambda c: c["frequency_mhz"])
    if dropped:
        print(f"(left out carrier(s) {', '.join(dropped)} MHz: no Rx level for over {CARRIER_STALE_S // 60} min "
              "while the RN kept reporting, so dropped or retuned)", file=sys.stderr)

    # Geometry from the install coordinates. The coordinates aren't printed, but bearing plus
    # distance from the BN still locate the RN, so this output is CPNI like the rest.
    lat, lon = one.pop("lat"), one.pop("lon")
    if None not in (lat, lon, bn["lat"], bn["lon"]):
        to_bn, dist = bearing_distance((lat, lon), (bn["lat"], bn["lon"]))
        from_bn, _ = bearing_distance((bn["lat"], bn["lon"]), (lat, lon))
        one["gps_distance_m"] = round(dist)
        if one["azimuth_deg"] is not None:
            one["aim_error_deg"] = round(angle_diff(one["azimuth_deg"], to_bn))
        if bn["azimuth"] is not None:
            one["bn_offboresight_deg"] = round(angle_diff(from_bn, bn["azimuth"]))
    if one["rf_range_m"] and one["path_loss_db"] is not None and carriers:
        mhz = sum(c["frequency_mhz"] for c in carriers) / len(carriers)
        fspl = 20 * math.log10(one["rf_range_m"] / 1000) + 20 * math.log10(mhz) + 32.44
        one["excess_path_loss_db"] = round(one["path_loss_db"] - fspl, 1)
    for d in ("dl", "ul"):
        vals = [c[f"potential_{d}_kbps"] for c in carriers if c[f"potential_{d}_kbps"] is not None]
        one[f"potential_{d}_kbps"] = round(sum(vals)) if vals else None

    if args.json:
        return print(json.dumps({**rn, "bn_hostname": bn_name, **one, "carriers": carriers}, indent=2))
    print(f"RN {rn['hostname']} ({rn['serial']}) on BN {bn_name}, last seen {age(rn['seen'])} ago")
    for k, v in one.items():
        print(f"  {k:20s} {fmt(v, 's' if k.endswith('uptime') else ('0-1' if k.endswith('per') else ''))}")
    print("carriers (potential capacity unit assumed Kbps):")
    table(["  freq_mhz", "rx_dbm", "path_loss", "inr_max", "pot_dl_kbps", "pot_ul_kbps"],
          [[f"  {c['frequency_mhz']:g}", fmt(c["rx_dbm"]), fmt(c["path_loss_db"]), fmt(c["inr_max_db"]),
            fmt(round(c["potential_dl_kbps"]) if c["potential_dl_kbps"] is not None else None),
            fmt(round(c["potential_ul_kbps"]) if c["potential_ul_kbps"] is not None else None)]
           for c in carriers])
    print("  excess_path_loss_db is path loss above free space at rf_range; aim_error_deg is the RN's "
          "installed azimuth minus its bearing to the BN", file=sys.stderr)


def cmd_history(cl, args):
    scope, path, unit, group, _ = metric(args.metric)
    dev = resolve(cl, args.device, args.since, scope)
    if args.metric == "align-metric":
        # From the BN the RN is on now: an RN's old BNs hold its old software versions.
        s = cl.query(f'SELECT first("{C}/platform/state/software-version"), '
                     f'last("{C}/platform/state/software-version") FROM {dq(dev["bn"])} '
                     f"WHERE {RN_TAG} = {sq(dev['serial'])} AND time > now() - {args.since}")
        r = rows(s[0])[0] if s else {}
        major, first_major = software_major(r.get("last")), software_major(r.get("first"))
        if major is None:
            print("(software version unknown: using the 4.x alignment field, meaningless below 4.x)",
                  file=sys.stderr)
        elif major < 4:
            path = ALIGN_PRE4
            print(f"(software {major}.x: using the pre-4.x alignment field)", file=sys.stderr)
        if first_major is not None and major is not None and (first_major < 4) != (major < 4):
            print(f"(the RN went from software {first_major}.x to {major}.x in this window; points from "
                  "before the change use the other field and don't mean the same thing)", file=sys.stderr)
    # An RN's history spans every BN it was on in the window, one series per BN.
    frm, where = ("/.*/", f"{RN_TAG} = {sq(dev['serial'])} AND ") if scope == "rn" else (dq(dev["serial"]), "")
    g = f", {group}" if group else ""
    series = cl.query(f'SELECT {args.agg}("{path}") FROM {frm} WHERE {where}time > now() - {args.since} '
                      f"GROUP BY time({args.every}){g} fill(none)")
    for s in series:
        if scope == "rn":
            s["tags"] = {"bn": s["name"], **(s.get("tags") or {})}
    if args.json or args.csv:
        out = [{"time": r["time"], **(s.get("tags") or {}), "value": r[args.agg]} for s in series for r in rows(s)]
        if args.json:
            return print(json.dumps(out, indent=2))
        keys = list(out[0]) if out else ["time", "value"]
        print(",".join(keys))
        for r in out:
            print(",".join(str(r.get(k, "")) for k in keys))
        return
    print(f"{args.metric} ({unit}, {args.agg} per {args.every}) for {dev['hostname']}, last {args.since}")
    for s in series:
        vals = [r[args.agg] for r in rows(s)]
        label = " ".join(f"{k}={v}" for k, v in (s.get("tags") or {}).items()) or "value"
        if not vals:
            continue
        print(f"  {label}: n={len(vals)} min={fmt(min(vals), unit)} max={fmt(max(vals), unit)} "
              f"last={fmt(vals[-1], unit)}")
    if not series:
        print("  no points (field not streamed by this device, or nothing in the window)")
    else:
        print("  (use --csv or --json for every point)", file=sys.stderr)


def cmd_worst(cl, args):
    scope, path, unit, group, worse_high = metric(args.metric)
    if scope != "rn" or group:
        raise ValueError(f"worst ranks per-RN metrics; {args.metric} isn't one")
    if worse_high is None:
        raise ValueError(f"{args.metric} has no worse direction; use history or query")
    rns = {d["serial"]: d for d in rn_directory(cl, args.since)}
    bns = {d["serial"]: d["hostname"] for d in bn_directory(cl, args.since)}
    out = []
    for s in cl.query(f'SELECT mean("{path}") FROM /.*/ WHERE time > now() - {args.since} GROUP BY {RN_TAG}'):
        sn = s["tags"]["connection_device-id"]
        v = rows(s)[0]["mean"]
        if v is not None and not moved_away(rns, s["name"], sn):
            out.append([rns.get(sn, {}).get("hostname") or "-", sn, bns.get(s["name"], s["name"]), v])
    out.sort(key=lambda r: r[3], reverse=worse_high)
    out = out[:args.n]
    if args.json:
        return print(json.dumps([dict(zip(["hostname", "serial", "bn", "mean"], r)) for r in out], indent=2))
    print(f"worst {len(out)} RN(s) by mean {args.metric} ({unit}) over {args.since}")
    table(["hostname", "serial", "bn", f"mean_{args.metric}"], [r[:3] + [fmt(r[3], unit)] for r in out])


def cmd_down(cl, args):
    stale = parse_duration(args.stale)
    out = []
    bn_list = bn_directory(cl, args.since)
    for d in bn_list:
        if time.time() - d["seen"] > stale:
            out.append(["BN", d["hostname"], d["serial"], "-", "stopped reporting", age(d["seen"])])
    rns = {d["serial"]: d for d in rn_directory(cl, args.since)}
    bns = {d["serial"]: d["hostname"] for d in bn_list}
    for s in cl.query(f'SELECT last("{C}/state/status") AS "status" FROM /.*/ '
                      f"WHERE time > now() - {args.since} GROUP BY {RN_TAG}"):
        sn = s["tags"]["connection_device-id"]
        if moved_away(rns, s["name"], sn):
            continue
        r = rows(s)[0]
        d = rns.get(sn, {})
        stopped = time.time() - r["time"] > stale
        if r["status"] != 1 or stopped:
            reason = "stopped reporting" if stopped else f"status {RN_STATUS.get(r['status'], r['status'])}"
            out.append(["RN", d.get("hostname", "-"), sn, bns.get(s["name"], s["name"]), reason, age(r["time"])])
    if args.json:
        return print(json.dumps([dict(zip(["type", "hostname", "serial", "bn", "reason", "last_seen"], r))
                                 for r in out], indent=2))
    if not out:
        print(f"nothing down: every device seen in the last {args.since} reported within {args.stale}, "
              "and every RN's latest status is UP")
    else:
        table(["type", "hostname", "serial", "bn", "reason", "last seen"], out)


def mac_prefix(text: str) -> str | None:
    """Normalise a MAC or prefix of at least the OUI (':', '-', '.', spaces or no separators) to the
    stored lowercase colon form, e.g. '2C-EA-7F' -> '2c:ea:7f'. None if it isn't MAC-shaped."""
    text = text.strip().lower()
    groups = re.split(r"[\s:\-]+", text)
    if len(groups) > 1 and all(1 <= len(g) <= 2 for g in groups):
        # Unpadded octets (macOS arp: 0:0:5e:0:53:1). Short of a full MAC, the last group may be
        # a partial octet, so it stays as typed.
        last = groups.pop() if len(groups) < 6 else None
        text = "".join(g.zfill(2) for g in groups) + (last or "")
    digits = re.sub(r"[\s:\-.]", "", text)
    if not 6 <= len(digits) <= 12 or not re.fullmatch(r"[0-9a-f]+", digits):
        return None
    return ":".join(digits[i:i + 2] for i in range(0, len(digits), 2))


def cmd_mac(cl, args):
    rns = {d["serial"]: d for d in rn_directory(cl, args.since)}
    # Exact RN names first: a hostname like '100234' or 'cafe-1001' is MAC-shaped too. Partial
    # name matches come after MAC parsing (in resolve), so a hex fragment means a MAC, even an
    # all-digit account number.
    hits = match_devices(rns.values(), args.target, partial=False)
    prefix = None if hits else mac_prefix(args.target)
    if prefix is not None:
        # The MAC is a tag: exact match for a full MAC, else a regex (mac_prefix leaves only hex and colons).
        cond = f"= {sq(prefix)}" if len(prefix) == 17 else f"=~ /^{prefix}/"
        frm, where = "/.*/", f'"entry_mac-address" {cond} AND '
    else:
        # resolve() does the partial match and raises the ambiguity and not-streaming errors.
        rn = hits[0] if len(hits) == 1 else resolve(cl, args.target, args.since, "rn", list(rns.values()))
        frm, where = dq(rn["bn"]), f"{RN_TAG} = {sq(rn['serial'])} AND "
    mt = f"{C}/network/mac-table/entries/entry"
    tail = (f'FROM {frm} WHERE {where}time > now() - {args.since} '
            f'GROUP BY {RN_TAG}, "entry_mac-address", "entry_vlan"')

    def key(s):
        return s["name"], s["tags"]["connection_device-id"], s["tags"].get("entry_mac-address"), s["tags"].get("entry_vlan")

    # One selector per query: with two, InfluxDB 1.8 returns the window start as the time.
    types = cl.query(f'SELECT last("{mt}/state/entry-type") {tail}')
    ports = {key(s): rows(s)[0]["last"]
             for s in cl.query(f'SELECT last("{mt}/interface/interface-ref/state/interface") {tail}')} if types else {}
    bns = {d["serial"]: d["hostname"] for d in bn_directory(cl, args.since)} if types else {}
    out = []
    for s in types:
        bn_sn, sn, mac, vlan = key(s)
        if moved_away(rns, bn_sn, sn):
            continue
        r = rows(s)[0]
        out.append({"mac": mac, "vlan": vlan, "rn_hostname": rns.get(sn, {}).get("hostname"), "rn_serial": sn,
                    "bn_hostname": bns.get(bn_sn), "bn_serial": bn_sn, "port": ports.get(key(s)),
                    "entry_type": r["last"], "seen": r["time"]})
    out.sort(key=lambda d: (str(d["mac"]), -d["seen"]))
    if args.json:
        return print(json.dumps(out, indent=2))
    if not out:
        what = f"MAC {prefix}" if prefix is not None else f"RN {args.target}"
        print(f"no MAC-table entries for {what} in the last {args.since}")
        if prefix is not None:
            print("telemetry covers only streaming sectors; the TCS portal's MAC search covers the rest",
                  file=sys.stderr)
        return
    table(["mac", "vlan", "rn", "rn serial", "bn", "port", "type", "last seen"],
          [[d["mac"], fmt(d["vlan"]), d["rn_hostname"] or "-", d["rn_serial"], d["bn_hostname"] or d["bn_serial"],
            fmt(d["port"]), fmt(d["entry_type"]), age(d["seen"])] for d in out])


def cmd_query(cl, args):
    print(json.dumps(cl.query(args.q), indent=2))


def cmd_metrics(_cl, args):
    if args.json:
        return print(json.dumps({k: dict(zip(["scope", "field", "unit"], v[:3])) for k, v in METRICS.items()},
                                indent=2))
    table(["name", "scope", "unit", "field"], [[k, v[0], v[2], v[1]] for k, v in METRICS.items()])


def metric(name: str):
    if name not in METRICS:
        raise ValueError(f"unknown metric {name!r}; run `telemetry.py metrics`")
    return METRICS[name]


def parse_duration(text: str) -> int:
    m = re.fullmatch(r"(\d+)([smhdw])", text)
    if not m:
        raise ValueError(f"bad duration {text!r} (use e.g. 90s, 15m, 6h, 7d)")
    return int(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[m.group(2)]


def positive_int(text: str) -> int:
    n = int(text)
    if n < 1:
        raise ValueError(text)
    return n


def duration(text: str) -> str:
    parse_duration(text)  # validate before it goes into a query
    return text


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="JSON output")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_, since="1h"):
        sp = sub.add_parser(name, help=help_, parents=[common])
        sp.add_argument("--since", type=duration, default=since, help=f"time window (default {since})")
        return sp

    add("bns", "BNs streaming telemetry, by hostname and serial", "1d")
    sp = add("rns", "RNs on one BN with link metrics")
    sp.add_argument("bn", help="BN hostname or serial, whole or in part")
    sp.add_argument("--stale", type=duration, default="10m",
                    help="no points for this long marks an RN (stale), stopped reporting (default 10m)")
    add("bn", "snapshot of one BN").add_argument("bn", help="BN hostname or serial, whole or in part")
    add("rn", "snapshot of one RN link").add_argument("rn", help="RN hostname or serial, whole or in part")
    sp = add("history", "time series of one metric for one device", "24h")
    sp.add_argument("device", help="BN or RN hostname or serial, whole or in part (per the metric's scope)")
    sp.add_argument("metric", help="metric name; see `metrics`")
    sp.add_argument("--every", type=duration, default="15m", help="bucket size (default 15m)")
    sp.add_argument("--agg", choices=["mean", "min", "max", "last"], default="mean")
    sp.add_argument("--csv", action="store_true", help="every point as CSV")
    sp = add("worst", "rank RNs fleet-wide by a metric")
    sp.add_argument("metric", help="per-RN metric, e.g. dl-snr, path-loss, dl-per")
    sp.add_argument("--n", type=positive_int, default=10)
    sp = add("down", "RNs not UP, and devices that stopped reporting", "1d")
    sp.add_argument("--stale", type=duration, default="10m",
                    help="no points for this long counts as stopped reporting (default 10m)")
    sp = add("mac", "which RN a CPE MAC is behind, or the MACs behind one RN")
    sp.add_argument("target", help="MAC or MAC prefix (any separator), or an RN hostname or serial (a partial name only if it isn't MAC-shaped)")
    sub.add_parser("query", help="one read-only InfluxQL statement (SELECT/SHOW)").add_argument("q")
    sub.add_parser("metrics", help="list metric names, units and fields", parents=[common])
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cl = None if args.cmd == "metrics" else Client()
        {"bns": cmd_bns, "rns": cmd_rns, "bn": cmd_bn, "rn": cmd_rn, "history": cmd_history,
         "worst": cmd_worst, "down": cmd_down, "mac": cmd_mac, "query": cmd_query, "metrics": cmd_metrics}[args.cmd](cl, args)
    except NotStreaming as exc:
        print(f"not in telemetry: {exc}", file=sys.stderr)
        return 4
    except InfluxError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
