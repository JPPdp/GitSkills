# Sonar Entity Queries - Contacts, Addresses, Services

Queries for account-related entities: contacts, addresses, services, tickets, and call logs. Each query includes raw GraphQL and a variables JSON example.

---

## Schema Gotchas (general, apply beyond this file's queries)

- **List/collection fields are GraphQL Connections — select `<field> { entities { ... } }`, never `<field> { ... }` directly.** Applies to NESTED collection fields, not just top-level roots (`accounts`/`contacts`). Example: `Account.contacts` is a `ContactConnection`, so a query/mutation return needs `contacts { entities { id } }` — `contacts { id }` errors. Same shape used throughout this file (`phone_numbers { entities {...} }`, `email_categories { entities {...} }`).
- The `contacts`/`accounts` free-text search arg is **`general_search`** (NOT `general_search_string`).
- `sorter` takes a **bare enum** for direction — `direction: DESC` (not the string `"DESC"`).
- **`Account.next_recurring_charge_amount`** is a real, direct `Int` field on `Account` (cents) — no nested path, no guessing required. Confirmed live 2026-07-22. Divide by 100 for a 2-decimal dollar string (e.g. `"78.00"`).
- **Mid-pagination `page_info.total_count` drift = a concurrent account mutation happened during your pull, not a bug in your query.** If you're accumulating a full-corpus pull across many pages and `total_count` changes value between pages, that means an account was created/archived WHILE you were paginating — the corpus you're assembling is neither "as of page 1" nor "as of the last page," it's an inconsistent hybrid. **Abort and retry** rather than silently accepting a partial/inconsistent snapshot; this is expected to happen occasionally on any full-corpus pull against a live, actively-changing Sonar instance, and is rarer during low-activity hours. Verified in production (Sonar to SDI location-database sync): `total_count` changed 61,319 -> 61,320 at page 20 of 123; a three-way-equality accumulator caught it and aborted fail-closed, staging untouched, simple re-run succeeded next.
- **`ServiceMetadataValue.service_metadatum` is SINGULAR** (not `service_metadata`) — matches the `AccountVoiceServiceDetail.voice_service_generic_parameter` naming convention (also singular; see "Get VOIP Line Counts" in `references/queries-operations.md`). Sonar's schema consistently singularizes the "what this value/row is FOR" reference field even when the containing type itself is plural/connection-shaped.

---

## Get All Contacts

Retrieve all contacts associated with an account (not just primary). Includes phone numbers and email categories.

### GraphQL Query

```graphql
query($account_id: Int64Bit) {
  contacts(contactable_type: Account, contactable_id: $account_id) {
    entities {
      id
      name
      role
      email_address
      marketing_opt_in
      email_categories { entities { id } }
      phone_numbers {
        entities { id number extension phone_number_type_id country sms_opt_in }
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

### Response Path

```
data.contacts.entities
```

### Notes

- `role` is free text, empty on nearly every InfoWest contact: don't branch on it; use `primary: true` for the main contact (`reference-data.md`, Contact Roles)
- Phone type IDs: 1=Work, 2=Home, 3=Fax, 4=Mobile
- Check `sms_opt_in` before sending SMS. Only Mobile (4) numbers carry it: the GUI shows the checkbox on Mobile rows only, and no Work/Home/Fax number was opted in (2026-10), so count opt-in coverage against Mobile numbers, not all numbers.
- **`marketing_opt_in`** (Contact boolean) is the GUI's "Marketing Communication Opt-in", whole-contact consent for third-party marketing integrations (e.g. Calix Engagement Cloud). Set it with `updateContact(id, input: { marketing_opt_in: true })`. It is effectively unused: 12 of ~87K contacts were opted in (2026-10), mostly test and hand-picked accounts, so don't treat it as a consent source for campaigns without confirming how it gets populated.
- **`PhoneNumber` has NO `type` field.** Selecting `type` errors the whole query (`Cannot query field "type" on type "PhoneNumber"`). Use `phone_number_type { name }` (object) and/or `phone_number_type_id` (Int64Bit) instead. Verified live 2026-07-22.

---

## Get Physical Address

Retrieve the physical/service address for an account.

### GraphQL Query

```graphql
query($account_id: Int64Bit) {
  addresses(addressable_type: Account, addressable_id: $account_id, type: PHYSICAL) {
    entities {
      id type line1 line2 city county subdivision zip country latitude longitude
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

### Response Path

```
data.addresses.entities[0]
```

### Notes

- Physical address is the service location
- `subdivision` format: `CC_RR` (country-code underscore region-code) for **every** country, not
  just the US -- `US_UT`, `US_NV`, but also `CA_AB` (Canada/Alberta), `CH_AR`, etc. **Strip the
  country prefix generically** (take the last underscore-joined segment), never with a
  US-specific `^US_` regex -- a live sync pull surfaced real Canadian/other-country
  accounts whose full 5-char subdivision (`CA_AB`) overflowed a `character(2)` state column when
  only `US_` was stripped. `sd.split('_').pop()` (bare/no-underscore values pass through
  unchanged) is the correct pattern; verified live 2026-07-27.

---

## Get All Addresses

Retrieve all addresses for an account (Physical, Mailing, Billing).

### GraphQL Query

```graphql
query($account_id: Int64Bit) {
  addresses(addressable_type: Account, addressable_id: $account_id) {
    entities {
      id type line1 line2 city county subdivision zip country latitude longitude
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

### Response Path

```
data.addresses.entities
```

---

## Validate Address

Validate and standardize an address using Sonar's address validator.

### GraphQL Query

```graphql
query($line1: String!, $city: String, $subdivision: String, $zip: String, $country: Country!) {
  validate_address(line1: $line1, city: $city, subdivision: $subdivision, zip: $zip, country: $country) {
    line1 line2 city subdivision zip country latitude longitude
  }
}
```

The address parts are top-level arguments (`line1` and `country` required; `line2`, `latitude`, `longitude` optional), not a single input object.

### Variables

```json
{
  "line1": "123 Main St",
  "city": "St. George",
  "subdivision": "US_UT",
  "zip": "84770",
  "country": "US"
}
```

### Response Path

```
data.validate_address
```

### Notes

- Returns standardized address with geocoded coordinates
- Use before creating serviceable addresses
- Returns null if address cannot be validated

---

## Search Address by Exact Components (dedup check)

Find an existing address before creating one — exact match on all components. Do this before calling `createServiceableAddress`.

### GraphQL Query

```graphql
query($line1: String!, $city: String!, $subdivision: String!, $zip: String!) {
  addresses(search: { string_fields: [
    { attribute: "line1", match: true, partial_matching: false, search_value: $line1 }
    { attribute: "city", match: true, partial_matching: false, search_value: $city }
    { attribute: "subdivision", match: true, partial_matching: false, search_value: $subdivision }
    { attribute: "zip", match: true, partial_matching: false, search_value: $zip }
  ]}) {
    entities { id line1 serviceable addressable_type }
  }
}
```

### Notes

- `subdivision` must be the ISO form (`US_UT`).
- `serviceable` (boolean) marks an address as a serviceable location; `addressable_type` tells you if it's already attached to an Account.
- If you skip the check, `createServiceableAddress` on a duplicate returns 200 + `errors[]` whose message identifies the existing address — parse `errors[0].message` to recover the ID. Checking first is cleaner.

---

## Get Billing Default for Address

Sonar attaches a `billing_default` to serviceable addresses — the price book (services, packages, anchor subsidies) for that location. This is how per-address plan pricing is quoted.

### GraphQL Query

```graphql
query($id: Int64Bit!) {
  addresses(search: { integer_fields: [{ attribute: "id", operator: EQ, search_value: $id }] }) {
    entities {
      id latitude longitude city
      billing_default {
        billing_services {
          entities {
            id
            price
            anchor_subsidy
            service {
              id name amount application type
              data_service_detail {
                download_speed_kilobits_per_second
                upload_speed_kilobits_per_second
              }
            }
          }
        }
      }
      anchor_address { id }
    }
  }
}
```

### Notes

- `billing_services[].price` overrides the service's base `amount`; `anchor_subsidy` is the MDU/anchor discount amount.
- `anchor_address { id }` non-null means this address is LINKED to an anchor (MDU/bulk) address.
- Anchor-side query: `addresses(is_anchor: true, paginator: {...}) { entities { id line1 addressable { ... on Account { name } } } }` lists all anchor addresses.
- Anchor addresses, not parent/child accounts, are how InfoWest marks HOA/MDU units: each unit is its own serviceable address with `anchor_address_id` set, held by its own account. `parent_account_id` / `child_accounts` exist but are mostly multi-location businesses; only a few HOA properties use them.
- **One account per address.** A serviceable address belongs to at most one entity (`addressable_type` / `addressable_id`). When a new account's address is already held (a mover, a new resident, a re-signup), create the account **without** a serviceable address and link the address afterwards (staff release it from the old account first). This is what the self-service signup and Sales' takeover process do; don't try to attach a held address in `createAccount`.
- **Legacy duplicates.** The Sonar v1→v2 import kept multiple accounts at one physical address by putting arbitrary text, often the holder's own account ID, in `line2`. An exact address match misses these: normalize street + ZIP and ignore a `line2` that is just a number/account ID when checking whether a physical address is occupied.
- Related mutations: `createServiceableAddress` accepts `anchor_address_id` (create a linked unit) and `updateServiceableAddress` can set it; `updateAccount` with `input: { unset_serviceable_address_id: true }` detaches an account from its serviceable address.

---

## Serviceable Address Inventory & Lifecycle

Sonar's location list (GUI: Map, plus the account overview's serviceable / future / previous addresses). Tenant profile, 2026-10-01: 239K addresses in total, of which 74,124 are `serviceable: true` (every one `PHYSICAL`). 52,097 are attached to an account and 22,027 are unattached.

### GraphQL Query: unattached serviceable addresses with their last occupant

```graphql
query($page: Int!) {
  addresses(
    serviceable: true,
    search: [{ unset_fields: ["addressable_id"] }],
    paginator: { page: $page, records_per_page: 500 }
  ) {
    page_info { total_pages total_count }
    entities {
      id line1 line2 city subdivision zip latitude longitude fips census_year
      address_status { id name }
      anchor_address_id
      serviceable_address_account_assignment_histories(
        sorter: [{ attribute: "start_date", direction: DESC }],
        paginator: { page: 1, records_per_page: 1 }
      ) { entities { account_id start_date end_date } }
    }
  }
}
```

### Notes

- **Closing an account usually releases its serviceable address.** Only ~15% of Inactive (status 3) accounts still hold one (4,250 of 27,677), against 25,645 of 25,647 Active accounts. The release is recorded in `serviceable_address_account_assignment_histories`: a row per (account, address) with `start_date` / `end_date`, where an open row (`end_date` null) is the current assignment (52,097 open rows, matching the attached count exactly). To find where a closed customer lived, read the history; `account.addresses` no longer returns it. A closed row whose address is attached elsewhere is a move-in by a new customer. To find recent ones, query the history at the root, `serviceable_address_account_assignment_histories(paginator: { page: 1, records_per_page: 1000 }, search: [{ date_fields: [{ attribute: "end_date", operator: GTE, search_value: "<YYYY-MM-DD>" }] }]) { entities { address_id account_id start_date end_date address { addressable_id } } }`, and keep rows whose `address.addressable_id` is set and differs from `account_id`. The root field also takes `account_id:` for one account's addresses.
- **"Unattached serviceable" mostly means former customers, not passings.** 487 of 500 sampled had a prior assignment. Sonar is not the BSL/passings source; that is SDI and the FCC fabric. Don't count unattached Sonar addresses as homes passed.
- `serviceable_address_account_assignment_futures` (scheduled move-ins, `target_date`) is supported but unused: 0 rows.
- BDC-type fields: `fips` is filled on all but a few dozen serviceable addresses, and `census_year` is 2020. `fips_source` (`SONAR`/`FCC`/`MIGRATION`/`OTHER`) is null on most. `attainable_download_speed` / `attainable_upload_speed` are almost never set (~100 addresses), so don't build speed reporting on them.
- `address_status` is an InfoWest install-readiness pipeline (pre-wired, drop needed, remote-activation ready...). Nearly every address sits in `1 Default`, so a status is only meaningful when it's set to something else. IDs are in `reference-data.md`.
- **`address_lists` is not about street addresses.** Those rows are network address lists keyed to services/statuses (e.g. a per-plan firewall list), unrelated to locations. `network_site_serviceable_address_lists` (which addresses a tower/site covers) needs `READ_NETWORK_SITE_SERVICEABLE_ADDRESS_LIST`.

---

## Get All Services (Master List)

Retrieve the master list of available services with pagination.

### GraphQL Query

```graphql
query($page: Int!, $limit: Int!) {
  services(paginator: { page: $page, records_per_page: $limit }) {
    page_info { page total_pages total_count records_per_page }
    entities { id name amount type enabled }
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
data.services.entities       // Service list
data.services.page_info      // Pagination metadata
```

### Notes

- `amount` is in cents (divide by 100 for dollars)
- Filter by `enabled: true` in production

---

## Get Service Details

Retrieve full service configuration including data_service_detail and voice_service_detail.

### GraphQL Query

```graphql
query($service_id: Int64Bit) {
  services(id: $service_id) {
    entities {
      id enabled name type application amount general_ledger_code_id
      data_service_detail {
        billing_frequency
        download_speed_kilobits_per_second
        upload_speed_kilobits_per_second
        technology_code
        usage_based_billing_policy_id
      }
      voice_service_detail {
        billing_frequency
        unlimited_local_minutes
        unlimited_long_distance_minutes
        local_minutes
        cost_per_minute_local_in_thousandths
        long_distance_minutes
        cost_per_minute_long_distance_in_thousandths
      }
      account_groups { entities { id } }
    }
  }
}
```

### Variables

```json
{
  "service_id": 5678
}
```

### Response Path

```
data.services.entities[0]
```

### Notes

- Only one detail type populated based on service type
- Technology codes (FCC): 50=Fiber, 70=Fixed Wireless, 60=Satellite
- Speeds in kilobits/second; costs in thousandths of a cent

---

## Get VOIP Line Counts (account_voice_service_details)

**Sonar is the billing source of truth for VOIP line counts — do NOT count
`account_voice_service_details` rows to get a "number of lines."** Those
rows are per-CONFIG-PARAMETER (one per billable parameter type: `LINES`,
`PBX_SEATS`, `OTHER`, etc.), not one row per voice line. The correct line
count is the `quantity` field on the specific detail row whose
`voice_service_generic_parameter.type === 'LINES'`.

### GraphQL Query (per-account, via `account_services`)

```graphql
query($account_id: Int64Bit) {
  accounts(id: $account_id) {
    entities {
      account_services {
        entities {
          quantity
          account_voice_service_details {
            entities {
              quantity
              voice_service_generic_parameter { type }
            }
          }
          service { name type }
        }
      }
    }
  }
}
```

### Response Path

```
data.accounts.entities[0].account_services.entities[]
```

### Line-count derivation (confirmed live, real account, 2026-07-27)

For each `account_service` where `service.type === 'VOICE'`:
1. Filter `account_voice_service_details.entities` to rows where
   `voice_service_generic_parameter.type === 'LINES'`.
2. Sum those rows' `quantity`.
3. **If there are ZERO `LINES`-typed detail rows** (the common residential
   single-line pattern — no per-parameter breakdown exists for a simple
   account), fall back to the `account_service`'s own `quantity`.
4. Sum across every VOICE-type `account_service` on the account.

**Worked example** (confirmed against an operator-produced
report AND a live GraphQL probe of the same account): three
`account_voice_service_details` rows exist —
`{quantity: 12, voice_service_generic_parameter: {type: 'LINES'}}`,
`{quantity: 92, type: 'PBX_SEATS'}`, `{quantity: 79, type: 'OTHER'}` — and
the report's line count is **exactly 12**, the LINES row's `quantity`. It
is NOT the row count (3, the mistake a naive `.entities.length` count
makes) and NOT the parent `account_service.quantity` alone (would miss
this account's real value entirely).

### Notes

- `voice_service_generic_parameter` is SINGULAR (matches
  `ServiceMetadataValue.service_metadatum`'s naming convention — Sonar
  consistently singularizes the "what this value is FOR" reference field).
- Verified in production (Sonar-to-SDI sync workflow's line-count extraction logic, v1.6.0).

---

## Get Tickets for Account

Retrieve tickets with replies and categories.

### GraphQL Query

```graphql
query($account_id: Int64Bit, $page: Int!, $limit: Int!) {
  tickets(
    ticketable_type: Account
    ticketable_id: $account_id
    paginator: { page: $page, records_per_page: $limit }
  ) {
    entities {
      id subject ticket_group_id user_id due_date priority status
      closed_by_user_id closed_at created_at
      ticket_recipients { entities { email_address } }
      ticket_categories { entities { id } }
      parent_ticket_id
      child_tickets { entities { id } }
      ticket_replies(
        sorter: { attribute: "created_at", direction: DESC }
        paginator: { page: 1, records_per_page: 1 }
      ) {
        entities { incoming }
      }
    }
    page_info { page total_pages total_count }
  }
}
```

### Variables

```json
{
  "account_id": 1234,
  "page": 1,
  "limit": 25
}
```

### Response Path

```
data.tickets.entities
```

### Notes

- Status (`TicketStatus`): OPEN, CLOSED, PENDING_INTERNAL, PENDING_EXTERNAL, MERGED
- Priority (`TicketPriority`): LOW, MEDIUM, HIGH, CRITICAL
- `ticket_replies` fetches only the most recent reply
- There is no `type` field on `Ticket`; "type" in staff docs means the ticket group. Group and category IDs: `reference-data.md` § Ticket groups and categories
- **Public vs internal**: there is no flag either. A customer-facing ticket has an `inbound_mailbox_id` and an internal one doesn't, so `search: [{ exists: ["inbound_mailbox_id"] }]` lists only what a customer should see (on dev, 2026-09-28, an internal ticket was left out; on IW the filter returns 138,945 of 259,019 tickets, 2026-11-18). Never show a customer `ticket_comments`, which are staff notes.
- `is_spam` is null on older tickets, so filtering `is_spam: false` drops them too. Leave spam out on the client (`is_spam !== true`) instead.

---

## Get Account with All Tickets (Nested)

Single query to get account info with all tickets and comments.

### GraphQL Query

```graphql
query getAccountWithTickets($search: [Search!]) {
  accounts(search: $search) {
    entities {
      id
      name
      account_status { name }
      contacts {
        entities {
          role
          emails { entities { email_address } }
        }
      }
      tickets {
        entities {
          id
          subject
          status
          priority
          created_at
          ticket_comments {
            entities {
              id
              body
              created_at
              user { name }
            }
          }
        }
      }
    }
  }
}
```

### Variables

```json
{
  "search": [{
    "integer_fields": [{
      "attribute": "id",
      "operator": "EQ",
      "search_value": 1234
    }]
  }]
}
```

### Trade-offs

| Approach | Pros | Cons |
|----------|------|------|
| Nested (this) | Single request, less latency | Larger response; nested connections default to 100 rows, so pass `paginator` on `tickets` for accounts with more |
| Separate query | Can paginate, smaller responses | Multiple requests |

### Response Path

```
data.accounts.entities[0].tickets.entities
```

---

## Get Ticket Thread (description, replies, comments)

Everything the ticket detail page shows. Two message streams: `ticket_replies` are the email conversation with the customer (`incoming: true` = from the customer, with `author`/`author_email`), `ticket_comments` are internal staff comments. The ticket's own `description` is the opening message. Many phone-call tickets have only comments.

```graphql
query($ticket_id: Int64Bit!) {
  tickets(id: $ticket_id) {
    entities {
      id subject description status priority created_at closed_at
      ticketable_type ticketable_id
      ticket_group { id name }
      user { id name }
      ticket_categories { entities { id name } }
      ticket_replies(sorter: [{ attribute: "created_at", direction: ASC }], paginator: { page: 1, records_per_page: 100 }) {
        page_info { total_count }
        entities { id created_at incoming author author_email body user { name } }
      }
      ticket_comments(sorter: [{ attribute: "created_at", direction: ASC }], paginator: { page: 1, records_per_page: 100 }) {
        page_info { total_count }
        entities { id created_at body user { name } }
      }
    }
  }
}
```

### Variables

```json
{
  "ticket_id": 98765
}
```

### Notes

- `body` on replies is the cleaned message; `raw_body` and `headers` hold the original email if you need them.
- `ticketable_type`/`ticketable_id` link the ticket to its Account (or another entity); tickets in the Residential Sales group often have none.
- Verified live 2026-10-01; counts matched the account's Tickets tab.

---

## Get Call Logs

Retrieve call log history for an account.

### GraphQL Query

```graphql
query($account_id: Int64Bit, $page: Int!, $limit: Int!) {
  call_logs(
    account_id: $account_id
    paginator: { page: $page, records_per_page: $limit }
  ) {
    entities {
      id account_id time_in_seconds subject body user_id created_at
    }
    page_info { page total_pages total_count }
  }
}
```

### Variables

```json
{
  "account_id": 1234,
  "page": 1,
  "limit": 50
}
```

### Response Path

```
data.call_logs.entities
```

### Notes

- `time_in_seconds` is the call duration
- `user_id` identifies which staff member logged the call
- Select `user { id name }` to get the staff name shown in the GUI's User column
- The GUI's Duration column is `time_in_seconds` formatted as h:mm:ss

---

## Get Account Correspondence (call logs, emails, SMS)

The account page's Correspondence tab, in one request. **Emails and SMS hang off the account's contacts, not the account**: `Account.emails` was empty on an account whose contact had 258, so select `contacts { entities { emails } }` to match the GUI's Email Messages list.

```graphql
query($account_id: Int64Bit!) {
  accounts(id: $account_id) {
    entities {
      id
      call_logs(sorter: [{ attribute: "created_at", direction: DESC }], paginator: { page: 1, records_per_page: 100 }) {
        page_info { total_count }
        entities { id created_at subject body time_in_seconds user { id name } }
      }
      contacts {
        entities {
          id name primary
          emails(sorter: [{ attribute: "created_at", direction: DESC }], paginator: { page: 1, records_per_page: 100 }) {
            page_info { total_count }
            entities { id created_at subject email_address status reject_reason }
          }
          sms_outbound_messages(paginator: { page: 1, records_per_page: 100 }) {
            page_info { total_count }
            entities { id created_at mobile_number message_text status error_message }
          }
        }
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

- `emails.status` / `reject_reason` show delivery outcome (the GUI's Status and Reject Reason columns); `body` holds the rendered message if you need content.
- On a residential account most of the volume is bill notices and payment receipts; filter on `subject` if you only want support mail.
- Verified live 2026-10-01 against the GUI: call log and email counts matched.

---

## See Also

- [SKILL.md](../SKILL.md) - Core Sonar integration patterns
- [reference-data.md](reference-data.md) - ID lookups and constants
- [queries-accounts.md](queries-accounts.md) - Account queries
- [mutations-accounts.md](mutations-accounts.md) - Account update operations
