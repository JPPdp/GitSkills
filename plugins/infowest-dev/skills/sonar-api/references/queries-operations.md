# Sonar Operations Queries - Jobs, IP, Inventory, Custom Fields

Operational queries for day-to-day ISP management: jobs, IP assignments, inventory tracking, and custom fields. Each query includes raw GraphQL and a variables JSON example.

---

## Job Queries

### Get Job Info

Retrieve complete job details including check-ins, completion status, assigned users, and related services.

#### GraphQL Query

```graphql
query($job_id: Int64Bit) {
  jobs(id: $job_id) {
    entities {
      id
      scheduled_datetime
      job_type_id
      length_in_minutes
      ticket_id
      job_type { name }
      jobbable { __typename id }
      notes { entities { message } }
      users { entities { id } }
      job_check_ins {
        entities {
          user_id
          check_in_datetime
          check_out_datetime
        }
      }
      job_services { entities { id } }
      completion_datetime
      completed_by_user_id
      completed_successfully
      completion_notes
    }
  }
}
```

#### Variables

```json
{
  "job_id": 9001
}
```

#### Response Path

```
data.jobs.entities[0]
```

#### Use Case

Track technician work including check-in/check-out times, review completion notes, and verify job status. The `jobbable` field indicates whether the job is linked to an Account or other entity.

---

### Search Jobs by Date

Find jobs scheduled within a date range using datetime field operators.

#### GraphQL Query

```graphql
query($from: Datetime!, $to: Datetime!, $page: Int!, $limit: Int!) {
  jobs(
    search: {
      datetime_fields: [
        { attribute: "scheduled_datetime", search_value: $from, operator: GTE }
        { attribute: "scheduled_datetime", search_value: $to, operator: LTE }
      ]
    }
    paginator: { page: $page, records_per_page: $limit }
  ) {
    entities {
      id
      scheduled_datetime
      job_type_id
      jobbable { __typename id }
      completed_successfully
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

#### Variables

```json
{
  "from": "2026-01-01",
  "to": "2026-01-07",
  "page": 1,
  "limit": 100
}
```

#### Response Path

```
data.jobs.entities        // Job list
data.jobs.page_info       // Pagination metadata
```

#### Datetime Operators

| Operator | Description |
|----------|-------------|
| `GTE` | Greater than or equal |
| `LTE` | Less than or equal |
| `GT` | Greater than |
| `LT` | Less than |

#### Use Case

Generate daily/weekly job schedules, create technician dispatch reports, or audit job completion rates. Date format: `YYYY-MM-DD`.

---

## IP & Network Queries

### Get Account IP Assignments

Retrieve all active IP assignments for an account including the associated equipment (inventory items or uninventoried MACs). This is what the account page's IP Assignments tab shows. `Account.ip_assignments` is not a substitute: it only lists IPs assigned directly to the account, and returned 0 for an account whose one IP was assigned to its radio's MAC field.

#### GraphQL Query

```graphql
query($account_id: Int64Bit!) {
  ip_assignment_histories(
    ipassignmenthistoryable_type: Account
    ipassignmenthistoryable_id: $account_id
    search: { unset_fields: "removed_datetime", exists: "ip_assignment_id" }
  ) {
    entities {
      ipassignmentable_type
      ipassignmentable_id
      ipassignmentable {
        ... on InventoryItem {
          inventory_model_field_data {
            entities {
              inventory_model_field { type }
              inventory_model_field_id
            }
          }
        }
        ... on InventoryModelFieldData {
          inventory_model_field_id
          inventory_item { id }
        }
        ... on UninventoriedMacAddress {
          mac_address
        }
      }
      ip_assignment {
        id
        subnet_id
        subnet
        ip_pool_id
        description
        soft
      }
    }
  }
}
```

#### Variables

```json
{
  "account_id": 1234
}
```

#### Response Path

```
data.ip_assignment_histories.entities
```

#### Use Case

View all IPs assigned to a customer, troubleshoot connectivity by identifying assigned equipment, or audit IP usage. The `soft` field indicates dynamic (DHCP) vs static assignments.

---

### IPAM Tree (supernets → subnets → pools)

The IPAM page in one request: 16 supernets / ~540 subnets at InfoWest, so it fits.

```graphql
query {
  supernets(paginator: { page: 1, records_per_page: 100 }) {
    entities {
      id name subnet largest_cidr_available
      subnets(paginator: { page: 1, records_per_page: 500 }) {
        entities {
          id name subnet type largest_cidr_available
          ip_pools { entities { id name ip_range ips_available } }
          ip_assignments { page_info { total_count } }
        }
      }
    }
  }
}
```

#### Notes

- `largest_cidr_available` is the GUI's "Largest Free Block" (e.g. `/25`, null when full); `ips_available` on a pool is its free count.
- Subnet `type`: `ACCOUNT`, `NETWORK`, `EXCLUDED`, `MIXED`.
- `ip_assignments { page_info { total_count } }` per subnet gives used-address counts without pulling every row.

---

### Get Network Sites (towers / buildings with equipment health)

546 sites; the Network Sites page's DOWN/WARNING columns are aliased counts of the site's inventory by `overall_status`.

```graphql
query($page: Int!) {
  network_sites(paginator: { page: $page, records_per_page: 100 }, sorter: [{ attribute: "name", direction: ASC }]) {
    page_info { page total_pages total_count }
    entities {
      id name height_in_meters
      addresses { entities { line1 city subdivision zip latitude longitude timezone } }
      down: inventory_items(overall_status: DOWN) { page_info { total_count } }
      warning: inventory_items(overall_status: WARNING) { page_info { total_count } }
      inventory_items(paginator: { page: 1, records_per_page: 100 }) {
        entities {
          id status overall_status
          inventory_model { name manufacturer { name } }
          inventory_model_field_data { entities { value inventory_model_field { name primary } } }
        }
      }
      ip_assignments { entities { subnet description } }
    }
  }
}
```

#### Variables

```json
{
  "page": 1
}
```

#### Notes

- A site's location is `addresses` (a connection), not a single `address`; `timezone` comes back as an enum like `AMERICADENVER`.
- `overall_status` (`GOOD`, `DOWN`, `WARNING`) is Sonar's monitoring rollup of ICMP/SNMP polling; `status` is the separate deploy status (`FUNCTIONAL` etc.).

---

### Get IP Info

Look up IP assignment details by subnet address. Returns the entity the IP is assigned to.

#### GraphQL Query

```graphql
query($ip: SubnetScalar) {
  ip_assignments(subnet: $ip) {
    entities {
      subnet
      soft
      reference
      subnet_id
      ip_pool_id
      description
      created_at
      id
      ipassignmentable {
        ... on Account { id }
        ... on InventoryModelFieldData {
          inventory_item {
            inventoryitemable {
              ... on Address {
                addressable { ... on Account { id } }
              }
              ... on NetworkSite { id }
            }
          }
        }
      }
    }
  }
}
```

#### Variables

```json
{
  "ip": "10.0.0.100/32"
}
```

#### Response Path

```
data.ip_assignments.entities[0]
```

#### IP Format

Use CIDR notation: `10.0.0.100/32` for single IP, `10.0.0.0/24` for subnet.

#### Use Case

Reverse lookup to find which account or network site owns an IP. Useful for abuse complaints, network troubleshooting, or DHCP auditing.

---

## Inventory Queries

### Get Account Inventory Items

Retrieve all inventory items assigned to an account through its addresses.

#### GraphQL Query

```graphql
query($account_id: Int64Bit) {
  accounts(id: $account_id) {
    entities {
      addresses {
        entities {
          id
          line1
          city
          inventory_items {
            entities {
              id
              status
              purchase_price
              inventory_model_id
              inventory_model_field_data {
                entities {
                  inventory_model_field { id }
                  value
                }
              }
            }
          }
        }
      }
    }
  }
}
```

#### Variables

```json
{
  "account_id": 1234
}
```

#### Response Path

```
data.accounts.entities[0].addresses.entities[*].inventory_items.entities
```

#### Use Case

Audit equipment deployed at customer locations, track MAC addresses and serial numbers, or calculate equipment value for accounting.

---

### Get Inventory Item Details

Retrieve full details for a specific inventory item including field data and assignment location.

#### GraphQL Query

```graphql
query($inventory_id: Int64Bit) {
  inventory_items(id: $inventory_id) {
    entities {
      id
      status
      purchase_price
      inventory_model_id
      inventory_model_field_data {
        entities {
          inventory_model_field { id }
          value
        }
      }
      inventoryitemable {
        __typename
        ... on Address {
          addressable_type
          addressable_id
        }
      }
      inventoryitemable_type
      inventoryitemable_id
    }
  }
}
```

#### Variables

```json
{
  "inventory_id": 5001
}
```

#### Response Path

```
data.inventory_items.entities[0]
```

#### Inventory Status Values

`status` is the deploy status (`InventoryItemStatus`):

| Status | Description |
|--------|-------------|
| `FUNCTIONAL` | Working (in stock or deployed; where it is comes from the assignee, not the status) |
| `FAILED` | Defective |
| `LOST` | Missing/unaccounted |
| `SOLD` | Sold to the customer |

Monitoring health is separate: `overall_status` is `GOOD`, `DOWN`, or `WARNING`.

#### Use Case

Look up specific equipment details, check assignment status, or retrieve field data (MAC address, serial number, etc.).

---

### Get Inventory Model

Retrieve inventory model configuration including manufacturer and connection details.

#### GraphQL Query

```graphql
query($model_id: Int64Bit) {
  inventory_models(id: $model_id) {
    entities {
      id
      name
      manufacturer_id
      inventory_model_category_id
      protocol
      port
    }
  }
}
```

#### Variables

```json
{
  "model_id": 42
}
```

#### Response Path

```
data.inventory_models.entities[0]
```

#### Use Case

Retrieve equipment model specifications, check connection protocol/port for monitoring, or validate inventory model IDs before creating items.

---

### Get Inventory Locations

Retrieve all warehouse/storage locations for inventory management.

#### GraphQL Query

```graphql
{
  inventory_locations {
    entities {
      id
      name
    }
  }
}
```

#### Response Path

```
data.inventory_locations.entities
```

#### Use Case

Get list of warehouses for inventory assignment, populate dropdown selections, or validate location IDs before transfers.

---

### Search Inventory by MAC Address

Find inventory items by searching field data values (commonly used for MAC address lookup).

#### GraphQL Query

```graphql
query($value: String) {
  inventory_model_field_data(value: $value) {
    entities {
      inventory_item_id
      value
    }
  }
}
```

#### Variables

```json
{
  "value": "AA:BB:CC:DD:EE:FF"
}
```

#### Response Path

```
data.inventory_model_field_data.entities
```

#### MAC Address Format

Colon-separated: `AA:BB:CC:DD:EE:FF` (case doesn't matter; other separators don't match).

#### Use Case

Locate equipment by MAC address for troubleshooting, find duplicate entries, or verify device registration. Follow up with Get Inventory Item Details for full information.

---

### Inventory Item → Address → Account (activation reverse lookup)

Given an inventory item ID (e.g. an ONT scanned from a QR code), resolve the address it's installed at, the account on that address, and every other device at the location. This powers QR-code self-activation flows.

#### GraphQL Query

```graphql
query($id: Int64Bit!) {
  inventory_items(search: { integer_fields: [{ attribute: "id", operator: EQ, search_value: $id }] }) {
    entities {
      id
      inventoryitemable {
        __typename
        ... on Address {
          id line1 line2 city subdivision zip latitude longitude serviceable
          addressable_id
          addressable {
            __typename
            ... on Account { account_status { id name } }
          }
          inventory_items {
            entities {
              id
              inventory_model { id name inventory_model_category { id name } }
              inventory_model_field_data {
                entities { inventory_model_field { name } value }
              }
            }
          }
        }
      }
    }
  }
}
```

#### Notes

- Double polymorphic hop: `inventoryitemable → Address → addressable → Account`.
- `inventory_model_field_data` carries MAC/FSAN/serial per device; `inventory_model_category` distinguishes ONT vs router vs radio.
- To find the item ID from a scanned FSAN/MAC first, search `inventory_model_field_data` filtered by `inventory_model_field_id` + `value` (field IDs differ per inventory model, so search by field type instead: see Find an Item by MAC below).

---

### List Trackable Inventory (the Trackable Items page)

72K items. Each row: deploy status, monitoring status, model, manufacturer, assignee, and the model's primary field (usually the MAC).

```graphql
query($page: Int!) {
  inventory_items(
    paginator: { page: $page, records_per_page: 100 }
    sorter: [{ attribute: "updated_at", direction: DESC }]
  ) {
    page_info { page total_pages total_count }
    entities {
      id status overall_status updated_at
      inventory_model { id name inventory_model_category { name } manufacturer { name } }
      inventoryitemable_type inventoryitemable_id
      inventoryitemable {
        __typename
        ... on InventoryLocation { name }
        ... on NetworkSite { name }
        ... on User { name }
        ... on Vehicle { name }
        ... on Address { line1 city addressable_type addressable_id }
      }
      inventory_model_field_data { entities { value inventory_model_field { name primary type } } }
    }
  }
}
```

#### Notes

- **Primary field**: field definitions are per model (1,100+ `inventory_model_fields` across all models, ~190 of them a `MAC_ADDRESS` type), so there's no global "MAC field ID". Pick the field-data row whose `inventory_model_field.primary` is true, or filter by `type: MAC_ADDRESS`.
- `inventoryitemable` is the assignee: an `Address` (customer site), `NetworkSite`, `InventoryLocation` (warehouse), `User` (on a tech), or `Vehicle`.
- Filter with root arguments such as `inventory_model_id`, `status`, `overall_status`, `inventoryitemable_type`/`inventoryitemable_id`.

---

### Find an Item by MAC (any model)

```graphql
query($mac: String!) {
  inventory_model_field_data(
    search: [{ string_fields: [{ attribute: "value", search_value: $mac, match: true, partial_matching: false }] }]
    reverse_relation_filters: [{ relation: "inventory_model_field", search: [{ string_fields: [{ attribute: "type", search_value: "MAC_ADDRESS", match: true }] }] }]
  ) {
    entities {
      value
      inventory_model_field { name }
      inventory_item { id status inventoryitemable_type inventoryitemable_id }
    }
  }
}
```

#### Variables

```json
{
  "mac": "AA:BB:CC:00:11:22"
}
```

MACs are stored colon-separated (`XX:XX:XX:XX:XX:XX`). The match is case-insensitive, but other formats (`AABBCC001122`, dashes) return nothing, so normalize to colons first. The `MAC_ADDRESS` filter on the field definition skips serials or notes that happen to contain the same string.

---

### Inventory Item History (where did it go?)

Every move of a trackable item is an `inventory_item_events` row: warehouse → tech → customer address → back to a warehouse. This is the GUI item's History tab.

```graphql
query($id: Int64Bit!) {
  inventory_item_events(
    inventory_item_id: $id
    sorter: [{ attribute: "event_datetime", direction: ASC }]
    paginator: { page: 1, records_per_page: 100 }
  ) {
    entities { event event_datetime previous current }
  }
}
```

- `previous` and `current` are **JSON text**, not objects: the raw database row of the holder before and after the move. Parse them, then tell the holder apart by its keys. An address row has `line1` and `addressable_id`, which is the account on that address *at the time of the event*, with `addressable_type` `"Account"` (null on an unattached address; IW and FFH, 2026-12-09). On the day an address changes hands it may already name the new account: a radio pulled and put back during a handoff named the new customer on both rows (2026-12-09), so the event alone can't say whose device it was that day. A stay that began before the handoff date was the previous customer's. An `InventoryLocation` (warehouse) row has `name` and `default_shipping_location`, for example `{"id": 1, "name": "St. George Support Ops", "default_shipping_location": …}`. A tech is a `User` row (`username`); it also carries the staff member's `email_address` and `mobile_number`, so pick out the fields you need rather than printing the raw JSON. A `NetworkSite` row has `height_in_meters`. Any holder type listed under `inventoryitemable` above can appear. `previous` is null on the first event (receiving).
- `event` was `ASSIGNED` on every row checked (2026-12-09). `event_datetime` is UTC.
- Pair the history with `inventory_items(id: $id) { entities { status inventoryitemable_type inventoryitemable_id inventory_model_field_data { entities { value inventory_model_field { name } } } } }` to get the MAC, FSAN and current holder.

**Equipment belongs to the address, not the account.** When a new customer takes over an address (`serviceable_address_account_assignment_histories`, in queries-entities.md), the equipment goes with the address, and no inventory event records the change. Afterwards the old account's equipment list is empty and the new account shows the devices, so it looks as if the new customer has had them all along. A swap on the same day (old router back to the warehouse, a refurbished one installed) looks just like that. Item IDs and models don't show whose device is whose. Read the events, and also list the address's current items (`addresses(id: $id) { entities { inventory_items { entities { id } } } }`): an item placed before Sonar's item history began has no events at all (a router at a handed-off address had none, 2026-12-09), so the events miss it, and it was most likely placed before the history began. Without a token, as on claude.ai, the Sonar MCP Gateway's `equipment_history` Tool does this lookup for one item or for a former customer's account.

To find what was at an address for a former customer, search events by **date window**, then keep the rows whose `previous` or `current` is that address. Good windows are the original install date, which you can get from the account's jobs, and the day the address changed hands. A local (Mountain) day runs 07:00 to 07:00 UTC under MST and 06:00 to 06:00 UTC under MDT; this example is March 1 (MST):

```json
{
  "search": [{ "datetime_fields": [
    { "attribute": "event_datetime", "operator": "GTE", "search_value": "2025-03-01T07:00:00+00:00" },
    { "attribute": "event_datetime", "operator": "LT",  "search_value": "2025-03-02T07:00:00+00:00" }
  ] }]
}
```

Query `inventory_item_events(search: $search, paginator: { page: 1, records_per_page: 1000 })` with `inventory_item_id`, `event`, `event_datetime`, `previous` and `current`, plus `inventory_item { inventory_model { name } inventoryitemable_type inventoryitemable_id }`. On the client, keep rows where the parsed JSON has `id` equal to the address ID and has `line1`. A busy day was 100–400 events (2026), so one page usually covers it; check `page_info { total_count }` and page on if it is over 1000. Don't search the address ID as a substring of `current`/`previous` with `string_fields`: on these JSON columns `partial_matching` is not the `LIKE %value%` match described in search-patterns.md. A search for `"id":N,` returned the same 406 `current` rows whatever N was (2026-12-09), and none of them contained that text.

---

### Consumable (Generic) Inventory

Consumables (cable, connectors) are `generic_inventory_items`: counts by model and location, not individually tracked items.

```graphql
query($location_id: Int64Bit!) {
  inventory_locations(id: $location_id) {
    entities {
      id name
      generic_inventory_items(paginator: { page: 1, records_per_page: 500 }) {
        entities { quantity inventory_model { id name unit_of_measurement } }
      }
    }
  }
}
```

Few are in use at InfoWest (2 rows tenant-wide as of 2026-10-01); most equipment is trackable.

---

## Package Queries

### Get Packages with Contained Services

Packages bundle services; quote flows need the contained service speeds/prices.

```graphql
query($ids: [Search]) {
  packages(search: $ids) {
    entities {
      id
      name
      package_services {
        entities {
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
  }
}
```

Filter shape: `integer_fields` with one `{ attribute: "id", operator: EQ, search_value: <id> }` entry per package ID (entries OR together). Response: `data.packages.entities`.

---

## DID Queries

### Get DIDs with Assignments

Voice DIDs (phone numbers the ISP owns) and which account/service holds each:

```graphql
query($page: Int!, $limit: Int!) {
  dids(paginator: { page: $page, records_per_page: $limit }) {
    entities {
      id
      number
      rate_center_id
      did_assignments { entities { id account_id account_service_id } }
      did_assignment_histories { entities { account_id assigned_datetime removed_datetime } }
    }
    page_info { page total_pages total_count }
  }
}
```

Unassigned DIDs have empty `did_assignments.entities`. `number` is **E.164** (`+14355550100`), unlike contact phone numbers (raw 10-digit), so normalize before joining the two. `account_service_id` links the DID to the voice service row; `service_id` on the assignment stays null in practice. Requires `READ_DID` (the production read token lacks it; dev's token has it). For high-volume DID lookups, mirror this into a local cache table synced by webhook rather than querying live per-lookup.

---

## Custom Field Queries

### Get Custom Field Definitions (enum options)

Fetch the DEFINITION of a custom field — its name, entity type, and allowed dropdown values. Use to populate form selects or validate values before writing:

```graphql
{
  custom_fields(id: 9) {
    entities { id name entity_type enum_options }
  }
}
```

`enum_options` is the allowed-values array for dropdown-type fields. Omit `id` to list all custom fields (paginate).

`type` is the `CustomFieldType` enum, which has only `TEXT`, `BOOLEAN` and `DATE` (no number, currency or multi-select). A dropdown is a `TEXT` field with `enum_options` set. To list one entity's fields, pass `entity_type`. It is the `CustomfielddataableType` enum, whose values are PascalCase (`Account`, `Address`, `Contact`, `Service`, `Job`, `Ticket`, `NetworkSite`, `GenericInventoryAssignee`, `PurchaseOrderItem`). `entity_type: ACCOUNT` fails validation. Verified 2026-10-21.

`createCustomField` takes `name`, `type`, `entity_type`, `required` and `unique` (all non-null), plus optional `enum_options` and `note`. `note` is write-only in practice: `CustomField` has no `note` field to read back (selecting it fails with `Cannot query field "note" on type "CustomField". Did you mean "notes"`, and `notes` is the entity-notes relation, not this text; introspected 2026-11-11). It needs `CREATE_CUSTOM_FIELD` on the token user's role, which not every token has (the shared env's production token lacked it, 2026-10-22). Without it the call returns the usual silent-200 permission error; create the field in the GUI or with a token whose role has it.

**`BOOLEAN` fields** (verified on dev 2026-10-22):
- Write the string `"1"` or `"0"`. `"true"` / `"false"` fail validation: "The value for a boolean custom field must be either the string \"0\" or the string \"1\"."
- Clearing writes a `"0"` row; it doesn't delete the row. An entity never set has no row. So "has a row for this field" doesn't mean checked.
- `value` can't be filtered server-side: any string match on `"1"` fails with "The query for field value must be at least 3 characters" (on `reverse_relation_filters` and on root `custom_field_data(value:)` alike), and `value` isn't a range or boolean search field. Filter on the field ID and check the value in the client:

```graphql
query($field_id: Int64Bit!, $page: Int!, $limit: Int!) {
  accounts(
    reverse_relation_filters: [{ relation: "custom_field_data", search: [{ integer_fields: [{ attribute: "custom_field_id", operator: EQ, search_value: $field_id }] }] }]
    paginator: { page: $page, records_per_page: $limit }
  ) {
    page_info { total_pages }
    entities { id custom_field_data(custom_field_id: $field_id) { entities { value } } }
  }
}
```

Keep the accounts whose `value` is `"1"`.

---

### Get Entity Custom Fields

Retrieve all custom field values for an entity (account, network site, job, etc.).

#### GraphQL Query

```graphql
query($entity_type: CustomfielddataableType, $entity_id: Int64Bit) {
  custom_field_data(
    customfielddataable_type: $entity_type
    customfielddataable_id: $entity_id
  ) {
    entities {
      custom_field_id
      value
    }
  }
}
```

#### Variables

```json
{
  "entity_type": "Account",
  "entity_id": 1234
}
```

#### Response Path

```
data.custom_field_data.entities
```

#### Entity Types

| Type | Description |
|------|-------------|
| `Account` | Customer accounts |
| `GenericInventoryAssignee` | Generic inventory holders |
| `NetworkSite` | Tower/infrastructure sites |
| `Job` | Work orders |

#### Use Case

Retrieve ISP-specific data stored in custom fields (e.g., legacy account IDs, special notes, provisioning flags). Combine with your custom field ID mapping for interpretation.

---

### Get Specific Custom Field

Retrieve a single custom field value for an entity.

#### GraphQL Query

```graphql
query($entity_type: CustomfielddataableType, $entity_id: Int64Bit, $field_id: Int64Bit) {
  custom_field_data(
    customfielddataable_type: $entity_type
    customfielddataable_id: $entity_id
    custom_field_id: $field_id
  ) {
    entities {
      custom_field_id
      value
    }
  }
}
```

#### Variables

```json
{
  "entity_type": "Account",
  "entity_id": 1234,
  "field_id": 135
}
```

#### Response Path

```
data.custom_field_data.entities[0].value
```

#### Use Case

Check a specific custom field value without retrieving all fields. Useful for conditional logic in workflows (e.g., checking a "Do Not Contact" flag).

---

## Lookup Queries

Quick reference queries for resolving IDs to human-readable values.

### Get Account Type

```json
{
  "query": "query($type_id: Int64Bit) { account_types(id: $type_id) { entities { id name type } } }",
  "variables": { "type_id": 1 }
}
```
Response: `data.account_types.entities[0]`

---

### Get Account Status

```json
{
  "query": "query($status_id: Int64Bit) { account_statuses(id: $status_id) { entities { id name activates_account color } } }",
  "variables": { "status_id": 1 }
}
```
Response: `data.account_statuses.entities[0]`

---

### Get Job Type

```json
{
  "query": "query($job_type_id: Int64Bit) { job_types(id: $job_type_id) { entities { id name default_length_in_minutes color icon account_status_id_completion account_status_id_failure ticket_group_id_completion ticket_group_id_failure allow_completion_with_incomplete_tasks task_template_id services { entities { id } } contract_template_id } } }",
  "variables": { "job_type_id": 12 }
}
```
Response: `data.job_types.entities[0]`

---

### Get Account Groups

```json
{
  "query": "query($page: Int!, $limit: Int!) { account_groups(paginator: { page: $page, records_per_page: $limit }) { page_info { total_pages total_count page records_per_page } entities { id name } } }",
  "variables": { "page": 1, "limit": 100 }
}
```
Response: `data.account_groups.entities`

---

### Get User Info

```json
{
  "query": "query($user_id: Int64Bit) { users(id: $user_id) { entities { id username name public_name role_id super_admin email_address mobile_number } } }",
  "variables": { "user_id": 42 }
}
```
Response: `data.users.entities[0]`

---

### List All Users (staff access audit)

`users` are Sonar staff logins (not customer contacts). Full pull for an access review or audit export:

```json
{
  "query": "query($page: Int!, $per: Int!) { users(paginator: { page: $page, records_per_page: $per }) { page_info { total_pages total_count page records_per_page } entities { id name public_name email_address role { id name } enabled super_admin } } }",
  "variables": { "page": 1, "per": 100 }
}
```
Response: `data.users.entities`; loop `page` to `page_info.total_pages`.

- **`super_admin` overrides the role.** A super admin can hold an ordinary role (e.g. a support role) and still have full access, so judging privilege from `role` alone understates it. Treat `super_admin: true` as privileged regardless of role.
- **Disabled users are still returned** (`enabled: false`). Keep them in an audit with their status; filter with `boolean_fields` on `enabled` only when you truly want active staff.
- **Check completeness**: compare the de-duplicated count against `page_info.total_count` and refuse a short pull rather than reviewing a partial list (same fail-closed rule as the account-corpus drift note in `queries-entities.md`).
- **Not every user is an InfoWest employee.** Enabled users include AireBeam staff (the "After Hours Support" role), FFH staff, vendors and contractors, so matching users to an HR roster by `@infowest.com` email leaves a real remainder to reconcile by hand.

Verified live 2026-09-30 by the access-review app (`git.infowest.dev/accessreview/access-review`, `connectors/sonar.py`), which uses exactly these fields.

---

### Validate Portal Credentials

Verify customer portal login credentials.

```json
{
  "query": "query($username: String!, $password: String!) { validate_credential(username: $username, password: $password) { id name contactable_type contactable_id } }",
  "variables": {
    "username": "jane@example.com",
    "password": "hunter2-example"
  }
}
```
Response: `data.validate_credential`

Returns the Contact if the credentials are valid. Every refusal (unknown username, empty password, wrong password) is the same silent-200 error, `{"errors": [{"message": "Unable to validate your credentials."}]}`, with no code to tell them apart (dev, 2026-09-28). Treat that message as "wrong credentials" and any other error as an outage, so a Sonar problem isn't reported to a customer as a bad password. Contacts also belong to network sites and vendors, so a customer login should reject a Contact whose `contactable_type` isn't `Account`. `sonar.py` refuses this query without `--allow-sensitive`: its guard matches the `password` argument name as well as selected fields.

The rest of the customer-portal login lifecycle (registration, password reset and change), as the iwportal rebuild uses it:

- **Find the contact for an email**: `contacts(email_address: $email, contactable_type: Account) { entities { id contactable_id email_address username } }`. Compare `email_address` on the client before trusting a row, since the argument's match type isn't documented. A null `username` means the contact has never registered for the portal. Treat `username` itself like a credential (`queries-accounts.md`, top).
- **Set or change the login**: `updateContact(id, input: { username, password })`, sending nothing else in the input. Through `sonar.py`, pass the whole input as a `$input` variable: an inline `password:` key trips the same guard. For a password change, re-check the current password with `validate_credential` first.
- **Password rules**: `password_policy { minimum_length minimum_password_strength requires_alpha_numeric requires_at_least_one_special_character requires_upper_and_lower_case_characters }`.

---

## See Also

- [SKILL.md](../SKILL.md) - Core Sonar integration patterns
- [reference-data.md](reference-data.md) - ID lookups and constants
- [queries-accounts.md](queries-accounts.md) - Account queries
- [queries-entities.md](queries-entities.md) - Contact, address, service queries
- [mutations-operations.md](mutations-operations.md) - Operational mutations
