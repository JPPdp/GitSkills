# Sonar Account Queries - Advanced

Advanced account queries for specialized use cases. Each query includes raw GraphQL and a variables JSON example.

## Account Page → API Map

Where each part of the Sonar account page lives in the API (all are fields on `Account` unless noted; verified against the GUI 2026-10-01). Use this to answer "pull what's on the account page" requests.

| GUI section | API field(s) | Where documented |
|---|---|---|
| Header (status, type, groups) | `account_status`, `account_type`, `account_groups` | SKILL.md account fetch |
| Overview: balance / credits | `invoices`/`debits` aggregations, `credits` | SKILL.md balance query, below |
| Overview: data service | `account_services { entities { service { name } } }` | `queries-entities.md` services |
| Overview: data usage chart | `data_usage_histories` | Account Activity, below |
| Overview: addresses (serviceable, future, previous, mailing) | `addresses`, `serviceable_address_account_assignment_futures`, `serviceable_address_account_assignment_histories` | `queries-entities.md` |
| Overview: primary contact | `contacts(primary: true)` | `queries-entities.md` |
| Overview: notes, tasks, logs, scheduled events, disconnection log | `notes`, `tasks`, `logs`, `scheduled_events`, `disconnection_logs` | Account Activity, below |
| Overview: files | `files` | |
| Billing: Invoices / Transactions | `invoices`, `debits`, `credits`, `payments`, `discounts`; the running-balance list is root `transactions(account_id:)` | this file |
| Billing: Payment Details | `credit_cards`, `bank_accounts` (masked) | Payments & Payment Methods, below |
| Billing: Services & Packages | `account_services` | `queries-entities.md` |
| Billing: Voice | `did_assignments`, voice `account_services` | `queries-operations.md`, `queries-entities.md` |
| Billing: Agreements | `contracts` | Payments & Payment Methods, below |
| Billing: Configuration | `account_billing_parameter` | this file |
| Billing: Taxes | `tax_exemptions`, `tax_overrides`, `geo_tax_zones` | |
| Billing: Child Accounts | `child_accounts` | `queries-entities.md` |
| Network & Inventory: IP assignments | `ip_assignment_histories` (root query) | `queries-operations.md` |
| Network & Inventory: inventory, RADIUS, MACs | inventory via address, `radius_accounts`, `uninventoried_mac_addresses` | `queries-operations.md` |
| Tickets | root `tickets(ticketable_type: Account, ...)` or `Account.tickets` | `queries-entities.md` |
| Jobs | `jobs` | `queries-operations.md` |
| Correspondence: call logs, emails, SMS | `call_logs`; `contacts.emails`, `contacts.sms_outbound_messages` | `queries-entities.md` |
| Contacts / Custom Fields | `contacts`, `custom_field_data` | SKILL.md |
| All Logs | `logs` | Account Activity, below |

Don't select `RadiusAccount.password` or the `token` fields on `CreditCard`/`BankAccount` unless the task needs them: they are readable to a sufficiently privileged token and shouldn't end up in logs or reports. The same goes for:

- `Account.call_detail_records`: VoIP CDRs, which are CPNI (Correspondence `call_logs` are staff notes about calls and are not).
- `access_logs`, present on nearly every type: who viewed the record and when (the GUI's View History). A role without `READ_ACCESS_LOG` can still read the `access_logs` root (verified 2026-10-30), so leaving the permission out doesn't hide it.
- `logs`: the All Logs change history, with before/after JSON for every change. Readable without `READ_ALL_LOGS` (verified 2026-10-30), and `sonar.py` refuses it without `--allow-sensitive`.
- `CreditCard.name_on_card` / `customer_profile_id`, `BankAccount.routing_number`, `Payment.full_processor_response`, and `Contact.username` (the customer portal login).
- Caller-verification secrets: IW account custom fields 10 and 11 (security question and answer), FFH account custom field 3 (Customer PIN).
- IW network-site custom fields 121 (Lock Combination) and 122 (Key Location).

---

## Get Account Activity (notes, logs, events, tasks, usage)

The Overview tab's side panels and the All Logs tab.

```graphql
query($account_id: Int64Bit!) {
  accounts(id: $account_id) {
    entities {
      id
      notes(sorter: [{ attribute: "created_at", direction: DESC }], paginator: { page: 1, records_per_page: 50 }) {
        page_info { total_count }
        entities { id created_at priority message user { name } }
      }
      logs(sorter: [{ attribute: "created_at", direction: DESC }], paginator: { page: 1, records_per_page: 50 }) {
        page_info { total_count }
        entities { id created_at type level message logged_entity_type logged_entity_id user_id }
      }
      scheduled_events(search: [{ boolean_fields: [{ attribute: "complete", search_value: false }] }]) {
        entities { id datetime event description amount }
      }
      tasks { entities { id task due complete } }
      disconnection_logs { entities { id disconnected_at disconnection_reason { id name } } }
      data_usage_histories(sorter: [{ attribute: "start_time", direction: DESC }], paginator: { page: 1, records_per_page: 12 }) {
        entities { start_time end_time billable_in_bytes billable_out_bytes free_in_bytes free_out_bytes }
      }
    }
  }
}
```

### Variables

```json
{
  "account_id": 1234
}
```

### Notes

- `logs` is the full audit trail (the GUI's All Logs, often 1,000+ rows per account): always paginate and sort it. `logged_entity_type`/`logged_entity_id` say which related record changed (an invoice, a file); `previous`/`current` hold the before/after JSON. Run this query through `sonar.py` with `--allow-sensitive`, or drop `logs` from it.
- Data usage is in bytes, one row per billing period per `account_service_id`.
- `scheduled_events` with `complete: false` matches the GUI's Upcoming tab.

---

## Get Payments & Payment Methods

```graphql
query($account_id: Int64Bit!) {
  accounts(id: $account_id) {
    entities {
      id
      payments(sorter: [{ attribute: "payment_datetime", direction: DESC }], paginator: { page: 1, records_per_page: 25 }) {
        page_info { total_count }
        entities { id payment_datetime amount payment_type is_autopay successful status reference }
      }
      credit_cards { entities { id auto masked_number credit_card_type expiration_month expiration_year } }
      bank_accounts { entities { id auto masked_account_number bank_account_type } }
      contracts { entities { id name created_at expiration_date term_in_months contract_template_id } }
      tax_exemptions { entities { id name } }
    }
  }
}
```

### Variables

```json
{
  "account_id": 1234
}
```

### Notes

- Amounts are in cents. `is_autopay` separates autopay runs from manual payments; `successful: false` rows are declines.
- Card and bank details come back masked (`masked_number`, `masked_account_number`); `auto: true` marks the method autopay charges.

### Payments by type across all accounts

"Who paid by check (or wire, or cash) since X" is one query on the root `payments` connection, no per-account loop:

```graphql
query($type: PaymentType!, $since: Datetime!) {
  payments(
    payment_type: $type
    paginator: { page: 1, records_per_page: 500 }
    sorter: [{ attribute: "payment_datetime", direction: ASC }]
    search: [{ datetime_fields: [{ attribute: "payment_datetime", operator: GTE, search_value: $since }] }]
  ) {
    page_info { total_count total_pages }
    entities { id payment_datetime amount payment_type successful reference
      account { id name account_type { name } account_status { name } } }
  }
}
```

Variables: `{"type": "CHECK", "since": "2026-05-01T00:00:00-06:00"}`. Group by `account.id` on the client. For totals only, swap `entities` for `aggregation: [{ aggregation_function: SUM, field_name: "amount" }]` and read `aggregations { value }` (cents, as a string). `page_info { total_count }` and `aggregations { value }` work on the same connection, so one request returns a type's count and sum. On IW that is the practical way to get card totals over months: IW records about 2,000 checks and 16,000 card payments a month (2026-10). Add `successful: true` to the arguments so declines are left out; the sum is still gross of reversals (see "Cash collected is net of payment reversals" in `ffh-tenant.md`).

- **`PaymentType` values have no underscore**: `CREDITCARD`, `BANKACCOUNT`, `CASH`, `WIRE`, `CHECK`, `OTHER`, `PAYPAL`. Use the `payment_type:` argument (the same one works on `Account.payments`), which rejects `CREDIT_CARD` with an error. The `string_fields` form (`attribute: "payment_type"`, `partial_matching: false`) also filters, but a misspelled value there returns `total_count: 0` with no error. Run a `page_info { total_count }` per type first to see the mix (FFH, 2026-05-01 to 2026-11-02: 3,493 card, 309 bank account, 56 check, 50 wire, 5 other).
- **A null `$type` returns nothing, not every type.** With the variable declared nullable (`$type: PaymentType`, not `PaymentType!` as above) and `"type": null`, `payment_type: $type` gave `total_count: 0` and no error on IW (2026-11-03), where the same query with `CHECK` returned 1,639. For every type, leave the argument out of the document or send one request per type.
- **Filter by account type** with `reverse_relation_filters: [{ relation: "account", search: [{ integer_fields: [{ attribute: "account_type_id", operator: EQ, search_value: 5 }] }] }]` (for example FFH's HOA masters). It answered in about 3 s on a month of IW checks.
- **Netting reversals**: read `reversed_payments(search: [{ datetime_fields: [{ attribute: "created_at", ... }] }])` for the window with `payment { payment_type account_id }`, and filter by type on the client. A `reverse_relation_filters` on `relation: "payment"` by `payment_type` timed out after 60 s on IW (2026-11-03), while the plain window read returned a month's 92 reversals at once. Why reversals are netted at all: "Cash collected is net of payment reversals" in `ffh-tenant.md`.
- The type is whatever staff picked when keying a manual payment, so read `reference` before trusting it. On FFH, staff put the check number, invoice numbers and the date on the check in `reference` (that date runs days to weeks ahead of `payment_datetime`, the date it was keyed). HOA ACH remittances are mostly typed `WIRE` with an ACH trace number in `reference`, and AvidPay paper checks sometimes land as `OTHER` (`AVIDPAY CK…` / `AVID CK…`), so a check count should add `OTHER` rows whose reference says check.
- Don't select `full_processor_response` (see the list at the top of this file).

---

---

## Get Account Billing Parameters

Retrieve billing configuration for an account including bill day, auto-pay settings, and tax exemption status. These fields live on the account's `account_billing_parameter` object, not on `Account` itself (selecting `bill_day` directly on the account is a "Cannot query field" error).

### GraphQL Query

```graphql
query($id: Int64Bit!) {
  accounts(id: $id) {
    entities {
      account_billing_parameter {
        bill_day
        bill_day_mode
        auto_pay_day
        billing_default_id
        print_invoice
        tax_exempt
        grace_until
      }
    }
  }
}
```

### Variables

```json
{
  "id": 1234
}
```

### Response Path

```
data.accounts.entities[0].account_billing_parameter
```

### Use Case

Check billing cycle configuration before modifying payment schedules or generating invoices. The `grace_until` field indicates temporary grace period for delinquent accounts.

---

## Get Account Debits

Retrieve all debits (charges) on an account with tax breakdown and service details.

### GraphQL Query

```graphql
query($id: Int64Bit!) {
  accounts(id: $id) {
    entities {
      debits {
        entities {
          id
          amount
          invoice_id
          service_id
          created_at
          reversed
          reversed_at
          discount { id }
          number_of_months
          tax_transactions { entities { description amount } }
          description
          quantity
          general_ledger_code
          general_ledger_code_description
        }
      }
    }
  }
}
```

### Variables

```json
{
  "id": 1234
}
```

### Response Path

```
data.accounts.entities[0].debits.entities
```

### Use Case

Audit charges on an account, reconcile taxes, or find unbilled debits (where `invoice_id` is null). Check `reversed: true` to exclude reversed charges from totals.

**Group charges by `invoice { date }`, not `created_at`, for a billing month.** The bill run on the 1st creates its debits around 00:00 UTC, which is the previous evening in Mountain time, so a local-time `created_at` window puts a whole bill run in the month before (an October window held both the October and November runs). Debits can be filtered by invoice date on the server: `reverse_relation_filters: [{relation: "invoice", search: [{date_fields: [{attribute: "date", operator: GTE, search_value: "YYYY-MM-01"}]}]}]`.

---

## Get Account Credits

Retrieve discounts and credits applied to an account.

### GraphQL Query

```graphql
query($id: Int64Bit!) {
  accounts(id: $id) {
    entities {
      discounts {
        entities {
          id
          amount
          amount_remaining
          service_id
          created_at
          reversed
          reversed_at
          tax_transactions { entities { amount description } }
          description
          quantity
          general_ledger_code
          general_ledger_code_description
        }
      }
    }
  }
}
```

### Variables

```json
{
  "id": 1234
}
```

### Response Path

```
data.accounts.entities[0].discounts.entities
```

### Use Case

Review promotional credits, calculate remaining credit balance, or audit discount applications. The `amount_remaining` field shows unused credit.

---

## Get Account Invoices

Retrieve invoice history with payment status and delinquency information.

### GraphQL Query

```graphql
query($id: Int64Bit!) {
  accounts(id: $id) {
    entities {
      invoices {
        entities {
          id
          date
          frozen
          remaining_due
          child_invoice_remaining_due
          number_of_months
          parent_invoice_id
          due_date
          delinquent
          auto_pay_date
          auto_pay_attempts
          void
        }
      }
    }
  }
}
```

### Variables

```json
{
  "id": 1234
}
```

### Response Path

```
data.accounts.entities[0].invoices.entities
```

### Use Case

Review payment history, identify unpaid invoices (`remaining_due > 0`), or check auto-pay status. Filter out voided invoices with `void: false`.

### Invoice Line Items

`Invoice.debits` lists what an invoice charged, the lines on the customer's bill:

```graphql
invoices(sorter: [{ attribute: "date", direction: DESC }], paginator: { page: 1, records_per_page: 12 }) {
  entities {
    id date total_debits total_taxes
    debits(paginator: { page: 1, records_per_page: 50 }) {
      page_info { total_count }
      entities { description service_name service_override_name quantity amount reversed prorated_from prorated_to tax_transactions { entities { amount } } }
    }
  }
}
```

- Leave out `reversed: true` debits. The rest add up to the invoice's `total_debits` (checked on the three most recent invoices on both IW and FFH, 2026-10-29).
- Show `service_override_name` when set, else `service_name`. `prorated_from` / `prorated_to` are null on full-period charges.
- A line's tax is the sum of its `tax_transactions.amount`. All amounts are integer cents.
- Check `page_info.total_count` against the page size: one invoice rarely has more than a handful of lines, but nothing caps it.

---

## Account Ledger (transactions)

The GUI's transaction list, with Sonar's own running balance. It is a root query only: `Account` has no connection to it (only separate `debits`, `discounts`, `payments` and `credits`), and it takes just `account_id` and `paginator`, with no `search` or `sorter`.

```graphql
query($account_id: Int64Bit!, $page: Int!, $limit: Int!) {
  transactions(account_id: $account_id, paginator: { page: $page, records_per_page: $limit }) {
    page_info { page total_pages total_count }
    entities {
      id type amount tax_total description datetime running_balance successful
      payment { amount status reversed_payments { entities { amount } } refunded_payments { entities { amount } } voided_payments { entities { amount } } }
    }
  }
}
```

- `type` is `DEBIT`, `DISCOUNT` or `PAYMENT`. Rows come **newest first** by `datetime`; rows in the same second come newest ID first. Debits, discounts and payments have separate ID sequences, so ID order across types means nothing.
- `running_balance` is the balance after that row, and the newest row's value is the account's balance (checked against the GUI). A credit makes it negative (`-1005`), where the GUI shows Balance Due $0.00 and the credit under Available Credits.
- It is one net figure (debits less credits), not the GUI's three. For Balance Due, Total Balance and Available Credits as the account page shows them, use the aggregation recipe in `SKILL.md` (Account balance / delinquency).
- **`amount` excludes tax.** Each row moves the balance by `amount + tax_total`: debits up, discounts and payments down. A debit can be `amount: 0` with only tax (per-line VoIP fees such as E-911), and a discount carries its own tax, which needn't match the tax on the charge it offsets.
- **Reversals rewrite history.** A reversal gets no row of its own: the payment's row shows the amount less what was reversed (a $60.00 payment with $25.00 reversed reads `3500`; a full reversal reads `0`), and Sonar recomputes the running balances after it. A reversal today therefore changes earlier months' figures, including month-end balances rebuilt from this ledger. Refunds had no balance effect of their own in the case checked (the matching reversal moved the balance), and failed payments don't move it.
- **`payments` doesn't show reversals.** The same payment still reads its full `amount`, `SUCCEEDED` and `successful: true` there. Read the amounts under `reversed_payments` / `refunded_payments` / `voided_payments` to tell a partial refund from a full one before calling a payment paid.

Verified on dev (2026-09-28) and read-only on IW production (2026-11-05).

---

## VoIP revenue and taxes by month

For checking a regulatory filing against billing: Inteserra/JSI's monthly OpStat variance report, FCC Form 499 revenue, a USF remittance. Run `scripts/voip_monthly.py <first YYYY-MM> [last YYYY-MM]` (read-only) rather than writing the queries: it prints VoIP revenue and every tax line per invoice month, and `--compare -o changes.csv` splits the change between the last two months by account into multi-month prepay, cancelled, not billed, new and changed. A 4-month run takes about a minute.

What it does, for writing your own:

- Root `debits` with two stacked `reverse_relation_filters`: `service` with `type = "VOICE"`, and `invoice` with a `date_fields` range and `void: false`. Leave out `reversed: true` rows. VoIP hardware (`ONETIME`) and VoIP credits (`ADJUSTMENT` services) aren't `VOICE` and aren't counted.
- Taxes come from the tax provider as nested `tax_transactions` on each debit, one row per tax with a `description` such as `FUSF (VoIP)`, `State Universal Service Fund`, `E-911`, `FCC Regulatory Fee (VoIP)`. The flat-rate `taxes` definitions in the tenant (`VOICE: Federal USF` and the rest) are not what gets billed. Don't use their rates.
- `number_of_months > 1` on a debit is a 3-, 6- or 12-month prepay. The whole charge lands on one invoice, so a few prepaying accounts can move a month's VoIP revenue by a percent or two. Check this before reading a month-over-month swing as churn.

Reading an OpStat variance report against Sonar:

- Its "FCC" row is the federal total of the revenue base in that category, not tax dollars. The tax actually collected is on the "Recovered Federal USF" and "Recovered State USF" pages.
- Sonar's `FUSF (VoIP)` total for a month matched the report's Recovered Federal USF to the dollar for one month checked (2026-11), but ran about 1% higher for the month before, and Sonar's revenue ran 0.3-0.6% above the report's. How Inteserra pulls from Sonar is not documented, so expect small gaps rather than an exact tie.
- `FUSF (VoIP)` as a share of VoIP revenue steps when the FCC's quarterly contribution factor changes, so compare USF month over month only within a quarter.

---

## Get Delinquent Accounts (Paginated)

Retrieve all accounts marked as delinquent with pagination support. Don't add `account_status_id: 2`: it drops delinquent accounts in the other billing-active statuses (snowbirds, pending conversions). Filter on the returned `account_status_id` instead (the billing-active set is 2, 12, 13, 16, 17; see `reference-data.md`).

### GraphQL Query

```graphql
query($page: Int!, $limit: Int!) {
  accounts(
    is_delinquent: true
    paginator: { page: $page, records_per_page: $limit }
  ) {
    entities {
      id
      name
      account_type_id
      account_status_id
      account_groups { entities { id } }
    }
    page_info {
      page
      total_pages
      total_count
      records_per_page
    }
  }
}
```

### Variables

```json
{
  "page": 1,
  "limit": 100
}
```

### Response Path

```
data.accounts.entities       // Account list
data.accounts.page_info      // Pagination metadata
```

### Use Case

Generate collections reports, trigger automated reminder workflows, or sync delinquent accounts to external systems. Use `page_info.total_pages` to loop through all results.

### Pagination Loop Pattern

```
pageInfo = response.data.accounts.page_info
hasMore = pageInfo.page < pageInfo.total_pages
nextPage = pageInfo.page + 1 if hasMore else null
```

Loop, incrementing `page`, until `hasMore` is false, accumulating `entities` from each page.

---

## Search Accounts by Date Range

Find accounts by activation date. `activation_date` is a `Date` column, so it takes `date_fields` with `Date!` variables; `datetime_fields` here fails with "not a valid date in YYYY-MM-DD format" (use `datetime_fields` for `created_at`/`updated_at`).

### GraphQL Query

```graphql
query($from: Date!, $to: Date!, $status: Int64Bit, $page: Int!, $limit: Int!) {
  accounts(
    account_status_id: $status
    search: {
      date_fields: [
        { attribute: "activation_date", search_value: $from, operator: GTE }
        { attribute: "activation_date", search_value: $to, operator: LTE }
      ]
    }
    paginator: { page: $page, records_per_page: $limit }
  ) {
    entities {
      id
      name
      account_type_id
      account_status_id
      created_at
    }
    page_info {
      page
      total_pages
      total_count
    }
  }
}
```

### Variables

```json
{
  "from": "2026-01-01",
  "to": "2026-01-31",
  "status": 1,
  "page": 1,
  "limit": 100
}
```

### Response Path

```
data.accounts.entities
```

### Datetime Operators

| Operator | Description |
|----------|-------------|
| `GTE` | Greater than or equal |
| `LTE` | Less than or equal |
| `GT` | Greater than |
| `LT` | Less than |
| `EQ` | Equal to |
| `NEQ` | Not equal to |

### Use Case

Generate monthly activation reports, find accounts created in a specific period, or audit new customer onboarding. Date format: `YYYY-MM-DD`.

---

## Search Accounts by Status

Filter accounts by status ID with pagination.

### GraphQL Query

```graphql
query($status_id: Int64Bit, $page: Int!, $limit: Int!) {
  accounts(
    account_status_id: $status_id
    paginator: { page: $page, records_per_page: $limit }
  ) {
    entities {
      id
      name
      account_type_id
      account_status_id
    }
    page_info {
      page
      total_pages
      total_count
    }
  }
}
```

### Variables

```json
{
  "status_id": 2,
  "page": 1,
  "limit": 100
}
```

### Response Path

```
data.accounts.entities
```

### Status ID Reference

| ID | Status | Description |
|----|--------|-------------|
| 1 | Lead | Prospective customer |
| 2 | Active | Billing and services active |
| 3 | Inactive | Account closed |
| 4 | Hold | Services on hold |
| 5 | Suspend | Services suspended |

Full list of 21 statuses: `reference-data.md`. Billing-active is 2, 12, 13, 16 and 17 (2 alone misses snowbirds and pending conversions).

### Use Case

Generate status-specific reports, count leads for sales metrics, or find suspended accounts for reactivation campaigns.

---

## See Also

- [SKILL.md](../SKILL.md) - Core Sonar integration patterns
- [reference-data.md](reference-data.md) - ID lookups and constants
- [mutations-accounts.md](mutations-accounts.md) - Account update operations
