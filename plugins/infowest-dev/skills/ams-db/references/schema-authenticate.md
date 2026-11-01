# Database schema — `authenticate` (`$AUTHDB`)

> Bundled copy of iw-ams `docs/database-schema.md`. Links to `database-schema-<db>.md` mean this skill's `schema-<db>.md`; the other docs it links (`ip-management.md`, `glossary.md`, `security-notes.md`, `service-provisioning.md`, …) live in iw-ams `docs/` and aren't bundled.

The core AMS database: customer **identity** (accounts / contacts / users) and the **service** tables
(one family per access technology) plus their tower/equipment inventory. Verified against the live
`authenticate` schema (via `information_schema`) — column types, keys, FKs, and indexes are real, not
inferred.

This is the **`$AUTHDB`** database (`library/*` reach it through the global `$AUTHDB` `DBUtil` object). AMS
spreads other concerns across separate databases (`$RADIUSDB`, `$AASDB`, `$MAILDB`, `$IWDATADB`,
`$IWMAPSDB`, the separate **`rwhois`** DB via `rwhoisdb.inc`/PEAR, …) — RADIUS, the AAS audit log,
mail/aliases, dialup, DHCP-lease caches, and the IP-allocation registry live there and are **not** in this
doc (rwhois IP tree → [ip-management.md](ip-management.md)).

> **Scope:** the **full** `authenticate` schema is now captured — a DB-admin `information_schema`
> export (June 2026) covering **all 284 tables** (names, engines, row counts, columns, FKs). The 33
> core identity/service tables below keep full column detail (verified earlier via a GRANT-scoped
> credential — note that credential, used by n8n, still sees *only* those 33); the other 251 tables
> are inventoried in [Full-schema inventory](#full-schema-inventory--all-284-tables) below, with
> column detail for the high-value ones.

> **Engine:** InnoDB with **enforced foreign keys** — the relationships below are real DB constraints, not
> just naming conventions. (Earlier docs assumed MyISAM/by-convention; that's wrong for this DB.)

## Scale (approximate row counts)

InnoDB `TABLE_ROWS` estimates (optimizer figures, not exact) at time of capture — useful for relative
sense, not billing:

| identity | rows | subscribers (service main) | rows | CPE / customer devices | rows | upstream (APs/OLTs/DNs) | rows |
|---|--:|---|--:|---|--:|---|--:|
| `contacts` | 87.9k | `service_canopy` (cambium) | 7.9k | `service_ubnt_sus` | 18.4k | `service_ubnt_aps` | 668 |
| `accounts` | 71.0k | `service_ubnt` | 7.8k | `service_canopy_sms` | 11.4k | `service_canopy_aps` | 255 |
| `users` | 31.6k | `service_fiber` | 6.3k | `service_fiber_smx_ont` | 7.6k | `service_fiber_gofiber_devices` | 212 |
| `sites` | 365 | `service_cnwave` (TG) | 831 | `service_cnwave_cns` | 1.3k | `service_cnwave_dns` | 105 |
| | | `service_other_dedicated` | 454 | `service_cnwave28_sms` | 187 | `service_fiber_smx_olt` | 29 |
| | | `service_other_pppoe` | 131 | | | `service_cnwave28_aps` | 19 |
| | | `service_cnwave28` (5G-NR) | 120 | | | | |

Other: `service_fiber_smx` 5.0k, `service_fiber_gofiber_interfaces` 2.5k (2,496 measured 2026-08-19; devices 212 same read), `service_fiber_gofiber` 76;
locations 13–335 per family; model tables 5–17. **`service_fiber_locations` is empty (0)** — fiber uses
`service_fiber_smx_locations` (27) / gofiber device locations instead. (rwhois scale is in
[ip-management.md](ip-management.md): `ips` ~57.7k, `networks` ~12.5k, `ips_logs` ~676k.)

Full row counts for all 284 tables are in the inventory below — note the **biggest tables in the DB
are audit logs**, not service data: `search_log` 2.06M, `account_changes` 1.96M, `account_views`
1.89M, plus the 1.35M-row `address`/`address_fabric` pair.

## Conventions that apply everywhere

- **Timestamps are Unix epoch integers** (`int(10)/(12)/(16) unsigned`), **not** `DATETIME` — e.g.
  `install_date`, `contract_date`, `lastStatusChange`, `status_changed`, `*_seen`, `*_checked`. `0` = unset.
- **Dual-key migration in progress.** Every identity/service table carries *both* a legacy business key
  **and** a newer surrogate `int` key, and FKs exist on both:
  - `accounts`: legacy `accountID int(6)` (PK) **+** `id int(16) auto_increment` (UNI).
  - `contacts`: legacy `contactID varchar(14)` like `cid-NNNNN` (PK) **+** `id` (UNI).
  - `users`: `userID varchar(64)` (PK, the login) **+** `id` (UNI); links out via *both* `accountID`→
    `accounts.accountID` and `account_id`→`accounts.id`, `contactID`→`contacts.contactID`.
  - Service tables link to users via *both* `userID`→`users.userID` and (canopy/ubnt) `user_id`→`users.id`.
  Treat the `*_id`/`user_id`/`account_id` int columns as the newer path; the string keys are legacy and
  still load-bearing.
- **`lat`/`lon`** (`decimal(9,6)` or `float`) appear on nearly every row — geo is first-class (Maps).
- **`returnValues`** (`varchar(255)` or `tinyblob`) = the **RADIUS reply attributes** for that service
  (`Filter-Id`, `Framed-Route`, …). See [account-view.md](account-view.md) "Service Return Values".
- **`statusID`** (`tinyint`) per service: `1`=active, `-1`=suspended, **`-2`=vacation** (see
  [glossary.md](glossary.md); names are DB-driven via the `status` table).
- **`history`/`info`/`*_info`/`notes`** are `mediumtext`/`mediumblob` free-form (often JSON) scratch fields.
- **Shared device credentials** (`admin_user`/`admin_pass`/`ro_user`/`ro_pass`/`snmp_ro`) have **default
  values baked into the schema**. Those defaults are **redacted** here as `‹default cred — see live schema›`;
  flagged in [security-notes.md](security-notes.md).

---

## Identity core

### `accounts` — the billing/customer account (PK `accountID`)

| column | type | notes |
|--------|------|-------|
| `accountID` | int(6) unsigned **PK** | legacy account number |
| `adminID`, `techID`, `billingID` | varchar(14) (`cid-…`) | role contacts → `contacts.contactID` (`adminID` indexed) |
| `org` | varchar(128) | organization/name, but blank on almost every row (6,758 of 6,759 business accounts, 2026-11-13); the customer's name is `contacts.name` on the role contacts |
| `street`,`city`,`state`,`zip`,`country` | varchar | account address |
| `phone`,`fax` | varchar(32) | |
| `accountType` | enum('residential','business','internal','unknown') | |
| `auditDate` | int(12) | epoch |
| `lat`,`lon` | double(7,6) | |
| `lock` | tinyint(1) | record lock |
| `id` | int(16) unsigned **UNI auto_inc** | surrogate key (newer FK target) |
| `underline_uuid`,`strata_uuid` | varchar(36) | external system links (Underline / Strata) |

### `contacts` — people (PK `contactID` = `cid-N`)

| column | type | notes |
|--------|------|-------|
| `contactID` | varchar(14) **PK** | `cid-…` |
| `name`,`company` | varchar(128) | `name` indexed |
| `address`,`city`,`state`,`zip`,`country` | varchar | `country` default `US` |
| `voice`,`fax`,`cell` | varchar(64) | all indexed |
| `email`,`alt_email` | varchar(128) | `email` indexed |
| `lat`,`lon` | decimal(9,6) | |
| `id` | int(16) **UNI auto_inc** | surrogate |
| `lock` | tinyint(1) | |

### `users` — login / service-bearing UserID (PK `userID`)

| column | type | notes |
|--------|------|-------|
| `userID` | varchar(64) **PK** | the login (e.g. `test2@ppp.infowest.com`) |
| `password` | varchar(128) | hashed |
| `clearpasswd` | varchar(128) | **cleartext password** (see [security-notes.md](security-notes.md)) |
| `contactID` | varchar(14) → `contacts.contactID` | (`contactID,accountID` composite index) |
| `accountID` | int(6) → `accounts.accountID` | legacy link |
| `account_id` | int(16) → `accounts.id` | newer link |
| `expiration` | int(12) | epoch |
| `userLock` | tinyint(1) | |
| `passwordDate`,`creationDate`,`auditDate` | int(12) | epoch |
| `id` | int(16) **UNI auto_inc** | surrogate (service `user_id` → this) |
| `totp_*` | enum/varchar/int | TOTP 2FA: `algorithm`, `secret`, `bits`, `last_timestamp`, `change_date` |

### `sites` — physical tower/POP sites (PK `id`)

| column | type | notes |
|--------|------|-------|
| `id` | int(10) **PK auto_inc** | |
| `name`,`alias` | varchar | |
| `lat`,`lon` | decimal(9,6) | |
| `address`,`city`,`county`,`state`,`postal_code` | varchar | `state` char(2) |
| `time_zone_offset` | tinyint(1) | |
| `office_id` | int(10) → `offices.id` | owning office (default `1` = STG) |
| `sonar_site_id` | int(11) | Sonar linkage |
| `towercoverage_id` | int(9) | TowerCoverage linkage |
| `aggregator`,`active` | tinyint(1) | |

**Identity relationship graph:** `users` is the hub — `userID` is the login; `accountID`/`account_id`
group UserIDs under one `accounts` row; `contactID` attaches a person. `accounts` names three role
contacts (`adminID`/`techID`/`billingID`). Each `service_<type>` row hangs off a `users` row.

---

## Service tables — the shared shape

Every per-customer `service_<type>` row (canopy, cnwave, cnwave28, fiber, ubnt, other_dedicated,
other_pppoe) shares this skeleton; only the **deltas** are listed per family below.

| column | type | meaning |
|--------|------|---------|
| `id` | int **PK auto_inc** | service row id |
| `userID` | varchar(64) **UNI** → `users.userID` | owner (one service row per user per type) |
| `statusID` | tinyint | active/suspended/vacation |
| `<device>_id` | int **UNI** → customer-device table | `sm_id`/`su_id`/`cn_id` (the assigned CPE radio/ONT) |
| `service_id` / `serviceLevel` | int → `…_service_levels` | QoS tier / rate plan |
| `contract_date`,`install_date` | int (epoch) | contract expiry / install |
| `staticIP` | tinyint | has a static IP |
| `returnValues` | varchar/tinyblob | RADIUS reply attrs |
| `install_address`/`_city`/`_state`/`_zip` | varchar | service location |
| `lat`,`lon` | decimal(9,6) | + `gps_state` enum(unset/api/manual), `gps_lock`, `gps_update` |
| `census_block_fips_code` | varchar(16) | FCC 477/BDC reporting |
| `ipv6` | tinyint | IPv6 (DHCPv6-PD) enabled |
| `lastStatusChange` | int (epoch) | |

`netType enum('dhcp','pppoe','static_configured')` appears on **fiber** and **cnwave28**;
`other_dedicated` uses `enum('dhcp','static_configured')`. See connectivity semantics in
[account-view.md](account-view.md) and [service-provisioning.md](service-provisioning.md).

---

## cambium (`canopy`)

**Topology:** `service_canopy` → customer **SM** (`service_canopy_sms`) → **AP** (`service_canopy_aps`) →
**location** (`service_canopy_locations`) → `sites`. AP model via `service_canopy_ap_models`.

- **`service_canopy`** — adds `user_id`→`users.id`, `dynamic_ips`/`static_ips` counts, `no_contract`,
  `xstop_enabled`, `data_vlan`(default 1)/`tagged_vlans`(default 250), `bridge_table_limit`, `gps_*`.
  `sm_id`→`service_canopy_sms.id` (UNI). `service_id` is **not** FK-constrained here.
- **`service_canopy_aps`** (the tower sector, ~60 cols) — grouped:
  - *identity/net:* `name`, `ip`(UNI), `mac`(UNI), `location_id`, `model_id`→`…_ap_models`, `vendor_id`→`vendors`, `antenna_id`→`antennas`, `state` enum(notinstalled/active/inactive/removed/prep)
  - *RF:* `band`(big enum incl. ePMP 5/6 GHz), `frequency`/`active_frequency`/`channel_width`, `polarization`, `gain`, `color_code`/`color_code_list`, `direction`, `sector_width`, `tilt`, `height`/`height_type`(agl/har — feet; `har` = height above the **roof**, not the ground, so a 3 ft `har` mast is 3 ft over the building. Anything exporting heights (e.g. to cnHeat) must branch on it; ignoring it models a rooftop radio at ground level)
  - *config/mgmt:* `admin_user`/`admin_pass` ‹default cred›, `snmp_ro`/`snmp_rw` ‹default cred›, `https`, `auto_config`(yes/no), **`opt66`** (DHCP Option-66 default-config string — see [service-provisioning.md](service-provisioning.md)), `mgmt_vlan`(default 511), `user_limit`(default 60)
  - *edge migration:* **`isg_ready`/`bng_ready`** (the ISG→BNG flags — see account-view.md edge model)
  - *telemetry/ops:* `associated`/`associated_checked`/`assigned_associated`/`idle`, `cnheat_status`, `freq_mismatch_*`, `associations_checked`, `ap_info`(mediumtext), `history`
  - *inventory:* `serial`, `part_number`, `invoice_date`/`invoice_number`, `received_date`, `tracking_number`
- **`service_canopy_sms`** (customer SM, ~55 cols) — `mac`(UNI), `model`/`model_id`→`service_canopy_sm_models`, `ap_id`→`…_aps`, `canopy_id`→`service_canopy`, `office_id`→`offices`, `vendor_id`, `ip`/`ip_expires`/`net_id`/`dhcp_last_seen`, **`mode` enum('cpe_pppoe','cpe_dhcp')**, **`lock_state` enum('unlocked','locked')** + `lock_state_changed` (the AP-ACL lock from [service-provisioning.md](service-provisioning.md)), `status` enum(ready/damaged/rma/testing/…/assigned), `sonar_inventory_id`/`sonar_ip_assignment_id` (Sonar links), `cnmaestro_status`, `firmware`, `running_config`(+ts), `last_seen_*`, `admin_*`/`snmp_*` ‹default cred›, install address, inventory fields.
- **`service_canopy_locations`** — `name`, `active`, `lat`/`lon`, `site_id`→`sites`, `office_id`, `notes`.
- **`service_canopy_ap_models`** — `id`, `name`.

## ubnt (Ubiquiti airMAX)

**Topology:** `service_ubnt` → **SU** (`service_ubnt_sus`) → **AP** (`service_ubnt_aps`) →
`service_ubnt_locations` → `sites`; models in `service_ubnt_ap_models` / `service_ubnt_su_models`.

- **`service_ubnt`** — like the shared shape + `user_id`→`users.id`, `su_id`→`service_ubnt_sus.id`,
  `service_id`→`service_ubnt_service_levels`, `contract_date`, `no_contract`, `auditignore`,
  `firmware_checked`, `sonar_svc_id`, `data_vlan`/`tagged_vlans`.
- **`service_ubnt_aps`** (~75 cols) — superset of the canopy AP shape plus airMAX specifics
  (but **no `height_type`** column — its `height` is always AGL):
  `ssid`(default InfoWest)/`psk`, `wpa`-ish `ro_user`/`ro_pass` ‹default cred›, `snmp_ro`/`snmp_ro_community` ‹default cred›,
  **`auto_acl` enum('yes','no','pending','radius','pendingradius')** + `last_acl_update` (RADIUS-ACL automation),
  `compat_mode` enum(pre_ac_acl/pre_ac_eap/ac_ac_only/ac_any_eap), `channel_shifting`/`channel_width`,
  `txpower`, `scan_list`, `ave_lat`/`ave_lon`/`ave_altitude`/`altitude`, `gps_sync`/`gps_ave_count`,
  `firmware`/`version`/`board_name`, `uptime`/`last_contact`/`associated_radios_seen`, `isg_ready`/`bng_ready`,
  `su_mgmt_vlan`(default 510), inventory fields, `cnheat_status`.
- **`service_ubnt_sus`** (customer SU, ~50 cols) — `mac`(UNI, default `00:00:00:00:00:00`), `ip`(UNI)/`net_id`/`ip_expires`/`dhcp_last_seen`, `ap_id`/`associated_ap_id`→`…_aps`, `model_id`, `office_id`, `mode` enum(router/bridge), `status` enum, **`lock_state`** (+changed), `associated_*` (state/seen/time/su_ip), `platform`/`firmware`, `dfs_enabled`, `recent_lan_macs`(mediumtext), `unms_status`, `sonar_inventory_id`/`sonar_ip_assignment_id`/`last_sonar_sync`, `height`(default 6.1), inventory.
- **`service_ubnt_ap_models`** — `name`, `band` enum, `board_name`, `description`, `sonar_model_id`.
- **`service_ubnt_locations`** — adds `office_id`, `unms_site_id` (UNMS linkage).

## cnwave60 (Terragraph) — `cnwave`

**Topology:** `service_cnwave` → **CN** (`service_cnwave_cns`) → **DN** (`service_cnwave_dns`) →
`service_cnwave_locations` (→ `sites`, `service_cnwave_e2e`). Note the customer device is `cn_id`.

- **`service_cnwave`** — shared shape + `cn_id`→`service_cnwave_cns.id`, `service_id`→`service_cnwave_service_levels`, `cnmaestro_name`. (No netType; pure managed.)
- **`service_cnwave_cns`** (client node) — `mac`(UNI), `dn_id`→`…_dns`, `model_id`→`service_cnwave_cn_models`, `sector`, `office_id`, `status` enum(…,'dn'), `cnmaestro_name`/`cnmaestro_link`, `ip`, **RF telemetry:** `cn_status`(online/offline)+time, `sw_version`, `last_rssi`/`last_rx_mcs`/`last_tx_mcs`/`last_fade_margin`/`last_temp`(+checks), `last_reboot_reason`, `admin_*` ‹default cred›, inventory.
- **`service_cnwave_dns`** (distribution node) — `location_id`, `name`, `state` enum, `ip`/`mac`(UNI), RF (`direction`/`sector_width`(default 280)/`tilt`/`height` + `height_type` agl/har), **`pop_node`** (is a PoP), `status`(online/offline)+time, `sw_version`, `cnheat_status`, `last_temp`, `isg_ready`/`bng_ready`, `cnmaestro_name`, `towercoverage_id`, inventory, `admin_*` ‹default cred›.
- **`service_cnwave_locations`** — `site_id`→`sites`, `office_id`, `cnmaestro_name`, `e2e_id`→`service_cnwave_e2e` (E2E controller).

## cnwave28 (5G-NR) — `cnwave28`

**Topology:** `service_cnwave28` → **SM** (`service_cnwave28_sms`) → **AP** (`service_cnwave28_aps`) →
`service_cnwave28_locations` → `sites`.

- **`service_cnwave28`** — shared shape + `sm_id`→`service_cnwave28_sms.id`, `service_id`→`service_cnwave28_service_levels`, **`netType`** enum(dhcp/pppoe/static_configured), `data_vlan`(default 600).
- **`service_cnwave28_aps`** — `location_id`, `name`, `state` enum, `ip`/`mac`(UNI), `direction`/`sector_width`(default 120)/`tilt`/`height` (+`height_type` agl/har), `service_radius`, `user_limit`, `isg_ready`/`bng_ready`(default 1), `cnheat_status`, `towercoverage_id`, `admin_*` ‹default cred›, inventory.
- **`service_cnwave28_sms`** — `mac`, `model_id`→`service_cnwave28_sm_models`, `ap_id`, `office_id`, `ip`/`net_id`→`service_cnwave28_sm_nets`, `status` enum, **`lock_state`** (+changed), `sonar_inventory_id`, `admin_*` ‹default cred›, inventory.
- **`service_cnwave28_locations`** — `site_id`→`sites`, `office_id`.

## fiber

One service type with a **`provider_id`** selector (`service_fiber_providers`) that swaps the delivery
sub-tables. `serviceLevel`→`service_fiber_service_levels`.

- **`service_fiber`** — shared shape + `serviceLevel`, `netType`(dhcp/pppoe/static_configured),
  `large_nat`, `returnValues` (tinyblob), `provider_id`→`service_fiber_providers`.
- **GoFiber–Cisco (active-ethernet):**
  - `service_fiber_gofiber` — join: `user_id`→`service_fiber.id`, `device_id`→`…_gofiber_devices`.
  - `service_fiber_gofiber_devices` — `location_id`→`service_fiber_locations`, `name`, `ip`(UNI), `device_type` enum(cisco_ios/cisco_iosxr/ufiber/planet/other), `model`, `mac_table`(mediumblob), `admin_user`/`admin_pass`/`admin_enable` ‹default cred›, `provider_id`, `last_contacted`.
  - `service_fiber_gofiber_interfaces` — composite PK (`device_id`,`interface`); `user_id`→`service_fiber.id`, `reserved`, `admin_state`/`link_state`/`link_speed`, `error_*`/`rate_*`, `rx_signal`/`tx_signal`, `config`(text), `last_contacted`.
- **Calix SMx (GPON):**
  - `service_fiber_smx` — `user_id`→`service_fiber.id`, `ont_id`→`…_smx_ont`, `port_name`, `vlan`/`vlan_tagged`, `legacy_prov`, `is_dev`, plus St-George-area `sunriver*` TV/STB fields.
  - `service_fiber_smx_olt` — `location_id`→`…_smx_locations`, `status` enum(active/inactive/prep), `name`, `ip`/`mac`/`serial`, `data_vlan`, `admin_user`/`admin_pass` ‹default cred›, `is_dev`.
  - `service_fiber_smx_ont` — `model_id`→`service_fiber_smx_ont_models`, `olt_id`→`…_smx_olt`, `office_id`, `smx_id`, `fsan`/`mac`, `status` enum, `mode` enum(bridge/router), `global`, **connected state:** `connected_olt_id`/`connected_shelf`/`connected_slot`/`connected_pon`/`connected_seen`, `alarm_state`(default 3), Sonar links (`sonar_inventory_id`/`sonar_network_site_id`/`sonar_address_id`), inventory.
  - `service_fiber_smx_locations` — `office_id`/`site_id`→`sites`, `name`, `lat`/`lon`.
- **`service_fiber_locations`** — `site_id`→`sites`, `name`, `lat`/`lon`, `notes`.

## other_dedicated / other_pppoe

Business/fallback BNG services (see [account-view.md](account-view.md) "`other` — the catch-all").

- **`service_other_dedicated`** — shared shape + `serviceLevel`→`service_other_dedicated_service_levels`,
  `netType`(dhcp/static_configured), **`fcc_technology_code`**→`fcc_technology_codes` (Form-477),
  **`preseem_bucket_id`**. (Routed Network(s) live in the separate `service_other_dedicated_nets`
  table — documented in the inventory below; see also [ip-management.md](ip-management.md).)
- **`service_other_pppoe`** — shared shape + `serviceLevel`→`service_other_pppoe_service_levels`,
  `preseem_bucket_id`.

---

## tachyon (Tachyon Networks 60 GHz) — confirmed in the DB

**Now confirmed by the full-schema export** (previously invisible to the GRANT-scoped credential and
inferred only from `library/service_tachyon.inc`). It **does mirror the ubnt family** as predicted —
same SU→AP topology, same table naming, same shared service shape — just slimmer (early-lifecycle: 6
service rows, 4 SUs, 4 APs). AP-ACL lock/unlock works the same way (against `RADONLINE`).

**Topology:** `service_tachyon` → **SU** (`service_tachyon_sus`) → **AP** (`service_tachyon_aps`) →
`service_tachyon_locations` (→ `sites`, `offices`); plus `service_tachyon_su_models`,
`service_tachyon_su_nets`, `service_tachyon_service_levels`. All FK-enforced.

- **`service_tachyon`** — exactly the shared service shape (`userID`→`users.userID`, `statusID`,
  `su_id`→`…_sus`, `service_id`→`…_service_levels`, `install_date`/`install_*`, `staticIP`,
  `returnValues`, `lat`/`lon` + `gps_*`, `census_block_fips_code`, `ipv6` **default 1**). Deltas vs
  ubnt: **no `user_id`→`users.id`** (legacy string key only — no surrogate-key FK here), no
  `contract_date`/`no_contract`, no `data_vlan`/`tagged_vlans`, no `netType` (pure DHCP), and
  `userID` is MUL, not UNI.
- **`service_tachyon_sus`** — the ubnt-SU skeleton minus airMAX telemetry: `mac`(UNI), `model_id`,
  `ap_id`, `office_id`, `vendor_id`, `ip`/`ip_expires`/`net_id`/`dhcp_last_seen`, `status` enum
  (same 8 values as canopy/ubnt), **`lock_state`/`lock_state_changed`** (the AP-ACL lock —
  [service-provisioning.md](service-provisioning.md)), `sonar_inventory_id`,
  `admin_user`/`admin_pass` ‹default cred›, `history`, inventory fields. **No** `associated_*`,
  `platform`/`firmware`, `mode`, or `unms_status` columns (no per-SU telemetry sync yet).
- **`service_tachyon_aps`** — slim AP: `location_id`, `name`, `state` enum(notinstalled/active/
  inactive/removed/prep), `ip`/`mac`(UNI), `direction`/`sector_width`(default 120)/`tilt`/`height`
  (+`height_type` agl/har), `service_radius`, `user_limit`(default 60),
  **`isg_ready`/`bng_ready`(default 1)**, `cnheat_status`, `vendor_id`, `admin_user`/`admin_pass`
  ‹default cred›, inventory. No band/frequency/SSID/ACL columns — closest shape is
  `service_cnwave28_aps`, not the big ubnt AP table.
- **`service_tachyon_locations`** — standard: `name`, `active`, `lat`/`lon`, `site_id`→`sites`,
  `office_id`→`offices`, `notes`.
- **`service_tachyon_su_nets`** — standard `*_nets` shape (`net`/`bits`/`gateway`/`start_ip`,
  `location_id`) **plus** `sonar_ip_net_pool_id`/`sonar_ip_net_id` (Sonar IPAM links).
- **`service_tachyon_su_models`** — `name`, `sonar_model_id`.
- **`service_tachyon_service_levels`** — the modern levels shape (see the service-levels pattern
  below): `description`, `mir`, `bandwidth`, `down_label`/`up_label`, `burst`, `penalty_up`/`_down`,
  `fcc_upload_code`/`fcc_download_code`, `sonar_service_id`, `down/up_cir_mbits`/`…_mir_mbits`,
  `sort_order`. No `_offered`/`_vsa` companions (yet).

---

# Full-schema inventory — all 284 tables

A DB-admin `information_schema` export (June 2026) captured the **entire** `authenticate` schema:
**284 tables, all InnoDB**. The 33 core identity/service tables keep their full column detail above;
the other **251** are inventoried here by domain — full columns only for high-value tables, a
one-line role for the rest (derived from columns + code grep; marked *unverified* where neither
proves the purpose). Row counts are optimizer estimates at export time.

## Identity, audit & ops logging

The three biggest tables in the whole DB live here — audit logs dwarf the service data.

| table | rows | role |
|-------|--:|------|
| `account_changes` | 1.96M | per-account audit log — **full detail below** |
| `account_views` | 1.89M | every admin view of a UserID (`viewID`, `userID`, `adminID`, `timestamp`) — heavyweight |
| `search_log` | 2.06M | every footer/admin search (`adminID`, `searchTime`, `searchQuery`, `searchType`) — heavyweight |
| `account_notes` | 5.9k | staff notes per account (`note`, `adminID`, `timestamp`, `popup` flag) |
| `account_checkup` | 8 | per-account checkup worksheet (canit/xstop/dialup/speed/backup notes) |
| `account_suspensions` | 84 | accounts in the suspension flow (`accountID`, `name`) |
| `adminlock` | 0 | admin record lock (`adminID`, `timestamp`) |
| `sharedlocks` | 1 | named cross-process locks (`name`, `state`, `locktime`, `expiretime`) |
| `call_logs` / `call_categories` / `call_types` | 18.2k / 10 / 52 | support-call logging (start/stop, office, type → category) |
| `ap_notes` | 117 | per-AP notes with `expire_time` (any service family via `ap_id`+`service`) |
| `pue_stats` | 1.2k | **PUE = equipment-pickup** job stats (RT-ticket-linked: `rt_attachment_id`, `ap_id`, `speed`) — PUEs are Sonar Jobs created on wireless deactivation via `service_create_pue_ticket()` → `sonar_create_pue()` (`library/services.inc`, `library/sonar.inc`); rows are written by `scripts/rt_pue_get_gps.php` from RT attachments and read by `web/googleapi/customermap.php` |
| `bandwidth_notices` | 56.1k | usage-notice emails sent (`userID`, `type`, `service`, `email`) |
| `extra_bandwidth` | 321 | per-user bandwidth grants (`month_issued`, `bandwidth_remaining`, `reoccurring`; `mmds_modem_id` betrays MMDS-era origin) |
| `throttled_users` | 31.0k | throttle/unthrottle history per user+service |
| `suspended_wireless` | 2.7k | wireless suspension tracking (`suspended`, `removed` epochs) |
| `bug_workaround_kludge` | 0 | single `id` column; exactly what the name says |

### `account_changes` — the Account History log (full detail)

The audit trail behind **Account History** ([account-history.md](account-history.md)) physically
lives here in `authenticate` (distinct from the AAS log in `$AASDB`):

| column | type | notes |
|--------|------|-------|
| `changeID` | mediumint(8) unsigned **PK auto_inc** | ⚠ mediumint caps at 16.7M — 1.96M used |
| `userID` | varchar(64) (MUL) | affected UserID |
| `accountID` | int(6) unsigned (MUL) | affected account |
| `adminID` | varchar(64) | who made the change |
| `timestamp` | int(12) unsigned | epoch |
| `change_name` | varchar(128) default `-` | change type label |
| `description` | mediumblob | free-form change detail |

## Auth, capabilities & sessions

The DB side of the auth model in CLAUDE.md (the `AMS` capability in realm `secure.infowest.com`,
checked by `00_load_this_first.inc` / `IWAuthSession`):

| table | rows | role |
|-------|--:|------|
| `capability` | 1051 | **the grant table** — full detail below |
| `capabilities` | 39 | capability catalog (`name` PK, `description`) |
| `capability_realms` | 11 | realm ↔ serviceName map (composite PK `realm`,`serviceName`) |
| `capability_sessions` | 1435 | legacy session store (`sess_key`, `userID`, `ipADDRESS`, `sec_expire`/`stamp_expire`, `access`) |
| `capabilities_role` / `capabilities_role_caps` | 2 / 22 | role → capability bundles (`role_id`, `capability_name`→`capabilities.name`, FK-enforced) |
| `capability_cams` | 45 | per-account CAMS access grants (`userID`,`accountID`,`permit`,`ip`/`prefix`) — see CAMS in [glossary.md](glossary.md) |
| `capability_dns` | 1 | per-domain DNS-admin grants (`userID`,`domain`,`permit`) |
| `iw_gwebsessions` / `iw_gwebsessiondata` | 77.8k / 1 | the cross-domain SSO session store behind `infowest_session` (`sid`, `userID`, `appID`, `clientIP`, `lastActivity`, `expires`) + per-session key/value data |
| `api_token_cache` | 56.8k | cached vendor API tokens (`url`,`username`,`token_type` plain/basic/bearer,`token`,`expires`) — **live tokens as row data** |
| `cnmaestro_token` | 0 | cnMaestro OAuth token cache |
| `bad_password_words` | 4.5k | password blacklist (`word`) |

**`capability`** (the per-user grant): composite PK (`userID`, `name`, `realm`, `priority`);
`permit tinyint(1)` (allow/deny), `ip varchar(64)` + `prefix` (source-IP restriction), `comment`.
Authorization = "does `userID` hold capability `name` in `realm` (optionally from this IP)" — this
is exactly the `AMS`-capability lookup the bootstrap performs.

Reading grants for an access review or "who can do X" question:

- **Only `permit = 1` is access.** `0` is a denial and `-1` a suspension (`cams_suspend()` in
  iw-ams `library/cams.inc`). A `userID` with no `permit = 1` row has no access. `ip`/`prefix` of
  `0.0.0.0`/`0` means "from anywhere"; anything else narrows the grant.
- **`userID` is an email but not always an InfoWest one** — some are personal addresses, so
  matching grants to staff by `@infowest.com` misses people.
- **`ADMINCAMS` rows are customers, not staff.** CAMS is customer self-service (iw-ams
  `library/cams.inc`): `cams_enable()` gives a customer login an `ADMINCAMS` row in realm
  `cams.infowest.com` here plus a `capability_cams` row per account it may administer. Leave
  `ADMINCAMS` out of a staff access review — it would pull customer logins into it.
- **For staff, `capability` is the whole story.** Role bundles (`capabilities_role` /
  `capabilities_role_caps`) are only "Role Shortcuts" that pre-tick boxes on AMS's capability
  form (`display_modify_user_capability.php`); saving writes ordinary `capability` rows, so a role
  grants nothing on its own. `capability_cams` is the customer side of CAMS, and `capability_dns`
  isn't referenced by current iw-ams code (checked on `main`, 2026-10-09).
- **Retired capabilities** (per the AMS owners, 2026-10-03): `AMS_VIEW_PASSWORD` (no longer used),
  every `CN_*` (cnMaestro moved to SSO, so these grant nothing), and the ones whose
  `capabilities.description` already says "no longer in use" (`ADMINWIRELESS`,
  `AMS_VOIP_ATA_RESET`, `CALENDAR`). Anyone still holding one is a cleanup candidate, not live
  access.
- **Privileged** — admin rights, creating users, or logging in to network gear: `AMS_ADMIN`,
  `ADMININTRANET` (elevated, short of `AMS_ADMIN`), `AMS_TOWER_ADMIN` (SiteAdmin read/write),
  `HERMES_ADMIN`, `SONAR_USER_ADMIN`, `SONAR_USER_MANAGER`, `SMX_Administrator`, `DNSADMIN`,
  `CISCO_RADIUS`, `NETONIX`. The `VPN*` profiles, the NetOps/Operator/Monitor tiers and the
  narrower `AMS_*` operational capabilities are ordinary access.

## Core lookups

| table | rows | role |
|-------|--:|------|
| `offices` | 9 | **full detail below** (the 6 was an InnoDB estimate; live export shows 9 rows) |
| `vendors` | 7 | hardware-vendor lookup: `id`, `name` varchar(32), `active` tinyint |
| `antennas` | 45 | **full detail below** |
| `locations` | 19 | legacy location lookup (`locationID`, `locationName`, `realm`) — `service_static_ips.locationID` points here |
| `facility_locations` | 1 | colo/facility addresses (referenced by `ciscos`) |
| `geoentities` / `geoentity_types` | 65 / 4 | geographic-entity hierarchy (self-FK `parent_id`; `abbr`) |
| `protocols` | 14 | protocol lookup (`protocolID`, `protocolName`, `serviceType`) — used by static-IP/DSL tables |
| `mac_oui` / `oui` | 41.3k / 32.7k | two generations of MAC-OUI → manufacturer lookup (`oui` adds `bits` for long prefixes) |
| `service_status` | 6 | `statusID` → `serviceName` — **this is the DB-driven status-name table** referenced under Conventions above |

### `offices` — answers the office-ID question

| column | type | notes |
|--------|------|-------|
| `id` | int(10) unsigned **PK auto_inc** | the `office_id` everything FKs to |
| `name` | varchar(128) | |
| `abbreviation` | varchar(5) | the STG/CDC/OVR/RCH codes ([glossary.md](glossary.md)) |
| `service_calls_email` | varchar(64) | per-office service-call inbox |
| `service_calls_queue_id` | int(10) unsigned | ticket-queue link |
| `sonar_location_id`, `sonar_poller_id` | int unsigned | Sonar linkage |

Live data (June 2026 export, `raw/offices.csv` — IDs 6/8 deleted): 1 STG St. George ·
2 CDC Cedar City · 3 SGRPR St. George Equip. Out for Repair/Replacement · 4 OVR Overton ·
5 TEST TESTING · 7 SLC Salt Lake City UTOPIA · 9 RCH Richfield · 10 CDCFO Cedar City Field
Operations · 11 SGFO St. George Field Operations. (Resolves the office-ID question in
[glossary.md](glossary.md).)

### `antennas`

| column | type | notes |
|--------|------|-------|
| `id` | int(10) unsigned **PK auto_inc** | |
| `name`, `description` | varchar | |
| `band` | enum('900mhz','2.4ghz','3.65ghz','5ghz','6ghz','60ghz') | |
| `gain`, `beam_width` | tinyint / int | dB / degrees |
| `polarization` | enum('h','v','hv','slant-a','slant-b','slant-ab') | |
| `electrical_tilt` | float(2,1) default 0.0 | |
| `towercoverage_id` | int(9) unsigned | TowerCoverage linkage |

## The service-levels / `_offered` / `_vsa` pattern

Every service family has a `service_<type>_service_levels` table (the rate-plan tiers behind
`service_id`/`serviceLevel`). Representative — **`service_canopy_service_levels`** (24 rows):

| column | type | notes |
|--------|------|-------|
| `id` | int(16) unsigned **PK auto_inc** | |
| `description` | varchar(64) | tier name |
| `down_label`/`up_label` | varchar(32) | display labels |
| `peak_bits_down/up`, `committed_bits_down/up` | int(12) | legacy MIR/CIR in bits |
| `down/up_cir_mbits`, `down/up_mir_mbits` | mediumint | newer MIR/CIR in Mbit |
| `burst` | tinyint(1) | burst allowed |
| `bandwidth` | double(7,2) | |
| `penalty_up`/`penalty_down` | varchar(32) | penalty (throttled) rates |
| `fcc_upload_code`/`fcc_download_code` | int(2) | FCC 477/BDC speed codes |
| `plat_rg_id` | varchar(64) | Preseem/platform rate-group id |
| `sonar_service_id` | int(11) | Sonar service link |
| `sort_order` | int(10) default 50000 | UI ordering |

Companions, repeated per family (canopy/ubnt/mimosa/mtik shown in this dump):

- **`*_service_levels_offered`** — composite PK (`service_id`, `location_id`): which tiers are
  *offered at which tower location* (canopy 1.4k, ubnt 2.9k rows). This is what filters the
  Service-Level dropdown in [service-provisioning.md](service-provisioning.md).
- **`*_service_levels_vsa`** — per-tier **RADIUS Vendor-Specific Attributes** (`service_id`,
  `attr_name`, `attr_value`, `epmp` flag): the QoS tier is pushed as RADIUS VSAs, per level.
  Canopy also has device/global variants: `service_canopy_sm_vsa` (per-SM overrides),
  `service_canopy_vsa` (global), plus `service_canopy_sm_sessions` (15 — SM↔AP session log) and
  `cambium_config_options` (241 — per-model Cambium config-push parameters, `epmp`/firmware gates).

Generic/legacy variant of the same idea: `service_data_rates` (53) + `service_data_rategroups` /
`service_data_rates_rategroups` (0 — rate-group mapping, unused), and `service_data_auth` (5.4k —
`userID` + **`clear_password`**: another cleartext-password store, flag alongside
`users.clearpasswd` in [security-notes.md](security-notes.md)).

## Service families — inventory

Families already documented in full above: canopy, ubnt, cnwave, cnwave28, fiber, other_dedicated,
other_pppoe, tachyon. Their remaining satellite tables, then the previously undocumented families:

| family / table | rows | role |
|-------|--:|------|
| `service_canopy_sm_models` / `_sm_nets` | 8 / 130 | SM model lookup (`eol` flag) / SM mgmt-IP nets (+Sonar IPAM ids) |
| `service_ubnt_service_levels` (+`_offered`) | 27 / 2.9k | ubnt tiers (adds `ac_only_rate`, `high_bw`) / per-location offering |
| `service_ubnt_su_models` / `_su_nets` / `_su_configs` / `_ap_antennas` | 51 / 326 / 0 / 13 | SU models (`config_name`, `eol`) / SU mgmt nets / SU config snapshots / AP antenna lookup |
| `service_cnwave_service_levels` / `_cn_models` / `_e2e` | 18 / 3 / 26 | tiers / CN models / Terragraph E2E controllers (`cnmaestro_id`) |
| `service_cnwave28_service_levels` / `_sm_models` / `_sm_nets` / `_nets` | 7 / 0 / 12 / 0 | tiers / SM models / SM mgmt nets / routed customer nets (shape = `_dedicated_nets`) |
| `service_fiber_service_levels` | 80 | tiers; adds `underline_uuid`/`strata_uuid`, `xgs_pon`, `provider_id`→`…_providers` |
| `service_fiber_providers` | 5 | the fiber `Provider` selector: `id`, `name`, `description`, `status` |
| `service_fiber_nets` | 96 | routed customer nets on fiber (`user_id`→`service_fiber.id`, `network`/`prefix`, `returnValues`) |
| `service_fiber_smx_ont_models` / `_smx_profiles` | 28 / 22 | ONT models (`xgs_pon`, `rg_capable`, port counts, `smx_profile`) / per-location SMx provisioning profiles |
| `service_fiber_underline` | 1.4k | Underline wholesale link (`fiber_id`→`service_fiber.id`, `uuid`, `data_vlan`, `circuit_id`) |
| `service_fiber_strata` / `_utopia` | 0 / 0 | Strata / UTOPIA wholesale links (`address_id`, `order_id`) — empty |
| `service_other_dedicated_nets` | 121 | **full detail below** |
| `service_other_dedicated_service_levels` / `service_other_pppoe_service_levels` | 60 / 45 | tiers for the two `other` BNG services |
| `service_other` | 1.6k | the bare `other` service rows (`userID`, `statusID`, `lastStatusChange` only) |
| `service_other_utopia` (+`_service_levels`) | 849 / 9 | UTOPIA-delivered service (own shape: `utopia_address_id`, `order_id`) / tiers |
| `service_other_cpanel` (+`_domains`, `_servers`) | 143 / 150 / 4 | cPanel hosting; `_domains` stores **per-domain `username`/`password` row data**, `_servers` holds `access_key` (WHM) |
| `service_other_ratelimit` (+`_source`, `_networks`, `_rates`) | 27 / 27 / 43 / 28 | custom rate-limit service: per-user sources → networks + CIR/MIR rates |
| `service_other_backup` / `_t1` / `_hotspot` / `_8021x` / `_domain_redirect` | 7 / 2 / 41 / 14 / 1 | minimal `other_*` sub-services (mostly `userID`+`statusID`; backup adds `quota`/`serialNumber`) |
| `service_mail` | 5.2k | mail service flags (`infowest_announce`/`infowest_info`) |
| `service_mail_sieve` (+`_changes`, `_scripts`, `_vacation`) | 0 / 204 / 15 / 7 | Sieve filtering: compiled script + state / change log / per-user sieverc / vacation autoresponder |
| `service_canit` / `service_canit_domains` | 3.4k / 438 | CanIt anti-spam service / filtered domains (`relay`) |
| `service_voip` family (18 tables) | 911 main | Calix-ONT ATA voice ([glossary.md](glossary.md)): `service_voip` (+`portal_username`/`portal_password` — placeholder defaults, real creds as row data) → `_atas` 2.8k (devices, DHCP-tracked) → `_ata_lines` 825 (SIP creds `voip_authid`/`voip_pass`, DID, `switch_id`, `package_id`) ; `_ata_configurations` 630 (signed config blobs, `passkey`/`nonce`), `_ata_models` 37, `_ata_locations` 354, `_ata_nets` 425, `_custom_parameters` 278 / `_default_parameters` 853 (per-ATA / per-model provisioning params), `_dids` 821 + `_did_locations` 11, `_ipifony_dids` 206 / `_voipinnovations_dids` 322 (per-carrier DID inventories), `_packages` 7, `_providers` 3, `_switches` 3, `_tax_codes` 293, `_siproutes_rates` 0 |
| `service_hostedvoip` family (5 tables) | all 0 | hosted-voice skeleton: main + `_handsets`/`_handset_models`/`_handset_locations`/`_handset_nets` — schema deployed, **no rows yet** |
| `service_managed_routers` (+`_router_devices`, `_router_models`) | all 0 | managed-CPE-router service skeleton (device inventory + model lookup) — no rows |
| `service_static_ips` (+`_history`, `_v6`) | 1.3k / 130 / 1 | **full detail below** |
| `service_devices` | 205 | generic per-user device entries (`device`, `ipAddress`, `returnString`/`returnString2` — RADIUS-ish) |
| `service_dialup` / `_hours` | 13 / 111 | dialup service (session/idle timeouts, `monthlyTime`, `inacl`/`outacl`) / monthly added-hours |
| `service_brdbnd_dial` / `_hours` | 5.6k / 4 | "broadband dialup" (accelerated dialup) — same shape + `accelerator` |
| `service_blogs` | 4 | legacy blog-hosting service stub |

### Previously undocumented families (not in the glossary service map)

These exist in the DB but are **absent from the service-type → library map in
[glossary.md](glossary.md)**; most have no `library/service_*.inc` and near-zero rows. `mimosa` and
`xstop` appear only **commented out** in the `phpinc/config.inc` service registries — consistent
with legacy/inactive families, though nothing in this dump proves they're formally retired:

| family | tables (rows) | role |
|--------|---------------|------|
| **mimosa** | `service_mimosa` (0), `_aps` (4), `_sus` (40), `_locations` (4), `_service_levels` (19, +`_offered` 47), `_ap_antennas`/`_ap_models`/`_su_configs` (0), `_su_models` (2), `_su_nets` (2) | Mimosa fixed wireless — full ubnt-style family (47-col AP table with `ssid`/`psk`/`auto_acl`, SUs with `lock_state`); `admin_*`/`ro_*`/`snmp_ro` ‹default cred› |
| **mtik** | `service_mtik` (0), `_aps` (0), `_sus` (637), `_su_radiocards` (654), `_locations` (0), `_service_levels` (12, +`_offered` 0), `_su_nets` (11) | MikroTik wireless — SUs carry `login`/`password`, `admin_*`/`ro_*`/`tech_*` ‹default cred›; radiocard inventory per SU |
| **dsl** | `service_dsl_ne` (3), `service_dsl_qw` (1), `service_dsl_qw_service_levels` (3); plus `dsl_mappings` (3.7k) / `dsl_mappings_bridged` (198) | NE / Qwest DSL (per `config.inc` comments) — ATM `vpi`/`vci` provisioning; the `dsl_mappings` pair maps ATM circuits |
| **satellite** | `service_satellite` (1) | satellite service stub (`userID`, `macADDRESS`, `statusID`) |
| **wireless** | `service_wireless` (0) | pre-canopy wireless service (still registered in `config.inc`); MMDS-era — cf. `extra_bandwidth.mmds_modem_id` |
| **xstop** | `service_xstop` (24), `_categories` (123), `_categories_groups` (21), `_classes` (27), `_custom` (11.9k), `_ruleset` (1) | XStop content filtering — per-user class/blockURL + category rules and per-user custom allow/deny (`service_canopy.xstop_enabled` points here) |

### `service_other_dedicated_nets` — routed networks for dedicated

| column | type | notes |
|--------|------|-------|
| `id` | int(11) unsigned **PK auto_inc** | |
| `user_id` | int(11) unsigned → `service_other_dedicated.id` | (service-row id, *not* `users.id`) |
| `statusID` | tinyint(1) | |
| `network` | varchar(64) **UNI** | the routed net |
| `prefix` | tinyint(3) unsigned | |
| `lastStatusChange` | int(12) unsigned | epoch |
| `returnValues` | blob | per-net RADIUS attrs (`Framed-Route`) |

Same shape repeats as `service_fiber_nets` and `service_cnwave28_nets` — "routed Networks" are a
per-family pattern ([ip-management.md](ip-management.md)).

`rwhois.networks` (with `networks_logs`) is the authority on who holds a block; check it before
trusting a row here. Rows with `statusID = -1` may not be cleaned up when IP-Admin reclaims the block:
in 2026-11 one still named a customer for a /31 that IP-Admin had moved to InfoWest core in 2022.

### `service_static_ips` family — the static-IP assignment registry

Cross-ref [ip-management.md](ip-management.md) (rwhois is the *allocation* registry; this is the
per-UserID *assignment* table the AMS pages edit):

- **`service_static_ips`** — composite PK (`ip` varchar(15), `prefix`); `userID`→`users` (NULL =
  unassigned), `locationID`→`locations`, `protocolID`→`protocols`, `serviceSMTP`/`serviceNOCACHE`
  flags, `timeDeleted` (epoch, 0 = live), `lastUserID` (previous holder), `pppoe_router` (MUL).
- **`service_static_ips_history`** — assignment intervals: `userID`, `ip`/`prefix`,
  `assigned_at`/`unassigned_at` epochs; FK `ip`→`service_static_ips.ip`.
- **`service_static_ips_v6`** — IPv6 twin: PK (`ipv6` varchar(255), `prefix` default **64**), same
  `userID`/`locationID`/`protocolID`/`timeDeleted`/`lastUserID` columns.

## DHCP family

The `$AUTHDB` side of DHCP tracking ([ip-management.md](ip-management.md) covers the
Incognito/lease pipeline). Core tables in detail:

- **`dhcp_customer_devices`** (136k) — staff-registered customer MACs (written only by the add-customer-MAC API; live CPE MAC/Option 82 come from `radius.RADONLINE`, see join-patterns.md): `mac`(UNI),
  `first_seen`/`last_seen`, `userID`→`users`, **`service` enum('ubnt','mimosa','pppoe','canopy',
  'utopia','dedicated','fiber','cnwave','cnwave28','tachyon')**, `prio`, `last_ag_site_id`/
  `last_site_seen_id`→`sites` (aggregation vs edge site), `roaming`, `history`.
- **`dhcp_client_leases`** (17.3k) — per-MAC lease cache, no writer in iw-ams (pre-Incognito relic); since Oct 2026 Account View no longer displays its rows either (only Incognito leases): `mac`(UNI), `ip`, `net_id`→
  `dhcp_client_nets`, `userID`, `service` enum, `site_id`→`sites`, `started`/`renewed`/`expires`,
  `preferred`, **`last_giaddr`/`last_vcid`/`last_opt82`** (the Option-82 matrix in
  [service-provisioning.md](service-provisioning.md)), `prior_ips`.
- **`dhcp_client_nets`** (33) — lease pools: `net`/`bits`/`gateway`/`start_ip`, `site_id`,
  **`net_type` enum('walled','suspended','dynamic','static','voip')** (walled-garden vs suspended
  vs live pools), `time_zone_offset`.
- **`dhcp_relays`** (804) — `giaddr`(UNI) → `site_id`/`aggregator_site_id` mapping (which relay
  belongs to which tower/aggregation site).

Rest of the family:

| table | rows | role |
|-------|--:|------|
| `dhcp_unknown_devices` (+`_device_nets`, `_device_locations`) | 32.6k / 0 / 239 | MACs with no UserID match (+ their nets/locations) — provisioning staging |
| `dhcp_ignored_devices` / `dhcp_installer_devices` | 0 / 0 | MACs to ignore / installer-laptop MACs |
| `dhcp_static_exempt_ranges` | 7 | IP ranges exempt from static-vs-DHCP conflict checks |
| `incognito_static_cache` | 753 | cache of Incognito DHCP static reservations (`incognito_id`, `mac_address`, `ip_address`) |

## IP & netblock registry (`$AUTHDB` side)

The rwhois DB is the authoritative IP tree ([ip-management.md](ip-management.md)); these are the
AMS-local pieces:

| table | rows | role |
|-------|--:|------|
| `ip_pools` / `ip_pool_properties` / `ip_pool_property_map` | 3 / 6 / 9 | pool definitions + key/value properties (FK-enforced map) |
| `ip_nets` / `ip_ranges` / `ip_locations` | 2 / 3 / 2 | nets (`authoritative` flag) / start–end ranges → pool+net / router-IP locations → `sites` |
| `netblocks` | 42 | ARIN allocations (`arin_netname`/`_nethandle`/`_nettype`/`_orgid`, `is_subnet`) |
| `base_services` / `base_services_netblocks` | 2 / 82 | base-service definitions ↔ netblock assignments (FK both ways) |
| `blackhole_routes` | 9 | active blackhole/null routes (`net`/`maskbits`, `state`, `expires`) |
| `sites_ip_nets` | 564 | per-site IP nets (`net_type`, Sonar IPAM ids) |

## PPPoE, routers & network gear

| table | rows | role |
|-------|--:|------|
| `pppoe_logins` | 130 | login counts per user/site/AP (`logins`, `timestamp`) |
| `pppoe_routers` | 4 | BNG/PPPoE router lookup (`description`, `display`, `sort_order`) — `service_static_ips.pppoe_router` points here |
| `pppoe_usage` / `pppoe_usage_report` | 24.6k / 60.3k | quota/usage tracking, current + monthly report |
| `mikrotik_routers` | 145 | managed MikroTik inventory per account (`account_id`→`accounts.accountID`, `admin_user`/`admin_pass` row data, board/firmware/license, `last_archived`) |
| `mikrotik_router_notification_addresses` / `_groups` / `_addresses_groups` / `_groups_groups` | 7 / 5 / 12 / 4 | notification address book + groups (incl. group-in-group nesting) |
| `mikrotik_router_notifications_addresses` / `notifications_groups` | 1 / 155 | router ↔ address / router ↔ group subscriptions (note the near-duplicate `notification_`/`notifications_` naming) |
| `ciscos` | 8 | core Cisco routers (`alias`, **`user`/`pass`/`enable` row-data creds**, `facility_location_id`, `auto_archive_config`) |
| `customer_routers` / `customer_router_models` | 669 / 1 | InfoWest-supplied CPE routers only, keyed by `userID` (no `account_id`): `service`, `description`, `model_id`, `wan_mac`, `login`, `serial`, `firmware`/`software`, `channel`, `last_seen`(epoch)/`last_seen_ip`, **`password`/`wpa_key`/`ssid` row data**. Customer-owned routers have no row — see join-patterns.md "Customer router MAC" / model lookup |
| `policy_maps` | 27 | QoS policy definitions (up/down CIR-MIR-burst ×3 variants + `voip_up/down`, `trango`) |
| `router_filter_smtp` | 127 | SMTP-block ACL rules per net/account (`allowDeny`, `ruleState`, date windows) |
| `vpn_profile_dns` / `vpn_profile_routes` | 6 / 35 | VPN profile DNS servers / pushed routes |

## Sonar & Backfire caches

Local caches synced from Sonar billing ([sonar-graphql.md](sonar-graphql.md)) plus a `backfire_*`
set (billing-fix/migration era; *unverified* what "Backfire" names):

| table | rows | role |
|-------|--:|------|
| `sonar_account_info` | 26.4k | account status/billing-date cache |
| `sonar_services` | 89.9k | account ↔ service-instance cache |
| `sonar_custom_fields` | 95.7k | custom-field values per account |
| `sonar_cancellations` / `sonar_referrals` | 27.9k / 48.7k | cancellation / referral records |
| `sonar_daily_activations` / `sonar_daily_leads` | 3.4k each | daily KPI counters |
| `sonar_dids` | 1.9k | account ↔ DID cache |
| `sonar_maps_leads` | 6.0k | map leads (`qualified`) |
| `sonar_counties` / `sonar_states` | 3.1k / 5.1k | geo lookups |
| `backfire_accounts` / `_account_balances` / `_account_prepayments` / `_services` | 2.4k / 133 / 102 / 77 | Sonar-ID-keyed balance/prepayment/service mapping (`cc_auto`/`ach_auto`, `duplicate_id`, `ignore_service`) |

## FCC reporting, address fabric & Vetro

| table | rows | role |
|-------|--:|------|
| `address` | 1.35M | normalized address registry (street/unit/city/county, `fips_code`, lat/lon, `geometry_data`) |
| `address_fabric` | 1.36M | `address_id`→ (`source`, `source_id`) mapping — scale + naming strongly suggest the **FCC BDC location fabric** import, but the source isn't provable from columns alone (*unverified*) |
| `fcc_477_subscriptions` | 1.2k | Form 477 per-census-block subscription counts |
| `fcc_report` | 12.3k | per-user FCC report rows (lat/lon, speeds, tech, FIPS) |
| `fcc_technology_codes` | 3 | `technology_code` **PK**, `name`, `description` — FK target of `service_other_dedicated` |
| `vetro_projects` / `vetro_plans` / `vetro_service_locations` | 0 / 0 / 0 | Vetro FiberMap sync skeleton (project → plan → service location, FK-chained) — no rows |

## Temp / scratch tables

One-off import, audit, and billing-fix scratch (kept in prod; sizes show some are *not* small):

| table | rows | role |
|-------|--:|------|
| `temp_concurrent_calls` | 350k | concurrent-call time series |
| `temp_voipinnovations_cdrs` / `temp_thinq_cdrs` | 211k / 121k | imported carrier CDRs (VoIP Innovations / thinQ) |
| `temp_sonar_address_audit` | 21.8k | Sonar↔AMS address mismatch audit |
| `temp_awi_canopy_ams_import` / `temp_awi_customer_report` | 1.3k / 6.1k | AWI acquisition import + customer report |
| `temp_go_fiber_ams_import` | 425 | GoFiber acquisition import |
| `temp_cnm_canopy_sms` / `temp_offline_canopy_sms` | 2.8k / 425 | cnMaestro SM reconciliation lists |
| `temp_potential_fiber_customers` / `temp_sonar_fiber_customers` | 986 / 663 | fiber-upsell candidate lists |
| `temp_voip_billing_fix` / `temp_voip_billing_fix_services` | 585 / 250 | VoIP billing remediation worksheets |

## Sibling databases

AMS connects to several databases beyond `$AUTHDB`. Connection map verified from `phpinc/global.inc` and
the `*db*.inc` libs (config keys are arrays in `phpinc/config.inc` — credentials there, not reproduced):

| connection | built in | config key | holds | status |
|-----------|----------|-----------|-------|--------|
| `$AUTHDB` | `global.inc:44` | `iwlib['authdb']` → `authenticate` | identity + services | **this doc** |
| `rwhois` | `rwhoisdb.inc` (PEAR DB) | `rwhoislib['db']` | IP registry / network tree | **[ip-management.md](ip-management.md)** |
| `$RADIUSDB` | `radiusdb.inc:15` | `iwradius['database']` → `radius` | RADIUS sessions / transfer accounting / BNG registry | **[database-schema-radius.md](database-schema-radius.md)** |
| `$AASDB` | `aasdb.inc:39` | `iwaas['database']` → `accounting` | AAS audit / GID dual-log (see [account-history.md](account-history.md)) | **[database-schema-accounting.md](database-schema-accounting.md)** |
| `$MAILDB` | `maildb5.inc:15` | `iwmaillib['database']` → `iwmailsystem` | mailboxes / aliases / mail-server policy maps | **[database-schema-iwmailsystem.md](database-schema-iwmailsystem.md)** |
| `$IWDATADB` | `global.inc:68` | `iwlib['iwdatadb']` → `iwdata` | metrics, Sonar mirrors, report rollups | **[database-schema-iwdata-iwmaps.md](database-schema-iwdata-iwmaps.md)** |
| `$IWMAPSDB` | `global.inc:79` | `iwlib['maps']` → `iwmaps` | coverage / prequal maps | **[database-schema-iwdata-iwmaps.md](database-schema-iwdata-iwmaps.md)** |
| `$WIRELESSDB` | `global.inc:56` | `iwlib['wireless']` → `wireless` | legacy wireless — **confirmed no longer used** (per the AMS owners, Jun 2026); skip | dead |
| `$INCOGNITODB` | `global.inc:91` | `$incognito['database']` → `incognito_dhcp` | Incognito DHCP's record-export-to-MySQL target — **dead** (per the AMS owners, Jun 2026): an attempted export project that **stalled because the MySQL version was too old**; may resurface later, maybe not in AMS. The handle is queried nowhere (`dhcp.inc:374` declares it then uses `$AUTHDB` + SOAP); all live Incognito access is SOAP (`incognito_dhcp.inc`, see [ip-management.md](ip-management.md)). The `$INCOGNITODB` construction is an orphan. | dead |
| intranet | `intranetdb.inc` (`mysql_pconnect` → `iwlib['intranet']['link']`, **no `$…DB` global**) | `iwlib['intranet']` → `intranet` | mostly-dead grab-bag; AMS uses `emails`/`welcomeletters` (live) + `teamlist`/`pic_*` (dormant) | **[database-schema-intranet.md](database-schema-intranet.md)** |
| plat | `platdb.inc` | `iwlib['plat']` → `plat` | **Platypus legacy billing — long dead** (per the AMS owners, Jun 2026); `plat_*` callers are orphans | dead |
| techtools | `accountdb.inc` (`mysql_pconnect`) | `$iwacc['database']` → `techtools` | **AccountDesk — dead** (per the AMS owners, Jun 2026; `accountdesk_add()` stubbed to no-op) | dead |
| CanIt | `canitdb.inc:5` (`pg_connect`) | hardcoded (`dbname=spam`, Postgres) | third-party Roaring Penguin spam filter | low (vendor schema) |

All five sibling MySQL DBs (`radius`, `accounting`, `iwmailsystem`, `iwdata`, `iwmaps`) live on the
**same `$AMS_DB_SERVER` host** as `authenticate` (config.inc sets every `['hostname']` to that
variable) and were modeled June 2026 from a live `information_schema` export
(`raw/TABLES(1).csv` / `COLUMNS(1).csv` / `KEY_COLUMN_USAGE(1).csv` / `STATISTICS.csv` — one combined
export, `TABLE_SCHEMA` column distinguishes). Only `iwmaps` declares FK constraints; everything else
is InnoDB with convention-only joins. Export gotcha + reusable queries: `DOCUMENTATION-TODO.md`.

## Caveats

- The `authenticate` schema is now covered **in full** (284 tables); the **rwhois** DB is in
  [ip-management.md](ip-management.md). **The remaining gap is the other AMS databases** — see
  *Sibling databases* above.
- **Default device credentials** in `COLUMN_DEFAULT` are redacted (`‹default cred…›`); the live schema
  carries the real shared values — see [security-notes.md](security-notes.md). The full export adds
  cred-bearing defaults on the **tachyon, mimosa, and mtik** equipment tables (`admin_pass`,
  `ro_user`/`ro_pass`, `tech_user`/`tech_pass`, `snmp_ro`); several tables also hold **credentials
  as row data** (`service_data_auth.clear_password`, `ciscos`, `customer_routers`,
  `service_other_cpanel_domains`, `api_token_cache`, `service_voip_ata_lines`).
- The `id`/`user_id`/`account_id` surrogate-int columns coexist with the legacy string keys
  (`userID`/`accountID`/`contactID`) — code uses both; don't assume one is dead.
- Epoch-int timestamps, not DATETIME; `0`/`null` = unset.
- This is `$AUTHDB` schema only — for *how* the code reaches it (DBUtil `%q`), see
  [library-reference.md](library-reference.md).
