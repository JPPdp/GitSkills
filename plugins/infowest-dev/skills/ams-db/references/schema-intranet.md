# Database schema — `intranet`

> Bundled copy of iw-ams `docs/database-schema-intranet.md`. The other docs it cites (`emails.md`) live in iw-ams `docs/` and aren't bundled.

The **`intranet`** database on `$AMS_DB_SERVER` is a **legacy grab-bag**: 65 tables, most of
which belong to dead apps (an old **Mambo CMS** install and the old **techsupport/intranet** web tools),
with only a handful still touched by AMS. This doc inventories all 65 and details the AMS-relevant ones.

**Source:** live `information_schema` export June 2026 (`raw/TABLES(2).csv`, `raw/COLUMNS(2).csv`,
`raw/STATISTICS(1).csv`), code-usage cross-referenced. Row counts are the export's snapshot.

## How AMS reaches it — not a `$…DB` global

Unlike the other sibling DBs, `intranet` is **not** a `DBUtil`/`$…DB` connection. It's reached through
`library/intranetdb.inc`, which opens a **legacy `mysql_pconnect`** link stored as
`$iwlib['intranet']['link']` and exposes `intranetdb_execute_sql()` / `intranetdb_fetch_result()` /
`intranetdb_fetch_assoc()`. So callers get raw `mysql_*` result resources (this is why pages like
`main-emails.html` call `mysql_result()`/`mysql_num_rows()` on them). Credentials/config are in
`phpinc/config.inc` under `$iwlib['intranet']['db']`. All timestamps are **unix epoch ints**.

AMS only references four data areas here — the config keys are the authoritative signal:
`$iwlib['intranet']['emails' | 'welcome' | 'team' | 'pic']` (plus `['link']`/`['db']`). Everything else in
the DB is reached, if at all, by the separate `web/techsupport/` app — **not** the `/newmail` console.

## Table inventory (65)

| Group | Tables (rows) | Status |
|-------|---------------|--------|
| **AMS — live** | `emails` (7), `welcomeletters` (5) | **Live** — activation-email + welcome-letter templates; edited via the **Emails** screen, sent by `mailer.inc`. See `emails.md`. |
| **AMS — dormant** | `teamlist` (19), `pic_main` (2), `pic_conversation` (0), `pic_callstomake` (0), `pic_rt` (0) | Wired into AMS (`team.inc`, `pic.inc`) but **probably superseded** by other systems (per the AMS owners, Jun 2026); near-empty. |
| **Mambo CMS (dead)** | ~40 `mambo_*` tables (`mambo_content`, `mambo_menu`, `mambo_users`, `mambo_session`, `mambo_modules`, `mambo_core_acl_*`, …) | **Dead** — old Mambo CMS install, "nothing used in a very long time" (per the AMS owners, Jun 2026). |
| **techsupport app — promo/coupon** | `promo_main` (13), `promo_log` (108), `promo_service` (16), `promo_service_type` (6), `promo_promotions` (2), `promo_cities` (2), `promotions` (3), `promo_stats`/`promo_promotion_general`/`promo_promotion_details` (0) | Platypus-era coupon/promotion system, used by `web/techsupport/tools/coupon/*` (note `platID` columns). **Legacy/dead** (Platypus is gone). |
| **techsupport app — online offers** | `OnlineHotspotLog` (607), `OnlinePromotions` (12), `OnlineDialupOffers` (6), `OnlineHotspotOffers` (4) | Old online-offer / hotspot-sales tables, used by `web/techsupport/EditOffers/*` and `test/*`. **Legacy** (sample data ~2004). |
| **Legacy ISP / misc** | `netutah_users` (841), `sginet_users` (410), `qwestcontacts` (0), `newentries` (23), `newentriesbak` (4), `links` (2), `infowestnews` (0), `dsl_prequal` (0), `deletme` (6) | Merged-ISP user tables (NetUtah, SGINet), Qwest contacts, and assorted cruft. Not referenced by `/newmail`; legacy/dead. |

## AMS-live / -wired tables (column detail)

### `emails` — activation-email templates *(LIVE)*
Keyed by **condition**; one row per trigger. The 7 live conditions: `accelerator`,
`bandwidth_over_limit`, `bandwidth_warning`, `canit`, `canit-virus-only`, `new`, `wireless` (see `emails.md`
for what sends each).

| Column | Type | Notes |
|--------|------|-------|
| `service` | varchar(32) **PK** | the condition/trigger key |
| `body` | blob | the email text |
| `lastmodified` | int unsigned | epoch |
| `lastmodifiedby` | varchar(64) | editing admin's email |

### `welcomeletters` — welcome-letter templates *(LIVE)*
Same shape as `emails` plus two extra fields.

| Column | Type | Notes |
|--------|------|-------|
| `service` | varchar(32) **PK** | condition key |
| `body` | blob | letter text |
| `lastmodified` / `lastmodifiedby` | int / varchar(64) | epoch / admin |
| `conversation`, `noconversation` | varchar(254) | header variants (`mailer_welcome_make_custom_header()`) |

### `teamlist` — staff directory *(dormant)*
19 rows. Per-employee contact card. `office` enum is `STG`/`CC` (St. George / Cedar City). Carries
ICQ/Jabber (legacy IM) and an `rtusername` (Request Tracker login).

| Column | Type | | Column | Type |
|--------|------|-|--------|------|
| `userID` | varchar(64) **PK** | | `pageremail` | varchar(128) |
| `name` | varchar(128) | | `dateofhire` | int (epoch) |
| `email` | varchar(128) (idx) | | `department` | varchar(128) |
| `cell` | varchar(32) | | `birthday` | int (epoch) |
| `office` | enum('STG','CC') | | `updated` | int (epoch) |
| `extension` | mediumint | | `rtusername` | varchar(64) |
| `homephone` | varchar(32) | | `icq`/`icq2`/`jabber`/`jabber2` | varchar(32) |

### `pic_*` — Personal Internet Consultant follow-up *(dormant)*
A new-customer follow-up-call workflow (the "personal Internet consultant" referenced in the `new`
activation email). Near-empty now.

- **`pic_main`** (2) — one row per new customer: `picID` PK, `accountID` (idx), `userID` (idx),
  `customersName`, `customersPhone`, `signupType` enum(`dialup`,`dsl_qw`,`dsl_ne`,`t1`,`wireless`),
  `firstContact` enum(`office`,`phone`,`none`), `signupDate`, `welcomeLetter`, `picFinalized`,
  `picFinalizedBy`.
- **`pic_callstomake`** (0) — scheduled follow-ups: `callID` PK, `picID`, `callType` enum(`24 hour`,
  `7 day`,`4 week`,`8 week`,`other`), `timeRecorded`, `timeToCall`, `statusID` enum(`new`,`open`,
  `resolved`), `finalized`.
- **`pic_conversation`** (0) — call notes: `conversationID` PK, `callID` (idx), `callTime`,
  `conversationType` enum(`customer`,`message`,`voicemail`), `conversationNotes` mediumblob, `whoCalled`.
- **`pic_rt`** (0) — empty.

## Code map

| Path | Role |
|------|------|
| `library/intranetdb.inc` | the `mysql_pconnect` gateway (`intranetdb_connect/execute_sql/fetch_result/fetch_assoc`) |
| `library/mailer.inc` | reads/writes `emails` + `welcomeletters` (see `emails.md`) |
| `library/team.inc` | reads/writes `teamlist` |
| `library/pic.inc` | reads/writes the `pic_*` tables |
| `web/newmail/main-emails.html` | the live editor for `emails`/`welcomeletters` |
| `phpinc/config.inc` | `$iwlib['intranet']['db' | 'emails' | 'welcome' | 'team' | 'pic']` maps |
| `web/techsupport/{tools/coupon,EditOffers}/*` | the legacy app that touches `promo_*` / `Online*` (not AMS `/newmail`) |

## Caveats

- **Mostly dead.** Only `emails`/`welcomeletters` are confirmed live; `teamlist`/`pic_*` are wired but
  dormant; the Mambo, promo/coupon, online-offer, and legacy-ISP tables are not used by `/newmail`.
- **Legacy `mysql_*` only.** No `DBUtil`, no prepared statements; `intranetdb_*` returns raw `mysql_*`
  resources. No FK constraints declared (`intranet` is not in the FK-enforcing set; only `authenticate`
  and `iwmaps` are).
- **No `$INTRANETDB` global** — the handle is `$iwlib['intranet']['link']`, set by `intranetdb_connect()`.
- Epoch-int timestamps throughout. Live server is source of truth.
