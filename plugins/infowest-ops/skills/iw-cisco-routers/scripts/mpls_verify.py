#!/usr/bin/env python3
"""Verify L2VPN pseudowires, MPLS-TE tunnels and OSPF on InfoWest Cisco routers without SSH.

Read-only. Config intent comes from the Oxidized backups that LibreNMS (iw)
serves at /api/v0/oxidized/config/<host>; live state (with --live) comes from
SNMP: CISCO-IETF-PW-MIB cpwVcTable and MPLS-TE-STD-MIB (RFC 3812) tunnel and
actual-route tables, walked with net-snmp's snmpbulkwalk.

  xconnect <device>   every pseudowire on the device (interface/service-instance
                      xconnect, `l2 vfi`, `l2vpn xconnect context` on IOS-XE;
                      `l2vpn xconnect group/p2p` and bridge-domain VFIs on IOS-XR),
                      checked against the far end's config.
  te <device>         every TE tunnel headed on the device: destination,
                      path-options and explicit-path hops, each strict hop
                      checked for OSPF adjacency to the previous router; with
                      --live, the active path-option and the recorded route.
  te --all            the same for every TE headend in Oxidized.
  ospf <device>|--all each OSPF adjacency: both ends' v2 cost (LibreNMS
                      /ospf_ports, live) and v3 cost (config), state, link type.
  ospf-path SRC DST   the OSPF path as configured and with radio links removed.

The LibreNMS token belongs to an admin account (the API cannot be enabled for a
read-only user), so this script only ever sends GET requests. Raw configs stay
in memory: only parsed fields are printed, never config lines.

Env (~/.config/infowest/.env): LIBRENMS_IW_URL / LIBRENMS_IW_TOKEN (or the bare
LIBRENMS_URL / LIBRENMS_TOKEN), CISCO_SNMP_COMMUNITY for --live.
"""

from __future__ import annotations

import argparse
import heapq
import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

API_PREFIX = "/api/v0"
PW_ENTRY = "1.3.6.1.4.1.9.10.106.1.2.1"          # cpwVcEntry
PW_COLS = {"peer": 9, "vc": 10, "oper": 26}       # cpwVcPeerAddr, cpwVcID, cpwVcOperStatus
PW_OPER = {1: "up", 2: "down", 3: "testing", 4: "unknown", 5: "dormant",
           6: "notPresent", 7: "lowerLayerDown"}  # CISCO-IETF-PW-TC-MIB CpwOperStatus
TE_TUNNEL = "1.3.6.1.2.1.10.166.3.2.2.1"          # mplsTunnelEntry
TE_COLS = {"path_in_use": 21, "arhop_index": 22, "chop_index": 23, "oper": 35}
TE_ARHOP_IP = "1.3.6.1.2.1.10.166.3.2.7.1.4"      # mplsTunnelARHopIpAddr
TE_CHOP_IP = "1.3.6.1.2.1.10.166.3.2.8.1.4"       # mplsTunnelCHopIpAddr (XE has no ARHop table)
TE_OPER = {1: "up", 2: "down", 3: "testing", 4: "unknown", 5: "dormant",
           6: "notPresent", 7: "lowerLayerDown"}
IPV4 = r"\d{1,3}(?:\.\d{1,3}){3}"


class VerifyError(Exception):
    """A user-facing error with an already-readable message."""


class SnmpNoResponse(Exception):
    """The agent never answered: ACL, wrong community, or host down. Not the same as an empty MIB."""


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


# --------------------------------------------------------------------------- LibreNMS (GET only)

class LibreNMS:
    def __init__(self, timeout: int) -> None:
        self.base = (os.environ.get("LIBRENMS_IW_URL") or os.environ.get("LIBRENMS_URL") or "").rstrip("/")
        self.token = os.environ.get("LIBRENMS_IW_TOKEN") or os.environ.get("LIBRENMS_TOKEN") or ""
        if not self.base or not self.token:
            raise VerifyError("set LIBRENMS_IW_URL and LIBRENMS_IW_TOKEN (see env.example)")
        self.timeout = timeout
        self._devices: list[dict[str, Any]] | None = None
        self._ip_rows: list[dict[str, Any]] | None = None
        self._ip_ports: dict[str, int] | None = None
        self._ports: dict[int, dict[str, Any]] | None = None
        self._ospf_ports: list[dict[str, Any]] | None = None
        self._ospf_adjs: list[dict[str, Any]] | None = None
        self._ospf_nbrs: dict[Any, dict[str, str]] | None = None
        self._nbr_devs: dict[Any, set[Any]] = {}
        self._configs: dict[str, list[str] | None] = {}

    def get(self, path: str) -> Any:
        """GET one API path. There is deliberately no other HTTP method in this script."""
        url = self.base + API_PREFIX + urllib.parse.quote(path, safe="/?=&,")    # keep query strings intact
        req = urllib.request.Request(url, method="GET", headers={
            "X-Auth-Token": self.token, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise VerifyError(f"{exc.code} on GET {path}") from None
        except urllib.error.URLError as exc:
            raise VerifyError(f"cannot reach {self.base}: {exc.reason}") from None
        except (ValueError, OSError):    # bad header value, read timeout, bad JSON; text may embed the token
            raise VerifyError(f"request failed on GET {path}") from None

    @staticmethod
    def _rows(payload: Any, key: str) -> list[dict[str, Any]]:
        if isinstance(payload, dict) and isinstance(payload.get(key), list):
            return payload[key]
        return []

    def devices(self) -> list[dict[str, Any]]:
        if self._devices is None:
            self._devices = self._rows(self.get("/devices"), "devices")
        return self._devices

    def find_device(self, ref: str) -> dict[str, Any]:
        """Match a hostname/mgmt IP exactly, then any interface IP (e.g. Lo0), then a sysName
        or its short name exactly, else a unique sysName prefix."""
        devs = self.devices()
        for d in devs:
            if ref in (d.get("hostname"), d.get("ip")):
                return d
        if re.fullmatch(IPV4, ref) and (d := self.device_for_ip(ref)):
            return d
        low = ref.lower()
        # Exact before prefix, or "core1" would be ambiguous with "core100-1"
        exact = [d for d in devs if low in (s := str(d.get("sysName") or "").lower(), s.split(".")[0])]
        if len(exact) == 1:
            return exact[0]
        hits = [d for d in devs if str(d.get("sysName") or "").lower().startswith(low)]
        if len(hits) == 1:
            return hits[0]
        if not hits:
            raise VerifyError(f"no LibreNMS device matches {ref!r}")
        names = ", ".join(sorted(str(d.get("sysName")) for d in hits[:8]))
        raise VerifyError(f"{ref!r} is ambiguous: {names}")

    def ip_table(self) -> list[dict[str, Any]]:
        if self._ip_rows is None:
            self._ip_rows = self._rows(self.get("/resources/ip/addresses"), "ip_addresses")
        return self._ip_rows

    def ip_masks(self) -> dict[str, int]:
        """Interface IP → its true prefix length; IPs LibreNMS has no mask for are absent."""
        return {r["ipv4_address"]: int(r["ipv4_prefixlen"]) for r in self.ip_table()
                if r.get("ipv4_address") and r.get("ipv4_prefixlen")}

    def ports(self) -> dict[int, dict[str, Any]]:
        """Every port in one call (about 46k rows), keyed by port_id."""
        if self._ports is None:
            payload = self.get("/ports?columns=port_id,device_id,ifName,ifAlias,ifSpeed,ifOperStatus")
            self._ports = {int(p["port_id"]): p for p in self._rows(payload, "ports") if p.get("port_id")}
        return self._ports

    @staticmethod
    def _current(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
        """One row per (device, key): prefer the current '' context over stale NULL-context leftovers,
        and normalise a port_id of 0 / "0" to None."""
        best: dict[tuple[Any, Any], dict[str, Any]] = {}
        for r in rows:
            r = {**r, "port_id": int(r["port_id"]) if r.get("port_id") and str(r["port_id"]) != "0" else None}
            k = (r.get("device_id"), r.get(key))
            if k not in best or (best[k].get("context_name") is None and r.get("context_name") == ""):
                best[k] = r
        return list(best.values())

    def ospf_ports(self) -> list[dict[str, Any]]:
        """OSPF interfaces, deduped. port_id is the local port; ospfIfMetricValue is the live v2 cost."""
        if self._ospf_ports is None:
            self._ospf_ports = self._current(self._rows(self.get("/ospf_ports"), "ospf_ports"), "ospfIfIpAddress")
        return self._ospf_ports

    def ospf_adjacencies(self) -> list[dict[str, Any]]:
        """OSPF neighbour rows of every state, deduped. Unlike ospf_ports, port_id here is the
        NEIGHBOUR's port (LibreNMS resolves it from ospfNbrIpAddr), so it is the far end."""
        if self._ospf_adjs is None:
            self._ospf_adjs = self._current(self._rows(self.get("/ospf"), "ospf_neighbours"), "ospfNbrIpAddr")
        return self._ospf_adjs

    def device_for_ip(self, ip: str) -> dict[str, Any] | None:
        """Resolve a loopback (or any interface IP) to its device via the IP table."""
        if self._ip_ports is None:
            # /32 last so a loopback wins over the same address seen elsewhere
            rows = sorted(self.ip_table(), key=lambda r: r.get("ipv4_prefixlen") == 32)
            self._ip_ports = {r["ipv4_address"]: int(r["port_id"]) for r in rows
                              if r.get("ipv4_address") and r.get("port_id")}
        port_id = self._ip_ports.get(ip)
        if port_id is None:
            return next((d for d in self.devices() if d.get("hostname") == ip), None)
        ports = self._rows(self.get(f"/ports/{port_id}"), "port")
        if not ports:
            return None
        dev_id = ports[0].get("device_id")
        return next((d for d in self.devices() if d.get("device_id") == dev_id), None)

    def ospf_neighbors(self, device_id: Any) -> dict[str, str] | None:
        """Interface IP and router-id → router-id for the device's `full` OSPF neighbours; None
        if it has no rows.

        Stale rows (NULL context, left from older discovery) are kept: they can only make a
        hop look adjacent, never flag a working one.
        """
        if self._ospf_nbrs is None:
            self._ospf_nbrs = {}
            for r in self._rows(self.get("/ospf"), "ospf_neighbours"):
                got = self._ospf_nbrs.setdefault(r.get("device_id"), {})
                rid = r.get("ospfNbrRtrId")
                if r.get("ospfNbrState") == "full" and rid:
                    got[rid] = rid
                    if r.get("ospfNbrIpAddr"):
                        got[r["ospfNbrIpAddr"]] = rid
        return self._ospf_nbrs.get(device_id)

    def ospf_neighbor_devices(self, device_id: Any) -> set[Any]:
        """Device ids of the device's full OSPF neighbours, resolved by router-id."""
        if device_id not in self._nbr_devs:
            self._nbr_devs[device_id] = {d.get("device_id") for rid in set((self.ospf_neighbors(device_id) or {}).values())
                                         if (d := self.device_for_ip(rid))}
        return self._nbr_devs[device_id]

    def config(self, hostname: str) -> list[str] | None:
        if hostname not in self._configs:
            payload = self.get(f"/oxidized/config/{hostname}")
            cfg = payload.get("config") if isinstance(payload, dict) else None
            if isinstance(cfg, str):
                cfg = cfg.splitlines()
            self._configs[hostname] = ([ln.rstrip("\r\n") for ln in cfg if ln.strip()]
                                       if isinstance(cfg, list) and cfg else None)
        return self._configs[hostname]

    def prefetch_configs(self, hosts: list[str]) -> None:
        """Fetch many Oxidized configs on 8 threads. Workers touch only the config cache, so warm
        every other cache on the main thread first. A failed fetch raises here (exit 2): a sweep
        missing an unknown share of the fleet isn't a result."""
        todo = [h for h in dict.fromkeys(hosts) if h not in self._configs]
        with ThreadPoolExecutor(max_workers=8) as pool:
            for fut in [pool.submit(self.config, h) for h in todo]:
                fut.result()


# --------------------------------------------------------------------------- config parsing

def _blocks(lines: list[str]) -> list[list[str]]:
    """Split a config into top-level stanzas (first line unindented)."""
    out: list[list[str]] = []
    for ln in lines:
        if not ln[:1].isspace():
            if ln.strip() in ("!", "exit", "end") or ln.startswith("!"):
                continue
            out.append([ln])
        elif out:
            out[-1].append(ln)
    return out


def loopback0(lines: list[str]) -> str | None:
    for b in _blocks(lines):
        if b[0].strip() == "interface Loopback0":
            for ln in b[1:]:
                m = re.match(rf"\s+ipv?4? address ({IPV4}) 255\.255\.255\.255", ln)
                if m:
                    return m.group(1)
    return None


def parse_pws(lines: list[str]) -> list[dict[str, Any]]:
    """Return [{peer, vc, where, pw_class}] for every LDP pseudowire, XE and XR grammar."""
    pws: list[dict[str, Any]] = []

    def add(peer: str, vc: int | None, where: str, rest: str = "") -> None:
        m = re.search(r"pw-class (\S+)", rest)
        pws.append({"peer": peer, "vc": vc, "where": where, "pw_class": m.group(1) if m else None})

    for b in _blocks(lines):
        head = b[0].strip()
        if head.startswith("interface "):                       # XE xconnect on interface / EFP
            iface, sub = head.split(None, 1)[1], ""
            for ln in b[1:]:
                s = ln.strip()
                m = re.match(r"service instance (\S+)", s)
                if m:
                    sub = f" si {m.group(1)}"
                m = re.match(rf"xconnect ({IPV4}) (\d+)(.*)", s)
                if m:
                    add(m.group(1), int(m.group(2)), iface + sub, m.group(3))
        elif head.startswith("l2 vfi "):                         # XE: l2 vfi NAME manual
            vpn_id = None
            name = head.split()[2]
            for ln in b[1:]:
                s = ln.strip()
                m = re.match(r"vpn id (\d+)", s)
                if m:
                    vpn_id = int(m.group(1))
                m = re.match(rf"neighbor ({IPV4})(?: (\d+))?(.*)", s)
                if m:
                    vc = int(m.group(2)) if m.group(2) else vpn_id
                    add(m.group(1), vc, f"vfi {name}", m.group(3))
        elif head.startswith("l2vpn xconnect context "):         # XE: member IP VC encapsulation mpls
            name = head.split()[3]
            for ln in b[1:]:
                m = re.match(rf"\s+member ({IPV4}) (\d+)(.*)", ln)
                if m:
                    add(m.group(1), int(m.group(2)), f"xc-context {name}", m.group(3))
        elif head == "l2vpn":                                    # XR: indentation-scoped
            ctx: dict[int, str] = {}
            for ln in b[1:]:
                depth = len(ln) - len(ln.lstrip())
                s = ln.strip()
                m = re.match(r"(xconnect group|p2p|bridge group|bridge-domain|vfi) (\S+)", s)
                if m:
                    ctx = {d: v for d, v in ctx.items() if d < depth}
                    ctx[depth] = f"{m.group(1).split()[0]} {m.group(2)}"
                    continue
                m = re.match(rf"neighbor (?:ipv4 )?({IPV4}) pw-id (\d+)", s)
                if m:
                    where = " / ".join(v for d, v in sorted(ctx.items()) if d < depth)
                    nb = len(pws)
                    add(m.group(1), int(m.group(2)), where)
                    # XR puts pw-class one level below the neighbor
                    pws[nb]["_depth"] = depth
                    continue
                m = re.match(r"pw-class (\S+)", s)
                if m and pws and pws[-1].get("_depth", 99) < depth:
                    pws[-1]["pw_class"] = m.group(1)
    for p in pws:
        p.pop("_depth", None)
    return pws


def parse_pw_classes(lines: list[str]) -> dict[str, str]:
    """pw-class name -> preferred-path tunnel (XE pseudowire-class and XR l2vpn pw-class)."""
    out: dict[str, str] = {}
    for b in _blocks(lines):
        head = b[0].strip()
        blocks = [b] if head.startswith("pseudowire-class ") else []
        if head == "l2vpn":                                      # XR: split nested pw-class stanzas
            cur: list[str] | None = None
            for ln in b[1:]:
                if re.match(r" pw-class \S+", ln):
                    cur = [ln.strip()]
                    blocks.append(cur)
                elif cur is not None and ln.startswith("  "):
                    cur.append(ln)
                else:
                    cur = None
        for blk in blocks:
            name = blk[0].strip().split()[1]
            for ln in blk[1:]:
                m = re.search(r"preferred-path interface (tunnel-te ?\d+|Tunnel\d+)", ln)
                if m:
                    out[name] = re.sub(r"tunnel-te ?", "tunnel-te", m.group(1))
    return out


def parse_tunnels(lines: list[str]) -> list[dict[str, Any]]:
    """Return headend tunnels with path-options resolved to explicit-path hop lists."""
    paths: dict[str, list[str]] = {}
    strict: dict[str, list[bool]] = {}    # parallel to paths; no keyword means strict on XE and XR
    tunnels: list[dict[str, Any]] = []
    for b in _blocks(lines):
        head = b[0].strip()
        m = re.match(r"(?:ip )?explicit-path (name|identifier) (\S+)", head)
        if m:
            key = ("id:" if m.group(1) == "identifier" else "") + m.group(2)
            found = [h for ln in b[1:]
                     if (h := re.search(rf"next-address (?:(strict|loose) )?(?:ipv4 unicast )?({IPV4})", ln))]
            paths[key] = [h.group(2) for h in found]
            strict[key] = [h.group(1) != "loose" for h in found]
            continue
        m = re.match(r"interface (tunnel-te(\d+)|Tunnel(\d+))$", head)
        if not m:
            continue
        t: dict[str, Any] = {"name": m.group(1), "index": int(m.group(2) or m.group(3)),
                             "dest": None, "options": [], "te": m.group(2) is not None}
        for ln in b[1:]:
            s = ln.strip()
            d = re.match(rf"(?:tunnel )?destination ({IPV4})", s)
            if d:
                t["dest"] = d.group(1)
            if s == "tunnel mode mpls traffic-eng":
                t["te"] = True
            p = re.match(r"(?:tunnel mpls traffic-eng )?path-option (\d+) (.*)", s)
            if p:
                e = re.match(r"explicit (name|identifier) (\S+)", p.group(2))
                o = {"pref": int(p.group(1)), "explicit": None}
                if e:
                    o["explicit"] = ("id:" if e.group(1) == "identifier" else "") + e.group(2)
                elif not p.group(2).startswith("dynamic"):
                    o["unparsed"] = p.group(2)
                t["options"].append(o)
        if t["dest"] and t["te"]:    # GRE and other tunnel modes aren't TE headends
            tunnels.append(t)
    for t in tunnels:
        for o in t["options"]:
            o["hops"] = paths.get(o["explicit"]) if o["explicit"] else None
            o["strict"] = strict.get(o["explicit"]) if o["explicit"] else None
    return tunnels


# --------------------------------------------------------------------------- SNMP (read-only walks)

def snmp_prereqs() -> tuple[str, str]:
    """(community, snmpbulkwalk path), or VerifyError naming what --live is missing."""
    community = os.environ.get("CISCO_SNMP_COMMUNITY")
    if not community:
        raise VerifyError("--live needs CISCO_SNMP_COMMUNITY (see env.example)")
    exe = shutil.which("snmpbulkwalk")
    if not exe:
        raise VerifyError("--live needs net-snmp's snmpbulkwalk on PATH "
                          "(macOS ships it; Linux: net-snmp/snmp package; Windows: install Net-SNMP)")
    return community, exe


def snmp_walk(host: str, oid: str, timeout: int) -> dict[str, str]:
    """Return {index-suffix: value} for one column. Values as printed by -Oqx (hex for strings)."""
    community, exe = snmp_prereqs()
    proc = subprocess.run([exe, "-v2c", "-c", community, "-t", str(timeout), "-r", "1",
                           "-On", "-Oq", "-Ox", "-Oe", host, oid],
                          capture_output=True, text=True, errors="replace", env={**os.environ, "LC_ALL": "C"})
    if proc.returncode != 0:    # timeout, unknown host, etc.; an absent MIB still exits 0
        raise SnmpNoResponse(host)
    out: dict[str, str] = {}
    prefix = "." + oid + "."
    for ln in proc.stdout.splitlines():
        key, _, val = ln.partition(" ")
        if key.startswith(prefix):
            out[key[len(prefix):]] = val.strip().strip('"').strip()
    return out


def hex_ip(val: str) -> str | None:
    parts = val.split()
    if len(parts) == 4:
        try:
            return ".".join(str(int(p, 16)) for p in parts)
        except ValueError:
            return None
    return None


def int_ip(n: str) -> str:
    return str(ipaddress.IPv4Address(int(n)))


def live_pws(host: str, timeout: int) -> dict[tuple[str, int], str] | str | None:
    """(peer, vc) -> oper status; None when the MIB returns nothing; "no-response" on timeout."""
    try:
        cols = {k: snmp_walk(host, f"{PW_ENTRY}.{c}", timeout) for k, c in PW_COLS.items()}
    except SnmpNoResponse:
        return "no-response"
    if not cols["vc"]:
        return None
    out: dict[tuple[str, int], str] = {}
    for idx, vc in cols["vc"].items():
        peer = hex_ip(cols["peer"].get(idx, ""))
        oper = cols["oper"].get(idx, "")
        if peer and vc.isdigit():
            out[(peer, int(vc))] = PW_OPER.get(int(oper), oper) if oper.isdigit() else "?"
    return out


def live_tunnels(host: str, lo0: str, timeout: int) -> dict[int, dict[str, Any]] | None:
    """tunnel index -> {oper, path_in_use, route, route_kind} for live (instance != 0) LSPs we head.

    XR fills PathInUse and the actual-route (ARHop) table on the live LSP row. XE leaves
    both 0 there: PathInUse is on the instance-0 config row and only computed hops exist.
    """
    cols = {k: snmp_walk(host, f"{TE_TUNNEL}.{c}", timeout) for k, c in TE_COLS.items()}
    if not cols["oper"]:
        return None
    config_path = {idx.split(".")[0]: int(v) for idx, v in cols["path_in_use"].items()
                   if idx.split(".")[1:2] == ["0"] and v.isdigit()}

    def hop_list(oid: str, list_index: str) -> list[str]:
        if not list_index.isdigit() or list_index == "0":
            return []
        hops = snmp_walk(host, f"{oid}.{list_index}", timeout)
        return [ip for _, v in sorted(hops.items(), key=lambda kv: int(kv[0])) if (ip := hex_ip(v))]

    out: dict[int, dict[str, Any]] = {}
    for idx, oper in cols["oper"].items():
        parts = idx.split(".")
        if len(parts) != 4 or parts[1] == "0" or int_ip(parts[2]) != lo0:
            continue                                          # config row, or transit/tail LSP
        route, kind = hop_list(TE_ARHOP_IP, cols["arhop_index"].get(idx, "0")), "recorded"
        if not route:
            route, kind = hop_list(TE_CHOP_IP, cols["chop_index"].get(idx, "0")), "computed"
        path = int(cols["path_in_use"].get(idx, "0") or 0) or config_path.get(parts[0], 0)
        lsp = {"oper": TE_OPER.get(int(oper), oper) if oper.isdigit() else "?",
               "path_in_use": path, "route": route, "route_kind": kind if route else None, "lsps": 1}
        prev = out.get(int(parts[0]))
        if prev:
            lsp["lsps"] = prev["lsps"] + 1
            if prev["oper"] == "up" and lsp["oper"] != "up":
                lsp = {**prev, "lsps": lsp["lsps"]}
        out[int(parts[0])] = lsp
    return out


def device_path(nms: LibreNMS, ips: list[str]) -> list[str]:
    """Collapse hop IPs to the sequence of routers they belong to.

    An ERO lists each next hop's ingress address while the recorded route may log the
    egress side or the router ID, so raw IPs rarely compare equal; devices do.
    """
    seq: list[str] = []
    for ip in ips:
        d = nms.device_for_ip(ip)
        name = str(d.get("sysName") or d.get("hostname")).split(".")[0] if d else ip
        if not seq or seq[-1] != name:
            seq.append(name)
    return seq


def hop_check(nms: LibreNMS, head: dict[str, Any], hops: list[str], strict: list[bool]) -> tuple[str, str | None]:
    """Walk an explicit path from the headend: ("ok", None), ("bad", hop) or ("unchecked", hop).

    CSPF rejects a path-option whose strict hop isn't a neighbour of the previous router, and
    the tunnel falls through to its next option with no alarm. A strict hop passes if it is an
    interface IP or router-id of one of the previous router's full OSPF neighbours, or its
    router and the previous one list each other as neighbours (either side, so one-sided
    LibreNMS data never flags a hop). Loose hops aren't checked but still move the walk on.
    """
    prev = head.get("device_id")
    for hop, is_strict in zip(hops, strict):
        nbrs = nms.ospf_neighbors(prev) if prev is not None else None
        # Some link IPs are missing from LibreNMS's IP table; the neighbour row still names the router-id
        dev = nms.device_for_ip(hop) or (nms.device_for_ip(nbrs[hop]) if nbrs and hop in nbrs else None)
        here = dev.get("device_id") if dev else None
        if is_strict and (here is None or here != prev):
            if nbrs is None:
                return "unchecked", hop
            if hop not in nbrs and (here is None or (here not in nms.ospf_neighbor_devices(prev)
                                                      and prev not in nms.ospf_neighbor_devices(here))):
                return "bad", hop
        prev = here    # None when the hop isn't in LibreNMS: the next strict hop is then unchecked
    return "ok", None


def ordered_subset(want: list[str], have: list[str]) -> bool:
    it = iter(have)
    return all(h in it for h in want)


# --------------------------------------------------------------------------- commands

def _live_value(live: dict[tuple[str, int], str] | str | None, key: tuple[str, int]) -> str:
    if live is None:
        return "n/a"
    if isinstance(live, str):
        return live
    return live.get(key, "absent")


def cmd_xconnect(nms: LibreNMS, args: argparse.Namespace) -> list[dict[str, Any]]:
    dev = nms.find_device(args.device)
    host = dev["hostname"]
    cfg = nms.config(host)
    if cfg is None:
        raise VerifyError(f"no Oxidized config for {host} ({dev.get('sysName')})")
    lo0 = loopback0(cfg)
    if not lo0:
        raise VerifyError(f"no Loopback0 /32 in {host} config")
    pws = [p for p in parse_pws(cfg) if not args.peer or p["peer"] == args.peer]
    classes = parse_pw_classes(cfg)
    local_live = live_pws(host, args.snmp_timeout) if args.live else None

    rows: list[dict[str, Any]] = []
    far_cache: dict[str, tuple[dict[str, Any] | None, list[dict[str, Any]] | None]] = {}
    for p in pws + ([{"peer": args.peer, "seed": True}] if args.peer else []):
        if p["peer"] not in far_cache:
            far = nms.device_for_ip(p["peer"])
            far_cfg = nms.config(far["hostname"]) if far else None
            far_cache[p["peer"]] = (far, parse_pws(far_cfg) if far_cfg else None)
        if p.get("seed"):
            continue
        far, far_pws = far_cache[p["peer"]]
        if far is None:
            status = "UNRESOLVED"
        elif far_pws is None:
            status = "NO-FAR-CONFIG"
        elif any(f["peer"] == lo0 and f["vc"] == p["vc"] for f in far_pws):
            status = "PASS"
        else:
            status = "MISSING-FAR"
        row = {"vc": p["vc"], "peer": p["peer"], "far_end": (far or {}).get("sysName"),
               "local": p["where"], "status": status,
               "preferred_path": classes.get(p["pw_class"] or "")}
        if args.live:
            row["live_local"] = _live_value(local_live, (p["peer"], p["vc"]))
        rows.append(row)

    if args.live:
        for peer, (far, _) in far_cache.items():
            far_live = live_pws(far["hostname"], args.snmp_timeout) if far else None
            for r in rows:
                if r["peer"] == peer:
                    r["live_far"] = _live_value(far_live, (lo0, r["vc"]))

    # Far-end pseudowires that point at us with no local counterpart
    mine = {(p["peer"], p["vc"]) for p in pws}
    for peer, (far, far_pws) in far_cache.items():
        for f in far_pws or []:
            if f["peer"] == lo0 and (peer, f["vc"]) not in mine:
                rows.append({"vc": f["vc"], "peer": peer, "far_end": (far or {}).get("sysName"),
                             "local": "-", "status": "ORPHAN-FAR", "preferred_path": None})
    if args.peer and not any(r["peer"] == args.peer for r in rows):
        far, far_pws = far_cache[args.peer]
        if far is None or far_pws is None:     # couldn't inspect the peer, so orphans are unknown
            rows.append({"vc": "-", "peer": args.peer, "far_end": (far or {}).get("sysName"), "local": "-",
                         "status": "UNRESOLVED" if far is None else "NO-FAR-CONFIG", "preferred_path": None})
    print(f"# {dev.get('sysName')} ({host}), Lo0 {lo0}: {len(pws)} pseudowire(s); "
          f"config from Oxidized backup (backup age not exposed by LibreNMS)", file=sys.stderr)
    return rows


def cmd_te(nms: LibreNMS, args: argparse.Namespace) -> list[dict[str, Any]]:
    if args.all:
        return _te_all(nms, args)
    if args.tail:
        return _te_tail(nms, args)
    return _te_headend(nms, nms.find_device(args.device), args, args.dest)


def _te_headends(nms: LibreNMS) -> list[dict[str, Any]]:
    """Every device whose Oxidized config mentions a TE tunnel, one entry per router."""
    # Oxidized can hold one router under both its mgmt IP and its Lo0; collapse to one device
    heads: dict[Any, dict[str, Any]] = {}
    for q in ("tunnel-te", "interface Tunnel"):
        payload = nms.get(f"/oxidized/config/search/{q}")
        for n in (payload or {}).get("nodes") or []:
            node = n.get("node")
            if not node:
                continue
            d = (next((x for x in nms.devices() if x.get("hostname") == node), None)
                 or nms.device_for_ip(node) or {"hostname": node, "sysName": node})
            heads.setdefault(d.get("device_id") or node, d)
    if not heads:    # the fleet has about a dozen TE headends; none means the search failed
        raise VerifyError("the Oxidized config search found no TE headends (empty or 404): "
                          "could not read the headend list, not 'no tunnels'")
    return list(heads.values())


def _te_all(nms: LibreNMS, args: argparse.Namespace) -> list[dict[str, Any]]:
    """Every TE tunnel on every headend in Oxidized."""
    if args.live:
        snmp_prereqs()    # fail once up front, not once per headend
    heads = _te_headends(nms)
    rows: list[dict[str, Any]] = []
    for d in heads:
        name = str(d.get("sysName")).split(".")[0]
        if nms.config(d["hostname"]) is None:
            rows.append({"headend": name, "tunnel": None, "status": "NO-CONFIG"})
            continue
        rows += [{"headend": name, **r} for r in _te_headend(nms, d, args, None)]
    if not rows:
        raise VerifyError(f"no TE tunnel parsed from any of {len(heads)} headend config(s): could not read")
    counts: dict[str, int] = {}
    for r in rows:
        k = r["status"].split()[0]
        counts[k] = counts.get(k, 0) + 1
    print(f"# {sum(1 for r in rows if r.get('tunnel'))} TE tunnel(s) on {len(heads)} headend(s): "
          + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())), file=sys.stderr)
    return rows


def _te_tail(nms: LibreNMS, args: argparse.Namespace) -> list[dict[str, Any]]:
    """Tunnels from any headend that end at this device's Lo0. Towers are usually tail ends."""
    dev = nms.find_device(args.device)
    cfg = nms.config(dev["hostname"])
    target = loopback0(cfg) if cfg else None
    if not target:
        raise VerifyError(f"no Loopback0 /32 in the Oxidized config for {dev['hostname']}")
    heads = _te_headends(nms)
    rows: list[dict[str, Any]] = []
    for d in heads:
        name = str(d.get("sysName")).split(".")[0]
        hcfg = nms.config(d["hostname"])
        if hcfg is None:    # unknown, not "no tunnel here": say so, as te --all does
            rows.append({"headend": name, "tunnel": None, "status": "NO-CONFIG"})
        elif any(t["dest"] == target for t in parse_tunnels(hcfg)):
            rows += [{"headend": name, **r} for r in _te_headend(nms, d, args, target)]
    print(f"# {dev.get('sysName')} Lo0 {target}: {sum(1 for r in rows if r.get('tunnel'))} TE tunnel(s) "
          f"ending here, from {len(heads)} headend candidate(s) in Oxidized", file=sys.stderr)
    return rows


def _te_headend(nms: LibreNMS, dev: dict[str, Any], args: argparse.Namespace, dest: str | None) -> list[dict[str, Any]]:
    host = dev["hostname"]
    cfg = nms.config(host)
    if cfg is None:
        raise VerifyError(f"no Oxidized config for {host} ({dev.get('sysName')})")
    lo0 = loopback0(cfg)
    tunnels = [t for t in parse_tunnels(cfg) if not dest or t["dest"] == dest]
    live: dict[int, dict[str, Any]] | str | None = None
    if args.live and lo0:
        try:
            live = live_tunnels(host, lo0, args.snmp_timeout)
        except SnmpNoResponse:
            live = "no-response"

    rows: list[dict[str, Any]] = []
    for t in tunnels:
        far = nms.device_for_ip(t["dest"])
        opts = " > ".join(f"{o['pref']}:{o['explicit'] or 'dynamic'}" for o in sorted(t["options"], key=lambda o: o["pref"]))
        row: dict[str, Any] = {"tunnel": t["name"], "dest": t["dest"], "dest_device": (far or {}).get("sysName"),
                               "path_options": opts or "-"}
        missing = [o["explicit"] for o in t["options"] if o["explicit"] and o["hops"] is None]
        unparsed = [str(o["pref"]) for o in t["options"] if "unparsed" in o]
        checks = {"bad": [], "unchecked": []}
        for o in sorted(t["options"], key=lambda o: o["pref"]):
            if o["hops"]:
                verdict, hop = hop_check(nms, dev, o["hops"], o["strict"])
                if hop:
                    checks[verdict].append(f"{o['pref']}:{hop}")
        row["status"] = (f"UNDEFINED-PATH {','.join(missing)}" if missing else
                         f"NONADJACENT-HOP {','.join(checks['bad'])}" if checks["bad"] else
                         f"UNCHECKED-HOP {','.join(checks['unchecked'])}" if checks["unchecked"] else
                         f"UNPARSED-OPTION {','.join(unparsed)}" if unparsed else "OK")
        if args.live:
            lt = live.get(t["index"]) if isinstance(live, dict) else None
            if isinstance(live, str):
                row["live"] = "no SNMP response"
            elif not lo0:
                row["live"] = "no Lo0 in config"
            elif live is None:
                row["live"] = "n/a (no MIB data)"
            elif lt is None:
                row["live"] = "no LSP"
            else:
                match = False
                active = next((o for o in t["options"] if o["pref"] == lt["path_in_use"]), None)
                prefs = sorted(o["pref"] for o in t["options"])
                route = device_path(nms, lt["route"])
                if active is None:
                    where = "path-option not reported"
                elif active["explicit"] is None:
                    where = f"{active['pref']}:{'dynamic' if 'unparsed' not in active else 'unparsed'}"
                elif active["hops"] is None:
                    where = f"{active['pref']}:{active['explicit']} (path undefined)"
                elif not active["hops"]:
                    where = f"{active['pref']}:{active['explicit']} (no next-address hops)"
                elif not route:
                    where = f"{active['pref']}:{active['explicit']} (no hop data)"
                else:
                    match = ordered_subset(device_path(nms, active["hops"]), route)
                    where = f"{active['pref']}:{active['explicit']} hops {'match' if match else 'DIFFER'}"
                if active is not None and prefs and lt["path_in_use"] != prefs[0]:
                    where += " (NOT primary)"
                if lt["lsps"] > 1:
                    where += f" ({lt['lsps']} LSPs)"
                row["live"] = f"{lt['oper']}, {where}"
                row["live_ok"] = (lt["oper"] == "up" and active is not None and lt["path_in_use"] == prefs[0]
                                  and ("unparsed" not in active if active["explicit"] is None else match))
                row["route"] = f"{lt['route_kind']}: {' > '.join(route)}" if route else None
        rows.append(row)
    scope = f" to {dest}" if dest else ""
    print(f"# {dev.get('sysName')} ({host}), Lo0 {lo0}: {len(tunnels)} TE headend tunnel(s){scope}",
          file=sys.stderr)
    return rows


def _row_ok(r: dict[str, Any], live: bool) -> bool:
    """Config check passed and, under --live, the live state is known and healthy."""
    if r["status"] not in ("PASS", "OK"):
        return False
    if not live:
        return True
    if "live_local" in r:
        return r["live_local"] == "up" and r.get("live_far") == "up"
    return bool(r.get("live_ok"))


def print_table(rows: list[dict[str, Any]]) -> None:
    if not rows:
        print("(no rows)")
        return
    cols = list(dict.fromkeys(k for r in rows for k in r if k != "live_ok"))  # "live" already shows it
    cells = [[("" if r.get(c) is None else str(r.get(c))) for c in cols] for r in rows]
    widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(cols)]
    print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
    for row in cells:
        print("  ".join(v.ljust(w) for v, w in zip(row, widths)))


# --------------------------------------------------------------------------- OSPF (pure helpers)

CISCO_OS = ("ios", "iosxe", "iosxr")
CARRIER_WORDS = ("lumen", "level3", "tds")
# Never a bare "wave"; "airfiber" is here so the radio rule catches it before the "fiber" rule
RADIO_WORDS = ("siklu", "saf", "af24", "af60", "af11", "airfiber", "cnwave", "ltu", "ghz", "epmp")


def is_radio_os(os_name: str | None) -> bool:
    return bool(re.match(r"(siklu|saf|airos|ceraos|epmp)", os_name or ""))


def pair_near(near_ospf_ips: list[str], far_ip: str, masks: dict[str, int],
              reciprocal_ips: list[str]) -> tuple[str | None, str]:
    """Pick the near interface IP of an adjacency: (ip, "OK"), or (None, "UNPAIRED"/"AMBIGUOUS-PAIR").

    LibreNMS's neighbour row names only the far end, so the near side is inferred from (a) the
    near OSPF IP whose true mask contains far_ip and (b) the far router's own neighbour row
    pointing back at a near OSPF IP. Neighbouring /31s are never guessed from proximity: with no
    mask, a numerically close IP can belong to a different link.
    """
    far = ipaddress.IPv4Address(far_ip)

    def covers(ip: str) -> bool:
        n = masks.get(ip)
        return n is not None and n < 32 and far in ipaddress.IPv4Network(f"{ip}/{n}", strict=False)

    mine = set(near_ospf_ips)
    by_mask = [ip for ip in dict.fromkeys(near_ospf_ips) if covers(ip)]
    recip = [ip for ip in dict.fromkeys(reciprocal_ips) if ip in mine]
    if len(recip) > 1:
        recip = [ip for ip in recip if covers(ip)] or recip    # parallel links: the mask picks one
    a = by_mask[0] if len(by_mask) == 1 else None
    b = recip[0] if len(recip) == 1 else None
    if a and b:
        return (a, "OK") if a == b else (None, "AMBIGUOUS-PAIR")
    if a or b:
        return a or b, "OK"
    return None, "AMBIGUOUS-PAIR" if by_mask or recip else "UNPAIRED"


def parse_ospf_ifaces(lines: list[str]) -> dict[str, dict[str, Any]]:
    """Interface IPv4 → {"v3_on", "v3", "ref_mbps", "loopback"}: whether OSPFv3 runs there, its
    configured cost, the v3 reference bandwidth that derives a cost when none is set, and whether
    the port carries a `loopback` command (XR `loopback external|internal`, XE `loopback mac|line`,
    or a bare `loopback`). A loop on a physical port also marks the IPs it carries elsewhere: its
    `.N` sub-interfaces, its Bundle-Ether/Port-channel, and the BDI of each bridge-domain its
    service instances join. XR BVIs (l2vpn bridge-domains) aren't followed.

    SNMP carries no OSPFv3 data, so the config is the only source. XE/IOS sets v3 per interface
    (`ipv6 ospf <pid> area`, `ipv6 ospf cost`); XR sets it under `router ospfv3` at process,
    area and interface level, the most specific winning. v3 is None when no level sets a cost.
    """
    out: dict[str, dict[str, Any]] = {}
    if_ips: dict[str, list[str]] = {}
    xr: list[tuple[str, int | None, int | None, int | None]] = []    # (ifname, if, area, process cost)
    looped_ports: set[str] = set()
    bundle_of: dict[str, str] = {}    # member port -> bundle/port-channel number
    bds_of: dict[str, set[str]] = {}    # port -> bridge-domains its service instances join
    ref = 100    # Mb/s, the IOS/XR default; one IW router overrides it (2026-10-31)
    for b in _blocks(lines):
        if re.match(r"(router ospfv3|ipv6 router ospf) \S+$", b[0].strip()):
            for ln in b[1:]:
                if m := re.match(r"\s+auto-cost reference-bandwidth (\d+)", ln):
                    ref = int(m.group(1))
    for b in _blocks(lines):
        head = b[0].strip()
        if head.startswith("interface "):
            name = head.split()[1]
            ips: list[str] = []
            on, cost = False, None
            for ln in b[1:]:
                s = ln.strip()
                if re.match(r"loopback(\s|$)", s):
                    looped_ports.add(name)
                elif m := re.match(r"(?:bundle id|channel-group) (\d+)\b", s):
                    bundle_of[name] = m.group(1)
                elif m := re.match(r"bridge-domain (\d+)\b", s):
                    bds_of.setdefault(name, set()).add(m.group(1))
                elif m := re.match(rf"(?:ip|ipv4) address ({IPV4}) {IPV4}", s):
                    ips.append(m.group(1))
                elif re.match(r"ipv6 ospf \d+ area \S+", s):
                    on = True
                elif m := re.match(r"ipv6 ospf cost (\d+)", s):
                    cost = int(m.group(1))
            if_ips[name] = ips
            for ip in ips:
                out[ip] = {"v3_on": on, "v3": cost if on else None, "ref_mbps": ref, "loopback": False}
        elif re.match(r"router ospfv3 \S+$", head):
            proc: int | None = None
            areas: dict[str, int | None] = {}
            members: list[tuple[str, str, int | None]] = []
            area = iface = None
            area_depth = if_depth = 0
            for ln in b[1:]:
                depth = len(ln) - len(ln.lstrip())
                s = ln.strip()
                if iface is not None and depth <= if_depth:
                    iface = None
                if area is not None and depth <= area_depth:
                    area = None
                if m := re.match(r"area (\S+)$", s):
                    area, area_depth = m.group(1), depth
                    areas.setdefault(area, None)
                elif area is not None and (m := re.match(r"interface (\S+)$", s)):
                    iface, if_depth = m.group(1), depth
                    members.append((iface, area, None))
                elif m := re.match(r"cost (\d+)$", s):
                    if iface is not None:
                        members[-1] = (iface, area, int(m.group(1)))
                    elif area is not None:
                        areas[area] = int(m.group(1))
                    else:
                        proc = int(m.group(1))
            xr += [(n, c, areas.get(a), proc) for n, a, c in members]
    for name, if_cost, area_cost, proc_cost in xr:    # resolved last: interfaces may follow the process
        cost = next((c for c in (if_cost, area_cost, proc_cost) if c is not None), None)
        for ip in if_ips.get(name, []):
            out[ip].update(v3_on=True, v3=cost)

    def port_looped(name: str) -> bool:
        parent = name.split(".")[0]
        if parent in looped_ports:
            return True
        if m := re.fullmatch(r"(?:Bundle-Ether|Port-channel)(\d+)", parent, re.IGNORECASE):
            return any(bundle_of.get(p) == m.group(1) for p in looped_ports)
        if m := re.fullmatch(r"BDI(\d+)", parent, re.IGNORECASE):
            return any(m.group(1) in bds_of.get(p, ()) for p in looped_ports)
        return False

    # Entries are keyed by IP: an IP on two interfaces (a shut duplicate) keeps the last block's v3
    # fields, and its loopback flag is set if either port is looped.
    for name, ips in if_ips.items():
        for ip in ips:
            out[ip]["loopback"] = out[ip]["loopback"] or port_looped(name)
    return out


def v3_outcome(entry: dict[str, Any] | None, speed_bps: int | None = None) -> str | int:
    """"-" (unknown: no config, non-Cisco, IP not found), "NO-V3", the configured v3 cost, or,
    with no cost set, the cost OSPF derives: reference bandwidth / port speed, at least 1. On the
    default 100 Mb/s reference that is 1 for any port of 100 Mb/s or more. "default" only when
    the port speed is unknown, so the derived cost can't be worked out."""
    if entry is None:
        return "-"
    if not entry["v3_on"]:
        return "NO-V3"
    if entry["v3"] is not None:
        return entry["v3"]
    if not speed_bps:
        return "default"
    return max(1, entry.get("ref_mbps", 100) * 10 ** 6 // speed_bps)


def classify_link(aliases: list[str], speeds: list[int | None], is_radio_ip: Callable[[str], bool]) -> str:
    """"radio", "carrier", "fiber" or "unknown" from both ends' ifAlias and ifSpeed.

    A bracketed mgmt IP that resolves to a radio is the strongest evidence; carrier names come
    before radio words because carrier circuits can ride a vendor's microwave.
    """
    text = " ".join(a or "" for a in aliases).lower()
    if any(is_radio_ip(ip) for ip in re.findall(rf"\[\s*({IPV4})", text)):
        return "radio"
    if any(w in text for w in CARRIER_WORDS):
        return "carrier"
    if any(w in text for w in RADIO_WORDS):
        return "radio"
    if "fiber" in text or any((s or 0) >= 10 ** 10 for s in speeds):
        return "fiber"
    return "unknown"


def link_status(near_state: str | None, far_state: str | None, near_v2: int | None, far_v2: int | None,
                near_v3: str | int, far_v3: str | int, link_type: str, pair_status: str,
                looped: bool = False) -> str:
    """Comma-joined findings for one link, or "OK". v3 "-" and "default" (speed unknown) are never compared."""
    out: list[str] = []
    for st in dict.fromkeys(s for s in (near_state, far_state) if s and s != "full"):
        out.append(f"ADJ-{st}")
    if looped:
        out.append("PORT-LOOPBACK")
    if pair_status != "OK":
        out.append(pair_status)
    if any(isinstance(v3, int) and v2 is not None and v3 != v2
           for v2, v3 in ((near_v2, near_v3), (far_v2, far_v3))):
        out.append("V2-V3-MISMATCH")
    if "NO-V3" in (near_v3, far_v3):
        out.append("NO-V3")
    if near_v2 is not None and far_v2 is not None and near_v2 != far_v2:
        out.append("ASYMMETRIC")
    if link_type == "radio" and any(v is not None and v < 1000 for v in (near_v2, far_v2)):
        out.append("RADIO-LOW-COST")
    return ",".join(out) or "OK"


def shortest_paths(edges: list[tuple[Any, Any, int, str, str]], src: Any, dst: Any,
                   exclude_type: str | None = None) -> tuple[int, list[dict[str, Any]], bool] | None:
    """Dijkstra over directed (a, b, cost, type, out_if) edges: (total, hops, ecmp) or None.

    Each hop is {router, out_if, cost, type}; the destination is the last hop with out_if None.
    ecmp is True when more than one equal-cost shortest path reaches dst (parallel links count).
    """
    graph: dict[Any, list[tuple[Any, int, str, str]]] = {}
    for a, b, cost, typ, out_if in edges:
        if typ != exclude_type:
            graph.setdefault(a, []).append((b, cost, typ, out_if))
    dist: dict[Any, int] = {src: 0}
    count: dict[Any, int] = {src: 1}
    prev: dict[Any, tuple[Any, int, str, str]] = {}
    done: set[Any] = set()
    heap: list[tuple[int, int, Any]] = [(0, 0, src)]
    seq = 0    # tie-breaker so heapq never compares node ids of mixed types
    while heap:
        d, _, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        for v, cost, typ, out_if in graph.get(u, []):
            nd = d + cost
            if v not in dist or nd < dist[v]:
                dist[v], count[v], prev[v] = nd, count[u], (u, cost, typ, out_if)
                seq += 1
                heapq.heappush(heap, (nd, seq, v))
            elif nd == dist[v] and v not in done:
                count[v] += count[u]
    if dst not in dist:
        return None
    hops: list[dict[str, Any]] = [{"router": dst, "out_if": None, "cost": None, "type": None}]
    node = dst
    while node != src:
        u, cost, typ, out_if = prev[node]
        hops.insert(0, {"router": u, "out_if": out_if, "cost": cost, "type": typ})
        node = u
    return dist[dst], hops, count[dst] > 1


# --------------------------------------------------------------------------- OSPF (LibreNMS)

def _short(dev: dict[str, Any] | None) -> str | None:
    return str(dev.get("sysName") or dev.get("hostname")).split(".")[0] if dev else None


def _int(v: Any) -> int | None:
    """device_id/port_id arrive as int or str depending on the endpoint; compare them as ints."""
    try:
        return int(v) if v not in (None, "", "0", 0) else None
    except (TypeError, ValueError):
        return None


def _fleet_maps(nms: LibreNMS) -> tuple[dict[Any, dict[str, Any]], dict[str, Any]]:
    """(device_id → device, IP → device_id), built from cached tables in one pass: device_for_ip
    does a GET per call, too slow for ~1,200 adjacencies."""
    devs = {_int(d.get("device_id")): d for d in nms.devices()}
    port_dev = {pid: _int(p.get("device_id")) for pid, p in nms.ports().items()}
    ip_dev = {d.get(k): i for i, d in devs.items() for k in ("hostname", "ip") if d.get(k)}
    for r in sorted(nms.ip_table(), key=lambda r: r.get("ipv4_prefixlen") == 32):    # /32 wins
        dev = port_dev.get(_int(r.get("port_id")))
        if r.get("ipv4_address") and dev is not None:
            ip_dev[r["ipv4_address"]] = dev
    return devs, ip_dev


def adjacency_records(nms: LibreNMS) -> list[dict[str, Any]]:
    """One directed record per deduped /ospf row: the observer is near, the neighbour far.

    Touches every fleet cache on the main thread, so configs can be prefetched afterwards. An
    empty fleet table (or a 404 on it) is an error: a sweep over nothing would otherwise pass.
    """
    for path, table in (("/devices", nms.devices()), ("/ports", nms.ports()),
                        ("/resources/ip/addresses", nms.ip_table()), ("/ospf_ports", nms.ospf_ports()),
                        ("/ospf", nms.ospf_adjacencies())):
        if not table:
            raise VerifyError(f"LibreNMS returned no rows for {path} (empty or 404): could not read")
    _, ip_dev = _fleet_maps(nms)
    port_dev = {pid: _int(p.get("device_id")) for pid, p in nms.ports().items()}
    masks = nms.ip_masks()
    op_rows: dict[tuple[Any, str], dict[str, Any]] = {}
    near_ips: dict[Any, list[str]] = {}
    for r in nms.ospf_ports():
        dev, ip = _int(r.get("device_id")), r.get("ospfIfIpAddress")
        if ip:
            op_rows[(dev, ip)] = r
            near_ips.setdefault(dev, []).append(ip)
    adjs = nms.ospf_adjacencies()
    nbr_ips: dict[Any, list[str]] = {}
    for r in adjs:
        if r.get("ospfNbrIpAddr"):
            nbr_ips.setdefault(_int(r.get("device_id")), []).append(r["ospfNbrIpAddr"])

    def owned(row: dict[str, Any] | None, dev: Any) -> int | None:
        pid = _int((row or {}).get("port_id"))
        return pid if pid is not None and port_dev.get(pid) == dev else None

    recs: list[dict[str, Any]] = []
    for r in adjs:
        near, far_ip, rid = _int(r.get("device_id")), r.get("ospfNbrIpAddr"), r.get("ospfNbrRtrId")
        if not far_ip:
            continue
        far = port_dev.get(_int(r.get("port_id")))
        if far is None or far == near:
            far = ip_dev.get(rid)
        near_ip, pair = pair_near(near_ips.get(near, []), far_ip, masks, nbr_ips.get(far, []) if far else [])
        near_row = op_rows.get((near, near_ip)) if near_ip else None
        far_row = op_rows.get((far, far_ip))
        recs.append({
            "near_dev": near, "far_dev": far, "near_ip": near_ip, "far_ip": far_ip, "far_rid": rid,
            "state": r.get("ospfNbrState"), "pair": pair,
            "near_port": owned(near_row, near), "far_port": owned(far_row, far) or owned(r, far),
            "near_v2": _int((near_row or {}).get("ospfIfMetricValue")),
            "far_v2": _int((far_row or {}).get("ospfIfMetricValue")),
        })
    return recs


def _link_type(nms: LibreNMS, rec: dict[str, Any], devs: dict[Any, dict[str, Any]], ip_dev: dict[str, Any]) -> str:
    ports = nms.ports()
    ends = [ports.get(rec[k]) or {} for k in ("near_port", "far_port")]
    return classify_link([p.get("ifAlias") for p in ends], [p.get("ifSpeed") for p in ends],
                         lambda ip: is_radio_os((devs.get(ip_dev.get(ip)) or {}).get("os")))


def _iface_lookup(nms: LibreNMS, devs: dict[Any, dict[str, Any]]) -> Callable[[Any, str | None], dict[str, Any] | None]:
    """parse_ospf_ifaces entry for (device_id, ip), parsing each Cisco config once; None when unknown."""
    parsed: dict[Any, dict[str, dict[str, Any]] | None] = {}

    def entry(dev: Any, ip: str | None) -> dict[str, Any] | None:
        d = devs.get(dev)
        if not ip or not d or d.get("os") not in CISCO_OS:
            return None
        if dev not in parsed:
            cfg = nms.config(d["hostname"])
            parsed[dev] = parse_ospf_ifaces(cfg) if cfg else None
        return (parsed[dev] or {}).get(ip)
    return entry


def cmd_ospf(nms: LibreNMS, args: argparse.Namespace) -> list[dict[str, Any]]:
    recs = adjacency_records(nms)
    devs, ip_dev = _fleet_maps(nms)
    # A link is its IP pair, matched on device too: a few IP pairs are also claimed by a stale or
    # replaced router in LibreNMS, and pairing on IPs alone would show those records twice
    by_end = {(r["near_dev"], r["near_ip"], r["far_ip"]): r for r in recs if r["near_ip"]}

    def other(r: dict[str, Any]) -> dict[str, Any] | None:
        o = by_end.get((r["far_dev"], r["far_ip"], r["near_ip"])) if r["near_ip"] else None
        return o if o and o["far_dev"] == r["near_dev"] else None

    if args.all:
        shown, seen = [], set()
        for r in recs:
            if id(r) in seen:
                continue
            o = other(r)
            seen.update({id(r), id(o)} if o else {id(r)})
            shown.append((r, o))
    else:
        dev_id = _int(nms.find_device(args.device).get("device_id"))
        shown = [(r, other(r)) for r in recs if r["near_dev"] == dev_id]
    hosts = [devs[d]["hostname"] for r, _ in shown for d in (r["near_dev"], r["far_dev"])
             if d in devs and devs[d].get("os") in CISCO_OS]
    nms.prefetch_configs(hosts)
    iface = _iface_lookup(nms, devs)
    ports = nms.ports()

    def dash(v: Any) -> str:
        return "-" if v is None else str(v)

    rows: list[dict[str, Any]] = []
    for r, o in shown:
        typ = _link_type(nms, r, devs, ip_dev)
        speed = {k: _int((ports.get(r[k]) or {}).get("ifSpeed")) for k in ("near_port", "far_port")}
        ne, fe = iface(r["near_dev"], r["near_ip"]), iface(r["far_dev"], r["far_ip"])
        nv3, fv3 = v3_outcome(ne, speed["near_port"]), v3_outcome(fe, speed["far_port"])
        looped = any(e and e.get("loopback") for e in (ne, fe))
        far_state = o["state"] if o else None
        rows.append({
            "near": _short(devs.get(r["near_dev"])) or dash(r["near_dev"]),
            "near_if": dash((ports.get(r["near_port"]) or {}).get("ifName")),
            "far": _short(devs.get(r["far_dev"])) or dash(r["far_rid"]),
            "far_if": dash((ports.get(r["far_port"]) or {}).get("ifName")),
            "type": typ,
            "v2": f"{dash(r['near_v2'])}/{dash(r['far_v2'])}",
            "v3": f"{nv3}/{fv3}",
            "state": f"{dash(r['state'])}/{dash(far_state)}",
            "status": link_status(r["state"], far_state, r["near_v2"], r["far_v2"], nv3, fv3, typ, r["pair"], looped),
        })
    if args.all and not rows:
        raise VerifyError("no OSPF adjacency record built from LibreNMS's OSPF rows: could not read")
    rows.sort(key=lambda x: (x["near"], x["near_if"], x["far"]))
    counts: dict[str, int] = {}
    for x in rows:
        for s in x["status"].split(","):
            counts[s] = counts.get(s, 0) + 1
    print(f"# {len(rows)} OSPF link row(s): " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())),
          file=sys.stderr)
    print("# neighbours come from LibreNMS discovery (can be hours old); v3 from the last Oxidized backup",
          file=sys.stderr)
    return rows


def cmd_ospf_path(nms: LibreNMS, args: argparse.Namespace) -> list[dict[str, Any]]:
    src = _int(nms.find_device(args.src).get("device_id"))
    dst = _int(nms.find_device(args.dst).get("device_id"))
    recs = adjacency_records(nms)
    devs, ip_dev = _fleet_maps(nms)
    ports = nms.ports()
    # Directed records only: A→B costs A's outbound v2, which can differ from B→A
    edges = [(r["near_dev"], r["far_dev"], r["near_v2"], _link_type(nms, r, devs, ip_dev),
              (ports.get(r["near_port"]) or {}).get("ifName") or r["near_ip"])
             for r in recs if r["state"] == "full" and r["pair"] == "OK"
             and r["far_dev"] is not None and r["near_v2"] is not None]
    rows: list[dict[str, Any]] = []
    for scenario, exclude in (("configured", None), ("no-radio", "radio")):
        found = shortest_paths(edges, src, dst, exclude)
        if found is None:
            rows.append({"scenario": scenario, "hop": None, "router": None, "out_if": None, "cost": None,
                         "type": None, "total": None, "status": "NO-PATH"})
            continue
        total, hops, ecmp = found
        run = 0
        for i, h in enumerate(hops):
            run += h["cost"] or 0
            rows.append({"scenario": scenario, "hop": i, "router": _short(devs.get(h["router"])),
                         "out_if": h["out_if"], "cost": h["cost"], "type": h["type"], "total": run,
                         "status": "ECMP" if ecmp else "OK"})
    unpaired = sum(1 for r in recs if r["pair"] != "OK")
    print(f"# OSPF v2 costs only; TE tunnels can override this. Check `te`. "
          f"{unpaired} unpaired/ambiguous adjacency record(s) left out of the graph, "
          f"{sum(1 for r in recs if r['pair'] == 'OK' and r['state'] != 'full')} non-full", file=sys.stderr)
    return rows


def _ok_rows(rows: list[dict[str, Any]], args: argparse.Namespace) -> bool:
    return all(_row_ok(r, args.live) for r in rows)


def _ok_path(rows: list[dict[str, Any]], args: argparse.Namespace) -> bool:
    """ospf-path succeeds when the configured path exists; ECMP or no radio-free path don't fail it."""
    return any(r.get("scenario") == "configured" and r.get("status") != "NO-PATH" for r in rows)


def main() -> int:
    _load_infowest_env()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    dev_help = "LibreNMS hostname, mgmt IP or Lo0, or a unique sysName prefix"

    def add(name: str, fn: Any, ok: Any, live: bool) -> argparse.ArgumentParser:
        p = sub.add_parser(name)
        p.add_argument("--json", action="store_true")
        p.add_argument("--timeout", type=int, default=120, help="LibreNMS HTTP timeout (s)")
        p.add_argument("--snmp-timeout", type=int, default=5)
        if live:
            p.add_argument("--live", action="store_true", help="add SNMP oper state (needs CISCO_SNMP_COMMUNITY)")
        p.set_defaults(fn=fn, ok=ok, live=False, all=False, device=None)    # every command sees every attribute
        return p

    xc = add("xconnect", cmd_xconnect, _ok_rows, live=True)
    xc.add_argument("device", help=dev_help)
    xc.add_argument("--peer", help="only pseudowires to this peer loopback")

    te = add("te", cmd_te, _ok_rows, live=True)
    te.add_argument("device", nargs="?", help=dev_help)
    g = te.add_mutually_exclusive_group()
    g.add_argument("--dest", help="only tunnels to this destination loopback")
    g.add_argument("--tail", action="store_true",
                   help="tunnels from any headend that end at this device (scans Oxidized TE headends)")
    g.add_argument("--all", action="store_true", help="every TE headend in Oxidized")

    os_ = add("ospf", cmd_ospf, lambda rows, a: all(r.get("status") == "OK" for r in rows), live=False)
    os_.add_argument("device", nargs="?", help=dev_help)
    os_.add_argument("--all", action="store_true", help="every OSPF router in LibreNMS")

    path = add("ospf-path", cmd_ospf_path, _ok_path, live=False)
    path.add_argument("src", help=dev_help)
    path.add_argument("dst", help=dev_help)

    args = ap.parse_args()
    if args.cmd in ("te", "ospf") and bool(args.device) == bool(args.all):
        ap.error(f"{args.cmd}: give exactly one of a device or --all")
    try:
        rows = args.fn(LibreNMS(args.timeout), args)
    except VerifyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        print_table(rows)
    return 0 if args.ok(rows, args) else 1


if __name__ == "__main__":
    sys.exit(main())
