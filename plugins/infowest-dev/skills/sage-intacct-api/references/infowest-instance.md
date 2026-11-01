# InfoWest's Sage Intacct access

What we know about BoB's Intacct company and InfoWest's access to it. Each fact carries the
date it was confirmed and how. Sandbox and production have both been exercised live and
every Web Services user with a role is limited to E19 (see "Live findings"); the remaining
checks are at the bottom.
Record results with dates.

## Ownership

- Intacct belongs to **Boston Omaha Broadband (BoB)**, the parent. One multi-entity company
  holds every sister ISP as an entity; the Intacct company is named Boston Omaha Corporation.
  Its admins are **contractors for BOC corporate**, who create users, manage roles and
  permissions, and add Authorized Client Applications entries; InfoWest has no admin access,
  so those changes are requests to them. **Baker Tilly** is the Sage partner and provides
  vendor support, such as raising API issues with Sage. (2026-10-12, from BoB
  correspondence; admin and Baker Tilly roles clarified 2026-10-25)
- Company IDs: production `Boston Omaha`, sandbox `Boston Omaha-sandbox` (both confirmed
  2026-10-14 by the tokens' `cnyId`).

## Entities

| Entity ID | Name | Company |
|---|---|---|
| `E16` | Fiber Fast Homes LLC | FFH |
| `E19` | FIF St George LLC | InfoWest |
| `E23` | Utah Fiber | Utah Fiber: InfoWest and UBB's joint company for BEAD |

Seen in the sandbox entity picker 2026-10-12. E19 = InfoWest: BoB created InfoWest's Web
Services user restricted to E19 (2026-10-12), the API names E19 "FIF St George LLC", and
its warehouses are InfoWest's St. George sites (`SGU-*`, 2026-10-14). UBB and AireBeam
entities weren't visible there. E23 reported 2026-10-15: some staff logins include it. First read
through the API 2026-10-27 on a personal sign-in (named "Utah Fiber"; see Live findings).

## The Web Services user

- `infowest-api-ro` (granted by BoB's Intacct admins; used only by whoever they granted it to), in the sandbox (created 2026-10-12 by BoB) and production (working
  2026-10-14): user type Business, admin privileges off, role **View Only - All** (read-only
  across GL, AP/AR, Cash Management, Order Entry, Purchasing, Company and Platform Services;
  Inventory Control since 2026-11-17, with Markets permissions added the same day, though
  `projects/project` was already readable, see 2026-10-22), entity restriction
  **E19**, "Enable access to top level" **off** in both since 2026-10-14 (it was first
  checked so Baker Tilly could test whether dimensions need it; they don't). Account email
  devops@infowest.com.
- Planned scope: inventory checks first, GL reads next; read-only throughout.
- `iw-inventory-ro`, sandbox and production (created 2026-10-15 by BoB): role limited to
  Purchasing and Inventory Control (list/view/run), E19 only. Meant for the n8n inventory
  sync, with its own Production app so that client ID can't log in as `infowest-api-ro`.
  Authorized in production and verified 2026-10-16 (see Live findings); the n8n sync has
  used it since 2026-10-16.
- `iw-signin-noaccess`, production (created 2026-10-16) and sandbox (by 2026-10-26): no role.
  Exists only to own the sign-in apps' Authorized Client Applications entries; verified in
  production that it can read nothing. The sandbox copy has no roles, admin privileges off
  and an empty permissions report (admin's screenshots, 2026-10-26).

## Setup status (2026-10-26)

| Step | Sandbox | Production |
|---|---|---|
| Sender ID (BoB's license) exists | yes | yes |
| Sender ID authorized in the company | yes (token works) | yes |
| Web Services user + role | done; E19 only, no top level (2026-10-14) | done; E19 only, no top level (2026-10-14) |
| Developer organization + sender ID enrolled | done 2026-10-13 (an InfoWest Sage login) | same org |
| App registered (client ID/secret) | done 2026-10-13, Non-production scope | done 2026-10-14, Production scope |
| Client ID in Authorized Client Applications | done 2026-10-14 | done 2026-10-14 (inferred, see findings) |
| Personal sign-in app (`login`, `AUTH=signin`) | pilot only (sandbox app, plain authorization code, 2026-10-14); `infowest-finance-signin-sandbox` registered 2026-10-25, listed for `iw-signin-noaccess` 2026-10-26; `login` with PKCE verified on it 2026-10-26 | `infowest-finance-signin` registered 2026-10-15, listed for `iw-signin-noaccess` 2026-10-16; `login` with PKCE verified on it 2026-10-16 |

Sign-in app redirect URIs (2026-10-25):
- `infowest-finance-signin` (production): `https://www.infowest.com` (the CLI's default) and
  `https://mcp.infowest.com/oauth/intacct/callback` (the IW-Intacct connector, below).
- `infowest-finance-signin-sandbox`: `https://www.infowest.com` and
  `https://iw-mcp.ddev.site/oauth/intacct/callback` (the connector's local development). No
  production Gateway URI, so the sandbox app stays out of production.

Keep `https://www.infowest.com` on both: removing it breaks every CLI sign-in unless each user
sets `INTACCT_<SLUG>_REDIRECT_URI`.

Personal sign-in, verified 2026-10-15 in production with an ordinary employee login:
- A new app's client ID took several minutes to reach every Intacct server: `invalid_client`
  on some sign-in attempts and "No application is identified" after signing in, then fine.
- The token exchange needs the client secret, even with PKCE (`invalid_client` without it).
- The client must be in the company's Authorized Client Applications. Unlisted, the exchange
  fails with `invalid_client` "not authorized to use this authorization grant type", PKCE or
  not. Through the production `infowest-api-ro` app, whose entry names that Web Services user,
  an employee signed in fine: any entry for the client is enough. Whoever an entry names, the
  app's secret can log in as them with client credentials, so pair a sign-in app with a Web
  Services user that has no access.
- `entity_id` on refresh works: E19, E16 and top level each gave a token for that entity
  (top level saw exactly that login's two entities). An entity the login lacks fails with
  `invalid_grant` "The provided credentials are invalid", and the stored sign-in survives.
- Refresh tokens rotate: the old one is refused afterwards, and trying it doesn't break the
  new one. Access tokens from earlier refreshes keep working until they expire (12 h).
- `logout --revoke` works and left the Web Services login unaffected.
- PKCE verified end to end 2026-10-16 on `infowest-finance-signin` (default `login`, no flag):
  E19, E16 and top level each worked; top-level posted GL lines for a month equalled E19 + E16.
- The sign-in app's Authorized Client Applications entry names `iw-signin-noaccess`, a Web
  Services user with no role (2026-10-16): client credentials with the app's secret get a
  token, and every query with it is refused (403). Keep it that way: paired with
  `infowest-api-ro`, the secret alone would read all of E19 as that user, bypassing sign-in.
- The redirect lands on www.infowest.com, so the one-time code reaches that site's access
  logs and any analytics on the page. With PKCE a leaked code is useless; with `--no-pkce`
  the code plus the shared secret redeems it. PKCE passes end to end, so sign in with PKCE
  only (`login` warns on `--no-pkce`).

## IW-Intacct connector (planned, 2026-10-25)

A claude.ai connector on InfoWest's iw-mcp Gateway (`mcp.infowest.com`), so finance staff and
executives without Claude Code can query Intacct as themselves. BoB approved it on condition
that it is secure. It reuses `infowest-finance-signin` rather than its own app, so:
- The Gateway and CLI sign-ins share one client secret. Rotating it means updating the server
  and every CLI user's env file.
- They share the app's 6 concurrent requests (8 per company). The Gateway caps itself at 3 and
  runs one report at a time, since Tier 1 has a single offline-process slot shared with BoB's
  own jobs.
- The pairing with `iw-signin-noaccess` is what keeps the shared secret from reading data on
  its own. Never pair the app with a Web Services user that has a role.

The plan also sets a monthly budget of 20,000 API transactions (pages, not tool calls) with
alerts at 50% and 80%, because Tier 1's 100,000 a month covers all of BoB and overage is
billed, not blocked. Development uses `infowest-finance-signin-sandbox`; there is no staging
deployment.

Production usage baseline (company-wide "Transactions by company" report, 2026-10-26):
September 2026 was 36,954 transactions (459 failed, 1.2%), before InfoWest's API use began.
October 1-25 was 29,715 (292 failed), about the same daily rate with the CLI and n8n sync
running, so InfoWest's share isn't visible in the company total. Baseline plus the 20,000
budget is about 57% of the 100,000 limit. Nothing yet alerts on the company-wide total.

## Live findings

- 2026-10-13: Cloudflare in front of `api.intacct.com` rejects urllib's default
  `Python-urllib/3.x` User-Agent with 403 error 1010 ("browser_signature_banned") before the
  request reaches Intacct. Any client must send its own User-Agent; the CLI sends
  `infowest-sage-intacct-api/1.0`.
- 2026-10-13: before the client ID was authorized, token requests returned 400
  `unauthorized_client` ("not authorized to use this authorization grant type").
- 2026-10-14: sandbox company ID confirmed as `Boston Omaha-sandbox` (token `cnyId`); the
  login lands in entity E19 (`entityId`), which the API names "FIF St George LLC". The user
  can't log in to E16 (`invalid_grant`). `aiEnabled` is false, so Sage's MCP server isn't
  available on this license.
- 2026-10-14: `/oauth2/introspect` answers 400 "Invalid token endpoint"; `whoami` decodes the
  JWT instead. The model service ignores its `type`/`filter` parameters; `objects` filters
  locally.
- 2026-10-14, entity scoping: from E19, `entities` and `company-config/location` show only
  E19; GL journal entries and lines are all E19; `items` shows only E19's items (1,981);
  `warehouses` shows E19's (3 active, 11 including inactive: SGU-MCI, SGU-IND, ZSGU-SITE are
  the active ones). But `item-warehouse-inventory` and `item-warehouse-available-inventory`
  return rows for every sister company's warehouses (UBB, Arizona, Jacksonville, Dallas,
  trucks, contractors; 169 items stocked only outside E19). `stock`/`available` therefore
  scope to E19's warehouses by default. Not caused by top-level access (see below).
- 2026-10-14: the chart of accounts has 847 accounts (758 active), 5-digit numbers, all
  defined at the top level (`entity.id` empty) and visible from E19.
- 2026-10-14: **`gl-activity` verified.** For 2026-05 it returned 74 accounts, debits =
  credits to the cent, and matched the `general-ledger/trial-balance` report's debit and
  credit columns on every account (0 mismatches). The trial balance report took ~2 min 45 s
  to queue, run and download as CSV.
- 2026-10-14: the sandbox's GL data runs from 2022-06 to 2026-05 (13 lines in June, none
  after), so the sandbox is a production copy from about June 2026. One entry is dated
  2237-04-20 (a typo in the source data).
- 2026-10-14, production: token requests for `infowest-api-ro@Boston Omaha` (with and
  without `|E19`) return 400 `invalid_grant` "The resource owner or authorization server
  denied the request". Probing the error codes: a wrong secret gives `invalid_client`, an
  unknown company "The provided credentials are invalid", an unknown user
  `unauthorized_client`. So the secret, company ID and client authorization are right and
  the user record itself is refused (pending approval, inactive, no role, or locked). Asked
  BoB to check it.
- 2026-10-14, production after BoB's fix: `infowest-api-ro@Boston Omaha|E19` logs in and
  `entities` shows only E19, **but the same user can also log in to `|E16` (Fiber Fast Homes)
  and read its journal entries and 8 warehouses, and at the top level, where it sees E16 and
  E19.** The sandbox user refuses E16 (`invalid_grant`). Asked Baker Tilly to set production to
  E19 only with top-level access off; re-test both refusals before using production for anything
  shared. Until then the production credentials stay on one machine. **Resolved** the same day:
  both refusals re-tested (the "after an Intacct admin set both users" finding below).
- 2026-10-14: summing posted journal lines up to 2026-09-30 reproduced the trial balance's
  closing balance for 56 of 58 balance-sheet accounts; 32000 Retained Earnings (computed by
  Intacct's close, no lines) and 20000 (off by $3,382.50) didn't. So `balance` and
  `trial-balance` run the trial balance report; a production `balance` run took ~50 s.
  Default instance switched to production.
- 2026-10-14, **production `gl-activity` verified** for 2026-09 (E19): 103 accounts, debits =
  credits; the `general-ledger/trial-balance` report (queued, ~2 min 40 s) matched 102 of them
  to the cent, and nothing posted during the run. The one difference: an account whose only
  September lines were a $200 AP debit and a matching $200 AP credit on the same day (zero
  opening and closing balance) is left out of the trial balance even with
  `showZeroBalanceAccounts: onlyWithActivity`, while `gl-activity` lists it with net 0. So
  the report hides net-zero accounts; `gl-activity` is the complete activity view.
- 2026-10-14, after an Intacct admin set both users to E19 only with top-level access off: an `|E16`
  login is refused (`invalid_grant` "The provided credentials are invalid") in production and
  the sandbox. A login with no entity still gets a token, but Intacct places it in E19
  (`entityId: E19`) and it sees only E19, so `--top-level whoami` showing E19 is the correct
  result now. From E19 without top-level access, production sees 2,595 items, 11 warehouses,
  855 accounts, 76 departments, 1 location, 70 classes (sandbox 2,428 / 11 / 847 / 74 / 1 /
  70): dimensions do not need top-level access.
- 2026-10-14, production checks as `infowest-api-ro|E19` (~10 calls):
  - Warehouses: the same 11 as the sandbox (3 active: SGU-IND, SGU-MCI, ZSGU-SITE), all
    `entity.id` E19.
  - **Inventory leak confirmed in production:** `item-warehouse-inventory` returned 4,688 rows
    across 85 warehouses, 1,308 of them in 82 warehouses that aren't E19's (UBB, the Arizona
    AZCWH/AZCYD bins, storage units, trucks, contractors); `item-warehouse-available-inventory`
    3,894 rows, 1,330 outside E19. Restricting the user's entities won't fix this; the
    warehouse scoping in `stock`/`available` (and any sync) is what keeps other companies out.
  - Data is current: latest posted GL entry date 2026-10-13 (checked 2026-10-14), 368 posted
    lines in the last 7 days, 166,921 posted lines in all.
  - Limits from response headers: `X-IA-Throttle-Limit: 6` (6 concurrent requests per app,
    matching performance Tier 1's 6/8), `X-IA-CPU-Limit: 360000000` per month, resetting at
    the start of the month; a small query cost 47 CPU units.
  - `allowed-operations/list` says the role can only `canList`/`canView` a GL account and
    `canView` an item: no create, edit or delete.
- 2026-10-14, per-person OAuth pilot (sandbox app, one accounting user's own Intacct login,
  authorization code grant with `offline_access`): code exchanged for a 12 h token that names
  the person, not a Web Services user; the refresh grant works and **rotates the refresh
  token** (store the new one every time); reads ran with that person's permissions (top-level
  login seeing E16 and E19, full chart of accounts, a balanced month of GL lines across both
  entities; 0 warehouses at top level, since warehouses belong to entities, so entity-specific
  reads need `X-IA-API-Param-Entity` or an entity token). The CLI's read-only guard refused a
  PATCH with the person's token. This is the basis for a per-person "Intacct Finance" connector.
- 2026-10-14: the developer console rejects `https://localhost/...` redirect URIs ("Invalid URL
  format"); register a real domain. The sandbox app's registered redirect is
  `https://www.infowest.com`, which 301s to `https://infowest.com/` keeping the query string.
- 2026-10-14: filter value types: integer `onHand` rejects `"0"`; string-typed
  `quantityOnHand` rejects `0` and compares numerically. Aggregates on
  `item-warehouse-available-inventory` fail with a bare 422.
- 2026-10-16, `iw-inventory-ro` in production (own app): logs in to E19, `|E16` refused.
  Reads warehouses (11), items (2,595), item-warehouse inventory, bins/serials, purchasing
  documents (7,690) and vendors (1,736). Refused (403): GL accounts and lines, AP bills, AR
  invoices, employees, and `company-config/entity`. The per-warehouse leak applies to it too:
  1,315 item-warehouse rows outside E19's warehouses without the warehouse filter, so it is
  not a side effect of `infowest-api-ro`'s broad role. The n8n sync on it matched the earlier
  runs exactly (1,273 stock / 2,564 serial rows).
- 2026-10-15, UI check: a UI user with E19 only and no top-level access sees the same 11
  warehouses in the UI (3 active, 8 inactive) in the Warehouses list and the Physical
  inventory report's warehouse picker, and nothing from other entities. So the UI honors the
  entity restriction and the per-warehouse leak is API-only. The 8 inactive warehouses hold
  no stock (n8n snapshot 2026-10-15: stock only at SGU-MCI, SGU-IND, ZSGU-SITE).

- 2026-10-16, reporting additions checked in production (E19 as `infowest-api-ro`, E16
  through a person's sign-in):
  - Aggregate queries on `journal-entry-line` group by `entryDate`, `dimensions.vendor.id/name`,
    `dimensions.department.id`, `dimensions.location.id` and `journalEntry.glJournal.id` together,
    and accept `max:audit.createdDateTime`. `gl-activity --by month,vendor` reproduced the line
    totals pulled earlier the same day, and September revenue matched the plain `gl-activity`.
  - Credit card batches: `cash-management/credit-card-txn-line` is readable, its
    `creditCardTxn.txnDate` equals the `CDJ` line's `entryDate`, and the card lines for an
    account, date and department summed exactly to the batch line in every case tried (E19
    53071, three months; E16 53020, one). The txn's `payee` is the merchant; its
    `description` includes the cardholder's name, so the CLI never fetches it.
  - No books-closed or period-close field exists on any `general-ledger/*` or
    `company-config/*` object; `general-ledger/reporting-period` is report date ranges only, and
    `general-ledger/book` is refused (403) for `infowest-api-ro`. Lines were still being
    entered into July and August 2026 on 2026-10-16.
- 2026-10-16, purchase orders (E19 as `infowest-api-ro`): 2,424 `Purchase Order` documents
  (2,321 converted, 81 pending, 2 inProgress, 20 closed). `open-pos` found 83 open with
  remaining line value equal to header totals; every one matched a ClickUp requisition by
  `SagePO#`. Through a sign-in, E16 had 4 open `FFH Inventory Purchase Order` documents.
- 2026-10-22, inventory transactions and dimensions in production. The two Web Services users
  split the objects between them:
  - `iw-inventory-ro` reads `inventory-control/document`, `document-line` and
    `document-line-detail` (6,647 documents, all E19). It is refused (403)
    `projects/project` and `accounts-receivable/customer`. A request to add project read is
    with BoB. On 2026-10-26 the admin found no Projects application in the sandbox's menus
    (production has projects; the sandbox may not subscribe). BoB's UI calls Projects
    "Markets" (see 2026-10-27), and the admin then added Markets List/View to "View Only -
    Inventory", one of the user's two roles with "View Only - Purchasing". At 15:47 that day
    projects and customers were still refused (403), and the user's permissions report listed
    only Purchasing and Inventory Control. By 14:40 on 2026-10-27 it had taken effect:
    `iw-inventory-ro` reads `projects/project` (960, 957 with `parent.id`) and, from the
    same "Read only" preset, `accounts-receivable/customer` (61); GL accounts are still
    refused.
  - `infowest-api-ro` (View Only - All) is refused all three inventory document objects (403),
    but reads `projects/project` (958) and `accounts-receivable/customer`. (Superseded
    2026-11-17: see that entry.)
  - Unlike the stock objects, inventory documents don't leak: every type returned was E19's
    (no `AB_UBB` types) and every line's warehouse was SGU-MCI, SGU-IND or ZSGU-SITE.
  - Projects carry `customer.id`, `department.id` and `parent.id`, but the projects Infra Ops
    costs to have no customer and, apart from `BOB Infra` ones, no department: those
    dimensions are set on each transaction line, not inherited.
- 2026-10-26, sandbox personal sign-in on `infowest-finance-signin-sandbox` (instance slug
  `me_sandbox`, redirect `https://www.infowest.com`), with an accounting user's own sandbox
  login: E19 reads (3 warehouses), E16 reads (8 E16 warehouses), top level gets a token, and
  E23 is refused (`invalid_grant`): that login has no E23 in the sandbox, a copy from about
  June. `entities` from E19 still lists only E19.
- 2026-10-27, personal sign-in with a login that has no read role, in production (`me`) and the
  sandbox (`me_sandbox`), each with that person's own new login: `login` and `whoami` work,
  `--top-level` gets a token that lands back in E19, E16 and E23 are refused (`invalid_grant`),
  and every query is refused (403): `company-config/entity` (so `entities` fails),
  `general-ledger/account` and `inventory-control/warehouse`, from E19 and at top level. A
  successful sign-in says nothing about what the login can read: run a query before relying
  on it. The 403 text blames "the Web Services user's role", but on a sign-in instance it is
  the person's own Intacct role that BoB's admins must grant.
- 2026-10-27, markets (projects) in production, through `infowest-api-ro` and a person's
  sign-in:
  - BoB renamed the Projects application "Markets" in the UI (permissions, menus). The API
    still says `projects/project`, and journal lines carry it as `dimensions.project.id`,
    `.key` and `.name` (`name` is read-only but selectable). `startsWith` on
    `dimensions.project.id` filters server-side; `ne ""` on it fails with a bare 422.
  - Projects belong to entities: E19 has 960 (957 with `parent.id`; roots `IW`, `INTERCO`,
    `ZZZ`), E16 has 319, with no ID in both. A top-level query returns 0, so read the tree per
    entity. Each list fits one 4,000-row page.
  - BEAD's root is `BEAD.UTFIB` (under `IW`); there is no project `BEAD`, though `BEAD` works
    as a text prefix. Its regions are `BEAD.WASHIRN` (24 markets), `BEAD.SEVIER` (14) and
    `BEAD.ADMIN` (none). Markets don't share their region's prefix (`BEAD.C6-032` is under
    `BEAD.SEVIER`), so only `parent.id` rolls a region up. Each of the 38 markets has
    `.ADMIN`, `.DROP`, `.MIDMILE` and `.PASSING` phases, which do share its prefix.
  - E16 uses markets heavily: 55,494 lines since 2024-01-01 on `FFH`/`FFHP` projects (2,659
    since 2026-09-01), plus 5,237 on a `No Project FFH` placeholder. Its IDs have spaces, not
    dots: 21 roots such as `FFHP Gateway` (a builder) with communities like `FFH Gateway`
    below, so prefix matching doesn't roll them up.
- 2026-10-27, E23 in production on a personal sign-in whose login includes it: `--entity E23`
  gets a token (`user@Boston Omaha|E23`), `company-config/entity` names it "Utah Fiber", and it
  reads 855 GL accounts and 15 journal lines dated 2026 so far, with no warehouses. `entities`
  from E19 still lists only E19, so ask for E23 by ID. None of those lines carries a market:
  BEAD market costs post in E19 (2026 to date: 392 lines on 42 `BEAD*` markets, the same at
  top level), not in Utah Fiber's own entity.
- 2026-10-28, AP bill Supporting Documents in production (E19, `infowest-api-ro`). A bill
  returns `attachment.key` and `attachment.id` when you select them, but a filter on
  `attachment.key` fails with 422 "Field requested is not valid: apbill.SUPDOCKEY". A filter
  on `attachment.id` works. `company-config/file` can't select `attachment.id` ("cannot be
  queried: SUPDOCID"), so to get from a file to its bill, read the file's `attachment.key`,
  look up `company-config/attachment` by `key` to get its `id`, then filter bills on
  `attachment.id`. From bills to files, filter `company-config/file` on `attachment.key`
  (`in` works). This is what broke the IW-Intacct connector's `read_bill_file` on its first
  live test (iw-mcp MR !34).
- 2026-11-17, "View Only - All" extended to Inventory Control. Until then the role had no
  Inventory Control permissions at all: a personal user's permissions report listed only AP,
  AR, Cash Management, Company, GL, Order Entry, Platform Services and Purchasing (items,
  warehouses and item GL groups come through Purchasing, which is why `items` and `stock`
  worked). That day a personal sign-in with that role got 403 on `inventory-control/document`,
  `document-line`, `document-history` and `txn-definition` in E19 (and `document` in E16),
  and so did `infowest-api-ro` in the sandbox. BoB's Intacct admin then added read-only
  Inventory and Markets permissions to "View Only - All" in production and the sandbox. After
  that the personal sign-in read all of them in E19, and `infowest-api-ro` read `document` and
  `document-line` in the sandbox and all four in production. The Company
  section still has no audit trail permission, so `company-config/audit-history` stays
  unconfirmed for that role in production (the sandbox user reads it). Context: iw-mcp #153.

## First-run checks (do these, then record results with dates)

```bash
intacct.py whoami                     # token works; note cny_id and expiry
intacct.py entities                   # which entities this login sees (E19 only)
intacct.py warehouses                 # InfoWest's warehouse IDs (record them below)
intacct.py items --limit 20           # Inventory Control is subscribed and populated
intacct.py stock --nonzero --summary  # per-item on-hand at E19
intacct.py accounts --limit 20        # chart of accounts visible from inside E19
intacct.py --top-level whoami         # should land in E19 (top-level access is off)
```

Answered 2026-10-14 (see "Live findings"): E19 sees items, warehouses, accounts and
locations without top-level access being exercised; item-level quantities are E19-only;
`gl-activity` matches the trial balance; posted lines all have state `posted`.

- While the sandbox user had "Enable access to top level", a `--top-level` login still saw
  only E19 among entities and no top-level journal entries (May 2026: 0 at top level vs 115
  in E19), so top-level access added nothing we use. It is now off for both users and
  dimensions don't need it (2026-10-14); a no-entity login lands in E19.

Still open:

1. Why do the per-warehouse inventory objects return other entities' rows (sandbox and
   production) when the entity restriction otherwise holds, and the UI honors it
   (2026-10-15)? With Baker Tilly to raise with Sage as an API issue; until then scope by
   warehouse.

## Warehouses

E19, active (2026-10-14): `SGU-MCI` (Millcreek Ind. warehouse), `SGU-IND` (Industrial
warehouse), `ZSGU-SITE` (site warehouse). Run `warehouses --status all` for the inactive ones.
