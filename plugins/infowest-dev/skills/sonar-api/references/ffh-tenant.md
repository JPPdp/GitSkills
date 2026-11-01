# Fiber Fast Homes (FFH) Sonar tenant

`https://ffh.sonar.software/api/graphql`, reached with `--instance ffh` (`SONAR_FFH_URL` / `SONAR_FFH_TOKEN`). A separate tenant from InfoWest's: its own users, logins, customers and IDs. Nothing in `reference-data.md` applies here. Everything below was read live on 2026-10-28; re-check the IDs before writing code that depends on them.

## IDs

| What | FFH values |
|---|---|
| Company | one: 1 Fiber Fast Homes, LLC |
| Account statuses | 1 Active, 2 Inactive, 3 Lead, 4 Suspended, 5 Cancelled, 6 Pending Order, 8 NOT SERVICEABLE, 9 Do Not Bill (only 1 activates an account) |
| Account types | 1 Retail Subscriber – Individual, 2 Commercial, 3 Government, 4 Bulk Tenant – Individual, 5 Bulk Tenant – Master |
| Account custom fields | 1 SMS Opt In, **2 Project ID**, 3 Customer PIN, 4 Sales Rep, 5 CSR, 39 Calix SMx subscriber ID, 107 Cancellation Reason, **108 Sage Customer ID** |
| Job custom fields | 6 Test Job |
| Phone number types | 1 Home, 2 Work, 3 Mobile |
| Ticket groups / job types | 16 groups; 17 job types (14 enabled), 7 of which change account status or disconnect on completion (2, 6, 8, 42, 43, 76, 79) |

**Same IDs, different meanings.** Account status 1 is *Lead* on IW but *Active* here; phone type 1 is *Work* on IW but *Home* here (IW: 1 Work, 2 Home, 3 Fax, 4 Mobile). Code shared between tenants must resolve IDs to names per tenant, never reuse a constant. The schema itself is identical: introspection on 2026-10-28 returned the same 1,419 types on both, so the same queries work on both.

Custom field 3 (Customer PIN) is the caller-verification secret, FFH's equivalent of IW's security question and answer: don't return it in reports or lookups.

About 6,700 accounts, roughly 5,600 Active. Nearly all are type 4 (homes in bulk-billed communities); type 1 is retail.

## Projects: Project ID for reporting, community groups to pull one market

**Project ID** (custom field 2, values like `FFH Cordova3`) is the project key FFH's revenue report uses. Read it with `custom_field_data(custom_field_id: 2)` on the account. Custom field values can't be filtered server-side, so finding one project's accounts by Project ID means reading every account in the tenant. Account groups (91 of them) mix three things:

- community and phase groups (`Cordova Palms 1`, `Wilford Preserve 2B`, `Arizona City AZ - Retail`, ...);
- builder or client groups, named `... (Client)` (Dream Finders Homes, Mandrake, Invitation Homes, ...);
- billing flags: `HOA Included Services`, `Rent Included Services`, `Automatic Payments`, `Additional Services`, `NOT SERVICEABLE`, `Closed-No Service`.

**To work on one community (churn, A/R, a market review), filter by its community group on the server** instead of scanning the tenant. Look the group up by name, since IDs are per tenant, then filter accounts by it:

```graphql
{ account_groups(search: [{string_fields: [{attribute: "name", search_value: "Arizona City", match: true}]}]) { entities { id name } } }
```

```graphql
query($group: Int64Bit!, $page: Int!) {
  accounts(include_archived: true, paginator: {page: $page, records_per_page: 500},
           reverse_relation_filters: [{relation: "account_groups", search: [{integer_fields: [{attribute: "id", search_value: $group, operator: EQ}]}]}]) {
    page_info { total_count total_pages }
    entities { id account_status { name } custom_field_data(custom_field_id: 2) { entities { value } } }
  }
}
```

On 2026-10-29 the group `Arizona City AZ - Retail` returned the same 130 accounts as Project ID `FFH Arizona City`. `account_groups(id: N) { entities { accounts { ... } } }` returned the same count; whether that nested form includes archived accounts wasn't tested (Arizona City has none), so prefer the `reverse_relation_filters` form with `include_archived: true`.

Groups and Project IDs aren't the same key, though. On 2026-10-29, 25 of 76 Project IDs matched one community group exactly. Most of the rest differ only by a few homes tagged with a neighbouring phase's group, but some don't map one to one:

- one group covers several Project IDs: `Trinity Ranch` (TrinityRanch, 1.2, 1.3), `Groves at Olde Georgetown` (1A, 1B), `Benton Grove BTR` (BentonGrove, BentonPonite B2R), `Reverie Palm Coast 1` (both Reverie IDs), `Serenade at Ovation` (Serenade, Serenade2), `Cedar Creek at Owen's Road` (both CedarCreek IDs);
- one Project ID is split across groups: `FFH Prairie Oaks` is under builder-named groups (`DFH-`, `DR Horton-`, `Cardel-Prairie Oaks 1`).

So pull a market by its group, read Project ID on what comes back, and say so when the two disagree. Revenue and A/R by Project ID (`scripts/ffh_report.py`) stay on the custom field.

**Project ID is a required dropdown** (`enum_options`, about 80 values, 2026-11-11), so a new phase needs its value added to the field's options before any account can carry it. Each value is also the Sage Intacct **Market** the monthly AR upload books that home to (FFH accounting confirmed every value has a matching Market, 2026-11-10; the one alias is `FFH Crossroads` → Market `FFH CR LLC`). FFH staff set it by hand when an account is created, which is how homes drift into the wrong phase.

**Where a home's correct phase comes from:** FFH's per-community "End-User (Onboarding) Tracker" sheets in Smartsheet. Each has a `SONAR Account ID #` column and, on most, `PHASE` (Dunn's Crossing adds `Billing`: homes billed to North Pointe Residences belong to `FFH Dunn Nrthpointe`, not Dunn4). The trackers also hold homeowner contact details, so read only those columns (`GET /sheets/{id}?columnIds=...`). Comparing them to Sonar on 2026-11-10/11 corrected about 450 homes' Project IDs. FFH's monthly check is the n8n workflow *FFH monthly Project ID check* (`VxemihqhYl2drmjK`): it expects each tracker phase to map to the Project ID most of that phase's homes carry, plus the North Pointe rule, and emails the mismatches and per-Project-ID counts two business days before month end.

**Sage Customer ID** (custom field 108, TEXT, unique, not required; created 2026-11-11) holds the Sage Intacct customer ID (`FFV000…`) on the master accounts only: all 38 active type-5 masters carry one. Account 87 `UNAVAILABLE` is a type-5 placeholder with status NOT SERVICEABLE and has none. The AR upload takes each master's customer ID from this field. Master names in Sonar differ from Sage's customer names (e.g. `Moore Farm Phase 4 HOA` is Sage's `Moore Farms Master HOA`) and FFH asked that master/anchor accounts **not be renamed**; the FFV ID is the link. A new community's master needs its FFV ID entered when it's created.

## How billing works

- **HOA and build-to-rent communities bill through a master account** (type 5, Bulk Tenant – Master). Each month the master gets **one charge per home**, and each home's own account (type 4) gets a matching **$0** charge. The master's charge carries `linked_debit_id` = the home's $0 debit, which is how to tie a master dollar to a home. The per-home rate is set per master (and a few masters carry two rates); read it from the charges rather than assuming one.
- **HOA homes are billed on the 1st.** In September 2026, 10,052 of 10,420 charges were dated 9/1. Retail accounts (type 1) bill on their own cycle dates through the month.
- **Crossroads** (JV, FFH CR LLC) is the exception: its master gets a single `BTR - Fiber 1GB` charge for the whole community, not one per home, so its homes show no billed lines.
- **A/R for bulk communities sits on the master**, so it can't be split by phase. Retail A/R sits on each home's own account.
- There are no parent/child links: `parent_account_id` is empty on every account. Use `linked_debit_id` instead.

### Which master bills which Project IDs (September 2026)

Built by following each master charge's `linked_debit_id` to the home's account. A master's own Project ID is often only the first phase it bills.

| Master's Project ID | Bills homes in |
|---|---|
| Atlantis Pointe | Atlantis Pointe, DO NOT USE (1 home) |
| Beacon Lake 4B | Beacon Lake 4B, Beacon Lake 4C |
| BentonPonite B2R (Wren Hollow) | BentonPonite B2R, BentonGrove (4 homes) |
| CCReserve | CCReserve, CountryWalk (3 homes), DO NOT USE (1) |
| CedarCreek-Owens | CedarCreek-Owens, CedarCreek-Owen2 |
| CheswickSouth | CheswickSouth, CheswickSouth2, Wilford4 (1 home) |
| Cordova | Cordova, Cordova2, Cordova3, Cordova4 |
| Dunn2 | Dunn2, Dunn3, Dunn4 (two rates on this master) |
| Dunn Nrthpointe | Dunn Nrthpointe, Dunn4, Dunn3, Dunn2 (1 home) |
| Everlake | Everlake, Everlake2 |
| HartwoodLanding | HartwoodLanding, HartwoodLanding2 |
| Moore Farms | Moore Farms, Cottage IndnTrl (1 home) |
| OldGeoregetown1B | OldGeoregetown1B, OldGeoregetown1A |
| ReveriePalmCoast | ReveriePalmCoast, ReveriePalmCst2 |
| Sauls Ranch 1 | Sauls Ranch 1, Sauls Ranch 2, Sauls Ranch 3 |
| Serenade | Serenade, Serenade2 |
| Wilford2A | Wilford2A, Wilford2B, Wilford3A, Wilford3B |

Every other master (Arborwood, Avalon Woods, BentonGrove, Cottage IndnTrl, CountryWalk, CreeksideManor, EastQuarter, EdenTown, Fairfax, Hamlin Mdws, HamlinPointeN, HamlinRidgeN, LakesideHamlin, MountainBrookTH, PalmsWindermere, ParkviewHamlin, PotomacStation, Prairie Oaks, WaxPool, WhitsonWoods) bills only its own Project ID. Phases with no master of their own (Beacon Lake 4C, Cordova2–4, Dunn3, Dunn4, Everlake2, Wilford2B/3A/3B, ...) are billed entirely through a sibling's master.

The odd ones (a CountryWalk home on the CCReserve master, homes split between the two Dunn masters, homes tagged `DO NOT USE`) were Project ID mistakes; most were corrected from the Smartsheet trackers on 2026-11-10/11 (see Projects above), so this September map overstates them. A master's own IP, processing-fee and Crossroads charges have no linked home and stay on the master's Project ID. To regenerate this map for any month: `scripts/ffh_report.py <month> --no-ar --hoa-map map.csv`.

## Revenue categories and how Sage books them

FFH reports revenue in three groups. Sonar has no field for them; `scripts/ffh_report.py` keeps the mapping in its `CATEGORY` table (taken from FFH's September 2026 revenue report). New Marketing or JV projects must be added there, or they're counted as HOA.

| Category | Project IDs | Sage basis |
|---|---|---|
| HOA agreements | everything not listed below, including BentonPonite B2R (Wren Hollow, confirmed 2026-10-28; FFH's September 2026 report counts it on the BentonGrove line) | accrual: billed amounts; A/R transfers to Sage |
| Marketing agreements | Arizona City, Canebrake P1 (sold), CordovaB2r, Gateway, Harveston, Hazelwood, HillsdeVillage1A, McLaughlinVlg, MountainBridgeN/S, TrinityRanch (1.2, 1.3) | **cash**: collected payments; no A/R goes to Sage. Arizona City is also net of AireBeam's quarterly 50% share |
| JV, FFH CL LLC | Clearlake 1A, 1B, 3 | cash (the report matches collections) |
| JV, FFH CR LLC | Crossroads | accrual (billed equals collected) |
| UNMAPPED | DO NOT USE | not a real project; its homes need a correct Project ID |

FFH accounting confirmed these groups on 2026-11-16. Canebrake P1 was sold: it has no Sonar billing in September 2026, but stays in `CATEGORY` so earlier months still count as Marketing. FFH's report now shows one row per phase (Cordova, Cordova2, ... rather than one Cordova row), as `ffh_report.py` already does.

**Arizona City's AireBeam share.** AireBeam runs Arizona City and keeps 50% of what Arizona City bills. FFH doesn't pay it in cash: at the end of each quarter it books AireBeam's quarterly invoice as a journal entry against revenue (account 43000), so Arizona City's revenue in March, June, September and December is that month's cash less the whole quarter's share, and usually negative (−$3,756.30 fiber revenue in September 2026; −$2,951.30 fiber plus rental, which is the figure `revenue_sage_basis` compares to). The same invoice charges a flat fee per install, which goes to construction in progress (CIP 15155), not revenue. `ffh_report.py` shows the share in `partner_share` in each quarter's last month (50% of all the project's charges that quarter, master per-home charges counted under the home's Project ID as elsewhere, rounded half-up to the cent, per `REVENUE_SHARE`) and subtracts it from `revenue_sage_basis`. AireBeam's invoice is the figure Sage uses, and it can differ from Sonar's: for Q3 2026, AireBeam's invoice showed $19,914.59 billed (share $9,957.30), while Sonar billed $20,664.59 (share $10,332.30).

Checked against FFH's September 2026 report, after the Project ID corrections of 2026-11-10/11: HOA bulk fiber billed in Sonar was $289,933 against the report's $290,441 once BentonPonite B2R is counted with BentonGrove, which is where the report puts it. Eighteen HOA phases matched to the dollar, and most others were within $140, often because the report counts a home's IP or speed upgrade charge as fiber. Dunn2/3/4 together matched within $50, but the report splits them differently (Dunn2 +$505, Dunn3 +$490, Dunn4 −$1,045 in Sonar against the report): FFH accounting splits phases by the month-end closings report, not by billing. Crossroads matched exactly; Clearlake's line matched cash collected, not billed. Five Marketing projects matched September cash to the dollar.

**GL codes on charges**: 4010 HOA/bulk fiber, 4015 retail fiber, 4025 IP and speed upgrades, 4030 router and mesh rental, 4100 one-time fees. Service names give finer detail (Plume 5 vs Plume 6 rental, 2G upgrade, public IP).

**How FFH gets paid** (2026-05-01 to 2026-11-02): homes pay almost entirely by card or bank autopay. Paper checks (56 typed `CHECK`, about $402k, plus 2 AvidPay checks typed `OTHER`) come almost all from about 15 HOA and community masters, roughly one check per master per month; only two individual homes paid by check. HOA ACH remittances are typed `WIRE`. Query and type pitfalls: "Payments by type across all accounts" in `queries-accounts.md`.

**Cash collected is net of payment reversals.** A reversed, refunded or voided payment keeps `successful: true` on the payment itself. The undo is a separate `reversed_payments` row, dated when the reversal happened. On IW, every void and all but one refund in 2026 also has a reversal row, so subtract reversals only; adding refunds and voids as well would count most of them twice. `ffh_report.py` subtracts reversals in the month they happened, by their `created_at`, and shows them in `payments_reversed`. Filter reversals by payment type on the client, not in the query: "Payments by type across all accounts" in `queries-accounts.md`.

## Counts

- **Homes billed** (accounts with a broadband `DATA` charge that month) is exact for any past month and is the count the revenue is based on.
- **Active at month-end isn't stored.** Accounts carry only their current status. A past month-end count would have to be rebuilt from the account `logs` (status changes), which hasn't been worked out. FFH's report has used end-of-month closing counts against first-of-month billing, so the two don't line up; homes billed avoids that.

## Month-end A/R

`transactions(account_id:)` returns an account's ledger **newest first**, each row with `running_balance`. An account's balance on any past date is the `running_balance` of its newest transaction before midnight that night, so A/R can be rebuilt for any month-end, not only today. A later payment reversal changes that history: Sonar reduces the original payment's row and recomputes the balances after it, so a month-end rebuilt today can differ from the same month-end rebuilt before the reversal (Account Ledger in `queries-accounts.md`). Transaction timestamps are UTC (`+00:00`), so compare instants against midnight US Eastern rather than the first 10 characters of the timestamp, or evening transactions on the last day land in the next month. Alias about 20 accounts per request and page backwards until every cutoff is passed. A full pass over FFH's accounts for nine month-ends took about 6 minutes on 2026-10-28. Masters have about 250 transactions a month, so they need several pages each.

`ffh_report.py` reads archived accounts too. Before 2026-11-12 it didn't: their charges and payments showed under `(deleted account)` and month-end A/R left them out. It also put midnight an hour off on DST change days, which moved the October/November 2026 boundary (November 1 was one). Re-run older outputs before comparing them with new ones.

## Delinquency (aging)

Invoices carry `due_date`, `remaining_due`, `delinquent`, `delinquency_date` and `void`. Search open ones with `integer_fields: [{attribute: "remaining_due", search_value: 0, operator: GT}]` and age them by days past `due_date`. `ffh_report.py --aging` does this for today: one row per category, Project ID and payer (`hoa_master` or `home`), with buckets not yet due, 1-30, 31-60, 61-90, 91-180 and over 180 days, plus past-due and open totals. `--past-due-accounts` adds one row per past-due account (Sonar account ID, project, oldest due date, amounts; no names). It took about 40 seconds on 2026-10-28 (about 2,600 open invoices, $258k open, 301 accounts past due).

- **Aging can't be rebuilt for past dates.** `remaining_due` is what's owed now, and payments aren't stored against invoices by date. To see a trend, save a snapshot on a schedule.
- **HOA masters dominate the 1-30 bucket** because the bulk bill lands every month; for the monthly bulk payers, look at the 31+ buckets.
- Sonar's `delinquent` flag follows the tenant's delinquency settings, not a fixed number of days: 2,115 of the 2,588 open invoices were flagged on 2026-10-28. Age by `due_date` rather than trusting the flag.

Sonar also lists built-in reports under `available_reports` (Aged Receivables, Accounts Recon by Project ID, Project ID Summary, Invoiced Revenue, Invoiced Transactions by GL Code, Account Churn - Status Changes, and others). They run in Sonar's UI and can't be run through the API.

## Monthly Sage AR upload

FFH accounting imports the month's bulk HOA/B2R master invoices into Sage Intacct as an AR Invoice CSV (21 columns, FFH's template). `scripts/ffh_sage_upload.py <YYYY-MM>` builds it from Sonar, read-only:

- It finds every non-void invoice dated in the month on a type-5 master. October 2026 had 38, $303,377.33; Crossroads also carried a void $0 invoice, which is skipped.
- `CUSTOMER_ID` is the master's **Sage Customer ID** (account custom field 108, `FFV000…`). The script refuses to run if an invoiced master has none, so a new community's master needs it entered first.
- Each master charge is booked to the Sage Market of the home it's linked to (`linked_debit_id` → the home's Project ID), so a master billing several phases becomes one Sage invoice per phase, numbered `<invoice id> <Market>`. Lines with GL 4025 (IP/DNS) become a separate `... Svc IP` invoice with class `BOB Rev Oth IP DNS Svc`; the rest are `BOB Rev Fiber Bulk Res`.
- It also refuses when a charge can't be given a Market: a linked home that can't be found or has no Project ID, or a master with no Project ID for its own unlinked lines. It never guesses a home's charge onto the master's phase. Archived masters and homes are included, so re-running an old month still finds them.
- Rules from FFH accounting (2026-11): Sonar's `FFH Crossroads` is Sage Market `FFH CR LLC`; an IP line with no linked home stays on the master's Market, except Old Georgetown's, which goes to `FFH OldGeoregetown1A`; due date is the invoice date plus 30 days.
- `--compare <csv>` diffs against an upload accounting built by hand: per invoice and Market, amounts, customer ID and dates.

Regression on 2026-11-11 against FFH's actual October 2026 upload: the same 38 invoices, total, customer IDs and dates; 30 of 38 invoices identical line for line. The other 8 differed only in how a master's homes split across phases: the hand-built file split by month-end closings counts, the script by each home's current Project ID, which FFH accounting asked to be the source going forward. Because the split uses each home's Project ID **as it is when the script runs**, re-running an old month after Project ID corrections changes its split; run it at month end.

