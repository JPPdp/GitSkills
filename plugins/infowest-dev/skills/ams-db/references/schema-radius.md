# Database schema — `radius` (`$RADIUSDB`)

> Bundled copy of iw-ams `docs/database-schema-radius.md`. The other docs it cites (`account-view.md`, `ip-management.md`, `security-notes.md`, …) live in iw-ams `docs/` and aren't bundled.

The RADIUS sidecar database: live PPPoE/DHCP session state (`RADONLINE`), per-user transfer
accounting (`DATATRANSMIT`), login-attempt logs, and BNG/terminator config. The "online" status on
Account View service tabs ultimately comes from here (see `account-view.md`).

- **Connection:** global `$RADIUSDB` (`library/radiusdb.inc:15`, DBUtil), config `$iwradius['database']`
  → db `radius` on `$AMS_DB_SERVER` (same server as `authenticate`). Legacy wrappers
  `radiusdb_execute_sql()` / `radiusdb_fetch_*()` still in use; queries logged to `/tmp/radiusdb_sql.txt`.
  The Ruby script `scripts/scan_attempting_isg.rb` connects directly via Sequel with its own creds.
- **Writers are mostly external:** the RADIUS accounting daemon (not in this repo) populates
  `RADONLINE`, `DATATRANSMIT`, `login_attempts`, etc. AMS code is predominantly a *reader* plus
  targeted DELETEs (cleanup crons, dialcheck admin tool, CoA-triggered session clears).
- **Schema verified live** June 2026 via `information_schema` (export: `raw/TABLES(1).csv` etc.).
  All InnoDB, **zero FK constraints** — relationships are by convention (`USERNAME`/`userID` ↔
  `authenticate.users.userID`; `NASIDENTIFIER`/`host` ↔ BNG/terminator hosts).
- Epoch-int timestamps throughout (`TIME_STAMP`, `timestamp`, `attemptTime`, …).

## Active tables

### `RADONLINE` — current online sessions (~23k rows)
One row per live session. PK `(NASIDENTIFIER, NASIDPORT)`; indexes on `USERNAME`, `client-mac-address`.

| column | type | notes |
|--------|------|-------|
| `USERNAME` | varchar(64) | userID (`user@realm`) |
| `NASIDENTIFIER`, `NASPORT`, `NASIDPORT` | varchar | which BNG/NAS + port; PK is NAS+port, so a re-auth replaces the row |
| `ACCTSESSIONID` | varchar(30) | RADIUS session id |
| `TIME_STAMP`, `LAST_UPDATED` | int epoch | session start / last interim update |
| `FRAMEDIPADDRESS`, `FRAMEDIPV6PREFIX`, `DELEGATEDIPV6PREFIX` | varchar | assigned v4 + v6 (PD) |
| `NASPORTTYPE`, `SERVICETYPE`, `CLASS`, `connectspeed` | varchar | `CLASS` carries the service class (e.g. GLOBALPOPS); `connectspeed` the QoS rate |
| `CALLEDSTATIONID`, `client-mac-address`, `remote-id-tag`, `circuit-id-tag` | varchar | Option-82 / MAC identifiers (see `service-provisioning.md`) |
| `TYPE` | enum('OTHER','BBDIAL') | broadband-dial flag |

Read by every `service_*.inc` online-status check (canopy, ubnt, cnwave, cnwave28, tachyon, fiber,
other_pppoe, other_dedicated, other_utopia, dialup, brdbnd_dial), `radiusstats.inc`, `search.inc`/
`search2.inc`, Account View, dialcheck (`web/utils/dialcheck/indexNEW.php`, raw `mysql_*`), reports,
`web/newmail/bill_pay/get_balance.php`. Deleted by `scripts/clear-old-connections.php` (stale),
`scripts/global_pops_clear_out.php` (GLOBALPOPS class), `scripts/pppoe_reset_all_online_inactive.php`.

### `DATATRANSMIT` — per-user daily transfer totals (~60.5M rows)
PK `(USERNAME, DATE, TYPE)`. `TYPE` enum('DIALUP','DSL','BBDIAL','HOTSPOT','TRANGO','UTOPIA','FIBER').
`IN_TRANSFER`/`OUT_TRANSFER` + `INTERIM_*` bigint byte counters, `SESSIONTIME`, `DATE` varchar(10)
(`YYYY-MM-DD`). Read-only from AMS: usage on service tabs (all `service_*.inc`), `stats.lib.inc`,
`web/api/get_data_usage.php`, `web/public/usage/`, bandwidth reports
(`scripts/bandwidth_usage_report.php`, `check_for_bandwidth_abusers.php`, `throttle_list.php`,
top-users report). Populated by the accounting daemon.

### `login_attempts` — PPPoE/auth attempt log (~624k rows, pruned)
`id` PK; `userID`, `password` (yes, the attempted password in clear), `timeAttempted`,
`result` enum('pass','fail'), `type` enum('dialup','dsl','wireless','pppoe','utopia','cnwave','fiber','cnwave28').
Indexes on `userID`, `timeAttempted`. Read by login-history UI (`web/newmail/sites/functions.inc`),
high-login-count reports (`reports/pppoe_high_login_count.php`, `ap_pppoe_logins.php`,
`scripts/slack_show_high_pppoe_counts.php`), `web/utils/checklogfile.php`. Pruned >1 month by
`scripts/delete_old_radius_records.php`.

### `pppoe-terminators` — BNG/terminator registry (29 rows)
PK `host`. Flags: `newQos` (new QoS scheme), `bng` (is a BNG), `preseem` (in Preseem). Read by all
PPPoE-capable `service_*.inc` modules to resolve which terminator/BNG a session is on and how to
apply QoS (ties to the ISG→BNG→vBNG model in `account-view.md`).

### `LASTONLINE` — last-seen cache (~19k rows)
PK `USERNAME`; `LAST_ONLINE` epoch, `IPADDRESS`, `SPEED`. Read by `service_dialup.inc` /
`service_brdbnd_dial.inc` for "last online" display. Dialup-era; still read.

### `sessionList` — historical session→IP log (currently 0 rows)
PK `(userID, startTime, stopTime)`, index on `ip`. Queried by `library/radius_sessions.inc`
(`radius_sessions_find()` — the IP Lookup reverse search, see `ip-management.md`). Table being empty
on the live server suggests the populating daemon isn't writing it (or it's periodically truncated) —
verify before relying on it.

## Pruned-only / external-writer tables

| table | rows | notes |
|-------|------|-------|
| `dsl_attempts`, `dsl_requests` | 0 | DSL-era logs; only reference is the prune in `scripts/delete_old_radius_records.php`. Effectively dead. |

## No AMS references found (external consumers or dead)

No PHP/Ruby/Perl in this repo reads them; either consumed by the RADIUS daemon itself or leftovers.

| table | rows | likely role |
|-------|------|-------------|
| `RADCLIENTLIST` | 198 | RADIUS NAS client list (shared secrets per NASIDENTIFIER) — **almost certainly read by the RADIUS server config**, not AMS. Contains secrets; treat as sensitive. |
| `RADPOOL` | 61 | RADIUS-side IP pool (YIADDR PK, STATE/EXPIRY/USERNAME) — daemon-managed pool state |
| `RADPEAP` / `LASTONLINEPEAP` | 7.6k / 17.9k | PEAP (Canopy wireless 802.1x) session + last-seen, keyed by CallingStationID (MAC) |
| `peap_attempts` | 111M | PEAP auth attempts by SU MAC — huge, daemon-written, never pruned by this repo |
| `nat_session_history` | 1.5k | CGNAT session→public-IP/port-block log (userID, private/public IP, port range) |
| `vpn_attempts` / `vpn_blocks` | 762k / 2 | VPN auth log + blocked subnets |
| `usage_report` | 94k | monthly per-user usage rollup; no readers found (the live pppoe usage reports use `authenticate`-side tables) |
| `DT_2004-05/06/07` | 0 | empty 2004 monthly DATATRANSMIT archive shards |
| `tempradonline` | 868 | scratch copy of RADONLINE usernames |

## Stored routines

The `radius` DB carries **73 stored routines** (dump: `raw/full_export/radius_routines.sql`, captured
2026-06-23). The overwhelming majority are **per-vendor authentication procedures** — `*_auth` /
`*_auth_v6` (canopy, ubnt, mikrotik, mimosa, trango, utopia, dsl, pppoe, dialup, …), `*_peap_auth`
(Cambium 802.1x), and the BNG/ISG/vBNG edge procs (`cisco_bng_auth`, `cisco_isg_auth*`,
`netelastic_vbng_*`) — **executed by the RADIUS server during authentication, not by AMS**. None are
referenced anywhere in this repo's tree.

**The only routine AMS web code calls is `bandwidth_grab_limit(MYuserID, MYservice)`** — the per-tier
monthly cap (GB) behind the service-tab **usage bars** and the Account View **Data Transfer Quota** block
(`web/newmail/include/*_usage_bar.php`, `display_data_transfer_quota.lib.php`, top-bandwidth report). It
returns the tier's `bandwidth` from the matching `authenticate.service_<type>_service_levels`, plus any
`authenticate.extra_bandwidth` grant — so it reads **only `authenticate`-side tables**, no `radius`-local
ones. The sibling grab/over-limit family (`pppoe_grab_limit`, `trango_grab_limit`, `bandwidth_over_limit`,
`bandwidth_rolling_over_limit`, …) also lives here, but AMS doesn't call them: the one `dsl_grab_limit`
caller invokes the **`authenticate.dsl_grab_limit`** copy, and the over-limit checks run only in the
RADIUS daemon / cron abuser scan (the AMS `bandwidth_over_limit` string is an email-template name, not a
SQL call). `bandwidth_over_limit`/`_rolling_over_limit` are the routines that read `DATATRANSMIT`.

For the DDEV seed, only `bandwidth_grab_limit` is loaded (the real body, into `seed/functions.sql`); the
~70 RADIUS-server auth procs are intentionally not seeded (DDEV runs no RADIUS server). See
`ddev-seed-db.md` "Stored routines".

## Caveats

- `login_attempts.password` stores attempted passwords in cleartext, and `RADCLIENTLIST.SECRET`
  holds RADIUS shared secrets in cleartext — both registered in `security-notes.md`.
- Row counts are `information_schema.TABLE_ROWS` (InnoDB estimates), June 2026.
- "No references" = none in this repo's tree; the RADIUS daemon and other off-repo
  consumers can't be ruled out — verify on the RADIUS servers before dropping anything.
