#!/usr/bin/env python3
"""FFH market review: churn, A/R, collections and adjustments for one community, from FFH Sonar. Read-only.

Pulls every account in one community account group (archived included) and
writes a folder of CSV/JSON files: monthly customers, installs and
cancellations, suspensions and failed charges, billed vs collected, install
cohorts, open A/R by age, plans and rentals, credits and adjustments, and
accounts worth a look. Charges and payments go in their US Eastern month, as
in ffh_report.py. It also reads every account's Project ID, to say on stderr
when homes of the group's Project IDs sit under other groups.
references/ffh-market-review.md explains each file and the review that
follows (classifying cancellation reasons from the notes, building the report).

cancel_notes.json holds account notes and ticket subjects for cancelled
accounts, which name customers: read it to classify reasons, then keep it out
of anything shared. Every other file carries Sonar account IDs, no names.

Credentials: SONAR_FFH_URL / SONAR_FFH_TOKEN, loaded the same way as
sonar.py (shared ~/.config/infowest/.env). The token's role needs read access
to accounts, logs, notes, tickets, invoices, debits, payments and discounts.

Run time: about 30 seconds to a minute for 100-250 accounts.

Examples:
  ffh_market_review.py --list-groups
  ffh_market_review.py "Arizona City" -o azc_review
  ffh_market_review.py --group-id 102 --as-of 2026-10-29 -o azc_review
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import html
import json
import os
import re
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ffh_report import Sonar, eastern_midnight  # noqa: E402  (same directory)

PROJECT_FIELD_ID = 2
PAGE = 1000
GROUPS = """query($p: Int!) { account_groups(paginator: {page: $p, records_per_page: 100}) {
  page_info { total_pages } entities { id name accounts(paginator: {page: 1, records_per_page: 1}) { page_info { total_count } } } } }"""
STATUSES = "{ account_statuses { entities { id name activates_account } } }"
ACCOUNTS = """query($p: Int!, $g: Int64Bit!) { accounts(include_archived: true, paginator: {page: $p, records_per_page: 500},
  reverse_relation_filters: [{relation: "account_groups", search: [{integer_fields: [{attribute: "id", search_value: $g, operator: EQ}]}]}]) {
  page_info { total_pages } entities { id account_status_id activation_date archived_at is_delinquent
    account_type { id name } custom_field_data(custom_field_id: %d) { entities { value } } } } }""" % PROJECT_FIELD_ID
# Every account's Project ID, to spot homes of the group's Project IDs that sit under other groups.
TENANT = """query($p: Int!) { accounts(include_archived: true, paginator: {page: $p, records_per_page: 500}) {
  page_info { total_pages } entities { id account_type { name } custom_field_data(custom_field_id: %d) { entities { value } } } } }""" % PROJECT_FIELD_ID
# One connection per relation; each is paged if it outgrows PAGE.
CONNECTIONS = {
    "logs": """logs(search: [{string_fields: [{attribute: "logged_entity_type", search_value: "Account", match: true, partial_matching: false}]}], %s)
      { page_info { total_pages } entities { created_at current } }""",
    "debits": "debits(%s) { page_info { total_pages } entities { amount created_at reversed invoice_id service { type } } }",
    "payments": "payments(%s) { page_info { total_pages } entities { amount successful payment_datetime is_autopay } }",
    "invoices": "invoices(%s) { page_info { total_pages } entities { remaining_due due_date void } }",
    "tickets": "tickets(%s) { page_info { total_pages } entities { created_at subject } }",
    "credits": "credits(%s) { page_info { total_pages } entities { amount created_at void creditable_type creditable { ... on Discount { description } } } }",
}
SERVICES = "account_services { entities { quantity service { name type amount } } }"
NOTES = "notes(%s) { page_info { total_pages } entities { created_at message } }"
REVERSALS = """query($p: Int!) { reversed_payments(paginator: {page: $p, records_per_page: 500}) {
  page_info { total_pages } entities { amount created_at payment { account_id } } } }"""
BULK_HOME_TYPE_ID = "4"  # Bulk Tenant – Individual: a home whose internet plan the HOA master pays; its own plan charge is $0
AGING = [(0, "Not yet due"), (30, "1-30"), (60, "31-60"), (90, "61-90"), (180, "91-180"), (None, "Over 180")]
# Discount descriptions -> adjustment type. Order matters: first match wins.
ADJUSTMENT_RULES = [
    ("Write-off", r"write ?off|replacement cost"),
    ("Refund or overpayment", r"refund|overpayment"),
    ("Payment recorded as discount", r"online|collected|paid|payment|portal|processed by|initial|purchase"),
    ("Service, outage or promo credit", r"quality|outage|promo|credit|prorate|equipment|courtesy|comp"),
]


def date(s: str | None) -> dt.date | None:
    return dt.date.fromisoformat(s[:10]) if s else None


def eastern_month(ts: str) -> str:
    """YYYY-MM of a UTC timestamp in US Eastern, the month FFH books it in (ffh-tenant.md, Month-end A/R)."""
    t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    d = t.astimezone(dt.timezone.utc).date()
    if t < dt.datetime.fromisoformat(eastern_midnight(d)):
        d -= dt.timedelta(days=1)
    return d.isoformat()[:7]


def project_of(a: dict) -> str:
    return (a["custom_field_data"]["entities"] or [{"value": "(none)"}])[0]["value"]


def month_starts(first: dt.date, last: dt.date) -> list[dt.date]:
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        out.append(dt.date(y, m, 1)); y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def next_month(d: dt.date) -> dt.date:
    return dt.date(d.year + 1, 1, 1) if d.month == 12 else dt.date(d.year, d.month + 1, 1)


def plain(text: str | None, limit: int = 400) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def write_csv(path: str, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        if rows:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def fetch_details(api: Sonar, ids: list[str], cancelled: set[str]) -> dict[str, dict[str, Any]]:
    """Every relation the review needs, 5 accounts per request, paging any relation past PAGE rows."""
    first = f"paginator: {{page: 1, records_per_page: {PAGE}}}"
    out: dict[str, dict[str, Any]] = {}
    for i in range(0, len(ids), 5):
        batch = ids[i:i + 5]
        parts = []
        for n, aid in enumerate(batch):
            fields = [f"{k}: " + v % first for k, v in CONNECTIONS.items()] + [SERVICES]
            if aid in cancelled:
                fields.append("notes: " + NOTES % first)
            parts.append(f"a{n}: accounts(id: {aid}) {{ entities {{ id {' '.join(fields)} }} }}")
        data = api.q("{ " + " ".join(parts) + " }")
        for n, aid in enumerate(batch):
            e = data[f"a{n}"]["entities"][0]
            for key in [*CONNECTIONS, "notes"]:
                if key not in e:
                    continue
                pages = e[key]["page_info"]["total_pages"]
                rows = e[key]["entities"]
                template = NOTES if key == "notes" else CONNECTIONS[key]
                for page in range(2, pages + 1):
                    more = api.q(f"{{ accounts(id: {aid}) {{ entities {{ {key}: "
                                 + template % f"paginator: {{page: {page}, records_per_page: {PAGE}}}" + " } } }")
                    rows += more["accounts"]["entities"][0][key]["entities"]
                e[key] = rows
            out[aid] = e
        print(f"  {min(i + 5, len(ids))}/{len(ids)} accounts", file=sys.stderr)
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    p.add_argument("group", nargs="?", help="community account group name, or part of it")
    p.add_argument("--group-id", type=int, help="account group ID instead of a name")
    p.add_argument("--list-groups", action="store_true", help="list account groups with their account counts and exit")
    p.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today(),
                   help="snapshot date for aging and the last-12-months window (default today)")
    p.add_argument("-o", "--out", help="folder to write, outside any git repo (cancel_notes.json names customers)")
    args = p.parse_args()
    if not args.list_groups and not args.out:
        p.error("-o FOLDER is required: pick one outside any git repo, since cancel_notes.json names customers")
    api = Sonar()

    groups = list(api.pages(GROUPS, "account_groups"))
    if args.list_groups:
        for g in sorted(groups, key=lambda g: g["name"].lower()):
            print(f"{g['id']:>5}  {g['accounts']['page_info']['total_count']:>5}  {g['name']}")
        return
    if args.group_id:
        match = [g for g in groups if int(g["id"]) == args.group_id]
    elif args.group:
        exact = [g for g in groups if g["name"].lower() == args.group.lower()]
        match = exact or [g for g in groups if args.group.lower() in g["name"].lower()]
    else:
        p.error("give a group name, --group-id, or --list-groups")
    if len(match) != 1:
        names = ", ".join(f"{g['name']} ({g['id']})" for g in match) or "none"
        sys.exit(f"need exactly one account group; matched: {names}")
    group = match[0]
    print(f"group {group['id']} {group['name']}", file=sys.stderr)

    status = {s["id"]: s for s in api.q(STATUSES)["account_statuses"]["entities"]}
    by_name = {s["name"].lower(): s["id"] for s in status.values()}
    active_ids = {sid for sid, s in status.items() if s["activates_account"]}
    cancelled_id, suspended_id = by_name.get("cancelled"), by_name.get("suspended")

    accounts = {}
    page = 1
    while True:
        d = api.q(ACCOUNTS, {"p": page, "g": int(group["id"])})["accounts"]
        accounts.update({a["id"]: a for a in d["entities"]})
        if page >= d["page_info"]["total_pages"]:
            break
        page += 1
    # An HOA master bills every home in the community and carries years of per-home charges: it isn't a
    # customer, and fetching its history takes minutes. Leave it out; ffh_report.py covers its revenue and A/R.
    masters = [aid for aid, a in accounts.items() if "master" in a["account_type"]["name"].lower()]
    for aid in masters:
        del accounts[aid]
    if not accounts:
        sys.exit("that group has no accounts")
    projects = collections.Counter(project_of(a) for a in accounts.values())
    # Masters left out on both sides: a master's Project ID is often only the first phase it bills.
    elsewhere = collections.Counter(project_of(a) for a in api.pages(TENANT, "accounts")
                                    if a["id"] not in accounts and "master" not in a["account_type"]["name"].lower()
                                    and project_of(a) in projects and project_of(a) != "(none)")
    cancelled = {aid for aid, a in accounts.items() if a["account_status_id"] == cancelled_id}
    print(f"{len(accounts)} accounts; fetching history...", file=sys.stderr)
    det = fetch_details(api, sorted(accounts, key=int), cancelled)
    reversals = [r for r in api.pages(REVERSALS, "reversed_payments")
                 if r["payment"] and str(r["payment"]["account_id"]) in accounts]

    today = args.as_of
    # Status timeline per account from the Account rows of its audit log.
    timeline: dict[str, list[tuple[dt.date, str]]] = {}
    for aid, e in det.items():
        seq: list[tuple[dt.date, str]] = []
        for row in sorted(e["logs"], key=lambda r: r["created_at"]):
            sid = json.loads(row["current"] or "{}").get("account_status_id")
            if sid and (not seq or seq[-1][1] != sid):
                seq.append((date(row["created_at"]), sid))
        timeline[aid] = seq

    def activated(aid: str) -> dt.date | None:
        a = date(accounts[aid]["activation_date"])
        if a:
            return a
        return next((d for d, s in timeline[aid] if s in active_ids), None)

    def cancelled_on(aid: str) -> dt.date | None:
        if aid not in cancelled:
            return None
        dates = [d for d, s in timeline[aid] if s == cancelled_id]
        return dates[-1] if dates else date(accounts[aid]["archived_at"]) or today

    customers = [aid for aid in accounts if activated(aid)]
    never = [aid for aid in cancelled if not activated(aid)]
    if not customers:
        sys.exit("no account in this group was ever activated")
    os.makedirs(args.out, exist_ok=True)

    # Monthly activity.
    failed = collections.defaultdict(set)
    paid = collections.defaultdict(lambda: [0, 0])    # [manual, autopay] successful payments
    collected = collections.Counter()
    billed = collections.Counter()
    for aid, e in det.items():
        for pay in e["payments"]:
            m = eastern_month(pay["payment_datetime"])
            if pay["successful"]:
                collected[m] += pay["amount"]; paid[m][bool(pay["is_autopay"])] += 1
            else:
                failed[m].add(aid)
        for deb in e["debits"]:
            if not deb["reversed"]:
                billed[eastern_month(deb["created_at"])] += deb["amount"]
    for r in reversals:
        collected[eastern_month(r["created_at"])] -= r["amount"]

    start = min(activated(a) for a in customers)
    monthly = []
    for m0 in month_starts(start, today):
        m1 = next_month(m0)
        def live(aid: str, at: dt.date) -> bool:
            c = cancelled_on(aid)
            return activated(aid) < at and (c is None or c >= at)
        cancels = [a for a in customers if cancelled_on(a) and m0 <= cancelled_on(a) < m1]
        key = m0.isoformat()[:7]
        monthly.append({
            "month": key,
            "customers_start": sum(live(a, m0) for a in customers),
            "customers_end": sum(live(a, m1) for a in customers),
            "installs": sum(m0 <= activated(a) < m1 for a in customers),
            "cancellations": len(cancels),
            "suspensions": sum(1 for a in customers for d, s in timeline[a] if s == suspended_id and m0 <= d < m1),
            "accounts_failed_charge": len(failed[key]),
            "payments_manual": paid[key][0], "payments_autopay": paid[key][1],
            "billed": billed[key] / 100, "collected_net": collected[key] / 100,
        })
    write_csv(os.path.join(args.out, "monthly.csv"), monthly)

    def window(rows: list[dict]) -> dict:
        base = sum(r["customers_start"] for r in rows)
        c = sum(r["cancellations"] for r in rows)
        rate = c / base if base else 0.0
        return {"cancellations": c, "installs": sum(r["installs"] for r in rows),
                "suspensions": sum(r["suspensions"] for r in rows),
                "churn_monthly": round(rate, 4), "churn_annualized": round(1 - (1 - rate) ** 12, 4)}
    last12, prior12 = window(monthly[-12:]), window(monthly[-24:-12]) if len(monthly) > 12 else {}

    # Cancellations, tenure and tickets.
    cancel_rows, notes_out = [], []
    for aid in sorted(cancelled, key=int):
        a, c = activated(aid), cancelled_on(aid)
        e = det[aid]
        cancel_rows.append({
            "account_id": aid, "activated": a.isoformat() if a else "", "cancelled": c.isoformat(),
            "never_installed": a is None, "tenure_months": round((c - a).days / 30.44, 1) if a else "",
            "status_path": " > ".join(status.get(s, {"name": s})["name"] for _, s in timeline[aid]),
            "tickets": len(e["tickets"]),
            "open_balance": sum(i["remaining_due"] for i in e["invoices"] if not i["void"]) / 100,
            "reason": "",
        })
        lo = c - dt.timedelta(days=120)
        notes_out.append({
            "account_id": aid, "cancelled": c.isoformat(),
            "notes": [{"at": n["created_at"][:10], "text": plain(n["message"])} for n in sorted(e.get("notes", []), key=lambda n: n["created_at"])
                      if lo <= date(n["created_at"]) or "cancel" in (n["message"] or "").lower()],
            "tickets": [{"at": t["created_at"][:10], "subject": t["subject"]} for t in e["tickets"] if lo <= date(t["created_at"])],
        })
    write_csv(os.path.join(args.out, "cancellations.csv"), cancel_rows)
    with open(os.path.join(args.out, "cancel_notes.json"), "w", encoding="utf-8") as fh:
        json.dump(notes_out, fh, indent=1)

    def tickets_per_month(group_ids: list[str]) -> float:
        months = sum(((cancelled_on(a) or today) - activated(a)).days / 30.44 for a in group_ids)
        return round(sum(len(det[a]["tickets"]) for a in group_ids) / months, 2) if months else 0.0
    churned = [a for a in customers if cancelled_on(a)]
    stayed = [a for a in customers if not cancelled_on(a)]
    tenures = sorted((cancelled_on(a) - activated(a)).days / 30.44 for a in churned)

    # Install cohorts.
    cohorts = collections.defaultdict(lambda: [0, 0])
    for a in customers:
        q = f"{activated(a).year} Q{(activated(a).month - 1) // 3 + 1}"
        cohorts[q][0] += 1; cohorts[q][1] += a in stayed
    write_csv(os.path.join(args.out, "cohorts.csv"),
              [{"install_quarter": q, "installed": n, "still_active": s, "retained": round(s / n, 4)}
               for q, (n, s) in sorted(cohorts.items())])

    # Open A/R by age, and by account.
    aging = collections.Counter(); open_by = collections.Counter(); oldest = {}
    for aid, e in det.items():
        for inv in e["invoices"]:
            if inv["void"] or not inv["remaining_due"]:
                continue
            days = (today - date(inv["due_date"])).days
            aging[next(n for lim, n in AGING if lim is None or days <= lim)] += inv["remaining_due"]
            open_by[aid] += inv["remaining_due"]
            if days > 0:
                oldest[aid] = min(oldest.get(aid, inv["due_date"]), inv["due_date"])
    write_csv(os.path.join(args.out, "aging.csv"), [{"days_past_due": n, "amount": aging[n] / 100} for _, n in AGING])

    # Plans and rentals on active accounts. A bulk-tenant home's internet plan is billed to the HOA master
    # (the home gets a $0 charge), so it counts in `accounts` and `via_master` but not in revenue; the
    # home's own extras (upgrades, rentals, IPs) are billed to the home and do count.
    def is_bulk(aid: str) -> bool:
        return accounts[aid]["account_type"]["id"] == BULK_HOME_TYPE_ID
    current = [a for a in accounts if accounts[a]["account_status_id"] in active_ids]
    retail = [a for a in current if not is_bulk(a)]
    # Keyed by (name, type, amount): Sonar has distinct services that share a name at different prices.
    services = collections.Counter(); via_master = collections.Counter()
    mrr = retail_mrr = 0
    for aid in current:
        for s in det[aid]["account_services"]["entities"]:
            key = (s["service"]["name"], s["service"]["type"], s["service"]["amount"])
            services[key] += s["quantity"]
            if is_bulk(aid) and key[1] == "DATA":
                via_master[key] += s["quantity"]
                continue
            mrr += s["quantity"] * key[2]
            if not is_bulk(aid):
                retail_mrr += s["quantity"] * key[2]
    write_csv(os.path.join(args.out, "services.csv"),
              [{"service": k[0], "type": k[1], "accounts": c, "via_master": via_master[k], "price": k[2] / 100,
                "monthly_revenue": (c - via_master[k]) * k[2] / 100}
               for k, c in services.most_common()])

    # Credits and adjustments (discounts), grouped by description.
    adjustments = collections.Counter(); adj_accounts = collections.defaultdict(set)
    for aid, e in det.items():
        for cr in e["credits"]:
            if cr["void"] or cr["creditable_type"] != "Discount":
                continue
            text = ((cr["creditable"] or {}).get("description") or "").lower()
            kind_ = next((k for k, rx in ADJUSTMENT_RULES if text and re.search(rx, text)),
                         "No description" if not text else "Other")
            adjustments[kind_] += cr["amount"]; adj_accounts[kind_].add(aid)
    write_csv(os.path.join(args.out, "adjustments.csv"),
              [{"type": k, "amount": v / 100, "accounts": len(adj_accounts[k])} for k, v in adjustments.most_common()])

    # Accounts worth a look.
    flags = []
    recent = today - dt.timedelta(days=45)
    for aid in sorted(accounts, key=int):
        e, st = det[aid], accounts[aid]["account_status_id"]
        has_data = any(s["service"]["type"] == "DATA" for s in e["account_services"]["entities"])
        if st in active_ids and not has_data:
            flags.append({"account_id": aid, "issue": "Active with no internet plan", "detail": "No DATA service on the account"})
        # A bulk home's monthly HOA charge is $0 on the home, so for it any charge counts as billed.
        elif st in active_ids and activated(aid) and activated(aid) < recent and not any(
                date(d["created_at"]) >= recent and (d["amount"] > 0 or is_bulk(aid)) and not d["reversed"]
                for d in e["debits"]):
            flags.append({"account_id": aid, "issue": "Active but not billed in 45 days", "detail": ""})
        if st == suspended_id:
            since = next((d for d, s in reversed(timeline[aid]) if s == suspended_id), None)
            flags.append({"account_id": aid, "issue": "Suspended now",
                          "detail": f"since {since}; ${open_by[aid] / 100:,.2f} open" if since else f"${open_by[aid] / 100:,.2f} open"})
        elif st not in active_ids and st != cancelled_id and activated(aid):
            flags.append({"account_id": aid, "issue": f"Installed, now {status[st]['name']}",
                          "detail": "Not counted as cancelled; check whether it is still a customer"})
        if aid in oldest:
            flags.append({"account_id": aid, "issue": "Past due",
                          "detail": f"${open_by[aid] / 100:,.2f} open; oldest due {oldest[aid]}"})
        elif st not in active_ids:
            # Charges never invoiced (an order cancelled before its first bill) don't show in invoices.
            owed = open_by[aid] + sum(d["amount"] for d in e["debits"] if not d["invoice_id"] and not d["reversed"])
            if owed > 0:
                flags.append({"account_id": aid, "issue": "Balance on an inactive account",
                              "detail": f"${owed / 100:,.2f} owed; status {status[st]['name']}"})
    write_csv(os.path.join(args.out, "flags.csv"), flags)

    types = collections.Counter(a["account_type"]["name"] for a in accounts.values())
    summary = {
        "group": group["name"], "group_id": group["id"], "as_of": today.isoformat(),
        "accounts": len(accounts), "hoa_masters_left_out": masters, "account_types": dict(types), "project_ids": dict(projects),
        "status_now": dict(collections.Counter(status[a["account_status_id"]]["name"] for a in accounts.values())),
        "active_now": len(current), "suspended_now": sum(a["account_status_id"] == suspended_id for a in accounts.values()), "ever_installed": len(customers), "cancelled_before_install": len(never),
        "last_12_months": last12, "prior_12_months": prior12,
        "median_tenure_at_cancel_months": round(tenures[len(tenures) // 2], 1) if tenures else None,
        "cancelled_within_6_months": sum(t < 6 for t in tenures),
        "tickets_per_month_cancelled": tickets_per_month(churned), "tickets_per_month_stayed": tickets_per_month(stayed),
        "mrr": mrr / 100, "arpu": round(retail_mrr / 100 / len(retail), 2) if retail else None,
        "bulk_tenant_homes_active": len(current) - len(retail),
        "open_ar": sum(aging.values()) / 100, "past_due": sum(v for k, v in aging.items() if k != "Not yet due") / 100,
        "past_due_accounts": len(oldest), "delinquent_flagged": sum(bool(a["is_delinquent"]) for a in accounts.values()),
        "accounts_suspended_last_12_months": len({a for a in customers for d, s in timeline[a]
                                                  if s == suspended_id and d >= today - dt.timedelta(days=365)}),
        "accounts_failed_charge_avg_last_6_months": round(sum(r["accounts_failed_charge"] for r in monthly[-6:]) / min(6, len(monthly)), 1),
        "autopay_share_last_6_months": round(sum(r["payments_autopay"] for r in monthly[-6:]) /
                                             max(1, sum(r["payments_autopay"] + r["payments_manual"] for r in monthly[-6:])), 3),
        "payment_reversals": sum(r["amount"] for r in reversals) / 100,
    }
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)

    print(f"wrote {args.out}/: summary.json monthly.csv cancellations.csv cohorts.csv aging.csv services.csv "
          "adjustments.csv flags.csv, and cancel_notes.json (names customers: keep it out of anything shared)", file=sys.stderr)
    if summary["bulk_tenant_homes_active"]:
        print(f"NOTE: {summary['bulk_tenant_homes_active']} active accounts are bulk-tenant homes. Their internet "
              "plan is billed to the HOA master, which is left out, so MRR leaves the plan out and ARPU covers "
              "non-HOA accounts only; billed, collected and A/R cover only what homes pay themselves (upgrades, "
              "rentals, IPs). Use ffh_report.py for the community's HOA revenue and A/R.", file=sys.stderr)
    if len(projects) > 1:
        print("NOTE: the group spans several Project IDs: " + ", ".join(f"{k} ({v})" for k, v in projects.most_common()),
              file=sys.stderr)
    if elsewhere:
        print("NOTE: some homes with this group's Project IDs are under other groups (or none), and aren't in this "
              "review: " + ", ".join(f"{k} ({v})" for k, v in elsewhere.most_common()), file=sys.stderr)


if __name__ == "__main__":
    main()
