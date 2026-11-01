---
name: sonar-api
description: >-
  Work with the Sonar.software GraphQL API — the billing and subscriber system for InfoWest and, as a
  separate tenant, Fiber Fast Homes (FFH). Use for any Sonar work in any tool:
  accounts, balances, contacts, services, payments, jobs, inventory, IP assignments, tickets, custom fields, webhooks, FFH monthly revenue and A/R by
  project, FFH market reviews (one community's churn). Use whenever the user says "look up
  the customer", "query Sonar", or works with InfoWest billing, subscriber, or customer data
  without naming Sonar. Errors arrive as HTTP 200 with null data; consult it even for
  trivial calls. NOT for legacy AMS rows (ams-db) or business sales pipeline
  work (pipedrive-api).
---

# Sonar GraphQL API

Canonical reference for Sonar.software's v2 GraphQL API as used in the InfoWest tenant: authentication, schema quirks, queries, mutations, error handling (the silent-200 pattern), webhook shapes, and InfoWest-specific IDs. Everything here was verified against production integrations (real-time Sonar→CRM sync, bulk importers, AMS, self-service signup, tech scheduling) — treat the gotchas as load-bearing.

## References catalog

Depth lives in `references/`, as raw GraphQL + variables JSON, usable from any client.

| File | Read when |
|------|-----------|
| `references/client-patterns.md` | Writing a client — copy-paste Python (stdlib-only) and curl callers with the mandatory `errors[]` check, response normalizer, phone/E.164 helpers |
| `references/queries-accounts.md` | **Account page → API map** (every GUI tab to its field), activity (notes, logs, events, usage), payments + payment methods, billing parameters, debits/credits/invoices, the running-balance ledger (tax, reversals), **VoIP revenue and taxes by month** (OpStat/USF filing checks, `scripts/voip_monthly.py`), delinquent accounts, date-range and status search, pagination loop |
| `references/queries-entities.md` | Contacts (all + primary), addresses (dedup search, billing_default, anchor/linked, serviceable inventory + move-in/out history), services, tickets + full ticket thread (replies, comments), correspondence (call logs, contact emails, SMS) |
| `references/queries-operations.md` | Jobs, IPAM tree (supernets/subnets/pools), network sites + equipment health, IP assignments, inventory list + MAC search + item history (where a former customer's equipment went) + consumables (+activation reverse lookup), packages, DIDs, custom-field definitions, network sites, users (single lookup + full staff list for access audits) |
| `references/queries-scheduling.md` | Jobs board (dispatcher/week view, outcomes, check-ins, UTC times), job types, technician availability, time-offs, blockers, geofences, `job_available_times`, `createJob` + error-to-HTTP mapping |
| `references/mutations-accounts.md` | createAccount (signup flow + primary_contact), status, groups, billing parameters, payments, credit cards + autopay, contracts + templates (lifecycle, signing, snapshots), one-time transactions, debit delete vs reverse, archiving |
| `references/mutations-entities.md` | Addresses, contacts, services, packages, inventory mutations |
| `references/mutations-operations.md` | IPAM tree (supernets → subnets → pools → assignments, create/delete order, subnet-type rules), inventory (create, status, cascade on delete), network sites, DIDs (assign to voice service), geofences, notes, tickets, jobs |
| `references/reference-data.md` | InfoWest tenant ID tables: account statuses/types, phone types, custom field IDs, role IDs, endpoints, env var conventions, technology codes |
| `references/ffh-tenant.md` | **Fiber Fast Homes tenant**: its IDs, Project ID vs groups (pull one community by its group on the server), how HOA masters bill per home (`linked_debit_id`), which master bills which phases, HOA/Marketing/JV categories and their Sage basis, month-end A/R from `running_balance`, invoice aging. Read before any FFH query |
| `references/ffh-market-review.md` | **FFH market review** of one community (churn and why, A/R, collections, adjustments, accounts to look at): `scripts/ffh_market_review.py`, the Gateway's `market_review` Tool for users without a token, classifying cancellation reasons from notes, the report layout, how to read the numbers |
| `references/underline.md` | **Underline partner accounts** (types 8/9): Underline collects from customers and wires InfoWest its share in bulk, so `is_delinquent` doesn't apply; how wires land as payments, the 2026 wire dates, who is really behind (last Underline payment, months behind), field 173 UUID matching, where follow-up happens. Read before any Underline A/R or past-due question |
| `references/search-patterns.md` | Advanced search: field types, negated partial match, `reverse_relation_filters`, sorters, aliasing, aliased batching, multi-root queries |

## Auth & endpoint

| Instance (`--instance`) | Endpoint | Env pair |
|----------|----------|----------|
| `iw`: InfoWest production (default) | `https://infowest.sonar.software/api/graphql` | `SONAR_URL` / `SONAR_TOKEN` |
| `ffh`: Fiber Fast Homes production | `https://ffh.sonar.software/api/graphql` | `SONAR_FFH_URL` / `SONAR_FFH_TOKEN` |
| `dev`: InfoWest dev tenant | `https://infowest-dev.sonar.software/api/graphql` | `SONAR_DEV_URL` / `SONAR_DEV_TOKEN` |

**IW and FFH are separate tenants.** Each has its own users and logins (a person who works in both has two independent Sonar logins), its own customers, and its own IDs. Pick the instance from what the user has: run `python3 scripts/sonar.py --list-instances` (shows which instances have a token, never the token). Most staff work for one company and have only that tenant's token, so use it without asking. Ask which company only when both `iw` and `ffh` have tokens and neither the question nor the conversation says which. A token from one tenant can't read the other, and a user with no login in a tenant can't get a token for it. Say which instance every answer came from. For FFH revenue, cash collected or A/R by project or month, run `scripts/ffh_report.py <first YYYY-MM> [last YYYY-MM] -o out.csv` (read-only; one row per month and Project ID; `references/ffh-tenant.md` explains the columns) instead of writing queries (`--aging` gives today's delinquency by project instead; FFH accounting's GL-based "Revenue to Date" workbook is sage-intacct-api's `ffh_revenue_report.py`, not this); for churn, A/R and collections in one community (a "market review"), run `scripts/ffh_market_review.py "<group name>" -o <folder>` and follow `references/ffh-market-review.md` (without an FFH token, as on claude.ai, the Sonar MCP Gateway's `market_review` Tool returns the same review; its monthly figures can differ at month boundaries, see that reference); for FFH's monthly Sage Intacct AR import of the bulk master invoices, run `scripts/ffh_sage_upload.py <YYYY-MM> [--compare their-upload.csv]` (read-only; see "Monthly Sage AR upload" in `references/ffh-tenant.md`); turn the CSV into a workbook with the xlsx skill if asked. The ID tables in this skill and `references/reference-data.md` (statuses, account types, custom fields, roles, groups) are InfoWest's: look the FFH equivalents up live in the `ffh` tenant rather than reusing IW IDs.

POST only. Headers: `Authorization: Bearer <token>`, `Content-Type: application/json`. Body: `{"query": "...", "variables": {...}}`.

```bash
curl -s https://infowest.sonar.software/api/graphql \
  -H "Authorization: Bearer $SONAR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"query($id: Int64Bit!){ accounts(id: $id){ entities { id name } } }","variables":{"id":12345}}'
```

**Token creation** (Sonar admin portal): Settings > API Tokens > Create Token; set read/write permissions; copy immediately (shown once). The token inherits the permissions of its user's **role** — see the RBAC cheat sheet below. Never hardcode tokens; load from env (`SONAR_URL` / `SONAR_TOKEN` is the common InfoWest convention; in the shared `~/.config/infowest/.env`, `SONAR_URL` is the full `/api/graphql` endpoint).

**Running queries in a session: use `scripts/sonar.py`**, not the curl above. The script loads the shared env file itself, so the session never sources or reads the secret file (secret-read guards block that anyway). It prints `data` as JSON, exits 1 with the errors on stderr when `errors[]` is non-empty (the silent-200 check below), refuses mutations without `--write`, and refuses to select CPNI, view history, the All Logs change history or stored secrets (`call_detail_records`, `access_logs`, `logs`, payment `token`s, `routing_number`, `password`, integration secrets: `SENSITIVE_FIELDS` in the script) without `--allow-sensitive`. Pass that flag only when the task needs those fields, and keep their values out of saved files. `--instance iw|ffh|dev` picks the tenant (default `$SONAR_DEFAULT_INSTANCE`, else `iw`; `--dev` is short for `--instance dev`).

```bash
python3 scripts/sonar.py '{ ticket_groups { entities { id name } } }'
python3 scripts/sonar.py -f query.graphql --vars '{"id": 12345}'
python3 scripts/sonar.py --instance ffh -f query.graphql --vars '{"id": 12345}'
python3 scripts/sonar.py --dev --write -f create_ticket.graphql --vars-file vars.json
```

**Testing writes**: use the dev instance (`SONAR_DEV_URL` / `SONAR_DEV_TOKEN`, see `references/reference-data.md`), never production. It is a separate, sparsely populated tenant, not a prod copy: stock status IDs (1 Lead, 2 Active, 3 Inactive, 4 Delinquent, 5 Pending Collections), its own services, job types and company, so look up IDs there instead of reusing prod's. Other staff use it occasionally: create clearly named throwaways (e.g. a `ZZ-TEST` prefix) rather than editing existing records. Cleanup is partial by design: delete uninvoiced debits (`deleteDebit`, input `{message}` required), payments, notes and tickets, then `archiveAccount` (refused until the balance is $0.00 or less). A serviceable address attached to an account can't be deleted, and a completed job can't be deleted, so those stay behind.

## Schema essentials

- **Int64Bit IDs**: every Sonar entity ID is the `Int64Bit` scalar. **Convert string sources to int** before passing as a variable (GraphQL responses return IDs as strings; webhook payloads carry them as JSON numbers, so code that handles both must not compare them as-is). Mutation argument shape: `$id: Int64Bit!`.
- **Relay-style wrapping**: list queries return `{<resource>: {entities: [...]}}` (e.g. `accounts.entities[0]`). Empty results are `entities: []` (an empty array, not null); read defensively.
- **Nested data needs explicit field selection**: requesting a relationship without sub-fields returns only an ID reference. Always select, e.g. `account_status { id name }`, `account_groups { entities { id name } }`.
- **Currency is in cents** on every monetary field (`4999` = $49.99). Divide by 100 for display.
- Other scalars: subnets are `SubnetScalar` (`"203.0.113.5/32"`), dates are `Datetime`.

### Phone numbers: raw 10-digit, not E.164

The InfoWest tenant stores phones as raw 10-digit strings (e.g. `4355551234`, verified across the tenant; `country` is always `'US'`). Normalize before feeding any system that expects E.164, and `.slice(-10)` / `[-10:]` inbound E.164 before searching Sonar. Copy-paste `toE164` helpers: `references/client-patterns.md`.

### Address fields

| Sonar field | Meaning | Example |
|-------------|---------|---------|
| `line1` / `line2` | Street / unit | `"123 Main St"` / `"Suite 200"` |
| `subdivision` | State or province, country-prefixed | `"US_UT"`, `"CA_AB"` — take the last `_` segment (`sd.split('_').pop()`), never strip a hardcoded `^US_` (`reference-data.md`) |
| `zip`, `county`, `country` | ZIP, county, country | mostly `'US'`, but non-US accounts exist (see `subdivision`) |

**Address types + MAILING auto-dup**: `addresses.entities` returns one entity per address with a `type` discriminator: the `AddressType` enum has only `PHYSICAL` and `MAILING`. When the customer hasn't explicitly differentiated, **Sonar auto-populates MAILING as a duplicate of PHYSICAL**, so MAILING is present on most accounts even for single-address residentials (~43K MAILING vs ~52K PHYSICAL account addresses, 2026-10). The API does not do this: an account created by `createAccount` without `mailing_address` has a PHYSICAL row only (verified on dev 2026-10-02), so code must not assume MAILING exists. They are written by different mutations: `updateServiceableAddress` for PHYSICAL, `updateMailingAddress` for MAILING (there is no `updateAddress`). To detect a truly distinct mailing address, compare `line1`+`zip` across the two.

### Custom field data

Read via `custom_field_data.entities` on any entity that supports them (Account, Contact, ...):

```graphql
custom_field_data {
  entities { value custom_field { id name } }
}
```

`custom_field.id` returns as a **string-encoded integer** (`"135"` not `135`) — compare loosely (`String(e.custom_field?.id) === '135'`). InfoWest tenant field IDs: `references/reference-data.md`. `BOOLEAN` fields take `"1"` / `"0"` (not `"true"`), a cleared box keeps a `"0"` row, and `value` can't be filtered server-side: `references/queries-operations.md`.

## Contact model: polymorphic ownership via `contactable_*` (NOT `account_id`)

A Sonar `Contact` has a polymorphic owner relation, not a direct `account_id` field. Querying `account_id` returns 200 + GraphQL error `"Cannot query field 'account_id' on type 'Contact'"`.

| Field | Type | Notes |
|---|---|---|
| `contactable_id` | `Int64Bit!` | Owner entity ID (e.g. the Account this contact belongs to) |
| `contactable_type` | `ContactableType!` enum | `Account`, `NetworkSite`, or `Vendor` |
| `contactable` | `ContactableInterface` | The owner record, accessed via inline fragments (`... on Account { ... }`) |
| `email_address`, `name`, `primary`, `role` | scalars | |
| `phone_numbers`, `custom_field_data` | connections | Nested `entities` |

When bulk-paginating contacts to join against an account-keyed store: filter `contactable_type == "Account"`, join on `contactable_id`. The InfoWest tenant has ~85K contacts; **~19% sit on archived accounts**, which blocks `updateContact` — see the mutations section.

```graphql
query ContactsPage($paginator: Paginator) {
  contacts(paginator: $paginator) {
    page_info { page records_per_page total_count }
    entities {
      id contactable_id contactable_type email_address primary
      custom_field_data { entities { value custom_field { id name } } }
    }
  }
}
```

**Archived accounts are hidden by default.** `accounts` excludes any account with `archived_at` set unless you pass `include_archived: true` (2026-10: 62K visible vs 78.5K with archived). Building the archived-account ID set for that skip list, or any full export, needs `accounts(include_archived: true, search: [{exists: ["archived_at"]}])`; without the flag the query returns zero archived rows and no error. A direct ID lookup is the exception: `accounts(id: N)` returns the account even when archived (verified 2026-10-02), so don't use it to test whether an account is archived; read `archived_at`.

The same hiding applies through the polymorphic owner: walking `contact.contactable` (e.g. from `phone_numbers`) to an archived account returns `contactable: null` with no error, while `contactable_type`/`contactable_id` stay populated. Tallies that read status off `contactable` silently lose archived accounts; bucket the nulls by `contactable_id` and confirm with `accounts(id:)` + `archived_at`.

## Core queries

### Account fetch (production shape)

Full account context — status, addresses, contacts with phones and custom fields:

```graphql
query GetAccount($search: [Search]) {
  accounts(search: $search) {
    entities {
      id
      name
      account_status_id
      account_type_id
      addresses {
        entities { type line1 line2 city subdivision zip }
      }
      contacts {
        entities {
          id name email_address primary
          phone_numbers { entities { number country } }
          custom_field_data {
            entities { value custom_field { id name } }
          }
        }
      }
    }
  }
}
```

Variables:

```json
{
  "search": [
    { "integer_fields": [{ "attribute": "id", "operator": "EQ", "search_value": 12345 }] }
  ]
}
```

### Account balance / delinquency (production shape)

This reproduces the three figures on the GUI account overview (verified against 20 accounts, 2026-10-01). All amounts are cents. Aggregation `value`s come back as numeric strings ("9091"), and a connection nested under an account returns `aggregations: []` rather than a `"0"` when no rows match (dev, 2026-09-28; IW, 2026-11-18; a root connection with no rows did return `"0"`), so read a missing value as zero:

| GUI figure | Computed as |
|---|---|
| **Balance Due** | SUM of `invoices.remaining_due` (invoiced, unpaid) |
| **Total Balance** | Balance Due + SUM of uninvoiced `debits.amount` + the taxes on those debits |
| **Available Credits** | SUM of `amount_remaining` on successful `payments` plus `discounts` (unapplied money). Shown separately: Total Balance does **not** net it out |

```graphql
query($id: Int64Bit!) {
  accounts(id: $id) {
    entities {
      id name account_type_id account_status_id next_bill_date is_delinquent
      account_groups { entities { id } }
      invoiced_due: invoices(aggregation: [{ aggregation_function: SUM, field_name: "remaining_due" }]) {
        aggregations { value }
      }
      uninvoiced: debits(invoice_id: null, paginator: { page: 1, records_per_page: 500 }) {
        page_info { total_pages }
        entities { amount tax_transactions { entities { amount } } }
      }
      unapplied_payments: payments(successful: true, aggregation: [{ aggregation_function: SUM, field_name: "amount_remaining" }]) {
        aggregations { value }
      }
      unapplied_discounts: discounts(aggregation: [{ aggregation_function: SUM, field_name: "amount_remaining" }]) {
        aggregations { value }
      }
    }
  }
}
```

- **Taxes on uninvoiced debits** can't be aggregated through `debits` (no dotted `field_name`). The root `tax_transactions` query does aggregate (`taxtransactionable_type: Debit`, `taxtransactionable_id`, SUM on `amount`; verified 2026-12-08), but only per debit, so it needs the debit IDs first. Sum `amount` plus nested `tax_transactions.amount` on the client, and page the debits if `total_pages > 1`. Summing debit `amount` alone, as older InfoWest integrations did, reads low on taxed services (e.g. $59.88 vs $76.76).
- **The GUI's own Total Balance undercounts** on accounts with more than 25 uninvoiced debits: it adds taxes only for the first page of 25 it displays (one account showed $1,124.45 where the full sum is $1,294.28). When the API total disagrees with the GUI on such an account, the API figure is the right one.
- `invoice_id: null` and `search: [{ unset_fields: ["invoice_id"] }]` select the same uninvoiced debits; the GUI uses the argument form.
- **Several aggregations on one connection come back in arbitrary order** (observed alphabetical by field, not request order). Read each result's `field`, or alias one connection per aggregation as above. Indexing `aggregations[0]` silently swaps the numbers.
- **Delinquency**: `is_delinquent` on the account equals "has an invoice with `delinquent: true`" (identical 321-account sets, 2026-10-01), so use the flag rather than a nested invoice query. Status 17 "Delinquent" is unused (0 accounts); delinquency is not a status. Label it **delinquent** in output, not "past due": the flag follows the tenant's delinquency settings, so a recently due invoice can be past due without being delinquent (InfoWest and FFH Accounting agreed this wording 2026-10-29; the MCP Gateway's Sonar tools use it too). Underline accounts (types 8/9) are the exception: the flag stays off on active ones that owe months, because Underline remits in bulk. Classify them by last Underline payment instead (`references/underline.md`).

More billing breakdowns, date-range/status search, and the running-balance ledger (`transactions`, where `amount` excludes tax and reversals rewrite earlier rows): `references/queries-accounts.md`.

### General search (multi-entity)

Use when you don't know the entity type. Returns mixed results; always check `__typename`:

```graphql
query($search: String!) {
  general_search(entities: ["Account", "Address", "Contact"], search: $search, paginator: { page: 1, records_per_page: 25 }) {
    page_info { total_count }
    entities {
      __typename id
      ... on Account { name account_status { name } }
      ... on Contact { name email_address contactable_type contactable_id }
      ... on Address { line1 city addressable_type addressable_id }
    }
  }
}
```

- `entities` is a **required `[String]!`**, not an enum: quote the names (`"Account"`; matching is case-insensitive, so `"ACCOUNT"` works too, but bare `ACCOUNT` is a type error). It can't be omitted, and `[]` errors. Other searchable types include `Ticket`, `PhoneNumber`, `Did`, `IpAssignment`, `Subnet`, `NetworkSite`; asking for a type the token's role can't read fails the whole call with "You do not have permission to view any of the searched types."
- Results come back wrapped in a connection (`general_search.entities`), paginated like any list query; `total_count` tops out at 10,000, so treat it as "many" rather than an exact count.
- `Contact` has no `account` field; walk `contactable_id`/`contactable_type` (see the contact model above).

Pattern: general_search to get the ID, then a targeted entity query for the fields you need.

Searching by street address: spelled-out directions ("East") miss accounts stored abbreviated ("E"), and a unit matches only in its stored form (`#68` vs `Unit 68`). Normalize the string first: `references/search-patterns.md`, "Address strings in `general_search`".

### Search by phone number

Root `phone_numbers` query, walking `contact.contactable` back to the Account:

```graphql
query searchPhoneNumbers($search: [Search!]) {
  phone_numbers(search: $search) {
    entities {
      id number
      contact {
        id name role
        contactable {
          ... on Account {
            id name
            account_status { name }
            addresses { entities { id line1 city subdivision zip type } }
            contacts { entities { name primary phone_numbers { entities { number } } } }
          }
        }
      }
    }
  }
}
```

Variables: `{"search": [{"string_fields": [{"attribute": "number", "search_value": "4355551234", "match": true}]}]}` — last 10 digits only (strip the `+1`); `match: true` keeps matching rows. Send the whole number: on `number`, `partial_matching` made no difference in a 2026-11-17 check (a 3-digit value returned only numbers equal to it, whether the flag was true, false or omitted).

The hit is a phone number on one **contact**: `contact.name` is whoever owns that number (a spouse, an employee, a property manager), not necessarily the account holder in `contactable.name`. Keep both when you report a match. The `contacts` selection on the Account is what gives you the account's phone list; without it, code that builds an account's phones from the Account fragment gets nothing.

### Advanced search (pointer)

Full shapes + worked examples in `references/search-patterns.md`:

| Capability | One-liner |
|---|---|
| `boolean_fields` | Flag filters: `{attribute: "complete", search_value: false}` |
| `unset_fields` / `exists` | Null-checks on relations (uninvoiced debits, active IP assignments) |
| Negated partial match | `match: false` + `partial_matching: true` EXCLUDES the substring |
| `date_fields` vs `datetime_fields` | `Date` columns (`activation_date`, `next_bill_date`) need `date_fields` with `YYYY-MM-DD`; `datetime_fields` is for `Datetime` columns (`created_at`, `scheduled_datetime`) |
| Exact identity lookup | `partial_matching` defaults to `true`; a whole email address with the default returned 0 hits on `ticket_recipients`. Set `partial_matching: false` for email/ID/exact lookups |
| Optional filter variables | `search: [$s]` with `$s` null crashes the query ("unexpected error"); declare `$s: [Search]` instead. Empty `reverse_relation_filters: []` returns 0 rows on jobs/users |
| `reverse_relation_filters` | Filter parents by conditions on related entities; dotted paths + stacking. THE tool for "accounts with a delinquent invoice" / "accounts with a VOICE service" |
| `sorter` | `sorter: [{attribute, direction: ASC\|DESC}]` |
| Result aliasing | Same connection twice with different filters (`invoiced_due:` vs `uninvoiced_due:`) |
| Aliased batching | N entity lookups in ONE POST (`account_1001: accounts(id: 1001) {...}`), ~50 per request; hard cap 100 per POST (100 fields per selection set) |

### Pagination

`paginator: { page: <int>, records_per_page: <int> }` on most list queries; response carries `page_info { page total_pages total_count records_per_page }`. **Omitting the paginator silently returns page 1 at 100 records**, not the full set, so a loop that never reads `total_pages` drops everything past row 100. Both paginator fields are `Int!`: declare variables as `$page: Int!, $limit: Int!` (a nullable `Int` variable is rejected). 1000/page works and cuts round-trips on bulk pulls; drop lower if a wide nested query times out.

## Core mutations

### Custom field write (production shape)

```graphql
mutation UpdateContactCustomField($id: Int64Bit!, $input: UpdateContactMutationInput!) {
  updateContact(id: $id, input: $input) {
    id
    custom_field_data { entities { value custom_field { id } } }
  }
}
```

Variables: `{"id": <contact_id_as_int>, "input": {"custom_field_data": [{"custom_field_id": <field_id>, "value": "..."}]}}`.

- `input.custom_field_data` is an array; multiple custom fields can be set in one mutation.
- **Idempotent**: same value is a no-op; different value overwrites. Safe to fire repeatedly.
- **RBAC**: requires `UPDATE_CONTACT` on the token user's role. Without it, Sonar returns HTTP 200 + `errors[]` + `data.updateContact: null` — see the silent-200 section. Verify after deploy by re-fetching the entity; a 200 response is not sufficient.

### updateContact is blocked on archived accounts

`updateContact` fails (200 + `errors[]`, standard silent pattern) when the contact's account has `archived_at` set:

```json
{
  "data": {"updateContact": null},
  "errors": [{
    "validation": {"id": ["The Contact (#123) is associated with an archived Account (#4567). Please unarchive the Account and try again."]},
    "message": "Your input failed validation. Please check and try again."
  }]
}
```

~19% of InfoWest contacts hit this. For bulk contact writes, pre-load the archived-account ID set and skip contacts whose `contactable_id` is in it — or expect and tolerate this exact validation error.

### Account status / groups

```graphql
mutation($account_id: Int64Bit!, $status_id: Int64Bit!) {
  updateAccount(id: $account_id, input: { account_status_id: $status_id }) {
    id account_status_id
  }
}
```

Status IDs: 1 Lead, 2 Active, 3 Inactive, 4 Hold, 5 Suspend, 17 Delinquent (unused: use `is_delinquent`), plus 15 more (`references/reference-data.md`). "Active customers" means `activates_account = true`: IDs 2, 12, 13, 16, 17, not just 2. Groups: `input: { account_group_ids: [1, 5, 12] }` (array of ints).

### Services

- **Add**: `addServiceToAccount(input: { account_id, service_id, quantity, prorate })` — input type `AddServiceToAccountMutationInput`.
- **Remove**: `deleteAccountService(id: $unique_service_id, input: { prorate })`. The ID is the `account_services` **relationship row ID**, NOT the service definition ID — a recurring source of wrong-service deletions.
- **One DATA service per account.** Additional services are disabled in the tenant (`system_setting { enable_additional_services }` is false on prod and dev), so adding a `type: DATA` service, or a package that contains one, **silently replaces** the account's existing DATA service: the old `account_services` row disappears, the new one gets a new ID, no error, and no credit is issued. Any stored `account_services` ID for the old plan is dead afterwards; re-read `account_services` after a plan change. `additional_service_action: ADD_ADDITIONAL` fails validation ("Additional services are not enabled in system settings"). Verified on dev 2026-10-02.
- **Charges**: `addServiceToAccount` with `prorate: false` creates no debit; `addPackageToAccount` without `prorate` debited the full cycle immediately (uninvoiced until the next bill run).

Full shapes + packages/inventory: `references/mutations-entities.md`.

### Notes

`createNote(input: { noteable_id, noteable_type: Account, message, priority })`. Priority is the `NotePriority` enum: `NORMAL` / `STICKY` / `STICKY_WITH_CONFIRMATION` (there is no LOW/HIGH). `noteable_type` covers Account, Contact, Job, NetworkSite and many config types, but **not Ticket**; tickets carry replies instead.

### Tickets: untrusted text becomes live HTML

Sonar decodes entities in a ticket `description` or comment `body` before sanitising, so HTML-escaping web-form text is not enough: escaped tags come back as live markup. Neutralise `<` `>` first (`references/mutations-operations.md`, "Untrusted text").

### createJob validation errors are branch-worthy

`createJob` returns distinct, stable `errors[].message` / `errors[].validation` strings for overlap conflicts, no-availability, and bad IDs — branch on them rather than treating them as generic failure. Mapping table: `references/queries-scheduling.md`. "No availability" is usually not about the clock: availabilities are bound to job types, so a tech who is free all day still has no slots for a job type their availability doesn't list. Completed jobs are frozen: `updateJob`, `completeJob` and `deleteJob` all reject them.

### Account creation / payments / contracts

createAccount + primary_contact signup sequence, createPayment, createCreditCard + autopay, contracts, one-time transactions, `updateAccountBillingParameter`: `references/mutations-accounts.md`.

## Error handling: the silent-200 pattern (CRITICAL)

**Sonar's GraphQL endpoint returns HTTP 200 for application-level failures** — RBAC denials, validation errors, partial successes:

```json
{
  "data": { "<mutation>": null },
  "errors": [
    {
      "message": "Insufficient authorization to access resource.",
      "permissions": "You need the permission \"UPDATE_CONTACT\" in order to perform this action."
    }
  ]
}
```

Any client that only checks the HTTP status will report success while the mutation silently no-ops. This has bitten production integrations: a custom-field write-back ran "green" for days while writing nothing, because the token's role lacked `UPDATE_CONTACT`. Diagnosis required re-fetching the entity.

**Rule: check `errors[]` before touching `data`, on every response.** Then pick a disposition per call site:

| Disposition | When |
|---|---|
| Raise/throw on `errors[]` non-empty | Reads and critical-path mutations — a silent empty response makes everything downstream no-op; you want a loud failure, not green nothing |
| Log `errors[]` and continue | Best-effort writes with a real expected-failure rate (e.g. contact writes that hit the ~19% archived-account block) — throwing would gate legitimate downstream work; set a flag for observability |

**Detection during dev**: after any mutation, **re-fetch the affected entity** and confirm the write landed. Never trust the HTTP status alone. Re-fetch by ID: search results and nested lists (a new account in a name search, a new IP under `subnet.ip_assignments`) can lag a moment behind a write, but `entity(id:)` reads are immediate.

**The exception is a bare HTTP 500.** An unknown field inside an *inline* input literal (e.g. `search: [{ missing: [...] }]`) returns HTTP 500 with no body to explain it, on prod and dev alike. The same mistake passed through a variable (`$search: Search`) comes back as a normal 200 with `Field "missing" is not defined by type Search.` So when a query 500s, move the input into variables to see the error.

### RBAC permissions cheat sheet

Verify on the role attached to the API token's user (Sonar UI: System > Security & Compliance > Roles):

| Operation | Permission |
|-----------|-----------|
| Read account/contact data | `READ_ACCOUNT` (there is no `READ_CONTACT` permission) |
| Write contact custom fields | `UPDATE_CONTACT` |
| Read custom fields | `READ_CUSTOM_FIELD` (the `custom_fields` root still answered without it on 2026-10-30; see below) |
| Invoices, debits, credits, payments | `READ_ACCOUNT_TRANSACTIONS` |
| Card / bank payment methods | `READ_PAYMENT_METHOD` |

Missing permissions surface as HTTP 200 + `errors[]`, not 401/403.

Permissions are granular, not per module: the `Permission` enum has 537 values (`{ __type(name: "Permission") { enumValues { name } } }`), and sensitive reads have their own, such as `READ_ACCESS_LOG` (who viewed a record), `READ_CALL_DETAIL_RECORD`, `READ_ALL_LOGS` and `READ_RADIUS_ACCOUNT`. A least-privilege integration role can leave out `READ_ACCOUNT_TRANSACTIONS`, `READ_PAYMENT_METHOD`, `READ_CALL_DETAIL_RECORD` and `READ_RADIUS_ACCOUNT`, and Sonar refuses those reads (role check on infowest-dev, 2026-10-30, devops/iw-mcp#56 note 14204). Not every permission gates its query, though: the same role answered the `access_logs`, `logs` and `custom_fields` root queries without `READ_ACCESS_LOG`, `READ_ALL_LOGS` or `READ_CUSTOM_FIELD`. A follow-up count against an admin's view found all three ungated, and `custom_field_data` readable without `READ_CUSTOM_FIELD` (note 14257), so no role hides view history, logs or custom field values such as the security Q&A; keep them out of the selection set. There are still no field-level limits within a type.

### Common errors

| Error message | Cause | Solution |
|---------------|-------|----------|
| `Field 'X' not found on type 'Y'` | Invalid field name | Check schema via introspection or the references files |
| `Argument 'X' of required type 'Y!' was not provided` | Missing required variable | Add it to `variables` |
| `Variable '$X' expected value of type 'Int64Bit!' but got: "abc"` | Non-numeric ID value | Convert the source value to int before passing |
| `Unauthorized` | Invalid or expired token | Regenerate API token in Sonar |
| `Insufficient authorization... permission "X"` | Role lacks the operation's permission | Grant it on the role (returns as HTTP 200 — see above) |
| `Rate limit exceeded` | Too many requests | Add delays between requests |

## Webhook payload shapes

A Sonar webhook body has four top-level keys: `event` (e.g. `account.created`, `contact.updated`, `phonenumber.updated`, `address.deleted`), `object_id` (the entity's ID, a number, present on every event including deletes), `current`, and `original`:

| Event family | `body.current` | `body.original` |
|---|---|---|
| `*.created` | new entity payload | absent |
| `*.updated` | new state | prior state |
| `*.deleted` | absent | last state before delete |

**Pattern**: key on `body.object_id`; read fields from `body.current ?? body.original`. Payloads are the flat database row (`job_type_id`, `contact_id`, `addressable_id`, ...), not the GraphQL shape: no nested relations, and IDs are numbers.

For `address.*` events: `body.current.id` is the address ID; `addressable_id` / `addressable_type` identify the entity the address attaches to (`"Account"` / `"Contact"` / `"CreditCard"` / ...).

- **`addressable_id` / `addressable_type` can be null** on `address.created` and `address.updated`: that is a serviceable address not attached to anything. Some get linked moments later (a follow-up `address.updated` carries the linkage); many never do. Gate on `addressable_type` AND `addressable_id` non-null.
- **`account.did.*` sub-events** are about a related entity, not the account; `body.current.id` may be absent. Gate on its presence.
- Sonar emits ONE address webhook per event; to see both PHYSICAL and MAILING, fetch the full account via GraphQL.

### Subscription noise

Broad subscriptions commonly produce **70%+ wasted deliveries** (measured in production before filtering). Even with attach/detach off, a CRM-sync endpoint subscribed to Account/Contact/Address/PhoneNumber/Job create-update-delete logged ~32.5K deliveries in 5.5 months (2026-04 to 2026-10), and 90% of them were `account.updated`:

| Event | Why noisy | What to do |
|---|---|---|
| `account.updated` on billing runs | Bill day floods it: 27K+ events in one day (2026-10-01), nearly all changing only `next_bill_date` (the ~3 AM local billing run) or `next_recurring_charge_amount` (recalculated through the day). Real edits (`account_status_id`, `name`, `activation_date`, `is_delinquent`) were ~2% of a 1,500-event sample | Diff `current` vs `original` and drop events whose only changes are `next_bill_date` / `next_recurring_charge_amount` / `updated_at` |
| `*.attached` / `*.detached` | Relation events (MessageCategory↔Contact, GeoTaxZone↔Account, User↔Job). The parent's `*.updated` already carries any state worth syncing. `contact.attached` fires 4x per new contact | **Disable in Sonar** |
| `address.*` for `addressable_type != Account` | CreditCard and BankAccount MAILING addresses fire created+deleted pairs on every payment-method change (most `address.created`/`address.deleted` traffic) | Disable if you only mirror Account addresses |
| `account.did.*` | Related-entity events, often no `body.current.id` | Filter on ID presence |
| Non-install `job.*` | Fires for every `job_type_id` (transfers, repairs, plan changes) | Filter by `job_type_id` |
| `account.updated` flapping | 3-5 events in seconds during onboarding as fields settle | Receiver-side debounce (30-sec dedupe key on `current.id`) if volume warrants |

**Guidance**: subscribe `*.created`/`*.updated`/`*.deleted` for mirrored entities; never subscribe `*.attached`/`*.detached`; skip standalone `address.*` events if you already re-fetch the account on every `account.*` event.

### Managing and debugging webhooks through the API

Endpoints, subscriptions and the full delivery log are GraphQL objects (GUI: Settings → Integrations → Webhook Endpoints):

```graphql
query {
  webhook_endpoints { entities { id name enabled endpoint
    webhook_endpoint_events { entities { id model event } } } }
}
```

```graphql
query($event_id: Int64Bit!) {
  webhook_endpoint_event_dispatches(
    webhook_endpoint_event_id: $event_id, last_status: FAIL,
    paginator: { page: 1, records_per_page: 50 },
    sorter: [{ attribute: "id", direction: DESC }]
  ) {
    page_info { total_count }
    entities { id created_at last_attempted_at last_status test payload
      webhook_endpoint_event_dispatch_attempts { entities { status response_code response response_at } } }
  }
}
```

- A subscription is one `(model, event)` row; dispatches hang off the subscription, so filter by `webhook_endpoint_event_id` (there is no endpoint filter on dispatches). `last_status` is `PENDING` / `SUCCESS` / `FAIL`; `payload` is the exact JSON body sent, as text. Counting dispatches per subscription (`page_info.total_count`) is the quickest way to see which events dominate an endpoint's traffic.
- The GUI's Event History shows only event name, timestamps and the test flag. Payloads, statuses and response codes come from the API.
- Permissions: `READ_WEBHOOK_ENDPOINT` for endpoints, `READ_WEBHOOK_ENDPOINT_EVENT` for subscriptions and dispatches. Payloads hold full customer rows, so treat dispatch reads like account reads.
- `webhook_model_events { entities { model events } }` lists what can be subscribed: 286 models, each with `CREATED UPDATED DELETED ATTACHED DETACHED`, plus `DID_ASSIGNED` / `DID_UNASSIGNED` on `Account` only. It needs no webhook permission.
- Writes: `createWebhookEndpoint(input: { name, endpoint, enabled, model_events: [{ model, event }] })` (`endpoint` must be `https://`), `updateWebhookEndpoint(id, input)`, `createWebhookEndpointEvent(input: { webhook_endpoint_id, model, event })` / `deleteWebhookEndpointEvent(id)` for a single subscription, `deleteWebhookEndpoint(id)` (removes its subscriptions too), and `generateTestWebhook(id)` → `{ success status_code response }`. Verified on dev 2026-10-02:
  - **`updateWebhookEndpoint`'s `model_events` replaces the whole set.** Pairs you list again keep their subscription IDs, unlisted ones are deleted, and new ones are added. Leaving `model_events` out leaves subscriptions alone, so a name, URL or `enabled` change is safe. **An empty list `[]` is a silent no-op**, not a clear: remove subscriptions one by one with `deleteWebhookEndpointEvent`. To add one event without risking the rest, use `createWebhookEndpointEvent`.
  - `createWebhookEndpointEvent` doesn't deduplicate: a pair that already exists gets a second subscription. A full `updateWebhookEndpoint` listing the pair once collapses the copies.
  - The model name is validated ("This model is not configured to fire webhooks"), but the **model/event combination isn't**: the API stores pairs like `Contact:DID_ASSIGNED` that never fire and that the GUI doesn't show. Check pairs against `webhook_model_events` before writing.
  - `generateTestWebhook` against an unreachable host fails with a GraphQL error (`Cannot return null for non-nullable field "WebhookTestResponse.status_code"`) instead of returning `success: false`. Treat that error as "endpoint unreachable". These are production integrations: change them only with the endpoint owner's go-ahead.

## Non-GraphQL surface: REST file upload and v1 invoice PDFs

Sonar's REST endpoints in production use. File attachment:

```
POST https://infowest.sonar.software/api/files
Authorization: Bearer <same token as GraphQL>
Content-Type: multipart/form-data, field name "files[]"
```

Response: `files[0].{stored, id, failure_message}`. After upload, link the file to an entity via the file-assignment mutation (this is how signed contract PDFs get attached).

**Invoice PDFs have no GraphQL equivalent.** They come from the legacy v1 REST API, `GET /api/v1/accounts/{account_id}/invoices/{invoice_id}/pdf` (base64 in the JSON body), which answers the v2 bearer token with 401. It takes HTTP Basic auth as a separate v1 API user, so an integration that needs PDFs carries those credentials alongside the token (dev, 2026-09-28; the iwportal rebuild does this).

## SonarPay is a different API (Payrix)

SonarPay is white-labelled Payrix, not part of Sonar's GraphQL: a Sonar token won't work and `users` won't list SonarPay logins. It is Payrix REST at `https://api.payrix.com` (sandbox `https://test-api.payrix.com`), authenticated with an `APIKEY` header from its own API account. Traps when reading it, e.g. `GET /logins`:

- Pages default to 30 records (100 max). An earlier InfoWest PHP integration read only page 1 and silently dropped every login past the 30th; page to the end, ideally by ID (`search: id[sort]=asc&id[greater]=<last id>`).
- `roles` / `effectiveRoles` are bitmasks (sums of powers of two, per Payrix's published role table); `effectiveRoles` includes inherited roles.
- What the key can see follows its API account's **division**, not its roles: an account below the top division silently misses logins elsewhere. Cross-check the count against the SonarPay portal.

The access-review app's `connectors/sonarpay.py` is a working reference (role table, paging, status mapping).

## Rate limits & performance

- Start narrow, expand: `general_search` for the ID, then a targeted query.
- Only request the fields you need; always paginate; cache reference data (statuses, types, groups, custom-field definitions).
- Rate limit: 5000 requests per fixed one-minute window per token (verified 2026-10-01). Every response carries `x-ratelimit-limit` / `x-ratelimit-remaining`; read the header instead of hard-coding a sleep. Request count is rarely the bottleneck. Query cost is: keep pages at 100–1000 records (smaller for wide nested selections) and ≤5 concurrent requests, since this is the production billing system staff are using. What happens on exceeding the limit (429 vs a silent-200 error) is unverified; the client in `references/client-patterns.md` retries 429s. Sonar's docs (docs.sonar.expert, "GraphQL Rate Limiting Overview") describe a much lower 400 requests per minute per user, counting GUI and API use together, with an over-limit body of `{"error": "Request limit of 400/min reached."}` (no HTTP status given). The page also says Sonar is "temporarily pausing" that plan (read 2026-11-18). If that is switched on, a token on a staff member's own login would share the budget with their browser, so run integrations as a dedicated API user.
- Max query depth is 11 nested selection levels (verified 2026-10-02, prod and dev). Deeper queries fail whole with `Max query depth should be 11 but got N.` (silent-200 `errors[]`), so split deep account → service → relation chains into a second query. Standard introspection (graphql-core's `get_introspection_query`, GraphiQL, codegen tools) nests to 13 and is rejected; trim its `ofType` chain to four levels to dump the schema.
- Prefer aliased batching (~50 lookups per POST) over 50 sequential requests — `references/search-patterns.md`.

## Existing InfoWest integrations (don't duplicate)

Sonar is already wired into several InfoWest systems. Before building a new integration, check whether one of these already does the job or should be extended instead:

| System | Sonar usage |
|---|---|
| AMS (iw-ams) | Broadest PHP integration: accounts, billing, services/packages, jobs, inventory, IP/subnets, network sites, DIDs, custom fields; inbound webhook receiver |
| Self-service portal | Signup/provisioning: createAccount + primary_contact, payments, contracts, install tickets |
| Scheduler | Technician availability, createJob, job webhooks |
| n8n workflows | Website intake tickets, nightly SDI staging pull (`sonar-sdi-sync`), ad-conversion stage sync and ad-audience customer lists, `Sonar-Bulk-Import`, `sonar-bdc-export`, nightly status history (IW + FFH) with a monthly churn report, FFH weekly delinquency snapshot, iwbot account lookup, and two Sonar webhook receivers (`Sonar Job Created Webhook`, `Updated:Sonar_EmailWebhook`). Only the webhook-driven Sonar→GoHighLevel sync is retired (all GHL workflows inactive as of 2026-11). No Sonar↔Pipedrive sync is live yet; the planned one polls Sonar on a schedule rather than using webhooks (pipedrive-api `isp-crm-playbook.md` §5.2) |
| access-review | Read-only quarterly user access review: Sonar staff `users` + roles, SonarPay (Payrix) logins |
| Customer portal rebuild (iwportal) | v2 replacement for Sonar's legacy customer portal: login via `validate_credential`, balance and ledger, invoices (PDFs through v1), saved cards and bank accounts, payments keyed by `payment_tracker_id`, public tickets. Its `resources/sonar/operations/` are schema-validated, and `docs/sonar/` records dev and production checks of ledger, payment and ticket behavior |

If you're touching one of those systems, its own repo/docs are authoritative; this skill covers the API itself.
