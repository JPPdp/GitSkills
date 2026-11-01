# Sonar Account Mutations

Account creation, billing parameters, payments, and payment methods. For core account mutations (status changes, group assignments, service add/remove, notes), see [SKILL.md](../SKILL.md).

---

## Create Account

Full account creation with primary contact, custom fields, and an already-created serviceable address. This is the production signup shape used for customer self-service signup and internal account management tooling.

### GraphQL Mutation

```graphql
mutation($account: CreateAccountMutationInput) {
  createAccount(input: $account) {
    id
    name
    account_type_id
    account_status_id
    contacts { entities { id } }
    next_bill_date
  }
}
```

### Variables

```json
{
  "account": {
    "company_id": 1,
    "name": "Jane Example",
    "account_status_id": 1,
    "account_type_id": 1,
    "serviceable_address_id": 999001,
    "primary_contact": {
      "name": "Jane Example",
      "email_address": "jane@example.com",
      "email_category_ids": [2, 3, 4, 5],
      "phone_numbers": [
        { "number": "4355550100", "phone_number_type_id": 4, "country": "US", "sms_opt_in": true }
      ]
    },
    "custom_field_data": [
      { "custom_field_id": 9, "value": "Salesperson Name" }
    ]
  }
}
```

### Key points

- `primary_contact` is a nested `CreatePrimaryContactMutationInput` — contact, phones, and email categories all create in one mutation.
- Without `mailing_address`, the account gets a PHYSICAL address only (no auto MAILING copy). A Lead (status 1) starts with `next_bill_date` and `bill_day` null; moving it to an active status (e.g. 2) stamps `activation_date` = today and, under the default `ANNIVERSARY_BILL_DAY` mode, `next_bill_date` one month out.
- Two-step flow: `createServiceableAddress` FIRST, pass its `id` as `serviceable_address_id`. Omit the field for a lead with no serviceable address yet.
- Selecting `contacts { entities { id } }` in the return gives you the new contact ID immediately (needed for downstream write-back to a related custom field).
- **Parameterize the mutation.** String-interpolating user input directly into the query is a live injection risk. Always use `$variables`.
- Full signup provisioning sequence (verified in production, self-service signup flow): `createServiceableAddress` → `createAccount` → `createCreditCard` → `addServiceToAccount`/`addPackageToAccount` → `createContract` → `createInternalTicket` (install) → activate via `updateAccount { account_status_id: 2 }`.

---

## Create Payment (record external payment)

Record a check/wire/external payment against an account.

### GraphQL Mutation

```graphql
mutation($input: CreatePaymentMutationInput) {
  createPayment(input: $input) {
    successful
  }
}
```

### Variables

```json
{
  "input": {
    "account_id": 1234,
    "payment_type": "CHECK",
    "apply_to_open_invoices": true,
    "reference": "check #4521",
    "amount": 5000
  }
}
```

- `amount` is in CENTS.
- `payment_type` enum: `CHECK`, `WIRE`, etc.
- Return field is `successful` (boolean), not `id`.
- With no open invoices the payment sits as an unapplied credit (`payments { amount_remaining }` = full amount). Undo with `deletePayment(id)`; read the ID back from `payments` since the mutation doesn't return it.

---

## Charge a Card on File (createCreditCardPayment)

Immediately charge a stored credit card. Used by self-service signup.

### GraphQL Mutation

```graphql
mutation($input: CreateCreditCardPaymentMutationInput) {
  createCreditCardPayment(input: $input) {
    id
    amount
    status
    successful
    payment_tracker_id
  }
}
```

### Variables

```json
{
  "input": {
    "credit_card_id": 5678,
    "amount": 4999,
    "email_payment_receipt": true,
    "apply_to_open_invoices": true,
    "payment_tracker_id": "3f6c2a9e-0000-4000-8000-000000000001"
  }
}
```

**This moves real money.** Amount in cents. Verify the write landed (silent-200 rule applies) AND confirm business authorization before automating.

- Read `successful` and `status` (`PENDING` / `FAILED` / `SUCCEEDED`) on the returned Payment rather than treating a non-null result as paid; payments can be recorded as failed.
- **`payment_tracker_id` is unique per tenant**: a second payment with the same value fails validation with "A payment with the same tracker ID has already been created." (verified with `createPayment` on dev, 2026-09-28; `createCreditCardPayment` and `createBankAccountPayment` take the same optional field). The mutations have no other idempotency key, so send a UUID you've stored before calling, and never retry a payment that timed out: it may have gone through. Look it up by tracker ID first (root `payments(payment_tracker_id: $id) { entities { id account_id successful status } }`; the same argument works on `Account.payments`), and charge again only if it isn't there.
- `createBankAccountPayment(input: { bank_account_id, amount, apply_to_open_invoices, ... })` is the bank equivalent, with the same fields otherwise. Only the card input also takes `charge_origin` (`ChargeOrigin`: `AUTOPAY`, `ISP`, `CUSTOMER`); the bank input has no such field.

---

## Create Credit Card (payment method + autopay)

```graphql
mutation($card: CreateCreditCardMutationInput) {
  createCreditCard(input: $card) {
    id
  }
}
```

Input includes `account_id` (the account), `name_on_card`, `card_number`, `cvv2`, `expiration_month`, `expiration_year`, `auto` (boolean, required: **enrolls the card in autopay**), and billing address fields. `card_number` and `cvv2` are the `Numeric` scalar: send them as digit strings so a leading zero in a CVV survives.

**PCI note**: raw PANs should only transit server-side flows that already handle card data (e.g. a hardened customer portal). Don't route card numbers through general-purpose automation unless that path has been explicitly approved. The schema also has `createTokenizedCreditCard` / `createTokenizedBankAccount`, which take a processor `token` and the masked number in place of the raw one, but they need a token to start from. The iwportal rebuild found no client-side tokenization in SonarPay, InfoWest's processor (its finding, not re-checked here), so it sends the raw numbers server-side through `createCreditCard` / `createBankAccount`; Sonar passes them to SonarPay and keeps the token and masked number.

**Enabling autopay on one card turns it off on the other.** `updateCreditCard(id, input: { auto: true })` turned autopay off on the account's other card, with no error and nothing in the response to say so (verified on IW production 2026-11-18, card to card, on a test account). Re-read the account's `credit_cards` and `bank_accounts` after the change rather than assuming the rest kept their setting. Whether a bank account and a card exclude each other the same way is untested.

Reading stored methods: `accounts → credit_cards { entities { id masked_number token customer_profile_id } }` and `bank_accounts { entities { id masked_account_number } }`. The `token`/`customer_profile_id` are payment-processor tokens — treat as sensitive.

---

## Create One-Time Transaction

Immediate one-off charge (not a recurring service):

```graphql
mutation($input: CreateAccountOneTimeTransactionMutationInput) {
  createAccountOneTimeTransaction(input: $input) {
    id
  }
}
```

Input: `{ account_id, service_id, quantity, description?, price_override? }`. `service_id` is a one-time service definition (`services` with `type: ONETIME`), and the price override is in cents. Full shape: [mutations-entities.md](mutations-entities.md) → Add One-Time Service.

---

## Create Contract

Send a contract (the GUI calls them "agreements") for signature from a template (e.g. self-service business signup uses a dedicated contract template ID):

```graphql
mutation($input: CreateContractMutationInput) {
  createContract(input: $input) {
    id name term_in_months expiration_date unique_link_key handwritten_signature_id
  }
}
```

```json
{
  "input": {
    "account_id": 1234,
    "contact_id": 5678,
    "contract_template_id": 37,
    "custom_message": "Please review and sign"
  }
}
```

Lifecycle (verified on dev 2026-10-02, prod counts 2026-10):

- **`contact_id` is required.** It's the signer, and the contract is emailed to that contact. Leaving it out fails variable validation.
- The contract **snapshots the template** at creation: `name`, `body` and `term_in_months` are copied, and later template edits don't reach existing contracts. Only `custom_message` can be changed afterward (`updateContract(id, input: { custom_message | unset_custom_message })`).
- **Signing happens only through the customer's link** (`unique_link_key`). The API has no sign mutation (`createSignature` is for email signatures). Signed means `handwritten_signature_id` is set; read `handwritten_signature { signer_name signer_ip created_at contact_email_address }` for the audit trail. `expiration_date` stays null until signing, then becomes signing date + the term (null for templates without a term). Prod has ~35.8K contracts, 34.6K of them signed.
- `resendContract(id)` re-emails the contact. `deleteContract(id)` works on an unsigned contract (signed-contract deletion untested).
- Unsigned contracts: `contracts(search: [{ unset_fields: ["handwritten_signature_id"] }])`.

### Contract templates

`contract_templates { entities { id name enabled term_in_months body contracts { page_info { total_count } } } }`. Write with `createContractTemplate(input: { name, body, term_in_months?, company_id?, ticket_group_id? })` (`body` is HTML) and `updateContractTemplate(id, input)`. A template that has any contracts can't be deleted ("You may disable it instead"): set `enabled: false`, after which `createContract` rejects it ("The selected agreement template ID is invalid"). Prod has 25 templates, 13 enabled.

---

## Delete Discount

```graphql
mutation($id: Int64Bit!, $input: DeleteTransactionMutationInput) {
  deleteDiscount(id: $id, input: $input) {
    success
  }
}
```

Input takes a required `message` (audit reason). Destructive — reverses a credit on the account; confirm before automating.

## Delete vs reverse a debit

- **Uninvoiced** debit (`invoice_id: null`): `deleteDebit(id, input: { message })`. `reverseDebit` refuses it with "This debit is not associated with an invoice, and should be deleted rather than being reversed."
- **Invoiced** debit: `reverseDebit(id, input: { message })`.
- The `input` argument on both is nullable in the schema but required at runtime: omitting it returns `The "input" object is missing and is required.`

## Archive Account

`archiveAccount(id)` returns `{ id archived_at }` and is refused while the balance is above zero ("Account has a remaining balance. Please ensure account balance is $0.00 or less"), so clear debits first. `unarchiveAccount(id)` reverses it. Archiving leaves the serviceable address attached (`deleteServiceableAddress` on it fails with "This address is in use") and blocks `updateContact` on the account's contacts (SKILL.md).

---

## Update Billing Parameters

Modify billing cycle configuration including bill day, auto-pay settings, and tax exemption. These fields live on the account's `account_billing_parameter` object and are written with `updateAccountBillingParameter` (keyed by `account_id`). `UpdateAccountMutationInput` has none of them: sending `bill_day` to `updateAccount` fails input validation.

### GraphQL Mutation

```graphql
mutation($account_id: Int64Bit!, $input: UpdateAccountBillingParameterMutationInput) {
  updateAccountBillingParameter(account_id: $account_id, input: $input) {
    id
    bill_day
    bill_day_mode
    auto_pay_day
    auto_pay_days
    print_invoice
    tax_exempt
    grace_until
  }
}
```

### Example Variables

```json
{
  "account_id": 1234,
  "input": {
    "bill_day": 15,
    "grace_until": "2026-09-15"
  }
}
```

### Common Billing Fields

| Field | Type | Description |
|-------|------|-------------|
| `bill_day` | Int | Day of month for billing |
| `bill_day_mode` | `BillDayModeOption` | `FIXED`, `ANNIVERSARY_INVOICE_DAY`, `ANNIVERSARY_BILL_DAY`, `FLEXIBLE_INVOICE_DAY`, `FLEXIBLE_BILL_DAY` |
| `auto_pay_day` | `BillingParameterDayOption` | Anchor for auto-pay: `BILL_DAY` or `INVOICE_DAY` (not a day number) |
| `auto_pay_days` | Int | Days after the anchor that auto-pay runs |
| `due_days` / `grace_days` | Int | Days until due / grace before delinquency |
| `print_invoice` | Boolean | Whether to print/mail invoices |
| `tax_exempt` | Boolean | Tax exempt status |
| `grace_until` | Date | Grace period end date (YYYY-MM-DD); clear with `unset_grace_until: true` |
| `prorate` | Boolean | Input only: prorate when the cycle changes |

`billing_default_id` is readable on the parameter object but not settable here.

**After activation**: `bill_day_mode` is locked ("You cannot change the bill day mode once an account has been activated."), but `bill_day` alone can still change, and `next_bill_date` moves to the next occurrence of the new day.

### Use Case

Update billing parameters when customer requests a different billing cycle or payment date. Setting `grace_until` temporarily prevents suspension for delinquent accounts.

---

## Create Invoice

Generate an invoice from unbilled debits.

### GraphQL Mutation

```graphql
mutation($input: CreateInvoiceMutationInput) {
  createInvoice(input: $input) {
    id
    date
    remaining_due
    due_date
  }
}
```

### Example Variables

```json
{
  "input": {
    "debit_ids": [45012, 45013, 45014],
    "date": "2026-08-26"
  }
}
```

### Input Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `debit_ids` | [Int64Bit!] | Yes | Array of debit IDs to include |
| `date` | Date | Yes | Invoice date (YYYY-MM-DD) |

### Note on debit_ids Format

The `debit_ids` field expects an array of integers. When building it from a prior query result, map the debit entities to their `id` field:

```
debit_ids = [d.id for d in accounts.entities[0].debits.entities]
```

### Use Case

Create mid-cycle invoices for immediate charges or consolidate multiple debits into a single invoice for customer convenience.

---

## See Also

- [SKILL.md](../SKILL.md) - Core account mutations (status, groups, services, notes)
- [queries-accounts.md](queries-accounts.md) - Account query patterns
- [reference-data.md](reference-data.md) - Status IDs and constants
