"""lumen.py order commands against a local mock of Lumen's Order Status API (3.0.4 shapes), plus the
order-check and recon rules on their own. Synthetic data, no credentials or network:
python3 scripts/test_lumen_orders.py
"""
import argparse
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

LUMEN = str(Path(__file__).with_name("lumen.py"))
spec = importlib.util.spec_from_file_location("lumen", LUMEN)
lumen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lumen)

TODAY = date(2026, 12, 16)  # for the rule tests, which pass it in
SEEN = []  # (method, path, customer header, body)


def d(days, base=None):  # ISO timestamp `days` from TODAY (or from base)
    return f"{((base or TODAY) + timedelta(days=days)).isoformat()}T17:00:00Z"


def summary(num, status, commit_days, product="Wavelength 100G", base=None):
    return {"orderNumber": num, "orderStatus": status, "productName": product,
            "customerCommitDate": d(commit_days, base), "lastUpdated": d(-1, base), "orderCreateDate": d(-90, base)}


def so(otype, sid, status, base=None, **dates):
    return {"orderType": otype, "serviceId": sid, "serviceOrderStatus": status, "productName": "Wavelength",
            **{k: d(v, base) for k, v in dates.items()}}


# The mock serves the CLI, which judges dates against the real today: build them from it.
NOW = date.today()
ORDERS = [summary(f"55100000{i}", "In Progress", 30, base=NOW) for i in range(5)]  # pagination filler
NO_TOTAL = False  # when set, the list omits recordCount


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _reply(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _handle(self):
        p = urlparse(self.path).path
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        if p == "/oauth/v2/token":
            return self._reply(200, {"access_token": "synthetic", "expires_in": "1799", "status": "approved"})
        body = json.loads(raw) if raw else None
        SEEN.append((self.command, p, self.headers.get("x-customer-number"), body))
        if p == "/Ordering/v3/orderStatus":
            size = 2 if not NO_TOTAL else body["pageSize"]  # force pagination
            page = body["pageNumber"]
            rows = ORDERS * 50 if NO_TOTAL else ORDERS  # 250 rows: one full page of 200, then 50
            reply = {"pageNumber": page, "pageSize": size, "orderList": rows[(page - 1) * size: page * size]}
            if not NO_TOTAL:
                reply["recordCount"] = len(rows)
            return self._reply(200, reply)
        if p == "/Ordering/v3/orderStatus/551000000":
            return self._reply(200, {"data": [{"customerOrderSummary": {"customerNumber": "1-TEST", "orderDetails": {
                "orderNumber": "551000000", "orderStatus": "In Progress",
                "contacts": [{"type": "Lumen", "role": ["Customer Care Manager"], "firstName": "Pat", "lastName": "Example",
                              "email": "ccm@example.com"}],
                "serviceOrderDetails": [{
                    **so("Install", "69.KJFS.111111..MS", "In Progress", base=NOW, customerCommitDate=30, billStartDate=-3),
                    "milestones": [{"phase": {"name": "Confirm", "milestone": [{"name": "Confirm", "value": "Completed"}]}},
                                   {"phase": {"name": "Build", "milestone": [{"name": "Build", "value": "In Progress"}]}}],
                    "location": [{"stringAddress": {"streetAddress": "1 Synthetic Way", "city": "St George",
                                                    "stateOrProvince": "UT"}, "stringSubAddress": {"side": "A"}}],
                    "notes": [{"createDate": "2026-12-14T17:00:00Z", "orderNote": "Fiber extension complete."},
                              {"createDate": "2026-12-06T17:00:00Z", "orderNote": "Design approved."}]}]}}}]})
        # The spec's Error404: a real 404 status, not a 200 with an error body.
        return self._reply(404, {"code": "notFound", "reason": "Not Found", "message": "Order not found"})

    do_GET = do_POST = _handle


class OrderCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.env = {"PATH": os.environ["PATH"], "HOME": tempfile.mkdtemp(),
                   "LUMEN_BASE_URL": f"http://127.0.0.1:{cls.srv.server_port}",
                   "LUMEN_CLIENT_ID": "00000000-0000-0000-0000-000000000000", "LUMEN_CLIENT_SECRET": "synthetic"}

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def run_cli(self, *args, code=0):
        SEEN.clear()
        r = subprocess.run([sys.executable, LUMEN, *args], capture_output=True, text=True, encoding="utf-8",
                           env=self.env)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def test_orders_paginates_with_customer_header_and_filters(self):
        out = self.run_cli("orders", "--customer", "1-TEST", "--status", "In Progress", "--since", "30")
        self.assertIn("5 orders for 1-TEST", out)
        self.assertEqual([s[3]["pageNumber"] for s in SEEN], [1, 2, 3])
        self.assertEqual({s[2] for s in SEEN}, {"1-TEST"})
        self.assertEqual(SEEN[0][3]["orderStatus"], ["In Progress"])
        self.assertEqual(SEEN[0][3]["pageSize"], 200)
        self.assertTrue(SEEN[0][3]["lastUpdated"].endswith("T00:00:00Z"))

    def test_order_show(self):
        out = self.run_cli("order-show", "551000000", "--customer", "1-TEST")
        self.assertIn("Order 551000000: In Progress", out)
        self.assertIn("Customer Care Manager: Pat Example ccm@example.com", out)
        self.assertIn("Install 69.KJFS.111111..MS: In Progress", out)
        self.assertIn("Confirm: Completed > Build: In Progress", out)
        self.assertIn("A side: 1 Synthetic Way, St George UT", out)
        notes = [l for l in out.splitlines() if "MST" in l]
        self.assertIn("Design approved", notes[0])  # oldest first
        self.assertEqual(SEEN[-1][:3], ("GET", "/Ordering/v3/orderStatus/551000000", "1-TEST"))
        out = self.run_cli("order-show", "999", "--customer", "1-TEST", code=1)
        self.assertIn("Lumen on order 999: 404 Order not found", out)
        self.run_cli("order-show", "../../customer/v1/services", "--customer", "1-TEST", code=1)
        self.assertEqual(SEEN[-1][1], "/Ordering/v3/orderStatus/..%2F..%2Fcustomer%2Fv1%2Fservices")

    def test_orders_page_without_total(self):
        global NO_TOTAL
        NO_TOTAL = True
        try:
            out = self.run_cli("orders", "--customer", "1-TEST")
        finally:
            NO_TOTAL = False
        self.assertIn("250 orders for 1-TEST", out)
        self.assertEqual([s[3]["pageNumber"] for s in SEEN], [1, 2])

    def test_order_check_cli(self):
        nb = os.path.join(self.env["HOME"], "nb.json")
        with open(nb, "w", encoding="utf-8") as f:
            json.dump({"results": [{"cid": "BDJJ0001"}]}, f)
        csv_path = os.path.join(self.env["HOME"], "o.csv")
        out = self.run_cli("order-check", "--customer", "1-TEST", "--netbox", nb, "--csv", csv_path)
        self.assertIn("updated in the last 12 months: 5", out)
        self.assertIn("BILLING_BEFORE_COMPLETE (1)", out)
        self.assertIn("BILLING_NOT_IN_NETBOX (1)", out)
        self.assertIn("Wrote 2 rows", out)
        # Four of the five orders have no details (404): named on stderr, and the run still finishes.
        self.assertIn("Lumen on order 551000001: 404 Order not found", out)


class OrderRules(unittest.TestCase):
    NB = {lumen.circuit_key(c["cid"]): c for c in [
        {"cid": "449000111", "install_date": "2026-06-01", "status": {"value": "active"}},
        {"cid": "449000222", "install_date": None, "status": {"value": "active"}},
        {"cid": "449000333", "install_date": "2026-01-10", "status": {"value": "active"}},
    ]}

    def kinds(self, orders, netbox=NB):
        return sorted((f["finding"], f["serviceId"] or f["order"]) for f in lumen.order_findings(orders, netbox, TODAY))

    def test_rules(self):
        orders = [
            (summary("1", "In Progress", -5), {}),                                       # late
            (summary("2", "In Progress", 10), {}),                                       # due soon
            (summary("3", "In Progress", 60), {}),                                       # fine
            (summary("4", "Complete", -100), {"serviceOrderDetails": [
                so("Install", "449000111", "Completed", completeDate=-200, billStartDate=-198),   # all good
                so("Install", "449000222", "Completed", completeDate=-50, billStartDate=-50),     # no NetBox date
                so("Install", "449000333", "Completed", completeDate=-150, billStartDate=-150),   # dates differ
                so("Install", "449000444", "Completed", completeDate=-30, billStartDate=-35),     # early + not in NetBox
            ]}),
            (summary("5", "Complete", -20), {"serviceOrderDetails": [
                so("Disconnect", "449000111", "Completed", completeDate=-20),                       # no bill stop, active
                so("Disconnect", "449000999", "Completed", completeDate=-20, billStopDate=-20),     # clean
            ]}),
            (summary("6", "Canceled", -50), {}),                                         # cancelled: never late
        ]
        self.assertEqual(self.kinds(orders), sorted([
            ("LATE", "1"), ("DUE_SOON", "2"),
            ("NETBOX_NO_INSTALL_DATE", "449000222"), ("INSTALL_DATE_DIFFERS", "449000333"),
            ("BILLING_BEFORE_COMPLETE", "449000444"), ("BILLING_NOT_IN_NETBOX", "449000444"),
            ("DISCONNECT_STILL_BILLING", "449000111"), ("DISCONNECTED_ACTIVE_IN_NETBOX", "449000111"),
        ]))

    def test_disconnected_install_and_change_orders(self):
        orders = [
            (summary("8", "Complete", -300), {"serviceOrderDetails": [
                so("Install", "449000777", "Completed", completeDate=-300, billStartDate=-300)]}),
            (summary("9", "Complete", -60), {"serviceOrderDetails": [
                so("Disconnect", "449000777", "Completed", completeDate=-60, billStopDate=-60),
                so("Change", "449000111", "Completed", completeDate=-15, billStartDate=-900)]}),
        ]
        self.assertEqual(self.kinds(orders), [])  # gone from NetBox correctly; a Change isn't early billing

    def test_without_netbox_skips_netbox_rules(self):
        orders = [(summary("4", "Complete", -100), {"serviceOrderDetails": [
            so("Install", "449000444", "Completed", completeDate=-30, billStartDate=-35)]})]
        self.assertEqual(self.kinds(orders, None), [("BILLING_BEFORE_COMPLETE", "449000444")])

    def test_punctuation_variants_match_netbox(self):
        nb = {lumen.circuit_key("69/KJFS/111111//MS"): {"cid": "69/KJFS/111111//MS", "install_date": None}}
        orders = [(summary("7", "Complete", -10), {"serviceOrderDetails": [
            so("Install", "69.KJFS.111111..MS", "Completed", completeDate=-5, billStartDate=-5)]})]
        self.assertEqual(self.kinds(orders, nb), [("NETBOX_NO_INSTALL_DATE", "69.KJFS.111111..MS")])


class ReconRules(unittest.TestCase):
    """Synthetic BAN: a wave first billed with its partial install month, and a DIA + wave kept as one
    NetBox record."""
    WAVE, DIA, WAVE2 = "449000501", "449000601", "449000602"

    @staticmethod
    def line(sid, frm, to, amount, typ="MRC"):
        return {"billingServiceId": f"{sid}**SW", "productInstanceId": None, "invoiceGroupingId": sid,
                "chargeType": typ, "chargeDescription1": "Transport Connection 100GIG-E",
                "serviceLocationA": "1 Example Way, ST GEORGE, UT", "chargeFromDate": f"{frm}T00:00:01",
                "chargeToDate": f"{to}T00:00:01", "recordTypeIndicator": "DetailRecord",
                "charge": {"netAmount": amount}}

    def invoice(self, num, stmt):
        return {"invoiceNumber": num, "billingAccountNumber": "5-TEST",
                "documentSummaryDetails": [{"statementDate": f"{stmt}T00:00:00", "billCharges": {
                    "currentCharges": 0, "totalTaxAmt": 0, "totalAmountDue": 0, "amountPastDue": 0}}]}

    def run_recon(self, nb_cids, dec_extra=()):
        tmp = Path(tempfile.mkdtemp())
        svc = lambda sid: {"serviceId": sid, "status": "Active", "productSpecification": {"name": "Wavelength"},  # noqa: E731
                           "place": [{"fullAddress": "1 Example Way, ST GEORGE, UT"}]}
        (tmp / "inventory.json").write_text(json.dumps([svc(self.WAVE), svc(self.DIA), svc(self.WAVE2)]))
        (tmp / "invoices.json").write_text(json.dumps([self.invoice("900001", "2026-11-01"),
                                                       self.invoice("900002", "2026-12-01")]))
        # November: the wave's partial first month (Oct 6 - Nov 1) on top of November itself.
        nov = [self.line(self.WAVE, "2026-10-06", "2026-11-01", 1700.0), self.line(self.WAVE, "2026-11-01", "2026-12-01", 2000.0),
               self.line(self.DIA, "2026-11-01", "2026-12-01", 500.0), self.line(self.WAVE2, "2026-11-01", "2026-12-01", 300.0)]
        dec = [self.line(self.WAVE, "2026-12-01", "2027-01-01", 2000.0),
               self.line(self.DIA, "2026-12-01", "2027-01-01", 650.0), self.line(self.WAVE2, "2026-12-01", "2027-01-01", 300.0),
               *dec_extra]
        (tmp / "charges_900001.json").write_text(json.dumps([{"serviceLevelCharge": nov}]))
        (tmp / "charges_900002.json").write_text(json.dumps([{"serviceLevelCharge": dec}]))
        nb = tmp / "nb.json"
        nb.write_text(json.dumps({"results": [{"cid": c, "status": {"value": "active"}} for c in nb_cids]}))
        out = io.StringIO()
        args = argparse.Namespace(data=str(tmp), netbox=str(nb), intacct=None, ap_vendor=None, threshold=1.0, csv=None)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            lumen.cmd_recon(args)
        return out.getvalue()

    def test_first_bill_catch_up_is_not_a_price_change(self):
        out = self.run_recon([self.WAVE, f"{self.DIA}/{self.WAVE2}"])
        self.assertIn("MRC_CHANGED (1)", out)  # only the DIA's real increase, not the wave's catch-up
        self.assertNotIn(self.WAVE, out.split("MRC_CHANGED (1)")[1].split("\n\n")[0])
        self.assertRegex(out, rf"{self.DIA} .*was 500.00 a month")

    def test_netbox_record_with_two_ids_matches_both(self):
        out = self.run_recon([self.WAVE, f"{self.DIA}/{self.WAVE2}"])
        self.assertNotIn("NOT_IN_NETBOX", out)
        self.assertNotIn("NETBOX_ONLY", out)
        out = self.run_recon([self.WAVE, self.DIA])  # the wave really missing is still caught
        self.assertIn("NOT_IN_NETBOX (1)", out)
        self.assertIn(self.WAVE2, out.split("NOT_IN_NETBOX")[1])

    def test_billed_month_and_aliases(self):
        lines = lumen.bill_lines([{"serviceLevelCharge": [self.line(self.WAVE, "2026-10-06", "2026-11-01", 1.0),
                                                          self.line(self.WAVE, "2026-11-01", "2026-12-01", 2.0)]}])
        self.assertEqual(lumen.billed_month(lines), "2026-11")
        nb = {lumen.circuit_key("449000601/449000602"): {"cid": "449000601/449000602"}}
        aliases = lumen.netbox_aliases(nb)
        self.assertEqual(aliases["449000601"], aliases["449000602"])


    def test_regular_month_is_per_service(self):
        # Another service's next-month line and an undated line must not zero or skew the wave's rate.
        extra = [self.line("449999999", "2027-01-01", "2027-02-01", 10.0),  # unmatched, next month
                 {**self.line(self.WAVE, "2026-12-01", "2027-01-01", 0.0), "chargeFromDate": None}]
        out = self.run_recon([self.WAVE, f"{self.DIA}/{self.WAVE2}"], extra)
        self.assertIn("MRC_CHANGED (1)", out)
        lines = lumen.bill_lines([{"serviceLevelCharge": [
            self.line(self.WAVE, "2026-12-01", "2027-01-01", 2000.0),
            {**self.line(self.WAVE, "2026-12-01", "2027-01-01", 50.0), "chargeFromDate": None},
            self.line(self.DIA, "2027-01-01", "2027-02-01", 650.0)]}])
        reg = lumen.mrc_by_service(lines, {f"{self.WAVE}**SW": self.WAVE, f"{self.DIA}**SW": self.DIA}, regular=True)[0]
        self.assertEqual(reg, {self.WAVE: 2050.0, self.DIA: 650.0})

    def test_changed_amount_is_the_monthly_rate(self):
        # December raises the wave to 2100 and back-bills 1700: the row shows 2100, the 1700 goes in the note.
        out = self.run_recon([self.WAVE, f"{self.DIA}/{self.WAVE2}"],
                             [self.line(self.WAVE, "2026-12-01", "2027-01-01", 100.0),
                              self.line(self.WAVE, "2026-11-01", "2026-12-01", 1700.0)])
        self.assertRegex(out, rf"{self.WAVE} .*2,100\.00.*was 2000\.00 a month; invoice also carries 1700\.00")


class OrderDedupe(unittest.TestCase):
    def test_repeated_order_lines_reported_once(self):
        one = so("Install", "449000777", "Completed", completeDate=-30, billStartDate=-35)
        orders = [(summary("7", "Complete", -30), {"serviceOrderDetails": [one, dict(one)]}),
                  (summary("7", "Complete", -30), {"serviceOrderDetails": [one]})]
        found = lumen.order_findings(orders, {}, TODAY)
        self.assertEqual([f["finding"] for f in found], ["BILLING_BEFORE_COMPLETE", "BILLING_NOT_IN_NETBOX"])

    def test_service_orders_without_id_stay_apart(self):
        wave = {**so("Install", "", "In Progress", billStartDate=-5), "productName": "Wavelength"}
        dia = {**so("Install", "", "In Progress", billStartDate=-5), "productName": "Internet"}
        found = lumen.order_findings([(summary("8", "In Progress", 30), {"serviceOrderDetails": [wave, dia]})], None, TODAY)
        self.assertEqual(sorted(f["product"] for f in found if f["finding"] == "BILLING_BEFORE_COMPLETE"),
                         ["Internet", "Wavelength"])


class SharedNetboxRecord(unittest.TestCase):
    """A NetBox record holding a DIA and its wave: existence only for the second ID."""
    REC = {"cid": "449000601/449000602", "status": {"value": "active"}, "install_date": "2025-03-01"}

    def nb(self):
        loaded = {lumen.circuit_key(self.REC["cid"]): self.REC}
        return {alias: loaded[key] for alias, key in lumen.netbox_aliases(loaded).items()}

    def test_install_date_not_compared(self):
        inst = so("Install", "449000602", "Completed", completeDate=-30, billStartDate=-30)
        found = lumen.order_findings([(summary("9", "Complete", -30), {"serviceOrderDetails": [inst]})], self.nb(), TODAY)
        self.assertEqual([f["finding"] for f in found], [])

    def test_disconnect_says_split(self):
        disc = so("Disconnect", "449000602", "Completed", completeDate=-10, billStopDate=-10)
        found = lumen.order_findings([(summary("10", "Complete", -10), {"serviceOrderDetails": [disc]})], self.nb(), TODAY)
        self.assertEqual([f["finding"] for f in found], ["DISCONNECTED_ACTIVE_IN_NETBOX"])
        self.assertIn("split the record", found[0]["note"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
