# FFH market review (churn, A/R, collections for one community)

The repeatable version of the Arizona City review FFH leadership asked for on 2026-10-29: how many customers a community has, how fast they leave and why, what they owe, how hard collections are working, and which accounts need someone's attention. `scripts/ffh_market_review.py` does the Sonar pulls and arithmetic; the reasons and the write-up are yours. Read `ffh-tenant.md` first.

## Run it

```bash
python3 scripts/ffh_market_review.py --list-groups              # id, account count, name
python3 scripts/ffh_market_review.py "Arizona City" -o azc_review
python3 scripts/ffh_market_review.py --group-id 96 --as-of 2026-10-31 -o tr_review
```

It takes a **community account group**, not a Project ID (custom fields can't be filtered server-side; groups can). `--list-groups` also shows builder `(Client)` groups and billing flags such as `HOA Included Services`: don't review those, they span the whole company. When the group spans several Project IDs, or a Project ID has homes under other groups (or under none), the script says so on stderr; say it in the report too (`ffh-tenant.md` lists the known mismatches). The second check reads every account's Project ID in the tenant (custom fields can't be filtered server-side), one extra pass of about 14 requests at FFH's size (not timed); HOA masters are left out of it.

`--as-of` sets the snapshot date for aging and where the last-12-months window ends. It doesn't rewind the data: statuses, balances and services are read as they are now, and installs, cancellations and suspensions later in the as-of month still count in that month. About 30 seconds to a minute for 100–250 accounts.

`-o` is required (except with `--list-groups`). Point it at a folder outside any git repo: `cancel_notes.json` names customers and must never be committed.

HOA masters (`Bulk Tenant – Master`) are left out: a master isn't a customer and its history is thousands of per-home charges. In an HOA community each home's internet plan is a $0 charge on the home and a real one on the master. So the script leaves bulk-tenant homes' plans out of MRR, works out ARPU from non-HOA accounts only (null when there are none), and counts the home's $0 HOA charge as billing in the "not billed in 45 days" flag. Billed, collected and A/R still cover what homes pay themselves: upgrades, rentals and public IPs. Waxpool on 2026-11-11 had about $465 a month of those, and $4,775 past due across 22 homes. The script prints a NOTE whenever the group has active bulk-tenant homes. Use it for churn, installs and home-level collections in HOA communities, and `ffh_report.py` for the HOA revenue and A/R on the master.

## Without a token: the Gateway's `market_review`

The Sonar MCP Gateway's `market_review` Tool (iw-mcp #120) runs the same review for people without an FFH Sonar token, such as FFH leadership on claude.ai. It needs the `iw-mcp-sonar-ffh` and `iw-mcp-sonar-billing` groups. It matched this script on 2026-11-11: same-day runs agreed in every figure and row for Arizona City and, after iw-mcp #124, in every figure checked for the HOA community Waxpool (MRR, ARPU, services, flags, A/R, aging). Both put charges, payments and reversals in the US Eastern month they fell in, like `ffh_report.py` (the Tool since iw-mcp #171): on 2026-11-20 same-day runs for Arizona City agreed in all 35 monthly rows, including the month-end evenings that had split by UTC month before, and in every summary figure. Use the same definitions, reason table and write-up below. Where it differs:

- `list_groups: true` replaces `--list-groups`, and `as_of` replaces `--as-of`.
- It refuses builder `(Client)` groups by name, and any group over 400 accounts (HOA masters not counted). Run the script for those if there's a real reason to.
- It returns no notes (no `cancel_notes.json`). Read each cancelled account's notes with the Gateway's `account_notes` Tool, then classify them.
- Everything comes back inline except cancellations and flags, which also come as a CSV link that expires after 15 minutes. Give the user the link.
- Cancellation rows include Sonar's Cancellation Reason (custom field 107) when it is filled. Project IDs drop the `FFH ` prefix. Results are cached for up to an hour (`readAt`).

## What it writes

| File | Holds |
|---|---|
| `summary.json` | Headline figures: accounts, statuses now, last 12 months vs the 12 before (installs, cancellations, suspensions, monthly and annualized churn), median tenure at cancel, ticket rates, MRR and ARPU from current services (HOA-paid plans left out, ARPU from non-HOA accounts), `bulk_tenant_homes_active`, open and past-due A/R, suspended and failed-charge counts, autopay share |
| `monthly.csv` | Per month: customers at start and end, installs, cancellations, suspensions, accounts with a failed charge, manual vs autopay payments, billed, collected net of reversals |
| `cancellations.csv` | One row per cancelled account: dates, tenure, status path, tickets, balance, and an empty `reason` column for you to fill |
| `cancel_notes.json` | Notes from the 120 days before each cancellation (and any mentioning "cancel"), plus ticket subjects. **Names customers: read it, never share it or paste it into the report** |
| `cohorts.csv` | Installs per quarter and how many are still active |
| `aging.csv` | Open invoice balances by days past due on the snapshot date |
| `services.csv` | Plans and rentals on active accounts, catalog price, monthly revenue (price overrides aren't applied; services sharing a name at different prices get a row each). `via_master` counts bulk-tenant homes whose plan the HOA master pays, which are left out of monthly revenue |
| `adjustments.csv` | Discounts grouped by their description: write-offs, refunds, service credits, payments recorded as discounts, undescribed |
| `flags.csv` | Accounts worth a look: past due, suspended now, installed but now Inactive or Do Not Bill, active with no internet plan, active but not billed in 45 days (a bulk-tenant home's $0 HOA charge counts as billed), balance on an inactive account (uninvoiced charges included) |

### Definitions

- A **customer** counts from activation (`activation_date`, else the first move to an active status) until the date the account last moved to Cancelled. Suspended accounts still count. Accounts cancelled before install are left out of churn and reported as `cancelled_before_install`.
- **Inactive** and **Do Not Bill** accounts that were installed are not counted as cancelled; they appear in `flags.csv` for someone to decide. Inactive accounts that were never installed are leads, not customers.
- **Monthly churn** is the window's total cancellations divided by the total of its start-of-month customer counts (an average monthly rate); **annualized** compounds it (1 − (1 − m)¹²). The last-12-months window includes the current partial month.
- **MRR and ARPU** come from catalog prices of services on active accounts. MRR includes bulk-tenant homes' own extras but not their HOA-paid plan; ARPU is non-HOA MRR over non-HOA active accounts (retail, commercial and government alike). So in a mixed community MRR ÷ accounts isn't ARPU.
- Status history comes from the account's audit log (`logs` rows for the Account itself), so it's exact to the day (the UTC day, so a late-evening change on a month's last day lands in the next month).
- **Months** for billed, collected, payments and failed charges are US Eastern: a timestamp counts in the month it fell in at midnight Eastern, as in `ffh_report.py`.

## Classify cancellation reasons

Sonar's Cancellation Reason field (account custom field 107) was filled on 1 of 29 Arizona City cancellations, so read `cancel_notes.json` and put one of these in `cancellations.csv`'s `reason` column:

| Reason | Controllable? | Notes usually say |
|---|---|---|
| Moved or sold home | No | moving, sold, new owners, leaving the area; note when service was handed to the next occupant |
| Switched provider | Yes | Cox, T-Mobile, cable bundle, "old provider", employer-paid service; say if speed, Wi-Fi or router trouble came first |
| Service quality | Yes | speeds below plan, drops, coverage, repeated R&R, without naming a competitor |
| Non-pay | Yes | failed charges, suspended, final notice, write-off of balance and equipment |
| No longer needed | Partly | "no longer needs internet", often after payment trouble |
| Cancelled before install | n/a | not fiber-eligible, install failed, changed mind before activation |
| Unknown | n/a | no contact, no reason recorded |

It's a judgment call: say so in the report, and count the competitors named.

## Write it up

FFH leadership wanted one page they could share: a dashboard (the Dashboard Artifact type, attached files marked `fixed: true`) or a short doc. The Arizona City version ran in this order, which worked:

1. One-sentence takeaway, then tiles: active customers, annualized churn (vs the prior 12 months), installs in the last 12 months (vs prior), MRR and ARPU (in an all-HOA community ARPU is null: show `bulk_tenant_homes_active` instead), past-due A/R.
2. Growth: customers at month end; installs vs cancellations per month, split by reason.
3. Why customers leave: reasons bar chart; median tenure at cancel, share leaving within six months, tickets per month for leavers vs stayers; retention by install quarter.
4. Receivables and collections: aging; billed vs collected; failed charges and suspensions per month with the autopay share.
5. What customers buy: plans and rentals. Credits and adjustments.
6. Accounts to look at, by Sonar account ID only.
7. How it was built: the group, the snapshot date, the definitions above, that reasons are a judgment call, that homes passed (penetration) aren't in Sonar.

## Reading the numbers

- **Growth vs churn.** Low churn with flat customers means sales stopped. Arizona City: churn halved year over year (15% to 8%), but installs fell from 58 to 9.
- **Clean A/R can hide work.** Arizona City had $60 past due but ~20 accounts a month with a failed charge and only ~16% of payments on Sonar autopay: staff ran the rest. Look at `accounts_failed_charge` and the autopay share next to the aging.
- **Short repeated suspensions** (median 1 day, one account 14 times) are dunning working. Long ones with large balances are a write-off queue. Trinity Ranch on 2026-11-06 had a batch of accounts suspended with balances due since 2024.
- **Payments recorded as discounts.** Several markets took initial payments online or by phone and entered them as Sonar discounts. They never count as cash collected, so a cash-basis Marketing project (`ffh-tenant.md`, revenue categories) can read low or negative in FFH's report. Large "No description" discounts that match a month's bill are usually the same thing.
- **Delinquent flag.** `is_delinquent` follows the tenant's settings, so zero flagged accounts doesn't mean nothing is past due: use the aging.
- **AireBeam.** In Arizona City, AireBeam does installs and support, and notes link to matching AireBeam Sonar accounts. Those are a different tenant: this script doesn't read them.
