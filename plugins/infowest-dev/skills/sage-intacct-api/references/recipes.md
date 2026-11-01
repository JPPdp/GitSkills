# Reading the ledger: definitions and posting quirks

Which accounts, vendors and Sonar codes make up the figures people ask for, and the posting
habits that move money between months and accounts. Found while answering real questions
(2026-10-16); each line says what was seen. Dollar figures are deliberately left out: pull
them fresh. Update this file when a definition changes, with the date.

## Journals on a line

`journalEntry.glJournal.id` (shown by `gl-lines`, groupable with `gl-activity --by journal`):

| Journal | What it is | What to expect |
|---|---|---|
| `APJ` | AP bills | One line per bill line, with the vendor. Dated the bill date (often the 1st, so a bill dated the 1st is usually for that month's service). `documentId` is empty: the line doesn't carry the invoice number. |
| `APADJ` | AP adjustments | Credits and reversals of bills, with the vendor. |
| `CDJ` | Credit card transactions | One vendorless summary line per statement date (about the 28th), account and department. `gl-lines --resolve-card` names the merchants. |
| `CRJ` | Cash receipts | Refunds and reimbursements credited straight to an expense account. |
| `GJ` | Manual journal entries | Reclasses, accruals, inter-company charges, prepaid amortization. `--detail` shows the entry description, which says which. |
| `ARJ` | Seen so far on Underline's monthly settlement (E19) | One entry a month, about two months late. See "InfoWest (E19) Underline" below. |
| `EOPADJ` | End-of-period adjustments | Month-end revenue entries from Sonar ("2026 September Sonar Revenue"). |

## Posting habits that move money

- **Catch-ups and double months.** A missed bill lands with the next one; a card statement can
  carry two months of one merchant. Read a single month against its neighbours, or by quarter.
- **Reclasses come later and say where from.** A month-end `GJ` in a later month moves an
  earlier bill between accounts or departments, quoting the original bill in the line
  description ("Bill - <vendor>: <date> Invoice <n> ..."). It is dated in the later month, so
  the earlier month's figure in that account never changes.
- **Old months keep moving.** Lines are still entered into months that look finished, weeks
  later (`periods` shows how many). Quote figures "as of" the run date.
- **Refunds hit the expense account.** A vendor refund often posts as a `CRJ` credit to the
  same expense account, so a month can drop with no change in service.

## Sonar and Intacct

- Sonar's GL code strings begin with the Intacct account number, then a class:
  `43005 (Class:VoIP Comm)`, `43007 (Class:NR Install) (VoIP)`, `25500 (FUSF)`. Read
  `general_ledger_codes { entities { id code description } }` in Sonar for the full map.
- Sonar billing reaches Intacct as month-end `EOPADJ` entries in 43000/43005/43007. Since June
  2026 the VoIP part is tagged department `BOB VoIP`. Intacct's recurring VoIP figure has run
  slightly above Sonar's VoIP charges net of VoIP discounts, by about the size of those
  discounts (June to September 2026), so the discounts look booked elsewhere.
- Codes on 25500 (VoIP taxes, USF, E911, municipal telecom tax) are pass-through liabilities,
  not revenue.

## InfoWest (E19) VoIP

- **Revenue (Sonar):** charges on Sonar GL codes 16 (VoIP Comm), 17 (VoIP Res), 51 (other
  VoIP), 25 (VoIP equipment) and 30 (VoIP install), minus code 60 (VoIP discounts), excluding
  reversed charges. Date by `created_at` in Mountain time.
- **Direct cost (Intacct):** 53071 VoIP service, which is Inteliquent (AP bill) plus a
  monthly Amex batch of NetSapiens (platform), TransNexus ClearIP and occasionally Phaxio. Add
  TeleDynamics handset purchases in 53030; those were tagged `BOB IT Svcs` before April 2026
  and `BOB VoIP` after, so some earlier ones may be IT projects.
- **Not in cost:** Intrado (911) posts against 25954 Regulatory related payables. Labor
  isn't allocated: the `BOB VoIP` department only exists from June 2026 and carried wages in
  one month only.

## InfoWest (E19) Underline

Checked 2026-12-15.

- **Underline (wholesale fiber partner)** collects payments from InfoWest's Sonar customers on
  its network and settles monthly in one `ARJ` entry, "Underline Payment Reporting <year>
  <month>", posted about two months later (August 2026 posted 2026-10-19). It credits 11000
  Accounts Receivable with the Sonar payments Underline took, debits 10045 SBSU ACH FIF with
  the net wire, and debits 53021 Network operations with what Underline kept: its invoice, its
  revenue share and Stripe check top-ups and fees.
- So Underline revenue is ordinary Sonar billing, and Underline's cost is those 53021 lines
  (`gl-lines --account 53021 --start 2025-09-01 --detail`, then keep the lines that say
  Underline). Always give `--start`: without it the command reads only the current month, and
  settlements post about two months late.
- Before September 2025 the wires sat inside the weekly ACH summary entries, so older months
  can't be split out in Intacct: use the bank statement.

## Purchase orders

Checked 2026-10-16 in E19 (and E16 through a sign-in). `open-pos` does all of this.

- **Document types** are separate objects: `purchasing/document::Purchase Order` (InfoWest),
  `::FFH Inventory Purchase Order` (FFH), `::AB_UBB Purchase Order`; lines are
  `purchasing/document-line::<type>`. The vendor is `vendor.id` / `vendor.name` on the header.
- **States:** `pending` and `inProgress` are open, `converted` is fully received, `closed` is
  closed. There were no drafts.
- **Partial receipts** convert the received part to a Receiver and leave the rest on a new
  document with a suffix: `IW26-00089` becomes `IW26-00089-B1`, then `-B2`. Other systems
  (ClickUp's `SagePO#`) use the base number.
- **Dates:** only `dueDate` is filled in; `promisedDate`, `requestedShippingDate`,
  `doNotShipAfterDate` (header) and `deliveryDueDate` (line) were empty on every open PO, and
  the line's `shipByDate` can't be queried at all (422 "cannot be queried: SHIPBY"). `dueDate`
  is set at ordering and not updated. `terms` is empty: payment timing isn't in Intacct.
- **Values:** on lines, `price` and `unitPrice` are the unit price, not the extended amount.
  Open value is `quantityRemaining * unitPrice`; received is `quantityConverted * unitPrice`.
  Their sum matched the header `total` on every open PO.
- **Joining lines to headers:** `documentHeader.key`. Filtering lines on
  `documentHeader.state` also returned a few lines of old Receivers; keep only lines whose
  header key is in the header set.
- **The live picture is in ClickUp** (IW-Warehouse > Requisition): current expected ship
  dates, received-at-warehouse status before Intacct's receipt, cancelled or replaced POs
  still open in Intacct, and payment due dates. See the `iw-clickup` skill's
  `references/warehouse-space.md`. When the two disagree, raise it with purchasing rather
  than picking one: a PO received in ClickUp but open in Intacct means an invoice is coming,
  and one rejected in ClickUp but open in Intacct should be closed.

## Inventory transactions

Checked 2026-10-22 in E19. Any login whose role includes Inventory Control reads them:
`iw-inventory-ro` (`--instance invprod`), and since 2026-11-17 `infowest-api-ro` and personal
sign-ins with "View Only - All", which BoB extended to Inventory Control that day. A 403 means
the login's role lacks it; ask BoB's Intacct admins.

- **Objects:** headers are `inventory-control/document` (filter on `documentType`; per-type
  objects `document::<type>` also exist), lines `inventory-control/document-line`, and each
  line's bin, lot and serial split `inventory-control/document-line-detail`. Types seen:
  warehouse transfers (`SYS-Warehouse Transfer Out/In`), `Capitalize Inventory-FIF STG`,
  `Expense Inventory - STG`, landed-cost and cycle-count adjustments.
- **Joining:** lines to headers on `documentHeader.key` (the header's `key`).
  `documentHeader.id` is the type plus document number
  (`Capitalize Inventory-FIF STG-ADJDEC2894`), so filtering it on a header key returns
  nothing. Details join on `inventoryDocumentLine.key` = the line's `key` and carry `bin.id`,
  `lotNumber` and `quantity`. Asking a detail for `inventoryDocumentLine.documentType` fails
  with 422 ("Field requested is not valid: invdocumententrytrackdetail.DOCPARID"), so filter
  details by line key instead.
- **Line fields:** item is `dimensions.item.id`, warehouse `dimensions.warehouse.id`, unit
  `unitOfMeasure.id`, plus `dimensions.project.id`, `dimensions.department.id` and
  `dimensions.customer.id`. Field names differ from the stock objects: run `model` first.
- **States:** `closed` is posted. `SYS-Warehouse Transfer Out` ends `converted` and its
  `Transfer In` `closed`; `Inventory transfer in/out` sat `pending`. Imports land as `draft`
  until someone posts them (a few drafts of each costing type at any time).
- **The Infra Ops import:** Accounting costs field-crew material out of the ZSGU-SITE
  warehouse daily as `Capitalize Inventory-FIF STG` documents with `referenceNumber`
  `Infra Ops <date>`; the source is busybusy progress entries (busybusy-api skill). Reel
  items use the reel number as the bin. On these lines **the customer is the crew** that used
  the material: `IW0001` Fiber Construction, `IW0002` Fiber Splicing, `IW0004` Tower
  Operations, `IW0013` Drop Crew (names from `accounts-receivable/customer`). Department is
  mostly `BOB Fiber Const`, `BOB Fiber Install` on drop jobs.

## BEAD items

Checked 2026-10-28 in E19, with purchasing confirming the rules.

- **The `B-` item ID prefix marks BEAD material**: every item bought for BEAD gets one, and
  BEAD stock sits in a locked BEAD-only area. Match on `B-`, not `B-IT`: there are `B-IT`
  items and `B-KIT` kits (77 in all, 67 active).
- **`B-` means BEAD stock, not BEAD compliant.** A few non-compliant items were given `B-`
  numbers anyway so BEAD orders stay stocked and stored together; purchasing records those
  in its De Minimis Purchase Log, outside Intacct. Item names that say "(BEAD compliant)" are
  old text, not a flag.
- **`B-KIT` items are a PET shorthand, not stock.** A kit (`stockableKit`, named "For
  Reference Only") stands for a few `B-IT` parts, listed in its extended description; a PET
  can call for kits and the requisition breaks them into the parts. Kits carry no stock or
  POs, so count `B-IT` for on-hand and on-order.
- **Active items with nothing on hand or on order are set up ahead of need**: purchases so
  far cover the first 7 BEAD projects, and the rest may need them later. Inactive `B-IT`
  items had no stock or open POs.
- **Which BEAD project used what isn't in Intacct yet.** No inventory transaction line
  carried a BEAD market, and `B-` items' only lines were landed-cost adjustments (project
  `ZZZ.NO.PROJECT.FIFSG` or none). How BEAD issues will be charged to markets is still being
  decided; until then, read BEAD material by item prefix. `--market BEAD` still covers GL
  costs charged to BEAD markets, which don't yet include issued stock.

## Markets (projects)

"Market" is BoB's name for an Intacct project (checked 2026-10-27). Through the API it's
`projects/project`, and on journal lines it's `dimensions.project.id` and `.name`. `gl-lines`
shows both on every line; `--market` on `gl-lines` and `gl-activity` filters to a market and
everything below it, and `gl-activity --by market` groups by it:

```bash
intacct.py gl-activity --market BEAD.SEVIER --by month --no-by-account --start 2026-01-01
intacct.py gl-activity --market BEAD --by market --no-by-account --start 2026-01-01   # one row per market
intacct.py --instance me --entity E16 gl-activity --market "FFHP Gateway" --by market --start 2026-01-01
intacct.py gl-lines --market BEAD.B8-014 --account 15155 --start 2026-01-01
```

- **`--market` walks the project tree** (one extra query: `projects/project` with
  `parent.id`, case ignored), so a region rolls up markets whose IDs don't share its prefix:
  `BEAD.SEVIER` takes in `BEAD.C6-032` and its phases (71 projects). A long list goes out as
  `in` chunks of 500, OR'd; all 959 under `IW` worked (2026-10-27).
- **A market that isn't a project falls back to the ID prefix.** There is no project `BEAD`
  (the root is `BEAD.UTFIB`), so `--market BEAD` matches `BEAD` and IDs starting `BEAD.`. The
  CLI says on stderr which way it matched.
- **The tree is read per entity.** E19 and E16 each have their own projects, and a top-level
  read returns none, so `--top-level --market` reads E19's, E16's and E23's trees and skips any
  the login is refused (InfoWest's Web Services users only get E19's).
- **E19 regions and towers** (checked 2026-12-15): site-code roots such as `OVTN` (Overton)
  hold `OVTN.TOWERS` and `OVTN.TOWERS.MANT` (region towers and their maintenance) and the tower
  markets below them, which carry `TWR.<n>` IDs named `IW MNV.TWR - <site>` (e.g. `TWR.520`
  Overton Tank). So `--market OVTN` takes in the whole Overton region, towers included.
  A region code covers only what sits below it in the tree, not every ID that starts with it.
  As of 2026-12-15, `SGU`, `CDC`, `HUR`, `RCH` and `TOQ` each have markets outside their own
  subtree, mostly region admin, bluestakes, fleet and IT under company-wide roots (`RCH.ADMIN`
  under `ADMIN`, `SGU.IT` under `IT`); `OVTN` has none. So `--market RCH` is Richfield without
  that overhead. For a region's full cost, add those markets too and say which. To find them,
  list the region's IDs and pick those whose `parent.id` chain doesn't lead back to the region
  code:

  ```bash
  intacct.py query projects/project --fields id,name,parent.id --where id startsWith RCH.
  ```

  Then pass them all to one `gl-activity`, one `--market` each (`--market RCH --market
  RCH.ADMIN --market RCH.BLSTKS`). Repeated markets are added together in one query and each
  line counts once, so a market that sits under another one given (`SGU.IT.BIZ.3612` under
  `SGU.IT`), or a business market under another region (`HUR.BIZ.4469` under `SGU.JSP`), is
  never counted twice; for markets found in the tree, stderr says how many were already
  counted. A comma list is read as a single ID, so repeat the flag instead. A blank `--market`
  is an error.
- **FFH (E16):** IDs are space-separated, not dotted (`FFHP <builder>` with communities like
  `FFH Gateway` below it), so only the tree rolls them up. `No Project FFH` is a root with
  nothing below it, a placeholder meaning no market.

## Fiber Fast Homes (E16)

Reach it through a person's sign-in (`--instance me --entity E16`); InfoWest's Web Services
user can't.

- **53001 Cellsite, circuits:** carrier circuits by site (AT&T, Comcast, Lumen, Verizon,
  Uniti, Summit, Focus and others). Joint-venture circuit costs ("Q1 JV FFH CR/CL LLC
  Circuit", Crossroads and Clearlake) arrive as `GJ` entries and are partly reversed or
  reclassed in later months; check whether later quarters were booked before comparing.
- **53020 Data center infrastructure:** colocation and data center transport (Equinix,
  Digital Realty, CoreSite, Capcon, SBA Edge, Hurricane Electric, GTT) plus a monthly Calix
  prepaid amortization `GJ` for the Florida data center.
- **Data center cost is split across both accounts.** Until November 2025 Lumen data center
  transport and AT&T Harveston data center charges came in as monthly inter-company `GJ`
  entries ("Interco Expenses"), some in 53001 and some in 53020; from December 2025 Lumen bills
  FFH directly in 53020, and a September 2026 reclass moved one Lumen invoice from 53020 to
  53001. For total data center spend, add two figures over the same dates:
  - **53020:** all of it, with no text or market filter. Lines there that don't say "data
    center" are still data center cost.
  - **53001:** only the lines on data center markets. Group by market and keep those rows:

    ```bash
    intacct.py --instance me --entity E16 gl-activity --account 53001 --by market --no-by-account --start 2026-01-01
    ```

    Always give `--start`: without it the command reads only the current month. Checked
    2026-12-15, the markets were `FFH Atlanta DataCtr`, `FFH Data Center 2` and
    `FFH Orlando DataCtr`. Four more have appeared only on 53020 so far: `FFH Data Center 3`, `FFH Florida Data Ctr`, `FFH NC CLT Data Ctr` and
    `FFH Orlando Temp DC`. Read both the market's ID and its name, since either one alone can
    miss a data center.

  **Don't match description text on 53001**, instead of the markets or on top of them. "Data
  center" finds only about half the lines on those markets, so adding it counts them twice;
  its other matches are `FFH Harveston` reclasses that net to zero. "Data Ctr" in a
  description is the title of the month-end reclass journals ("Circuit Utility Data Ctr
  Adjs"), whose lines are mostly community circuits.
