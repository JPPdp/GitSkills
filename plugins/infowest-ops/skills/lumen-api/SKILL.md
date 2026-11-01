---
name: lumen-api
description: >-
  Work with Lumen's DevCenter APIs via a stdlib CLI: reconcile Lumen inventory with its invoices,
  Intacct AP bills, NetBox and router configs, track orders, weigh traffic (Kentik) against cost, save
  invoice PDFs, and put Icinga downtime on our ports for Lumen maintenance. Also drafts tickets from
  our own down alerts, opens, notes and escalates Lumen tickets, handles potential troubles, and
  covers webhooks with a draft n8n flow. Use whenever the user mentions Lumen, Level 3, CenturyLink or
  Qwest circuits, carrier bills, tickets or maintenance, or a Lumen API key. NOT for NetBox itself
  (netbox-api) or Intacct GL work (sage-intacct-api).
---

# Lumen API

Lumen supplies InfoWest's long-haul 100G waves, Ethernet and special-access circuits, billed under
three Intacct vendors. Lumen's DevCenter publishes 27 REST APIs, all behind one OAuth2
client-credentials token. `scripts/lumen.py` wraps the ones InfoWest uses: Service Inventory and
Customer Bill for the circuit and bill reconciliation and invoice PDFs, Order Status for order
tracking, and Ticketing for trouble tickets and maintenance notices.

## Which reference to read

| Task | Read |
|---|---|
| Which Lumen API does X, how to get a key, auth, sandbox | `references/api-catalog.md` |
| What Lumen bills InfoWest and FFH (BANs, customer numbers), NetBox and Intacct mapping, known gaps | `references/infowest-instance.md` |
| Ticket or maintenance webhooks, the n8n flow | `references/ticketing-webhooks.md` |
| Exact fields and parameters | `references/specs/*.yaml` (OpenAPI, see `UPSTREAM.md`) |

## Setup

Add these to `~/.config/infowest/.env`; `lumen.py` loads it automatically. `.env.sample` lists the steps.

```
LUMEN_CLIENT_ID=
LUMEN_CLIENT_SECRET=
LUMEN_BASE_URL=https://api.lumen.com
LUMEN_SA_CLIENT_ID=
LUMEN_SA_CLIENT_SECRET=
LUMEN_CONTACT_NAME=
LUMEN_CONTACT_EMAIL=
LUMEN_CONTACT_PHONE=
LUMEN_SANDBOX_CLIENT_ID=
LUMEN_SANDBOX_CLIENT_SECRET=
```

Lumen issues Sandbox and Production keys separately, and each works only on its own host. Both can sit
in the same `.env`: `lumen.py --sandbox <command>` (or `LUMEN_ENV=sandbox`) swaps in the `LUMEN_SANDBOX_*`
values and `https://api-test.lumen.com`, drops the production key for that run, and says so on stderr.
Without the flag it uses production. Only the Lumen key and host change: Icinga, LibreNMS, Kentik and
NetBox stay production, so `maint-silence --yes` refuses to run in sandbox mode, and `ticket-draft`'s open-ticket
check then reflects the sandbox only. Try new Lumen calls and ticket writes against the sandbox first.

`LUMEN_SA_*` are optional: set them only if the Service Assurance product is on its own key; the ticket
commands use them when both are set and fall back to `LUMEN_CLIENT_ID`/`SECRET` otherwise. The
`LUMEN_CONTACT_*` values are who Lumen calls back about a ticket (the NOC, not a personal cell, unless
the user says so); the ticket commands need them. Never paste the secret into chat. Keys are created at connect.lumen.com/enterprise/apikeys and only work
once Lumen approves them. Check a key with `python3 scripts/lumen.py token`, which prints its status and
API products, not the token.

## Reconciliation

```bash
python3 scripts/lumen.py pull --customer 1-XXXXX --ban <billing account> --months 3 --out lumen-data
python3 scripts/lumen.py recon --data lumen-data --intacct ap_bills.json --ap-vendor FFSGV000422 \
  --netbox netbox_circuits.json --csv findings.csv
```

`pull` saves raw JSON, so `recon` runs offline and can be re-run. Inputs:
- `--intacct`: `{"bills": [{billNumber, billDate, total, vendor, vendorId}]}`, built from the IW-Intacct
  connector's `ap_attachments` for the Lumen vendors. Bill numbers equal Lumen invoice numbers. `billDate`
  is `YYYY-MM-DD` or `MM/DD/YYYY`; bills with any other format are skipped with a warning.
- `--netbox`: the `nb.py get /api/circuits/circuits/ --params provider_id=1 provider_id=5 limit=0` output.

Findings: `BILLED_NOT_IN_INVENTORY` (paying for something Lumen calls inactive, the money-back finding),
`IN_INVENTORY_NOT_BILLED`, `MRC_CHANGED`, `PAST_DUE`, `NOT_IN_INTACCT`, `AP_AMOUNT_DIFFERS`, `INTACCT_ONLY`,
`NOT_IN_NETBOX`, `NETBOX_ONLY`. `recon` compares the latest regular (non-interim) invoice with the one
before it, reports `PAST_DUE` from the latest invoice only, and matches NetBox circuits on the digit run
(see below). `MRC_CHANGED` compares each service's billed month only: a first bill's partial month since
install is catch-up, not a price change, and the row's note shows any catch-up amount. A NetBox cid holding
two Lumen IDs (`<DIA>/<wave>`) matches both, in `recon`, `ticketable`, `order-check` and the n8n flow;
`order-check` uses such a shared record for existence only, not its install date or status. `recon` exits
if the latest invoice's `charges_<n>.json` is missing.

## Order tracking

```bash
python3 scripts/lumen.py orders --customer 1-XXXXX --status "In Progress"
python3 scripts/lumen.py order-show 551234567 --customer 1-XXXXX   # per-circuit dates, milestones, Lumen notes
python3 scripts/lumen.py order-check --customer 1-XXXXX --months 12 --netbox netbox_circuits.json --csv orders.csv
```

`order-check` fetches every order updated in the window (one detail call per order) and reports:
`LATE` (past Lumen's commit date), `DUE_SOON` (commit within 14 days), `BILLING_BEFORE_COMPLETE` (an install's bill
start before Lumen completed the order: dispute until we've accepted the circuit), `BILLING_NOT_IN_NETBOX`,
`NETBOX_NO_INSTALL_DATE` (the finding gives the date to set), `INSTALL_DATE_DIFFERS` (over 7 days from bill
start), `DISCONNECT_STILL_BILLING` (no bill stop date) and `DISCONNECTED_ACTIVE_IN_NETBOX`. It writes
nothing: NetBox fixes are a separate, confirmed change (netbox-api).

- Order Status uses the Business Management key, but Lumen says enterprise customers must also ask their
  account rep to approve access. A 403 on `orders` with a working `token` usually means that.
- Orders go back six years. `orders --since N` filters on last update; `--status` takes In Progress,
  Complete, Canceled, Rejected.
- If Lumen refuses one order's details (401/403/404), `order-check` names it on stderr and goes on; that
  order still gets `LATE`/`DUE_SOON` from its summary, but no per-circuit checks.
- An EVPL's orders can carry its E-Line EVC's service ID while inventory lists the EVPL under its own
  (`00/VLXX/nnnnnn/LUMN`), so the EVC reads as missing from inventory. Check the router port: when its
  description names both IDs, they are one circuit.
- Whether order numbers match the ones on carrier-access bills (`C05163863` style) is unconfirmed until a
  live key.

## Traffic vs cost

`utilization` puts each circuit's busiest direction next to its monthly cost, for renewals and
right-sizing:

```bash
python3 scripts/lumen.py utilization --costs lumen_costs.csv                       # circuits from the cost file
python3 scripts/lumen.py utilization --costs lumen_costs.csv --circuit 449418566 --since 90d --csv use.csv
```

- **Ends** come from the router configs, as for `maint-silence`. Capacity is the slower end's port speed, or
  `capacity_gbps` in the cost file when the service is slower than the port (BDJJ6977 is a 1G service on a
  10G port).
- **Traffic** has two sources, shown side by side: Kentik's p95 over `--since` (default 30d) where a
  border router (LA2, SJC, SLC, DEN, TDC, D3C) carries the circuit, and LibreNMS's current rate (one poll)
  everywhere. Core routers and ASR920s send no flow, so CABS 10Gs usually have only the LibreNMS number,
  and their flags end in `?` (as does any flag where that one poll beat Kentik's p95): check the port graph
  before acting on one. Kentik reads 0 on a port that exports no flow, so use is the higher of the two. If
  Kentik fails or times out, the report warns and carries on with LibreNMS alone.
- **Flags:** `UNDERUSED` below 20% and `HOT` at 70% or more of capacity (`--low`, `--high`). `$/used G` is
  monthly cost over peak Gbps; "idle" under 0.05 Gbps. A circuit idle on both ends may be a backup path
  (an OSPF standby), so idle isn't waste by itself.
- **Cost file:** CSV `circuit,monthly[,capacity_gbps][,note]` (or JSON). The amounts come from the bills
  (Intacct AP attachments, or Customer Bill API charges once the key works), so keep the file out of git
  and inside InfoWest tools.

## Circuit audit: router configs vs NetBox vs bills

The router configs (Oxidized backups via LibreNMS) are the best record of what is actually lit, so
`circuit-audit` lists every interface whose description names Lumen, CenturyLink, Level 3 or Qwest, takes
the circuit ID out of it, and compares those IDs with NetBox and the bills. It needs no Lumen key:

```bash
python3 scripts/lumen.py circuit-audit --netbox netbox_circuits.json --bills billed.csv --csv audit.csv
```

| Finding | Means |
|---|---|
| `CONFIG_NOT_IN_NETBOX` | On a router, missing from NetBox: feed it to the NetBox gap plan (netbox-api) |
| `CONFIG_NOT_BILLED` | On a router, not in the bills given: another BAN, a free circuit, or a description error |
| `BILLED_NOT_IN_CONFIG` | Paid for, on no router: disconnected, or a port missing its ID |
| `NETBOX_NOT_IN_CONFIG` | In NetBox, on no router |
| `PORT_SHUTDOWN` | A circuit's port is admin down in config: is it still billed? |
| `DESCRIPTION_SAYS` | The description says DECOM, UPCOMING, SPARE and the like |
| `MORE_THAN_TWO_ENDS` | Three or more ports name the circuit: a stale description on a moved port |
| `ONE_END_ONLY` | One port names it: the far end ends off-net or its description lacks the ID |
| `CID_MASKED` | The config read masked part of the description as `<redacted>`: read the ID on the router or in NetBox |
| `PORT_WITHOUT_CID` | A carrier port with no circuit ID in its description |

- Without `--netbox` there are no NetBox findings. `--search TERM` (repeatable) replaces the default
  carrier terms, and a description naming a search term counts as a carrier port.
- `--bills` takes the `utilization` cost file (the `circuit` column is enough). Give every bill you have:
  circuits billed on a BAN you left out show up as `CONFIG_NOT_BILLED`.
- IDs are matched on their serial, so `69/KGFS/123456//MS` and `69.KGFS.123456..MS` are one circuit. All
  IDs on one port are one circuit: an EVC's CircuitID and ServiceIDs join the two ends even when each end
  names a different one. A UNI ServiceID doesn't join anything, since one UNI carries several EVCs. Sub-interfaces and BDI/BVI/VLAN interfaces aren't listed as
  ends when a physical port names the circuit, but a router that names it only on one still counts as an end.
- A port counts only when its description names Lumen, CenturyLink, Level 3, Qwest or CLCID (or a
  `--search` term). TDS uses the same CABS ID format (`64/KFGS/...`), so an ID alone isn't Lumen. A
  billed or NetBox ID found only on such a port is still reported, with that port, so it never reads as
  "on no router".
- Two IDs for one link is a description error to fix, and only OSPF shows it: on 2026-12-16 D3C labeled
  the Denver wave 442935910 while Denver, NetBox and the bill said 445876126.
- `--json` adds every carrier port (device, interface, description, shutdown), for building NetBox
  terminations.
- Before calling an idle or `CONFIG_NOT_BILLED` circuit waste, read its OSPF cost and adjacency
  (iw-cisco-routers' `mpls_verify.py ospf <device>`): a high-cost full adjacency is a backup path.

## Drift: what changed since last week

`drift` runs the circuit audit and `utilization`, saves a snapshot, and reports only what changed since
the previous one. The first run saves a baseline.

```bash
python3 scripts/lumen.py drift --state ~/lumen-drift --netbox netbox_circuits.json --bills billed.csv --costs lumen_costs.csv
python3 scripts/lumen.py drift --state ~/lumen-drift --no-utilization     # configs and findings only, fast
```

It reports carrier ports added, gone, shut, unshut or re-described; findings new or cleared; a circuit
whose flag changed (ok, `UNDERUSED`, `HOT`); and use moving `--jump` points (default 20). Utilization
covers the cost file's circuits plus every live circuit in the configs, so a full run takes a few
minutes. An empty config read exits without saving, and so does a run where any router's config couldn't
be read (`--allow-partial` saves anyway), so a LibreNMS hiccup can't become "ports gone" next week. A circuit
unmeasured on either run isn't reported as a use change. Give the same `--netbox` and `--bills` every run: findings they drive appear or clear when an
input is added or left out. Snapshots hold descriptions, not costs. The state folder still belongs inside
InfoWest tools.

## Invoice PDFs

```bash
python3 scripts/lumen.py invoice-pdf --ban <billing account> --months 3 --out <folder AP uses>
python3 scripts/lumen.py invoice-pdf --ban <billing account> --invoice 812232110 --out <folder>
```

Files are named `lumen_<BAN>_<statement date>_<invoice>.pdf`; ones already in the folder are skipped
(`--force` re-downloads), so it's safe to re-run monthly. Lumen's PDF link expires 60 minutes after the
invoice call, and the CLI fetches it straight away. The OAuth token is sent with the download only when
the link is https on a lumen.com host, and is dropped if the link redirects anywhere else. One invoice that
fails doesn't stop the others; the run ends with the totals and exits 1 if any failed. Invoices are
company financials: save them only to an InfoWest folder (AP's SharePoint or Drive), never a personal or
outside one.

## Maintenance silencing

A Lumen maintenance notice (webhook only: Lumen has no API to fetch one) names circuits and a UTC
window. `maint-silence` puts the Icinga services on our end of those circuits into downtime, so the NOC
isn't paged for planned work:

```bash
python3 scripts/lumen.py maint-silence --payload maint.json --author jdoe              # dry run
python3 scripts/lumen.py maint-silence --id 20000001 --circuit 69.KJFS.948149..MS \
    --start 2027-01-10T07:00:00Z --end 2027-01-10T11:00:00Z \
    --start 2027-01-11T07:00:00Z --end 2027-01-11T11:00:00Z --author jdoe --yes   # one pair per window
python3 scripts/lumen.py maint-silence --id 20000001 --cancel --author jdoe --yes      # Lumen cancelled it
```

How it finds what to silence, using the librenms-api and icinga-api skills (same plugin, their own
credentials):

1. **Circuit to interfaces** from the Oxidized config backups (`librenms.py config-search`, then each
   router's `interface` blocks). Router descriptions name the circuit on both ends, and subinterfaces of a
   matched port come along. LibreNMS's `ifAlias` is cut at 64 characters, which hides the ID on most 100G
   ports, so port search isn't used.
   A router whose config names the circuit outside any interface block is flagged for a manual check:
   `config` masks long secret-shaped runs, which can hide a long circuit ID.
2. **Router to Icinga host**: same address, else the same name once the region prefix and `NCS` are
   dropped (`SGU.D3C-CORE1` = `d3c-ncs-core1`). Several sites' hosts can share that name (seven are
   `TWR-ASR`), so a name that matches more than one host is reported and left unsilenced.
3. **Services**: on that host, ones whose name, display name or check arguments name the interface
   (long or short form, whole token) or the circuit serial.
4. **Downtime**: fixed, Lumen's window plus 15 minutes before and 30 after (`--before`, `--after`), one
   per window, through `icinga.py downtime`, which previews the matched services and stops unless `--yes`.

Downtimes carry `[lumen-maint-<id>]` in the comment. Re-running after Lumen reschedules schedules the new
windows first and only then removes the old ones, so a failure part way leaves the old downtime in place.
Give every window in one run: a re-run replaces all of the maintenance's downtimes. `--cancel` (or a
payload whose status is Cancelled) removes them; a notice with no dated window changes nothing. The output names circuits no router config
mentions and routers or interfaces with no Icinga service, so the dry run shows the gaps. Hosts behind a
circuit that is their only path (an ASR920 site on one Lumen 10G) still alert unless Icinga dependencies
cover them; add host downtime for those by hand.

`--yes` needs an Icinga ApiUser with `actions/schedule-downtime`, `actions/remove-downtime` and
`objects/query/*`; the shared `llmapi` user is query-only. Icinga answers only over the InfoWest VPN.
The n8n flow puts the matching command, with every window, and the `--cancel` command in each
maintenance task; it doesn't run them. When Lumen cancels, the flow comments the `--cancel` command on the
task and closes it: run that command by hand.

## Trouble tickets

Needs a Service Assurance key (see Gotchas). Lumen has no "get ticket" or "list tickets" call: tickets are
read through the notification feed, so `tickets` and `ticket-show` read notifications.

```bash
python3 scripts/lumen.py ticketable --customer 1-XXXXX --netbox netbox_circuits.json
python3 scripts/lumen.py tickets --since 7 --details      # one line per ticket, newest first
python3 scripts/lumen.py ticket-show 20346823-1           # status, next update, full note history
python3 scripts/lumen.py ticket-metadata <parentServiceId>  # allowed symptoms, required fields
python3 scripts/lumen.py ticket-open --service <parentServiceId> --symptom "Line or Circuit Down" \
  --note "Down since 10:55 MT; our side clean, light -40 dBm" --customer-ticket <ClickUp ID>
python3 scripts/lumen.py ticket-note 20346823 --note "Still down after your reroll"
python3 scripts/lumen.py ticket-escalate 20346823 --reason "No update in 3 hours" --callback
python3 scripts/lumen.py tickets --potential               # problems Lumen's monitoring found on our circuits
python3 scripts/lumen.py ticket-dismiss 40012345 --note "Clean on our side since 09:00"
python3 scripts/lumen.py ticket-convert 40012345 --service <parentServiceId> --symptom "Errors or Bouncing" \
  --note "We see CRC errors too"
```

### Drafting a ticket from our own monitoring

When Icinga or LibreNMS sees a Lumen circuit's port go down, `ticket-draft` prepares the ticket. It
never submits:

```bash
python3 scripts/lumen.py ticket-draft --device SGU.D3C-CORE1 --interface Te0/0/0/18   # Icinga or LibreNMS name
python3 scripts/lumen.py ticket-draft --circuit 69.KJFS.948149..MS --started 2027-01-10T14:02:00Z
python3 scripts/lumen.py ticket-draft --circuit 449418566 --validate                  # Lumen checks it, opens nothing
```

- **Circuit:** from `--circuit`, or from the interface's description in the router's backed-up config (a
  subinterface uses its parent's). CABS IDs go to Lumen dotted (`69.KGFS.493568..MS`); if `ticketable` lists
  the service under another ID, pass `--service`. A long ID the config masking hid as `<redacted>` stops
  it with a request for `--circuit`, and a description that doesn't name Lumen, Level 3, CenturyLink or
  Qwest gets a warning to check the carrier.
- **Already explained:** no draft when an active `maint-silence` downtime covers the circuit or Lumen
  has a ticket on it with activity in the last 14 days that its detail doesn't show closed (it suggests
  `ticket-note` instead); `--force` drafts anyway. A ticket open longer with no update in those 14 days
  isn't seen, so check `tickets --service` for an old one. When Icinga (VPN) or Lumen (no key, refused,
  unreachable) can't be asked, it says which check it couldn't make and why, and drafts.
- **Evidence:** both ends found the same way as `maint-silence`, with each port's oper/admin state and
  error count from LibreNMS's last poll. It warns when every end still shows up (LibreNMS can lag the
  alert) and when one of our ports is admin down (our problem, not Lumen's). The note says "admin up"
  only when every end found reports it.
- **Output:** the exact `ticket-open` command with the note filled in. A person reads it and adds
  `--submit`. `--validate` runs Lumen's validation (Service Assurance key and contact needed).
- The n8n helper `circuitDownCommand(alert)` turns an Icinga alert (host, service, output) into this
  command, for a PagerDuty note or ClickUp task. It isn't wired into the Icinga → PagerDuty path yet.

**Potential troubles** are tickets Lumen opens from its own monitoring. Check our side, then dismiss it or
convert it to a customer trouble ticket. Lumen has no validation-only mode for these two: without
`--submit` the CLI prints the request and sends nothing.

- **Writes only validate unless `--submit`.** Without it Lumen checks the request (`validationOnly=true`)
  and nothing changes. `--submit` opens a real ticket, which can mean a Lumen dispatch, or changes one:
  show the user the request and get a yes first. A submitted write is sent once and never retried: if it
  errors or times out, check `tickets` before sending it again, since Lumen may have applied it.
- Ticket IDs are letters, digits and `-` only; anything else is refused (a `/` would reach another
  endpoint, and `dismiss`/`convertToCustomerTrouble` ignore `validationOnly`).
- Open with the `parentServiceId` from `ticketable`, and a symptom exactly as `ticket-metadata` lists it.
  If metadata lists `localEquipmentValidated`, pass `--local-equipment-ok` only once our side is checked.
  Other required tags (dispatch or test authorization, local contact) aren't flags yet: build the
  body from the spec and send it with care.
- Notes, close and escalate only work on open Customer Trouble tickets InfoWest owns. Escalation is
  limited to once an hour, up to level 5. A service under scheduled maintenance can't be ticketed.
- Times come from Lumen in GMT; the CLI shows America/Denver.
- Notes are sent as typed. They show in Lumen's portal and come back in notifications, so leave out
  customer names and anything that isn't about the circuit.
- `tickets` always asks for read notifications too, so its list shows ones another reader (the n8n flow
  or a teammate) has already read. `ticket-show` and `tickets --details` GET each notification's detail,
  which may mark it read for readers that ask for unread only; that is unconfirmed until a live key. A
  raw `get` of `/ticket/notifications` should pass `--param includeReadNotifications=true`.
- The spec's notification `identifier` example is `20346823-1`. `tickets` groups a ticket's `-N`
  notifications on one line and shows the latest identifier, which `ticket-show` takes. Whether Lumen
  suffixes IDs this way is unconfirmed until a live key.
- Tested only against a local mock built from the spec (`scripts/test_lumen_tickets.py`); field
  behaviour on the live API is unverified until the key is approved.

## Gotchas

- **Two account IDs.** `customerNumber` (BusOrg, `1-XXXXX`) is required for inventory. Bills are per
  billing account, and the BAN goes in both the `x-billing-account-number` header and the
  `billingAccountNumber` query parameter. Run one `pull` per BAN. One API key can reach several customer
  numbers, and a service or order under another one returns 404 ("No records found"), the same as a
  service that doesn't exist. Before calling a circuit unknown, find its BAN (the Intacct invoice PDF lists
  it beside the service ID) and read that BAN's bill, which needs no customer number:
  `lumen.py get /Billing/v2/CustomerBillManagement/customerBill --param billingAccountNumber=<BAN>
  --param offset=1 --param limit=5 --header x-billing-account-number=<BAN>`. Each `CustomerBillDetails`
  entry names the `customerNumber`, and `--customer` with that number then works.
- **Bill line to circuit matching isn't documented.** Bill lines carry `billingServiceId` and
  `productInstanceId`; inventory has `serviceId` plus component `piid`s, which only come with
  `pull --details` (one call per service). `recon` tries all of them. Many `BILLED_NOT_IN_INVENTORY` rows on
  a first run usually means re-pulling with `--details`, not real orphans.
- **CenturyLink - UT is CABS access billing** (`3207IZW1-S-nnnnn`, ACNA IZW). It probably isn't in the
  Customer Bill API, whose invoices are 9-digit numbers. Until a live pull shows it, check those circuits
  against the PDF.
- **Carrier IDs vary in punctuation** (`69.KJFS.111111..MS` vs `69/KJFS/111111//MS`). Match on the digit
  run, as `recon` (`circuit_key()`, `netbox_aliases()`) and `assets/n8n/lumen_notify_logic.js` (`circuitKey()`,
  `matchCircuits()`) do.
- **`api-mock.lumen.com` doesn't work** (404 "Unable to identify proxy", checked 2026-12-16). Test with
  synthetic fixtures or the sandbox key.
- **Charge-detail paging is by page number.** `serviceLevelChargeDetails` takes `offset` as a page number
  (per the spec), unlike `customerBill`'s record index. `pull` follows the spec; confirm on the first live
  invoice with more than 100 lines.
- Product keys can't be mixed freely: a key with a PX Partner or "Unlisted" product can't hold any other
  product.
- Ticketing needs the "Service Assurance" product (on its own key if Lumen issues one: `LUMEN_SA_*`), and Lumen enables inbound calls (open, note,
  escalate) only after webhook or polling setup (`references/ticketing-webhooks.md`). Reading works first.
