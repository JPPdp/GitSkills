#!/usr/bin/env python3
"""Build Google Workspace bulk-user CSVs for infowest.team from BambooHR data.

Works on local files only: Google's bulk CSV (Admin console > Users > Download users / the
upload template) and an employee-dataset JSON export from the bamboohr-api skill. Nothing is
sent anywhere; the operator uploads the output in the Admin console.

  enrich SRC DST     fill empty profile fields (ID, type, title, department, manager, phone)
  missing            active BambooHR employees with no Google account (who also need Authentik)
  new-rows DST       append create rows for BambooHR employees, by infowest.com email (skips existing)

Produce the BambooHR export with (field names are dataset names, not employee-record names):
  bamboohr.py --json dataset employee --filter "status eq 'Active'" \\
    --fields employeeNumber,firstName,preferredName,lastName,email,jobInformationJobTitle,\\
jobInformationDepartment,supervisorEmail,employmentStatus,workPhone,workPhoneExt,status > bamboo.json
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import secrets
import string
import sys
from typing import Any

SSO_DOMAIN = "infowest.com"     # Authentik authenticates as user@infowest.com ...
GOOGLE_DOMAIN = "infowest.team"  # ... and the login is rewritten to user@infowest.team
OFFICE = "4356740165"            # main line; staff without a known direct number get it as a placeholder

HEADER = [
    "First Name [Required]", "Last Name [Required]", "Email Address [Required]", "Password [Required]",
    "Password Hash Function [UPLOAD ONLY]", "Org Unit Path [Required]", "New Primary Email [UPLOAD ONLY]",
    "Recovery Email", "Home Secondary Email", "Work Secondary Email",
    "Recovery Phone [MUST BE IN THE E.164 FORMAT]", "Work Phone", "Home Phone", "Mobile Phone",
    "Work Address", "Home Address", "Employee ID", "Employee Type", "Employee Title", "Manager Email",
    "Department", "Cost Center", "Building ID", "Floor Name", "Floor Section",
    "Change Password at Next Sign-In", "New Status [UPLOAD ONLY]", "Advanced Protection Program enrollment",
]
EMAIL = "Email Address [Required]"
PASSWORD = "Password [Required]"


def warn(msg: str) -> None:
    print(msg, file=sys.stderr)


def digits(s: str | None) -> str:
    return re.sub(r"\D", "", s or "")


def local(email: str) -> str:
    return email.split("@")[0].lower()


def work_phone(raw: str | None) -> str:
    """BambooHR's free-text phone as InfoWest writes it: 435-674-0165 x2500."""
    if re.fullmatch(r"\s*(?:ext\.?|x)?\s*:?\s*\d{2,5}\s*", raw or "", re.I):
        # A bare extension is on the main line.
        raw = f"{OFFICE} x{digits(raw)}"
    m = re.match(r"^\D*(\d{3})\D*(\d{3})\D*(\d{4})\D*?(?:(?:ext\.?|x)\s*:?\s*(\d{2,5}))?\s*$", raw or "", re.I)
    if not m:
        return (raw or "").strip()
    return f"{m[1]}-{m[2]}-{m[3]}" + (f" x{m[4]}" if m[4] else "")


def load_bamboo(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    rows = d if isinstance(d, list) else d.get("data", [])
    return [e for e in rows if (e.get("status") or "Active") == "Active"]


def read_csv(path: str) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        return list(rd.fieldnames or HEADER), list(rd)


def write_csv(path: str, fields: list[str], rows: list[dict[str, str]]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


class Matcher:
    def __init__(self, bamboo: list[dict[str, Any]]):
        self.bamboo = bamboo
        # BambooHR keeps whatever case HR typed, so every email join is case-insensitive.
        self.by_email = {(e.get("email") or "").lower(): e for e in bamboo if e.get("email")}

    def match(self, r: dict[str, str]) -> dict[str, Any] | None:
        g = r[EMAIL].lower()
        for c in (r.get("Recovery Email"), r.get("Work Secondary Email"), f"{local(g)}@{SSO_DOMAIN}"):
            if c and c.lower() in self.by_email:
                return self.by_email[c.lower()]
        fn, ln = r["First Name [Required]"].lower(), r["Last Name [Required]"].lower()
        hits = [e for e in self.bamboo if (e.get("lastName") or "").lower() == ln
                and fn in ((e.get("firstName") or "").lower(), (e.get("preferredName") or "").lower())]
        return hits[0] if len(hits) == 1 else None

    def google_accounts(self, paths: list[str]) -> dict[str, str]:
        """BambooHR work email -> the Google account that person actually has."""
        out: dict[str, str] = {}
        for p in paths:
            for r in read_csv(p)[1]:
                e = self.match(r)
                if e and e.get("email"):
                    out[e["email"].lower()] = r[EMAIL].lower()
        return out


def cmd_enrich(a: argparse.Namespace) -> None:
    m = Matcher(load_bamboo(a.bamboo))
    renames = dict(x.lower().split("=", 1) for x in a.rename)
    team_of = {k: renames.get(v, v) for k, v in m.google_accounts([a.src, *a.accounts]).items()}
    fields, rows = read_csv(a.src)
    keep, filled = [], 0
    for r in rows:
        r[EMAIL] = renames.get(r[EMAIL].lower(), r[EMAIL])
        if a.update and not r[PASSWORD].strip():
            # Bulk update rejects a blank password; the export's mask keeps the current one.
            r[PASSWORD] = "****"
        e = m.match(r)
        if not e:
            warn(f"no active BambooHR match{', row dropped' if a.update else ''}: {r[EMAIL]}")
            if not a.update:
                keep.append(r)
            continue
        keep.append(r)
        if e.get("email") and local(e["email"]) != local(r[EMAIL]):
            warn(f"SSO mismatch: {r[EMAIL]} vs BambooHR {e['email']} (local parts must match)")
        sup = (e.get("supervisorEmail") or "").lower()
        mgr = team_of.get(sup, "")
        if sup and not mgr:
            warn(f"manager has no Google account, left blank: {r[EMAIL]} -> {sup}")
        new = {
            "Employee ID": e.get("employeeNumber") or "",
            "Employee Type": " ".join((e.get("employmentStatus") or "").split()),
            "Employee Title": e.get("jobInformationJobTitle") or "",
            "Department": e.get("jobInformationDepartment") or "",
            "Manager Email": mgr,
            # workPhoneExt is the whole "number ext NNNN" string, not the bare extension.
            "Work Phone": work_phone(e.get("workPhoneExt") or e.get("workPhone")),
        }
        if digits(r.get("Work Phone")) == OFFICE and digits(new["Work Phone"]) not in ("", OFFICE):
            r["Work Phone"] = ""
        for k, v in new.items():
            if v and k in r and not (r[k] or "").strip():
                r[k] = str(v)
                filled += 1
    write_csv(a.dst, fields, keep)
    warn(f"{a.dst}: {len(keep)} rows, {filled} fields filled")


def cmd_missing(a: argparse.Namespace) -> None:
    bamboo = load_bamboo(a.bamboo)
    m = Matcher(bamboo)
    matched = m.google_accounts(a.accounts)
    have = {local(e) for e in matched}
    for p in a.accounts:
        have |= {local(r[EMAIL]) for r in read_csv(p)[1]}
    rows = []
    for e in sorted(bamboo, key=lambda e: (e.get("jobInformationDepartment") or "", e.get("lastName") or "")):
        em = (e.get("email") or "").lower()
        name = f"{e.get('preferredName') or e.get('firstName')} {e.get('lastName')}"
        if em in matched:
            continue
        if not em.endswith("@" + SSO_DOMAIN):
            warn(f"no {SSO_DOMAIN} email, can't get an account: {name} ({em or 'blank'})")
            continue
        if local(em) in have:
            continue
        if a.exclude_type and " ".join((e.get("employmentStatus") or "").split()) in a.exclude_type:
            continue
        rows.append({"First Name": e.get("preferredName") or e.get("firstName"), "Last Name": e.get("lastName"),
                     "Email (SSO)": em, "Google Account": f"{local(em)}@{GOOGLE_DOMAIN}",
                     "Department": e.get("jobInformationDepartment"), "Title": e.get("jobInformationJobTitle"),
                     "Employee Type": " ".join((e.get("employmentStatus") or "").split())})
    w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]) if rows else ["Email (SSO)"], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    warn(f"{len(rows)} active employees with no Google account")


def cmd_new_rows(a: argparse.Namespace) -> None:
    by_email = Matcher(load_bamboo(a.bamboo)).by_email
    try:
        fields, rows = read_csv(a.dst)
    except FileNotFoundError:
        fields, rows = HEADER, []
    alnum = string.ascii_letters + string.digits
    alphabet = alnum + "!@#$%^&*?_-+="
    have = {r[EMAIL].strip().lower() for r in rows}
    for em in a.emails:
        e = by_email.get(em.lower())
        if not e:
            warn(f"not an active BambooHR work email, skipped: {em}")
            continue
        if not em.lower().endswith("@" + SSO_DOMAIN):
            warn(f"no {SSO_DOMAIN} email, so no SSO identity; skipped: {em}")
            continue
        team = f"{local(em)}@{GOOGLE_DOMAIN}"
        if team in have:
            warn(f"already in {a.dst}, skipped: {team}")
            continue
        have.add(team)
        r = dict.fromkeys(fields, "")
        r.update({
            "First Name [Required]": e.get("preferredName") or e.get("firstName") or "",
            "Last Name [Required]": e.get("lastName") or "",
            EMAIL: team,
            # A leading = + - @ reads as a formula if the operator opens the CSV in Sheets/Excel.
            PASSWORD: secrets.choice(alnum) + "".join(secrets.choice(alphabet) for _ in range(19)),
            "Org Unit Path [Required]": "/",
            "Recovery Email": em.lower(),
            "Change Password at Next Sign-In": "True",
        })
        rows.append(r)
        warn(f"added {r[EMAIL]}")
    write_csv(a.dst, fields, rows)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("enrich", help="fill empty profile fields from BambooHR")
    s.add_argument("src")
    s.add_argument("dst")
    s.add_argument("--bamboo", required=True, help="employee dataset JSON from bamboohr.py")
    s.add_argument("--accounts", nargs="*", default=[],
                   help="other Google CSVs (export, other import lists) used to resolve managers")
    s.add_argument("--update", action="store_true",
                   help="SRC is an export of existing users: keep **** passwords, drop unmatched rows")
    s.add_argument("--rename", action="append", default=[], metavar="OLD=NEW",
                   help="account renamed in the Admin console before this upload")
    s.set_defaults(fn=cmd_enrich)

    s = sub.add_parser("missing", help="active employees with no Google account, as CSV on stdout")
    s.add_argument("--bamboo", required=True)
    s.add_argument("--accounts", nargs="+", required=True)
    s.add_argument("--exclude-type", action="append", default=[], help='e.g. "Contractor"')
    s.set_defaults(fn=cmd_missing)

    s = sub.add_parser("new-rows", help="append create rows (random password, reset at sign-in)")
    s.add_argument("dst")
    s.add_argument("emails", nargs="+", help=f"BambooHR work emails (@{SSO_DOMAIN})")
    s.add_argument("--bamboo", required=True)
    s.set_defaults(fn=cmd_new_rows)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
