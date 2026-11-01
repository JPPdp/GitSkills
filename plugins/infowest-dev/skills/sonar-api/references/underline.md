# Underline partner accounts: billing, remittance, who is behind

Underline is a partner ISP in Colorado Springs that resells InfoWest data and VoIP service. Its customers get InfoWest Sonar accounts like anyone else, but **Underline bills and collects from the customer and wires InfoWest its share in bulk**. A balance on an Underline account therefore means Underline hasn't remitted for that customer, not necessarily that the customer stopped paying. Read this before any Underline A/R, past-due or collections question. Facts verified against production on 2026-10-30 unless dated otherwise.

## Finding Underline accounts

| What | Where |
|---|---|
| Account types | 8 `Underline - Residential`, 9 `Underline - Commercial` (filter `integer_fields: account_type_id GTE 8`; 9 is the highest type ID) |
| Underline's own account UUID | Account custom field **173** `[Underline] Account ID`. Underline staff quote this UUID in Slack; match on `value.strip().lower()`. One Sonar account per UUID (no duplicates, 2026-10-30) |
| Volume | ~2,100 accounts including Inactive, ~1,400 active (2026-10-30) |

Underline also quotes **subscription IDs** (DHCP option 82 `SubscriptionID=`) in provisioning threads. Those are a different UUID from the account ID and aren't in field 173.

## How the money shows up

- Each wire becomes one `Payment` per customer account: `payment_type: WIRE`, `reference: "Underline payment"`, normally one month's invoice per customer. The field is `payment_type`; `type` and `payment_method_type` don't exist on `Payment`. Card payments on these accounts are rare (16 in 2026 vs ~21,400 wire rows).
- 2026 wire dates (summed per-account payments, roughly $18K-$25K each): 1/27, 3/11, 3/18, 4/21, 5/19, 6/22, 7/23, 8/21, 10/27. None came in February or September. Two in March covered the missing February month.
- **Through 8/21 every wire paid each invoice in full. The 10/27 wire was the first short one**: $8.68 on $9.00 invoices, $14.49 or $14.88 on $15.00 (about 3.6% or 0.8% less) across 516 accounts, about $184 in total. The reason was unconfirmed as of 2026-10-30; Underline had just mentioned "a new process" for delinquent accounts. Check whether later wires keep the gap before calling it a fee.
- Sonar applies each payment to the **oldest** open invoice, so a short or skipped month leaves an old invoice partly open. Once that happens, "oldest unpaid due date" and days past due overstate how late the account is.
- Some commercial accounts get dozens of small per-line payments per wire (over 100 payment rows in a year). Page `payments`, or sort `payment_datetime DESC` with `records_per_page: 1` to get the latest.

## Delinquency flag doesn't work here

`is_delinquent` almost never turns on for **active** Underline accounts: 12 active accounts were flagged on 2026-10-30, while about 745 had an unpaid invoice past due, some going back over a year. Of the 122 flagged Underline accounts, 110 were Inactive. So don't use the flag, `account_status`, or invoice age alone. Classify by **when Underline last paid for the customer** and **months behind**:

| Measure | How |
|---|---|
| Last Underline payment | Latest successful payment date (sorted DESC, see above) |
| Months behind | Past-due amount (sum of `remaining_due` on invoices due before today) divided by the median `total_debits` of the account's recent invoices |
| Shortfall on a wire | Invoice `total_debits` minus the sum of that day's payments, when the gap is small (under 10%) |

Groups that worked on 2026-10-30:

| Group | Meaning | Count then |
|---|---|---|
| Active, not in the latest wire (last paid in an earlier wire, or never) | Underline stopped or never started remitting. These are the accounts to ask Underline about | 143 · $10.9K |
| Active, in the latest wire, under 1 month behind | Only a small leftover (e.g. the 10/27 shortfall). A reconciliation question, not collections | 446 · $0.7K |
| Active, in the latest wire, over 1 month behind | Underline pays monthly, but older months were never caught up. Ask Underline about the back months | 156 · $14.7K |
| Inactive with a balance | Closed accounts still owing. Collections or write-off decision | 269 · $23.6K |

When reporting, say "Underline hasn't remitted since …" rather than "delinquent": these accounts aren't delinquent in Sonar's sense (see the Delinquency bullet in SKILL.md).

## Query

One pass over all Underline accounts (5 pages of 500), with open invoices and the latest payment. Add the 2026 payment history in a separate, smaller-page pass if you need wire-by-wire amounts.

```graphql
query($p: Int!) {
  accounts(search: [{ integer_fields: [{ attribute: "account_type_id", operator: GTE, search_value: 8 }] }],
           paginator: { page: $p, records_per_page: 500 }) {
    page_info { total_pages total_count }
    entities {
      id name account_type_id is_delinquent account_status { name activates_account }
      custom_field_data(custom_field_id: 173) { entities { value } }
      open: invoices(search: [{ integer_fields: [{ attribute: "remaining_due", operator: GT, search_value: 0 }] }],
                     paginator: { page: 1, records_per_page: 200 }) { entities { due_date remaining_due total_debits } }
      last_pay: payments(successful: true, paginator: { page: 1, records_per_page: 1 },
                         sorter: [{ attribute: "payment_datetime", direction: DESC }]) { entities { payment_datetime amount } }
    }
  }
}
```

Unapplied credit (`payments.amount_remaining` + `discounts.amount_remaining`, see SKILL.md) was small on 2026-10-30: 23 Underline accounts, fully covering the past-due amount on 6. Apply it in Sonar before asking Underline about those.

## Where the follow-up happens

- Slack Connect channel **#partnerchat-underline-infowest** (`C017Z3EMASZ`, on Underline's workspace) is where InfoWest Operations asks Underline about specific accounts by name and Underline account UUID, and where provisioning problems go. Voice-specific issues go to **#underline-voip-updates**. Underline sometimes answers a batch by email instead, so the channel alone doesn't show every answer.
- A cross-check report joins the Sonar groups above to that channel's history (Underline account UUIDs in messages) so the team can see which accounts have been asked about, which got answers, and which still need a question.
