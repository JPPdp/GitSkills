#!/usr/bin/env python3
"""VoIP revenue and taxes by invoice month, from Sonar. Read-only.

For checking a regulatory filing (Inteserra/JSI OpStat variance report, FCC
Form 499 revenue) against billing. Sums every debit on a VOICE-type service
by the month of the invoice it landed on, with each tax line Sonar's tax
provider added (FUSF (VoIP), State Universal Service Fund, E-911, ...).
Reversed debits are left out. With --compare it also splits the change
between the last two months by account into causes:

  multi-month   a debit with number_of_months > 1 (3/6/12-month prepay) in
                either month: timing, not lost revenue
  cancelled     billed last-but-one month, not last month, and the account
                has no VOICE service today (checked now, not as of the month)
  not billed    billed last-but-one month, not last month, still has VOICE
  new           billed last month only
  changed       billed both months, different amount (rate change, proration)

references/queries-accounts.md ("VoIP revenue and taxes by month") explains
how the totals relate to the filing.

Credentials: the same per-instance pair as sonar.py (SONAR_URL / SONAR_TOKEN
for iw), loaded from the shared ~/.config/infowest/.env. The instance defaults
to iw (VoIP is IW's), not $SONAR_DEFAULT_INSTANCE.

Examples:
  voip_monthly.py 2026-08 2026-11
  voip_monthly.py 2026-10 2026-11 --compare -o voip_changes.csv
"""

from __future__ import annotations

import argparse
import calendar
import collections
import csv
import datetime as dt
import os
import sys
from typing import Any, Iterator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sonar  # noqa: E402  (same directory)

DEBITS = """query($p: Int!, $r: [ReverseRelationFilter]) {
  debits(reverse_relation_filters: $r, paginator: {page: $p, records_per_page: 500}, sorter: [{attribute: "id", direction: ASC}]) {
    page_info { total_pages }
    entities { account_id amount reversed number_of_months invoice { date }
      tax_transactions { entities { description amount } } } } }"""
# A filter on the service's type, not a list of service IDs: InfoWest has dozens of
# VOICE services and adds more. ONETIME hardware and ADJUSTMENT credits aren't VOICE.
VOICE = {"relation": "service", "search": [{"string_fields": [
    {"attribute": "type", "search_value": "VOICE", "match": True, "partial_matching": False}]}]}
ACCOUNT = """a%s: accounts(id: %s) { entities { id name account_status { name }
  account_services(reverse_relation_filters: [{relation: "service", search: [{string_fields: [
    {attribute: "type", search_value: "VOICE", match: true, partial_matching: false}]}]}]) { entities { id } } } }"""


class Client:
    """Read-only Sonar client for one instance, reusing sonar.py's loader and run()."""

    def __init__(self, instance: str) -> None:
        sonar._load_infowest_env()
        url, prefix = sonar.INSTANCES[instance]
        self.url = os.environ.get(f"{prefix}_URL") or url
        self.token = os.environ.get(f"{prefix}_TOKEN") or sys.exit(
            f"{prefix}_TOKEN is not set (export it or add it to ~/.config/infowest/.env)")

    def q(self, document: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        """Run a query; exit with the errors if Sonar returned any."""
        payload = sonar.run(self.url, self.token, document, variables or {}, idempotent=True)
        if payload.get("errors"):
            sys.exit(f"Sonar errors: {payload['errors']}")
        return payload["data"]

    def debits(self, first: dt.date, last: dt.date) -> Iterator[dict]:
        """Yield every VOICE-service debit on a non-void invoice dated first..last."""
        # Filter on the invoice's date, not the debit's created_at: bill-run debits are
        # created around 00:00 UTC on the bill day, the previous evening in Mountain time.
        by_invoice = {"relation": "invoice", "search": [{
            "boolean_fields": [{"attribute": "void", "search_value": False}],
            "date_fields": [
            {"attribute": "date", "operator": "GTE", "search_value": first.isoformat()},
            {"attribute": "date", "operator": "LTE", "search_value": last.isoformat()}]}]}
        page = 1
        while True:
            data = self.q(DEBITS, {"p": page, "r": [VOICE, by_invoice]})["debits"]
            yield from data["entities"]
            if page >= data["page_info"]["total_pages"]:
                return
            page += 1

    def accounts(self, ids: list[str]) -> dict[str, dict]:
        """Look up accounts by ID (name, status, current VOICE services), 50 aliases per query."""
        out: dict[str, dict] = {}
        for i in range(0, len(ids), 50):
            doc = "query { " + " ".join(ACCOUNT % (a, a) for a in ids[i:i + 50]) + " }"
            for res in self.q(doc).values():
                for e in res["entities"]:
                    out[e["id"]] = e
        return out


def month_arg(value: str) -> str:
    """Parse a YYYY-MM month and return it zero-padded (2026-9 -> 2026-09)."""
    try:
        return dt.datetime.strptime(value, "%Y-%m").strftime("%Y-%m")
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a YYYY-MM month") from None


def month_range(first: str, last: str) -> list[str]:
    """Every YYYY-MM from first to last inclusive."""
    y, m = map(int, first.split("-"))
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def money(cents: int) -> str:
    """Format integer cents as dollars."""
    return f"{cents / 100:,.2f}"


def main() -> None:
    """Print the monthly table and, with --compare, the per-account change."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("first", type=month_arg, help="first invoice month, YYYY-MM")
    p.add_argument("last", type=month_arg, nargs="?", help="last invoice month (default: first)")
    p.add_argument("--instance", choices=sorted(sonar.INSTANCES), default="iw",
                   help="Sonar instance (default iw)")
    p.add_argument("--compare", action="store_true",
                   help="split the change between the last two months by account and cause")
    p.add_argument("-o", "--output", help="with --compare: write the per-account changes to this CSV")
    args = p.parse_args()
    last = args.last or args.first
    if last < args.first:
        p.error("last month is before first month")
    if args.compare and last == args.first:
        p.error("--compare needs at least two months")
    if args.output and not args.compare:
        p.error("-o/--output needs --compare")
    y, m = map(int, last.split("-"))
    start = dt.date.fromisoformat(args.first + "-01")
    end = dt.date(y, m, calendar.monthrange(y, m)[1])

    client = Client(args.instance)
    revenue: dict[str, int] = collections.Counter()
    taxes: dict[str, dict[str, int]] = collections.defaultdict(collections.Counter)
    per_acct: dict[str, dict[str, int]] = collections.defaultdict(collections.Counter)
    # Months each account had any debit in, so a $0.00 debit still counts as billed.
    billed: dict[str, set[str]] = collections.defaultdict(set)
    multi: dict[str, set[str]] = collections.defaultdict(set)
    for d in client.debits(start, end):
        if d["reversed"]:
            continue
        month = d["invoice"]["date"][:7]
        revenue[month] += d["amount"]
        for t in d["tax_transactions"]["entities"]:
            taxes[month][t["description"]] += t["amount"]
        per_acct[str(d["account_id"])][month] += d["amount"]
        billed[str(d["account_id"])].add(month)
        if (d["number_of_months"] or 1) > 1:
            multi[str(d["account_id"])].add(month)

    # Every month asked for, so an empty one shows 0.00 instead of vanishing.
    months = month_range(args.first, last)
    print(f"VOICE-service debits by invoice month ({args.instance}), excluding reversed debits")
    descs = sorted({k for mo in months for k in taxes[mo]}, key=lambda k: -sum(taxes[mo][k] for mo in months))
    # As wide as the longest tax name: truncating merges look-alikes (… District Tax / … District Tax NF).
    width = max([44] + [len(k) + 2 for k in descs])
    print(f"{'':{width}}" + "".join(f"{mo:>12}" for mo in months))
    print(f"{'Revenue':{width}}" + "".join(f"{money(revenue[mo]):>12}" for mo in months))
    for desc in descs:
        print(f"{desc:{width}}" + "".join(f"{money(taxes[mo][desc]):>12}" for mo in months))

    if not args.compare:
        return
    billed_months = set(revenue)
    prev, cur = months[-2], months[-1]
    for mo in (prev, cur):
        if mo not in billed_months:
            print(f"\nwarning: no VOICE debits on {mo} invoices (bill run not done yet?)", file=sys.stderr)
    gone = [a for a, b in billed.items() if prev in b and cur not in b]
    current = client.accounts(gone)
    rows, totals = [], collections.defaultdict(lambda: [0, 0])
    for acct, v in per_acct.items():
        before, after = v[prev], v[cur]
        if before == after and (prev in billed[acct]) == (cur in billed[acct]):
            continue
        if multi[acct] & {prev, cur}:
            cause = "multi-month"
        elif prev in billed[acct] and cur not in billed[acct]:
            has_voice = bool((current.get(acct) or {}).get("account_services", {}).get("entities"))
            cause = "not billed" if has_voice else "cancelled"
        elif cur in billed[acct] and prev not in billed[acct]:
            cause = "new"
        else:
            cause = "changed"
        totals[cause][0] += 1
        totals[cause][1] += after - before
        rows.append((acct, cause, before, after))
    print(f"\nChange {prev} -> {cur}: {money(revenue[cur] - revenue[prev])}")
    for cause, (n, delta) in sorted(totals.items(), key=lambda kv: kv[1][1]):
        print(f"  {cause:12} {n:5} accounts {money(delta):>12}")
    if args.output:
        names = client.accounts([r[0] for r in rows if r[0] not in current])
        names.update(current)
        with open(args.output, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["account_id", "name", "status_now", "cause", prev, cur, "change"])
            for acct, cause, before, after in sorted(rows, key=lambda r: r[3] - r[2]):
                e = names.get(acct) or {}
                w.writerow([acct, e.get("name", ""), (e.get("account_status") or {}).get("name", ""),
                            cause, before / 100, after / 100, (after - before) / 100])
        print(f"\nper-account changes: {args.output}")


if __name__ == "__main__":
    main()
