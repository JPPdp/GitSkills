"""Run lumen.py's ticket and invoice-PDF commands against a local mock of Lumen's API
(Ticketing 4.0.5 and Customer Bill 2.0.11 shapes).

Synthetic data only, no credentials or network: python3 scripts/test_lumen_tickets.py
"""
import base64
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import shutil
import tempfile
import threading
import unittest
import unittest.mock
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

LUMEN = str(Path(__file__).with_name("lumen.py"))
SEEN = []  # (method, path, query, body)
AUTH_ON_PDF = []  # Authorization header seen on PDF downloads
TOKEN_AUTH = []  # Basic header on each token request (which key was used)
PDF = b"%PDF-1.4 synthetic invoice"

INVENTORY = [
    {"serviceId": "449000111", "parentServiceId": "449000111", "product": "Ethernet", "bandwidth": "10GIG",
     "aCity": "St George", "zCity": "Las Vegas"},
    {"serviceId": "69.KJFS.111111..MS", "parentServiceId": "69.KJFS.111111..MS", "product": "Wavelength",
     "bandwidth": "100GIG", "aCity": "St George", "zCity": "Salt Lake City"},
    {"serviceId": "449000999", "parentServiceId": "449000999", "product": "Ethernet", "bandwidth": "1GIG",
     "aCity": "Cedar City", "zCity": ""},
]
SUMMARY = [
    {"recordType": "ticket", "notificationType": "Customer Trouble", "identifier": "20000001",
     "createdTime": "2026-12-15T18:00:00Z", "serviceIdentifier": "449000111"},
    {"recordType": "ticket", "notificationType": "Customer Trouble", "identifier": "20000001",
     "createdTime": "2026-12-15T20:30:00Z", "serviceIdentifier": "449000111"},
    {"recordType": "ticket", "notificationType": "Customer Trouble", "identifier": "20000002-1",
     "createdTime": "2026-12-13T09:00:00Z", "serviceIdentifier": "449000999"},
    {"recordType": "ticket", "notificationType": "Customer Trouble", "identifier": "20000002-2",
     "createdTime": "2026-12-14T09:00:00Z", "serviceIdentifier": "449000999"},
    {"recordType": "ticket", "notificationType": "Potential Trouble", "identifier": "40000001",
     "createdTime": "2026-12-15T15:00:00Z", "serviceIdentifier": "449000111"},
    {"recordType": "change", "notificationType": "Scheduled Maintenance", "identifier": "SM-77-1",
     "createdTime": "2026-12-15T01:00:00Z"},
]
TICKET = {"ticket": "20000001", "ticketType": "Customer Trouble", "notificationType": "Ticket Updated",
          "serviceIdentifier": "449000111", "product": "Ethernet", "bandwidth": "10GIG", "symptom": "Line or Circuit Down",
          "milestone": "Repair", "ticketOpened": "2026-12-15T18:00:00Z", "nextUpdateTime": "2026-12-15T22:00:00Z",
          "nextUpdateComment": "None Planned", "aLocationName": "Synthetic POP A", "aLocationCity": "St George",
          "notesHistory": [
              {"noteDate": "2026-12-15T20:30:00Z", "noteContent": "Tech dispatched.", "noteSource": "Lumen"},
              {"noteDate": "2026-12-15T18:01:00Z", "noteContent": "Circuit down since 10:55.", "noteSource": "Customer"}]}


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
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        body = json.loads(raw) if raw and u.path != "/oauth/v2/token" else None
        SEEN.append((self.command, u.path, q, body))
        p = u.path
        if p.startswith("/docs/"):  # the short-lived invoice PDF link
            AUTH_ON_PDF.append(self.headers.get("Authorization"))
            b = PDF if p.endswith("700002.pdf") or p.endswith("700001.pdf") else b"<html>expired</html>"
            self.send_response(200)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            return self.wfile.write(b)
        if p == "/oauth/v2/token":
            TOKEN_AUTH.append(self.headers.get("Authorization"))
            return self._reply(200, {"access_token": "synthetic", "expires_in": "1799", "status": "approved"})
        if self.headers.get("Authorization") != "Bearer synthetic":
            return self._reply(401, {"error": "no token"})
        B = "/Billing/v2/CustomerBillManagement/customerBill"
        if p == B:
            return self._reply(200, [{"totalAvailableRecords": 3, "CustomerBillDetails": [
                {"invoiceNumber": n} for n in ("700001", "700002", "700003")]}])
        if p.startswith(B + "/"):
            num = p.rsplit("/", 1)[1]
            if num == "700404":
                return self._reply(404, {"error": "no such invoice"})
            port = self.server.server_port
            docs = [] if num == "700009" else [{"statementDate": f"2026-1{num[-1]}-01",
                                                "billDocument": f"http://127.0.0.1:{port}/docs/{num}.pdf"}]
            return self._reply(200, [{"CustomerBillDetails": [{"invoiceNumber": num, "documentSummaryDetails": docs}]}])
        T = "/ServiceAssurance/v4/Trouble"
        if p == f"{T}/ticketableInventory":
            page, size = int(q["pageNumber"]), 2  # force pagination: 2 per page regardless of pageSize
            rows = INVENTORY[(page - 1) * size: page * size]
            return self._reply(200, {"externalTicketableInventoryResponse": {
                "responseHeader": {"total": len(INVENTORY)}, "serviceInventory": rows}})
        if p == f"{T}/ticket/notifications":
            if q.get("serviceIdentifier") == "ERR":
                return self._reply(200, {"ExternalApiGetNotificationSummaryResponse": {
                    "dataException": [{"code": "400", "detail": "createdAfter is invalid"}]}})
            return self._reply(200, {"ExternalApiGetNotificationSummaryResponse": {
                "totalRecords": len(SUMMARY), "notificationSummary": SUMMARY if q["pageNumber"] == "1" else []}})
        if p == f"{T}/ticket/notifications/20000001":
            return self._reply(200, {"ExternalApiGetNotificationDetailResponse": {"ticket": TICKET}})
        if p.startswith(f"{T}/ticket/notifications/"):
            return self._reply(200, {"ExternalApiGetNotificationDetailResponse": {
                "dataException": [{"code": "404", "detail": "Not found"}]}})
        if p == f"{T}/ticket/metadata":
            return self._reply(200, {"ExternalApiGetMetaResponse": {
                "symptoms": [{"value": "Line or Circuit Down"}, {"value": "Errors or Bouncing"}],
                "requiredTags": [{"value": "localEquipmentValidated"}]}})
        if p == f"{T}/ticket":
            c = body["inboundTroubleTicketCreate"]
            if c["symptom"] == "Gateway504":
                return self._reply(504, {"fault": "gateway timeout"})
            if c["symptom"] == "Fault400":
                return self._reply(400, {"fault": {"faultstring": "policy"}})
            if c["symptom"] not in ("Line or Circuit Down", "Errors or Bouncing"):
                return self._reply(400, {"externalApiResponse": {"dataException": [
                    {"code": "400", "detail": "symptom is not valid for this service"}]}})
            return self._reply(200, {"externalApiResponse": {
                "ticket": None if q.get("validationOnly") == "true" else "20000009"}})
        if p.startswith(f"{T}/ticket/"):
            return self._reply(200, {"externalApiResponse": {}})
        return self._reply(404, {"error": "unknown path " + p})

    do_GET = do_POST = do_PUT = _handle


class TicketCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.home = tempfile.mkdtemp()
        # Never load a real ~/.config/infowest/.env: INFOWEST_ENV points at a file that doesn't exist, and
        # HOME/USERPROFILE at a temp dir (Windows uses USERPROFILE). SYSTEMROOT lets Python start on Windows.
        cls.env = {"PATH": os.environ["PATH"], "HOME": cls.home, "USERPROFILE": cls.home,
                   "INFOWEST_ENV": os.path.join(cls.home, "no-such.env"),
                   **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if "SYSTEMROOT" in os.environ else {}),
                   "LUMEN_BASE_URL": f"http://127.0.0.1:{cls.srv.server_port}",
                   "LUMEN_CLIENT_ID": "00000000-0000-0000-0000-000000000000", "LUMEN_CLIENT_SECRET": "synthetic",
                   "LUMEN_CONTACT_NAME": "NOC Test", "LUMEN_CONTACT_EMAIL": "noc@example.com",
                   "LUMEN_CONTACT_PHONE": "4355550100"}

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        shutil.rmtree(cls.home, ignore_errors=True)

    def run_cli(self, *args, env=None, code=0):
        SEEN.clear()
        r = subprocess.run([sys.executable, LUMEN, *args], capture_output=True, text=True, encoding="utf-8",
                           env=env or self.env)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def sandbox_env(self, **extra):
        # Production points at a closed port, so a run that used it would fail rather than pass.
        return {**self.env, "LUMEN_BASE_URL": "http://127.0.0.1:9", "LUMEN_CLIENT_ID": "prod-id",
                "LUMEN_CLIENT_SECRET": "prod-secret", **extra}

    def basic_ids(self):
        return [base64.b64decode(h.split()[1]).decode().split(":")[0] for h in TOKEN_AUTH]

    def test_sandbox_uses_only_the_sandbox_key(self):
        url = f"http://127.0.0.1:{self.srv.server_port}"
        for args, extra in ((("--sandbox", "token"), {}), (("token",), {"LUMEN_ENV": "Sandbox"})):
            TOKEN_AUTH.clear()
            out = self.run_cli(*args, env=self.sandbox_env(LUMEN_SANDBOX_CLIENT_ID="sbx-id",
                                                          LUMEN_SANDBOX_CLIENT_SECRET="sbx-secret",
                                                          LUMEN_SANDBOX_BASE_URL=url, **extra))
            self.assertIn(f"Lumen sandbox: {url}", out)
            self.assertEqual(self.basic_ids(), ["sbx-id"])

    def test_sandbox_without_sandbox_key_never_falls_back_to_production(self):
        TOKEN_AUTH.clear()
        out = self.run_cli("--sandbox", "token", env=self.sandbox_env(LUMEN_SANDBOX_BASE_URL=self.env["LUMEN_BASE_URL"]),
                           code=1)
        self.assertIn("LUMEN_SANDBOX_CLIENT_ID", out)
        self.assertEqual(TOKEN_AUTH, [])

    def test_unknown_lumen_env_refuses_instead_of_production(self):
        TOKEN_AUTH.clear()
        out = self.run_cli("token", env=self.sandbox_env(LUMEN_ENV="test", LUMEN_BASE_URL=self.env["LUMEN_BASE_URL"]),
                           code=1)
        self.assertIn("LUMEN_ENV='test'", out)
        self.assertEqual(TOKEN_AUTH, [])

    def test_sandbox_sa_key_is_not_the_production_one(self):
        spec = importlib.util.spec_from_file_location("lumen_sbx", LUMEN)
        mod = importlib.util.module_from_spec(spec)
        env = {"LUMEN_SA_CLIENT_ID": "prod-sa", "LUMEN_SA_CLIENT_SECRET": "x", "LUMEN_SANDBOX_CLIENT_ID": "sbx-id",
               "LUMEN_SANDBOX_CLIENT_SECRET": "y", "INFOWEST_ENV": self.env["INFOWEST_ENV"], "HOME": self.home}
        with unittest.mock.patch.dict(os.environ, env, clear=True):
            spec.loader.exec_module(mod)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(mod.select_env(True), "sandbox")
            self.assertNotIn("LUMEN_SA_CLIENT_ID", os.environ)
            self.assertEqual(os.environ["LUMEN_BASE_URL"], "https://api-test.lumen.com")
            self.assertEqual(os.environ["LUMEN_CLIENT_ID"], "sbx-id")

    def writes(self):
        return [s for s in SEEN if s[0] in ("POST", "PUT") and s[1] != "/oauth/v2/token"]

    def test_ticketable_paginates_and_matches_netbox(self):
        nb = os.path.join(self.home, "nb.json")
        with open(nb, "w", encoding="utf-8") as f:
            json.dump({"results": [{"cid": "69/KJFS/111111//MS"}, {"cid": "449000111"}, {"cid": "BDJJ0001"}]}, f)
        out = self.run_cli("ticketable", "--customer", "1-TEST", "--netbox", nb)
        self.assertIn("3 ticketable services", out)
        self.assertEqual([s[2]["pageNumber"] for s in SEEN if "ticketable" in s[1]], ["1", "2"])
        self.assertIn("NetBox: 69/KJFS/111111//MS", out)  # punctuation differs, same circuit
        self.assertRegex(out, r"449000999 .*NetBox: not found")
        self.assertIn("NetBox only (not ticketable under 1-TEST): BDJJ0001", out)

    def test_tickets_groups_and_includes_read(self):
        out = self.run_cli("tickets", "--since", "3")
        q = [s[2] for s in SEEN if s[1].endswith("/notifications")][0]
        self.assertEqual(q["includeReadNotifications"], "true")
        self.assertIn("createdAfter", q)
        self.assertIn("3 tickets with activity", out)
        self.assertRegex(out, r"20000002-2 .*\(2 updates\)")  # "-N" notifications of one ticket share a line
        self.assertNotIn("SM-77-1", out)
        first = [l for l in out.splitlines() if l.startswith("  ")][0]
        self.assertIn("20000001", first)  # most recent first
        self.assertIn("(2 updates)", first)
        self.assertIn("2026-12-15 13:30 MST", first)  # 20:30Z in Denver
        self.assertIn("SM-77-1", self.run_cli("tickets", "--changes"))
        out = self.run_cli("tickets", "--potential")
        self.assertIn("1 potential troubles", out)
        self.assertIn("40000001", out)
        self.assertNotIn("20000001", out)

    def test_ticket_show(self):
        out = self.run_cli("ticket-show", "20000001")
        self.assertIn("Symptom:       Line or Circuit Down", out)
        notes = [l for l in out.splitlines() if "[Lumen]" in l or "[Customer]" in l]
        self.assertEqual(len(notes), 2)
        self.assertIn("Circuit down", notes[0])  # sorted oldest first
        self.assertEqual(SEEN[-1][0], "GET")
        self.assertIn("Lumen on 99999999: 404 Not found", self.run_cli("ticket-show", "99999999", code=1))

    def test_metadata(self):
        out = self.run_cli("ticket-metadata", "449000111")
        self.assertIn("Line or Circuit Down; Errors or Bouncing", out)
        self.assertIn("Required:  localEquipmentValidated", out)
        req = self.writes()[0][3]["inboundTroubleTicketMetaData"]
        self.assertEqual(req["requestBy"]["email"], "noc@example.com")

    def test_open_validates_by_default(self):
        out = self.run_cli("ticket-open", "--service", "449000111", "--symptom", "Line or Circuit Down",
                           "--note", 'Down since 10:55.\nLight "low" on our side.', "--local-equipment-ok")
        (m, p, q, body), = self.writes()
        self.assertEqual((m, p, q["validationOnly"]), ("POST", "/ServiceAssurance/v4/Trouble/ticket", "true"))
        c = body["inboundTroubleTicketCreate"]
        self.assertEqual(c["parentServiceId"], "449000111")
        self.assertTrue(c["troubleTime"]["ongoing"])
        self.assertTrue(c["localEquipmentValidated"])
        self.assertEqual(c["note"], 'Down since 10:55.\nLight "low" on our side.')
        self.assertIn("nothing was changed", out)

    def test_open_submit(self):
        out = self.run_cli("ticket-open", "--service", "449000111", "--symptom", "Line or Circuit Down",
                           "--note", "x", "--submit")
        self.assertEqual(self.writes()[0][2]["validationOnly"], "false")
        self.assertIn("ticket 20000009", out)

    def test_open_rejected_exits_1(self):
        out = self.run_cli("ticket-open", "--service", "449000111", "--symptom", "Bad", "--note", "x", code=1)
        self.assertIn("symptom is not valid", out)

    def test_note_close_and_escalate(self):
        self.run_cli("ticket-note", "20000001", "--note", "Still down", "--close")
        (m, p, q, body), = self.writes()
        self.assertEqual((m, p, q["validationOnly"]), ("PUT", "/ServiceAssurance/v4/Trouble/ticket/20000001", "true"))
        self.assertEqual(body["inboundTroubleTicketUpdate"]["ticketClose"], {"closeImmediately": True})
        self.assertEqual(body["inboundTroubleTicketUpdate"]["updatedBy"]["countryCode"], "001")
        self.run_cli("ticket-escalate", "20000001", "--reason", "No update in 2 hours", "--callback", "--submit")
        (m, p, q, body), = self.writes()
        self.assertEqual((p, q["validationOnly"]), ("/ServiceAssurance/v4/Trouble/ticket/20000001/escalate", "false"))
        e = body["inboundTroubleTicketEscalate"]
        self.assertTrue(e["callbackRequested"])
        self.assertEqual(e["callbackContact"]["name"], "NOC Test")

    def test_dismiss_and_convert_send_nothing_without_submit(self):
        out = self.run_cli("ticket-dismiss", "40000001", "--note", "Clean on our side")
        self.assertIn("nothing sent", out)
        self.assertEqual(self.writes(), [])
        self.run_cli("ticket-dismiss", "40000001", "--note", "Clean on our side", "--submit")
        (m, p, q, body), = self.writes()
        self.assertEqual((m, p, q), ("PUT", "/ServiceAssurance/v4/Trouble/ticket/40000001/dismiss", {}))
        self.assertEqual(body["inboundPotentialTroubleDismiss"]["requestBy"]["name"], "NOC Test")
        out = self.run_cli("ticket-convert", "40000001", "--service", "449000111", "--symptom", "Errors or Bouncing",
                           "--note", "Errors confirmed")
        self.assertEqual(self.writes(), [])
        self.assertIn('"parentServiceId": "449000111"', out)
        self.run_cli("ticket-convert", "40000001", "--service", "449000111", "--symptom", "Errors or Bouncing",
                     "--note", "Errors confirmed", "--local-equipment-ok", "--submit")
        (m, p, q, body), = self.writes()
        self.assertEqual(p, "/ServiceAssurance/v4/Trouble/ticket/40000001/convertToCustomerTrouble")
        c = body["inboundConvertPotentialTroubleToCustomerTrouble"]
        self.assertEqual((c["symptom"], c["localEquipmentValidated"]), ("Errors or Bouncing", True))

    def test_invoice_pdf(self):
        out_dir = os.path.join(self.home, "pdfs")
        AUTH_ON_PDF.clear()
        out = self.run_cli("invoice-pdf", "--ban", "5-TESTBAN", "--months", "2", "--out", out_dir, code=1)
        self.assertEqual(sorted(os.listdir(out_dir)),
                         ["lumen_5-TESTBAN_2026-11-01_700001.pdf", "lumen_5-TESTBAN_2026-12-01_700002.pdf"])
        with open(os.path.join(out_dir, "lumen_5-TESTBAN_2026-12-01_700002.pdf"), "rb") as f:
            self.assertEqual(f.read(), PDF)
        self.assertIn("700003: download failed: not a PDF", out)
        self.assertIn("2 saved, 0 already there, 1 failed", out)
        self.assertEqual(set(AUTH_ON_PDF), {None})  # our token never goes to a non-Lumen host
        self.assertEqual([s[3] for s in SEEN if s[1].endswith("/700002")], [None])
        hdr_q = [s[2] for s in SEEN if s[1].endswith("/customerBill/700002")][0]
        self.assertEqual(hdr_q["billingAccountNumber"], "5-TESTBAN")
        out = self.run_cli("invoice-pdf", "--ban", "5-TESTBAN", "--invoice", "700001", "700009", "--out", out_dir,
                           code=1)
        self.assertIn("700001: already saved", out)
        self.assertIn("700009: Lumen returned no PDF link", out)
        # One bad invoice doesn't stop the batch: the rest are still tried and the totals printed.
        out = self.run_cli("invoice-pdf", "--ban", "5-TESTBAN", "--invoice", "700404", "700001", "--out", out_dir,
                           code=1)
        self.assertIn("700404: invoice lookup failed", out)
        self.assertIn("700001: already saved", out)
        self.assertIn("0 saved, 1 already there, 1 failed", out)
        out = self.run_cli("invoice-pdf", "--ban", "5-TESTBAN", "--invoice", "../700001", "--out", out_dir, code=1)
        self.assertIn("not an invoice number", out)

    def test_missing_contact(self):
        env = {k: v for k, v in self.env.items() if not k.startswith("LUMEN_CONTACT")}
        out = self.run_cli("ticket-note", "20000001", "--note", "x", env=env, code=1)
        self.assertIn("missing name, email, phone", out)
        self.assertEqual(self.writes(), [])

    def test_ticket_id_with_slash_refused(self):
        # dismiss and convertToCustomerTrouble ignore validationOnly: a "/" must never reach the URL.
        for bad in ("20000001/dismiss", "../ticket/20000001", "20000001%2Fdismiss", ""):
            out = self.run_cli("ticket-note", bad, "--note", "x", code=1)
            self.assertIn("Not a Lumen ticket ID", out)
            self.assertEqual(self.writes(), [])
        for cmd in (["ticket-dismiss", "1/../20000001", "--note", "x", "--submit"],
                    ["ticket-convert", "1/../20000001", "--service", "449000111", "--symptom", "x", "--note", "x",
                     "--submit"]):
            self.assertIn("Not a Lumen ticket ID", self.run_cli(*cmd, code=1))
            self.assertEqual(self.writes(), [])
        self.run_cli("ticket-show", "20000001/x", code=1)
        self.assertEqual([s for s in SEEN if "notifications" in s[1]], [])

    def test_write_not_retried_on_5xx(self):
        out = self.run_cli("ticket-open", "--service", "449000111", "--symptom", "Gateway504", "--note", "x",
                           "--submit", code=1)
        self.assertEqual(len(self.writes()), 1)
        self.assertIn("Not retried", out)

    def test_400_without_dataexception_is_rejection(self):
        out = self.run_cli("ticket-open", "--service", "449000111", "--symptom", "Fault400", "--note", "x",
                           "--submit", code=1)
        self.assertIn("HTTP 400", out)
        self.assertNotIn("done", out)

    def test_list_error_exits_1(self):
        out = self.run_cli("tickets", "--service", "ERR", code=1)
        self.assertIn("createdAfter is invalid", out)
        self.assertNotIn("tickets with activity", out)


class PdfRedirect(unittest.TestCase):
    def test_token_dropped_when_redirect_leaves_lumen(self):
        import importlib.util
        import urllib.request
        spec = importlib.util.spec_from_file_location("lumen_mod", LUMEN)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.assertTrue(m._lumen_host("https://docs.lumen.com/x.pdf"))
        self.assertFalse(m._lumen_host("http://docs.lumen.com/x.pdf"))  # never over plain http
        self.assertFalse(m._lumen_host("https://lumen.com.example.net/x.pdf"))
        h = m._DropAuthOffLumen()
        req = urllib.request.Request("https://docs.lumen.com/x.pdf", headers={"Authorization": "Bearer synthetic"})
        off = h.redirect_request(req, None, 302, "Found", {}, "https://bucket.storage.example/x.pdf?sig=1")
        self.assertFalse(off.has_header("Authorization"))
        on = h.redirect_request(req, None, 302, "Found", {}, "https://cdn.lumen.com/x.pdf")
        self.assertEqual(on.get_header("Authorization"), "Bearer synthetic")


class LocalTime(unittest.TestCase):
    def test_fallback_matches_tz_database(self):
        sys.path.insert(0, str(Path(LUMEN).parent))
        import lumen
        from datetime import datetime, timedelta, timezone
        from zoneinfo import ZoneInfo
        try:
            den = ZoneInfo("America/Denver")
        except Exception:
            self.skipTest("no tz database here")
        t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        while t.year < 2028:  # every hour across two years, both DST edges included
            off, name = lumen._denver_offset(t)
            self.assertEqual((off, name), (t.astimezone(den).utcoffset(), t.astimezone(den).tzname()), t)
            t += timedelta(hours=1)


if __name__ == "__main__":
    unittest.main(verbosity=1)
