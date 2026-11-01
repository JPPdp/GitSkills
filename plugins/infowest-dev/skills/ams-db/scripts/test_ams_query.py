"""Offline tests for ams_query's redaction. Stdlib only; synthetic values, no database.

Run from this directory: python3 -m unittest test_ams_query -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ams_query as aq  # noqa: E402

LOG = (
    '2021-09-17 06:15:22 -0600: UPDATE/CHANGE Frequency from "NULL" to "5190.0"\n'
    '2021-09-17 06:15:22 -0600: UPDATE/CHANGE SNMP read/write community from "oldRW" to "newRW"\n'
    '2021-09-17 06:15:22 -0600: UPDATE/CHANGE SNMP read-only community from "oldRO" to "newRO"\n'
    '2024-06-27 05:21:10 -0600: UPDATE/CHANGE frequency from 5265 to "5570"\n'
    '2025-01-01 00:00:00 -0700: UPDATE/CHANGE Admin password from "pw1" to "pw2"'
)


class ChangeLogRedaction(unittest.TestCase):
    def test_masks_credential_lines_only(self):
        out = aq.redact(["history"], [(LOG,)])[0][0]
        for secret in ("oldRW", "newRW", "oldRO", "newRO", "pw1", "pw2"):
            self.assertNotIn(secret, out)
        self.assertIn('Frequency from "NULL" to "5190.0"', out)
        self.assertIn('frequency from 5265 to "5570"', out)
        self.assertEqual(out.count("***REDACTED***"), 6)
        self.assertEqual(len(out.splitlines()), 5)

    def test_alias_does_not_bypass(self):
        out = aq.redact(["h", "id"], [(LOG, 7)])[0]
        self.assertNotIn("newRO", out[0])
        self.assertEqual(out[1], 7)

    def test_other_text_untouched(self):
        text = "Updating userID:nil=>'someone_pass@example.net'"
        self.assertEqual(aq.redact(["history"], [(text,)])[0][0], text)

    def test_snake_case_labels(self):
        for label in ("wpa_key", "admin_pin", "key_id"):
            line = f'x: UPDATE/CHANGE {label} from "a1" to "b1"'
            out = aq.redact(["h"], [(line,)])[0][0]
            self.assertNotIn("a1", out, label)
            self.assertNotIn("b1", out, label)
        for label in ("ping_target", "keyframe"):
            line = f'x: UPDATE/CHANGE {label} from "a1" to "b1"'
            self.assertEqual(aq.redact(["h"], [(line,)])[0][0], line)

    def test_multiline_value(self):
        text = ('x: UPDATE/CHANGE SNMP community from "mu\nlti" to "b5"\n'
                'y: UPDATE/CHANGE Frequency from "1" to "2"')
        out = aq.redact(["h"], [(text,)])[0][0]
        self.assertNotIn("lti", out)
        self.assertNotIn("b5", out)
        self.assertIn('Frequency from "1" to "2"', out)

    def test_bytes_cell(self):
        blob = b'x: UPDATE/CHANGE SNMP community from "bb" to "cc"'
        out = aq.redact(["h"], [(blob,)])[0][0]
        self.assertNotIn("bb", out)
        self.assertNotIn("cc", out)
        self.assertEqual(aq.redact(["h"], [(b"\x00\x01",)])[0][0], b"\x00\x01")

    def test_column_redaction_still_applies(self):
        self.assertEqual(aq.redact(["snmp_ro"], [("x",)])[0][0], "***REDACTED***")


if __name__ == "__main__":
    unittest.main()
