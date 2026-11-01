# Sonar Reference Data

Quick lookup tables for Sonar ID values used in queries and mutations.

---

## Account Status IDs

Read from the live tenant's `account_statuses` (all 21 rows, verified 2026-09-30). Earlier versions of this table listed 1 Active / 4 Lead, which doesn't match the tenant; the self-service portal creates signups with 1 and activates with 2.

| ID | Status | Description |
|----|--------|-------------|
| 1 | Lead | Prospective customer (new signups and most web leads start here) |
| 2 | Active | Billing and services active (the self-service portal activates with 2) |
| 3 | Inactive | Account closed |
| 4 | Hold | Services on hold |
| 5 | Suspend | Services suspended (non-payment) |
| 6 | Pending Collections | |
| 7 | Sent To Collections | |
| 8 | Inactive - Failed Install | |
| 9 | AWI: Deliquent | (spelled this way in Sonar) |
| 10 | AWI: Snowbird | |
| 11 | AWI: Inactive Balance | |
| 12 | Conversion Scheduling Needed | Billing active |
| 13 | Last Chance - Conversion Scheduling Needed | Billing active |
| 14 | Lead - No LoS | Lead with no line of sight (wireless) |
| 15 | Pre-Signup | Started signup, not finished |
| 16 | Snowbird Active | Billing active |
| 17 | Delinquent | Billing active; unused (0 accounts, 2026-10). Delinquency is the `is_delinquent` flag, not this status |
| 18 | Lead - Pending Install | Sold, waiting on install |
| 19 | Disconnect | |
| 20 | Lead - Lost | Lead that didn't buy |
| 53 | Lead - Pre-installed Ready | Pre-wired unit account waiting for a resident (MDU/new construction) |

**"Active" is not just ID 2.** Five statuses have `activates_account = true`: 2, 12, 13, 16, 17. Filtering `account_status_id: 2` for "active customers" silently drops snowbirds and pending conversions (status 17 is unused; delinquency is the `is_delinquent` flag); filter on the set, or join `account_status { activates_account }`.

None of the Lead statuses activate billing. Sonar has no separate prospect object: a lead is an Account in a Lead status. Re-check with `account_statuses { entities { id name activates_account } }` before relying on IDs above 5.

**Usage in Query:**
```graphql
accounts(account_status_id: 2) { entities { id name } }  # 2 = Active only, not every billing-active status
```

**Usage in Mutation:**
```graphql
mutation { updateAccount(id: $id, input: { account_status_id: 5 }) { id } }  # 5 = Suspend
```

---

## Account Type IDs

Read from the live tenant's `account_types` (verified 2026-10-01). Each row also carries a `type` of `RESIDENTIAL` or `COMMERCIAL`; filter on that when you mean "all business accounts", since five IDs are commercial.

| ID | Type | `type` |
|----|------|--------|
| 1 | Residential | RESIDENTIAL |
| 2 | Commercial | COMMERCIAL |
| 3 | Commercial - No Late Fees | COMMERCIAL |
| 4 | Commercial - No Delinquent | COMMERCIAL |
| 5 | Commercial - No Delinquent Or Late Fees | COMMERCIAL |
| 6 | AWI: Employee | RESIDENTIAL |
| 7 | AWI: Reseller | COMMERCIAL |
| 8 | Underline - Residential | RESIDENTIAL |
| 9 | Underline - Commercial | COMMERCIAL |

---

## Address Status IDs

`address_statuses`, an InfoWest install-readiness pipeline (verified 2026-10-01). Nearly every address is `1 Default`; the counts show which statuses are actually in use.

| ID | Status | Addresses |
|----|--------|-----------|
| 1 | Default | ~238K |
| 35 | Pre-wired for 1G | 572 |
| 80 | Pre-wired for 2G | 159 |
| 73 | No Fiber Optic Infrastructure Installed \| Fiber Engineering Needed | 0 |
| 74 | Fiber Optic Infrastructure Installed \| Drop Needed | 0 |
| 75 | ... \| Drop Complete \| Installation Needed | 19 |
| 76 | ... \| Installation Complete \| Remote Activation Ready | 13 |
| 77 | Switch On Site \| CAT5 Cable Run \| Installation Needed | 0 |
| 78 | Wireless Antenna Installation Needed | 1 |
| 79 | Wireless Antenna Installed \| Remote Activation Ready | 0 |

---

## Phone Number Type IDs

| ID | Type |
|----|------|
| 1 | Work |
| 2 | Home |
| 3 | Fax |
| 4 | Mobile |

**Usage in Contact Creation:**
```json
{
  "phone_numbers": [
    {"number": "4355550134", "phone_number_type_id": 4, "country": "US"}
  ]
}
```

**Preferred-number priority** (which number to text/call first): Mobile (4) → Home (2) → Work (1) → Fax (3). Always check `sms_opt_in` before SMS.

---

## InfoWest Tenant IDs (custom fields, groups, templates)

Hardcoded IDs observed in production InfoWest Sonar integrations. Verify in Sonar UI before reuse — these are tenant-specific, not Sonar constants.

### Custom Field IDs

| ID | Entity | Field |
|----|--------|-------|
| 9 | Account | Sales Person (`TEXT` dropdown: `enum_options` holds the allowed names) |
| 10 | Account | Security question |
| 11 | Account | Security answer |
| 12 | Account | Referral source |
| 135 | Account | Promo code |
| 173 | Account | `[Underline] Account ID`: Underline's account UUID on Underline partner accounts (types 8/9; see `underline.md`) |
| 256 | Address | Address source (AddressDB/Google) |
| 262 | Account | Cancel reason ("CANCELLATION \| Key Decision Factor") |

**Marketing opt-outs** (`BOOLEAN` on Account, unchecked by default; devops/infowest-com#137). A checked box means the customer asked to be left out of that channel, so read only `value === "1"` as opted out: an account never touched has no row, and a cleared box leaves a `"0"` row.

| Prod ID | Dev ID | Field | Read by |
|----|----|-------|---------|
| 310 | 107 | Opt-out: Advertising audiences | `sonar-customer-list` (left out of ad audiences) |
| 311 | 108 | Opt-out: Marketing calls | Sales and billing, before an outbound offer call |
| 312 | 109 | Opt-out: Marketing email | Marketing email sends |
| 313 | 110 | Opt-out: Marketing mail | Mailing-list exports |

### Other IDs

| ID | What |
|----|------|
| contract_template_id 37 | Business signup contract template |
| company_id 1 | InfoWest (required on `createAccount`) |
| email_category_ids [2,3,4,5] | Default contact email categories on signup (2 Financial, 3 General, 4 Services, 5 OutageNotification); the list replaces wholesale, see `mutations-entities.md` |
| role_ids 24-27 | Installer/technician user roles |

### Ticket groups and categories

Tickets have no "type" field (querying `type` on `Ticket` fails with `Cannot query field "type"`); when staff docs say "Type = Sales" they mean the ticket group. The assignee is `user_id` / `user { name }`, and an unassigned ticket has `user_id: null`. IDs below as of 2026-10-06; membership changes, so read it live with `ticket_groups { entities { id name users { entities { name } } } }` and the full category list with `ticket_categories { entities { id name } }` (about 170 rows, mostly support triage tags).

| ticket_group_id | Name / use |
|----|------|
| 3 | Support |
| 4 | Billing (CSRs) |
| 10 | Contracts |
| 11 | Security Ops: Service Calls |
| 13 | Residential Sales: self-service install/error tickets and residential web leads; tickets here often have no account attached. Site form emails ("New submission from …") arrive through inbound mailbox 7 and land **unassigned**; reps claim them by assigning themselves |
| 15 | VoIP Orders (provisioning, not sales) |
| 54 | IT Tickets |
| 58 | Escalations |
| 96 | Business Sales |
| 130 | Cancellations |

| ticket_category_id | Name |
|----|------|
| 15 | SALES: Leads |
| 16 | SALES: Other |
| 175 | SALES: Follow Up (the close-out category in Sales' two-attempt cadence) |
| 128 | FIBER \| Utopia |
| 157 | FIBER \| Underline |
| 248 | WEBSITE \| Intake (every infowest.com intake ticket) |
| 249 | WEBSITE \| Needs Review (intake tickets whose address lookup needs a person) |

Dev has its own, much shorter lists (2026-10-22): groups 1 Field Ops Service Calls: St. George, 2 Residential Sales, 3 Security Ops: Service Calls, 4 Billing; categories 2 SALES: Leads, 3 WEBSITE \| Intake, 4 FIBER \| Utopia, 5 FIBER \| Underline, 6 WEBSITE \| Needs Review. A group or category that exists only in production has to be created on dev before a test can write to it.

A ticket's GUI link is `https://infowest.sonar.software/app#/tickets/show/<id>` (`infowest-dev` for dev); `#/tickets/<id>` without `show` opens no ticket. Verified in a browser 2026-10-15; other entities' link formats are unverified, so check one in the browser before building links to them.

Recent tickets in one group: `tickets(ticket_group_id: 13, search: [{datetime_fields: [{attribute: "created_at", operator: GTE, search_value: "2026-01-01T00:00:00Z"}]}], paginator: {page: 1, records_per_page: 500})`.

### Environments

| Instance | Endpoint |
|----------|----------|
| Production | `https://infowest.sonar.software/api/graphql` |
| FFH (separate tenant) | `https://ffh.sonar.software/api/graphql` |
| Dev | `https://infowest-dev.sonar.software/api/graphql` |

**Env var convention:** use `SONAR_URL` + `SONAR_TOKEN` for InfoWest and `SONAR_FFH_URL` + `SONAR_FFH_TOKEN` for the separate Fiber Fast Homes tenant (`https://ffh.sonar.software/api/graphql`; every ID in this file is InfoWest's, not FFH's). For the dev instance use `SONAR_DEV_URL` + `SONAR_DEV_TOKEN` (never reuse the production names for dev), and run any mutation or write test only against that pair. Some existing InfoWest codebases instead use `SONAR_HOST` or `SONAR_KEY` for the same two values — check which pair a given codebase reads before assuming `.env` keys line up.

---

## Technology Codes (FCC BDC)

| Code | Technology | Description |
|------|------------|--------------|
| 50 | Fiber | FTTH/FTTP |
| 70 | Unlicensed Wireless | 5/6/60 GHz |
| 71 | Licensed Wireless | CBRS PAL, 28 GHz |
| 72 | GAA CBRS | 3 GHz |

**FCC BDC Priority:** 71 > 72 > 70 (only ONE wireless code per location_id)

**Used in:** `service.data_service_detail.technology_code`

---

## Contact Roles

`Contact.role` is a free-text `String`, not an enum, and it is empty on nearly every InfoWest contact (998 of a 1,000-contact sample, 2026-10). Don't branch on role values; use `primary: true` to find the main contact.

---

## Priority Levels

### Notes (`NotePriority`)
| Priority | Usage |
|----------|-------|
| `NORMAL` | Standard |
| `STICKY` | Pinned to the top of the entity's notes |
| `STICKY_WITH_CONFIRMATION` | Pinned, and staff must acknowledge it |

### Tickets (`TicketPriority`)
| Priority | Usage |
|----------|-------|
| `LOW` | Non-urgent |
| `MEDIUM` | Standard |
| `HIGH` | Urgent |
| `CRITICAL` | Highest |

---

## Subnet Types

| Type | Description |
|------|-------------|
| `ACCOUNT` | Customer IP space |
| `NETWORK` | Infrastructure IPs |
| `EXCLUDED` | Reserved ranges |
| `MIXED` | Combination |

---

## State/Province Subdivisions

Format: `{COUNTRY}_{REGION}` -- applies to **every** country Sonar has
accounts in, not just the US. Confirmed live 2026-07-27 (a real sync
pull surfaced non-US accounts).

**Examples:**
- `US_UT` - Utah
- `US_NV` - Nevada
- `US_AZ` - Arizona
- `US_CA` - California
- `CA_AB` - Canada / Alberta
- `CH_AR` - (non-US, real value observed live -- country/region pairing
  not independently verified beyond the raw code)

**Parsing gotcha:** don't strip a hardcoded `^US_` prefix expecting every
value to match that shape -- a real, non-trivial fraction of accounts can
carry non-US subdivisions, and the FULL string (`CA_AB`, 5 chars) will
overflow any downstream `character(2)`-typed state column if only `US_` is
stripped. Take the LAST underscore-joined segment generically instead:
split on `_` and use the last segment.

**Validation:** Use `validate_address` query before storing.

---

## Currency Notes

**All monetary values in Sonar are stored in cents.**

| Field Value | Actual Amount |
|-------------|---------------|
| 4999 | $49.99 |
| 10000 | $100.00 |
| 150 | $1.50 |

Divide by 100 (and round/format to 2 decimals) for display, e.g. `f"{amount / 100:.2f}"` in Python.

---

## Common Entity Types (__typename)

| Type | Description |
|------|-------------|
| `Account` | Customer account |
| `Contact` | Person on account |
| `Address` | Physical/mailing address |
| `Ticket` | Support ticket |
| `Job` | Scheduled work |
| `Service` | Service template |
| `AccountService` | Service on account |
| `InventoryItem` | Equipment |
| `NetworkSite` | Tower/POP location |

---

## See Also

- [SKILL.md](../SKILL.md) - Core operations
- [queries-accounts.md](queries-accounts.md) - Account queries
- [mutations-accounts.md](mutations-accounts.md) - Account mutations
- [client-patterns.md](client-patterns.md) - Client code patterns
