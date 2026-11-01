# Canonical join patterns for the `authenticate` DB

Production-proven SQL shapes, harvested from iw-ams, siteadmin, netbox-wisp-plugin, and the n8n sync workflows. Copy these skeletons instead of re-deriving joins — the FK graph has traps (see gotchas.md).

## The identity core

```
contacts (contactID varchar 'cid-NNNNN')
   ↑ accounts.adminID / techID / billingID
accounts (accountID int  ← this IS the Sonar account ID)
   ↑ users.accountID (users.account_id → accounts.id also exists but is NOT maintained by the app — don't trust it)
users (userID varchar 'user@realm'  ← the login; services hang off this)
   ↑ service_<type>.userID
```

- One account → many users; one user → one row per service type.
- `accounts.techID → contacts.contactID` is the only contact join production code uses.
- **Finding an account by customer name:** search `contacts.name` joined through a role contact,
  e.g. `accounts a JOIN contacts c ON c.contactID = a.adminID WHERE c.name LIKE 'Example Radio%'`.
  `name` is indexed, but only a prefix match uses the index; a `'%…%'` contains match scans the
  table. `accounts.org` is blank on nearly every row and `contacts.company` on most (about 93% of
  business admin contacts, 2026-11-13), so don't rely on either. Multi-site businesses often have
  one account per site, named "<Customer> - <Site>".
- accountIDs < 1 are InfoWest internal accounts, not customers.
- Suspension: `statusID <= -1`. Full enum lives in the `service_status` table (not hardcoded):
  `1` Active, `0` Not-Active, `-1` Non Payment, `-2` Vacation (skipped by whole-account suspension — not a generic suspend), `-3` Customer Request, `-4` See Notes.

### Everything about one account (canonical, from sonar-search-tool)

Start from `users` and LEFT JOIN a UNION-of-services derived table, so account info returns even with no service row:

```sql
SELECT u.userID, u.accountID, c.name, c.company, sc.service, sc.ap_name, sc.site_name, r.FRAMEDIPADDRESS
FROM users AS u
LEFT JOIN authenticate.accounts AS a ON u.accountID = a.accountID
LEFT JOIN authenticate.contacts AS c ON a.techID = c.contactID
LEFT JOIN ( /* one UNION ALL branch per service family -> userID, service, ap_id, ap_name, site_id, site_name */ ) AS sc
       ON u.userID = sc.userID
LEFT JOIN radius.RADONLINE AS r ON u.userID = r.USERNAME
WHERE u.accountID = 12345;
```

An account with N service rows returns N rows — collapse downstream, not in SQL.
Reference implementation: `workflows-common/sonar-search-tool/sonar-search-tool.json` in the n8n workflows repo (node "Find Customer Info").

## The wireless four-tier pattern

Every wireless family repeats the same shape with inconsistent naming. Memorize the chain once, look up names here:

| Family | Service table (FK col) | Subscriber radio | AP table | Location table |
|---|---|---|---|---|
| canopy (PMP450 **and** ePMP) | `service_canopy` (`sm_id`) | `service_canopy_sms` | `service_canopy_aps` | `service_canopy_locations` |
| ubnt | `service_ubnt` (`su_id`) | `service_ubnt_sus` | `service_ubnt_aps` | `service_ubnt_locations` |
| cnwave 60 GHz | `service_cnwave` (`cn_id`) | `service_cnwave_cns` (`dn_id`!) | `service_cnwave_dns` | `service_cnwave_locations` |
| cnwave28 | `service_cnwave28` (`sm_id`) | `service_cnwave28_sms` | `service_cnwave28_aps` | `service_cnwave28_locations` |
| tachyon | `service_tachyon` (`su_id`) | `service_tachyon_sus` | `service_tachyon_aps` | `service_tachyon_locations` |

```sql
-- subscriber -> tower walk (canopy shown; swap table/FK names per row above)
SELECT u.accountID, sm.mac, ap.name AS ap_name, l.name AS location_name, s.name AS site_name
FROM service_canopy sc
JOIN users u                    ON sc.userID = u.userID
JOIN service_canopy_sms sm      ON sc.sm_id = sm.id
JOIN service_canopy_aps ap      ON sm.ap_id = ap.id
JOIN service_canopy_locations l ON ap.location_id = l.id
JOIN sites s                    ON l.site_id = s.id
WHERE ap.state = 'active';
```

- ePMP vs PMP450 share the canopy tables — discriminate on `service_canopy_aps.band IN ('5ghz-epmp','6ghz-epmp')`.
- AP lifecycle: `state IN ('notinstalled','active','inactive','removed','prep')`. Subscriber radios: `status='assigned'` for in-service units.
- `sites` = the named grouping; `*_locations` = physical towers within a site. There is no `towers` table.
- `service_canopy_aps.mac` is NULL on every ePMP-band AP (verified 2026-08-27; the UNI index allows repeated NULLs). Cross-system joins to cnMaestro can't use MAC for ePMP APs — match on location name + AP number parsed from names instead (both systems embed `AP NN (direction)`, cnMaestro sometimes as `CAP-NN`).
- AP names are NOT globally unique (`AP 01 (SE)` repeats at hundreds of towers) — always carry `site_id` or `location_id` alongside.
- More families exist (mimosa, mtik, dsl, satellite) — same skeleton, see schema-authenticate.md.
- The AP naming grammar (CAP/UAP/BTS/DN designators, cnHeat site names) lives in `workflows-main/cnheat-site-deployment/AP-NAMING-SPEC.md` in the n8n workflows repo.

## Fiber / SMx

```
service_fiber (id, userID, serviceLevel)
  ← service_fiber_smx.user_id        -- TRAP: this "user_id" = service_fiber.id, NOT a user
      → service_fiber_smx.ont_id     -- TRAP: NON-UNIQUE key; ~125 ONTs carry >1 assignment (max 9)
          → service_fiber_smx_ont (fsan, mac, olt_id, connected_*)
              → service_fiber_smx_olt
  ← service_fiber_gofiber.user_id    -- same trap: = service_fiber.id (GoFiber-Cisco side)
```

Collapse ONT assignment fan-out with aggregation, and keep `is_dev` out of the derived table's WHERE (filter-then-aggregate breaks `MIN(is_dev)`):

```sql
SELECT ont_id, MAX(CASE WHEN is_dev = 0 THEN id END) AS anchor_id, COUNT(*) AS assignment_count
FROM service_fiber_smx GROUP BY ont_id
```

An ONT with no assignment row is warehouse stock — `is_dev` alone does not identify it.

**GoFiber switch-port → account chain (verified live 2026-08-19, all failure legs zero):**

```
service_fiber_gofiber_interfaces.user_id = service_fiber.id   -- same TRAP: NOT users
service_fiber.userID                     = users.userID
users.accountID                          -- the Sonar-identical account key
```

Measured then: 212 devices / 2,496 interfaces, only 55 interfaces attached (`user_id` set)
across 51 accounts (one account holds 5 ports); the other ~97.8% are unattached switch
ports. Whenever `user_id` IS set the chain resolves perfectly — zero dangling
`service_fiber`/`users` refs, zero NULL `accountID`.

SDI mirrors this inventory nightly (03:15 MT, `smx-sdi-sync` → `staging_ams_gofiber_*`,
credential columns excluded by allowlist) — for analytics, prefer reading SDI's staging
tables over re-querying AMS.

## Service levels and speeds

Per-family `*_service_levels` tables: `id, description, down_mir_mbits, up_mir_mbits` (+ `sort_order`, `sonar_service_id`).

- Units trap: `down_mir_mbits`/`up_mir_mbits` are **Mbps** (×1e6 for bps). `service_other_dedicated_service_levels.mir` is **Kbps** (×1e3).
- No `name` column — only `description`, and descriptions collide across families (canopy 38 and ubnt 38 are both "RESIDENTIAL: Gold - 10 meg"). Namespace by family when presenting.
- `BUSINESS:`/`RESIDENTIAL:` prefixes in descriptions are catalog naming, not a reliable per-subscriber classification; `accounts.accountType` is the row-level signal.
- `*_service_levels_offered` (per-location offerings) has composite PK `(service_id, location_id)` — exists only for some families.
- The 10-branch UNION that maps every account to speed + FCC tech code lives in `workflows-main/sonar-sdi-sync/sonar-sdi-sync.json` ("AMS Pull Tech Codes") in the n8n workflows repo, with per-join provenance in that workflow's CLAUDE.md.

## Cross-DB joins

Everything lives on one MySQL host, so qualified cross-database joins are normal and used in production:

```sql
-- live PPPoE/DHCP session for a user
LEFT JOIN radius.RADONLINE AS r ON u.userID = r.USERNAME
-- r.CLASS IN ('IW.PPPOE','IW.UBNT','IW.CANOPY','IW.CNWAVE','IW.UTOPIA','IW.FIBER') => PPPoE, else DHCP
-- live CLASS values (2026-08): mostly 'ACTIVE#<family>' (canopy/fiber/ubnt/cnwave/utopia/dedicated) = DHCP, plus the IW.* PPPoE set

-- IP blocks -> owning account
FROM rwhois.networks n JOIN authenticate.accounts a ON n.accountID = a.accountID
```

Reverse IP lookup ("what device has this address?"): start at `rwhois.ips`, not the `service_*` `ip` columns. Server and VM addresses in InfoWest's own blocks exist only there. Lookup order and block containment SQL are in [schema-rwhois.md](schema-rwhois.md).

Naming trap: the `sites` **database** (siteadmin's app DB: details, powermeter, ups_*, backhaul, circuits) is a different thing from the `authenticate.sites` **table**. Qualify both sides in any cross-DB query.

## Customer router MAC and Framed-Route lookups

**Router MAC.** AMS does not store the MAC of a customer-owned router. The only source is the live session in `radius.RADONLINE.client-mac-address` (Cisco dotted form, `aabb.ccdd.eeff`). It is the router's MAC only when the radio/ONT bridges — `service_canopy_sms.mode='cpe_pppoe'`, `service_ubnt_sus.mode='bridge'`, ONT `mode='bridge'`; in routed mode it is the radio's own MAC. Offline users have no row, so results are a point-in-time snapshot.

```sql
-- who is behind a MikroTik right now (OUI join needs the dotted MAC normalized)
SELECT ro.USERNAME, ro.FRAMEDIPADDRESS, ro.`client-mac-address`, o.manufacturer
FROM radius.RADONLINE ro
JOIN authenticate.mac_oui o ON o.oui = UPPER(LEFT(REPLACE(ro.`client-mac-address`, '.', ''), 6))
WHERE o.manufacturer = 'Routerboard.com';
```

- `authenticate.mac_oui` is a static snapshot (22 Routerboard prefixes as of 2026-09); newer vendor prefixes are missing. Treat a non-match as "unknown", not "not that vendor".
- `customer_routers` (`userID`-keyed, ~670 rows: `wan_mac`, `last_seen`, `last_seen_ip`, `model_id`, plus `password`/`wpa_key`/`ssid` row-data secrets) covers only InfoWest-supplied routers. Most accounts have no row.
- `RADONLINE.CALLEDSTATIONID` on ePMP sessions is the AP radio's MAC, which AMS stores as NULL for ePMP APs — it does not join to anything.
- **Option 82 is in the same row.** `RADONLINE.remote-id-tag` / `circuit-id-tag` carry the DHCP Option 82 remote-id and circuit-id the access gear inserted (SM/AP identity on Option-82-capable tech: cambium, cnwave60/28, tachyon; PPPoE and non-Option-82 tech leave them empty). No AMS code reads these two columns, so they are query-only — nothing on screen shows them.
- **Don't look in the `dhcp_*` tables for it.** The Account View "Online [DHCP: <ip>] — CPE <mac>" line is rendered from `RADONLINE` (`FRAMEDIPADDRESS` + `client-mac-address`), which is why a customer can show a live DHCP IP with an empty "Customer LAN Device MACs" list. `dhcp_customer_devices` is the *manually registered* MAC list (written only by the add-customer-MAC API; nothing auto-populates it despite its size), and the Incognito lease rows on that screen are looked up only by those registered MACs. `dhcp_client_leases` (with `last_opt82`/`last_vcid`/`last_giaddr`) has no writer in the iw-ams repo — treat it as a pre-Incognito (2021) relic, not a current-lease source.
- **Static services show "online" with no device.** A `netType='static_configured'` service
  (`service_other_dedicated`, `service_fiber`) nearly always holds a RADONLINE session for its static
  net whether or not anything is plugged in, and that session has an empty `client-mac-address`
  (dedicated: 74 of 76 online static sessions, against 0 of 234 DHCP ones; fiber: 82 of 83;
  2026-11-13). A few active static services have no session at all. Online there proves nothing
  about a device; only the DHCP pools show a real CPE MAC.
- **No history.** The `RADONLINE` row is replaced on re-auth and pruned by the stale-session crons; `radius.sessionList` is empty on prod. "What router did this customer have last month" is not answerable from AMS.

**Framed-Route (routed static blocks).** Lives in the free-text `returnValues` column, the RADIUS reply attributes, on 16 tables: every service main table (`service_canopy`, `service_ubnt`, `service_cnwave`, `service_cnwave28`, `service_fiber`, `service_tachyon`, `service_mimosa`, `service_mtik`, `service_other_dedicated`, `service_other_pppoe`, `service_other_utopia`, `service_dsl_qw`, `service_wireless`) plus the per-net tables `service_fiber_nets`, `service_cnwave28_nets`, `service_other_dedicated_nets`, whose `user_id` is the parent **service row id**, not `users.id`.

```sql
SELECT userID, 'canopy' AS src, returnValues FROM service_canopy WHERE returnValues LIKE '%Framed-Route%'
UNION ALL
SELECT p.userID, 'fiber_nets', n.returnValues
FROM service_fiber_nets n JOIN service_fiber p ON n.user_id = p.id
WHERE n.returnValues LIKE '%Framed-Route%'
-- ... one branch per table above
```

- Formatting is inconsistent row to row: `Framed-Route = "..."` vs `Framed-Route="..."`, multiple routes comma- or space-separated, embedded newlines, trailing `Filter-Id=...`. Match with `LIKE`, parse with a regex, never split on a fixed delimiter.
- Values look like `"203.0.113.8/29 0.0.0.0 1"`: next-hop `0.0.0.0` means the BNG routes the block to the session's framed IP.
- `service_static_ips` is the per-address assignment registry and is usually empty for routed blocks. Cross-check the allocation in `rwhois.networks` by `accountID` instead.
- Values often carry trailing `\r\n` pairs; flatten with `REPLACE(REPLACE(col, '\r', ''), '\n', ' ')` for readable table output.

## Who's online on an AP or tower (outage recovery)

"The AP is back: are its subscribers' BNG sessions up?" Walk the AP's subscriber radios to their services and LEFT JOIN `RADONLINE`, splitting sessions at the recovery time (MySQL's session zone on this host is Mountain, so a literal local time works):

```sql
SELECT COUNT(DISTINCT sc.userID)                                                AS subscribers,
       COUNT(DISTINCT CASE WHEN sc.statusID = 1 THEN sc.userID END)            AS active_svc,
       COUNT(DISTINCT r.USERNAME)                                               AS online,
       COUNT(DISTINCT CASE WHEN sc.statusID = 1 THEN r.USERNAME END)           AS active_online,
       COUNT(DISTINCT CASE WHEN sc.statusID = 1 AND r.USERNAME IS NULL
                           THEN sc.userID END)                                  AS active_offline,
       COUNT(DISTINCT CASE WHEN r.TIME_STAMP >= UNIX_TIMESTAMP('2026-12-04 08:15:00')
                           THEN r.USERNAME END)                                 AS started_since_recovery,
       COUNT(r.USERNAME)                                                        AS sessions,
       GROUP_CONCAT(DISTINCT r.NASIDENTIFIER)                                   AS bngs,
       GROUP_CONCAT(DISTINCT r.CLASS)                                           AS classes
FROM service_canopy sc
JOIN service_canopy_sms sm      ON sc.sm_id = sm.id
LEFT JOIN radius.RADONLINE r    ON r.USERNAME = sc.userID
                               AND r.LAST_UPDATED >= UNIX_TIMESTAMP() - 65*60   -- drop dead rows (see below)
WHERE sm.ap_id = 123;            -- or JOIN service_canopy_aps ap ON sm.ap_id = ap.id and filter ap.location_id for a tower
```

Find the AP id by its management IP (`service_canopy_aps.ip`) or by location name plus AP name; other families swap tables per the four-tier table above. Drop the aggregates and select `sc.userID, r.FRAMEDIPADDRESS, FROM_UNIXTIME(r.TIME_STAMP)` for the per-subscriber list.

Reading it (verified 2026-12-04 on a canopy AP back after a ~30-minute outage: 62 of 64 active online, 59 started after recovery):

- **Count distinct users, not rows.** A bridged SM often holds several DHCP sessions for one `userID` (one per device behind it, up to 5 seen), so a plain `COUNT(*)`/`SUM` over this join overcounts subscribers and online (48 vs 39 subscribers on one AP, 2026-12-04). `sessions` minus `online` shows how many extra sessions there are.
- **Only `TIME_STAMP` after the recovery proves a session re-established.** DHCP sessions (`CLASS` `ACTIVE#<family>`) can survive a layer-2 outage on the BNG because the lease is still valid, so a session that predates the outage counts as "online" without showing the subscriber passed traffic since. PPPoE sessions (`IW.*`) re-auth with a fresh `TIME_STAMP` (all four on that AP did; the three that predated the outage were all DHCP).
- **Interim updates are hourly** (rows land on the hour from session start; max gap 60 minutes on every BNG, 2026-12-04), so a `LAST_UPDATED` under an hour old says nothing about the last few minutes. One older than ~65 minutes is a dead row the cleanup crons missed; a few on prod are months or years old. The query's join condition excludes them.
- `NASIDENTIFIER` is the BNG's address (e.g. 10.250.10.x). ``radius.`pppoe-terminators` `` lists them with `bng`/`newQos`/`preseem` flags but no names. It is not the pseudowire endpoint in the access router's xconnect.
- `active_offline` is the list to hand a tech: active service, no session. `online` also counts suspended accounts' walled-garden sessions (`CLASS` `SUSPENDED#<family>`), so read `active_online` for "back in service".
- Families with static services (fiber, dedicated; canopy has none) hold a session with no device (see "Customer router MAC" above). `CLASS` doesn't tell them apart (`ACTIVE#fiber` either way): check for an empty `client-mac-address` or the service's `netType='static_configured'` before calling those online.

## AP channel and config history ("has this sector always been on that channel")

The canopy and ubnt AP tables' `history` column is the poller's change log: one line per
change, `2025-12-13 03:35:24 -0700: UPDATE/CHANGE Frequency from "5645.000000" to "5550.0"`
(local time with its offset; the newest line is last). It's the only record of past channels:
`ap_notes` holds hand-written notes that expire, not config.

```sql
-- every AP at one tower, both families; read `history` per row
SELECT 'canopy' fam, a.id, a.name, a.frequency, a.channel_width, a.direction, a.history
FROM service_canopy_aps a JOIN service_canopy_locations l ON l.id = a.location_id
WHERE l.name LIKE '%Example Peak%' AND a.state = 'active'
UNION ALL
SELECT 'ubnt', a.id, a.name, a.active_frequency, a.channel_width, a.direction, a.history
FROM service_ubnt_aps a JOIN service_ubnt_locations l ON l.id = a.location_id
WHERE l.name LIKE '%Example Peak%' AND a.state = 'active';
```

- Field labels differ per family (surveyed 2026-12-17). Canopy logs `Frequency`, `Channel width`,
  `Color Code`, `MAC` and SNMP community changes; only `frequency` is tracked, which is the
  live column there (see gotchas.md). Ubnt logs `frequency` and `ACTIVE frequency` (older
  rows: `Active Frequency`), `channel_width`, `txpower`, firmware and board changes.
- A canopy `Frequency` change to `0.0` and back within one or two 5-minute scans is a missed poll
  (AP rebooting or unreachable), not a channel change.
- To test overlap, compare edges: center ± width/2. A 5550/30 sector (5535–5565) and a 5570/20
  one (5560–5580) overlap by 5 MHz. Replay both histories to date when the overlap began.
- `ams_query.py` masks credential changes inside these logs (SNMP community lines), whatever
  the column is aliased to. Other clients print them.

## IP tenure: how long has this user held this IP

"How long has `<user>` had its current IP" comes up from support; AMS can give a floor, not a history.

```sql
-- current DHCP/PPPoE address and how long this session has held it
SELECT USERNAME, FRAMEDIPADDRESS, CLASS, NASIDENTIFIER,
       FROM_UNIXTIME(TIME_STAMP)   AS session_start,
       FROM_UNIXTIME(LAST_UPDATED) AS last_interim,
       ROUND((UNIX_TIMESTAMP() - TIME_STAMP) / 3600, 1) AS hours_held
FROM radius.RADONLINE
WHERE USERNAME = '1234567@infowest.net';   -- or WHERE FRAMEDIPADDRESS = '203.0.113.42' for the reverse lookup
```

- `TIME_STAMP` is the RADIUS accounting-start of the *current* session, so `hours_held` means "at least this long". A re-auth (ONT reboot, PPPoE reconnect) replaces the row even when the client gets the same address back, and the earlier tenure is gone. Report it as "since <date>", not as the total time on that IP.
- There is nowhere else to look for DHCP history: `radius.sessionList` is empty on prod, `dhcp_client_leases.started/renewed/expires` has had no writer since the Incognito cutover, and the ONT/SM rows don't carry the IP. Real lease history is in the Incognito DHCP server's lease database, not on this host.
- Static assignments are the exception: `service_static_ips_history` (`userID`, `ip`, `assigned_at`/`unassigned_at` epochs) gives real intervals. Check `service_<family>.netType` first — a `dhcp` service will have no rows there.
- **Lease length is not in AMS.** Whether an address expires after 12 h or 7 days is a per-scope setting on the Incognito server; `incognito_static_cache` mirrors static reservations only. Don't infer a lease time from `LAST_UPDATED - TIME_STAMP`; that is the interim-accounting cadence, not the DHCP lease.

## Churn by tower (cancelled customers' sites)

Cancelling a wireless service **deletes** its `service_canopy` / `service_ubnt` row (no
`statusID = 0` rows exist; verified 2026-10-27), so the four-tier walk above only ever reaches
current customers. The tower a cancelled customer was on survives in `account_changes`
(`change_name = 'MODIFICATION'`, text in `description`):

| Event | `description` pattern |
|---|---|
| Radio removed | `CANOPY - SM <mac> (<sm id>) removed. (#…)` · `UBNT - Subscriber unit <mac> (<su id>) removed. (#…)` |
| Radio put on an AP | `CANOPY - SM assigned to AP <ap name>(<ap id>) (#…)` · `UBNT - SU assigned IP [<ip>] and to AP <ap name>(<ap id>) (#…)` |

Take the latest same-family assignment before the removal; the `(<ap id>)` is
`service_canopy_aps.id` / `service_ubnt_aps.id`, then walk `*_locations` → `sites`. That placed
92% of 2025-10 → 2026-10 removals. A removal is a swap, move or upgrade unless the Sonar
account is now closed, so classify against **live Sonar** (`account_status { activates_account }`,
cancel reason = custom field 262). Don't use the AMS caches for this: `sonar_account_info`'s
newest `cancel_timestamp` is 2021-02-01 and `sonar_custom_fields` holds only ~150 field-262
rows. `DELETE USERID` entries aren't a substitute either: their reason is only "Customer
Request / Billing Cleanup / Other", and they include mail-only users.

`scripts/churn_by_site.py` runs the whole recipe (AMS + Sonar, ~1 minute) and prints per-site
subscribers now (every service row, suspended and vacation included), churned, churn %, speed/service churn, competitor and moved-away counts.

## External ID crosswalk

| authenticate column | Points at |
|---|---|
| `accounts.accountID` | Sonar account ID (identical, not a mapping) |
| `sites.id` | NetBox `Site.custom_fields.ams_id`; Icinga `host.vars.site_id` |
| `sites.sonar_site_id`, `offices.sonar_location_id` | Sonar network sites / locations |
| `*_sms/_sus/_ont.sonar_inventory_id` | Sonar inventory item (also the SM's only GPS path — SM lat/lon columns are vestigial NULLs) |
| `*_service_levels.sonar_service_id`, `*_models.sonar_model_id` | Sonar services / models |
| `service_fiber_smx_ont.smx_id` | Calix SMx ONT ID |
| `service_cnwave_e2e.cnmaestro_id` | cnMaestro E2E controller |
| `service_ubnt_sus.mac` | UISP airMax station `identification.mac` (uisp-api). The station's UISP device name is also the customer's `users.userID` |
| `sites.towercoverage_id`, `*_aps.towercoverage_id` | TowerCoverage |
| `accounts.underline_uuid` / `strata_uuid` | Wholesale fiber partners |
| `sites.alias` | The dotted site code `{CTY}.{SFX}` (`SGU.WBH`, `RCH.GLN`) that every other system keys on: the cnHeat site name token is `{ST}-{CTY}-{ALIAS}` built from it (`UT-WCO-SGU.WBH`), NetBox slugs are `SGU_WBH`, Icinga host names start with it. Not all rows are dotted (`sct2`, `Knoll`, `SGU TDC RO`) — see gotchas |

**UISP radios to accounts** (verified 2026-10-28 on a 25-station sample from the Overton UISP): every station MAC matched `service_ubnt_sus.mac` (compare lowercase colon form), and `service_ubnt.su_id` → `service_ubnt.user_id` → `users.id` gave a `users.userID` equal to the UISP device name for 24 of 25 (the other carried a default `@ubiquiti.com` name). All 25 had `accountID` and `sonar_inventory_id`. Sonar's own `radius_accounts` is empty on InfoWest, so this AMS walk is the only RADIUS-login path from a radio to an account.

```sql
SELECT LOWER(s.mac) mac, u.userID, u.accountID, s.sonar_inventory_id
FROM service_ubnt_sus s
JOIN service_ubnt su ON su.su_id = s.id
JOIN users u ON u.id = su.user_id
WHERE LOWER(s.mac) IN ('aa:bb:cc:00:00:01')
```

Keep `accountID` a canonical decimal string end-to-end in JS pipelines — never `Number()`/`parseInt()` it (Int64 discipline).

Sonar caches inside authenticate (`sonar_account_info`, `sonar_services`, `sonar_custom_fields`, …) are caches. When cache and Sonar disagree, Sonar wins.
