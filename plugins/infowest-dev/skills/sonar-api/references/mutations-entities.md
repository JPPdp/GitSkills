# Sonar Entity Mutations - Contacts, Addresses, Services

CRUD operations for entities related to accounts. For core service add/remove mutations, see [SKILL.md](../SKILL.md). For account-level mutations, see [mutations-accounts.md](mutations-accounts.md).

---

## Address Mutations

### Create Serviceable Address

Create a new serviceable address (standalone, not yet linked to an account).

#### GraphQL Mutation
```graphql
mutation($input: CreateServiceableAddressMutationInput) {
  createServiceableAddress(input: $input) {
    id line1 line2 city county subdivision zip country latitude longitude
  }
}
```

#### Example Variables
```json
{
  "input": {
    "line1": "123 Main St",
    "city": "St. George",
    "subdivision": "US_UT",
    "zip": "84770",
    "country": "US",
    "latitude": 37.0965,
    "longitude": -113.5684
  }
}
```

**Response Path:** `data.createServiceableAddress.id`

**Notes:**
- Use `validate_address` query first to standardize and geocode
- Omit `line2` when there is no unit: an empty string fails validation ("The line 2 field cannot be empty when submitted.")
- `county` is derived from the coordinates (returned as e.g. `COUNTY_49053`); new addresses start at `address_status_id` 1
- `subdivision` format: `US_UT`, `US_NV`, `US_AZ`
- Latitude/longitude are numeric (no quotes)

---

### Update Address

Update address fields for an existing address. There is no generic `updateAddress`: use `updateServiceableAddress` for a `PHYSICAL` address and `updateMailingAddress` (input `UpdateMailingAddressMutationInput`: line1/line2/city/subdivision/zip/country only) for a `MAILING` one.

#### GraphQL Mutation
```graphql
mutation($address_id: Int64Bit!, $input: UpdateServiceableAddressMutationInput) {
  updateServiceableAddress(id: $address_id, input: $input) {
    id line1 line2 city subdivision zip latitude longitude
  }
}
```

#### Example Variables
```json
{
  "address_id": 999001,
  "input": {
    "line1": "123 Main St",
    "city": "St. George",
    "subdivision": "US_UT",
    "zip": "84770"
  }
}
```

**Response Path:** `data.updateServiceableAddress.id`

**Notes:** Only include fields being updated; clear optional fields with the `unset_*` flags (`unset_line2: true`) rather than sending null. Cannot change address type (PHYSICAL vs MAILING).

---

### Update Address Coordinates

Update geocoding for a serviceable address.

#### GraphQL Mutation
```graphql
mutation($address_id: Int64Bit!, $input: UpdateServiceableAddressMutationInput) {
  updateServiceableAddress(id: $address_id, input: $input) { id latitude longitude county }
}
```

#### Example Variables
```json
{
  "address_id": 999001,
  "input": {
    "latitude": 37.0965,
    "longitude": -113.5684
  }
}
```

**Response Path:** `data.updateServiceableAddress`

**Notes:** `county` is readable but not an input field; Sonar derives it (and `fips`) from the location, so set coordinates and re-read. Latitude/longitude are numeric values (no quotes).

---

## Contact Mutations

### Create Contact

Create a new contact with phone numbers for an account.

#### GraphQL Mutation
```graphql
mutation($input: CreateContactMutationInput) {
  createContact(input: $input) {
    id name role email_address
    phone_numbers { entities { id number phone_number_type_id sms_opt_in } }
  }
}
```

#### Example Variables
```json
{
  "input": {
    "contactable_type": "Account",
    "contactable_id": 1234,
    "name": "Jane Example",
    "role": "PRIMARY",
    "email_address": "jane@example.com",
    "email_category_ids": [2, 3, 4, 5],
    "phone_numbers": [
      {
        "number": "4355550100",
        "phone_number_type_id": 4,
        "country": "US"
      }
    ]
  }
}
```

**Response Path:** `data.createContact.id`

#### Email Categories

`email_category_ids` on `createContact` and `updateContact` replaces the whole list: setting `[2, 3]` and then `[4]` leaves `[4]`, and `[]` clears it (dev, 2026-09-28). To add or remove one category, read the contact's current list first and send the complete result. The four categories are 2 Financial, 3 General, 4 Services and 5 OutageNotification, all `default: true`, but the list is stored per contact and Sonar sends by the stored list, so some older contacts carry only 2 and 3 (IW production, 2026-11-05). That is most of them: about a quarter of IW's account contacts carry 5 (22,413 of 87,783, against 79,424 with 2; counted with a `reverse_relation_filters` on `email_categories`, 2026-11-18), and the rest won't get outage email. Don't assume a contact has the defaults; read them.

#### Contact Roles

`role` is a free-text `String`, not an enum, and is empty on nearly every InfoWest contact; `"PRIMARY"` above is just a sample value. The main contact is the one with `primary: true` (`reference-data.md`, Contact Roles).

#### Phone Number Type IDs

| ID | Type | Notes |
|----|------|-------|
| 1 | Work | Office number |
| 2 | Home | Residential |
| 3 | Fax | Fax machine |
| 4 | Mobile | Required for SMS |

**Notes:** `sms_opt_in` defaults to false here; use `updatePhoneNumber` to enable. (`createAccount`'s `primary_contact.phone_numbers` does accept `sms_opt_in: true` directly.) Multiple phone numbers can be included in the array.

---

### Update Phone SMS Opt-In

Enable or disable SMS notifications for a phone number.

#### GraphQL Mutation
```graphql
mutation($phone_id: Int64Bit!, $sms_opt_in: Boolean!) {
  updatePhoneNumber(id: $phone_id, input: { sms_opt_in: $sms_opt_in }) {
    id number sms_opt_in
  }
}
```

#### Example Variables
```json
{
  "phone_id": 55001,
  "sms_opt_in": true
}
```

**Response Path:** `data.updatePhoneNumber.sms_opt_in`

**Notes:** Only works for Mobile phone numbers (type_id 4). Customer consent required before enabling.

---

## Service Mutations

### Add One-Time Service

Add a one-time charge or credit to an account.

#### GraphQL Mutation
```graphql
mutation($input: CreateAccountOneTimeTransactionMutationInput) {
  createAccountOneTimeTransaction(input: $input) { id amount description }
}
```

#### Example Variables
```json
{
  "input": {
    "account_id": 1234,
    "service_id": 42,
    "quantity": 1
  }
}
```

**Response Path:** `data.createAccountOneTimeTransaction[0].id` (returns a list of transactions, not one object)

**Notes:**
- Amount comes from the service definition unless you pass `price_override` (cents); `description` optionally overrides the line text
- Use for installation fees, equipment charges, adjustments
- Amount is in **cents** (e.g., 4999 = $49.99)

---

### Update Service Price Override

Set a custom price for an account's recurring service.

#### GraphQL Mutation
```graphql
mutation($unique_service_id: Int64Bit!, $input: UpdateAccountServiceMutationInput) {
  updateAccountService(id: $unique_service_id, input: $input) {
    id price_override price_override_reason
  }
}
```

#### Example Variables (Set Override)
```json
{
  "unique_service_id": 88001,
  "input": {
    "price_override": 4999,
    "price_override_reason": "Retention offer"
  }
}
```

#### Example Variables (Remove Override)
```json
{
  "unique_service_id": 88001,
  "input": { "unset_price_override": true }
}
```

**Response Path:** `data.updateAccountService.price_override`

**Notes:**
- `price_override` is in **cents** (e.g., 4999 = $49.99)
- Always provide a `price_override_reason` for audit purposes
- `unique_service_id` is the account_service ID, not the service definition ID

---

### Add Package

Add a service package to an account.

#### GraphQL Mutation
```graphql
mutation($input: AddPackageToAccountMutationInput) {
  addPackageToAccount(input: $input) { id unique_package_relationship_id }
}
```

#### Example Variables
```json
{
  "input": {
    "account_id": 1234,
    "package_id": 7
  }
}
```

**Response Path:** `data.addPackageToAccount[0].unique_package_relationship_id`

**Notes:** Packages bundle multiple services. Returns a **list** of `AccountService` rows, one per service in the package, all sharing the same `unique_package_relationship_id` (a string like `6ac0192b9dc050.51716664`) needed for removal. A package containing a DATA service replaces the account's current DATA service (see SKILL.md → Services).

---

### Remove Package

Remove a service package from an account.

#### GraphQL Mutation
```graphql
mutation($unique_package_id: String!, $prorate: Boolean) {
  deleteAccountPackage(
    unique_package_relationship_id: $unique_package_id
    input: { prorate: $prorate }
  ) { success }
}
```

#### Example Variables
```json
{
  "unique_package_id": "abc123",
  "prorate": true
}
```

**Response Path:** `data.deleteAccountPackage.success`

**Notes:**
- Uses `unique_package_relationship_id` (String), not a numeric ID
- `prorate: true` creates prorated credits for unused service time
- `prorate: false` ends at next billing cycle

---

## See Also

- [SKILL.md](../SKILL.md) - Core service add/remove mutations
- [mutations-accounts.md](mutations-accounts.md) - Account billing mutations
- [queries-entities.md](queries-entities.md) - Entity query patterns
- [reference-data.md](reference-data.md) - ID lookups and constants
