# Database schema — `iwmailsystem` (`$MAILDB`)

> Bundled copy of iw-ams `docs/database-schema-iwmailsystem.md`. The other docs it cites (`mail-aliases.md`, `canit-database.md`, `security-notes.md`) live in iw-ams `docs/` and aren't bundled.

The mail-platform database. Two audiences share it: **AMS** (mailbox/alias/domain management via
`library/service_mail.inc` — see `mail-aliases.md`) and the **mail servers themselves**
(Postfix/Dovecot-style map lookups against the access/whitelist tables, which AMS never touches).

- **Connection:** global `$MAILDB` (`library/maildb5.inc:15`, DBUtil), config `$iwmaillib['database']`
  → db `iwmailsystem` on `$AMS_DB_SERVER`. Column names are config-driven via `$iwmaillib` table
  maps (config.inc ~939–967). Nearly all AMS access goes through **`service_mail.inc`**.
- **Schema verified live** June 2026 (`raw/TABLES(1).csv` etc.). All InnoDB, **no FK constraints**.
- Epoch-int timestamps. `userID` = full mail address / `authenticate` userID; `accountID` links
  to `authenticate`.

## Core tables (AMS-managed)

### `virtmailbox` — mailboxes (~5.1k rows)
PK `userID`. THE mail table — one row per mailbox.

| column | notes |
|--------|-------|
| `userID`, `host` | address + mail domain |
| `file`, `storeIP`, `storePort`, `state` | maildir path + which storage server holds it |
| `uid`, `gid` | unix ownership for delivery |
| `quota`, `quotaModification` | quota (MB) + last-change epoch |
| `smtp_active`, `smtp_in`, `smtp_out`, `suspended` | SMTP send/receive flags (suspension = abuse cutoff) |
| `client_active`, `disablePOP` | IMAP/POP client access flags |
| `timestamp`, `lastChecked`, `originalIP` | bookkeeping |

Read/written throughout `service_mail.inc`: `mail_get_info()`, `get_mail_quota()` /
`mail_modify_quota()`, `get_mail_smtp_status()` / `mail_smtp_modify()`, `get_mail_client_status()` /
`mail_client_modify()`, `mail_modify_pop_disabled()`, maildir helpers (`service_mail.inc:1472–1515`).
Surfaced in the newmail Mail tab (`display_mail.lib.php`, `display_save_settings.lib.php`) and
`web/newmail/sites/user_list*.php`.

### `virtaliases` — aliases / forwarding (~2.3k rows)
PK `(alias, address)` — one row per alias→target pair (multi-target aliases = multiple rows).
`accountID` (indexed) ties the alias to a billing account; `expiration` epoch (0 = permanent);
`host` = domain. This is the table behind Alias Admin (`mail-aliases.md`): `mail_find_alias()`,
`mail_create_alias()`, `mail_delete_alias()`, `mail_modify_existing_alias()`,
`mail_find_addresses_for_domain()` (`service_mail.inc:1130–1470`), CAMS self-service
(`cams.inc:388`), `web/api/mail_alias_delete.php`.

### `mailhosts` — hosted mail domains (281 rows)
PK `host`; `track` (transport), `accountID`, `unfiltered`/`filtered` (CanIt spam-filter routing),
`active`, `uniqueMX`. Managed by `mail_add_domain()` / `mail_delete_domain()`; read by
`service_canit.inc:299` (which domains go through CanIt — see `canit-database.md`) and
`web/mailadmin/config_check.php` (DNS/MX validation).

### `storageservers` — mailbox storage cluster (6 rows)
PK `storeIP`; `isActive`, `maildir` flag, `mirrorIP`/`mirrorActive`. `mail_pick_server()`
(`service_mail.inc:287`) picks a random active server for each new mailbox.

### `popservers` — proxy map (116 rows)
PK `(storeIP, host, port)`. POP/IMAP proxy → backend routing. No AMS reader found — consumed by
the mail proxy itself.

## Operational / abuse tables

| table | rows | role | AMS usage |
|-------|------|------|-----------|
| `saslabusers` | 936 | IPs blocked for SASL auth abuse (`ip` PK, `reply`, description) | read+delete: `check_for_blocked_ip()` / `unblock_ip()` (`service_mail.inc:170`), `web/mailadmin/ip_bans.php` |
| `popbeforesmtp` | 0 | live POP-before-SMTP relay grants `(userID, ip)` | `mail_get_popbeforesmtp_time()` (`service_mail.inc:424`) — table currently empty; mechanism is dialup-era |
| `popbeforesmtp_connections` | 787 | log of POP-before-SMTP connections | none — external writer |
| `clearpass` | 9.4k | **cleartext mail passwords** keyed by userID | synced against `authenticate.users.clearpasswd` by `scripts/pete/password_update.php`; consumed by mail auth |
| `quota` | 2 | `(userID, path, current)` — looks like a quota-usage scratch table; AMS quota lives in `virtmailbox.quota` | none |
| `dkim` | 122 | per-domain DKIM selector + key pair (private_key/public_key text) | read by `web/mailadmin/config_check.php:174`; signing done by the mail stack |

## Mail-server-only tables (no AMS references — Postfix/policy maps)

`clientaccess` (IPv4 range → access reply), `clientaccess6` (IPv6, varbinary(16) range PK),
`senderaccess` / `recipientaccess` (address → access_info, with `is_active` + `log`),
`rbl_whitelist` (ip/prefix → skip RBL), `dnsbl_whitelist` (ip → relay). These are SMTP-time
policy lookups maintained outside AMS (mailadmin may touch some via direct SQL, but no repo code
references them). Don't assume dead — the mail servers query them live.

## Caveats

- **Cleartext credentials**: `clearpass.clearpasswd` (and the DKIM private keys) are plaintext —
  same posture as `authenticate.users.clearpasswd`; handle accordingly (`security-notes.md`).
- Alias/mailbox mutations frequently pair with `authenticate`-side state (service rows, AAS log) —
  the writes are not transactional across DBs.
- Row counts are InnoDB estimates, June 2026.
