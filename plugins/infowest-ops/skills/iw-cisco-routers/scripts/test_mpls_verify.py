"""Offline tests for mpls_verify's OSPF and TE checks. Stdlib only; synthetic RFC 5737 data, no network.

Run from this directory: python3 -m unittest test_mpls_verify -v
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from typing import Any
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mpls_verify as mv  # noqa: E402

SCRIPT = os.path.join(HERE, "mpls_verify.py")


def _clean_env(**extra: str) -> dict[str, str]:
    """A child env with no LibreNMS credentials: the shared env file is swapped for os.devnull.
    No bytecode either, so a test run leaves no __pycache__ beside the script."""
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
    return {**env, "INFOWEST_ENV": os.devnull, "PYTHONDONTWRITEBYTECODE": "1", **extra}


class FakeNMS(mv.LibreNMS):
    """The real accessors over canned payloads; any path not served here fails the test."""

    def __init__(self, payloads: dict[str, Any], configs: dict[str, str]) -> None:
        with mock.patch.dict(os.environ, {"LIBRENMS_IW_URL": "https://nms.example", "LIBRENMS_IW_TOKEN": "x"}):
            super().__init__(5)
        self.payloads, self.configs = payloads, configs

    def get(self, path: str) -> Any:
        if path.startswith("/ports?"):
            return self.payloads["ports"]
        if path.startswith("/ports/"):
            pid = int(path.rsplit("/", 1)[1])
            return {"port": [p for p in (self.payloads["ports"] or {}).get("ports", []) if p["port_id"] == pid]}
        if path in self.payloads:
            return self.payloads[path]
        if path.startswith("/oxidized/config/"):
            text = self.configs.get(path.rsplit("/", 1)[1])
            return {"config": text} if text else None
        raise AssertionError(f"unexpected GET {path}")


class Topo:
    """Builds a synthetic fleet: routers, OSPF links and the LibreNMS rows each one implies."""

    def __init__(self) -> None:
        self.devices: list[dict[str, Any]] = []
        self.ports: list[dict[str, Any]] = []
        self.ips: list[dict[str, Any]] = []
        self.ospf_ports: list[dict[str, Any]] = []
        self.ospf: list[dict[str, Any]] = []
        self.configs: dict[str, str] = {}

    def router(self, name: str, os_name: str = "iosxe") -> int:
        dev = len(self.devices) + 1
        rid = f"203.0.113.{dev}"
        self.devices.append({"device_id": dev, "hostname": f"{name}.example.net",
                             "sysName": f"{name}.example.net", "os": os_name, "ip": rid})
        self._port(dev, "Loopback0", rid, 32)
        return dev

    def rid(self, dev: int) -> str:
        return f"203.0.113.{dev}"

    def _port(self, dev: int, ifname: str, ip: str, plen: int | None, alias: str = "",
              speed: int = 10 ** 9) -> int:
        pid = len(self.ports) + 100
        self.ports.append({"port_id": pid, "device_id": dev, "ifName": ifname, "ifAlias": alias,
                           "ifSpeed": speed, "ifOperStatus": "up"})
        row = {"ipv4_address": ip, "port_id": str(pid)}
        if plen:
            row["ipv4_prefixlen"] = str(plen)
        self.ips.append(row)
        return pid

    def link(self, a: int, b: int, a_ip: str, b_ip: str, a_cost: int, b_cost: int, *,
             alias: str = "", speed: int = 10 ** 10, a_state: str = "full", b_state: str = "full",
             plen: int | None = 31, a_if: str = "Gi0/0/1", b_if: str = "Gi0/0/1") -> None:
        """a_state is what a sees of b, b_state what b sees of a. plen None = no mask in LibreNMS."""
        pa = self._port(a, a_if, a_ip, plen, alias, speed)
        pb = self._port(b, b_if, b_ip, plen, alias, speed)
        for dev, ip, cost, pid in ((a, a_ip, a_cost, pa), (b, b_ip, b_cost, pb)):
            self.ospf_ports.append({"device_id": dev, "ospfIfIpAddress": ip, "ospfIfMetricValue": cost,
                                    "port_id": pid, "ospfIfType": "pointToPoint", "context_name": ""})
        for dev, far, far_ip, far_port, state in ((a, b, b_ip, pb, a_state), (b, a, a_ip, pa, b_state)):
            self.ospf.append({"device_id": dev, "ospfNbrIpAddr": far_ip, "ospfNbrRtrId": self.rid(far),
                              "port_id": far_port, "ospfNbrState": state, "context_name": ""})

    def nms(self) -> FakeNMS:
        return FakeNMS({"/devices": {"devices": self.devices},
                        "/resources/ip/addresses": {"ip_addresses": self.ips},
                        "ports": {"ports": self.ports},
                        "/ospf_ports": {"ospf_ports": self.ospf_ports},
                        "/ospf": {"ospf_neighbours": self.ospf}}, self.configs)


def run_quiet(fn: Any, nms: mv.LibreNMS, **ns: Any) -> list[dict[str, Any]]:
    with contextlib.redirect_stderr(io.StringIO()):
        return fn(nms, argparse.Namespace(**ns))


def run_main(nms: mv.LibreNMS, *argv: str) -> tuple[int, str, str]:
    """main() over a fake LibreNMS: (exit code, stdout, stderr). The shared env file isn't read."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(mv, "LibreNMS", lambda timeout: nms), \
            mock.patch.dict(os.environ, {"INFOWEST_ENV": os.devnull}), \
            mock.patch.object(sys, "argv", ["mpls_verify.py", *argv]), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = mv.main()
    return rc, out.getvalue(), err.getvalue()


class PairNearTest(unittest.TestCase):
    def test_wrong_subnet_neighbour_is_unpaired(self) -> None:
        # 192.0.2.4/31 is numerically next to 192.0.2.2 but a different link: never guess
        self.assertEqual(mv.pair_near(["192.0.2.4"], "192.0.2.2", {"192.0.2.4": 31}, []), (None, "UNPAIRED"))

    def test_parallel_links_narrowed_by_true_mask(self) -> None:
        near = ["192.0.2.0", "192.0.2.2"]
        masks = {"192.0.2.0": 31, "192.0.2.2": 31}
        self.assertEqual(mv.pair_near(near, "192.0.2.3", masks, near), ("192.0.2.2", "OK"))
        self.assertEqual(mv.pair_near(near, "192.0.2.1", masks, near), ("192.0.2.0", "OK"))

    def test_mask_and_reciprocal_disagree(self) -> None:
        got = mv.pair_near(["192.0.2.0", "192.0.2.10"], "192.0.2.1", {"192.0.2.0": 31}, ["192.0.2.10"])
        self.assertEqual(got, (None, "AMBIGUOUS-PAIR"))

    def test_several_reciprocal_without_mask_is_ambiguous(self) -> None:
        near = ["192.0.2.0", "192.0.2.2"]
        self.assertEqual(mv.pair_near(near, "192.0.2.3", {}, near), (None, "AMBIGUOUS-PAIR"))

    def test_reciprocal_alone_pairs(self) -> None:
        # XR link IPs often have no mask in LibreNMS; the far router's own row still names ours
        self.assertEqual(mv.pair_near(["192.0.2.0", "192.0.2.8"], "192.0.2.1", {}, ["192.0.2.8"]),
                         ("192.0.2.8", "OK"))

    def test_slash32_mask_is_not_evidence(self) -> None:
        self.assertEqual(mv.pair_near(["192.0.2.0"], "192.0.2.0", {"192.0.2.0": 32}, []), (None, "UNPAIRED"))

    def test_parallel_links_end_to_end(self) -> None:
        t = Topo()
        a, b = t.router("rtr-a"), t.router("rtr-b")
        t.link(a, b, "192.0.2.0", "192.0.2.1", 10, 10, a_if="Gi0/0/1", b_if="Gi0/0/1")
        t.link(a, b, "192.0.2.2", "192.0.2.3", 50, 50, a_if="Gi0/0/2", b_if="Gi0/0/2")
        rows = run_quiet(mv.cmd_ospf, t.nms(), all=False, device="rtr-a.example.net")
        self.assertEqual([(r["near_if"], r["far_if"], r["v2"]) for r in rows],
                         [("Gi0/0/1", "Gi0/0/1", "10/10"), ("Gi0/0/2", "Gi0/0/2", "50/50")])


class OspfRowsTest(unittest.TestCase):
    def test_conflicting_reciprocal_states_flag_the_fleet_row(self) -> None:
        t = Topo()
        a, b = t.router("rtr-a"), t.router("rtr-b")
        t.link(a, b, "192.0.2.0", "192.0.2.1", 10, 10, a_state="full", b_state="init")
        rows = run_quiet(mv.cmd_ospf, t.nms(), all=True, device=None)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "full/init")
        self.assertIn("ADJ-init", rows[0]["status"].split(","))

    def test_stale_router_on_the_same_ip_pair_is_its_own_row(self) -> None:
        t = Topo()
        a, b, old = t.router("rtr-a"), t.router("rtr-b"), t.router("rtr-b-old")
        t.link(a, b, "192.0.2.0", "192.0.2.1", 10, 10)
        # The replaced router still holds rtr-b's link IP and a neighbour row for rtr-a in LibreNMS
        t.ospf_ports.append({"device_id": old, "ospfIfIpAddress": "192.0.2.1", "ospfIfMetricValue": 10,
                             "port_id": None, "ospfIfType": "pointToPoint", "context_name": ""})
        t.ospf.append({"device_id": old, "ospfNbrIpAddr": "192.0.2.0", "ospfNbrRtrId": t.rid(a),
                       "port_id": None, "ospfNbrState": "full", "context_name": ""})
        rows = run_quiet(mv.cmd_ospf, t.nms(), all=True, device=None)
        self.assertEqual(sorted((r["near"], r["far"], r["state"]) for r in rows),
                         [("rtr-a", "rtr-b", "full/full"), ("rtr-b-old", "rtr-a", "full/-")])

    def test_asymmetric_costs_are_flagged(self) -> None:
        t = Topo()
        a, b = t.router("rtr-a"), t.router("rtr-b")
        t.link(a, b, "192.0.2.0", "192.0.2.1", 10, 30)
        rows = run_quiet(mv.cmd_ospf, t.nms(), all=True, device=None)
        self.assertEqual((rows[0]["v2"], rows[0]["status"]), ("10/30", "ASYMMETRIC"))

    def test_v3_from_configs_on_the_row(self) -> None:
        t = Topo()
        a, b = t.router("rtr-a"), t.router("rtr-b")
        t.link(a, b, "192.0.2.0", "192.0.2.1", 10, 10)
        t.configs["rtr-a.example.net"] = XE_CONFIG
        t.configs["rtr-b.example.net"] = "interface Gi0/0/1\n ip address 192.0.2.1 255.255.255.254\n"
        rows = run_quiet(mv.cmd_ospf, t.nms(), all=True, device=None)
        self.assertEqual((rows[0]["v3"], rows[0]["status"]), ("10/NO-V3", "NO-V3"))

    def test_far_end_loopback_flags_the_row(self) -> None:
        t = Topo()
        a, b = t.router("rtr-a"), t.router("rtr-b")
        t.link(a, b, "192.0.2.0", "192.0.2.1", 10, 10)
        t.configs["rtr-a.example.net"] = "interface Gi0/0/1\n ip address 192.0.2.0 255.255.255.254\n"
        t.configs["rtr-b.example.net"] = "interface Gi0/0/1\n ip address 192.0.2.1 255.255.255.254\n loopback mac\n"
        rows = run_quiet(mv.cmd_ospf, t.nms(), all=True, device=None)
        self.assertEqual(len(rows), 1)
        self.assertIn("PORT-LOOPBACK", rows[0]["status"].split(","))

    def test_radio_priced_like_fiber(self) -> None:
        t = Topo()
        a, b = t.router("rtr-a"), t.router("rtr-b")
        t.link(a, b, "192.0.2.0", "192.0.2.1", 5, 5, alias="rtr-b via Siklu 8010", speed=10 ** 10)
        rows = run_quiet(mv.cmd_ospf, t.nms(), all=True, device=None)
        self.assertEqual((rows[0]["type"], rows[0]["status"]), ("radio", "RADIO-LOW-COST"))


XE_CONFIG = """\
interface GigabitEthernet0/0/1
 ip address 192.0.2.0 255.255.255.254
 ip ospf cost 10
 ipv6 ospf 1 area 0
 ipv6 ospf cost 10
!
interface GigabitEthernet0/0/2
 ip address 192.0.2.2 255.255.255.254
 ipv6 ospf 1 area 0
!
interface GigabitEthernet0/0/3
 ip address 192.0.2.4 255.255.255.254
 ipv6 ospf cost 7
!
"""

XR_CONFIG = """\
router ospfv3 100
 cost 3
 area 0
  interface HundredGigE0/0/0/1
   cost 50
  !
  interface HundredGigE0/0/0/2
  !
 !
 area 1
  cost 20
  interface HundredGigE0/0/0/3
  !
 !
!
interface HundredGigE0/0/0/1
 ipv4 address 198.51.100.0 255.255.255.254
!
interface HundredGigE0/0/0/2
 ipv4 address 198.51.100.2 255.255.255.254
!
interface HundredGigE0/0/0/3
 ipv4 address 198.51.100.4 255.255.255.254
!
interface HundredGigE0/0/0/4
 ipv4 address 198.51.100.6 255.255.255.254
!
"""


class V3ParserTest(unittest.TestCase):
    def test_xe_explicit_default_and_off(self) -> None:
        got = mv.parse_ospf_ifaces(XE_CONFIG.splitlines())
        self.assertEqual(mv.v3_outcome(got["192.0.2.0"]), 10)
        self.assertEqual(mv.v3_outcome(got["192.0.2.2"]), "default")
        self.assertEqual(mv.v3_outcome(got["192.0.2.4"]), "NO-V3")    # a cost without an area isn't v3

    def test_xr_interface_area_process_inheritance(self) -> None:
        got = mv.parse_ospf_ifaces(XR_CONFIG.splitlines())
        self.assertEqual([mv.v3_outcome(got[f"198.51.100.{n}"]) for n in (0, 2, 4, 6)], [50, 3, 20, "NO-V3"])

    def test_xr_no_cost_at_any_level_is_default(self) -> None:
        cfg = ("interface Te0/0/0/1\n ipv4 address 198.51.100.8 255.255.255.254\n!\n"
               "router ospfv3 100\n area 0\n  interface Te0/0/0/1\n  !\n !\n!\n")
        self.assertEqual(mv.v3_outcome(mv.parse_ospf_ifaces(cfg.splitlines())["198.51.100.8"]), "default")

    def test_unset_cost_derives_from_reference_bandwidth(self) -> None:
        cfg = ("interface Te0/0/0/1\n ipv4 address 198.51.100.8 255.255.255.254\n!\n"
               "router ospfv3 100\n area 0\n  interface Te0/0/0/1\n  !\n !\n!\n")
        entry = mv.parse_ospf_ifaces(cfg.splitlines())["198.51.100.8"]
        self.assertEqual(mv.v3_outcome(entry, 10 ** 10), 1)          # 100 Mb/s reference, 10G port
        self.assertEqual(mv.v3_outcome(entry, 10 ** 7), 10)          # 10 Mb/s port
        raised = cfg.replace("router ospfv3 100\n", "router ospfv3 100\n auto-cost reference-bandwidth 1000000\n")
        entry = mv.parse_ospf_ifaces(raised.splitlines())["198.51.100.8"]
        self.assertEqual(mv.v3_outcome(entry, 10 ** 11), 10)         # 1 Tb/s reference, 100G port
        self.assertEqual(mv.link_status("full", "full", 1, 1, 1, 1, "fiber", "OK"), "OK")
        self.assertEqual(mv.link_status("full", "full", 3, 3, 1, 3, "fiber", "OK"), "V2-V3-MISMATCH")

    def test_port_loopback_flagged(self) -> None:
        # a turn-up `loopback external` left on a 100G: OSPF stays FULL, IPv6 ND fails
        cfg = ("interface HundredGigE0/0/1/0\n ipv4 address 198.51.100.10 255.255.255.254\n"
               " ipv6 enable\n loopback external\n!\n"
               "interface HundredGigE0/0/1/1\n ipv4 address 198.51.100.12 255.255.255.254\n!\n"
               "router ospfv3 100\n area 0\n  interface HundredGigE0/0/1/0\n   cost 1\n  !\n !\n!\n")
        got = mv.parse_ospf_ifaces(cfg.splitlines())
        self.assertTrue(got["198.51.100.10"]["loopback"])
        self.assertEqual(mv.v3_outcome(got["198.51.100.10"]), 1)
        self.assertFalse(got["198.51.100.12"]["loopback"])
        self.assertEqual(mv.link_status("full", "full", 1, 1, 1, 1, "carrier", "OK", looped=True), "PORT-LOOPBACK")

    def test_port_loopback_reaches_the_ip_bearing_interface(self) -> None:
        # the loop sits on the physical port; the OSPF IP lives on a sub-int, bundle or BDI
        cfg = ("interface HundredGigE0/0/1/0\n loopback external\n!\n"
               "interface HundredGigE0/0/1/0.100\n ipv4 address 198.51.100.20 255.255.255.254\n!\n"
               "interface HundredGigE0/0/1/1\n bundle id 5 mode active\n loopback internal\n!\n"
               "interface Bundle-Ether5\n ipv4 address 198.51.100.22 255.255.255.254\n!\n"
               "interface GigabitEthernet0/0/1\n loopback\n service instance 260 ethernet\n"
               "  encapsulation dot1q 260\n  rewrite ingress tag pop 1 symmetric\n  bridge-domain 260\n !\n!\n"
               "interface BDI260\n ip address 198.51.100.24 255.255.255.254\n!\n"
               "interface BDI261\n ip address 198.51.100.26 255.255.255.254\n!\n"
               "interface Loopback0\n ipv4 address 203.0.113.9 255.255.255.255\n!\n")
        got = mv.parse_ospf_ifaces(cfg.splitlines())
        self.assertEqual({ip: e["loopback"] for ip, e in got.items()},
                         {"198.51.100.20": True, "198.51.100.22": True, "198.51.100.24": True,
                          "198.51.100.26": False, "203.0.113.9": False})

    def test_unknown_ip_is_dash(self) -> None:
        self.assertEqual(mv.v3_outcome(None), "-")

    def test_default_is_never_compared(self) -> None:
        self.assertEqual(mv.link_status("full", "full", 10, 10, "default", 10, "fiber", "OK"), "OK")
        self.assertEqual(mv.link_status("full", "full", 2, 2, 3, "-", "fiber", "OK"), "V2-V3-MISMATCH")
        self.assertEqual(mv.link_status("full", "full", 2, 2, "NO-V3", 2, "fiber", "OK"), "NO-V3")


class ClassifyLinkTest(unittest.TestCase):
    def test_rules_in_order(self) -> None:
        no = lambda ip: False    # noqa: E731
        self.assertEqual(mv.classify_link(["to rtr-b [192.0.2.50]"], [10 ** 10], lambda ip: ip == "192.0.2.50"),
                         "radio")
        self.assertEqual(mv.classify_link(["Lumen wave to rtr-b"], [10 ** 10], no), "carrier")
        self.assertEqual(mv.classify_link(["rtr-b via AF24HD"], [10 ** 9], no), "radio")
        self.assertEqual(mv.classify_link(["rtr-b airFiber 11X"], [10 ** 9], no), "radio")
        self.assertEqual(mv.classify_link(["rtr-b fiber"], [10 ** 9], no), "fiber")
        self.assertEqual(mv.classify_link(["", ""], [10 ** 9, 10 ** 10], no), "fiber")
        self.assertEqual(mv.classify_link(["microwave to rtr-b"], [10 ** 9], no), "unknown")    # bare "wave"


class ShortestPathTest(unittest.TestCase):
    def test_ecmp_is_flagged(self) -> None:
        edges = [("a", "b", 1, "fiber", "x"), ("b", "d", 1, "fiber", "x"),
                 ("a", "c", 1, "fiber", "y"), ("c", "d", 1, "fiber", "y")]
        total, hops, ecmp = mv.shortest_paths(edges, "a", "d")
        self.assertEqual((total, len(hops), ecmp), (2, 3, True))

    def test_single_path_not_ecmp_and_radio_avoided_when_dearer(self) -> None:
        edges = [("a", "b", 250, "radio", "siklu"), ("a", "b", 3, "fiber", "fiber")]
        total, hops, ecmp = mv.shortest_paths(edges, "a", "b")
        self.assertEqual((total, hops[0]["out_if"], ecmp), (3, "fiber", False))

    def test_exclude_type(self) -> None:
        edges = [("a", "b", 250, "radio", "siklu")]
        self.assertIsNotNone(mv.shortest_paths(edges, "a", "b"))
        self.assertIsNone(mv.shortest_paths(edges, "a", "b", exclude_type="radio"))

    def _radio_fleet(self) -> FakeNMS:
        t = Topo()
        a, b = t.router("rtr-a"), t.router("rtr-b")
        t.router("rtr-c")    # in LibreNMS but no OSPF links
        t.link(a, b, "192.0.2.0", "192.0.2.1", 250, 300, alias="rtr-b via Siklu")
        return t.nms()

    def test_directed_costs_used_per_direction(self) -> None:
        nms = self._radio_fleet()
        fwd = run_quiet(mv.cmd_ospf_path, nms, src="rtr-a.example.net", dst="rtr-b.example.net")
        rev = run_quiet(mv.cmd_ospf_path, nms, src="rtr-b.example.net", dst="rtr-a.example.net")
        self.assertEqual(fwd[0]["cost"], 250)    # A→B uses A's outbound cost
        self.assertEqual(rev[0]["cost"], 300)

    def test_configured_ok_while_no_radio_has_no_path(self) -> None:
        nms = self._radio_fleet()
        rows = run_quiet(mv.cmd_ospf_path, nms, src="rtr-a.example.net", dst="rtr-b.example.net")
        self.assertEqual([(r["scenario"], r["status"]) for r in rows],
                         [("configured", "OK"), ("configured", "OK"), ("no-radio", "NO-PATH")])
        self.assertTrue(mv._ok_path(rows, argparse.Namespace()))

    def test_disconnected_fails(self) -> None:
        nms = self._radio_fleet()
        rows = run_quiet(mv.cmd_ospf_path, nms, src="rtr-a.example.net", dst="rtr-c.example.net")
        self.assertEqual([r["status"] for r in rows], ["NO-PATH", "NO-PATH"])
        self.assertFalse(mv._ok_path(rows, argparse.Namespace()))


class FindDeviceTest(unittest.TestCase):
    def test_exact_short_name_beats_prefix(self) -> None:
        t = Topo()
        t.router("rtr-core1")
        t.router("rtr-core100-1")
        nms = t.nms()
        self.assertEqual(nms.find_device("rtr-core1")["sysName"], "rtr-core1.example.net")
        self.assertEqual(nms.find_device("RTR-CORE1.example.net")["sysName"], "rtr-core1.example.net")
        self.assertEqual(nms.find_device("rtr-core10")["sysName"], "rtr-core100-1.example.net")
        with self.assertRaisesRegex(mv.VerifyError, "ambiguous"):
            nms.find_device("rtr-core")


HEAD_CONFIG = """\
interface Loopback0
 ipv4 address 203.0.113.1 255.255.255.255
!
interface tunnel-te10
 destination 203.0.113.2
 path-option 10 dynamic
!
"""


class EmptySweepTest(unittest.TestCase):
    """A sweep that read nothing must not exit 0 with "(no rows)"."""

    def test_ospf_with_unreadable_tables_is_an_error(self) -> None:
        t = Topo()
        t.router("rtr-a")
        for payloads in ({"ports": None, "/resources/ip/addresses": None, "/ospf_ports": None, "/ospf": None},
                         {}):    # all 404, then all 200 with no OSPF rows
            nms = t.nms()
            nms.payloads.update(payloads)
            for argv in (("ospf", "--all"), ("ospf", "rtr-a")):
                rc, out, err = run_main(nms, *argv)
                self.assertEqual(rc, 2, (argv, err))
                self.assertIn("could not read", err)
                self.assertNotIn("(no rows)", out)

    def test_ospf_all_still_passes_on_a_clean_fleet(self) -> None:
        t = Topo()
        a, b = t.router("rtr-a"), t.router("rtr-b")
        t.link(a, b, "192.0.2.0", "192.0.2.1", 10, 10)
        rc, out, _ = run_main(t.nms(), "ospf", "--all")
        self.assertEqual(rc, 0)
        self.assertIn("rtr-a", out)

    def _te_fleet(self, heads: list[str]) -> FakeNMS:
        t = Topo()
        for name in ("rtr-a", "rtr-b", "rtr-c"):
            t.router(name)
        t.configs["rtr-a.example.net"] = HEAD_CONFIG
        t.configs["rtr-b.example.net"] = "interface Loopback0\n ip address 203.0.113.2 255.255.255.255\n"
        nms = t.nms()
        nms.payloads["/oxidized/config/search/tunnel-te"] = {"nodes": [{"node": f"{h}.example.net"} for h in heads]}
        nms.payloads["/oxidized/config/search/interface Tunnel"] = {"nodes": []}
        return nms

    def test_te_all_with_no_headends_is_an_error(self) -> None:
        nms = self._te_fleet([])
        for argv in (("te", "--all"), ("te", "rtr-b", "--tail")):
            rc, out, err = run_main(nms, *argv)
            self.assertEqual(rc, 2, (argv, err))
            self.assertIn("no TE headends", err)
            self.assertNotIn("(no rows)", out)
        del nms.payloads["/oxidized/config/search/tunnel-te"]    # search 404s
        self.assertEqual(run_main(nms, "te", "--all")[0], 2)

    def test_te_all_with_no_parsed_tunnel_is_an_error(self) -> None:
        nms = self._te_fleet(["rtr-b"])    # matched the search, but its config has no TE tunnel
        rc, _, err = run_main(nms, "te", "--all")
        self.assertEqual(rc, 2, err)

    def test_te_tail_shows_unreadable_headend(self) -> None:
        nms = self._te_fleet(["rtr-a", "rtr-c"])    # rtr-c has no Oxidized config
        rc, out, err = run_main(nms, "te", "rtr-b", "--tail", "--json")
        rows = [(r["headend"], r["tunnel"], r["status"]) for r in json.loads(out)]
        self.assertEqual(rows, [("rtr-a", "tunnel-te10", "OK"), ("rtr-c", None, "NO-CONFIG")])
        self.assertEqual(rc, 1)
        self.assertIn("1 TE tunnel(s) ending here", err)

    def test_te_tail_still_passes_when_every_headend_reads(self) -> None:
        rc, out, _ = run_main(self._te_fleet(["rtr-a"]), "te", "rtr-b", "--tail", "--json")
        self.assertEqual(([r["status"] for r in json.loads(out)], rc), (["OK"], 0))


class CliTest(unittest.TestCase):
    def _run(self, *argv: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, SCRIPT, *argv], capture_output=True, text=True,
                              env=_clean_env(), timeout=60)

    def test_device_and_all_is_misuse(self) -> None:
        for argv in (("ospf", "rtr-a", "--all"), ("ospf",)):
            p = self._run(*argv)
            self.assertEqual(p.returncode, 2, argv)
            self.assertIn("exactly one of a device or --all", p.stderr)

    def test_import_has_no_side_effects(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = os.path.join(tmp, ".env")
            with open(env_file, "w", encoding="utf-8") as fh:
                fh.write("LIBRENMS_IW_URL=https://nms.example\n")
            code = ("import os, urllib.request\n"
                    "def boom(*a, **k): raise SystemExit('network at import')\n"
                    "urllib.request.urlopen = boom\n"
                    "import mpls_verify\n"
                    "print(os.environ.get('LIBRENMS_IW_URL'))\n")
            p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=HERE,
                               env=_clean_env(INFOWEST_ENV=env_file), timeout=60)
        self.assertEqual((p.returncode, p.stdout.strip()), (0, "None"), p.stderr)


if __name__ == "__main__":
    unittest.main()
