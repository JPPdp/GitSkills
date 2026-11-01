"""Offline tests for nb_circuit_plan_apply.py: a fake NetBox, synthetic circuit IDs."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nb  # noqa: E402
import nb_circuit_plan_apply as app  # noqa: E402

BASE = "https://netbox.example.test"
MSG = {"changelog_message": "test reconcile"}


def _id(v):
    return v.get("id") if isinstance(v, dict) else v


class FakeNetBox:
    def __init__(self, circuits=(), accounts=(), terminations=()):
        self.circuits = {c["id"]: c for c in circuits}
        self.accounts = list(accounts)
        self.terminations = list(terminations)
        self.writes = []

    def call(self, url, method="GET", data=None):
        path, _, query = url[len(BASE):].partition("?")
        params = dict(urllib.parse.parse_qsl(query))
        if method != "GET":
            self.writes.append((method, path, data))
            return {"id": 900 + len(self.writes)}
        if path == "/api/circuits/provider-accounts/":
            return {"results": [x for x in self.accounts if x["account"] == params.get("account")
                                and ("provider_id" not in params or str(_id(x.get("provider"))) == params["provider_id"])]}
        if path.startswith("/api/circuits/circuits/") and path.rstrip("/").split("/")[-1].isdigit():
            return self.circuits[int(path.rstrip("/").split("/")[-1])]
        if path == "/api/circuits/circuits/":
            if "cid" in params:
                res = [c for c in self.circuits.values() if c["cid"] == params["cid"]]
            else:
                res = [c for c in self.circuits.values() if params.get("q", "") in c["cid"]]
            if "provider_id" in params:
                res = [c for c in res if str(_id(c.get("provider"))) == params["provider_id"]]
            return {"results": res}
        if path == "/api/circuits/circuit-terminations/":
            return {"results": [t for t in self.terminations
                                if str(t["circuit"]) == params.get("circuit_id") and t["term_side"] == params.get("term_side")]}
        raise AssertionError(f"unexpected GET {path}")


def run(plan, fake, *args):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(plan, f)
    out = io.StringIO()
    try:
        with mock.patch.object(nb, "use_instance", return_value=BASE), \
                mock.patch.object(nb, "call", side_effect=fake.call), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                app.main([f.name, *args])
                code = 0
            except SystemExit as e:
                code, out = 1, io.StringIO(out.getvalue() + str(e))
    finally:
        os.unlink(f.name)
    return code, out.getvalue()


class CircuitPlan(unittest.TestCase):
    def test_dry_run_writes_nothing_and_resolves_new_account(self):
        fake = FakeNetBox(circuits=[{"id": 7, "cid": "445550001", "provider_account": None, "install_date": None}])
        plan = {"instance": "iw", **MSG,
                "provider_accounts": [{"provider": 1, "account": "1-XXXXX", "name": "Carrier"}],
                "circuit_patches": [{"id": 7, "cid": "445550001",
                                     "data": {"provider_account": "@1-XXXXX", "install_date": "2024-01-15"}}],
                "circuits": [{"cid": "445550002", "provider": 1, "type": 1}],
                "terminations": [{"cid": "445550002", "term_side": "A", "site": 355}]}
        code, out = run(plan, fake)
        self.assertEqual(code, 0)
        self.assertEqual(fake.writes, [])
        self.assertIn("CREATE provider account 1-XXXXX", out)
        self.assertIn("'<new 1-XXXXX>'", out)
        self.assertIn("CREATE circuit 445550002", out)
        self.assertIn("CREATE termination 445550002 A at site 355", out)

    def test_patch_refuses_when_cid_differs(self):
        fake = FakeNetBox(circuits=[{"id": 7, "cid": "SOMETHING-ELSE"}])
        code, out = run({**MSG, "circuit_patches": [{"id": 7, "cid": "445550001", "data": {"commit_rate": 1}}]},
                        fake, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("REFUSE circuit 7", out)
        self.assertEqual(fake.writes, [])

    def test_new_circuit_refuses_on_same_serial_other_punctuation(self):
        fake = FakeNetBox(circuits=[{"id": 3, "cid": "69/KGFS/555001//MS"}])
        code, out = run({**MSG, "circuits": [{"cid": "69.KGFS.555001..MS", "provider": 1}]}, fake, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("same serial", out)
        self.assertEqual(fake.writes, [])

    def test_rerun_after_apply_is_all_skip(self):
        fake = FakeNetBox(circuits=[{"id": 7, "cid": "445550001", "provider_account": {"id": 4}},
                                    {"id": 8, "cid": "445550002", "provider": {"id": 1}}],
                          accounts=[{"id": 4, "account": "1-XXXXX", "provider": {"id": 1}}],
                          terminations=[{"id": 20, "circuit": 8, "term_side": "A"}])
        plan = {**MSG, "circuit_defaults": {"provider": 1},
                "provider_accounts": [{"provider": 1, "account": "1-XXXXX"}],
                "circuit_patches": [{"id": 7, "cid": "445550001", "data": {"provider_account": "@1-XXXXX"}}],
                "circuits": [{"cid": "445550002"}],
                "terminations": [{"cid": "445550002", "term_side": "A", "site": 355}]}
        code, out = run(plan, fake, "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(fake.writes, [])
        self.assertEqual(out.count("SKIP"), 4)

    def test_missing_changelog_message_refuses(self):
        fake = FakeNetBox()
        code, out = run({"circuits": [{"cid": "445550009", "provider": 1}]}, fake, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("changelog_message", out)
        self.assertEqual(fake.writes, [])

    def test_unlisted_account_is_looked_up_or_refused(self):
        circuit = {"id": 7, "cid": "445550001", "provider_account": None}
        plan = {**MSG, "circuit_patches": [{"id": 7, "cid": "445550001", "data": {"provider_account": "@1-YYYYY"}}]}
        fake = FakeNetBox(circuits=[dict(circuit)], accounts=[{"id": 4, "account": "1-YYYYY"}])
        code, out = run(plan, fake, "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(fake.writes[0][2]["provider_account"], 4)
        fake = FakeNetBox(circuits=[dict(circuit)])
        code, out = run(plan, fake, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("REFUSE @1-YYYYY", out)
        self.assertEqual(fake.writes, [])

    def test_same_cid_other_provider_refuses_not_skips(self):
        fake = FakeNetBox(circuits=[{"id": 5, "cid": "445550010", "provider": {"id": 2}}])
        code, out = run({**MSG, "circuits": [{"cid": "445550010", "provider": 1}],
                         "terminations": [{"cid": "445550010", "term_side": "A", "site": 9}]}, fake, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("same serial", out)
        self.assertEqual(fake.writes, [])

    def test_termination_ambiguous_cid_refuses(self):
        fake = FakeNetBox(circuits=[{"id": 5, "cid": "445550010", "provider": {"id": 2}},
                                    {"id": 6, "cid": "445550010", "provider": {"id": 1}}])
        code, out = run({**MSG, "terminations": [{"cid": "445550010", "term_side": "A", "site": 9}]}, fake, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("2 circuits have that cid", out)
        fake.writes.clear()
        code, out = run({**MSG, "circuit_defaults": {"provider": 1},
                         "terminations": [{"cid": "445550010", "term_side": "A", "site": 9}]}, fake, "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(fake.writes[0][2]["circuit"], 6)

    def test_termination_for_unknown_circuit_refuses_in_dry_run(self):
        fake = FakeNetBox()
        code, out = run({**MSG, "circuits": [{"cid": "445550011", "provider": 1}],
                         "terminations": [{"cid": "445559999", "term_side": "A", "site": 9}]}, fake)
        self.assertEqual(code, 1)
        self.assertIn("REFUSE termination 445559999", out)

    def test_mark_connected_follows_instance(self):
        for instance, expected in (("ffh", False), ("iw", True)):
            fake = FakeNetBox(circuits=[{"id": 8, "cid": "445550002"}])
            code, _ = run({"instance": instance, **MSG,
                           "terminations": [{"cid": "445550002", "term_side": "Z", "site": 3}]}, fake, "--apply")
            self.assertEqual(code, 0)
            self.assertIs(fake.writes[0][2]["mark_connected"], expected)

    def test_malformed_entry_refuses_before_writing(self):
        fake = FakeNetBox(circuits=[{"id": 8, "cid": "445550002"}])
        code, out = run({**MSG, "circuits": [{"cid": "445550012", "provider": 1}],
                         "terminations": [{"id": 8, "term_side": "A", "site": 3}]}, fake, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("terminations[0] is missing cid", out)
        self.assertEqual(fake.writes, [])

    def test_partial_custom_fields_match(self):
        fake = FakeNetBox(circuits=[{"id": 7, "cid": "445550001", "custom_fields": {"a": 1, "b": None}}])
        code, out = run({**MSG, "circuit_patches": [{"id": 7, "cid": "445550001",
                                                     "data": {"custom_fields": {"a": 1}}}]}, fake)
        self.assertIn("SKIP   circuit 7", out)

    def test_instance_conflict_refuses(self):
        code, out = run({"instance": "ffh"}, FakeNetBox(), "--instance", "iw")
        self.assertEqual(code, 1)
        self.assertIn("not running", out)


class TokenHint(unittest.TestCase):
    def test_allowed_ips(self):
        self.assertIn("Allowed IPs", nb._token_hint(403, "GET", '{"detail":"Source IP 192.0.2.7 is not permitted to authenticate using this token."}'))

    def test_read_only_token_on_write(self):
        self.assertIn("Write enabled", nb._token_hint(403, "POST", '{"detail":"You do not have permission to perform this action."}'))

    def test_no_hint_for_reads_or_other_codes(self):
        self.assertEqual(nb._token_hint(403, "GET", "You do not have permission to perform this action."), "")
        self.assertEqual(nb._token_hint(404, "POST", "not permitted to authenticate using this token"), "")


if __name__ == "__main__":
    unittest.main()
