#!/usr/bin/env python3
"""Offline tests for `lumen.py maint-silence`, `ticket-draft`, `utilization`, `circuit-audit` and `drift`: pure matching rules, plus the
whole commands run against stub librenms.py / icinga.py scripts. Synthetic data only (RFC 5737 addresses, made-up
hosts and circuit IDs).

  python3 -m unittest test_lumen_maint     (from scripts/)
"""
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import textwrap
import time
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lumen as L  # noqa: E402

CONFIG_A = textwrap.dedent('''\
    interface TenGigE0/0/0/1
     description "Uplink to EXA-SW1"
     mtu 9216

    interface TenGigE0/0/0/18
     description "10G to Example Tower via Lumen [CID:69/KXFS/123456//MS]"
     mtu 9646

    interface TenGigE0/0/0/18.291
     description "OSPF to Example Tower"
     ipv4 address 192.0.2.1 255.255.255.254

    interface TenGigE0/0/0/19
     description "Other carrier CID:69.KXFS.1234567..MS"
    ''')
CONFIG_B = textwrap.dedent('''\
    interface TenGigabitEthernet0/0/27
     description 10G to EXA-CORE1 via Lumen [CID:69.KXFS.123456..MS]
    ''')

STUB_LIBRENMS = '''
import json, sys
fx = json.load(open(%r))
a = sys.argv[1:]
if a[0] == "config-search":
    print(json.dumps(fx["search"].get(a[1], [])))
elif a[0] == "config":
    if a[1] not in fx["configs"]:
        sys.exit("no such device")
    print(fx["configs"][a[1]])
elif a[0] == "ports":
    print(json.dumps(fx.get("ports", {}).get(a[1], [])))
elif a[0] == "devices":
    print(json.dumps(fx["devices"]))
'''

STUB_ICINGA = '''
import json, sys
fx = json.load(open(%r))
a = sys.argv[1:]
with open(%r, "a") as log:
    log.write(json.dumps(a) + "\\n")
if a[0] == "downtimes":
    print(json.dumps(fx["downtimes"]))
elif a[0] == "raw" and a[1] == "objects/hosts":
    print(json.dumps({"results": [{"name": h["name"], "attrs": h} for h in fx["hosts"]]}))
elif a[0] == "raw" and a[1] == "objects/services":
    hn = json.loads(a[a.index("--data") + 1])["filter_vars"]["hn"]
    print(json.dumps({"results": [{"name": s["host_name"] + "!" + s["name"], "attrs": s}
                                  for s in fx["services"] if s["host_name"] in hn]}))
elif a[0] == "downtime":
    names = json.loads(a[a.index("--var") + 1].split(":=", 1)[1])
    print("downtime: %%d service(s) match" %% len(names))
    if "--yes" not in a:
        print("dry run: re-run with --yes", file=sys.stderr)
elif a[0] == "remove-downtime":
    print("200 removed")
'''

STUB_KENTIK = '''
import json, sys
fx = json.load(open(%r))
a = sys.argv[1:]
if fx.get("kentik_fail"):
    sys.exit("no Kentik credentials")
if a[0] == "devices":
    print(json.dumps([{"device_name": "exa-ncs-core1.infowest.net"}]))
elif a[0] == "top":
    dev = a[a.index("--device") + 1]
    key = "input_port" if a[a.index("-d") + 1] == "InterfaceID_src" else "output_port"
    rows = [{key: name + ' : "desc" (12)', "p95th_bits_per_sec": v, "max_bits_per_sec": v}
            for name, v in fx["kentik"].get(dev, {}).get(key, {}).items()]
    print(json.dumps({"results": [{"data": rows}]}))
'''


def fixtures(downtimes=None):
    return {
        "search": {"123456": [
            {"hostname": "192.0.2.10", "sysName": "exa-ncs-core1.infowest.net"},
            {"hostname": "198.51.100.7", "sysName": "exatowerasr920.infowest.net"}]},
        "configs": {"192.0.2.10": CONFIG_A, "198.51.100.7": CONFIG_B},
        "devices": [{"hostname": "192.0.2.10", "sysName": "exa-ncs-core1.infowest.net"},
                    {"hostname": "198.51.100.7", "sysName": "exatowerasr920.infowest.net"}],
        "ports": {"192.0.2.10": [{"ifName": "TenGigE0/0/0/18", "ifOperStatus": "down", "ifAdminStatus": "up",
                                  "ifInErrors_delta": 3, "ifOutErrors_delta": 0, "ifSpeed": 10000000000,
                                  "ifInOctets_rate": 500000000, "ifOutOctets_rate": 100000000},
                                 {"ifName": "TenGigE0/0/0/18.291", "ifOperStatus": "down", "ifAdminStatus": "up"}],
                  "198.51.100.7": [{"ifName": "Te0/0/27", "ifOperStatus": "down", "ifAdminStatus": "up",
                                    "ifSpeed": 10000000000, "ifInOctets_rate": 0, "ifOutOctets_rate": 0}]},
        "hosts": [
            {"name": "SGU.EXA-CORE1", "display_name": "EXA Core 1", "address": "203.0.113.1"},
            {"name": "SGU.EXATOWER-ASR", "display_name": "Example Tower ASR", "address": "198.51.100.7"},
            {"name": "SGU.OTHER-CORE1", "display_name": "Other", "address": "203.0.113.9"}],
        "services": [
            {"host_name": "SGU.EXA-CORE1", "name": "check_ifoperstatus_Te0/0/0/18", "display_name": "", "vars": {}},
            {"host_name": "SGU.EXA-CORE1", "name": "OSPF-Te0/0/0/18.291-EXAMPLE", "display_name": "", "vars": {}},
            {"host_name": "SGU.EXA-CORE1", "name": "check_ifoperstatus_Te0/0/0/1", "display_name": "", "vars": {}},
            {"host_name": "SGU.EXA-CORE1", "name": "PING", "display_name": "", "vars": {}},
            {"host_name": "SGU.EXATOWER-ASR", "name": "uplink", "display_name": "Te0/0/27 to core",
             "vars": {"ARG1": "secret-community"}},
            {"host_name": "SGU.OTHER-CORE1", "name": "check_ifoperstatus_Te0/0/0/18", "display_name": "", "vars": {}}],
        "downtimes": downtimes or [],
        "kentik": {"exa-ncs-core1.infowest.net": {"input_port": {"TenGigE0/0/0/18": 2.0e9},
                                                  "output_port": {"TenGigE0/0/0/18": 6.0e9}}},
    }


def payload(start="2099-03-06T04:00:00Z", end="2099-03-06T08:00:00Z", status="Scheduled"):
    return {"schedMaintId": "M-1001", "status": status, "summary": "Fiber splice",
            "windows": [{"status": status, "startDate": start, "endDate": end},
                        {"status": "Cancelled", "startDate": "2099-03-01T04:00:00Z", "endDate": "2099-03-01T08:00:00Z"}],
            "serviceImpacts": [{"circuitId": "69.KXFS.123456..MS", "altCircuitId": "69/KXFS/123456//MS",
                                "impactType": "Outage", "durationMs": 7200000}]}


class PureRules(unittest.TestCase):
    def test_payload_skips_cancelled_window_and_dedupes_circuits(self):
        m = L.maint_from_payload(payload())
        self.assertEqual(m["id"], "M-1001")
        self.assertEqual(len(m["windows"]), 1)
        self.assertEqual(m["windows"][0][1] - m["windows"][0][0], 4 * 3600)
        self.assertEqual(m["circuits"], ["69.KXFS.123456..MS"])

    def test_interfaces_include_subinterfaces_and_respect_serial_bounds(self):
        ifs = L.circuit_interfaces(CONFIG_A.splitlines(keepends=True), "123456")
        self.assertEqual([i["ifname"] for i in ifs], ["TenGigE0/0/0/18", "TenGigE0/0/0/18.291"])
        self.assertEqual(ifs[1]["parent"], "TenGigE0/0/0/18")

    def test_interface_tokens_are_whole(self):
        self.assertIn("Te0/0/0/18", L.if_tokens("TenGigE0/0/0/18"))
        self.assertIn("Te0/0/27", L.if_tokens("TenGigabitEthernet0/0/27"))
        self.assertTrue(L.token_in("check_ifoperstatus_Te0/0/0/18", "Te0/0/0/18"))
        self.assertTrue(L.token_in("OSPF-Te0/0/0/18.291-X", "Te0/0/0/18"))
        self.assertFalse(L.token_in("check_ifoperstatus_Te0/0/0/18", "Te0/0/0/1"))

    def test_host_matching_by_address_then_name(self):
        hosts = fixtures()["hosts"]
        self.assertEqual(L.host_key("SGU.EXA-CORE1"), L.host_key("exa-ncs-core1.infowest.net"))
        by_name, _ = L.icinga_hosts_for({"hostname": "192.0.2.10", "sysName": "exa-ncs-core1.infowest.net"}, hosts)
        self.assertEqual([h["name"] for h in by_name], ["SGU.EXA-CORE1"])
        by_addr, _ = L.icinga_hosts_for({"hostname": "198.51.100.7", "sysName": "nomatch"}, hosts)
        self.assertEqual([h["name"] for h in by_addr], ["SGU.EXATOWER-ASR"])

    def test_ambiguous_name_match_returns_no_host(self):
        hosts = [{"name": "AAA.EXA-ASR", "address": "192.0.2.50"}, {"name": "BBB.EXA-ASR", "address": "192.0.2.51"}]
        hs, why = L.icinga_hosts_for({"hostname": "exa-asr.example.net", "sysName": "exa-asr"}, hosts)
        self.assertEqual(hs, [])
        self.assertIn("2 Icinga hosts", why)

    def test_pad_drops_finished_windows(self):
        now = 1_000_000
        self.assertEqual(L.pad_windows([(now - 7200, now - 3600), (now + 60, now + 120)], 15, 30, now),
                         [(now + 60 - 900, now + 120 + 1800)])


class Command(unittest.TestCase):
    def run_cmd(self, fx, **kw):
        tmp = Path(self.tmp.name)
        (tmp / "fx.json").write_text(json.dumps(fx), encoding="utf-8")
        log = tmp / "icinga.log"
        log.write_text("", encoding="utf-8")
        for skill, script, body in (("librenms-api", "librenms.py", STUB_LIBRENMS % str(tmp / "fx.json")),
                                    ("icinga-api", "icinga.py", STUB_ICINGA % (str(tmp / "fx.json"), str(log)))):
            (tmp / skill / "scripts").mkdir(parents=True, exist_ok=True)
            (tmp / skill / "scripts" / script).write_text(body, encoding="utf-8")
        pl = tmp / "maint.json"
        pl.write_text(json.dumps(kw.pop("body", payload())), encoding="utf-8")
        args = dict(payload=str(pl), id=None, circuit=None, start=None, end=None, before=15, after=30,
                    cancel=False, author="tester", yes=False)
        args.update(kw)
        out, self.err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(self.err):
            L.cmd_maint_silence(argparse.Namespace(**args))
        calls = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
        return out.getvalue(), calls

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = L.SKILLS_DIR
        L.SKILLS_DIR = Path(self.tmp.name)

    def tearDown(self):
        L.SKILLS_DIR = self.old
        self.tmp.cleanup()

    def test_dry_run_targets_both_ends_and_nothing_else(self):
        out, calls = self.run_cmd(fixtures())
        dt = [c for c in calls if c[0] == "downtime"]
        self.assertEqual(len(dt), 1)
        names = json.loads(dt[0][dt[0].index("--var") + 1].split(":=", 1)[1])
        self.assertEqual(names, ["SGU.EXA-CORE1!OSPF-Te0/0/0/18.291-EXAMPLE",
                                 "SGU.EXA-CORE1!check_ifoperstatus_Te0/0/0/18",
                                 "SGU.EXATOWER-ASR!uplink"])
        self.assertNotIn("--yes", dt[0])
        self.assertIn("[lumen-maint-M-1001]", dt[0][dt[0].index("--comment") + 1])
        start = int(dt[0][dt[0].index("--start") + 1])
        self.assertEqual(start, L.epoch("2099-03-06T04:00:00Z") - 900)
        self.assertNotIn("secret-community", out)

    def test_yes_replaces_existing_tagged_downtime(self):
        old = [{"name": "SGU.EXA-CORE1!PING!uuid1", "comment": "Lumen maintenance M-1001 [lumen-maint-M-1001]"},
               {"name": "SGU.EXA-CORE1!PING!uuid2", "comment": "someone else's"}]
        _, calls = self.run_cmd(fixtures(old), yes=True)
        removed = [c[1] for c in calls if c[0] == "remove-downtime"]
        self.assertEqual(removed, ["SGU.EXA-CORE1!PING!uuid1"])
        self.assertIn("--yes", [c for c in calls if c[0] == "downtime"][0])

    def test_reschedule_schedules_before_removing(self):
        old = [{"name": "SGU.EXA-CORE1!PING!uuid1", "comment": "x [lumen-maint-M-1001]"}]
        _, calls = self.run_cmd(fixtures(old), yes=True)
        order = [c[0] for c in calls if c[0] in ("remove-downtime", "downtime")]
        self.assertEqual(order, ["downtime", "remove-downtime"])

    def test_failure_before_scheduling_keeps_old_downtimes(self):
        old = [{"name": "SGU.EXA-CORE1!PING!uuid1", "comment": "x [lumen-maint-M-1001]"}]
        fx = fixtures(old)
        fx["search"] = {}
        with self.assertRaises(SystemExit):
            self.run_cmd(fx, yes=True)
        calls = [json.loads(x) for x in (Path(self.tmp.name) / "icinga.log").read_text(encoding="utf-8").splitlines()]
        self.assertNotIn("remove-downtime", [c[0] for c in calls])

    def test_notice_without_window_is_not_a_cancel(self):
        old = [{"name": "SGU.EXA-CORE1!PING!uuid1", "comment": "x [lumen-maint-M-1001]"}]
        body = payload()
        for w in body["windows"]:
            w["startDate"] = w["endDate"] = ""
        with self.assertRaises(SystemExit):
            self.run_cmd(fixtures(old), body=body, yes=True)
        calls = [json.loads(x) for x in (Path(self.tmp.name) / "icinga.log").read_text(encoding="utf-8").splitlines()]
        self.assertNotIn("remove-downtime", [c[0] for c in calls])

    def test_flags_take_one_pair_per_window(self):
        _, calls = self.run_cmd(fixtures(), payload=None, id="M-1001", circuit=["69.KXFS.123456..MS"],
                                start=["2099-03-06T04:00:00Z", "2099-03-07T04:00:00Z"],
                                end=["2099-03-06T08:00:00Z", "2099-03-07T08:00:00Z"])
        self.assertEqual(len([c for c in calls if c[0] == "downtime"]), 2)
        with self.assertRaises(SystemExit):
            self.run_cmd(fixtures(), payload=None, id="M-1001", circuit=["X"], start=["2099-03-06T04:00:00Z"], end=None)

    def test_config_hit_without_interface_is_flagged_not_missing(self):
        fx = fixtures()
        fx["configs"]["192.0.2.10"] = "interface TenGigE0/0/0/18\n description <redacted>\n"
        self.run_cmd(fx)
        self.assertIn("no interface block does", self.err.getvalue())   # stderr: keeps --json output clean

    def test_cancel_removes_only_and_schedules_nothing(self):
        old = [{"name": "SGU.EXA-CORE1!PING!uuid1", "comment": "x [lumen-maint-M-1001]"}]
        _, calls = self.run_cmd(fixtures(old), body=payload(status="Cancelled"), yes=True)
        self.assertEqual([c[0] for c in calls if c[0] in ("remove-downtime", "downtime")], ["remove-downtime"])

    def test_finished_window_exits_without_downtime(self):
        with self.assertRaises(SystemExit):
            self.run_cmd(fixtures(), body=payload(start="2001-01-01T00:00:00Z", end="2001-01-01T01:00:00Z"))


class TicketDraft(unittest.TestCase):
    def test_cid_from_descriptions(self):
        cases = {
            "100G to X [Lumen CID: 400000001, Lumen Order# 5]": "400000001",
            "100G to Y [Lumen CID#400000002 - Lumen Order": "400000002",
            "10G to Z [CID:69/KXFS/123456//MS] [BAN:1]": "69/KXFS/123456//MS",
            "Link via LongHaul (CLCID:53.KXGS.654321..CTR [x]": "53.KXGS.654321..CTR",
            "Link [CircuitID:69.KXFS.111111..MS - Order#N1]": "69.KXFS.111111..MS",
            "RVU via Level3 - CID/ABCD1234 - Order#/1-1": "ABCD1234",
            "Uplink to EXA-SW1": None,
            "xconnect pw VCID 1234567": None,
        }
        for text, want in cases.items():
            self.assertEqual(L.cid_from_text(text), want, text)
        self.assertEqual(L.lumen_service_id("69/KXFS/123456//MS"), "69.KXFS.123456..MS")
        self.assertEqual(L.lumen_service_id("400000001"), "400000001")

    def test_note_claims_admin_up_only_when_known(self):
        up = [{"text": "a", "admin": "up", "oper": "down"}, {"text": "b", "admin": "up", "oper": "down"}]
        self.assertIn("admin up", L.draft_note("C1", "2099-01-01T00:00:00Z", up, None))
        unknown = [up[0], {"text": "b", "admin": None, "oper": None}]
        self.assertNotIn("admin up", L.draft_note("C1", "2099-01-01T00:00:00Z", unknown, None))
        self.assertIn("Our port is admin up", L.draft_note("C1", "2099-01-01T00:00:00Z", up[:1], None))

    def test_open_tickets_read_each_detail_for_closed(self):
        # The summary's notificationType is the case type, so only the detail says a ticket is closed.
        summary = {"ExternalApiGetNotificationSummaryResponse": {"notificationSummary": [
            {"recordType": "ticket", "notificationType": "Customer Trouble", "identifier": "20000001-1"},
            {"recordType": "ticket", "notificationType": "Customer Trouble", "identifier": "20000002-1"},
            {"recordType": "change", "notificationType": "Scheduled Maintenance", "identifier": "M-1"}]}}
        details = {"20000001-1": {"ticket": {"notificationType": "Ticket Closed", "ticketClosed": "2099-01-02T00:00:00Z"}},
                   "20000002-1": {"ticket": {"notificationType": "Ticket Updated"}}}
        sent = []

        def get(self, path, params, headers=None):
            sent.append(params)
            if path.endswith("/ticket/notifications"):
                return summary
            return {"ExternalApiGetNotificationDetailResponse": details[path.rsplit("/", 1)[1]]}
        saved = {k: os.environ.get(k) for k in ("LUMEN_SA_CLIENT_ID", "LUMEN_SA_CLIENT_SECRET")}
        os.environ.update(LUMEN_SA_CLIENT_ID="x", LUMEN_SA_CLIENT_SECRET="y")
        orig = L.Lumen.get
        L.Lumen.get = get
        try:
            self.assertEqual(L.open_lumen_tickets("69.KXFS.123456..MS"), (["20000002-1"], ""))
            self.assertEqual(sent[0]["pageNumber"], 1)

            def refuse(self, path, params, headers=None):
                sys.exit("HTTP 403 on x: forbidden")
            L.Lumen.get = refuse
            tickets, why = L.open_lumen_tickets("x")
            self.assertIsNone(tickets)
            self.assertIn("403", why)
        finally:
            L.Lumen.get = orig
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


class TicketDraftCommand(unittest.TestCase):
    setUp = Command.setUp
    tearDown = Command.tearDown

    def draft(self, fx, **kw):
        tmp = Path(self.tmp.name)
        (tmp / "fx.json").write_text(json.dumps(fx), encoding="utf-8")
        log = tmp / "icinga.log"
        log.write_text("", encoding="utf-8")
        for skill, script, body in (("librenms-api", "librenms.py", STUB_LIBRENMS % str(tmp / "fx.json")),
                                    ("icinga-api", "icinga.py", STUB_ICINGA % (str(tmp / "fx.json"), str(log)))):
            (tmp / skill / "scripts").mkdir(parents=True, exist_ok=True)
            (tmp / skill / "scripts" / script).write_text(body, encoding="utf-8")
        args = dict(circuit=None, device=None, interface=None, service=None, symptom="Line or Circuit Down",
                    started="2099-03-06T04:00:00Z", extra=None, force=False, validate=False,
                    contact_name=None, contact_email=None, contact_phone=None, contact_country="001")
        args.update(kw)
        out = io.StringIO()
        env = {k: os.environ.pop(k) for k in ("LUMEN_CLIENT_ID", "LUMEN_CLIENT_SECRET", "LUMEN_SA_CLIENT_ID",
                                                  "LUMEN_SA_CLIENT_SECRET") if k in os.environ}
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                L.cmd_ticket_draft(argparse.Namespace(**args))
        finally:
            os.environ.update(env)
        return out.getvalue()

    def test_icinga_host_and_subinterface_resolve_to_the_circuit(self):
        out = self.draft(fixtures(), device="SGU.EXA-CORE1", interface="Te0/0/0/18.291")
        self.assertIn("Circuit 69/KXFS/123456//MS (Lumen service ID 69.KXFS.123456..MS)", out)
        self.assertIn("exa-ncs-core1 TenGigE0/0/0/18: oper down, admin up, 3 errors", out)
        self.assertIn("exatowerasr920 TenGigabitEthernet0/0/27: oper down, admin up", out)
        self.assertIn("lumen.py ticket-open --service 69.KXFS.123456..MS", out)
        self.assertIn("Both our ports are admin up", out)
        self.assertNotIn("--submit '", out)
        self.assertIn("couldn't check for an open Lumen ticket", out)

    def test_active_maintenance_downtime_stops_the_draft_unless_forced(self):
        dts = [{"name": "SGU.EXA-CORE1!x!u", "comment": "Lumen maintenance M-1 on 69.KXFS.123456..MS [lumen-maint-M-1]"}]
        out = self.draft(fixtures(dts), circuit="69.KXFS.123456..MS")
        self.assertIn("Covered by Lumen maintenance downtime", out)
        self.assertNotIn("ticket-open", out)
        self.assertIn("ticket-open", self.draft(fixtures(dts), circuit="69.KXFS.123456..MS", force=True))

    def test_masked_circuit_id_says_so(self):
        fx = fixtures()
        fx["configs"]["192.0.2.10"] = fx["configs"]["192.0.2.10"].replace(
            "Lumen [CID:69/KXFS/123456//MS]", "Lumen [CID:<redacted>]")
        with self.assertRaises(SystemExit) as e:
            self.draft(fx, device="192.0.2.10", interface="Te0/0/0/18")
        self.assertIn("masked", str(e.exception.code))

    def test_icinga_timeout_still_drafts(self):
        orig = L.run_cli

        def run_cli(args, want_json=True, timeout=120):
            if args[1] == "downtimes":
                sys.exit("icinga.py downtimes timed out after 40s")
            return orig(args, want_json, timeout)
        L.run_cli = run_cli
        try:
            out = self.draft(fixtures(), circuit="69.KXFS.123456..MS")
        finally:
            L.run_cli = orig
        self.assertIn("Icinga not reachable", out)
        self.assertIn("ticket-open", out)

    def test_interface_without_circuit_id_refuses(self):
        with self.assertRaises(SystemExit):
            self.draft(fixtures(), device="192.0.2.10", interface="Te0/0/0/1")

    def test_sandbox_draft_prints_sandbox_commands(self):
        # A pasted draft from a sandbox run must not act on production Lumen.
        os.environ["LUMEN_ENV"] = "sandbox"
        try:
            out = self.draft(fixtures(), circuit="69.KXFS.123456..MS")
        finally:
            os.environ.pop("LUMEN_ENV", None)
        self.assertIn("lumen.py --sandbox ticket-open --service", out)
        self.assertIn("asked Lumen's sandbox, not production", out)

    def test_sandbox_maint_silence_yes_refuses_before_icinga(self):
        os.environ["LUMEN_ENV"] = "sandbox"
        try:
            with self.assertRaises(SystemExit) as e:
                L.cmd_maint_silence(argparse.Namespace(yes=True))
        finally:
            os.environ.pop("LUMEN_ENV", None)
        self.assertIn("production Icinga", str(e.exception.code))


class Utilization(unittest.TestCase):
    setUp = Command.setUp
    tearDown = Command.tearDown

    def report(self, fx, costs_csv, **kw):
        tmp = Path(self.tmp.name)
        (tmp / "fx.json").write_text(json.dumps(fx), encoding="utf-8")
        log = tmp / "icinga.log"
        for skill, script, body in (("librenms-api", "librenms.py", STUB_LIBRENMS % str(tmp / "fx.json")),
                                    ("icinga-api", "icinga.py", STUB_ICINGA % (str(tmp / "fx.json"), str(log))),
                                    ("kentik-api", "kentik.py", STUB_KENTIK % str(tmp / "fx.json"))):
            (tmp / skill / "scripts").mkdir(parents=True, exist_ok=True)
            (tmp / skill / "scripts" / script).write_text(body, encoding="utf-8")
        (tmp / "costs.csv").write_text(costs_csv, encoding="utf-8")
        out_csv = tmp / "out.csv"
        args = dict(circuit=None, costs=str(tmp / "costs.csv"), since="30d", low=20, high=70, no_kentik=False,
                    csv=str(out_csv))
        args.update(kw)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            L.cmd_utilization(argparse.Namespace(**args))
        import csv as _csv
        return list(_csv.DictReader(out_csv.read_text(encoding="utf-8").splitlines()))

    def test_kentik_p95_beats_one_poll_and_cost_per_gbps(self):
        rows = self.report(fixtures(), "circuit,monthly,note\n69.KXFS.123456..MS,\"1,200.00\",synthetic\n")
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual((r["capacity_gbps"], r["kentik_p95_gbps"], r["librenms_now_gbps"], r["pct"]),
                         ("10.0", "6.0", "4.0", "60%"))
        self.assertEqual(r["per_used_gbps"], "200")
        self.assertEqual(r["flag"], "")
        self.assertEqual(r["where"], "exa-ncs-core1 TenGigE0/0/0/18")

    def test_without_kentik_flags_carry_a_question_mark_and_capacity_override(self):
        fx = fixtures()
        fx["kentik"] = {}
        rows = self.report(fx, "circuit,monthly,capacity_gbps\n69/KXFS/123456//MS,900,40\n")
        r = rows[0]
        self.assertEqual((r["capacity_gbps"], r["kentik_p95_gbps"], r["pct"], r["flag"]), ("40.0", "-", "10%", "UNDERUSED?"))

    def test_idle_and_unknown_circuits(self):
        fx = fixtures()
        fx["kentik"] = {}
        for p in fx["ports"]["192.0.2.10"]:
            p["ifInOctets_rate"] = p["ifOutOctets_rate"] = 0
        rows = self.report(fx, "circuit,monthly\n69.KXFS.123456..MS,500\n400000009,700\n")
        by = {r["circuit"]: r for r in rows}
        self.assertEqual(by["69.KXFS.123456..MS"]["per_used_gbps"], "idle")
        self.assertEqual(by["400000009"]["where"], "not on any router config")
        self.assertEqual(by["400000009"]["pct"], "-")

    def test_bom_csv_and_duplicate_ids(self):
        rows = self.report(fixtures(), "\ufeffcircuit,monthly\n69.KXFS.123456..MS,1200\n",
                           circuit=["69/KXFS/123456//MS"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["monthly"], "1,200.00")

    def test_one_poll_above_p95_keeps_the_question_mark(self):
        fx = fixtures()
        fx["kentik"]["exa-ncs-core1.infowest.net"] = {"input_port": {"TenGigE0/0/0/18": 1.0e9}, "output_port": {}}
        fx["ports"]["192.0.2.10"][0]["ifInOctets_rate"] = 1000000000      # 8 Gbps in one poll
        r = self.report(fx, "circuit,monthly\n69.KXFS.123456..MS,900\n")[0]
        self.assertEqual((r["kentik_p95_gbps"], r["librenms_now_gbps"], r["flag"]), ("1.0", "8.0", "HOT?"))

    def test_kentik_failure_falls_back_to_librenms(self):
        fx = fixtures()
        fx["kentik_fail"] = True
        r = self.report(fx, "circuit,monthly\n69.KXFS.123456..MS,900\n")[0]
        self.assertEqual((r["kentik_p95_gbps"], r["librenms_now_gbps"]), ("-", "4.0"))

    def test_capacity_is_the_slower_end(self):
        fx = fixtures()
        fx["ports"]["198.51.100.7"][0]["ifSpeed"] = 1000000000
        fx["kentik"] = {}
        for p in fx["ports"]["192.0.2.10"]:
            p["ifInOctets_rate"], p["ifOutOctets_rate"] = 75000000, 0          # 0.6 Gbps
        r = self.report(fx, "circuit,monthly\n69.KXFS.123456..MS,900\n")[0]
        self.assertEqual((r["capacity_gbps"], r["pct"]), ("1.0", "60%"))

    def test_usage_flag_thresholds(self):
        self.assertEqual(L.usage_flag(8e9, 10e9, 0.2, 0.7, True), "HOT")
        self.assertEqual(L.usage_flag(8e9, 10e9, 0.2, 0.7, False), "HOT?")
        self.assertEqual(L.usage_flag(5e9, 10e9, 0.2, 0.7, True), "")
        self.assertEqual(L.usage_flag(None, 10e9, 0.2, 0.7, True), "")


class CircuitAudit(unittest.TestCase):
    CFG = {
        "exa-core1": [
            ("TenGigE0/0/0/18", ' description "10G to EXB via Lumen [CID:69.KXFS.123456..MS]"\n'),
            ("TenGigE0/0/0/18.291", ' description "OSPF to EXB via Lumen Fiber"\n'),
            ("TenGigE0/0/0/19", ' description "10G via CenturyLink [CID:69/KXFS/222222//MS] UPCOMING"\n shutdown\n'),
            ("HundredGigE0/0/0/4", ' description "100G to EXC [Lumen CID: 400000001]"\n'),
            ("GigabitEthernet0/0/0/5", ' description "1G CenturyLink Fiber to EXD (DECOM)"\n shutdown\n'),
            ("Loopback0", ' description "router id"\n'),
        ],
        "exb-asr920": [("TenGigabitEthernet0/0/27", ' description "Lumen CID:69/KXFS/123456//MS to EXA"\n')],
        "exc-core1": [("HundredGigE0/0/0/1", ' description "100G to EXA [Lumen CID: 400000001]"\n')],
        "exd-old": [("TenGigabitEthernet0/0/2", ' description "old port Lumen CID:69.KXFS.123456..MS"\n shutdown\n')],
    }

    def run_audit(self, netbox, billed):
        devs = [{"hostname": h, "sysName": h} for h in self.CFG]
        ports = L.config_carrier_ports(devs, self.CFG)
        return ports, L.audit_findings(ports, netbox, billed)

    def kinds(self, found, cid=None):
        return {f["finding"] for f in found if cid is None or f["circuit"] == cid}

    def test_ports_and_logical_interfaces(self):
        ports, _ = self.run_audit({}, None)
        self.assertEqual(len(ports), 8)
        sub = next(p for p in ports if p["ifname"] == "TenGigE0/0/0/18.291")
        self.assertTrue(sub["logical"])
        self.assertIsNone(sub["cid"])
        self.assertFalse(any(p["ifname"] == "Loopback0" for p in ports))

    def test_three_way_findings(self):
        netbox = {"x": {"cid": "69/KXFS/123456//MS"}, "y": {"cid": "400000099"}}
        billed = {L.circuit_key("69.KXFS.123456..MS"): {"circuit": "69.KXFS.123456..MS"},
                  L.circuit_key("69.KXFS.333333..MS"): {"circuit": "69.KXFS.333333..MS"}}
        _, found = self.run_audit(netbox, billed)
        self.assertEqual(self.kinds(found, "69.KXFS.123456..MS"), {"MORE_THAN_TWO_ENDS", "PORT_SHUTDOWN"})
        self.assertEqual(self.kinds(found, "400000001"), {"CONFIG_NOT_IN_NETBOX", "CONFIG_NOT_BILLED"})
        self.assertEqual(self.kinds(found, "69/KXFS/222222//MS"),
                         {"CONFIG_NOT_IN_NETBOX", "CONFIG_NOT_BILLED", "ONE_END_ONLY", "PORT_SHUTDOWN", "DESCRIPTION_SAYS"})
        self.assertEqual(self.kinds(found, "400000099"), {"NETBOX_NOT_IN_CONFIG"})
        self.assertEqual(self.kinds(found, "69.KXFS.333333..MS"), {"BILLED_NOT_IN_CONFIG"})
        nocid = [f for f in found if f["finding"] == "PORT_WITHOUT_CID"]
        self.assertEqual([f["where"] for f in nocid], ["exa-core1 GigabitEthernet0/0/0/5"])
        self.assertIn("[shutdown]", nocid[0]["note"])

    def test_without_bills_no_billing_findings(self):
        _, found = self.run_audit({}, None)
        self.assertFalse(self.kinds(found) & {"CONFIG_NOT_BILLED", "BILLED_NOT_IN_CONFIG"})

    def test_preconfigure_and_service_id_descriptions(self):
        blocks = L.interface_blocks(["interface preconfigure GigabitEthernet0/0/0/11\n",
                                     ' description "1G (CID:64/KXFS/000055//MS)"\n', "!\n"])
        self.assertEqual(blocks[0][0], "GigabitEthernet0/0/0/11")
        self.assertEqual(L.cid_from_text("[Lumen EXA-EVC-ServiceID#400000101 EXA-UNI-ServiceID#400000100]"), "400000101")
        self.assertEqual(L.cid_from_text("CircuitID:UT/KXFN/123456/LVLC"), "UT/KXFN/123456/LVLC")

    def test_without_netbox_no_netbox_findings(self):
        _, found = self.run_audit(None, None)
        self.assertFalse(self.kinds(found) & {"CONFIG_NOT_IN_NETBOX", "NETBOX_NOT_IN_CONFIG"})

    def test_far_end_on_a_subinterface_is_still_an_end(self):
        cfg = {"exa": [("TenGigE0/0/0/1", ' description "Lumen CID 1234567"\n')],
               "exb": [("TenGigE0/0/0/2.100", ' description "Lumen CID 1234567"\n')]}
        ports = L.config_carrier_ports([{"hostname": h} for h in cfg], cfg)
        self.assertNotIn("ONE_END_ONLY", self.kinds(L.audit_findings(ports, None, None)))

    def test_masked_description_and_search_terms(self):
        cfg = {"exa": [("TenGigE0/0/0/1", ' description "Lumen <redacted>"\n'),
                       ("TenGigE0/0/0/2", ' description "Zayo CID:7654321"\n')]}
        devs = [{"hostname": "exa"}]
        found = L.audit_findings(L.config_carrier_ports(devs, cfg), None, None)
        self.assertEqual(self.kinds(found), {"CID_MASKED"})
        ports = L.config_carrier_ports(devs, cfg, ["Zayo"])
        self.assertEqual(sorted(p["cid"] or "" for p in ports), ["", "7654321"])

    def test_cabs_id_is_not_cut_short(self):
        self.assertEqual(L.cid_from_text("CID 64/KXFS/000123"), "64/KXFS/000123")
        self.assertNotEqual(L.cid_from_text("CID 69.KXFS.12345678..MS"), "69.KXFS.1234567")
        self.assertEqual(L.lumen_service_id("69/KXFS/123456/LVLC"), "69.KXFS.123456..LVLC")


class CircuitAuditMatching(unittest.TestCase):
    def test_other_carriers_cabs_ids_are_not_lumen(self):
        cfg = {"exa-core1": [("GigabitEthernet0/0/0/11", ' description "1G Fiber via TDS - CID:64.KXFS.000110..INTX/NC"\n'),
                             ("GigabitEthernet0/0/0/12", ' description "1G via CenturyLink [CID:64/KXGS/000276]"\n')]}
        ports = L.config_carrier_ports([{"hostname": "exa-core1"}], cfg)
        self.assertEqual([p["ifname"] for p in ports if p["carrier"]], ["GigabitEthernet0/0/0/12"])
        # kept, not audited as Lumen: a billed ID named only there isn't "on no router"
        found = L.audit_findings(ports, None, {L.circuit_key("64.KXFS.000110..INTX"): {"circuit": "64.KXFS.000110..INTX"}})
        tds = [f for f in found if f["circuit"] == "64.KXFS.000110..INTX"]
        self.assertEqual([(f["finding"], f["where"]) for f in tds],
                         [("BILLED_NOT_IN_CONFIG", "exa-core1 GigabitEthernet0/0/0/11")])
        self.assertIn("doesn't say Lumen", tds[0]["note"])

    def test_ids_on_one_port_are_one_circuit(self):
        cfg = {"exa-asr920": [("TenGigabitEthernet0/0/5", ' description "Lumen to EXB [Lumen UNI CID:UT/KXFN/012345/LUMN '
                                                         'UNI ServiceID#400000100 EVC ServiceID#400000101 EVC CircuitID#00/VLXX/012345/LUMN]"\n')],
               "exb-core2": [("GigabitEthernet0/0/0/22", ' description "Link to EXA [Lumen EVC-ServiceID#400000101 UNI-ServiceID#400000102]"\n')]}
        devs = [{"hostname": h} for h in cfg]
        ports = L.config_carrier_ports(devs, cfg)
        found = L.audit_findings(ports, {"n": {"cid": "400000101"}}, None)
        kinds = {f["finding"] for f in found}
        self.assertNotIn("ONE_END_ONLY", kinds)          # both ends found through the shared EVC ServiceID
        self.assertNotIn("CONFIG_NOT_IN_NETBOX", kinds)  # NetBox knows it by the ServiceID
        self.assertNotIn("NETBOX_NOT_IN_CONFIG", kinds)

class Drift(unittest.TestCase):
    def snap(self, ports, findings=(), usage=()):
        return {"taken": "2026-12-16T00:00:00Z", "ports": list(ports), "findings": list(findings), "usage": list(usage)}

    def port(self, dev, ifn, desc, shut=False):
        return {"device": dev, "ifname": ifn, "cid": L.cid_from_text(desc), "description": desc, "shutdown": shut}

    def kinds(self, changes):
        return sorted((c["change"], c["what"]) for c in changes)

    def test_snapshot_drops_costs(self):
        s = L.drift_snapshot([], [], [{"circuit": "400000001", "flag": "", "pct": "40%", "monthly": "1,000.00",
                                       "per_used_gbps": "25", "note": "bill"}])
        self.assertEqual(s["usage"], [{"circuit": "400000001", "flag": "", "pct": "40%"}])

    def test_unmeasured_use_is_not_a_change(self):
        prev = self.snap([], [], [{"circuit": "400000001", "flag": "HOT", "pct": "85%"}])
        cur = self.snap([], [], [{"circuit": "400000001", "flag": "", "pct": "-"}])
        self.assertEqual(L.drift_diff(prev, cur), [])

    def test_nothing_changed(self):
        s = self.snap([self.port("exa-core1", "Te0/0/0/18", "10G via Lumen [CID:69/KXFS/123456//MS]")])
        self.assertEqual(L.drift_diff(s, s), [])

    def test_ports_findings_and_use(self):
        a = self.port("exa-core1", "Te0/0/0/18", "10G via Lumen [CID:69/KXFS/123456//MS]")
        b = self.port("exa-core1", "Te0/0/0/19", "10G via Lumen [CID:69/KXFS/222222//MS]")
        c = self.port("exb-core1", "Hu0/0/0/1", "100G via Lumen [Lumen CID: 400000001]")
        prev = self.snap([a, b], [{"finding": "ONE_END_ONLY", "circuit": "69/KXFS/222222//MS", "where": "exa"}],
                         [{"circuit": "69/KXFS/123456//MS", "flag": "", "pct": "40%"},
                          {"circuit": "400000001", "flag": "UNDERUSED", "pct": "5%"},
                          {"circuit": "69/KXFS/222222//MS", "flag": "", "pct": "30%"}])
        cur = self.snap([dict(a, shutdown=True), dict(b, description=b["description"] + " UPCOMING"), c],
                        [{"finding": "PORT_SHUTDOWN", "circuit": "69/KXFS/123456//MS", "where": "exa"}],
                        [{"circuit": "69/KXFS/123456//MS", "flag": "HOT?", "pct": "75%"},
                         {"circuit": "400000001", "flag": "UNDERUSED?", "pct": "6%"},
                         {"circuit": "69/KXFS/222222//MS", "flag": "", "pct": "55%"}])
        self.assertEqual(self.kinds(L.drift_diff(prev, cur)), [
            ("FINDING_CLEARED", "ONE_END_ONLY 69/KXFS/222222//MS"),
            ("FINDING_NEW", "PORT_SHUTDOWN 69/KXFS/123456//MS"),
            ("PORT_NEW", "exb-core1 Hu0/0/0/1"),
            ("PORT_REDESCRIBED", "exa-core1 Te0/0/0/19"),
            ("PORT_SHUT", "exa-core1 Te0/0/0/18"),
            ("USE_FLAG", "69/KXFS/123456//MS"),
            ("USE_MOVED", "69/KXFS/222222//MS"),
        ])  # UNDERUSED -> UNDERUSED? is the same flag, so 400000001 isn't reported

    def test_command_baseline_then_changes(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name) / "state"
        ports = [self.port("exa-core1", "Te0/0/0/18", "10G via Lumen [CID:69/KXFS/123456//MS]")]
        for p in ports:
            p.update(logical=False, key=L.circuit_key(p["cid"]), aliases=[L.circuit_key(p["cid"])], status_word=None)
        args = argparse.Namespace(state=str(state), netbox=None, bills=None, costs=None, search=None, since="30d",
                                  low=20, high=70, jump=20, no_kentik=True, no_utilization=True, json=False,
                                  allow_partial=False)
        with mock.patch.object(L, "audit_ports", return_value=({"exa": {}}, ports)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                L.cmd_drift(args)
            self.assertIn("Baseline saved", out.getvalue())
            ports[0]["shutdown"] = True
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                L.cmd_drift(args)
            self.assertIn("PORT_SHUT", out.getvalue())
        self.assertTrue((state / "latest.json").exists())
        # a fast run keeps the last full run's usage
        saved = json.loads((state / "latest.json").read_text())
        saved["usage"] = [{"circuit": "69/KXFS/123456//MS", "flag": "", "pct": "40%"}]
        (state / "latest.json").write_text(json.dumps(saved))
        with mock.patch.object(L, "audit_ports", return_value=({"exa": {}}, ports)), \
                contextlib.redirect_stdout(io.StringIO()):
            L.cmd_drift(args)
        self.assertEqual(json.loads((state / "latest.json").read_text())["usage"][0]["pct"], "40%")
        with mock.patch.object(L, "audit_ports", return_value=({}, [])), self.assertRaises(SystemExit):
            L.cmd_drift(args)
        before = (state / "latest.json").read_text()
        # a router that couldn't be read would show its ports as gone: no snapshot unless --allow-partial
        with mock.patch.object(L, "audit_ports", return_value=({"exa": {}, "exb": {"_unread": True}}, ports)), \
                self.assertRaises(SystemExit):
            L.cmd_drift(args)
        self.assertEqual((state / "latest.json").read_text(), before)

    def test_one_unreadable_circuit_does_not_end_utilization(self):
        def ends(serial):
            if serial == "1111111":
                sys.exit("librenms.py config timed out after 120s")
            return [], 0
        with mock.patch.object(L, "circuit_ends", side_effect=ends), contextlib.redirect_stderr(io.StringIO()):
            rows = L.utilization_rows(["1111111", "2222222"], {}, "30d", 20, 70, no_kentik=True)
        self.assertEqual([r["pct"] for r in rows], ["-", "-"])

    def test_uni_service_id_does_not_join_evcs(self):
        cfg = {"exa": [("Te0/0/1", ' description "Lumen EVC-ServiceID#400000101 UNI-ServiceID#400000102"\n')],
               "exb": [("Te0/0/2", ' description "Lumen EVC-ServiceID#400000200 UNI-ServiceID#400000102"\n')]}
        ports = L.config_carrier_ports([{"hostname": h} for h in cfg], cfg)
        found = L.audit_findings(ports, {"n": {"cid": "400000101"}}, None)
        self.assertIn(("CONFIG_NOT_IN_NETBOX", "400000200"), {(f["finding"], f["circuit"]) for f in found})


if __name__ == "__main__":
    unittest.main()
