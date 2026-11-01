#!/usr/bin/env python3
"""FFH monthly revenue, cash and A/R by Project ID, from FFH Sonar. Read-only.

Writes one CSV row per (month, Project ID): homes billed, charges by GL code,
cash collected (net of payment reversals, which also cover refunds and
voids), a partner's revenue share in each quarter's last month (Arizona City's
AireBeam share), revenue on the basis Sage books it, and A/R at month-end.
With --aging instead: today's delinquency, open invoices aged by days past
due, one row per Project ID and payer (HOA master or home). Sonar keeps only
what each invoice owes now, so aging can't be rebuilt for past dates; save
snapshots to see a trend. references/ffh-tenant.md explains every column.

Credentials: SONAR_FFH_URL / SONAR_FFH_TOKEN, loaded the same way as
sonar.py (shared ~/.config/infowest/.env). The token's Sonar role needs read
access to accounts, debits, payments, transactions and invoices.

Run time: about 1 minute per month for charges and payments, plus 5-10
minutes for the A/R pass (every account's transaction history, newest first,
back to the earliest month-end). --no-ar skips it. A range that starts after
a quarter's first month also reads that quarter's earlier charges, for the
partner share.

Examples:
  ffh_report.py 2026-09
  ffh_report.py 2026-01 2026-09 -o ffh_2026.csv
  ffh_report.py 2026-09 --no-ar --hoa-map hoa_billing_map.csv
  ffh_report.py --aging -o ffh_aging.csv --past-due-accounts past_due.csv
"""

from __future__ import annotations

import argparse
import calendar
import collections
import csv
import datetime as dt
import os
import sys
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sonar  # noqa: E402  (same directory)

# Project ID (custom field 2, without its "FFH " prefix) -> category. Taken from
# FFH's monthly revenue report (Sept 2026). Anything not listed is HOA; add new
# Marketing or JV projects here. UNMAPPED names a Project ID nobody has
# categorised yet.
CATEGORY: dict[str, str] = {
    **{p: "Marketing" for p in (
        "Arizona City", "Canebrake P1", "CordovaB2r", "Gateway", "Harveston", "Hazelwood",
        "HillsdeVillage1A", "McLaughlinVlg", "MountainBridgeN", "MountainBridgeS",
        "TrinityRanch", "TrinityRanch 1.2", "TrinityRanch 1.3")},
    **{p: "JV (FFH CL LLC)" for p in ("Clearlake 1A", "Clearlake 1B", "Clearlake 3")},
    "Crossroads": "JV (FFH CR LLC)",
    # BentonPonite B2R is Wren Hollow, an HOA community (FFH accounting, 2026-10-28): not listed, so HOA.
    # FFH's September 2026 report counts it on the BentonGrove line.
    **{p: "UNMAPPED" for p in ("DO NOT USE", "(none)", "(deleted account)")},
}
# Booked in Sage on collected cash rather than billed amounts.
CASH_BASIS = {"Marketing", "JV (FFH CL LLC)"}
# Partner revenue shares. AireBeam runs Arizona City and keeps 50% of what Arizona City
# bills; FFH books it in the last month of each quarter as a journal entry against
# revenue (FFH accounting, 2026-11-16). AireBeam's quarterly invoice is the figure Sage
# uses: partner_share is 50% of what Sonar billed, which can differ by a few hundred dollars.
REVENUE_SHARE = {"Arizona City": 0.5}
PROJECT_FIELD_ID = 2
MASTER_TYPE_ID = "5"    # Bulk Tenant - Master: bills one line per home
GL_COLUMNS = {"4010": "fiber_bulk_hoa", "4015": "fiber_retail", "4025": "ip_and_other",
              "4030": "equipment_rented", "4100": "one_time_fees"}

DEBITS = """query($p: Int!, $s: [Search]) { debits(paginator: {page: $p, records_per_page: 100}, search: $s) {
  page_info { total_pages } entities { id account_id amount type general_ledger_code linked_debit_id reversed } } }"""
PAYMENTS = """query($p: Int!, $s: [Search]) { payments(paginator: {page: $p, records_per_page: 100}, search: $s) {
  page_info { total_pages } entities { account_id amount successful } } }"""
# A reversed, refunded or voided payment keeps successful: true; the undo is a separate
# reversed_payments row (every void and nearly every refund has one), dated when it happened.
REVERSALS = """query($p: Int!, $s: [Search]) { reversed_payments(paginator: {page: $p, records_per_page: 100}, search: $s) {
  page_info { total_pages } entities { amount payment { account_id } } } }"""
INVOICES = """query($p: Int!, $s: [Search]) { invoices(paginator: {page: $p, records_per_page: 100}, search: $s) {
  page_info { total_pages } entities { account_id due_date remaining_due void } } }"""
AGING_BUCKETS = [(0, "not_yet_due"), (30, "days_1_30"), (60, "days_31_60"), (90, "days_61_90"),
                 (180, "days_91_180"), (None, "days_over_180")]
# Archived accounts included: their charges, payments and past balances still belong to their Project ID.
ACCOUNTS = """query($p: Int!) { accounts(include_archived: true, paginator: {page: $p, records_per_page: 100}) {
  page_info { total_pages } entities { id account_type_id
    custom_field_data(custom_field_id: %d) { entities { value } } } } }""" % PROJECT_FIELD_ID


class Sonar:
    def __init__(self) -> None:
        sonar._load_infowest_env()
        self.url = os.environ.get("SONAR_FFH_URL") or sonar.INSTANCES["ffh"][0]
        self.token = os.environ.get("SONAR_FFH_TOKEN") or sys.exit(
            "SONAR_FFH_TOKEN is not set (export it or add it to ~/.config/infowest/.env)")

    def q(self, document: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = sonar.run(self.url, self.token, document, variables or {}, idempotent=True)
        if payload.get("errors"):
            sys.exit(f"Sonar errors: {payload['errors']}")
        return payload["data"]

    def pages(self, document: str, root: str, search: list | None = None) -> Iterator[dict]:
        page = 1
        while True:
            variables: dict[str, Any] = {"p": page}
            if search is not None:
                variables["s"] = search
            data = self.q(document, variables)[root]
            yield from data["entities"]
            if page >= data["page_info"]["total_pages"]:
                return
            page += 1


def eastern_midnight(day: dt.date) -> str:
    """ISO timestamp for midnight US Eastern on `day` (DST: 2nd Sunday of March to 1st Sunday of November)."""
    def nth_sunday(month: int, n: int) -> dt.date:
        first = dt.date(day.year, month, 1)
        return first + dt.timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))
    # Clocks change at 2 AM, so midnight on the March change day is still EST and on the November one still EDT.
    dst = nth_sunday(3, 2) < day <= nth_sunday(11, 1)
    return f"{day.isoformat()}T00:00:00{'-04:00' if dst else '-05:00'}"


def month_arg(value: str) -> str:
    try:
        dt.datetime.strptime(value, "%Y-%m")
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a YYYY-MM month") from None
    return value


def next_month(y: int, m: int) -> dt.date:
    return dt.date(y + 1, 1, 1) if m == 12 else dt.date(y, m + 1, 1)


def month_window(attr: str, y: int, m: int) -> list:
    """Sonar search for `attr` within month y-m, US Eastern."""
    return [{"datetime_fields": [
        {"attribute": attr, "search_value": eastern_midnight(dt.date(y, m, 1)), "operator": "GTE"},
        {"attribute": attr, "search_value": eastern_midnight(next_month(y, m)), "operator": "LT"}]}]


def months_between(first: str, last: str) -> list[tuple[int, int]]:
    y, m = map(int, first.split("-")); ly, lm = map(int, last.split("-"))
    out = []
    while (y, m) <= (ly, lm):
        out.append((y, m)); y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def balances_at(api: Sonar, account_ids: list[str], cutoffs: dict[str, dt.datetime]) -> dict[str, dict[str, int]]:
    """{label: {account_id: balance}}: running balance of each account's newest transaction before that label's cutoff."""
    found: dict[str, dict[str, int]] = {c: {} for c in cutoffs}
    todo = [(aid, 1) for aid in account_ids]
    while todo:
        batch, todo = todo[:20], todo[20:]    # aliased: 20 accounts per request
        parts = [f"a{n}: transactions(account_id: {aid}, paginator: {{page: {pg}, records_per_page: 100}}) "
                 "{ page_info { total_pages } entities { datetime running_balance } }"
                 for n, (aid, pg) in enumerate(batch)]
        data = api.q("{ " + " ".join(parts) + " }")
        for n, (aid, pg) in enumerate(batch):
            result = data[f"a{n}"]
            for txn in result["entities"]:    # newest first
                when = dt.datetime.fromisoformat(txn["datetime"])    # UTC, so compare instants, not dates
                for c, limit in cutoffs.items():
                    if when < limit and aid not in found[c]:
                        found[c][aid] = txn["running_balance"]
            if pg < result["page_info"]["total_pages"] and not all(aid in found[c] for c in cutoffs):
                todo.append((aid, pg + 1))
            else:
                for c in cutoffs:
                    found[c].setdefault(aid, 0)    # no transactions yet on that date
    return found


def aging(api: Sonar, project_of, category, payer_of, out: str, accounts_out: str | None) -> None:
    """Open invoices (remaining_due > 0, not void) aged by days past due as of today."""
    today = dt.date.today()
    search = [{"integer_fields": [{"attribute": "remaining_due", "search_value": 0, "operator": "GT"}]}]
    groups: dict[tuple, dict] = collections.defaultdict(lambda: {"b": collections.Counter(), "late": set()})
    per_account: dict[str, dict] = collections.defaultdict(lambda: {"oldest": None, "late": 0, "open": 0})
    for inv in api.pages(INVOICES, "invoices", search):
        if inv["void"]:
            continue
        aid, owed = inv["account_id"], inv["remaining_due"]
        due = dt.date.fromisoformat(inv["due_date"])
        days = (today - due).days
        name = next(n for limit, n in AGING_BUCKETS if limit is None or days <= limit)
        project = project_of(aid)
        g = groups[(category(project), project, payer_of(aid))]
        g["b"][name] += owed
        acct = per_account[aid]
        acct["open"] += owed
        if days > 0:
            g["late"].add(aid)
            acct["late"] += owed
            acct["oldest"] = min(acct["oldest"] or due, due)
    rows = []
    for (cat, project, payer), g in sorted(groups.items()):
        row = {"as_of": today.isoformat(), "category": cat, "project_id": project, "payer": payer}
        row.update({n: g["b"][n] / 100 for _, n in AGING_BUCKETS})
        row["past_due_total"] = sum(v for n, v in g["b"].items() if n != "not_yet_due") / 100
        row["open_total"] = sum(g["b"].values()) / 100
        row["accounts_past_due"] = len(g["late"])
        rows.append(row)
    if not rows:
        sys.exit("no open invoices")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"wrote {len(rows)} rows to {out}", file=sys.stderr)
    if accounts_out:
        late = [{"as_of": today.isoformat(), "account_id": aid, "category": category(project_of(aid)),
                 "project_id": project_of(aid), "payer": payer_of(aid), "oldest_due_date": a["oldest"].isoformat(),
                 "days_past_due": (today - a["oldest"]).days, "past_due": a["late"] / 100, "open_total": a["open"] / 100}
                for aid, a in per_account.items() if a["late"]]
        late.sort(key=lambda r: -r["past_due"])
        with open(accounts_out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(late[0]) if late else ["account_id"])
            w.writeheader(); w.writerows(late)
        print(f"wrote {len(late)} past-due accounts to {accounts_out}", file=sys.stderr)


def main() -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    p.add_argument("first", nargs="?", type=month_arg, help="first month, YYYY-MM (not used with --aging)")
    p.add_argument("last", nargs="?", type=month_arg, help="last month, YYYY-MM (default: same as first)")
    p.add_argument("-o", "--out", help="CSV to write (default ffh_report.csv, or ffh_aging.csv with --aging)")
    p.add_argument("--no-ar", action="store_true", help="skip the month-end A/R pass")
    p.add_argument("--hoa-map", help="also write which home Project IDs each HOA master billed, per month")
    p.add_argument("--aging", action="store_true", help="today's open invoices aged by days past due, instead of months")
    p.add_argument("--past-due-accounts", help="with --aging: also write one row per past-due account (IDs, no names)")
    args = p.parse_args()
    if args.aging:
        if args.first:
            p.error("--aging takes no months: it always reports today")
    elif not args.first:
        p.error("give a month (YYYY-MM), or --aging")
    else:
        months = months_between(args.first, args.last or args.first)
        if not months:
            p.error("last month is before first month")
    if args.past_due_accounts and not args.aging:
        p.error("--past-due-accounts needs --aging")
    if args.aging and (args.no_ar or args.hoa_map):
        p.error("--no-ar and --hoa-map apply to monthly reports, not --aging")

    api = Sonar()
    print("accounts...", file=sys.stderr)
    accounts = {}
    for a in api.pages(ACCOUNTS, "accounts"):
        values = a["custom_field_data"]["entities"]
        project = values[0]["value"].removeprefix("FFH ") if values and values[0]["value"] else "(none)"
        accounts[a["id"]] = (project, a["account_type_id"])

    def project_of(aid: str | None) -> str:
        return accounts.get(aid, ("(deleted account)", ""))[0]

    def category(project: str) -> str:
        return CATEGORY.get(project, "HOA")

    def charged_project(d: dict, by_id: dict) -> str:
        """A master's per-home charge counts toward the home's own Project ID."""
        if accounts.get(d["account_id"], ("", ""))[1] == MASTER_TYPE_ID and d["linked_debit_id"] in by_id:
            return project_of(by_id[d["linked_debit_id"]]["account_id"])
        return project_of(d["account_id"])

    def shared_billing(debits: list) -> collections.Counter:
        """Cents billed per REVENUE_SHARE project, from one month's non-reversed debits."""
        by_id = {d["id"]: d for d in debits}
        out: collections.Counter = collections.Counter()
        for d in debits:
            project = charged_project(d, by_id)
            if project in REVENUE_SHARE:
                out[project] += d["amount"]
        return out

    if args.aging:
        def payer_of(aid: str) -> str:
            return "hoa_master" if accounts.get(aid, ("", ""))[1] == MASTER_TYPE_ID else "home"
        aging(api, project_of, category, payer_of, args.out or "ffh_aging.csv", args.past_due_accounts)
        return

    ar: dict[str, dict[str, int]] = {}
    if not args.no_ar:
        print("month-end balances (several minutes)...", file=sys.stderr)
        # Keyed by month-end date; a balance counts if it was set before midnight Eastern that night.
        ends = {f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}":
                dt.datetime.fromisoformat(eastern_midnight(next_month(y, m))) for y, m in months}
        ar = balances_at(api, list(accounts), ends)

    rows, hoa_map = [], []
    unmapped: set[str] = set()
    shared: dict[tuple[int, int], collections.Counter] = {}    # (y, m) -> cents billed per REVENUE_SHARE project
    for y, m in months:
        label = f"{y}-{m:02d}"
        print(f"{label}...", file=sys.stderr)
        def window(attr: str) -> list:
            return month_window(attr, y, m)
        debits = [d for d in api.pages(DEBITS, "debits", window("created_at")) if not d["reversed"]]
        by_id = {d["id"]: d for d in debits}
        stats: dict[str, dict] = collections.defaultdict(
            lambda: {"homes": set(), "gl": collections.Counter(), "cash": 0, "reversed": 0, "ar": 0, "credit": 0})
        billed_by = collections.Counter()
        for d in debits:
            project = project_of(d["account_id"])
            master = accounts.get(d["account_id"], ("", ""))[1] == MASTER_TYPE_ID
            if master and d["linked_debit_id"] in by_id:
                home = charged_project(d, by_id)
                billed_by[(project, home)] += d["amount"]
                project = home
            if not master and d["type"] == "DATA":
                stats[project]["homes"].add(d["account_id"])
            stats[project]["gl"][d["general_ledger_code"]] += d["amount"]
        for pay in api.pages(PAYMENTS, "payments", window("payment_datetime")):
            if pay["successful"]:
                stats[project_of(pay["account_id"])]["cash"] += pay["amount"]
        for rev in api.pages(REVERSALS, "reversed_payments", window("created_at")):
            # A reversal whose payment can't be read still counts, under "(deleted account)".
            stats[project_of(rev["payment"]["account_id"] if rev["payment"] else None)]["reversed"] += rev["amount"]
        eom = f"{label}-{calendar.monthrange(y, m)[1]:02d}"
        for aid, bal in ar.get(eom, {}).items():
            stats[project_of(aid)]["ar" if bal > 0 else "credit"] += bal
        shared[(y, m)] = shared_billing(debits)
        share: dict[str, int] = {}
        if m % 3 == 0:
            # Quarter end: the partner's share of everything the project billed this quarter.
            # Months of the quarter before the requested range are read here.
            total: collections.Counter = collections.Counter()
            for qm in (m - 2, m - 1, m):
                if (y, qm) not in shared:
                    month = [d for d in api.pages(DEBITS, "debits", month_window("created_at", y, qm))
                             if not d["reversed"]]
                    shared[(y, qm)] = shared_billing(month)
                total.update(shared[(y, qm)])
            for project, cents in total.items():
                # Half-up to the cent, as an invoice rounds.
                share[project] = int((Decimal(cents) * Decimal(str(REVENUE_SHARE[project])))
                                     .quantize(Decimal(1), ROUND_HALF_UP))
                stats[project]    # a quarter-end row even when the project had no activity that month

        for project in sorted(stats, key=lambda k: (category(k), k)):
            s, cat = stats[project], category(project)
            if cat == "UNMAPPED":
                unmapped.add(project)
            billed = sum(s["gl"].values())
            cash = s["cash"] - s["reversed"]
            partner = share.get(project, 0)
            row = {"month": label, "category": cat, "project_id": project, "homes_billed": len(s["homes"])}
            row.update({col: s["gl"][gl] / 100 for gl, col in GL_COLUMNS.items()})
            row["other_gl"] = sum(v for gl, v in s["gl"].items() if gl not in GL_COLUMNS) / 100
            row.update({"total_billed": billed / 100, "cash_collected": cash / 100,
                        "payments_reversed": s["reversed"] / 100,
                        "partner_share": partner / 100,
                        "revenue_sage_basis": ((cash if cat in CASH_BASIS else billed) - partner) / 100,
                        "ar_month_end": s["ar"] / 100 if ar else "",
                        "credit_balances_month_end": s["credit"] / 100 if ar else ""})
            rows.append(row)
        hoa_map += [{"month": label, "master_project_id": mp, "home_project_id": hp, "amount": amt / 100}
                    for (mp, hp), amt in sorted(billed_by.items())]

    if not rows:
        sys.exit("no charges, payments or balances in that range")
    out = args.out or "ffh_report.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"wrote {len(rows)} rows to {out}", file=sys.stderr)
    if args.hoa_map:
        with open(args.hoa_map, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["month", "master_project_id", "home_project_id", "amount"])
            w.writeheader(); w.writerows(hoa_map)
        print(f"wrote {len(hoa_map)} rows to {args.hoa_map}", file=sys.stderr)
    if unmapped:
        print("UNMAPPED Project IDs (add them to CATEGORY in ffh_report.py): " + ", ".join(sorted(unmapped)),
              file=sys.stderr)


if __name__ == "__main__":
    main()
