---
name: sage-intacct-api
description: >-
  Query InfoWest's books (entity E19) in Sage Intacct, Boston Omaha Broadband's multi-entity
  accounting system, read-only through a stdlib Python CLI, or build on its REST API: inventory
  items, stock on hand per warehouse, serial/lot availability, GL chart of accounts, account
  activity and balances, journal lines, trial balance and inventory valuation reports. Use whenever the user
  mentions Intacct, Sage, BoB accounting, GL accounts or balances, inventory/stock levels in
  accounting, or an Intacct sender ID, Web Services user, or XML API, even without "API". NOT for
  Sonar billing or Sonar inventory (sonar-api) or AMS (ams-db).
---

# Sage Intacct API (read-only)

Query BoB's Sage Intacct through a bundled Python CLI, and use the bundled references when
writing your own integration. Reads only by design: the client refuses every POST except the
query, allowed-operations, report-run and OAuth endpoints, and never sends PATCH or DELETE,
whatever the Web Services user's role would allow. It also refuses `GET
/services/core/session/id`, which hands out an XML API session (a login for the XML gateway,
where writes live), and paths with `..`, `#` or an encoded `.`/`/`. Intacct is BoB's general ledger for every sister company,
so a write is a finance change: if a task needs one, stop and route it to BoB finance.

## Setup

Most people need no Web Services user: sign in as yourself (below). Web Services users are
assigned by BoB's Intacct admins, with their app and role; nobody creates, picks or swaps one.
An instance like the one below is only for someone who has been assigned one, and uses exactly
the user ID, app and entity they were given. InfoWest's existing one, `infowest-api-ro`, is for
whoever BoB's admins have granted it to, not a default to copy.

Credentials live in `~/.config/infowest/.env` (exported vars win), one set per instance slug:

```bash
INTACCT_DEFAULT_INSTANCE=prod
# app registered at developer.sage.com with BoB's sender ID
INTACCT_PROD_CLIENT_ID=...
INTACCT_PROD_CLIENT_SECRET=...
INTACCT_PROD_USER_ID=<assigned-ws-user>
# sandbox: Boston Omaha-sandbox
INTACCT_PROD_COMPANY_ID=Boston Omaha
# login is user@company|entity
INTACCT_PROD_ENTITY_ID=E19
```

`SANDBOX` takes the same names (`--instance sandbox`); it is a copy of production from about
June 2026, so use it for testing, not for current numbers. Everything comes from BoB's Intacct admins, not from an
InfoWest admin: `.env.sample` explains each piece and who issues it, and
`references/infowest-instance.md` holds the current setup status. Read that file before
assuming an object, entity or instance works. When `whoami` fails, its error names the
cause: `unauthorized_client` means BoB hasn't added the client ID to Authorized Client
Applications for this Web Services user; `invalid_grant` "credentials are invalid" means the
company or entity is wrong (or the user isn't allowed that entity); `invalid_grant` "denied"
means the client is authorized but the user record itself is refused (inactive, unapproved,
no role, locked), which BoB must fix.

### Signing in as yourself (finance lookups)

An instance with `INTACCT_<SLUG>_AUTH=signin` runs as a person, with their own Intacct
permissions and audit trail, instead of a Web Services user. It needs its own Production app
(redirect URI `https://www.infowest.com`) that BoB has listed in Authorized Client
Applications; any entry for it works, whichever user it names, so pair it with a Web
Services user that has no access, since the app's secret could log in as that user:

```bash
INTACCT_ME_AUTH=signin
# the sign-in app
INTACCT_ME_CLIENT_ID=...
# required, PKCE or not
INTACCT_ME_CLIENT_SECRET=...
# checked at login, so a sandbox sign-in isn't saved here
INTACCT_ME_COMPANY_ID=Boston Omaha
# default entity; --entity E16 / --top-level switch
INTACCT_ME_ENTITY_ID=E19
```

The person runs `intacct.py --instance me login` **in their own terminal** (it prompts for
input, so Claude can't run it): it opens Intacct's sign-in page, and they paste the address
the browser lands on back into the terminal, never into chat (it carries a one-time code).
After that, every command on `--instance me` runs as them. The refresh token is saved in
`~/.config/infowest/intacct-tokens/<slug>.json`, owner-only (0600; on Windows, the profile
folder's permissions); never read,
print or copy that file. `logout` deletes it; `logout --revoke` also ends it at Intacct, which
cuts off every API token that person has in the company, other apps' included. Not signed in,
or the sign-in expired: the error says to run `login` again. Status and live checks:
`references/infowest-instance.md`.

## Usage

```bash
python3 <skill-dir>/scripts/intacct.py [--instance sandbox] <command> [options]
```

Output is a table of curated columns; `--json` gives raw JSON, `--csv` a spreadsheet,
`--all-columns` every returned field. Row counts and paging notes go to stderr. Global flags
work before or after the command.

### Connection and discovery

```bash
intacct.py whoami                                   # token claims: user, company, entity, expiry
intacct.py --instance me login                      # sign-in instances only; the person runs it
intacct.py entities                                 # entities this login can see
intacct.py objects --filter '^inventory-control/'   # object names; --kind services|workflows|all
intacct.py model inventory-control/item --search qty   # fields, types, enums, related objects
```

Run `model` before guessing a field name. Object names are the path after `/objects/`;
`references/endpoint-catalog.md` lists all 1,184 paths by application.

### Inventory

```bash
intacct.py warehouses                                # active warehouses of this login's entity
intacct.py items --search conduit --in-stock         # item ID/name substring, qty on hand > 0
intacct.py stock --item B-IT00984 --summary          # on hand / on order / reserved across our warehouses
intacct.py stock --warehouse SGU-MCI --nonzero       # everything stocked in one warehouse
intacct.py stock --item IT000 --like                 # substring match on item ID
intacct.py available --serial 1234 --like            # which bin/warehouse holds a serial or lot
intacct.py report inventory-control/inventory-valuation --params '{"summaryLevel":"warehouseSummary"}'
```

Item IDs (`B-IT00984`, `IT00029`) and names (often the manufacturer part number) are BoB's;
the readable description is `extendedDescription` on items and `itemDescription` on
`available`. Find IDs with `items --search` rather than guessing. Filters are case-sensitive
unless the command says otherwise (`--like`, `--search` and `query --ignore-case` are not).

**Entity scoping differs by object** (verified 2026-10-14): `items`, `warehouses` and the GL
objects return only the login's entity, but `item-warehouse-inventory` (`stock`) and
`item-warehouse-available-inventory` (`available`) return every sister company's warehouse
rows too, in production as well. So the client limits every query of those two objects,
from any command including `query`, to the warehouses the login's own `warehouse` object
returns (inactive ones included) and says so on stderr; `--warehouse` narrows to one of
them, and another company's warehouse ID returns nothing. `get` refuses those two objects,
since a GET can't be filtered. There is no override. Do the
same in your own code (`Client.query` already does), or an "InfoWest" total silently
includes UBB and AireBeam stock. The client does not scope reports: the
`inventory-valuation` example hasn't been checked for sister-company warehouses, so check
its warehouse column before trusting a total. Item-level quantities
(`items`) come back empty rather than `0` when there is nothing.

Posted inventory transactions (transfers, the daily Infra Ops material costing) are
`inventory-control/document`, `document-line` and `document-line-detail`. Since 2026-11-17
BoB's "View Only - All" role includes Inventory Control, so `infowest-api-ro` and sign-ins
with that role read them, as `iw-inventory-ro` always has; a 403 means the login's role
lacks Inventory Control. `references/recipes.md` has the joins and fields.

### Purchase orders

```bash
intacct.py open-pos                                  # open POs: value still to receive, bucketed by dueDate
intacct.py open-pos --days 45 --csv                  # widen the "next N days" bucket
intacct.py open-pos --vendor "Power & Telephone" --lines   # one row per open line
intacct.py --instance me --entity E16 open-pos --doc-type "FFH Inventory Purchase Order"
```

`open-pos` reads the open headers (state `pending`/`inProgress`) and their lines, and values
each PO at `quantityRemaining * unitPrice`, so partly received POs count only what's left.
**Intacct's dates are not a shipping schedule**: `dueDate` is the only date filled in, it
isn't kept current (42 of 83 open POs looked overdue on 2026-10-16 while purchasing had
current dates for all of them), and POs carry no payment terms. For ship dates, receipts and
when the invoice is due, match `basePO` (the number without its `-B`/`-B1` backorder suffix)
to the `SagePO#` field on ClickUp requisitions; the `iw-clickup` skill's
`references/warehouse-space.md` has the field IDs and naming conventions.
`references/recipes.md` has the PO object details.

### General ledger

```bash
intacct.py accounts --search inventory               # chart of accounts (5-digit numbers, shared by all entities)
intacct.py accounts --range 10000,19999 --type balanceSheet
intacct.py gl-activity --start 2026-05-01 --end 2026-05-31            # debits, credits, net per account
intacct.py gl-activity --account 53000-53099 --by month,vendor --start 2026-01-01   # cost by vendor by month
intacct.py gl-activity --account 43000-43010,53071 --by month,department --start 2026-01-01
intacct.py gl-lines --account 14000 --start 2026-05-01 --end 2026-05-31  # the journal lines behind it
intacct.py gl-lines --account 53071 --start 2026-07-01 --resolve-card   # card batches split by merchant
intacct.py gl-lines --vendor "Intrado Life & Safety, Inc." --vendor FFSGV000495 --detail
intacct.py gl-activity --market BEAD.SEVIER --by month --no-by-account --start 2026-01-01   # a market and those below it
intacct.py periods --start 2026-01                  # lines per month, last entered, entered in the last 7 days
intacct.py balance 14000,20000 --as-of 2026-09-30   # balances (trial balance report, ~1-3 min)
intacct.py trial-balance --month 2026-09            # opening, debits, credits, closing per account
intacct.py trial-balance --month 2026-09 --account 14000,14001 --save ~/Downloads/tb.csv   # outside any checkout
intacct.py report inventory-control/inventory-valuation --params '{"summaryLevel":"warehouseSummary"}'
```

`gl-activity` is one aggregate query over posted journal entry lines (`txnAmount` is an
absolute value; `txnType` says debit or credit, and net = debits - credits). It is **period
activity, not a balance**: no opening balances. It matched Intacct's trial balance to the
cent in the sandbox (May) and production (September) (2026-10-14, see
`references/infowest-instance.md`); the report alone omits accounts whose activity nets to
zero, which `gl-activity` still lists. `--by` adds any of `month`, `vendor`, `department`,
`location`, `journal`, `market` to the account grouping, still in one aggregate query, so a cost-by-vendor-by-month
table needs no line pull and no local script. `--account` takes IDs and ranges
(`43000-43999,53071`); `--vendor` (repeatable, on both commands) takes a vendor ID or exact
name, commas included. `--market` (both commands, repeatable) takes a market (BoB's name for
a project) and everything below it in the project tree; repeated markets are added together,
each line counted once. `--by market` groups by market, and `--no-by-account` drops the
account grouping. See "Markets (projects)" in `references/recipes.md`.

`gl-lines` shows the journal (`APJ` bills, `CDJ` credit card, `GJ` manual, `CRJ` receipts,
`ARJ` Underline's settlement, `EOPADJ` end-of-period) and vendor by default; `--detail` adds
the vendor ID and the entry's description, which names reclasses and accruals ("Sep 2026 Dept TB Reclass"). Credit card
batches post one vendorless `CDJ` line per statement date, account and department:
`--resolve-card` splits each into the card transactions behind it with the merchant in
`cardPayee` (one extra query; it only splits when the card lines add up to the batch, else it
lists the candidates). It never fetches the card transaction's description, which carries the
cardholder's name.

Intacct's REST API has no books-closed date (checked 2026-10-16). `periods` shows what is
still moving instead: posted lines per month, when the latest was entered, and how many were
entered in the last `--recent` days. Reclasses keep landing in months that look finished, so
quote a figure as "as of" the run date and ask BoB finance when it matters whether a month
is closed.

Before analysing revenue or cost lines, read `references/recipes.md`: which accounts, vendors
and Sonar GL codes make up VoIP, data center and circuit figures, how Underline's settlement
posts, and the posting quirks that move money between months and accounts.
For balances use `balance` or `trial-balance`, which run Intacct's trial balance report.
`balance` returns the report's closing figure, which for income and expense accounts is
fiscal-year-to-date activity, not a point-in-time balance. Don't
derive balances by summing journal lines: Retained Earnings is computed by Intacct's close
with no lines behind it, and the AP control account also differed (2026-10-14).

Reports run asynchronously: the CLI queues the run, polls every 15 s, and downloads the
output (CSV by default). Each run takes one of the company's offline process slots, shared
with BoB's scheduled jobs and people running reports in the UI, so expect queueing and don't
loop over reports. Parameter shapes: `intacct.py get /services/core/model -q
name=services/reports/general-ledger/trial-balance`, or the spec. If `--wait` runs out, the
error prints the `report-download` command to fetch it later.

### FFH monthly revenue report

`scripts/ffh_revenue_report.py` rebuilds FFH accounting's monthly "Revenue to Date" workbook
(.xlsx) from E16 GL 43000 by market and Class. Its October 2026 run matched accounting's
report to the cent on all 64 projects. It needs a personal sign-in that can read E16 (the
InfoWest Web Services user sees only E19):

```bash
ffh_revenue_report.py 2026-10 --instance <your-signin> --bob passing-report.xlsx -o "FFH Revenue 2026-10.xlsx"
```

Customers and passings aren't in Sage. They come from the BOB passing report, a .xlsx on
FFH's shared Google Drive ("FFH Developments, Pipeline, Financial Statements", tab "FFH
Passing Report"): passings are its Unit Count (contracted units) and customers its Total
Closings at the month's end. Download it with the Google Drive connector; the Sheets API
can't read an uploaded .xlsx. The passing report's month is final on the 1st of the next;
the GL has no closed date, so check `intacct.py --entity E16 periods` before treating a run
as final. The script's
docstring and constants hold the rest: HOA/Marketing/JV categories, the BOB project to Sage
market map (`BOB_MARKET`; new projects print a warning), and lines accounting combines.

### Anything else: the query service

```bash
intacct.py query accounts-payable/vendor --fields id,name,totalDue \
    --where totalDue gt 500 --where status eq active --order totalDue:desc
intacct.py query general-ledger/journal-entry --fields id,postingDate,glJournal.id \
    --where postingDate eq priorMonth --where glJournal.id in GJ,APJ
intacct.py query general-ledger/journal-entry-line --fields glAccount.id,sum:txnAmount,txnType \
    --where entryDate between 2026-07-01,2026-09-30
intacct.py query --body q.json                     # full JSON body; an array runs several queries
intacct.py get inventory-control/item/123          # one full record by key
```

`--where FIELD OP VALUE` maps to `{"$OP": {FIELD: VALUE}}`; `in`/`between` take
comma-separated values, CSV style, so quote a value that contains a comma
(`'"Intrado Life & Safety, Inc.",TeleDynamics'`); `null` means empty. Multiple `--where` AND together; `--expr
'1 and (2 or 3)'` combines them by 1-based position instead. Dot notation reaches related records
(`item.id`, `glAccount.name`); a parent can't pull its lines, so query the line object. Add
`--show-body` to see the JSON sent (after warehouse scoping). Values must match the field's model type (integer
`onHand` rejects `"0"`; string-typed `quantityOnHand` rejects `0`): the CLI sends strings and
resends with the type the 400 names, noting it on stderr; in your own code check `model`
first. Aggregates fail with a generic 422 on some objects (`item-warehouse-available-inventory`);
fetch rows and count locally there. `references/api-guide.md` §5 covers operators, relative
dates, aggregates and paging.

## Cost and limits

Every query page (up to 4,000 rows) is one API transaction billed against BoB's monthly
tier (Tier 1 is 100,000); overage is charged, not blocked. Prefer one aggregate query over
pulling rows to sum locally, keep `--limit` sensible, and don't poll on a tight schedule.
The CLI retries 429/503 with `Retry-After`, and a read that times out or drops its connection
(4 more tries, 4-32 s apart), and runs serially; keep your own code serial too. A report submit
that times out is not retried, since Intacct may already have queued the run: check the report
queue before running it again.

## Entities

| Entity | Intacct name | Company |
|---|---|---|
| `E19` | FIF St George LLC | InfoWest |
| `E16` | Fiber Fast Homes LLC | FFH |
| `E23` | Utah Fiber (only on logins that include it; first read through the API 2026-10-27 on a personal sign-in) | InfoWest + UBB, for BEAD |

The token is pinned to `INTACCT_<SLUG>_ENTITY_ID`, so results are that entity's view.
InfoWest's Web Services users are limited to E19 with no top-level access (production and
sandbox, verified 2026-10-14): `--entity E16` is refused with `invalid_grant`, and
`--top-level` lands back in E19. Don't try other Web Services logins to get around that.

Sign-in instances are different: a person reaches exactly the entities their own Intacct login
allows, and `--entity` / `--top-level` switch among them. So **FFH questions go through the
person's sign-in**: `intacct.py --instance me --entity E16 gl-activity ...` works when their
Intacct user has E16 (verified 2026-10-16), and if it's refused, the login lacks E16 and BoB
must grant it. That is deliberate (decided 2026-10-15): there is no extra allowlist in the
CLI, so Intacct's own user setup is the only limit. State which entity a figure comes from.
The chart of accounts is shared, but each entity uses it differently (FFH books data center
transport partly in circuits, see `references/recipes.md`).

If a command says an instance isn't configured, the error lists the instances that are; the
usual cause is `INTACCT_DEFAULT_INSTANCE` naming a slug that has no credentials.

## Writing your own integration

Read `references/api-guide.md` first (auth, entity targeting, URL shapes, query grammar,
reports, limits, errors, Sage's MCP server). Then:

- `references/infowest-instance.md`: ownership, entity IDs, the Web Services user's scope,
  setup status, and the first-run checks still open.
- `references/recipes.md`: what makes up VoIP, circuit and data center figures (accounts,
  vendors, Sonar GL codes), how Underline's monthly settlement posts, the E19 region and
  tower markets, what each journal means, posting quirks, the purchase order
  objects, and which items are BEAD material (`B-` prefix).
- `references/endpoint-catalog.md`: every REST path by application (generated; rerun
  `scripts/build_endpoint_catalog.py` after a Sage quarterly release).
- `references/upstream/`: the official pages, vendored. The query service guide is split into
  four `query-service-*.md` files by topic (one example per operator in `-operators`); `xml-rest-object-map.md` translates XML names (`ITEMWAREHOUSEINFO`,
  `GLENTRY`) that partners and older docs use. `UPSTREAM.md` says where each came from.

In Python, import `Client` and `query_body` from `scripts/intacct.py`, which already handle
the token, paging and throttling. Partners describe access in XML terms ("sender ID, sender
password, WSU, WSU password, locationid"): in REST the sender ID only registers the app, the
Web Services user's password is not used, and the entity goes after `|` in the username.

## Data handling

Intacct holds BoB's books for every sister company, plus vendor bank details, employee
records and customer balances. `View Only - All` can read all of it. Pull only the objects
the task needs, prefer aggregates to raw rows, keep vendor/employee personal fields out of
output unless asked, and don't put GL figures or exports anywhere outside InfoWest/BoB
without the user's explicit approval. Never commit exported CSVs or report files.
