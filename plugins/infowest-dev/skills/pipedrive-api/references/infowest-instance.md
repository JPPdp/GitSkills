# InfoWest's Pipedrive account

Live-verified 2026-10-08 with a global-admin token. Structure changes as sales restructures
the account, so re-check with `pipedrive.py pipelines` and `pipedrive.py fields deal --custom`
before relying on an id below, and update the date here when you re-confirm.

## Account

- Company domain `infowest` (`https://infowest.pipedrive.com`), timezone America/Denver, one
  currency (USD).
- 13 users, 10 active (2026-10-10). Most are global admins, which is why most tokens can do anything.
- **Integration user "InfoWest API"** (created 2026-10-10, `devops@` mailbox, one paid seat).
  It started on the custom "Dev Admin" permission set so it could see leads it assigns to others,
  but that set lacks `can_add_people` and `can_add_organizations` (and the delete, merge and
  edit-others rights for both): creating a person or org answered 403 while leads, deals and notes
  worked. It was made a global admin on 2026-10-10 as a stopgap; before moving it back to Dev
  Admin, add those rights to the set or intake's new-lead path breaks. Automations
  in n8n use its token, stored as an n8n credential rather than in anyone's env file. The token's
  owner is recorded as the creator of every record, so this keeps automated records separate from
  people's work and survives staff changes. Records still need an explicit `owner_id` for the
  salesperson, because a lead owned by the integration user sits in nobody's inbox. Use your own
  token for CLI work, not this one.
- The claude.ai Pipedrive connector's `getAccountContext` returns pipelines and fields but fails
  on users (`insufficient scope: users:read required`, 2026-10-10). Use `pipedrive.py users`
  for user ids.
- **Professional plan** (a legacy tier, billed monthly), 10 seats, all in use, plus the Smart
  Docs add-on (checked in billing 2026-10-10). Adding a user means buying a seat first.
  Premium-only features (visibility groups, required fields, pipeline-specific fields) aren't
  available, so lead `visible_to` takes only `1` (owner & followers) or `3` (entire company).
- Seven permission sets, including a custom "Dev Admin". Custom permission sets do exist on
  Professional, so don't read them as a sign of a higher plan.
- Daily API token budget 810,000; burst limit 80 per 2 s.
- Plan facts for integration design (Pipedrive docs, read 2026-11-29; not yet confirmed in this
  account; the import and login-email facts were not re-found in the docs on review): persons
  and orgs are uncapped, so mirroring every Sonar account is fine, and a spreadsheet import
  takes up to 200,000 rows, revertible by a global admin for 48 hours. The automation
  "webhook" action is documented for "Growth and higher" plans, so check the action list in
  this account before relying on it. SSO is available on every plan (it can't be used
  alongside Pipedrive's 2FA). Only the user can change their own login email, so moving users
  to a new domain is a per-user step, not an admin bulk change.
- **Projects returns 402** (add-on not purchased).
- No webhooks configured. Nothing syncs to or from Sonar yet.
- History: sales ran in Pipedrive from 2024, was migrated to GoHighLevel in 2026-04 and
  2026-07, and on 2026-10 the direction changed back to Pipedrive as the sales CRM.
  Pipedrive stayed in daily use throughout. GHL contacts carry `contact.pipedrive_person_id`
  and GHL opportunities `opportunity.pipedrive_*` fields from that migration, if you need to
  cross-reference. GHL is retired; the old ghl-api skill is at iw-skills commit `36a4b0f`.

## Volume (2026-10-08)

| entity | count | notes |
|---|---|---|
| deals | 1,290 | 643 won, 510 open, 137 lost; ~550 added per year since 2024-01 |
| organizations | 1,198 | |
| persons | 1,182 | 897 with an email |
| activities | 5,911 | mostly meetings; ~3,400 never marked done |
| leads | 2 | the Leads Inbox is essentially unused |
| products | 29 | all priced $0, all one-time billing |

## Pipeline as found

One pipeline ("Pipeline", id 1) holds every kind of deal. Its stages mix sales steps with
post-sale states:

| id | stage | rots after | open deals |
|---|---|---|---|
| 3 | Lead | 60 d | 52 |
| 2 | Contact Made | 60 d | 42 |
| 8 | Building Cost/Est | – | 67 |
| 1 | Qualified | 30 d | 20 |
| 5 | Proposal sent | 15 d | 93 |
| 6 | Signed contract | 10 d | 23 |
| 9 | Fiber build waiting | – | 58 |
| 10 | VoIP- IT install | – | 2 |
| 7 | Stalled | 30 d | 153 |

All stages have probability 100, so weighted forecasts are meaningless. "Stalled" holds
the largest share of open deals. Won deals mostly sit in "Signed contract" (Won is the deal
*status*, separate from the stage).

## Fields as found

Deal custom fields (codes are this account's hashes):

| name | type | code | notes |
|---|---|---|---|
| Monthly Fee | monetary | `7e252b4893e33856efa7545fc9bd3e53816886ab` | the MRC the rep typed; filled on ~99% of deals |
| Passings | double | `9efbdc3eb33d4b13a070d6690e920a9a7d1142ca` | units/lots for property deals; 1 for single sites |
| Project Location | enum | `0c25579e0079d82711b7b561cca9c37efe40a293` | SG / CC / RF (option ids 28/29/30) |
| Address | varchar | `666cff9068e043585850302262e4ed2133112214` | plain text, filled on ~2% of deals |

- Person custom fields: "Title" only.
- Organization: no custom fields.
- Deal `value` has no consistent meaning (it ranges from a single month's fee to six-figure
  project totals), and the recurring part lives in Monthly Fee. Products carry no prices, so v2's computed `mrr`/`arr` are null
  for nearly every deal. Report MRC from Monthly Fee until products are priced and
  recurring.
- Deal labels (13) encode the line of business: FTTH HOA, student housing, pre-installed
  FTTH, residential FTTH, business fiber, business wireless, business VoIP, DIA with SLA, RV
  park bulk, custom IT work, security, and a customer-specific discount label. In practice
  they stand in for the separate pipelines the account doesn't have. "Fiber to the home-
  Residential" marks residential *communities* (HOAs, townhome projects, developers), not
  individual households.
- Lead labels (2026-10-10): Hot, Warm and Cold (from 2023), plus **Website** and **Residential**
  for website intake. A second copy of Hot, Warm and Cold appeared on 2026-09-29, unused, and was
  deleted on 2026-10-10. If duplicates come back, `--set label=Warm` picks the first match, so
  clean them up before automating. Lead labels live only in v1 (`/v1/leadLabels`); the CLI reads
  them with `get /v1/leadLabels` but has no write command, so create, rename or delete them with a
  direct POST, PATCH or DELETE. Deleting a label strips it from every lead that carries it. Before
  deleting one, count its use on both `/v1/leads?archived_status=not_archived` and
  `archived_status=archived`, because the default list leaves archived leads out.
- Lost reasons are free text and inconsistent ("Build cost to high" in several spellings),
  so normalize them before reporting.

## Using this account safely

- Tokens in the shared env file usually belong to an admin, so a mistaken write is never
  blocked by permissions. Run the CLI's dry run first, every time.
- Deleting a stage deletes its deals. Deleting a field deletes its data. Neither is exposed
  by the CLI. Do both in the UI after exporting what's in them.
- Any restructure that moves deals between pipelines rewrites stage history in Insights
  reports. Export `list deal --status all --csv --all-columns` before a bulk move so the
  old picture survives.
