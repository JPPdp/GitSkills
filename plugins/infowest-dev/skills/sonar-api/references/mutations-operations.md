# Sonar Operations Mutations - Jobs, IP, Inventory, Network, Notes

Day-to-day ISP operations. For account mutations, see [mutations-accounts.md](mutations-accounts.md). For entity mutations, see [mutations-entities.md](mutations-entities.md).

---

## Job Mutations

### Update Job

#### GraphQL Mutation
```graphql
mutation($job_id: Int64Bit!, $input: UpdateJobMutationInput) {
  updateJob(id: $job_id, input: $input) {
    id scheduled_datetime job_type_id length_in_minutes users { entities { id } }
  }
}
```

#### Example Variables
```json
{
  "job_id": 5001,
  "input": {
    "scheduled_datetime": "2026-08-27T09:00:00-07:00",
    "length_in_minutes": 60,
    "user_ids": [12, 34]
  }
}
```

**Response Path:** `data.updateJob.id`

**Notes:** `scheduled_datetime` format: `2024-01-15T09:00:00-07:00` (ISO 8601 with timezone). Setting a time requires `user_ids` (in the same input or already on the job): "You cannot schedule this job without providing user IDs." Rescheduling re-runs the availability and overlap checks from `createJob`.

---

### Complete Job

#### GraphQL Mutation
```graphql
mutation($input: CompleteJobMutationInput) {
  completeJob(input: $input) {
    id completion_datetime completed_by_user_id completed_successfully completion_notes
  }
}
```

#### Example Variables
```json
{
  "input": {
    "job_id": 5001,
    "completed_successfully": true,
    "completion_notes": "Install completed, signal verified"
  }
}
```

**Response Path:** `data.completeJob`

**Notes:** `completed_successfully: true/false` triggers account status change per job type config. The job must be scheduled and assigned first: completing an unscheduled job fails with `job_id` "The selected job ID is invalid." Completion is final. A second `completeJob`, any `updateJob`, and `deleteJob` ("The job must exist and cannot be complete.") are all rejected, so there's no API undo for a mistaken completion. `completed_by_user_id` is the token's user.

---

## IP Mutations

### Create IP Assignment

#### GraphQL Mutation
```graphql
mutation($input: CreateIpAssignmentMutationInput!) {
  createIpAssignment(input: $input) { id subnet ipassignmentable_type ipassignmentable_id }
}
```

#### Example Variables
```json
{
  "input": {
    "subnet": "203.0.113.10/32",
    "ipassignmentable_type": "Account",
    "ipassignmentable_id": 1234,
    "description": "Static IP"
  }
}
```

**Response Path:** `data.createIpAssignment.id`

**Assignable Types** (`IpassignmentableType`): `Account` (static IP), `InventoryModelFieldData` (a CPE's MAC field: use the `inventory_model_field_data` row ID, not the item ID), `NetworkSite` (infra), `InventoryItem`, `RadiusAccount`, `UninventoriedMacAddress`.

**Rules** (verified on dev 2026-10-02):
- `description`, if sent, must be non-empty; omit it otherwise. Other optional inputs: `soft`, `reference`, `account_service_id`.
- Send `/32`; it reads back as the bare address (`203.0.113.10`).
- The IP must fall in an existing subnet ("does not fit into any defined subnet or IP pool"); inside a pool is optional. The subnet's `type` gates the assignee: `ACCOUNT` subnets refuse NetworkSite assignments and `NETWORK` subnets refuse Account ones ("the type on that subnet disallows this assignment").
- Overlaps fail: `That IP overlaps the existing assignment "203.0.113.10".`

---

### Delete IP Assignment

#### GraphQL Mutation
```graphql
mutation($id: Int64Bit!) { deleteIpAssignment(id: $id) { success } }
```

**Response Path:** `data.deleteIpAssignment.success`

---

### Create IP Pool

#### GraphQL Mutation
```graphql
mutation($input: CreateIpPoolMutationInput) {
  createIpPool(input: $input) { id name ip_range dhcp_server_identifier_id }
}
```

#### Example Variables
```json
{
  "input": {
    "ip_range": "10.0.0.1-10.0.0.254",
    "name": "Example Pool",
    "dhcp_server_identifier_id": null
  }
}
```

**Response Path:** `data.createIpPool.id`

**Notes:** `ip_range` format: `10.0.0.1-10.0.0.254`. There's no subnet input: the pool attaches to whichever subnet contains the range (`subnet_id` on the result), and a range outside every subnet fails ("That IP range does not fit into any defined subnet.").

---

### Create Subnet

#### GraphQL Mutation
```graphql
mutation($input: CreateSubnetMutationInput) {
  createSubnet(input: $input) { id name subnet type supernet_id poller_id }
}
```

#### Example Variables
```json
{
  "input": {
    "name": "Example Subnet",
    "subnet": "10.0.0.0/24",
    "type": "ACCOUNT"
  }
}
```

**Response Path:** `data.createSubnet.id`

**Notes:** `supernet_id` is not an input field (it's read-only on `Subnet`); sending it fails input validation. The subnet nests automatically into the supernet that contains it, and one outside every supernet fails ("The subnet does not fit into any existing supernet."). Create the tree top-down: `createSupernet(input: { name, subnet })` → `createSubnet` → `createIpPool` → `createIpAssignment`.

**Deleting** goes bottom-up and each level refuses while it has children: a supernet with subnets, a subnet with pools or assignments, a pool with assignments. Delete the assignments, then the pool, then the subnet, then the supernet (`deleteIpAssignment` / `deleteIpPool` / `deleteSubnet` / `deleteSupernet`, each `(id)` → `{ success }`).

**Subnet Types:** `ACCOUNT` (customer), `NETWORK` (infrastructure), `EXCLUDED` (reserved), `MIXED`

---

## Inventory Mutations

### Create Inventory Items

#### GraphQL Mutation
```graphql
mutation($input: CreateInventoryItemsMutationInput) {
  createInventoryItems(input: $input) { id status inventory_model_id }
}
```

#### Example Variables
```json
{
  "input": {
    "inventory_model_id": 21,
    "inventoryitemable_type": "InventoryLocation",
    "inventoryitemable_id": 3,
    "items": [{
      "status": "FUNCTIONAL",
      "individual_inventory_item_fields": [
        { "inventory_model_field_id": 9, "value": "AA:BB:CC:00:11:22" }
      ]
    }]
  }
}
```

**Response Path:** `data.createInventoryItems[0].id`

**Status Values** (`InventoryItemStatus`): `FUNCTIONAL`, `FAILED`, `LOST`, `SOLD`. Where an item is deployed is its assignee (`inventoryitemable_type`), not its status. Change status with `updateInventoryItem(id, input: { status })` (input type `UpdateInventoryItemsMutationInput`, plural; `updateInventoryItems(ids, input)` does many). `updateInventoryItemStatus` is a different thing: it sets the monitored device `override_status`.

**Notes:** Model fields marked `unique: GLOBAL` (MACs, serials) reject duplicates case-insensitively: `items.0.individual_inventory_item_fields.0.value` "This field value is required to be unique, and it is already in use." Select `inventory_model_field_data { entities { id inventory_model_field_id value } }` on the result to get the field-data ID that IP assignments attach to.

---

### Delete Inventory Item

#### GraphQL Mutation
```graphql
mutation($id: Int64Bit!) { deleteInventoryItem(id: $id) { success } }
```

**Response Path:** `data.deleteInventoryItem.success`

**Notes:** Deletion **cascades**: the item's IP assignments (on its MAC field data) are deleted with it, with no error or warning (verified on dev 2026-10-02). Read `inventory_model_field_data { ip_assignments }` first if those IPs matter.

---

### Assign Inventory Items

#### GraphQL Mutation
```graphql
mutation($ids: [Int64Bit!]!, $input: AssignInventoryItemsMutationInput) {
  assignInventoryItems(ids: $ids, input: $input) { inventoryitemable_type inventoryitemable_id }
}
```

#### Example Variables
```json
{
  "ids": [9001, 9002],
  "input": {
    "inventoryitemable_type": "Address",
    "inventoryitemable_id": 999001
  }
}
```

**Response Path:** `data.assignInventoryItems`

**Assignee Types** (`InventoryitemableType`): `Address` (customer), `NetworkSite` (tower), `InventoryLocation` (warehouse), `InternalLocation`, `Vehicle`, `User`, `GenericInventoryAssignee`

---

## Network Site Mutations

### Create Network Site

#### GraphQL Mutation
```graphql
mutation($input: CreateNetworkSiteMutationInput) {
  createNetworkSite(input: $input) { id name height_in_meters addresses { entities { id latitude longitude } } }
}
```

#### Example Variables
```json
{
  "input": {
    "name": "Example Tower Site",
    "height_in_meters": 30,
    "address": {
      "line1": "123 Main St",
      "city": "St. George",
      "subdivision": "US_UT",
      "zip": "84770",
      "country": "US",
      "latitude": 37.0965,
      "longitude": -113.5684,
      "timezone": "AMERICADENVER"
    }
  }
}
```

**Response Path:** `data.createNetworkSite.id`

---

### Delete Network Site

#### GraphQL Mutation
```graphql
mutation($id: Int64Bit!) { deleteNetworkSite(id: $id) { success } }
```

**Response Path:** `data.deleteNetworkSite.success`

**Notes:** Refused while inventory is assigned ("This cannot be deleted while inventory items are assigned."); move or delete the items first. The site's own IP assignments are **not** a blocker: they're deleted along with it.

---

## DID Mutations

Assign a voice DID to an account and, optionally, to the account's voice service row:

```graphql
mutation($input: CreateDidAssignmentMutationInput) {
  createDidAssignment(input: $input) { id did_id account_id account_service_id }
}
```

```json
{ "input": { "did_id": 2, "account_id": 1234, "account_service_id": 88001 } }
```

- `updateDidAssignment(id, input: { account_service_id | unset_account_service_id })` moves the link; `deleteDidAssignment(id)` unassigns. Each assignment is kept as an `assigned_datetime`/`removed_datetime` row in `dids { did_assignment_histories }`.
- A DID already on another account fails ("This DID is currently assigned to another account and cannot be reassigned."): delete that assignment first.
- A voice service with a DID linked can't be removed ("Unassign the DID(s) first."), so the order is unlink or delete the DID assignment, then `deleteAccountService`.
- Adding a `type: VOICE` service needs `account_voice_service_details: [{ voice_service_generic_parameter_id, quantity }]` on `addServiceToAccount`, or it fails validation. The parameter IDs come from `voice_service_generic_parameters { entities { id description type voice_service_detail { service_id } } }`.
- Webhooks report these as `account.did.*` (SKILL.md → webhook noise).

---

## Geofence Mutations

```graphql
mutation($input: CreateGeofenceMutationInput) {
  createGeofence(input: $input) {
    id name applications
    polygons { entities { vertexes { entities { latitude longitude } } } }
  }
}
```

```json
{
  "input": {
    "name": "Example Service Area",
    "applications": ["SCHEDULING"],
    "vertexes": [[
      { "latitude": 37.10, "longitude": -113.60 },
      { "latitude": 37.10, "longitude": -113.55 },
      { "latitude": 37.07, "longitude": -113.55 }
    ]]
  }
}
```

- `vertexes` is a list of rings, and each inner list becomes its own polygon (at least 3 vertexes; no need to repeat the first point to close it). `applications`: `SCHEDULING`, `SERVICE_ELIGIBILITY`.
- `updateGeofence(id, input)`: sending `vertexes` **replaces all polygons**; leaving it out keeps them, so rename-only updates are safe.
- `deleteGeofence(id)` → `{ success }`. Polygons have no `id` field; select only `vertexes`.
- Requires `READ_GEOFENCE` to read back (missing from the production read token). Binding a fence to technician availability is done on `schedule_availabilities`, not here.

---

## Ticket Mutations

### Create Internal Ticket

#### GraphQL Mutation
```graphql
mutation($input: CreateInternalTicketMutationInput) {
  createInternalTicket(input: $input) { id subject status priority ticket_group_id due_date }
}
```

#### Example Variables
```json
{
  "input": {
    "subject": "New install",
    "description": "Schedule install for new account",
    "status": "OPEN",
    "priority": "MEDIUM",
    "ticket_group_id": 3,
    "ticketable_type": "Account",
    "ticketable_id": 1234,
    "ticket_category_ids": [],
    "due_date": "2026-09-01"
  }
}
```

**Response Path:** `data.createInternalTicket.id`

**Status Values** (`TicketStatus`): `OPEN`, `CLOSED`, `PENDING_INTERNAL`, `PENDING_EXTERNAL`, `MERGED`

**Priority Values** (`TicketPriority`): `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`

---

### Create Public Ticket (customer-facing)

`createPublicTicket(input: CreatePublicTicketMutationInput)` takes the same fields plus a **required `inbound_mailbox_id`** and `ticket_recipients: [{ name, email_address }]`. Sonar has no "department" field: each inbound mailbox carries its own `ticket_group_id` and default `priority`, so picking the mailbox picks the group. Read them with `inbound_mailboxes { entities { id name ticket_group_id priority } }` (the shared IW read token gets "Insufficient authorization to access resource." on it, 2026-11-18, so this needs a role that can read inbound mailboxes); never select the mailbox's `slack_webhook_url` (a secret, refused by `sonar.py`). The dev tenant has no inbound mailbox (one needs a verified sending domain with DKIM/SPF), so public tickets can't be created there yet (2026-09-28).

Customer replies go in with `createTicketReply(input: { ticket_id, body, incoming: true, author, author_email })`; reopening a closed ticket first is `updateTicket(id, input: { status: OPEN })`.

---

### Add Ticket Comment

Append a comment to an existing ticket (commonly paired with `createInternalTicket` to add detail beyond the description):

```graphql
mutation($input: CreateTicketCommentMutationInput) {
  createTicketComment(input: $input) { id }
}
```

Input: `{ ticket_id, body }`.

### Create Ticket Group

```graphql
mutation($input: CreateTicketGroupMutationInput) {
  createTicketGroup(input: $input) { id name enabled private }
}
```

Input: `name`, `enabled` and `private` are required; `user_ids` and `note` are optional. Used on dev to mirror a production group a workflow writes to (dev ids: `reference-data.md`, "Ticket groups and categories").

### Untrusted text in a ticket description or comment

`description` and comment `body` are HTML. Sonar **decodes HTML entities before it sanitises**, so escaping visitor text does not keep it as text: escaped `<a href>`, `<strong>`, `<b>` and `<img src>` were all stored as live markup (only `<script>` and `on*` attributes were stripped), and even double-escaped `&amp;lt;i&amp;gt;` came back as a live `<i>` (verified on dev 2026-10-10). When the text comes from a web form or any other untrusted source, replace `<` and `>` with look-alikes (`‹` `›`) and an `&` that starts an entity with `＆` before you escape and wrap it in your own `<p>`/`<b>`. `subject` is plain text and stored as typed.

Ticket description search is token-based: `+1…` phone fragments and whole email addresses don't match, so to find tickets by a contact detail, list the candidates (by group, category and status) and compare in code.

---

## Note Mutations

### Create Note

#### GraphQL Mutation
```graphql
mutation($input: CreateNoteMutationInput) {
  createNote(input: $input) { id message priority created_at }
}
```

#### Example Variables
```json
{
  "input": {
    "noteable_id": 1234,
    "noteable_type": "Account",
    "message": "Customer requested callback",
    "priority": "NORMAL"
  }
}
```

**Response Path:** `data.createNote.id`

**Noteable Types** (`NoteableType`): `Account`, `Contact`, `Job`, `NetworkSite`, plus many configuration types. Not `Ticket`: add to a ticket with `createTicketComment`.

**Priority Values** (`NotePriority`): `NORMAL`, `STICKY`, `STICKY_WITH_CONFIRMATION`

**Author:** the input has no user field, so the note is credited to the token's user. When a shared integration token writes on someone's behalf, put that person's name in the message.

`message` is HTML, like a ticket description: 38 of the 40 newest production account notes used `<p>`/`<strong>` markup (2026-10-22), so write labelled rows as `<p><strong>Label:</strong> value</p>`. The entity decoding under "Untrusted text in a ticket description or comment" was proven on tickets only; give untrusted text in a note the same look-alike treatment.

---

## Custom Field Mutations

### Update Entity Custom Fields

#### GraphQL Mutation
```graphql
mutation($entity_type: CustomfielddataableType!, $entity_id: Int64Bit!, $input: UpdateEntityCustomFieldsMutationInput) {
  updateEntityCustomFields(
    customfielddataable_type: $entity_type
    customfielddataable_id: $entity_id
    input: $input
  ) { custom_field_id value }
}
```

#### Example Variables
```json
{
  "entity_type": "Account",
  "entity_id": 1234,
  "input": {
    "custom_field_data": [
      { "custom_field_id": 9, "value": "Example Value" }
    ]
  }
}
```

**Response Path:** `data.updateEntityCustomFields`

**Entity Types:** `Account`, `GenericInventoryAssignee`, `NetworkSite`, `Job`

It merges by `custom_field_id`: pass only the fields you mean to change. The entity's other rows stay as they are (verified on dev and prod 2026-10-22: writing one opt-out field left a sibling's `"0"` row and an unrelated text field untouched). The response lists only the fields you sent.

---

## See Also

- [mutations-accounts.md](mutations-accounts.md) - Account billing and status mutations
- [mutations-entities.md](mutations-entities.md) - Contact, address, service mutations
- [queries-operations.md](queries-operations.md) - Query patterns for jobs, inventory, IP
- [reference-data.md](reference-data.md) - ID lookups and constants
