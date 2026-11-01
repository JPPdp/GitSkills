# Sonar Search Patterns

Search field types and query patterns for Sonar GraphQL queries. Client-agnostic — apply these to raw GraphQL + variables JSON from any language.

---

## Search Field Types

Sonar's search system supports these field types (all can combine in one `search` object):

### string_fields

For text matching:

```json
{
  "search": [{
    "string_fields": [{
      "attribute": "name",
      "search_value": "Smith",
      "partial_matching": true,
      "match": true
    }]
  }]
}
```

| Parameter | Description |
|-----------|-------------|
| `partial_matching` | `true` = contains (LIKE %value%), `false` = equals |
| `match` | **Required.** `true` keeps rows that match, `false` keeps rows that don't (negation, below) |

Leaving `match` out fails the whole call with "Field SearchStringField.match of required type Boolean! was not provided." Verified 2026-10-28 on IW: name contains `son` with `match: true` returned 60 of 62,300 accounts, with `match: false` the other 62,240; `partial_matching: false` with `match: true` returned only exact `son` names (0).

Every string search needs at least 3 characters, exact or partial: `search_value: "so"` fails the call with "The query for field name must be at least 3 characters." Verified 2026-10-29 on IW with `partial_matching` both `true` and `false`. Search on 3 or more characters, or filter shorter strings in the client.

### integer_fields

For numeric/ID searches:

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

| Operator | Meaning |
|----------|---------|
| `EQ` | Equal to |
| `NEQ` | Not equal to |
| `GT` | Greater than |
| `GTE` | Greater than or equal |
| `LT` | Less than |
| `LTE` | Less than or equal |

### datetime_fields

For date range searches:

```json
{
  "search": [{
    "datetime_fields": [
      { "attribute": "created_at", "search_value": "2026-01-01T00:00:00Z", "operator": "GTE" },
      { "attribute": "created_at", "search_value": "2026-02-01T00:00:00Z", "operator": "LTE" }
    ]
  }]
}
```

### date_fields

`Date` columns (`activation_date`, `next_bill_date`, `due_date`) use `date_fields` with plain `YYYY-MM-DD` values. Sending one through `datetime_fields` fails with "not a valid date in YYYY-MM-DD format"; check the field's type in introspection when unsure.

```json
{
  "search": [{
    "date_fields": [
      { "attribute": "activation_date", "search_value": "2026-01-01", "operator": "GTE" }
    ]
  }]
}
```

### Optional filters in variables

Sonar crashes, rather than ignoring the filter, when a single-object variable wrapped in a list is null: `search: [$search]` with `$search` unset returns "An unexpected error occurred, and has been reported to Sonar support." The same applies to `reverse_relation_filters: [$rrf]` and `sorter: [$sort]`. Declare the list type and pass it whole (`$search: [Search]` → `search: $search`), which accepts null. An empty `reverse_relation_filters: []` is not safe either: on `jobs` and `users` it returns zero rows with no error (accounts and tickets ignore it). Omit the argument instead.

### boolean_fields

For flag filters (no operator key — just attribute + value):

```json
{
  "search": [{
    "boolean_fields": [{ "attribute": "complete", "search_value": false }]
  }]
}
```

Common examples: incomplete jobs (`complete: false`), enabled users (`enabled: true`), delinquent invoices (`delinquent: true`).

### unset_fields / exists

Null-checks on relations, as sibling keys of the typed field arrays:

```json
{ "search": [{ "unset_fields": ["invoice_id"] }] }
{ "search": [{ "unset_fields": "removed_datetime", "exists": "ip_assignment_id" }] }
```

Used for uninvoiced debits (`unset_fields: "invoice_id"`) and active IP assignments (`unset_fields: "removed_datetime"`).

### Negated partial match (exclusion)

`match: false` with `partial_matching: true` EXCLUDES rows containing the substring. Useful for dropping placeholder/test accounts from a users list by name pattern:

```json
{
  "string_fields": [
    { "attribute": "name", "partial_matching": true, "match": false, "search_value": "NOSCHED" },
    { "attribute": "name", "partial_matching": true, "match": false, "search_value": "NEWHIRE" }
  ]
}
```

---

## Reverse Relation Filters

Filter a parent entity by conditions on a RELATED entity — the single most powerful search shape Sonar offers, and easy to miss. Variable type: `ReverseRelationFilter` (or inline).

```graphql
query($rrf: ReverseRelationFilter) {
  jobs(reverse_relation_filters: [$rrf]) { entities { id } }
}
```

```json
{ "rrf": { "relation": "users", "search": [{ "integer_fields": [{ "attribute": "id", "operator": "EQ", "search_value": 42 }] }] } }
```

Common patterns:

| Goal | relation | inner search |
|---|---|---|
| Jobs assigned to specific technicians | `users` | `integer_fields` on `id` |
| Active accounts with a delinquent invoice | `invoices` | `boolean_fields` `delinquent: true` |
| Accounts in specific account groups | `account_groups` | `integer_fields` on `id` |
| Accounts with a VOICE service (dotted path) | `account_services.service` | `string_fields` `type = "VOICE"` |
| Account's DATA services only (on the `account_services` connection itself) | `service` | `string_fields` `type = "DATA"` |

**Send `search` as an array when it goes through variables** (`"search": [{...}]`, as in the JSON above). An object there fails with `Field "0" is not defined by type Search at value[0].search.string_fields`.

**Dotted relation paths work** (`account_services.service`) — you can reach through two hops. **Multiple filters stack**: `reverse_relation_filters: [$rff, $rff2, $rff3]` are ANDed.

Example — active accounts with any delinquent invoice, inline:

```graphql
{
  accounts(
    account_status_id: 2
    reverse_relation_filters: [{ relation: "invoices", search: { boolean_fields: [{ attribute: "delinquent", search_value: true }] } }]
    paginator: { page: 1, records_per_page: 10 }
  ) {
    entities { id name }
    page_info { total_pages }
  }
}
```

---

## Sorters

```graphql
query($sort: Sorter) {
  jobs(sorter: [$sort]) { entities { id scheduled_datetime } }
}
```

```json
{ "sort": { "attribute": "scheduled_datetime", "direction": "ASC" } }
```

Direction is an enum: `ASC` / `DESC` (unquoted when inline). Commonly paired with `paginator: { page: 1, records_per_page: 1 }` to get "most recent X" (e.g. latest ticket reply).

---

## Aliasing Patterns

GraphQL aliases solve two recurring Sonar problems.

### 1. Same connection, different filters, one request

```graphql
query($id: Int64Bit) {
  accounts(id: $id) {
    entities {
      invoiced_due: invoices(aggregation: [{ aggregation_function: SUM, field_name: "remaining_due" }]) { aggregations { value } }
      uninvoiced_due: debits(search: [{ unset_fields: ["invoice_id"] }], aggregation: [{ aggregation_function: SUM, field_name: "amount" }]) { aggregations { value } }
      delinquent_invoices: invoices(search: [{ boolean_fields: [{ attribute: "delinquent", search_value: true }] }]) { entities { id } }
      serviceable_address: addresses(serviceable: true) { entities { line1 city zip } }
      mailing_address: addresses(serviceable: false) { entities { line1 city zip } }
    }
  }
}
```

Also useful for renaming to match a legacy contract: `master_account_id: parent_account_id`, `datetime: created_at`, `paginator: page_info { current_page: page }`.

### 2. Batched lookups — N entities in ONE POST

Alias the same root query N times:

```graphql
{
  account_1001: accounts(id: 1001) { entities { id name } }
  account_1002: accounts(id: 1002) { entities { id name } }
  account_1003: accounts(id: 1003) { entities { id name } }
}
```

Build the query string from an ID array (e.g. `"\n".join(f"account_{i}: accounts(id: {i}) {{ entities {{ id name }} }}" for i in ids)`), chunk at ~50 per request. Sonar rejects any selection set with more than 100 fields (`Query exceeds the maximum allowed number of 100 fields.`, silent-200 `errors[]`), and each alias counts as one field of the root selection set, so 101 aliased lookups fail whole while 100 pass. The cap is per level, not per query: 60 fields on an entity plus 60 on a nested connection is fine (verified 2026-10-21). Massively cheaper than 50 HTTP round-trips and avoids paginating an unfiltered list.

### 3. Several mutations in one request

Mutations alias the same way, each with its own variables. GraphQL runs top-level mutations in the order written. An aliased `updateEntityCustomFields` and `createNote` answered under their aliases in production (2026-10-22, one alias per request), and the n8n sonar-ticket-upsert workflow sends several aliased `createTicketComment` calls in one request:

```graphql
mutation($a0: Int64Bit!, $i0: UpdateEntityCustomFieldsMutationInput, $n0: CreateNoteMutationInput) {
  f0: updateEntityCustomFields(customfielddataable_type: Account, customfielddataable_id: $a0, input: $i0) { custom_field_id value }
  n0: createNote(input: $n0) { id }
}
```

Each result comes back under its alias (`data.f0`, `data.n0`), so check every alias as well as `errors[]`. GraphQL keeps running the other aliases when one fails (not provoked on Sonar yet), so when a later write must not happen unless an earlier one succeeded, send them as separate requests.

### Multi-root queries

Unrelated root connections can share one request:

```graphql
query($rrf: ReverseRelationFilter, $usersearch: Search) {
  schedule_time_offs(reverse_relation_filters: [$rrf]) { entities { name start_datetime end_datetime } }
  users(search: [$usersearch]) { entities { id name } }
}
```

---

## Value Normalization Gotchas

### Phone Number Normalization

Sonar wants raw 10-digit numbers for search: strip everything but digits first, then take the last 10, e.g. `re.sub(r'\D', '', phone)[-10:]` (Python) or `phone.replace(/\D/g, '').slice(-10)` (JS). `+1-435-555-0165` → `14355550165` → `4355550165`. Slicing the raw string gives `5-555-0165`.

**Gotcha:** if fewer than 10 digits remain, slicing returns them all unchanged (no padding): validate length before trusting the result.

### Address strings in `general_search`

`general_search` matches a search word against the *start* of a stored word, with no fuzzy or abbreviation matching. The stored form varies by account (`E 900 S`, `East 4930 North`, `E. 1010 S.`, `North Creek Road`), so build the search string to hit every form (InfoWest prod, 21 known accounts, 2026-11-21):

| Search for | Finds stored | Misses stored | Do |
|---|---|---|---|
| `100 East 200 South` | `East`, `South` only | `E`, `S` | Abbreviate directions: `100 E 200 S` finds both, since `E` is the prefix of `East` |
| `12 Main Street` / `12 Main St` | `St` finds `Street` too | `Street` never finds `St` | Abbreviate when the short form is a prefix: St, Dr, Cir, Ave, Pl, Ter |
| `9 Oak Rd` / `9 Oak Road` | only the same form | the other form | Rd/Road, Ln/Lane, Ct/Court, Pkwy, Blvd, Hwy: neither form finds the other, and both are common (`addresses` `line1` counts: ~10.7K `Rd` vs ~3.7K `Road`). Drop the suffix when it ends the street: `9 Oak` (trailing only; before a route number, see the next row) |
| `548 N Highway 18` / `548 N Hwy 18` | only the same form | every other route word (`Hwy`↔`Highway`, `SR`, `State Route`, `US Hwy`, `Route`) | `Hwy` is not a prefix of `Highway`, and one road is stored under several names (hundreds of `Highway` and `Hwy` rows; `SR`, `State Route`, `US Hwy`, `Route` in tens). Drop the route word before its number: `548 N 18` found 48 of 48 sampled route accounts, the `Hwy` form 39. Keep it when nothing precedes it or no number follows (`12 Highway Dr`) |
| `300 E 900 S Space 68` | only the same designator | any other designator | Units match only in their stored form: `#68` finds `#68`, `Unit 68` finds `Unit 68`. Both are common (thousands of `Unit`/`Apt` addresses; 16 of 16 sampled missed with `#N`). For a `#`-stored unit, `Space 68`, `Unit 68`, `Apt 68` and `# 68` all returned 0. Search with the caller's wording and with `#68`, and keep whichever hits |

Spelled-out directions found 7 of the 21 accounts; abbreviated directions with the suffix rule found 20, and 21 with the unit. Leave out the city: `..., St George` returned 0 even where the bare street hit. A busy address without its unit (a mobile-home park) returned 208 matches with the right account not on the first page, so pass the unit when the caller gives one. With no `paginator`, `general_search` returns 100 results and nothing else marks the cut: select `page_info { total_count }` to tell a full answer from the first page (see Pagination in SKILL.md; `total_count` caps at 10,000). Applied to 25 account addresses rewritten the way a caller types them (spelled out, units as `Unit N`, city appended), the same rules found 25 of 25 in the first 10 results on both IW and FFH (2026-11-21); searched as typed, without the rules, they found 5 of 25 on FFH.

An `Address` search also returns credit card, bank account and contact addresses, and an account's MAILING address alongside its PHYSICAL one. Keep `addressable_type: Account` rows, one per account, and show the PHYSICAL row: MAILING is often a copy of it, but it can be elsewhere. The MCP Gateway's `account_search` with `by: address` applies all of this (devops/iw-mcp `addressSearches()` in `app/Mcp/Tools/SonarAccountSearch.php`), so use it on claude.ai or without a Sonar token. The n8n Sonar Search Tool also keeps Account rows and shows PHYSICAL, and its `Normalize Address` node (devops/n8n, v1.3.0) applies the same string rules, except that it searches units as `#N` only.

### Integer Conversion

Always parse with an explicit base/radix when converting search values from strings (e.g. `int(account_id, 10)` / `parseInt(accountId, 10)`).

**Gotcha:** without an explicit radix, some parsers treat strings with a leading `0` as octal.

---

## Search Type Combinations

You can combine field types in a single search:

```json
{
  "search": [{
    "string_fields": [{ "attribute": "name", "search_value": "Smith", "partial_matching": true, "match": true }],
    "integer_fields": [{ "attribute": "account_status_id", "operator": "EQ", "search_value": "1" }],
    "boolean_fields": [{ "attribute": "enabled", "search_value": true }]
  }]
}
```

And a `search` can combine with `reverse_relation_filters`, `sorter`, and `paginator` on the same connection.
