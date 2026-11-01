#!/usr/bin/env python3
"""Lumen DevCenter API CLI: token check, raw GET, circuit inventory vs bill reconciliation,
trouble tickets, order tracking, and Icinga downtime for Lumen maintenance.

Stdlib only. Uses these Lumen DevCenter API products:
  * Service Inventory  GET /customer/v1/services[/details]        (Business Management key)
  * Customer Bill      GET /Billing/v2/CustomerBillManagement/...  (Business Management key)
  * Ticketing          /ServiceAssurance/v4/Trouble/...            (Service Assurance key)
  * Order Status       /Ordering/v3/orderStatus[/{order}]          (Business Management key)

Credentials come from the environment or ~/.config/infowest/.env, never the command line:
  LUMEN_CLIENT_ID, LUMEN_CLIENT_SECRET   (from connect.lumen.com/enterprise/apikeys)
  LUMEN_BASE_URL                         (default https://api.lumen.com; sandbox https://api-test.lumen.com)
  LUMEN_SA_CLIENT_ID, LUMEN_SA_CLIENT_SECRET
                                         (optional: a separate Service Assurance key for the ticket
                                         commands; without them those use LUMEN_CLIENT_ID/SECRET)
  LUMEN_CONTACT_NAME, LUMEN_CONTACT_EMAIL, LUMEN_CONTACT_PHONE
                                         (who Lumen calls back on tickets; --contact-* flags override)
  LUMEN_SANDBOX_CLIENT_ID, LUMEN_SANDBOX_CLIENT_SECRET [, LUMEN_SANDBOX_SA_CLIENT_ID/SECRET,
  LUMEN_SANDBOX_BASE_URL]                (the Sandbox key, used only with --sandbox or LUMEN_ENV=sandbox;
                                         base URL defaults to https://api-test.lumen.com)

Usage:
  lumen.py token                                   # check the key works (prints products, not the token)
  lumen.py get PATH [--param k=v ...] [--header k=v ...]
  lumen.py pull   --customer 1-ABCDE --ban 5-XXXXXXX [--months 3] [--details] --out DIR
  lumen.py recon  --data DIR [--intacct ap.json --ap-vendor FFSGV000422] [--netbox circuits.json] [--csv report.csv]

  lumen.py ticketable --customer 1-ABCDE [--netbox circuits.json]   # circuits Lumen takes tickets on
  lumen.py tickets [--since 7] [--service ID] [--details]           # recent ticket activity, one line per ticket
  lumen.py ticket-show TICKET                                       # status and full note history
  lumen.py ticket-metadata SERVICE                                  # symptoms and fields a new ticket needs
  lumen.py ticket-open --service ID --symptom "Line or Circuit Down" --note "..." [--submit]
  lumen.py ticket-note TICKET --note "..." [--submit]
  lumen.py ticket-escalate TICKET --reason "..." [--callback] [--submit]
  lumen.py tickets --potential                                      # problems Lumen detected on our circuits
  lumen.py ticket-dismiss TICKET --note "..." [--submit]            # potential trouble: not a problem
  lumen.py ticket-convert TICKET --service ID --symptom "..." --note "..." [--submit]
  lumen.py invoice-pdf --ban 5-XXXXXXX (--invoice N ... | --months 3) --out DIR
  lumen.py orders --customer 1-ABCDE [--status "In Progress"] [--since 90]   # order list
  lumen.py order-show ORDER --customer 1-ABCDE                               # dates, milestones, notes
  lumen.py order-check --customer 1-ABCDE [--months 12] [--netbox circuits.json] [--csv out.csv]
  lumen.py maint-silence --payload maint.json --author LOGIN [--yes]     # Icinga downtime for a maintenance
  lumen.py maint-silence --id ID --circuit CID --start ISO --end ISO [--start .. --end ..] --author LOGIN [--yes]
  lumen.py maint-silence --id ID --cancel --author LOGIN [--yes]
  lumen.py ticket-draft (--circuit CID | --device HOST --interface IF) [--validate]   # never submits
  lumen.py utilization --costs costs.csv [--circuit CID ...] [--since 30d] [--csv out.csv]
  lumen.py circuit-audit [--netbox circuits.json] [--bills costs.csv] [--csv findings.csv]
  lumen.py drift --state DIR [--netbox circuits.json] [--bills billed.csv] [--costs costs.csv]

Ticket writes are validated by Lumen without being applied (validationOnly=true) unless --submit is
given. --submit opens or changes a real ticket at Lumen, so get the go-ahead first. Lumen has no
validation-only mode for dismiss and convert, so without --submit those only print the request.

`pull` writes raw JSON (inventory.json, invoices.json, charges_<invoice>.json) to DIR so
`recon` can run offline and re-run without hitting Lumen. Point `recon` at a folder of
synthetic fixtures to test without credentials.

`maint-silence` needs the librenms-api and icinga-api skills (same plugin) and their credentials. It
finds the router interfaces that carry each circuit from the Oxidized config backups (interface
descriptions name the circuit; LibreNMS's ifAlias cuts them at 64 characters), matches Icinga
services on those routers by interface name or circuit ID, and schedules a fixed downtime over each
window. Dry run unless --yes; downtimes are tagged [lumen-maint-ID] so a reschedule or cancel
replaces or removes exactly those.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import csv
import http.client
import io
import json
import os
import re
import shlex
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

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

SANDBOX_URL = "https://api-test.lumen.com"
ENV_KEYS = ("CLIENT_ID", "CLIENT_SECRET", "SA_CLIENT_ID", "SA_CLIENT_SECRET", "BASE_URL")


def select_env(sandbox: bool = False) -> str:
    """Point the LUMEN_* settings at the Sandbox key when asked (--sandbox or LUMEN_ENV=sandbox).

    Lumen issues Sandbox and Production keys separately, and each works only on its own host. In
    sandbox mode the production values are dropped first, so a production secret is never sent to
    api-test.lumen.com and a sandbox run can't fall back to production. Only the Lumen key and host
    change: Icinga, LibreNMS, Kentik and NetBox, reached through sibling CLIs, stay production."""
    asked = os.environ.get("LUMEN_ENV", "").strip().lower()
    if asked not in ("", "production", "sandbox"):
        # A typo must not quietly mean production.
        sys.exit(f"LUMEN_ENV={asked!r}: use 'sandbox' or 'production' (or leave it unset).")
    env = "sandbox" if sandbox or asked == "sandbox" else "production"
    if env == "sandbox":
        for k in ENV_KEYS:
            os.environ.pop(f"LUMEN_{k}", None)
            v = os.environ.get(f"LUMEN_SANDBOX_{k}")
            if v:
                os.environ[f"LUMEN_{k}"] = v
        os.environ.setdefault("LUMEN_BASE_URL", SANDBOX_URL)
        if not (os.environ.get("LUMEN_CLIENT_ID") and os.environ.get("LUMEN_CLIENT_SECRET")):
            sys.exit("Sandbox mode, but LUMEN_SANDBOX_CLIENT_ID / LUMEN_SANDBOX_CLIENT_SECRET are not set "
                     "(add the Sandbox key to ~/.config/infowest/.env).")
        print(f"Lumen sandbox: {os.environ['LUMEN_BASE_URL']}", file=sys.stderr)
    os.environ["LUMEN_ENV"] = env
    return env

PAGE = 100


# --------------------------------------------------------------------------- HTTP

class Lumen:
    def __init__(self, sa: bool = False) -> None:
        self.base = os.environ.get("LUMEN_BASE_URL", "https://api.lumen.com").rstrip("/")
        cid, secret = os.environ.get("LUMEN_CLIENT_ID"), os.environ.get("LUMEN_CLIENT_SECRET")
        # Ticketing is a Service Assurance product; if it lives on its own key, use that one.
        if sa and os.environ.get("LUMEN_SA_CLIENT_ID") and os.environ.get("LUMEN_SA_CLIENT_SECRET"):
            cid, secret = os.environ["LUMEN_SA_CLIENT_ID"], os.environ["LUMEN_SA_CLIENT_SECRET"]
        if not cid or not secret:
            hint = (" For the Sandbox key, pass --sandbox." if os.environ.get("LUMEN_SANDBOX_CLIENT_ID") else "")
            sys.exit("LUMEN_CLIENT_ID / LUMEN_CLIENT_SECRET are not set (add them to ~/.config/infowest/.env; "
                     "keys come from connect.lumen.com/enterprise/apikeys)." + hint)
        self._basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
        self._token: str | None = None
        self._expires = 0.0

    def token(self) -> str:
        if self._token and time.time() < self._expires - 60:
            return self._token
        req = urllib.request.Request(
            f"{self.base}/oauth/v2/token",
            data=b"grant_type=client_credentials",
            headers={"Authorization": f"Basic {self._basic}",
                     "Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        body = self._send(req)
        if str(body.get("status") or "approved").lower() != "approved":
            sys.exit(f"Lumen API key status is {body.get('status')!r}; it must be approved first.")
        self.token_info = {k: body.get(k) for k in ("status", "api_product_list_json", "organization_name", "expires_in")}
        self._token = body["access_token"]
        self._expires = time.time() + int(body.get("expires_in", 1799))
        return self._token

    def get(self, path: str, params: dict, headers: dict | None = None, pass_codes: tuple = ()):
        # Without a leading "/", the path joins the host name ("api.lumen.com.evil.example")
        # and the bearer token goes to that host.
        if not path.startswith("/"):
            sys.exit(f"Path must start with '/': {path!r}")
        qs = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        req = urllib.request.Request(
            f"{self.base}{path}?{qs}",
            headers={"Authorization": f"Bearer {self.token()}", "Accept": "application/json",
                     **(headers or {})},
        )
        return self._send(req, pass_codes)

    def post(self, path: str, body: dict, headers: dict | None = None):
        """A read-only POST (a search with a JSON body, such as the order list): retried like get().
        Writes go through send_json, which never retries."""
        if not path.startswith("/"):
            sys.exit(f"Path must start with '/': {path!r}")
        req = urllib.request.Request(
            f"{self.base}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.token()}", "Accept": "application/json",
                     "Content-Type": "application/json", **(headers or {})},
            method="POST",
        )
        return self._send(req)

    def send_json(self, method: str, path: str, body: dict, params: dict | None = None):
        """POST/PUT a JSON body once (never retried: a ticket create or escalate isn't idempotent).
        Returns (status, body); a 400 comes back as data so its dataException can be shown."""
        qs = urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v is not None})
        req = urllib.request.Request(
            f"{self.base}{path}" + (f"?{qs}" if qs else ""),
            data=json.dumps(body).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.token()}", "Accept": "application/json",
                     "Content-Type": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            raw = e.read()
            if e.code == 400:
                try:
                    return 400, json.loads(raw or b"null")
                except ValueError:
                    return 400, {"raw": raw.decode(errors="replace")[:500]}
            sys.exit(f"HTTP {e.code} on {method} {path}: {raw.decode(errors='replace')[:500]}\n"
                     "Not retried: Lumen may have applied it anyway. Check with `tickets` or `ticket-show` "
                     "before sending it again.")
        except (urllib.error.URLError, TimeoutError) as e:
            sys.exit(f"No answer from Lumen on {method} {path} ({getattr(e, 'reason', e)}). Not retried: "
                     "check with `tickets` or `ticket-show` before sending it again.")

    @staticmethod
    def _send(req: urllib.request.Request, pass_codes: tuple = ()):
        """pass_codes: HTTP errors returned as {"httpStatus": code, **body} instead of exiting, for a
        caller that can carry on without this one result."""
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read() or b"null")
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:500]
                if e.code in pass_codes:
                    try:
                        body = json.loads(detail)
                    except ValueError:
                        body = {"message": detail}
                    return {"httpStatus": e.code, **(body if isinstance(body, dict) else {"message": detail})}
                if e.code in (429, 502, 503, 504) and attempt < 3:
                    time.sleep(2 ** attempt * 2)
                    continue
                sys.exit(f"HTTP {e.code} on {req.full_url.split('?')[0]}: {detail}")
            except urllib.error.URLError as e:
                if attempt < 3:
                    time.sleep(2 ** attempt * 2)
                    continue
                sys.exit(f"Cannot reach {req.full_url.split('?')[0]}: {e.reason}")
        raise RuntimeError("unreachable")


# --------------------------------------------------------------------------- pull

def pull_inventory(api: Lumen, customer: str, ban: str | None, details: bool) -> list[dict]:
    items, offset = [], 0
    while True:
        page = api.get("/customer/v1/services",
                       {"customerNumber": customer, "billingAccountNumber": ban,
                        "offset": offset, "limit": PAGE})
        batch = page.get("items") or []
        items += batch
        offset += len(batch)
        if not batch or offset >= int(page.get("total") or 0):
            break
    if details:  # one call per service: adds component IDs (PIIDs) that bills reference
        for i, svc in enumerate(items):
            d = api.get("/customer/v1/services/details",
                        {"serviceId": svc["serviceId"], "customerNumber": customer})
            if d.get("items"):
                items[i] = d["items"][0]
    return items


def _unwrap(resp, key: str) -> tuple[list[dict], int]:
    """Bill endpoints return an array of page envelopes; flatten them."""
    pages = resp if isinstance(resp, list) else [resp]
    rows = [r for p in pages for r in (p.get(key) or [])]
    total = max((int(p.get("totalAvailableRecords") or 0) for p in pages), default=0)
    return rows, total


def list_invoices(api: Lumen, ban: str, months: int) -> list[dict]:
    hdr = {"x-billing-account-number": ban}
    start = (date.today().replace(day=1) - timedelta(days=31 * months)).isoformat()
    invoices, offset = [], 0
    while True:
        rows, total = _unwrap(api.get("/Billing/v2/CustomerBillManagement/customerBill",
                                      {"billingAccountNumber": ban, "startBillDate": start,
                                       "offset": offset, "limit": PAGE}, hdr),
                              "CustomerBillDetails")
        invoices += rows
        offset += len(rows)
        if not rows or offset >= total:
            break
    return invoices


def pull_bills(api: Lumen, ban: str, months: int) -> tuple[list[dict], dict[str, list[dict]]]:
    hdr = {"x-billing-account-number": ban}
    invoices = list_invoices(api, ban, months)
    charges: dict[str, list[dict]] = {}
    for inv in invoices:
        # Unlike customerBill, this endpoint's offset is a page number (spec: "Page number to start
        # the list at"), and a page is counted in charge lines, not detail envelopes.
        num, got, page_no = inv["invoiceNumber"], [], 0
        while True:
            rows, _ = _unwrap(api.get("/Billing/v2/CustomerBillManagement/serviceLevelChargeDetails",
                                      {"billingAccountNumber": ban, "invoiceNumber": num,
                                       "offset": page_no, "limit": PAGE}, hdr),
                              "serviceLevelChargeDetail")
            got += rows
            n_lines = sum(len(r.get("serviceLevelCharge") or []) for r in rows)
            if not rows or n_lines < PAGE or page_no >= 999:
                break
            page_no += 1
        charges[num] = got
    return invoices, charges


def cmd_pull(a) -> None:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    api = Lumen()
    inv = pull_inventory(api, a.customer, a.ban, a.details)
    (out / "inventory.json").write_text(json.dumps(inv, indent=1), encoding="utf-8")
    invoices, charges = pull_bills(api, a.ban, a.months)
    (out / "invoices.json").write_text(json.dumps(invoices, indent=1), encoding="utf-8")
    for num, rows in charges.items():
        (out / f"charges_{num}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"Saved {len(inv)} services, {len(invoices)} invoices to {out}/")


# --------------------------------------------------------------------------- recon

def norm(x) -> str:
    return str(x or "").strip().upper()


def inventory_keys(svc: dict) -> set[str]:
    """Every ID a bill line might use to refer to this service."""
    keys = {norm(svc.get("serviceId"))}
    for c in svc.get("serviceComponents") or []:
        keys |= {norm(c.get("id")), norm(c.get("piid"))}
    for r in svc.get("relatedServices") or []:
        keys.add(norm(r.get("id")))
    return {k for k in keys if k and k != "NULL"}


def invoice_doc(inv: dict) -> dict:
    return (inv.get("documentSummaryDetails") or [{}])[0]


def invoice_date(inv: dict) -> str:
    return invoice_doc(inv).get("statementDate") or ""


def bill_lines(charge_pages: list[dict]) -> list[dict]:
    lines = []
    # Accept saved detail rows or raw API page envelopes (which nest them one level down).
    details = [d for p in charge_pages for d in (p.get("serviceLevelChargeDetail") or [p])]
    for page in details:
        for c in page.get("serviceLevelCharge") or []:
            if c.get("recordTypeIndicator", "DetailRecord") != "DetailRecord":
                continue
            ch = c.get("charge") or {}
            lines.append({
                "billingServiceId": norm(c.get("billingServiceId")),
                "productInstanceId": norm(c.get("productInstanceId")),
                "groupId": norm(c.get("invoiceGroupingId")),
                "type": c.get("chargeType"),
                "desc": " / ".join(x for x in (c.get("chargeDescription1"), c.get("chargeDescription2")) if x),
                "locA": c.get("serviceLocationA") or "",
                "from": str(c.get("chargeFromDate") or "")[:10],
                # A fully discounted line has netAmount 0: keep it, don't fall back to the gross amount.
                "net": float(ch["netAmount"] if ch.get("netAmount") is not None else ch.get("chargeAmount") or 0),
            })
    return lines


def mrc_by_service(lines: list[dict], key_to_svc: dict[str, str], regular: bool = False) -> tuple[dict, list[dict]]:
    """Sum MRC per inventory service; return (totals, unmatched lines). With regular, count only each service's
    billed month (billed_month() of that service's own lines) and lines with no charge date, so one service's
    catch-up or off-cycle line can't move another service's month."""
    totals: dict[str, float] = defaultdict(float)
    unmatched = []
    mrc: dict[str, list[dict]] = defaultdict(list)
    for ln in lines:
        sid = next((key_to_svc[k] for k in (ln["billingServiceId"], ln["productInstanceId"], ln["groupId"])
                    if k and k in key_to_svc), None)
        if sid is None:
            unmatched.append(ln)
        elif ln["type"] == "MRC":
            mrc[sid].append(ln)
    for sid, lns in mrc.items():
        month = billed_month(lns) if regular else None
        for ln in lns:
            if month is None or not ln.get("from") or ln["from"][:7] == month:
                totals[sid] += ln["net"]
    return totals, unmatched


def billed_month(lines: list[dict]) -> str | None:
    """The month lines bill MRC for: the latest month a charge period starts in ("YYYY-MM"). Lumen bills
    in advance, and a first invoice also carries the partial month since install (e.g. Oct 6 - Nov 1 on top
    of November); lines for earlier months are catch-up, not the regular rate. Assumes the billing cycle
    starts on the 1st, as on every Lumen invoice seen so far: on another cycle day a catch-up period can
    start in the same calendar month as the regular one and would count as regular."""
    months = [ln["from"][:7] for ln in lines if ln["type"] == "MRC" and len(ln.get("from", "")) >= 7]
    return max(months) if months else None


def circuit_key(cid) -> str:
    """Carrier IDs vary in punctuation ("69.KJFS.111111..MS" vs "69/KJFS/111111//MS"): compare on the
    longest digit run of 5+ (the circuit serial), else the string with punctuation removed.
    Same rule as circuitKey() in assets/n8n/lumen_notify_logic.js."""
    s = norm(cid)
    runs = re.findall(r"\d{5,}", s)
    return max(runs, key=len) if runs else re.sub(r"[^A-Z0-9]", "", s)


def load_netbox(path: str) -> dict[str, dict]:
    """NetBox /api/circuits/circuits/?provider=lumen export (list or {"results": [...]}), keyed by circuit_key."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data.get("results", data) if isinstance(data, dict) else data
    return {circuit_key(r.get("cid")): r for r in rows if r.get("cid")}


def cid_ids(cid) -> list[str]:
    """The Lumen IDs a NetBox cid names: every longest digit run of 5+. One record may hold two
    ("448657440/448657441": a DIA and its wave)."""
    runs = re.findall(r"\d{5,}", norm(cid))
    longest = max((len(x) for x in runs), default=0)
    return [x for x in runs if len(x) == longest]


def netbox_aliases(netbox: dict[str, dict]) -> dict[str, str]:
    """Every ID a NetBox cid names -> its load_netbox() key. A record's own key wins over another record's
    alias."""
    out = {key: key for key in netbox}
    for key, r in netbox.items():
        for x in cid_ids(r.get("cid")):
            out.setdefault(x, key)
    return out


def parse_date(s) -> date | None:
    """YYYY-MM-DD (optionally with a time) or MM/DD/YYYY, as Intacct exports may use either."""
    s = str(s or "").strip()
    for fmt, n in (("%Y-%m-%d", 10), ("%m/%d/%Y", 10)):
        try:
            return datetime.strptime(s[:n], fmt).date()
        except ValueError:
            continue
    return None


def cmd_recon(a) -> None:
    d = Path(a.data)
    inventory = json.loads((d / "inventory.json").read_text(encoding="utf-8"))
    invoices = sorted(json.loads((d / "invoices.json").read_text(encoding="utf-8")), key=invoice_date)
    if not invoices:
        sys.exit("No invoices in data folder.")

    svc_by_id = {norm(s["serviceId"]): s for s in inventory}
    key_to_svc: dict[str, str] = {}
    shared: set[str] = set()
    for sid, s in svc_by_id.items():  # a service's own ID always wins over a shared component/related ID
        for k in inventory_keys(s):
            if k in key_to_svc and key_to_svc[k] != sid and k not in svc_by_id:
                shared.add(k)
            if k == sid or k not in key_to_svc:
                key_to_svc[k] = sid
    for k in shared:
        del key_to_svc[k]
    if shared:
        print(f"warning: {len(shared)} component/related ID(s) belong to more than one service and are not "
              f"used for matching: {', '.join(sorted(shared)[:5])}", file=sys.stderr)

    def lines_for(inv, required=False):
        f = d / f"charges_{inv['invoiceNumber']}.json"
        if not f.exists():
            if required:
                sys.exit(f"No {f.name} in {d}: re-run pull, or every service will look unbilled.")
            print(f"warning: no {f.name}; invoice {inv['invoiceNumber']} has no charge lines", file=sys.stderr)
            return []
        return bill_lines(json.loads(f.read_text(encoding="utf-8")))

    # Compare regular monthly bills: an interim bill carries only part of the month's charges.
    regular = [i for i in invoices if not (invoice_doc(i).get("isInterimBill"))] or invoices
    cur_inv = regular[-1]
    prev_inv = regular[-2] if len(regular) > 1 else None
    cur_lines = lines_for(cur_inv, required=True)
    cur_mrc, unmatched = mrc_by_service(cur_lines, key_to_svc)
    # Compare each invoice's regular month only, so a first bill's partial-month catch-up isn't a price change.
    cur_reg = mrc_by_service(cur_lines, key_to_svc, regular=True)[0]
    prev_lines = lines_for(prev_inv) if prev_inv else []
    prev_mrc = mrc_by_service(prev_lines, key_to_svc, regular=True)[0] if prev_inv else {}
    netbox = load_netbox(a.netbox) if a.netbox else None
    nb_alias = netbox_aliases(netbox) if netbox is not None else {}

    findings: list[dict] = []

    def add(kind, sid="", product="", address="", amount=None, note=""):
        findings.append({"finding": kind, "service_id": sid, "product": product, "address": address,
                         "amount": "" if amount is None else f"{amount:.2f}", "note": note})

    for sid, s in svc_by_id.items():
        prod = (s.get("productSpecification") or {}).get("name", "")
        addr = ((s.get("place") or [{}])[0]).get("fullAddress", "")
        if sid not in cur_mrc:
            add("IN_INVENTORY_NOT_BILLED", sid, prod, addr, note="active in inventory, no MRC on latest invoice")
        elif prev_inv and abs(cur_reg.get(sid, 0.0) - prev_mrc.get(sid, 0.0)) >= a.threshold:
            before = prev_mrc.get(sid)
            extra = cur_mrc[sid] - cur_reg.get(sid, 0.0)
            # The amount is the regular monthly charge; a catch-up on the same invoice goes in the note.
            add("MRC_CHANGED", sid, prod, addr, cur_reg.get(sid, 0.0),
                ("new on this invoice" if before is None else f"was {before:.2f} a month")
                + (f"; invoice also carries {extra:.2f} for earlier months" if abs(extra) >= 0.005 else ""))
        if netbox is not None and circuit_key(sid) not in nb_alias:
            add("NOT_IN_NETBOX", sid, prod, addr, cur_mrc.get(sid), "no NetBox circuit with this cid")

    gone_keys = defaultdict(float)
    for ln in unmatched:
        gone_keys[(ln["billingServiceId"] or ln["productInstanceId"], ln["desc"], ln["locA"], ln["type"])] += ln["net"]
    for (k, desc, loc, typ), amt in sorted(gone_keys.items(), key=lambda kv: -kv[1]):
        add("BILLED_NOT_IN_INVENTORY", k, desc, loc, amt, f"{typ} on invoice, no active service matches")

    # ---- invoices vs Intacct AP bills (bill number = Lumen invoice number)
    # Latest invoice only: an older invoice's past-due amount may since have been paid.
    latest = invoices[-1]
    dd = invoice_doc(latest)
    bc = dd.get("billCharges") or {}
    if float(bc.get("amountPastDue") or 0) > 0.005:
        add("PAST_DUE", latest["invoiceNumber"], "", "", float(bc["amountPastDue"]),
            f"statement {dd.get('statementDate')}: Lumen shows a past-due balance")
    if a.intacct:
        ap = {norm(b["billNumber"]): b for b in json.loads(Path(a.intacct).read_text(encoding="utf-8"))["bills"]}
        for inv in invoices:
            num = norm(inv["invoiceNumber"])
            dd = (inv.get("documentSummaryDetails") or [{}])[0]
            bc = dd.get("billCharges") or {}
            cur = float(bc.get("currentCharges") or 0)
            tax = float(bc.get("totalTaxAmt") or 0)
            bill = ap.get(num)
            if bill is None:
                add("NOT_IN_INTACCT", num, "", "", cur, f"statement {dd.get('statementDate')}: no AP bill with this number")
            elif min(abs(float(bill["total"]) - cur), abs(float(bill["total"]) - cur - tax)) > 0.01:
                add("AP_AMOUNT_DIFFERS", num, bill["vendor"], "", float(bill["total"]),
                    f"Lumen current charges {cur:.2f} (+tax {tax:.2f}); Intacct {float(bill['total']):.2f}")
        bans = {norm(i.get("billingAccountNumber")) for i in invoices}
        lumen_nums = {norm(i["invoiceNumber"]) for i in invoices}
        dates = [d_ for d_ in (parse_date(invoice_date(i)) for i in invoices) if d_]
        first = min(dates) if dates else None
        for num, b in ap.items():
            bd = parse_date(b.get("billDate"))
            if bd is None:
                print(f"warning: AP bill {num} has unreadable billDate {b.get('billDate')!r}; skipped", file=sys.stderr)
                continue
            if (num not in lumen_nums and first and bd >= first and a.ap_vendor
                    and b["vendorId"] in a.ap_vendor):
                add("INTACCT_ONLY", num, b["vendor"], "", float(b["total"]),
                    f"AP bill {b['billDate']} not among Lumen invoices for BAN {', '.join(sorted(bans))}")

    if netbox is not None:
        lumen_keys = {circuit_key(sid) for sid in svc_by_id}
        present = {nb_alias[k] for k in lumen_keys if k in nb_alias}
        for cid, c in netbox.items():
            status = norm((c.get("status") or {}).get("value") if isinstance(c.get("status"), dict) else c.get("status"))
            if cid not in present and status in ("ACTIVE", ""):
                add("NETBOX_ONLY", c.get("cid"), (c.get("type") or {}).get("name", "") if isinstance(c.get("type"), dict) else "",
                    "", None, "active in NetBox, not in Lumen inventory")

    # ---- summary
    docs = (cur_inv.get("documentSummaryDetails") or [{}])[0]
    bc = docs.get("billCharges") or {}
    billed_mrc = sum(cur_mrc.values())
    stray = sum(ln["net"] for ln in unmatched if ln["type"] == "MRC")
    print(f"Lumen BAN {cur_inv.get('billingAccountNumber')}  invoice {cur_inv['invoiceNumber']}"
          f"  statement {docs.get('statementDate')}  period {docs.get('fromDate')}..{docs.get('toDate')}")
    print(f"  current charges {bc.get('currentCharges', 0):>12,.2f}   tax {bc.get('totalTaxAmt', 0):>10,.2f}"
          f"   total due {bc.get('totalAmountDue', 0):>12,.2f}")
    print(f"  MRC matched to inventory {billed_mrc:>12,.2f}   MRC not matched {stray:>10,.2f}")
    print(f"  {len(svc_by_id)} active services; compared with invoice "
          f"{prev_inv['invoiceNumber'] if prev_inv else '(none: only one invoice)'}\n")
    counts = defaultdict(int)
    for f in findings:
        counts[f["finding"]] += 1
    for kind in ("BILLED_NOT_IN_INVENTORY", "IN_INVENTORY_NOT_BILLED", "MRC_CHANGED", "PAST_DUE",
                 "NOT_IN_INTACCT", "AP_AMOUNT_DIFFERS", "INTACCT_ONLY", "NOT_IN_NETBOX", "NETBOX_ONLY"):
        rows = [f for f in findings if f["finding"] == kind]
        if not rows:
            continue
        print(f"{kind} ({len(rows)})")
        for f in rows:
            amt = f"{float(f['amount']):>10,.2f}" if f["amount"] else " " * 10
            print(f"  {f['service_id']:<28} {amt}  {f['product'][:34]:<34} {f['address'][:40]:<40} {f['note']}")
        print()
    if not findings:
        print("No discrepancies.")

    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(findings[0].keys()) if findings else ["finding"])
            w.writeheader()
            w.writerows(findings)
        print(f"Wrote {len(findings)} rows to {a.csv}")


# --------------------------------------------------------------------------- tickets

TT = "/ServiceAssurance/v4/Trouble"
TICKET_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*")


def ticket_path(ident: str) -> str:
    """A ticket or notification ID as one path segment. Refuse anything else: a '/' would reach another
    endpoint (dismiss and convertToCustomerTrouble ignore validationOnly, so that write would be real)."""
    if not TICKET_ID.fullmatch(ident or ""):
        sys.exit(f"Not a Lumen ticket ID: {ident!r} (letters, digits and '-' only).")
    return urllib.parse.quote(ident, safe="")


def _denver_offset(t: datetime) -> tuple[timedelta, str]:
    """US Mountain time without a tz database (Windows Python has none unless tzdata is installed):
    MDT from the second Sunday of March 09:00 UTC to the first Sunday of November 08:00 UTC."""
    def sunday(month: int, nth: int) -> datetime:
        d = datetime(t.year, month, 1, tzinfo=timezone.utc)
        return d + timedelta(days=(6 - d.weekday()) % 7 + 7 * (nth - 1))
    start, end = sunday(3, 2) + timedelta(hours=9), sunday(11, 1) + timedelta(hours=8)
    return (timedelta(hours=-6), "MDT") if start <= t < end else (timedelta(hours=-7), "MST")


def local_time(ts) -> str:
    """Lumen sends GMT ISO 8601; show America/Denver."""
    if not ts:
        return ""
    try:
        t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return str(ts)
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    try:
        return t.astimezone(ZoneInfo("America/Denver")).strftime("%Y-%m-%d %H:%M %Z")
    except ZoneInfoNotFoundError:
        off, name = _denver_offset(t.astimezone(timezone.utc))
        return (t.astimezone(timezone.utc) + off).strftime("%Y-%m-%d %H:%M ") + name


def lumen_errors(body: dict, where: str) -> None:
    """Print a read call's dataException and exit 1: an error must not read as "nothing found"."""
    errors = (body or {}).get("dataException") or []
    for e in errors:
        print(f"Lumen on {where}: {e.get('code') or ''} {e.get('detail') or ''}".rstrip(), file=sys.stderr)
    if errors:
        sys.exit(1)


def contact(a) -> dict:
    c = {"name": a.contact_name or os.environ.get("LUMEN_CONTACT_NAME"),
         "email": a.contact_email or os.environ.get("LUMEN_CONTACT_EMAIL"),
         "phone": a.contact_phone or os.environ.get("LUMEN_CONTACT_PHONE"),
         "countryCode": a.contact_country}
    missing = [k for k, v in c.items() if not v]
    if missing:
        sys.exit(f"Ticket contact is missing {', '.join(missing)}: set LUMEN_CONTACT_NAME, LUMEN_CONTACT_EMAIL "
                 "and LUMEN_CONTACT_PHONE in ~/.config/infowest/.env, or pass --contact-name/-email/-phone.")
    return c


def report_write(result, action: str, submit: bool) -> None:
    """Print a ticket write result. Exit 1 when Lumen rejected it (any 400, with or without dataException)."""
    status, resp = result
    r = (resp or {}).get("externalApiResponse") or resp or {}
    errors = r.get("dataException") or []
    for e in errors:
        print(f"Lumen rejected it: {e.get('code') or ''} {e.get('detail') or ''}".rstrip())
    if status == 400 and not errors:
        print(f"Lumen rejected it (HTTP 400): {json.dumps(resp)[:500]}")
    if errors or status == 400:
        sys.exit(1)
    if submit:
        print(f"{action}: done" + (f", ticket {r['ticket']}" if r.get("ticket") else "") + ".")
    else:
        print(f"{action}: Lumen validated the request; nothing was changed. Re-run with --submit to apply it.")


def show_payload(path: str, body: dict, submit: bool) -> None:
    if not submit:
        print(f"Request to {path} (validation only):")
        print(json.dumps(body, indent=1))


def cmd_ticketable(a) -> None:
    api, rows, page, size = Lumen(sa=True), [], 1, 350
    while True:
        resp = api.get(f"{TT}/ticketableInventory", {"busOrgId": a.customer, "pageNumber": page, "pageSize": size})
        body = resp.get("externalTicketableInventoryResponse") or resp
        lumen_errors(body, "ticketableInventory")
        batch = body.get("serviceInventory") or []
        rows += batch
        total = (body.get("responseHeader") or {}).get("total")
        # Without a total, keep going while pages come back full.
        if not batch or (len(rows) >= int(total) if total is not None else len(batch) < size):
            break
        page += 1
    if a.json:
        print(json.dumps(rows, indent=1))
        return
    nb = load_netbox(a.netbox) if a.netbox else {}  # keyed by circuit_key()
    nb_alias = netbox_aliases(nb)  # a cid holding two Lumen IDs matches both
    seen = set()
    print(f"{len(rows)} ticketable services for {a.customer}")
    for r in rows:
        sid = r.get("serviceId") or ""
        where = " -> ".join(x for x in (r.get("aCity"), r.get("zCity")) if x)
        line = f"  {sid:<16} {r.get('product') or '':<22} {r.get('bandwidth') or '':<8} {where}"
        if a.netbox:
            key = nb_alias.get(circuit_key(sid)) or nb_alias.get(circuit_key(r.get("parentServiceId")))
            hit = nb.get(key) if key else None
            line += f"   NetBox: {hit['cid']}" if hit else "   NetBox: not found"
            if hit:
                seen.add(key)
        print(line)
    if a.netbox:
        for k, r in nb.items():
            if k not in seen:
                print(f"  NetBox only (not ticketable under {a.customer}): {r['cid']}")


def cmd_tickets(a) -> None:
    api, size = Lumen(sa=True), 500
    since = (datetime.now(timezone.utc) - timedelta(days=a.since)).strftime("%Y-%m-%dT%H:%M:%SZ")
    notes, page = [], 1
    while True:
        # includeReadNotifications=true: the list must show notifications another reader (a poller or a
        # teammate) has already read.
        resp = api.get(f"{TT}/ticket/notifications",
                       {"createdAfter": since, "includeReadNotifications": "true", "serviceIdentifier": a.service,
                        "pageNumber": page, "pageSize": size})
        body = resp.get("ExternalApiGetNotificationSummaryResponse") or resp
        lumen_errors(body, "ticket/notifications")
        batch = body.get("notificationSummary") or []
        notes += batch
        total = body.get("totalRecords")
        if not batch or (len(notes) >= int(total) if total is not None else len(batch) < size):
            break
        page += 1
    # The spec's example identifier is "20346823-1": group on the part before a "-N" suffix so one
    # ticket's updates share a line (unverified until a live key; bare IDs group as themselves).
    by_id: dict[str, list[dict]] = defaultdict(list)
    for n in notes:
        if a.potential and not re.search(r"potential", n.get("notificationType") or "", re.I):
            continue
        if a.changes or n.get("recordType", "ticket") == "ticket":
            by_id[re.sub(r"-\d+$", "", n.get("identifier") or "?")].append(n)
    what = "potential troubles" if a.potential else "tickets"
    print(f"{len(by_id)} {what} with activity in the last {a.since} days ({len(notes)} notifications)")
    for ident, ns in sorted(by_id.items(), key=lambda kv: max(x.get("createdTime") or "" for x in kv[1]),
                            reverse=True):
        last = max(ns, key=lambda x: x.get("createdTime") or "")
        line = (f"  {last.get('identifier') or ident:<14} {last.get('notificationType') or '':<22} {last.get('serviceIdentifier') or '':<16} "
                f"last {local_time(last.get('createdTime'))}  ({len(ns)} update{'s' if len(ns) != 1 else ''})")
        if a.details:
            t = ticket_detail(api, last.get("identifier") or ident)
            if t:
                line += f"\n      {t.get('notificationType') or ''} | {t.get('symptom') or ''} | " \
                        f"{t.get('milestone') or ''} | next update {local_time(t.get('nextUpdateTime'))}"
        print(line)


def ticket_detail(api: Lumen, ident: str) -> dict:
    resp = api.get(f"{TT}/ticket/notifications/{ticket_path(ident)}", {})
    body = resp.get("ExternalApiGetNotificationDetailResponse") or resp
    for e in body.get("dataException") or []:
        print(f"  Lumen on {ident}: {e.get('code') or ''} {e.get('detail') or ''}".rstrip(), file=sys.stderr)
    return body.get("ticket") or body.get("change") or {}


def cmd_ticket_show(a) -> None:
    t = ticket_detail(Lumen(sa=True), a.ticket)
    if a.json:
        print(json.dumps(t, indent=1))
        return
    if not t:
        sys.exit(f"No ticket details for {a.ticket}.")
    rows = [("Ticket", t.get("ticket")), ("Type", t.get("ticketType")), ("Last event", t.get("notificationType")),
            ("Service", t.get("serviceIdentifier")), ("Product", " ".join(x for x in (t.get("product"), t.get("bandwidth")) if x)),
            ("Symptom", t.get("symptom")), ("Milestone", t.get("milestone")),
            ("Opened", local_time(t.get("ticketOpened"))), ("Closed", local_time(t.get("ticketClosed"))),
            ("Auto-close", local_time(t.get("autoCloseDate"))),
            ("Next update", " ".join(x for x in (local_time(t.get("nextUpdateTime")), t.get("nextUpdateComment")) if x)),
            ("Outage parent", t.get("parentTicketId")), ("Our ticket", t.get("customerTicketId")),
            ("A side", ", ".join(x for x in (t.get("aLocationName"), t.get("aLocationCity")) if x)),
            ("Z side", ", ".join(x for x in (t.get("zLocationName"), t.get("zLocationCity")) if x)),
            ("Repair", " / ".join(x for x in (t.get("repairArea"), t.get("repairAction"), t.get("repairSummary")) if x))]
    for k, v in rows:
        if v:
            print(f"{k + ':':<14} {v}")
    hist = sorted(t.get("notesHistory") or [], key=lambda n: n.get("noteDate") or "")
    if hist:
        print("Notes:")
        for n in hist:
            print(f"  {local_time(n.get('noteDate'))}  [{n.get('noteSource') or '?'}]  {n.get('noteContent') or ''}")


def cmd_ticket_metadata(a) -> None:
    body = {"inboundTroubleTicketMetaData": {"parentServiceId": a.service, "requestBy": contact(a)}}
    status, resp = Lumen(sa=True).send_json("POST", f"{TT}/ticket/metadata", body)
    r = (resp or {}).get("ExternalApiGetMetaResponse") or resp or {}
    if a.json:
        print(json.dumps(r, indent=1))
        if status == 400:
            sys.exit(1)
        return
    errors = r.get("dataException") or []
    for e in errors:
        print(f"Lumen: {e.get('code') or ''} {e.get('detail') or ''}".rstrip())
    if status == 400:
        if not errors:
            print(f"Lumen rejected it (HTTP 400): {json.dumps(resp)[:500]}")
        sys.exit(1)
    print("Symptoms:  " + "; ".join(s.get("value", "") for s in r.get("symptoms") or []))
    print("Required:  " + (", ".join(t.get("value", "") for t in r.get("requiredTags") or []) or "(none)"))


def cmd_ticket_open(a) -> None:
    create = {"parentServiceId": a.service, "symptom": a.symptom, "note": a.note,
              "customerTicketId": a.customer_ticket, "ticketContact": contact(a),
              "troubleTime": {"ongoing": not a.ended,
                              "startTime": a.started or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                              **({"endTime": a.ended} if a.ended else {})}}
    if a.local_equipment_ok:
        create["localEquipmentValidated"] = True
    body = {"inboundTroubleTicketCreate": {k: v for k, v in create.items() if v is not None}}
    path = f"{TT}/ticket"
    show_payload(path, body, a.submit)
    report_write(Lumen(sa=True).send_json("POST", path, body, {"validationOnly": str(not a.submit).lower()}),
                 "Open ticket", a.submit)


def cmd_ticket_note(a) -> None:
    upd = {"updatedBy": contact(a), "note": a.note}
    if a.close:
        upd["ticketClose"] = {"closeImmediately": True}
    body = {"inboundTroubleTicketUpdate": upd}
    path = f"{TT}/ticket/{ticket_path(a.ticket)}"
    show_payload(path, body, a.submit)
    report_write(Lumen(sa=True).send_json("PUT", path, body, {"validationOnly": str(not a.submit).lower()}),
                 "Close ticket" if a.close else "Add note", a.submit)


def cmd_ticket_escalate(a) -> None:
    who = contact(a)
    esc = {"escalationReason": a.reason, "requestedBy": who, "callbackRequested": a.callback}
    if a.callback:
        esc["callbackContact"] = who
    body = {"inboundTroubleTicketEscalate": esc}
    path = f"{TT}/ticket/{ticket_path(a.ticket)}/escalate"
    show_payload(path, body, a.submit)
    report_write(Lumen(sa=True).send_json("POST", path, body, {"validationOnly": str(not a.submit).lower()}),
                 "Escalate", a.submit)


def cmd_ticket_dismiss(a) -> None:
    body = {"inboundPotentialTroubleDismiss": {"requestBy": contact(a), "note": a.note}}
    path = f"{TT}/ticket/{ticket_path(a.ticket)}/dismiss"
    if not a.submit:  # Lumen has no validationOnly here
        print(f"Would PUT {path} (nothing sent; Lumen can't validate a dismiss without applying it):")
        print(json.dumps(body, indent=1))
        return
    report_write(Lumen(sa=True).send_json("PUT", path, body), "Dismiss potential trouble", True)


def cmd_ticket_convert(a) -> None:
    conv = {"parentServiceId": a.service, "symptom": a.symptom, "note": a.note,
            "customerTicketId": a.customer_ticket, "ticketContact": contact(a)}
    if a.local_equipment_ok:
        conv["localEquipmentValidated"] = True
    body = {"inboundConvertPotentialTroubleToCustomerTrouble": {k: v for k, v in conv.items() if v is not None}}
    path = f"{TT}/ticket/{ticket_path(a.ticket)}/convertToCustomerTrouble"
    if not a.submit:
        print(f"Would PUT {path} (nothing sent; Lumen can't validate a convert without applying it):")
        print(json.dumps(body, indent=1))
        return
    report_write(Lumen(sa=True).send_json("PUT", path, body), "Convert to customer trouble", True)


# --------------------------------------------------------------------------- invoice PDFs

def _lumen_host(url: str) -> bool:
    u = urllib.parse.urlparse(url)
    host = u.hostname or ""
    return u.scheme == "https" and (host == "lumen.com" or host.endswith(".lumen.com"))


class _DropAuthOffLumen(urllib.request.HTTPRedirectHandler):
    """urllib copies Authorization onto a redirect, whatever its host: drop it unless the redirect
    stays on https lumen.com (a PDF link may redirect to a CDN or a presigned storage URL)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and not _lumen_host(newurl):
            new.remove_header("Authorization")
        return new


def fetch_pdf(api: Lumen, url: str) -> bytes:
    """The billDocument link is short-lived (60 min). Send our token only to https lumen.com hosts,
    including across redirects."""
    headers = {"Accept": "application/pdf"}
    if _lumen_host(url):
        headers["Authorization"] = f"Bearer {api.token()}"
    opener = urllib.request.build_opener(_DropAuthOffLumen)
    with opener.open(urllib.request.Request(url, headers=headers), timeout=120) as r:
        data = r.read()
    if not data.startswith(b"%PDF"):
        raise ValueError(f"not a PDF ({len(data)} bytes, starts {data[:20]!r})")
    return data


SAFE_NAME = re.compile(r"[A-Za-z0-9-]+")


def cmd_invoice_pdf(a) -> None:
    # BAN and invoice numbers become file names and a glob: letters, digits and '-' only.
    if not SAFE_NAME.fullmatch(a.ban):
        sys.exit(f"Not a billing account number: {a.ban!r} (letters, digits and '-' only).")
    api, out = Lumen(), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    hdr = {"x-billing-account-number": a.ban}
    numbers = a.invoice or [inv["invoiceNumber"] for inv in list_invoices(api, a.ban, a.months)]
    saved = skipped = failed = 0
    for num in numbers:
        num = str(num)
        if not SAFE_NAME.fullmatch(num):
            print(f"  {num!r}: not an invoice number (letters, digits and '-' only)")
            failed += 1
            continue
        existing = list(out.glob(f"lumen_{a.ban}_*_{num}.pdf"))
        if existing and not a.force:
            print(f"  {num}: already saved ({existing[0].name})")
            skipped += 1
            continue
        try:  # Lumen._send exits on an HTTP error: keep going with the other invoices
            resp = api.get(f"/Billing/v2/CustomerBillManagement/customerBill/{num}",
                           {"billingAccountNumber": a.ban}, hdr)
        except SystemExit as e:
            print(f"  {num}: invoice lookup failed: {e.code}")
            failed += 1
            continue
        rows, _ = _unwrap(resp, "CustomerBillDetails")
        docs = [d for r in rows for d in (r.get("documentSummaryDetails") or []) if d.get("billDocument")]
        if not docs:
            pages = resp if isinstance(resp, list) else [resp]
            errs = [f"{e.get('code') or ''} {e.get('detail') or ''}".strip()
                    for p in pages if isinstance(p, dict) for e in (p.get("dataException") or [])]
            print(f"  {num}: " + (f"Lumen: {'; '.join(errs)}" if errs else "Lumen returned no PDF link"))
            failed += 1
            continue
        stmt = re.sub(r"[^0-9-]", "", str(docs[0].get("statementDate") or ""))[:10] or "nodate"
        name = f"lumen_{a.ban}_{stmt}_{num}.pdf"
        try:
            data = fetch_pdf(api, docs[0]["billDocument"])
        except (OSError, ValueError, http.client.HTTPException) as e:  # URLError and timeouts are OSError
            print(f"  {num}: download failed: {e}")
            failed += 1
            continue
        (out / name).write_bytes(data)
        print(f"  {num}: saved {name} ({len(data) // 1024} KB)")
        saved += 1
    print(f"{saved} saved, {skipped} already there, {failed} failed, in {out}/")
    if failed:
        sys.exit(1)


# --------------------------------------------------------------------------- orders

OS = "/Ordering/v3/orderStatus"
ORDER_FINDINGS = {
    "LATE": "past Lumen's commit date and not complete",
    "DUE_SOON": "commit date within 14 days",
    "BILLING_BEFORE_COMPLETE": "billing started before Lumen completed the order (dispute until accepted)",
    "BILLING_NOT_IN_NETBOX": "installed and billing, but the circuit isn't in NetBox",
    "NETBOX_NO_INSTALL_DATE": "installed circuit in NetBox has no install date",
    "INSTALL_DATE_DIFFERS": "NetBox install date is over 7 days from Lumen's bill start",
    "DISCONNECT_STILL_BILLING": "disconnect completed but no bill stop date (check the next invoice)",
    "DISCONNECTED_ACTIVE_IN_NETBOX": "disconnect completed, NetBox still shows the circuit active",
}


def _day(ts) -> date | None:
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).date() if ts else None
    except ValueError:
        try:
            return date.fromisoformat(str(ts)[:10])
        except ValueError:
            return None


def _iso(d: date) -> str:
    return f"{d.isoformat()}T00:00:00Z"


def list_orders(api: Lumen, customer: str, status: list[str] | None, since_days: int | None,
                ban: str | None = None) -> list[dict]:
    body = {"pageSize": 200, "pageNumber": 1}
    if status:
        body["orderStatus"] = status
    if since_days:
        body["lastUpdated"] = _iso(date.today() - timedelta(days=since_days))
    if ban:
        body["billingAccountNumber"] = ban
    orders = []
    while True:
        resp = api.post(OS, body, headers={"x-customer-number": customer}) or {}
        if resp.get("code") or resp.get("reason"):
            sys.exit(f"Lumen: {resp.get('code') or ''} {resp.get('reason') or ''} {resp.get('message') or ''}".strip())
        batch = resp.get("orderList") or []
        orders += batch
        total = resp.get("recordCount")
        if not batch or (len(orders) >= int(total) if total is not None else len(batch) < body["pageSize"]):
            break
        body["pageNumber"] += 1
    return orders


def get_order(api: Lumen, customer: str, number: str) -> dict:
    # safe="": a '/' in the order number must not reach another endpoint with the token.
    resp = api.get(f"{OS}/{urllib.parse.quote(number, safe='')}", {}, {"x-customer-number": customer},
                   pass_codes=(401, 403, 404)) or {}
    err = resp.get("error") if isinstance(resp.get("error"), dict) else {}
    msg = err.get("message") or (resp.get("message") or resp.get("reason") if resp.get("httpStatus") else "")
    if msg or resp.get("httpStatus"):
        print(f"  Lumen on order {number}: {err.get('status') or resp.get('httpStatus') or ''} {msg or ''}".rstrip(),
              file=sys.stderr)
    for d in resp.get("data") or []:
        det = (d.get("customerOrderSummary") or {}).get("orderDetails")
        if det:
            return det
    return {}


def cmd_orders(a) -> None:
    orders = list_orders(Lumen(), a.customer, a.status, a.since, a.ban)
    if a.json:
        print(json.dumps(orders, indent=1))
        return
    print(f"{len(orders)} orders for {a.customer}")
    for o in sorted(orders, key=lambda o: o.get("lastUpdated") or "", reverse=True):
        print(f"  {o.get('orderNumber') or '':<12} {o.get('orderStatus') or '':<12} {(o.get('productName') or '')[:30]:<30} "
              f"commit {str(_day(o.get('customerCommitDate')) or '-'):<10} "
              f"expected {str(_day(o.get('expectedCompletionDate')) or '-'):<10} "
              f"updated {_day(o.get('lastUpdated')) or '-'}"
              + (f"  PO {o['purchaseOrderNumber']}" if o.get("purchaseOrderNumber") else ""))


def cmd_order_show(a) -> None:
    o = get_order(Lumen(), a.customer, a.order)
    if a.json:
        print(json.dumps(o, indent=1))
        return
    if not o:
        sys.exit(f"No details for order {a.order}.")
    print(f"Order {o.get('orderNumber')}: {o.get('orderStatus')}")
    for c in o.get("contacts") or []:
        name = " ".join(x for x in (c.get("firstName"), c.get("lastName")) if x)
        print(f"  {c.get('type') or ''} {', '.join(c.get('role') or [])}: {name} {c.get('email') or ''} {c.get('phone') or ''}")
    for so in o.get("serviceOrderDetails") or []:
        print(f"\n  {so.get('orderType') or ''} {so.get('serviceId') or '(no service ID yet)'}: "
              f"{so.get('serviceOrderStatus') or ''} | {so.get('productName') or ''}"
              + (" | EXPEDITED" if so.get("expedite") else ""))
        dates = [("requested", "requestDate"), ("commit", "customerCommitDate"), ("completed", "completeDate"),
                 ("bill start", "billStartDate"), ("bill stop", "billStopDate")]
        print("    " + "  ".join(f"{k} {_day(so.get(f))}" for k, f in dates if so.get(f)))
        phases = [m.get("phase") or {} for m in so.get("milestones") or []]
        if phases:
            print("    " + " > ".join(
                f"{p.get('name')}: {(p.get('milestone') or [{}])[-1].get('value') or '?'}" for p in phases))
        for loc in so.get("location") or []:
            ad = loc.get("stringAddress") or {}
            side = (loc.get("stringSubAddress") or {}).get("side")
            print(f"    {side + ' side: ' if side else ''}{ad.get('streetAddress') or ''}, {ad.get('city') or ''} "
                  f"{ad.get('stateOrProvince') or ''}".rstrip())
        for n in sorted(so.get("notes") or [], key=lambda n: n.get("createDate") or ""):
            print(f"    {local_time(n.get('createDate'))}  {n.get('orderNote') or ''}")


def order_findings(orders: list[tuple[dict, dict]], netbox: dict[str, dict] | None, today: date) -> list[dict]:
    """orders: (summary, details) pairs. netbox: circuit_key -> NetBox circuit, or None to skip NetBox checks."""
    out = []

    def add(kind, summ, so=None, note=""):
        out.append({"finding": kind, "order": summ.get("orderNumber") or "", "serviceId": (so or {}).get("serviceId") or "",
                    "type": (so or {}).get("orderType") or "", "product": (so or summ).get("productName") or "",
                    "note": note or ORDER_FINDINGS[kind]})

    # A circuit installed and then disconnected inside the window is correctly gone from NetBox.
    disconnected = {circuit_key(so.get("serviceId")) for _, det in orders for so in det.get("serviceOrderDetails") or []
                    if so.get("serviceId") and (so.get("orderType") or "").lower() == "disconnect"
                    and (so.get("serviceOrderStatus") or "").lower() in ("completed", "complete")}
    for summ, det in orders:
        status = (summ.get("orderStatus") or det.get("orderStatus") or "").lower()
        commit = _day(summ.get("customerCommitDate"))
        open_ = status not in ("complete", "completed", "canceled", "cancelled", "rejected")
        if open_ and commit and commit < today:
            add("LATE", summ, note=f"commit date {commit}, now {(today - commit).days} days late")
        elif open_ and commit and (commit - today).days <= 14:
            add("DUE_SOON", summ, note=f"commit date {commit}")
        for so in det.get("serviceOrderDetails") or []:
            otype = (so.get("orderType") or "").lower()
            sstat = (so.get("serviceOrderStatus") or "").lower()
            done = sstat in ("completed", "complete")
            bill_start, bill_stop, completed = _day(so.get("billStartDate")), _day(so.get("billStopDate")), _day(so.get("completeDate"))
            nb = netbox.get(circuit_key(so.get("serviceId"))) if netbox is not None and so.get("serviceId") else None
            # A record holding two Lumen IDs (DIA/wave) shows this circuit exists, but its install date and
            # status may be the other circuit's: check existence only.
            shared = len(cid_ids(nb.get("cid"))) > 1 if nb else False
            # Install only: a Change order's bill start is likely the circuit's original start.
            if otype == "install" and bill_start and (not done or (completed and bill_start < completed)):
                add("BILLING_BEFORE_COMPLETE", summ, so,
                    f"bill start {bill_start}, order {'completed ' + str(completed) if done else sstat or 'not complete'}")
            if (otype == "install" and bill_start and netbox is not None and so.get("serviceId")
                    and circuit_key(so.get("serviceId")) not in disconnected):
                if not nb:
                    add("BILLING_NOT_IN_NETBOX", summ, so, f"billing since {bill_start}")
                elif shared:
                    pass
                elif not nb.get("install_date"):
                    add("NETBOX_NO_INSTALL_DATE", summ, so, f"NetBox {nb.get('cid')}: set install date {completed or bill_start}")
                elif _day(nb["install_date"]) and abs((_day(nb["install_date"]) - bill_start).days) > 7:
                    add("INSTALL_DATE_DIFFERS", summ, so,
                        f"NetBox {nb.get('cid')} install {nb['install_date']}, Lumen bill start {bill_start}")
            if otype == "disconnect" and done:
                if not bill_stop:
                    add("DISCONNECT_STILL_BILLING", summ, so, f"disconnected {completed or '?'}, no bill stop date")
                if nb and ((nb.get("status") or {}).get("value") or nb.get("status")) == "active":
                    add("DISCONNECTED_ACTIVE_IN_NETBOX", summ, so,
                        f"NetBox {nb.get('cid')} is still active and also holds another circuit: split the record,"
                        " don't deactivate it" if shared else f"NetBox {nb.get('cid')} is still active")
    # Lumen repeats a service order once per order line (and an order summary per product): report each once.
    seen, uniq = set(), []
    for f in out:
        # product too: service orders without a serviceId yet would otherwise collapse into one.
        k = (f["finding"], f["order"], f["serviceId"], f["type"], f["product"], f["note"])
        if k not in seen:
            seen.add(k)
            uniq.append(f)
    return uniq


def cmd_order_check(a) -> None:
    api = Lumen()
    summaries = list_orders(api, a.customer, None, a.months * 31)
    # An order whose details Lumen refuses keeps its summary (LATE/DUE_SOON still apply); see stderr.
    pairs = [(s, get_order(api, a.customer, s["orderNumber"])) for s in summaries if s.get("orderNumber")]
    netbox = None
    if a.netbox:
        loaded = load_netbox(a.netbox)
        netbox = {alias: loaded[key] for alias, key in netbox_aliases(loaded).items()}
    found = order_findings(pairs, netbox, date.today())
    print(f"Lumen orders for {a.customer} updated in the last {a.months} months: {len(pairs)}"
          + ("" if a.netbox else "  (no --netbox: NetBox checks skipped)"))
    for kind in ORDER_FINDINGS:
        rows = [f for f in found if f["finding"] == kind]
        if rows:
            print(f"\n{kind} ({len(rows)}): {ORDER_FINDINGS[kind]}")
            for f in rows:
                print(f"  order {f['order']:<12} {f['serviceId'] or '-':<20} {f['type'] or '':<10} {f['note']}")
    if not found:
        print("No findings.")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["finding", "order", "serviceId", "type", "product", "note"])
            w.writeheader()
            w.writerows(found)
        print(f"Wrote {len(found)} rows to {a.csv}")


# --- maintenance silencing (Icinga downtime for Lumen maintenance windows) --------------------

SKILLS_DIR = Path(__file__).resolve().parents[2]
MAINT_TAG = "[lumen-maint-{}]"
MAINT_CANCELLED = re.compile(r"\s*cancel", re.I)   # same rule as lumen_notify_logic.js
IF_SHORT = [("TwentyFiveGigE", "TF"), ("TenGigabitEthernet", "Te"), ("TenGigE", "Te"),
            ("HundredGigE", "Hu"), ("FortyGigE", "Fo"), ("GigabitEthernet", "Gi"),
            ("Bundle-Ether", "BE"), ("Port-channel", "Po")]


def sibling(skill: str, script: str) -> str:
    path = SKILLS_DIR / skill / "scripts" / script
    if not path.exists():
        sys.exit(f"needs the {skill} skill (infowest-ops plugin) next to lumen-api: {path} not found")
    return str(path)


def run_cli(args: list[str], want_json: bool = True, timeout: int = 120):
    """Run a sibling skill CLI; JSON out, or (rc, stdout, stderr) when want_json is False."""
    import subprocess
    try:
        r = subprocess.run([sys.executable, *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        sys.exit(f"{Path(args[0]).name} {args[1]} timed out after {timeout}s")
    if not want_json:
        return r.returncode, r.stdout, r.stderr
    if r.returncode != 0:
        sys.exit(f"{Path(args[0]).name} {args[1]} failed: {(r.stderr or r.stdout).strip()[-600:]}")
    try:
        return json.loads(r.stdout or "null")
    except json.JSONDecodeError:
        sys.exit(f"{Path(args[0]).name} {args[1]} did not return JSON: {r.stdout[:300]}")


def epoch(ts) -> int:
    """Lumen maintenance times are UTC ISO-8601 ('2026-03-06T04:00:00Z'); naive means UTC."""
    try:
        d = datetime.fromisoformat(str(ts).strip().replace("Z", "+00:00"))
    except ValueError:
        sys.exit(f"not an ISO-8601 time: {ts!r} (e.g. 2027-01-10T07:00:00Z)")
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return int(d.timestamp())


def maint_from_payload(body: dict) -> dict:
    """The parts of an outboundScheduledMaintenanceNotificationsV2 body silencing needs."""
    windows = [(epoch(w["startDate"]), epoch(w["endDate"]))
               for w in body.get("windows") or []
               if w.get("startDate") and w.get("endDate") and not MAINT_CANCELLED.match(w.get("status") or "")]
    circuits = []
    for i in body.get("serviceImpacts") or []:
        for cid in (i.get("circuitId"), i.get("altCircuitId")):
            if cid and circuit_key(cid) not in {circuit_key(c) for c in circuits}:
                circuits.append(cid)
    return {"id": str(body.get("schedMaintId") or ""), "status": body.get("status") or "",
            "windows": windows, "circuits": circuits}


def interface_blocks(lines: list[str]) -> list[tuple[str, str]]:
    """(interface name, block text) for each top-level 'interface X' section of a config."""
    blocks, name, buf = [], None, []
    for ln in lines:
        m = re.match(r"interface (?:preconfigure )?(\S+)", ln)
        if m:
            if name:
                blocks.append((name, "".join(buf)))
            name, buf = m.group(1), [ln]
        elif name and (ln.startswith((" ", "\t")) or not ln.strip()):
            buf.append(ln)
        elif name:
            blocks.append((name, "".join(buf)))
            name, buf = None, []
    if name:
        blocks.append((name, "".join(buf)))
    return blocks


def serial_in(text: str, serial: str) -> bool:
    return re.search(rf"(?<![0-9]){re.escape(serial)}(?![0-9])", text) is not None


def circuit_interfaces(lines: list[str], serial: str) -> list[dict]:
    """Interfaces whose config block names the circuit serial, plus their subinterfaces."""
    blocks = interface_blocks(lines)
    hit = [n for n, b in blocks if serial_in(b, serial)]
    out = []
    for n, b in blocks:
        parent = next((h for h in hit if n == h or n.startswith(h + ".")), None)
        if parent:
            m = re.search(r'^\s*description "?(.*?)"?\s*$', b, re.M)
            out.append({"ifname": n, "parent": parent if n != parent else None,
                        "description": m.group(1) if m else ""})
    return out


def if_tokens(name: str) -> set[str]:
    """'TenGigE0/0/0/18' -> {'TenGigE0/0/0/18', 'Te0/0/0/18'}; BDI/BVI/Vlan names stay as they are."""
    out = {name}
    for long, short in IF_SHORT:
        if name.startswith(long):
            out.add(short + name[len(long):])
    return out


def token_in(text: str, token: str) -> bool:
    """Interface name as a whole token: Te0/0/0/1 must not match Te0/0/0/18 (Te0/0/0/1.291 is fine)."""
    return re.search(rf"(?<![A-Za-z0-9/]){re.escape(token)}(?![0-9/])", text, re.I) is not None


def host_key(name: str) -> str:
    """'SGU.D3C-CORE1' and 'd3c-ncs-core1.infowest.net' both -> 'D3CCORE1'."""
    s = name.upper()
    if s.endswith(".INFOWEST.NET"):
        s = s[: -len(".INFOWEST.NET")]
    s = re.sub(r"^[A-Z]{2,4}\.", "", s)          # Icinga region prefix (SGU., LAX., SLC.)
    s = re.sub(r"-?NCS-?", "-", s)
    return re.sub(r"[^A-Z0-9]", "", s)


def icinga_hosts_for(device: dict, hosts: list[dict]) -> tuple[list[dict], str]:
    """Icinga host(s) for a LibreNMS device: same address first, else the one host with the same name
    key. The name key drops the region prefix, so several sites' hosts can share it (seven Icinga hosts
    are TWR-ASR); a name match on more than one host is ambiguous and returns none, with the reason."""
    by_addr = [h for h in hosts if h.get("address") and h["address"] == device.get("hostname")]
    if by_addr:
        return by_addr, ""
    key = host_key(device.get("sysName") or "")
    by_name = [h for h in hosts if key and key in {host_key(h.get("name") or ""), host_key(h.get("display_name") or "")}]
    if len(by_name) > 1:
        return [], f"name matches {len(by_name)} Icinga hosts ({', '.join(sorted(h['name'] for h in by_name))})"
    return by_name, ""


def services_for(services: list[dict], host: str, ifnames: list[str], serial: str) -> list[dict]:
    """Services on a host whose name, display name or check arguments name the interface or circuit."""
    toks = set().union(*(if_tokens(n) for n in ifnames)) if ifnames else set()
    out = []
    for s in services:
        if s.get("host_name") != host:
            continue
        texts = [s.get("name") or "", s.get("display_name") or ""]
        texts += [str(v) for v in (s.get("vars") or {}).values() if isinstance(v, (str, int))]
        if any(serial_in(t, serial) for t in texts) or any(token_in(t, k) for t in texts for k in toks):
            out.append(s)
    return out


def pad_windows(windows: list[tuple[int, int]], before_min: int, after_min: int, now: int) -> list[tuple[int, int]]:
    """Widen each window; drop the ones already over."""
    return [(s - before_min * 60, e + after_min * 60) for s, e in windows if e + after_min * 60 > now]


def icinga_results(raw) -> list[dict]:
    rows = raw.get("results", raw) if isinstance(raw, dict) else raw or []
    return [{**(r.get("attrs") or {}), "name": (r.get("attrs") or {}).get("name") or r.get("name")} for r in rows]


def tagged_downtimes(maint_id: str) -> list[dict]:
    icinga = sibling("icinga-api", "icinga.py")
    rows = run_cli([icinga, "downtimes", "--json"]) or []
    tag = MAINT_TAG.format(maint_id)
    return [r for r in rows if tag in (r.get("comment") or "")]


def circuit_ends(serial: str) -> tuple[list[dict], int]:
    """Routers whose backed-up config names the circuit serial, with the interfaces that carry it,
    and how many configs named it at all (a hit with no interface block is warned about)."""
    librenms = sibling("librenms-api", "librenms.py")
    devices = run_cli([librenms, "config-search", serial, "--json"]) or []
    rows = []
    for d in devices:
        rc, text, err = run_cli([librenms, "config", d["hostname"], "--section", "^interface "], False)
        if rc != 0:
            print(f"  ! {d.get('sysName') or d['hostname']}: config not readable ({(err or text).strip()[-200:]})",
                  file=sys.stderr)
            continue
        ifs = circuit_interfaces(text.splitlines(keepends=True), serial)
        if ifs:
            rows.append({"device": d, "interfaces": ifs})
        else:
            # config-search reads the raw config; `config` masks long secret-shaped runs, which can
            # swallow a long circuit ID ('440/KQGN/123456/LUMN/SLC/D3C'), or the ID sits outside an
            # interface block.
            print(f"  ! {d.get('sysName') or d['hostname']}: its config names {serial}, but no interface "
                  f"block does (the ID may be masked as <redacted>, or outside an interface): check by hand",
                  file=sys.stderr)
    return rows, len(devices)


def maint_targets(maint: dict, icinga: str) -> tuple[list[str], list[str]]:
    """Icinga service names on our end of the maintenance's circuits, and the circuit IDs found."""
    found, missing = [], []
    for cid in maint["circuits"]:
        serial = circuit_key(cid)
        rows, hits = circuit_ends(serial)
        (found if rows else missing).append({"circuit": cid, "serial": serial, "ends": rows, "hits": hits})

    print(f"Lumen maintenance {maint['id']}: {len(maint['circuits'])} circuit(s)")
    for c in found:
        for e in c["ends"]:
            names = ", ".join(i["ifname"] for i in e["interfaces"])
            print(f"  {c['circuit']}: {e['device'].get('sysName')} {names}")
    for c in missing:
        if not c["hits"]:
            print(f"  {c['circuit']}: no router config names {c['serial']} (not ours, or the description lacks the ID)")
    if not found:
        sys.exit("no interface carries these circuits: nothing to silence")

    hosts = icinga_results(run_cli([icinga, "raw", "objects/hosts", "--data",
                                    json.dumps({"attrs": ["name", "display_name", "address"]})]))
    targets, unmapped = [], []
    for c in found:
        for e in c["ends"]:
            hs, why = icinga_hosts_for(e["device"], hosts)
            if not hs:
                unmapped.append(f"{e['device'].get('sysName')}" + (f": {why}" if why else ": no Icinga host"))
                continue
            raw = run_cli([icinga, "raw", "objects/services", "--data", json.dumps({
                "filter": "host.name in hn", "filter_vars": {"hn": [h["name"] for h in hs]},
                "attrs": ["name", "display_name", "host_name", "vars"]})])
            svcs = icinga_results(raw)
            for h in hs:
                hits = services_for(svcs, h["name"], [i["ifname"] for i in e["interfaces"]], c["serial"])
                targets += [f"{h['name']}!{s['name']}" for s in hits]
                if not hits:
                    unmapped.append(f"{h['name']} (no service names {', '.join(i['ifname'] for i in e['interfaces'])})")
    for u in unmapped:
        print(f"  ! not silenced: {u}")
    return sorted(set(targets)), [c["circuit"] for c in found]


def remove_downtimes(icinga: str, rows: list[dict], author: str) -> None:
    for r in rows:
        rc, out, err = run_cli([icinga, "remove-downtime", r["name"], "--author", author, "--yes"], False)
        print(f"  removed {r['name']}" if rc == 0 else f"  FAILED to remove {r['name']}: {(err or out).strip()[-300:]}")


def cmd_maint_silence(a) -> None:
    if a.yes and os.environ.get("LUMEN_ENV") == "sandbox":
        # Sandbox notices must not schedule or remove downtimes in production Icinga.
        sys.exit("maint-silence --yes changes production Icinga: not in sandbox mode (drop --yes for a dry run).")
    starts, ends = a.start or [], a.end or []
    if len(starts) != len(ends):
        sys.exit("give --start and --end in pairs, one pair per window")
    if a.payload:
        maint = maint_from_payload(json.loads(Path(a.payload).read_text(encoding="utf-8")))
        if a.id:
            maint["id"] = a.id
    else:
        if not (a.id and (a.cancel or (a.circuit and starts))):
            sys.exit("give --payload FILE, or --id with --circuit/--start/--end (or --id with --cancel)")
        maint = {"id": a.id, "status": "", "circuits": a.circuit or [],
                 "windows": [(epoch(s), epoch(e)) for s, e in zip(starts, ends)]}
    if not maint["id"]:
        sys.exit("no maintenance id: pass --id (the schedMaintId)")
    icinga = sibling("icinga-api", "icinga.py")
    tag = MAINT_TAG.format(maint["id"])
    existing = tagged_downtimes(maint["id"])
    if existing:
        print(f"{len(existing)} Icinga downtime(s) already carry {tag}:")
        for r in existing:
            print(f"  {r['name']}  {r.get('start_time')} -> {r.get('end_time')}")

    if a.cancel or MAINT_CANCELLED.match(maint["status"]):
        if not existing:
            print(f"Maintenance {maint['id']} is cancelled and no downtime carries {tag}: nothing to do.")
        elif not a.yes:
            print("dry run: --yes removes them")
        else:
            remove_downtimes(icinga, existing, a.author)
        return

    # A notice that isn't cancelled but has no usable window (dates TBD) changes nothing: the existing
    # downtimes stay until a notice with a window, or a cancel, arrives.
    if not maint["windows"]:
        sys.exit("the notice has no window with both a start and an end: nothing changed")
    windows = pad_windows(maint["windows"], a.before, a.after, int(time.time()))
    if not windows:
        sys.exit("every maintenance window is already over: nothing changed")

    # Schedule the new windows before removing the old ones, so a failure part way leaves the old
    # downtimes in place rather than the circuits unsilenced mid-maintenance.
    targets, cids = maint_targets(maint, icinga)
    if not targets:
        sys.exit("no Icinga service matched: nothing changed (check the names above)")
    print(f"Icinga services to silence ({len(targets)}):")
    for t in targets:
        print(f"  {t}")

    for s, e in windows:
        print(f"\nWindow {local_time(datetime.fromtimestamp(s, timezone.utc).isoformat())} -> "
              f"{local_time(datetime.fromtimestamp(e, timezone.utc).isoformat())} "
              f"(Lumen's window plus {a.before} min before, {a.after} min after)")
        cmd = [icinga, "downtime", "--filter", "service.__name in names", "--var", f"names:={json.dumps(targets)}",
               "--type", "Service", "--start", str(s), "--end", str(e), "--author", a.author,
               "--comment", f"Lumen maintenance {maint['id']} on {', '.join(cids)} {tag}",
               "--max-objects", str(max(25, len(targets)))]
        if a.yes:
            cmd.append("--yes")
        rc, out, err = run_cli(cmd, False)
        sys.stdout.write(out)
        sys.stderr.write(err)
        if rc != 0:
            sys.exit(f"scheduling failed (exit {rc}); the existing {tag} downtimes were left as they are")

    if existing:
        if a.yes:
            print(f"\nRemoving the {len(existing)} earlier {tag} downtime(s) the new window(s) replace:")
            remove_downtimes(icinga, existing, a.author)
        else:
            print(f"\ndry run: with --yes the {len(existing)} earlier {tag} downtime(s) are removed "
                  f"after the new window(s) are scheduled")


# --- ticket drafting (our monitoring saw a Lumen circuit go down) -----------------------------

# The label must stand alone: 'VCID 1234567' (a pseudowire) is not a circuit ID.
_CID_LABEL = r"(?<![A-Za-z])(?:CLCID|CircuitID|Circuit\s*ID|CID)"
CID_RES = [
    r"Lumen\s*(?:SLC\s*UNI\s*)?CID\s*[:#]?\s*([0-9]{7,})",
    _CID_LABEL + r"\s*[:#/]?\s*([0-9]{2}[./][A-Z]{4}[./][0-9]{5,7}(?:[./]{1,2}[A-Z]{2,4})?)(?![0-9A-Za-z])",
    _CID_LABEL + r"\s*[:#/]?\s*([A-Z]{2}/[A-Z]{4}/[0-9]{5,7}/[A-Z]{3,4})(?![0-9A-Za-z])",
    _CID_LABEL + r"\s*[:#/]\s*([A-Z]{4}[0-9]{4,})",
    r"(?<![A-Za-z])ServiceID\s*#\s*([0-9]{7,})",
    _CID_LABEL + r"\s*[:#/]?\s*([0-9]{7,})",
]
LUMEN_MARK = re.compile(r"lumen|level\s*-?\s*3|\blvl3\b|centurylink|qwest", re.I)


def cid_from_text(text: str) -> str | None:
    """The circuit ID as an interface description or check output writes it."""
    for rx in CID_RES:
        m = re.search(rx, text or "", re.I)
        if m:
            return m.group(1).rstrip("./")
    return None


def cids_from_text(text: str, skip_uni: bool = False) -> list[str]:
    """Every circuit ID a description names (one service often carries a CircuitID and a ServiceID).
    skip_uni leaves out UNI ServiceIDs: one UNI carries several EVCs, so it can't join two ports into one circuit."""
    out, seen = [], set()
    for rx in CID_RES:
        for m in re.finditer(rx, text or "", re.I):
            if skip_uni and re.search(r"UNI[-\s]*$", (text or "")[max(0, m.start() - 8):m.start()], re.I):
                continue
            cid = m.group(1).rstrip("./")
            if circuit_key(cid) not in seen:
                seen.add(circuit_key(cid))
                out.append(cid)
    return out


def lumen_service_id(cid: str) -> str:
    """CABS IDs go to Lumen dotted ('69/KGFS/493568//MS' -> '69.KGFS.493568..MS'); others as written."""
    m = re.fullmatch(r"([0-9]{2})[./]([A-Z]{4})[./]([0-9]{5,7})[./]{1,2}([A-Z]{2,4})", cid.upper())
    return f"{m.group(1)}.{m.group(2)}.{m.group(3)}..{m.group(4)}" if m else cid


def resolve_device(name: str) -> str:
    """A LibreNMS host for a LibreNMS name/IP or an Icinga host name ('SGU.D3C-CORE1')."""
    librenms = sibling("librenms-api", "librenms.py")
    rc, _, _ = run_cli([librenms, "config", name, "--grep", "^hostname"], False)
    if rc == 0:
        return name
    devs = run_cli([librenms, "devices", "--json"]) or []
    devs = devs if isinstance(devs, list) else devs.get("devices", [])
    key = host_key(name)
    hits = [d for d in devs if key and host_key(d.get("sysName") or "") == key]
    if len(hits) != 1:
        sys.exit(f"can't find {name} in LibreNMS ({len(hits)} name matches): pass its LibreNMS name or IP")
    return hits[0]["hostname"]


def port_state(host: str, ifname: str) -> dict | None:
    librenms = sibling("librenms-api", "librenms.py")
    numbers = re.sub(r"^[A-Za-z-]+", "", ifname)          # '0/0/0/4' matches Hu0/0/0/4 and HundredGigE0/0/0/4
    rows = run_cli([librenms, "ports", host, "--search", numbers, "--json"]) or []
    toks = {t.lower() for t in if_tokens(ifname)}
    for r in rows:
        if (r.get("ifName") or "").lower() in toks:
            return r
    return None


def describe_end(end: dict) -> dict:
    """One end's port state from LibreNMS: {'text', 'oper', 'admin'} (None when LibreNMS has no row)."""
    d, main = end["device"], end["interfaces"][0]
    st = port_state(d["hostname"], main["ifname"])
    name = (d.get("sysName") or d["hostname"]).replace(".infowest.net", "")
    if not st:
        return {"text": f"{name} {main['ifname']}: no LibreNMS port data", "oper": None, "admin": None}
    errs = (st.get("ifInErrors_delta") or 0) + (st.get("ifOutErrors_delta") or 0)
    return {"text": f"{name} {main['ifname']}: oper {st.get('ifOperStatus')}, admin {st.get('ifAdminStatus')}"
                    + (f", {errs} errors in the last poll" if errs else ""),
            "oper": st.get("ifOperStatus"), "admin": st.get("ifAdminStatus")}


def draft_note(cid: str, started: str, ends: list[dict], extra: str | None) -> str:
    lines = [f"InfoWest monitoring shows circuit {cid} down since {started.replace('T', ' ').rstrip('Z')} UTC."]
    if ends:
        lines.append("Our ends as of now: " + "; ".join(e["text"] for e in ends) + ".")
    if ends and all(e["admin"] == "up" for e in ends):
        lines.append("Our port is admin up; we haven't changed anything on it." if len(ends) == 1 else
                     ("Both" if len(ends) == 2 else f"All {len(ends)}") +
                     " our ports are admin up; we haven't changed anything on them.")
    if extra:
        lines.append(extra)
    lines.append("Please test toward both ends and update this ticket.")
    return " ".join(lines)


def _ticket_closed(t: dict) -> bool:
    return bool(t.get("ticketClosed")) or re.search(r"clos", t.get("notificationType") or "", re.I) is not None


def open_lumen_tickets(service: str) -> tuple[list[str] | None, str]:
    """Lumen tickets on this service with activity in the last 14 days that aren't closed, or None and why
    Lumen couldn't be asked. The summary's notificationType is the case type ('Customer Trouble'), not the
    event, so each ticket's detail decides whether it is closed."""
    if not ((os.environ.get("LUMEN_SA_CLIENT_ID") and os.environ.get("LUMEN_SA_CLIENT_SECRET"))
            or (os.environ.get("LUMEN_CLIENT_ID") and os.environ.get("LUMEN_CLIENT_SECRET"))):
        return None, "no Lumen key here"
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            api = Lumen(sa=True)
            since = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
            resp = api.get(f"{TT}/ticket/notifications", {"createdAfter": since, "includeReadNotifications": "true",
                                                          "serviceIdentifier": service, "pageNumber": 1,
                                                          "pageSize": 500})
            body = resp.get("ExternalApiGetNotificationSummaryResponse") or resp
            ids = sorted({n.get("identifier") for n in body.get("notificationSummary") or []
                          if n.get("recordType", "ticket") == "ticket" and n.get("identifier")})
            out = []
            for ident in ids:
                if not TICKET_ID.fullmatch(ident):
                    out.append(ident)          # can't ask about it safely: count it as open, a person looks
                elif not _ticket_closed(ticket_detail(api, ident)):
                    out.append(ident)
    except SystemExit as e:
        return None, f"Lumen didn't answer ({str(e.code or err.getvalue()).strip()[-200:]})"
    except OSError as e:                       # URLError and timeouts
        return None, f"Lumen not reachable ({e})"
    return out, ""


def active_maintenance(serial: str) -> list[dict] | None:
    """Icinga downtimes from maint-silence that cover this circuit now; None if Icinga can't be asked."""
    icinga = sibling("icinga-api", "icinga.py")
    try:
        rc, out, _ = run_cli([icinga, "downtimes", "--active", "--json", "--timeout", "15"], False, timeout=40)
    except SystemExit:                         # run_cli exits on a timeout
        return None
    if rc != 0:
        return None
    try:
        rows = json.loads(out or "[]")
    except json.JSONDecodeError:
        return None
    return [r for r in rows if "[lumen-maint-" in (r.get("comment") or "") and serial_in(r.get("comment") or "", serial)]


def cmd_ticket_draft(a) -> None:
    marked = True
    if a.circuit:
        cid = a.circuit
    elif a.device and a.interface:
        host = resolve_device(a.device)
        rc, text, err = run_cli([sibling("librenms-api", "librenms.py"), "config", host, "--section", "^interface "], False)
        if rc != 0:
            sys.exit(f"config for {host} not readable: {(err or text).strip()[-300:]}")
        blocks = dict(interface_blocks(text.splitlines(keepends=True)))
        toks = {t.lower() for t in if_tokens(a.interface)}
        name = next((n for n in blocks if any(t.lower() in toks for t in if_tokens(n))), None)
        if not name:
            sys.exit(f"{host} has no interface {a.interface} in its backed-up config")
        parent = name.split(".")[0]
        own, up = blocks.get(name, ""), blocks.get(parent, "")
        cid = cid_from_text(own) or cid_from_text(up)
        if not cid:
            if "<redacted>" in own + up:
                sys.exit(f"{host} {name}: part of its description is masked as <redacted> (a long circuit ID looks "
                         f"like a secret to the config masking): read the ID from NetBox and pass --circuit")
            sys.exit(f"{host} {name}'s description names no circuit ID: not a carrier circuit, or add the CID to it")
        marked = bool(LUMEN_MARK.search(own + up))
    else:
        sys.exit("give --circuit CID, or --device HOST --interface IF")
    serial = circuit_key(cid)
    service = a.service or lumen_service_id(cid)
    started = a.started or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    maint = active_maintenance(serial)
    tickets, why = open_lumen_tickets(service)
    sandbox = os.environ.get("LUMEN_ENV") == "sandbox"
    me = ["lumen.py", "--sandbox"] if sandbox else ["lumen.py"]
    print(f"Circuit {cid} (Lumen service ID {service})")
    if sandbox:
        print("  (sandbox: the ticket check below asked Lumen's sandbox, not production)")
    if not marked:
        print("  ! the description doesn't say Lumen, Level 3, CenturyLink or Qwest: check this is a Lumen circuit")
    if maint is None:
        print("  ? Icinga not reachable (VPN?): couldn't check for a Lumen maintenance downtime")
    elif maint:
        print(f"  Covered by Lumen maintenance downtime: {maint[0].get('comment')}")
    if tickets is None:
        print(f"  ? {why}: couldn't check for an open Lumen ticket")
    elif tickets:
        print(f"  Lumen already has ticket(s) open on it: {', '.join(tickets)}. Add a note instead:")
        tid = tickets[0] if TICKET_ID.fullmatch(tickets[0]) else "<ticket ID>"
        print(f"    {' '.join(me)} ticket-note {tid} --note \"...\" --submit")
    if (maint or tickets) and not a.force:
        print("No draft: that already explains it (--force drafts anyway).")
        return

    ends, _ = circuit_ends(serial)
    if not ends:
        print(f"  ! no router config names {serial}; the note has no port evidence")
    states = [describe_end(e) for e in ends]
    for st in states:
        print(f"  {st['text']}")
    if states and all(st["oper"] == "up" for st in states):
        print("  ! LibreNMS shows every end up as of its last poll: check it's still down before sending")
    if any(st["admin"] == "down" for st in states):
        print("  ! one of our ports is admin down: that's ours, not Lumen's")
    note = draft_note(cid, started, states, a.extra)
    cmd = [*me, "ticket-open", "--service", service, "--symptom", a.symptom, "--note", note,
           "--started", started]
    print("\nDraft (a person checks it, then adds --submit):")
    print("  " + " ".join(shlex.quote(c) for c in cmd))
    if a.validate:
        a2 = argparse.Namespace(**{**vars(a), "service": service, "note": note, "started": started,
                                   "customer_ticket": None, "ended": None, "local_equipment_ok": False,
                                   "submit": False})
        print()
        cmd_ticket_open(a2)


# --- utilization vs cost (Kentik flow on border routers, LibreNMS elsewhere) ----------------------

def load_costs(path: str | None) -> dict[str, dict]:
    """Monthly cost per circuit from a CSV (circuit,monthly[,capacity_gbps][,note]) or JSON
    ({circuit: amount} or {circuit: {monthly, capacity_gbps, note}}). Keyed by circuit_key.
    capacity_gbps is the service rate when it's below the port speed (a 1G service on a 10G port).
    Costs come from bills: keep the file out of git."""
    if not path:
        return {}
    text = Path(path).read_text(encoding="utf-8-sig")    # -sig: Excel's "CSV UTF-8" starts with a BOM
    out = {}
    if path.lower().endswith(".json"):
        items = [(c, v if isinstance(v, dict) else {"monthly": v}) for c, v in json.loads(text).items()]
    else:
        items = [(r["circuit"].strip(), r) for r in csv.DictReader(text.splitlines()) if (r.get("circuit") or "").strip()]
    def num(v, cid):
        t = str(v if v is not None else "").replace(",", "").replace("$", "").strip()
        if not t:
            return None
        try:
            return float(t)
        except ValueError:
            sys.exit(f"{path}: {cid}: {v!r} is not a number")
    for cid, r in items:
        out[circuit_key(cid)] = {"circuit": cid, "monthly": num(r.get("monthly"), cid),
                                 "capacity_gbps": num(r.get("capacity_gbps"), cid), "note": (r.get("note") or "").strip()}
    if not out:
        sys.exit(f"{path}: no circuits found (a CSV needs a 'circuit' header column)")
    return out


def kentik_json(args: list[str], timeout: int = 120):
    """kentik.py output, or None with a warning: without Kentik the report falls back to LibreNMS."""
    try:
        rc, out, err = run_cli([sibling("kentik-api", "kentik.py"), *args], False, timeout=timeout)
    except SystemExit as e:                               # run_cli exits on a timeout
        print(f"  ! kentik {args[0]}: {e}: LibreNMS rates only there", file=sys.stderr)
        return None
    if rc != 0:
        print(f"  ! kentik {args[0]} failed ({(err or out).strip()[-200:]}): LibreNMS rates only there",
              file=sys.stderr)
        return None
    try:
        return json.loads(out or "null")
    except json.JSONDecodeError:
        print(f"  ! kentik {args[0]} did not return JSON: LibreNMS rates only there", file=sys.stderr)
        return None


def kentik_device_map() -> dict[str, str]:
    """host_key -> Kentik device name, for the routers that send flow."""
    raw = kentik_json(["devices", "--json"]) or []
    devs = raw.get("devices", raw) if isinstance(raw, dict) else raw
    return {host_key(d.get("device_name") or d.get("name") or ""): d.get("device_name") or d.get("name")
            for d in devs if d.get("device_name") or d.get("name")}


def kentik_port_rates(device: str, since: str) -> dict[str, dict]:
    """ifName (lowercase) -> {'in_p95','in_max','out_p95','out_max'} in bits/s for one flow router."""
    out: dict[str, dict] = defaultdict(dict)
    for dim, side in (("InterfaceID_src", "in"), ("InterfaceID_dst", "out")):
        # 250 rows is Kentik's cap; ports are "TenGigE0/0/0/18 : \"description\" (snmp index)" (seen live)
        raw = kentik_json(["top", "-d", dim, "--device", device, "--since", since, "--sort", "p95",
                           "-n", "250", "--json"], timeout=300) or {}
        for bucket in raw.get("results") or []:
            for r in bucket.get("data") or []:
                port = r.get("input_port") if side == "in" else r.get("output_port")
                name = (port or "").split(" : ")[0].strip().lower()
                if name:
                    out[name][f"{side}_p95"] = r.get("p95th_bits_per_sec") or 0
                    out[name][f"{side}_max"] = r.get("max_bits_per_sec") or 0
    return dict(out)


def gbps(bps) -> str:
    return "-" if bps is None else f"{bps / 1e9:.1f}"


def circuit_usage(ends: list[dict], kentik_rates: dict[str, dict[str, dict]], kentik_names: dict[str, str]) -> dict:
    """Busiest direction over both ends, from two sources kept apart: Kentik's p95 (border routers only;
    0 where a port exports no flow) and LibreNMS's current rate (one poll). Peak is the higher.
    Capacity is the slower end's port speed: the circuit carries no more than that."""
    cap, p95, p95_at, now, now_at = None, None, None, None, None
    for e in ends:
        d, main = e["device"], e["interfaces"][0]
        try:
            st = port_state(d["hostname"], main["ifname"]) or {}
        except SystemExit as e:                           # run_cli exits on a timeout or failure
            print(f"  ! {d.get('sysName') or d['hostname']} {main['ifname']}: no port data ({e})", file=sys.stderr)
            st = {}
        if st.get("ifSpeed") and int(st["ifSpeed"]) > 0:
            cap = min(cap, int(st["ifSpeed"])) if cap else int(st["ifSpeed"])
        where = f"{(d.get('sysName') or d['hostname']).replace('.infowest.net', '')} {main['ifname']}"
        dev_rates = kentik_rates.get(kentik_names.get(host_key(d.get("sysName") or ""), ""), {})
        # flow can be recorded on the subinterface (Te0/0/0/18.291) rather than the parent port
        found = [dev_rates[t.lower()] for i in e["interfaces"] for t in if_tokens(i["ifname"]) if t.lower() in dev_rates]
        if found:
            v = max(float(r.get(k) or 0) for r in found for k in ("in_p95", "out_p95"))
            if p95 is None or v > p95:
                p95, p95_at = v, where
        if st:
            v = max(float(st.get("ifInOctets_rate") or 0), float(st.get("ifOutOctets_rate") or 0)) * 8
            if now is None or v > now:
                now, now_at = v, where
    vals = [v for v in (p95, now) if v is not None]
    # Kentik backs the peak only when its p95 set it; a higher single poll leaves the flag unconfirmed
    measured = bool(p95) and p95 >= (now or 0)
    return {"p95_bps": p95, "now_bps": now, "peak_bps": max(vals) if vals else None, "capacity_bps": cap,
            "where": p95_at if measured else now_at, "measured": measured}


def usage_flag(peak, cap, low: float, high: float, measured: bool) -> str:
    """HOT / UNDERUSED against capacity; '?' when the peak is a single LibreNMS poll, not Kentik's p95."""
    if peak is None or not cap:
        return ""
    pct = peak / cap
    flag = "HOT" if pct >= high else "UNDERUSED" if pct < low else ""
    return flag + ("?" if flag and not measured else "")


def cmd_utilization(a) -> None:
    costs = load_costs(a.costs)
    by_key: dict[str, str] = {}
    for cid in [*(a.circuit or []), *(c["circuit"] for c in costs.values())]:
        by_key.setdefault(circuit_key(cid), cid)          # '449418566' and 'BBEC/449418566' are one circuit
    circuits = list(by_key.values())
    if not circuits:
        sys.exit("give --circuit (repeatable) and/or --costs FILE listing the circuits")
    rows = utilization_rows(circuits, costs, a.since, a.low, a.high, a.no_kentik)
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"Wrote {len(rows)} rows to {a.csv}")
        return
    print(f"Lumen circuit use, busiest direction: Kentik {a.since} p95 (border routers) and LibreNMS's last poll")
    print(f"  {'circuit':<22} {'cap':>5} {'p95':>5} {'now':>5} {'use':>5}  {'monthly':>10} {'$/used G':>8}  {'flag':<10} busiest end")
    order = {"HOT": 0, "HOT?": 1, "UNDERUSED": 2, "UNDERUSED?": 3, "": 4}
    for r in sorted(rows, key=lambda r: (order.get(r["flag"], 4), r["circuit"])):
        print(f"  {r['circuit']:<22} {r['capacity_gbps']:>5} {r['kentik_p95_gbps']:>5} {r['librenms_now_gbps']:>5} "
              f"{r['pct']:>5}  {r['monthly']:>10} {r['per_used_gbps']:>8}  {r['flag']:<10} {r['where']}")
    print("  Gbps. use = the higher of p95 and now over capacity. A flag with ? rests on one LibreNMS poll\n"
          "  (no Kentik flow, or the poll beat Kentik's p95): check the port graph before acting on it.")


def utilization_rows(circuits: list[str], costs: dict, since: str, low: float, high: float,
                     no_kentik: bool = False) -> list[dict]:
    kentik_names = {} if no_kentik else kentik_device_map()
    kentik_rates: dict[str, dict] = {}
    rows = []
    for cid in circuits:
        serial = circuit_key(cid)
        try:
            ends, hits = circuit_ends(serial)
        except SystemExit as e:                           # run_cli exits on a timeout or failure
            print(f"  ! {cid}: ends not read ({e}): unmeasured", file=sys.stderr)
            ends, hits = [], 0
        for e in ends:
            kname = kentik_names.get(host_key(e["device"].get("sysName") or ""))
            if kname and kname not in kentik_rates:
                kentik_rates[kname] = kentik_port_rates(kname, since)
        u = circuit_usage(ends, kentik_rates, kentik_names) if ends else {
            "p95_bps": None, "now_bps": None, "peak_bps": None, "capacity_bps": None, "measured": False,
            "where": "a config names it but no interface does (masked ID?)" if hits else None}
        c = costs.get(serial) or {}
        cap = c["capacity_gbps"] * 1e9 if c.get("capacity_gbps") else u["capacity_bps"]
        monthly, peak = c.get("monthly"), u["peak_bps"]
        if monthly is None:
            per = "-"
        elif peak is None:
            per = "-"
        elif peak < 0.05e9:
            per = "idle"
        else:
            per = f"{monthly / (peak / 1e9):,.0f}"
        rows.append({"circuit": cid, "where": u["where"] or "not on any router config",
                     "capacity_gbps": gbps(cap), "kentik_p95_gbps": gbps(u["p95_bps"]),
                     "librenms_now_gbps": gbps(u["now_bps"]),
                     "pct": "-" if peak is None or not cap else f"{peak / cap * 100:.0f}%",
                     "monthly": "-" if monthly is None else f"{monthly:,.2f}", "per_used_gbps": per,
                     "flag": usage_flag(peak, cap, low / 100, high / 100, u["measured"]),
                     "note": c.get("note", "")})
    return rows

# --- circuit audit: router configs vs NetBox vs bills ---------------------------------------------

# Oxidized's search may be case-sensitive, so the common spellings are listed separately.
CARRIER_TERMS = ["Lumen", "LUMEN", "lumen", "CenturyLink", "CENTURYLINK", "Century Link", "Level3", "LEVEL3",
                 "Level 3", "LVL3", "Qwest", "QWEST", "CLCID", "KGFS", "KJFS", "KGGS", "KRGS"]
# Carrier names only: TDS and others use the same CABS ID format (64/KFGS/...), so an ID alone isn't Lumen.
CARRIER_RE = re.compile(r"lumen|century\s*link|level\s*3|lvl\s*3|qwest|clcid", re.I)
LOGICAL_IF = re.compile(r"^(BDI?|BVI|Vlan|Loopback|tunnel)", re.I)


def config_carrier_ports(devices: list[dict], blocks_by_host: dict[str, list[tuple[str, str]]],
                         extra_terms: list[str] | None = None) -> list[dict]:
    """Every interface whose description names a carrier (or an --search term), with its circuit ID (if any)."""
    extra = [t.lower() for t in extra_terms or []]
    rows = []
    for d in devices:
        for name, block in blocks_by_host.get(d["hostname"], []):
            m = re.search(r'^\s*description "?(.*?)"?\s*$', block, re.M)
            desc = m.group(1) if m else ""
            carrier = bool(CARRIER_RE.search(desc) or any(t in desc.lower() for t in extra))
            cid = cid_from_text(desc)
            if not carrier and not cid:
                continue
            # carrier False: an ID with no carrier name (another carrier's CABS ID, or a Lumen port whose
            # description lacks the name). Not audited as Lumen, but it stops "on no router" claims.
            aliases = [circuit_key(c) for c in cids_from_text(desc, skip_uni=True)]
            rows.append({"device": (d.get("sysName") or d["hostname"]).replace(".infowest.net", ""),
                         "ifname": name, "description": desc, "cid": cid, "carrier": carrier,
                         "key": circuit_key(cid) if cid else None, "aliases": aliases,
                         "masked": "<redacted>" in desc,
                         "shutdown": re.search(r"^\s*shutdown\s*$", block, re.M) is not None,
                         "logical": "." in name or bool(LOGICAL_IF.match(name)),
                         "status_word": (re.search(r"\b(DECOM\w*|DISCONNECT\w*|UPCOMING|FUTURE|SPARE|UNUSED)\b", desc, re.I)
                                         or [None])[0]})
    return rows


def audit_findings(ports: list[dict], netbox: dict[str, dict] | None, billed: dict[str, dict] | None) -> list[dict]:
    """Compare the circuits router configs carry with NetBox and the bills (each optional: None skips it)."""
    nb_by_key = {circuit_key(r.get("cid")): r for r in (netbox or {}).values()}
    others = {p["key"]: f"{p['device']} {p['ifname']}" for p in ports if p.get("carrier") is False and p["key"]}
    ports = [p for p in ports if p.get("carrier", True)]
    # IDs named on the same port are one circuit (e.g. an EVC's CircuitID and its ServiceID)
    canon: dict[str, str] = {}
    for p in ports:
        keys = p.get("aliases") or ([p["key"]] if p["key"] else [])
        if not keys:
            continue
        root = next((canon[k] for k in keys if k in canon), keys[0])
        for k in keys:
            old = canon.get(k)
            if old and old != root:
                canon.update({a: root for a, r in canon.items() if r == old})
            canon[k] = root
    aliases: dict[str, set[str]] = defaultdict(set)
    for k, r in canon.items():
        aliases[r].add(k)
    by_key: dict[str, list[dict]] = defaultdict(list)
    for p in ports:
        if p["key"]:
            by_key[canon.get(p["key"], p["key"])].append(p)
    out = []

    def add(kind, cid, where, note=""):
        out.append({"finding": kind, "circuit": cid, "where": where, "note": note})

    for key, ps in sorted(by_key.items()):
        ps = sorted(ps, key=lambda p: (p["device"], p["ifname"]))   # stable across runs, for drift
        phys = [p for p in ps if not p["logical"]] or ps
        cid = phys[0]["cid"]
        where = "; ".join(f"{p['device']} {p['ifname']}" for p in phys)
        devices = {p["device"] for p in ps}          # a far end named only on a subinterface still counts
        names = aliases.get(key) or {key}
        if len(names) > 1:
            also = []
            for p in ps:
                for c in cids_from_text(p["description"]):
                    if circuit_key(c) != circuit_key(cid) and c not in also:
                        also.append(c)
            cid = f"{cid} (also {', '.join(sorted(also))})"
        if netbox is not None and not names & set(nb_by_key):
            add("CONFIG_NOT_IN_NETBOX", cid, where)
        if billed is not None and not names & set(billed):
            add("CONFIG_NOT_BILLED", cid, where, "not in the bill list given")
        if len(devices) == 1:
            add("ONE_END_ONLY", cid, where, "the other end's description lacks the ID, or it ends off-net")
        elif len(devices) > 2:
            add("MORE_THAN_TWO_ENDS", cid, where, "a stale description on a moved or old port")
        for p in phys:
            if p["shutdown"]:
                add("PORT_SHUTDOWN", cid, f"{p['device']} {p['ifname']}", "admin down in config: still billed?")
            if p["status_word"]:
                add("DESCRIPTION_SAYS", cid, f"{p['device']} {p['ifname']}", p["status_word"].upper())
    for key, r in sorted(nb_by_key.items()):
        if key in others:
            add("NETBOX_NOT_IN_CONFIG", r.get("cid"), others[key], "named only where the description doesn't say Lumen")
        elif key not in canon:
            add("NETBOX_NOT_IN_CONFIG", r.get("cid"), "", "no router description names it")
    for key, b in sorted((billed or {}).items()):
        if key in others:
            add("BILLED_NOT_IN_CONFIG", b["circuit"], others[key],
                "named only where the description doesn't say Lumen: live, fix the description")
        elif key not in canon:
            add("BILLED_NOT_IN_CONFIG", b["circuit"], "", "on the bill, on no router: disconnected or undocumented")
    for p in ports:
        if p.get("masked") and not p["cid"]:
            add("CID_MASKED", "", f"{p['device']} {p['ifname']}",
                "the config read masks part of the description as <redacted>: read the ID from the router or NetBox")
        elif not p["cid"] and not p["logical"]:
            add("PORT_WITHOUT_CID", "", f"{p['device']} {p['ifname']}",
                f"{p['description'][:70]}" + (" [shutdown]" if p["shutdown"] else ""))
    return out


def cmd_circuit_audit(a) -> None:
    devices, ports = audit_ports(a.search)
    netbox = load_netbox(a.netbox) if a.netbox else None
    billed = load_costs(a.bills) if a.bills else None
    found = audit_findings(ports, netbox, billed)
    report_audit(a, devices, ports, netbox, billed, found)


def audit_ports(search: list[str] | None = None) -> tuple[dict, list[dict]]:
    """(routers with carrier text in their config, carrier ports) from the Oxidized backups."""
    librenms = sibling("librenms-api", "librenms.py")
    devices: dict[str, dict] = {}
    for term in search or CARRIER_TERMS:
        for d in run_cli([librenms, "config-search", term, "--json"]) or []:
            devices.setdefault(d["hostname"], d)
    blocks = {}
    for host, d in devices.items():
        try:
            rc, text, err = run_cli([librenms, "config", host, "--section", "^interface "], False)
        except SystemExit as e:                           # run_cli exits on a timeout: skip this router
            rc, text, err = 1, "", str(e)
        if rc != 0:
            print(f"  ! {d.get('sysName') or host}: config not readable ({(err or text).strip()[-150:]})", file=sys.stderr)
            d["_unread"] = True
            continue
        blocks[host] = interface_blocks(text.splitlines(keepends=True))
    return devices, config_carrier_ports(list(devices.values()), blocks, search)


def report_audit(a, devices, ports, netbox, billed, found) -> None:
    ports = [p for p in ports if p.get("carrier", True)]
    if a.json:
        print(json.dumps({"ports": ports, "findings": found}, indent=1))
        return
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["finding", "circuit", "where", "note"])
            w.writeheader()
            w.writerows(found)
        print(f"Wrote {len(found)} findings to {a.csv}")
    unread = [d.get("sysName") or h for h, d in devices.items() if d.get("_unread")]
    keys = {p["key"] for p in ports if p["key"]}
    if unread:
        print(f"! {len(unread)} router config(s) not read, so their ports are missing: {', '.join(unread)}")
    print(f"{len(devices)} routers, {len(ports)} carrier ports, {len(keys)} circuit IDs in configs; "
          + (f"{len(netbox)} NetBox circuits" if netbox is not None else "NetBox not given (no NetBox findings)")
          + (f"; {len(billed)} billed" if billed is not None else ""))
    if not a.csv:
        for kind in ("CONFIG_NOT_IN_NETBOX", "BILLED_NOT_IN_CONFIG", "NETBOX_NOT_IN_CONFIG", "CONFIG_NOT_BILLED",
                     "PORT_SHUTDOWN", "DESCRIPTION_SAYS", "MORE_THAN_TWO_ENDS", "ONE_END_ONLY",
                     "CID_MASKED", "PORT_WITHOUT_CID"):
            rows = [f for f in found if f["finding"] == kind]
            if rows:
                print(f"\n{kind} ({len(rows)})")
                for f in rows:
                    print("  " + "  ".join(x for x in (f["circuit"], f["where"], f["note"]) if x))


# --- drift: what changed since the last audit + utilization run --------------------------------------

def drift_snapshot(ports: list[dict], found: list[dict], usage: list[dict]) -> dict:
    return {"taken": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "ports": [{k: p[k] for k in ("device", "ifname", "cid", "description", "shutdown")}
                      for p in ports if p.get("carrier", True)],
            "findings": found,
            # no bill amounts in snapshots: they're kept for weeks and compared by flag and % only
            "usage": [{k: v for k, v in r.items() if k not in ("monthly", "per_used_gbps", "note")} for r in usage]}


def drift_diff(prev: dict, cur: dict, jump: int = 20) -> list[dict]:
    """Changes worth a look: carrier ports added/gone/shut/unshut/re-described, findings new/cleared,
    a usage flag changed, or use moved by `jump` points or more."""
    out = []

    def add(kind, what, detail=""):
        out.append({"change": kind, "what": what, "detail": detail})

    pk = lambda p: f"{p['device']} {p['ifname']}"  # noqa: E731
    old_p, new_p = {pk(p): p for p in prev.get("ports", [])}, {pk(p): p for p in cur.get("ports", [])}
    for k in sorted(new_p.keys() - old_p.keys()):
        add("PORT_NEW", k, new_p[k]["description"][:100])
    for k in sorted(old_p.keys() - new_p.keys()):
        add("PORT_GONE", k, old_p[k]["description"][:100])
    for k in sorted(new_p.keys() & old_p.keys()):
        o, n = old_p[k], new_p[k]
        if o["shutdown"] != n["shutdown"]:
            add("PORT_SHUT" if n["shutdown"] else "PORT_UNSHUT", k, n["cid"] or "")
        if o["description"] != n["description"]:
            add("PORT_REDESCRIBED", k, f"{o['description'][:60]!r} -> {n['description'][:60]!r}")
    fk = lambda f: (f["finding"], f["circuit"], f["where"])  # noqa: E731
    old_f, new_f = {fk(f) for f in prev.get("findings", [])}, {fk(f) for f in cur.get("findings", [])}
    for f in sorted(new_f - old_f):
        add("FINDING_NEW", f"{f[0]} {f[1]}".strip(), f[2])
    for f in sorted(old_f - new_f):
        add("FINDING_CLEARED", f"{f[0]} {f[1]}".strip(), f[2])
    pct = lambda r: int(r["pct"].rstrip("%")) if r.get("pct", "-") not in ("-", "") else None  # noqa: E731
    old_u = {r["circuit"]: r for r in prev.get("usage", [])}
    for r in cur.get("usage", []):
        o = old_u.get(r["circuit"])
        # unmeasured on either side ('-') isn't a change in use
        if not o or pct(o) is None or pct(r) is None:
            continue
        if o["flag"].rstrip("?") != r["flag"].rstrip("?"):
            add("USE_FLAG", r["circuit"], f"{o['flag'] or 'ok'} -> {r['flag'] or 'ok'} ({o['pct']} -> {r['pct']})")
        elif pct(o) is not None and pct(r) is not None and abs(pct(r) - pct(o)) >= jump:
            add("USE_MOVED", r["circuit"], f"{o['pct']} -> {r['pct']}")
    return out


def cmd_drift(a) -> None:
    state = Path(a.state)
    state.mkdir(parents=True, exist_ok=True)
    latest = state / "latest.json"
    prev = json.loads(latest.read_text(encoding="utf-8")) if latest.exists() else None
    devices, ports = audit_ports(a.search)
    if not ports:
        sys.exit("no carrier ports read from the configs: not saving an empty snapshot (LibreNMS/Oxidized down?)")
    unread = [d.get("sysName") or h for h, d in devices.items() if d.get("_unread")]
    if unread and not a.allow_partial:
        sys.exit(f"{len(unread)} router config(s) not read ({', '.join(unread)}): not saving a snapshot that would "
                 "show their ports as gone. Re-run, or pass --allow-partial.")
    netbox = load_netbox(a.netbox) if a.netbox else None
    billed = load_costs(a.bills) if a.bills else None
    found = audit_findings(ports, netbox, billed)
    usage = []
    if not a.no_utilization:
        costs = load_costs(a.costs)
        live = [p["cid"] for p in ports if p["cid"] and p.get("carrier", True) and not p["shutdown"] and not p["logical"]]
        circuits = list(dict.fromkeys([*(c["circuit"] for c in costs.values()), *live]))
        seen, uniq = set(), []
        for c in circuits:
            if circuit_key(c) not in seen:
                seen.add(circuit_key(c))
                uniq.append(c)
        usage = utilization_rows(uniq, costs, a.since, a.low, a.high, a.no_kentik)
    cur = drift_snapshot(ports, found, usage)
    if a.no_utilization and prev:
        cur["usage"] = prev.get("usage", [])  # keep the last measured use for the next full run to compare with
    changes = drift_diff(prev, cur, a.jump) if prev else []
    stamp = cur["taken"][:10]
    (state / f"drift-{stamp}.json").write_text(json.dumps(cur, indent=1), encoding="utf-8")
    latest.write_text(json.dumps(cur, indent=1), encoding="utf-8")
    if a.json:
        print(json.dumps({"since": prev and prev["taken"], "taken": cur["taken"], "changes": changes}, indent=1))
        return
    if not prev:
        print(f"Baseline saved ({len(ports)} carrier ports, {len(found)} findings, {len(usage)} circuits measured) "
              f"in {state}. The next run reports what changed.")
        return
    if not changes:
        print(f"No changes since {prev['taken']} ({len(ports)} carrier ports, {len(usage)} circuits measured).")
        return
    print(f"{len(changes)} change(s) since {prev['taken']}:")
    for kind in ("PORT_NEW", "PORT_GONE", "PORT_SHUT", "PORT_UNSHUT", "PORT_REDESCRIBED", "USE_FLAG", "USE_MOVED",
                 "FINDING_NEW", "FINDING_CLEARED"):
        rows = [c for c in changes if c["change"] == kind]
        if rows:
            print(f"\n{kind} ({len(rows)})")
            for c in rows:
                print("  " + "  ".join(x for x in (c["what"], c["detail"]) if x))


def cmd_token(a) -> None:
    api = Lumen()
    api.token()
    print(json.dumps({"base": api.base, **api.token_info}, indent=1))


def cmd_get(a) -> None:
    kv = lambda items: dict(i.split("=", 1) for i in items or [])
    print(json.dumps(Lumen().get(a.path, kv(a.param), kv(a.header)), indent=1))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sandbox", action="store_true",
                   help="use the Sandbox key (LUMEN_SANDBOX_*) against api-test.lumen.com; also LUMEN_ENV=sandbox. "
                        "Only Lumen changes: Icinga, LibreNMS, Kentik and NetBox stay production")
    sub = p.add_subparsers(dest="cmd", required=True)
    pt = sub.add_parser("token", help="get an OAuth token and show its status and API products")
    pt.set_defaults(fn=cmd_token)
    pg = sub.add_parser("get", help="raw GET against the Lumen API (JSON out)")
    pg.add_argument("path", help="e.g. /customer/v1/services")
    pg.add_argument("--param", action="append", help="query parameter k=v (repeatable)")
    pg.add_argument("--header", action="append", help="header k=v, e.g. x-billing-account-number=5-XXXX")
    pg.set_defaults(fn=cmd_get)
    pp = sub.add_parser("pull", help="fetch inventory and bills from Lumen into a folder")
    pp.add_argument("--customer", required=True, help="Lumen customer number (BusOrg), e.g. 1-ABCDE")
    pp.add_argument("--ban", required=True, help="billing account number, e.g. 5-XXXXXXX")
    pp.add_argument("--months", type=int, default=3, help="months of invoices to fetch, counted back from this month")
    pp.add_argument("--details", action="store_true", help="fetch per-service details (component PIIDs)")
    pp.add_argument("--out", required=True)
    pp.set_defaults(fn=cmd_pull)
    pr = sub.add_parser("recon", help="compare saved inventory and bills")
    pr.add_argument("--data", required=True)
    pr.add_argument("--netbox", help="JSON export of NetBox circuits for provider Lumen")
    pr.add_argument("--intacct", help="JSON of Intacct AP bills ({'bills': [{billNumber, billDate, total, vendor, vendorId}]})")
    pr.add_argument("--ap-vendor", nargs="*", default=[],
                    help="Intacct vendor IDs billed on this BAN; their AP bills missing from Lumen are reported")
    pr.add_argument("--threshold", type=float, default=1.0, help="min MRC change to report (USD)")
    pr.add_argument("--csv", help="write findings to this CSV")
    pr.set_defaults(fn=cmd_recon)

    # Ticketing (Service Assurance key)
    who = argparse.ArgumentParser(add_help=False)
    who.add_argument("--contact-name", help="default LUMEN_CONTACT_NAME")
    who.add_argument("--contact-email", help="default LUMEN_CONTACT_EMAIL")
    who.add_argument("--contact-phone", help="default LUMEN_CONTACT_PHONE (10 digits)")
    who.add_argument("--contact-country", default="001", help="phone country code (default 001)")
    write = argparse.ArgumentParser(add_help=False)
    write.add_argument("--submit", action="store_true",
                       help="apply it at Lumen; without this Lumen only validates the request")
    tk = sub.add_parser("ticketable", help="services Lumen accepts trouble tickets on")
    tk.add_argument("--customer", required=True, help="Lumen customer number (BusOrg), e.g. 1-ABCDE")
    tk.add_argument("--netbox", help="NetBox circuits export to match against")
    tk.add_argument("--json", action="store_true")
    tk.set_defaults(fn=cmd_ticketable)
    tl = sub.add_parser("tickets", help="recent ticket activity, one line per ticket")
    tl.add_argument("--since", type=int, default=7, help="days back (default 7)")
    tl.add_argument("--service", help="only this Lumen service ID")
    tl.add_argument("--changes", action="store_true", help="include scheduled-maintenance notifications")
    tl.add_argument("--details", action="store_true", help="fetch each ticket's status (one call per ticket; may mark its notification read)")
    tl.add_argument("--potential", action="store_true", help="only potential troubles (Lumen-detected)")
    tl.set_defaults(fn=cmd_tickets)
    ts = sub.add_parser("ticket-show", help="one ticket's status and note history")
    ts.add_argument("ticket")
    ts.add_argument("--json", action="store_true")
    ts.set_defaults(fn=cmd_ticket_show)
    tm = sub.add_parser("ticket-metadata", parents=[who], help="symptoms and required fields for a new ticket")
    tm.add_argument("service", help="parent service ID (from ticketable)")
    tm.add_argument("--json", action="store_true")
    tm.set_defaults(fn=cmd_ticket_metadata)
    to = sub.add_parser("ticket-open", parents=[who, write], help="open a trouble ticket (validates unless --submit)")
    to.add_argument("--service", required=True, help="parent service ID (from ticketable)")
    to.add_argument("--symptom", required=True, help="exactly as ticket-metadata lists it")
    to.add_argument("--note", required=True, help="what's wrong and what we've checked")
    to.add_argument("--customer-ticket", help="our own ticket or ClickUp ID")
    to.add_argument("--started", help="trouble start, ISO 8601 UTC (default now)")
    to.add_argument("--ended", help="trouble end, ISO 8601 UTC, if it's no longer ongoing")
    to.add_argument("--local-equipment-ok", action="store_true",
                    help="we've checked our own equipment (required by some services' metadata)")
    to.set_defaults(fn=cmd_ticket_open)
    tn = sub.add_parser("ticket-note", parents=[who, write], help="add a note to an open ticket")
    tn.add_argument("ticket")
    tn.add_argument("--note", required=True)
    tn.add_argument("--close", action="store_true", help="also ask Lumen to close the ticket now")
    tn.set_defaults(fn=cmd_ticket_note)
    te = sub.add_parser("ticket-escalate", parents=[who, write], help="escalate a ticket (once an hour, up to level 5)")
    te.add_argument("ticket")
    te.add_argument("--reason", required=True)
    te.add_argument("--callback", action="store_true", help="ask a Lumen manager to call the contact")
    te.set_defaults(fn=cmd_ticket_escalate)
    td = sub.add_parser("ticket-dismiss", parents=[who, write],
                        help="dismiss a potential trouble (prints the request unless --submit)")
    td.add_argument("ticket")
    td.add_argument("--note", required=True, help="why it isn't a problem")
    td.set_defaults(fn=cmd_ticket_dismiss)
    tc = sub.add_parser("ticket-convert", parents=[who, write],
                        help="turn a potential trouble into a customer trouble ticket (prints unless --submit)")
    tc.add_argument("ticket")
    tc.add_argument("--service", required=True, help="parent service ID")
    tc.add_argument("--symptom", required=True, help="exactly as ticket-metadata lists it")
    tc.add_argument("--note", required=True)
    tc.add_argument("--customer-ticket", help="our own ticket or ClickUp ID")
    tc.add_argument("--local-equipment-ok", action="store_true")
    tc.set_defaults(fn=cmd_ticket_convert)

    pdf = sub.add_parser("invoice-pdf", help="download invoice PDFs (skips ones already saved)")
    pdf.add_argument("--ban", required=True, help="billing account number")
    pdf.add_argument("--invoice", nargs="+", help="invoice numbers (default: every invoice in --months)")
    pdf.add_argument("--months", type=int, default=3)
    pdf.add_argument("--out", required=True)
    pdf.add_argument("--force", action="store_true", help="download again even if saved")
    pdf.set_defaults(fn=cmd_invoice_pdf)

    po = sub.add_parser("orders", help="list Lumen orders (last six years by default)")
    po.add_argument("--customer", required=True, help="Lumen customer number (BusOrg), e.g. 1-ABCDE")
    po.add_argument("--status", nargs="+", help='e.g. "In Progress" Complete Canceled Rejected')
    po.add_argument("--since", type=int, help="only orders updated in the last N days")
    po.add_argument("--ban", help="only this billing account")
    po.add_argument("--json", action="store_true")
    po.set_defaults(fn=cmd_orders)
    ps = sub.add_parser("order-show", help="one order: per-circuit dates, milestones, Lumen notes")
    ps.add_argument("order")
    ps.add_argument("--customer", required=True)
    ps.add_argument("--json", action="store_true")
    ps.set_defaults(fn=cmd_order_show)
    pc = sub.add_parser("order-check", help="flag late orders, early billing and NetBox gaps")
    pc.add_argument("--customer", required=True)
    pc.add_argument("--months", type=int, default=12, help="orders updated in the last N months (default 12)")
    pc.add_argument("--netbox", help="NetBox Lumen circuits export (enables the NetBox checks)")
    pc.add_argument("--csv", help="write findings to this CSV")
    pc.set_defaults(fn=cmd_order_check)
    pm = sub.add_parser("maint-silence", help="put Icinga services on a maintenance's circuits into downtime")
    pm.add_argument("--payload", help="the maintenance notification body (JSON file)")
    pm.add_argument("--id", help="Lumen schedMaintId (taken from --payload when given)")
    pm.add_argument("--circuit", action="append", help="circuit ID (repeatable), without --payload")
    pm.add_argument("--start", action="append", help="window start, UTC ISO-8601 as Lumen sends it "
                    "(repeatable, paired with --end: one pair per window)")
    pm.add_argument("--end", action="append", help="window end, UTC ISO-8601 (repeatable)")
    pm.add_argument("--before", type=int, default=15, help="minutes of downtime before the window (default 15)")
    pm.add_argument("--after", type=int, default=30, help="minutes after the window (default 30)")
    pm.add_argument("--cancel", action="store_true", help="remove this maintenance's downtimes")
    pm.add_argument("--author", required=True, help="your login, recorded on the Icinga downtime")
    pm.add_argument("--yes", action="store_true", help="schedule or remove the downtime (default is a dry run)")
    pm.set_defaults(fn=cmd_maint_silence)
    tdr = sub.add_parser("ticket-draft", parents=[who],
                         help="our side saw a Lumen circuit go down: gather evidence, draft the ticket")
    tdr.add_argument("--circuit", help="circuit ID as written anywhere (CABS dotted or slashed, wave number)")
    tdr.add_argument("--device", help="router (LibreNMS name or IP, or Icinga host name), with --interface")
    tdr.add_argument("--interface", help="the interface that went down (long or short name)")
    tdr.add_argument("--service", help="Lumen service ID if it differs from the circuit ID (see ticketable)")
    tdr.add_argument("--symptom", default="Line or Circuit Down", help="as ticket-metadata lists it")
    tdr.add_argument("--started", help="when our monitoring saw it, ISO 8601 UTC (default now)")
    tdr.add_argument("--extra", help="a sentence to add to the note (what else we checked)")
    tdr.add_argument("--force", action="store_true", help="draft even if maintenance or an open ticket covers it")
    tdr.add_argument("--validate", action="store_true",
                     help="have Lumen validate the draft (validationOnly; needs the key and contact)")
    tdr.set_defaults(fn=cmd_ticket_draft)
    pu = sub.add_parser("utilization", help="traffic on each Lumen circuit next to its monthly cost")
    pu.add_argument("--circuit", action="append", help="circuit ID (repeatable)")
    pu.add_argument("--costs", help="CSV circuit,monthly[,capacity_gbps][,note] or JSON {circuit: monthly}; keep it out of git")
    pu.add_argument("--since", default="30d", help="Kentik window (default 30d)")
    pu.add_argument("--low", type=float, default=20, help="flag UNDERUSED below this %% of capacity (default 20)")
    pu.add_argument("--high", type=float, default=70, help="flag HOT at or above this %% (default 70)")
    pu.add_argument("--no-kentik", action="store_true", help="LibreNMS current rates only")
    pu.add_argument("--csv", help="write the rows to this CSV instead of printing")
    pu.set_defaults(fn=cmd_utilization)
    pa = sub.add_parser("circuit-audit", help="carrier circuits in router configs vs NetBox vs the bills")
    pa.add_argument("--netbox", help="NetBox Lumen circuits export (as for recon); without it, no NetBox findings")
    pa.add_argument("--bills", help="billed circuits: the utilization cost file (circuit column; monthly optional)")
    pa.add_argument("--search", action="append", help="config text to find carrier ports by (default: Lumen, "
                                                       "CenturyLink, Level3, Qwest, CLCID, KGFS, KJFS, KGGS, KRGS)")
    pa.add_argument("--csv", help="write findings to this CSV")
    pa.add_argument("--json", action="store_true", help="every carrier port and finding as JSON")
    pa.set_defaults(fn=cmd_circuit_audit)
    pd_ = sub.add_parser("drift", help="audit + utilization, compared with the last run's snapshot")
    pd_.add_argument("--state", required=True, help="folder for snapshots (latest.json, drift-<date>.json)")
    pd_.add_argument("--netbox", help="NetBox Lumen circuits export")
    pd_.add_argument("--bills", help="billed circuits CSV (as for circuit-audit)")
    pd_.add_argument("--costs", help="cost file (as for utilization)")
    pd_.add_argument("--search", action="append", help="config text to find carrier ports by")
    pd_.add_argument("--since", default="30d")
    pd_.add_argument("--low", type=float, default=20)
    pd_.add_argument("--high", type=float, default=70)
    pd_.add_argument("--jump", type=int, default=20, help="report use moving this many points (default 20)")
    pd_.add_argument("--no-kentik", action="store_true")
    pd_.add_argument("--no-utilization", action="store_true", help="configs and findings only (fast)")
    pd_.add_argument("--allow-partial", action="store_true",
                     help="save even when some router configs couldn't be read (their ports then show as gone)")
    pd_.add_argument("--json", action="store_true")
    pd_.set_defaults(fn=cmd_drift)
    a = p.parse_args()
    select_env(a.sandbox)
    a.fn(a)


if __name__ == "__main__":
    main()
