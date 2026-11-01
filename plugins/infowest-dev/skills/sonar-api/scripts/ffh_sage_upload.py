#!/usr/bin/env python3
"""Build FFH's monthly Sage Intacct AR Invoice import (bulk HOA/B2R master invoices) from FFH Sonar.

Read-only. One Sage invoice per (master invoice, Sage Market, IP-or-not): each master charge is
booked to the Project ID (= Sage Market) of the home it is linked to (linked_debit_id), so a master
that bills several phases splits into one invoice per phase. Customer IDs come from the masters'
"Sage Customer ID" custom field (108).

  ffh_sage_upload.py 2026-11                      # writes ffh-sage-ar-upload-2026-11.csv
  ffh_sage_upload.py 2026-10 --compare oct.csv    # also diff against an upload FFH accounting built

Rules agreed with FFH accounting (2026-11-02..11):
  * Sonar Project ID is the Sage Market, except FFH Crossroads -> FFH CR LLC (the JV's Market).
  * IP/DNS lines (GL 4025) get class "BOB Rev Oth IP DNS Svc"; everything else "BOB Rev Fiber Bulk Res".
  * An IP line with no linked home stays on the master's Market; Old Georgetown's goes to phase 1A.
  * Due date = invoice date + 30 days. Void invoices are skipped.
"""
import argparse, calendar, collections, csv, datetime as dt, io, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sonar  # noqa: E402  (same directory; loads ~/.config/infowest/.env)

SAGE_CUSTOMER_FIELD = 108
PROJECT_FIELD = 2
MASTER_TYPE = 5
IP_GL = "4025"
MARKET_ALIAS = {"FFH Crossroads": "FFH CR LLC"}
UNLINKED_IP_MARKET = {"FFH OldGeoregetown1B": "FFH OldGeoregetown1A"}
CLASS_IP, CLASS_FIBER = "BOB Rev Oth IP DNS Svc", "BOB Rev Fiber Bulk Res"
ACCT_NO, DEPT_ID = "43000", "BOB Fiber Ops"
# Header exactly as FFH's import template spells it (note the padded TOTAL_DUE).
HEADER = ["DONOTIMPORT", "BATCH_TITLE", "INVOICE_NO", "PO_NO", "CUSTOMER_ID", "POSTING_DATE", "CREATED_DATE", "DUE_DATE",
          " TOTAL_DUE ", "TOTAL_PAID", "PAID_DATE", "DESCRIPTION", "LINE_NO", "MEMO", "ACCT_NO", "ACCT_LABEL", "LOCATION_ID",
          "DEPT_ID", "AMOUNT", "ARINVOICEITEM_PROJECTID", "ARINVOICEITEM_CLASSID"]
COLS = [h.strip() for h in HEADER]


def client():
    sonar._load_infowest_env()
    url, prefix = sonar.INSTANCES["ffh"]
    url = os.environ.get(prefix + "_URL") or url
    token = os.environ.get(prefix + "_TOKEN")
    if not token:
        sys.exit(f"{prefix}_TOKEN is not set (shared env file or environment)")

    def q(doc, variables=None):
        r = sonar.run(url, token, doc, variables or {}, idempotent=True)
        if r.get("errors"):
            sys.exit("Sonar error: " + json.dumps(r["errors"])[:500])
        return r["data"]
    return q


def cf(conn):
    """First value of a custom_field_data connection, stripped; "" if none."""
    rows = conn["entities"]
    return (rows[0]["value"] or "").strip() if rows else ""


def masters_with_invoices(q, month):
    first = dt.date(month.year, month.month, 1)
    last = dt.date(month.year, month.month, calendar.monthrange(month.year, month.month)[1])
    out, page = [], 1
    while True:
        d = q("""query($p: Int!, $f: Date!, $l: Date!) {
          accounts(account_type_id: %d, include_archived: true, paginator: {page: $p, records_per_page: 100}) {
            page_info { total_pages }
            entities { id name
              sage: custom_field_data(custom_field_id: %d) { entities { value } }
              project: custom_field_data(custom_field_id: %d) { entities { value } }
              invoices(search: [{date_fields: [{attribute: "date", search_value: $f, operator: GTE},
                                               {attribute: "date", search_value: $l, operator: LTE}]}]) {
                entities { id date total_debits void } } } } }""" % (MASTER_TYPE, SAGE_CUSTOMER_FIELD, PROJECT_FIELD),
              {"p": page, "f": first.isoformat(), "l": last.isoformat()})["accounts"]
        for a in d["entities"]:
            for inv in a["invoices"]["entities"]:
                if inv["void"] or not inv["total_debits"]:
                    continue
                out.append({"account_id": str(a["id"]), "name": a["name"], "sage_id": cf(a["sage"]),
                            "project": cf(a["project"]), "invoice": inv})
        if page >= d["page_info"]["total_pages"]:
            return out
        page += 1


def invoice_debits(q, invoice_id):
    debits, page = [], 1
    while True:
        inv = q("""query($id: Int64Bit!, $p: Int!) { invoices(id: $id) { entities {
            debits(paginator: {page: $p, records_per_page: 1000}) { page_info { total_pages }
              entities { amount linked_debit_id general_ledger_code reversed } } } } }""",
                {"id": int(invoice_id), "p": page})["invoices"]["entities"][0]["debits"]
        debits += inv["entities"]
        if page >= inv["page_info"]["total_pages"]:
            return debits
        page += 1


def batched(q, ids, alias, body):
    """Alias up to 100 lookups per request (Sonar caps a selection set at 100 fields)."""
    ids, out = list(ids), {}
    for i in range(0, len(ids), 100):
        doc = "{ " + " ".join(f"{alias}{k}: " + body % x for k, x in enumerate(ids[i:i + 100])) + " }"
        for v in q(doc).values():
            for e in v["entities"]:
                out[str(e["id"])] = e
    return out


def mdy(d):
    return f"{d.month}/{d.day}/{d.year}"


def build(q, month):
    masters = masters_with_invoices(q, month)
    missing = [m for m in masters if not m["sage_id"]]
    if missing:
        sys.exit("Master accounts invoiced this month without a Sage Customer ID (custom field 108): "
                 + ", ".join(f"{m['account_id']} {m['name']}" for m in missing))
    desc = f"{month.year} {calendar.month_name[month.month]} HOA Bulk Residential Invoice"
    rows = []
    for m in sorted(masters, key=lambda m: m["name"].lower()):
        inv = m["invoice"]
        debits = [x for x in invoice_debits(q, inv["id"]) if not x["reversed"]]
        linked = {str(x["linked_debit_id"]) for x in debits if x["linked_debit_id"]}
        home_of = {k: str(e["account_id"]) for k, e in
                   batched(q, linked, "d", "debits(id: %s) { entities { id account_id } }").items()}
        homes = batched(q, set(home_of.values()), "a",
                        "accounts(id: %%s, include_archived: true) { entities { id custom_field_data(custom_field_id: %d) { entities { value } } } }" % PROJECT_FIELD)
        by, problems = collections.Counter(), []
        for x in debits:
            ip = x["general_ledger_code"] == IP_GL
            if x["linked_debit_id"]:
                # A linked charge belongs to its home's phase; never guess it onto the master's.
                home = home_of.get(str(x["linked_debit_id"]))
                market = cf(homes[home]["custom_field_data"]) if home in homes else ""
                if not market:
                    problems.append(f"linked debit {x['linked_debit_id']} (home {home or 'not found'}) has no Project ID")
                    continue
            else:
                market = UNLINKED_IP_MARKET.get(m["project"], m["project"]) if ip else m["project"]
                if not market:
                    problems.append(f"master {m['account_id']} {m['name']} has no Project ID for its unlinked lines")
                    continue
            by[(MARKET_ALIAS.get(market, market), ip)] += x["amount"]
        if problems:
            sys.exit(f"invoice {inv['id']}: can't assign a Sage Market: " + "; ".join(sorted(set(problems))[:10]))
        if sum(by.values()) != inv["total_debits"]:
            sys.exit(f"invoice {inv['id']}: lines {sum(by.values())} != invoice total {inv['total_debits']}")
        d0 = dt.date.fromisoformat(inv["date"][:10])
        for (market, ip), cents in sorted(by.items()):
            if not cents:
                continue
            no = f"{inv['id']} {market}" + (" Svc IP" if ip else "")
            amt = f"{cents / 100:.2f}"
            rows.append(dict(zip(COLS, ["", "Invoice " + no, no, "", m["sage_id"], mdy(d0), mdy(d0),
                                        mdy(d0 + dt.timedelta(days=30)), amt, "", "", desc, "1", desc, ACCT_NO, "", "",
                                        DEPT_ID, amt, market, CLASS_IP if ip else CLASS_FIBER])))
    return masters, rows


def read_upload(path):
    rows = list(csv.reader(io.StringIO(open(path, encoding="utf-8-sig").read())))
    # Pad rows whose trailing empty cells were trimmed on re-save.
    return [dict(zip(COLS, [c.strip() for c in r] + [""] * (len(COLS) - len(r)))) for r in rows[1:]
            if any(c.strip() for c in r) and not r[0].lstrip().startswith("#")]


def money(s):
    """Parse an amount as Excel may format it: $1,234.56, (1,234.56) or blank."""
    s = s.strip().replace("$", "").replace(",", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    return float(s) if s else 0.0


def compare(theirs, ours):
    key = lambda r: (r["INVOICE_NO"].split()[0], r["ARINVOICEITEM_PROJECTID"], r["ARINVOICEITEM_CLASSID"])
    def index(rs):
        # Sum rows sharing a key (a multi-line invoice), keeping the first row's other fields.
        idx, amt = {}, collections.Counter()
        for r in rs:
            idx.setdefault(key(r), r)
            amt[key(r)] += round(money(r["AMOUNT"]) * 100)
        return idx, amt
    (T, TA), (O, OA) = index(theirs), index(ours)
    total = lambda rs: sum(money(r["AMOUNT"]) for r in rs)
    invs = sorted({k[0] for k in T} | {k[0] for k in O})
    lines, exact = [], 0
    for inv in invs:
        diffs = []
        for k in sorted(k for k in set(T) | set(O) if k[0] == inv):
            a = TA[k] / 100 if k in T else None
            b = OA[k] / 100 if k in O else None
            if a != b:
                diffs.append(f"    {k[1]:26} {k[2][:22]:22} theirs {'-' if a is None else f'{a:,.2f}':>10}  "
                             f"sonar {'-' if b is None else f'{b:,.2f}':>10}")
            for f in ("CUSTOMER_ID", "CREATED_DATE", "DUE_DATE"):
                if k in T and k in O and T[k][f] != O[k][f]:
                    diffs.append(f"    {k[1]:26} {f}: theirs {T[k][f]}  sonar {O[k][f]}")
        if diffs:
            lines += [f"  invoice {inv}"] + diffs
        else:
            exact += 1
    head = [f"theirs: {len(theirs)} lines ${total(theirs):,.2f} | sonar: {len(ours)} lines ${total(ours):,.2f}",
            f"invoices identical: {exact} of {len(invs)}"]
    return "\n".join(head + lines)


def month_arg(s):
    try:
        return dt.datetime.strptime(s, "%Y-%m").date()
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM, got {s!r}") from None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("month", type=month_arg, help="YYYY-MM, the invoice month")
    ap.add_argument("--out", help="output CSV (default ffh-sage-ar-upload-YYYY-MM.csv)")
    ap.add_argument("--compare", metavar="CSV", help="an upload FFH accounting built, to diff against")
    a = ap.parse_args()
    month = a.month
    q = client()
    masters, rows = build(q, month)
    out = a.out or f"ffh-sage-ar-upload-{month:%Y-%m}.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(HEADER)
        for r in rows:
            w.writerow([r[c] for c in COLS])
    total = sum(m["invoice"]["total_debits"] for m in masters) / 100
    print(f"{out}: {len(masters)} master invoices, {len(rows)} lines, ${total:,.2f}", file=sys.stderr)
    if a.compare:
        print(compare(read_upload(a.compare), rows))


if __name__ == "__main__":
    main()
