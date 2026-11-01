# Database schema — `rwhois` ("IP-Admin")

The authoritative IPv4 registry for InfoWest-owned address space. "IP-Admin" (or "ip_admin") is the
legacy web tool on top of it, and staff use the two names interchangeably. NetBox's IPAM is a
**downstream mirror** of the network tree only (see "What reaches NetBox" below), so per-address
questions such as "what is 192.0.2.10?" are answered here, not in NetBox.

- Same MySQL host as `authenticate`. Zero FKs, relationships are by convention:
  `accountID` → `authenticate.accounts.accountID`, `userID` → `authenticate.users.userID`
  (or a role mailbox, see below).
- Grants: the read-only CLI user and n8n's *Authenticate Connection* both reach `rwhois.*`
  (access-methods.md). n8n also holds a separate mySql credential, *RWhois DB*, whose default
  database is `rwhois`.
- Epoch-int `date_created` / `date_modified` throughout. IPv4 only, with no `:` or range-form
  (`a-b`) values in `networks.net` as of 2026-10. The sync's SQL still handles `a-b` ranges
  defensively.
- Row counts (live 2026-10): `ips` ~64.8k, `networks` ~13.4k, `ips_logs` ~676k,
  `networks_logs` ~55k. `information_schema.TABLE_ROWS` underestimates `ips` by about 10%, so use
  `COUNT(*)` when the number matters.

## `dataTypes` — the shared type lookup (15 rows)

`networks.netType` and `ips.ipType` both point at `dataTypes.id`. `ips.userType` uses the two
`user`-kind rows.

| id | dataType | dataText |
|--:|---|---|
| 11 | net | netcore |
| 13 | net | server |
| 12 | net | webhost |
| 26 | net | leasedline |
| 32 | net | ptpwireless |
| 34 | net | wireless |
| 28 | net | colocation |
| 31 | net | workstation |
| 7 / 9 / 8 / 10 | net | dsl / satellite / mmds / dialup (legacy) |
| 5 | net | unknown |
| 22 / 23 | user | static / dynamic (the `ips.userType` values) |

`0` means untyped. It is the most common value on both tables (`networks` ~10.3k, `ips` ~61k).

## `networks` — the block tree

PK `net` (CIDR string, e.g. `192.0.2.0/24`). Columns: `netroot` (the top-level block it descends
from), `parent` (immediate parent's `net`, `''` for a top-level allocation), `accountID`, `netType`,
`full` / `reserved` / `mightExpand` / `privateNet` / `amsLock` flags, `hardwareID`,
`shortDescription` (40) / `longDescription` (255), `locationID` → `locations`.

- **Top-level** rows (`parent = ''`, 26 of them) are InfoWest's allocations. NetBox treats them as
  aggregates.
- **Leaf** rows, which have no child whose `parent` points at them, are the assigned blocks.
  Intermediate rows are containers.
- `accountID = 0` (~10.2k rows) means unassigned or carved-but-free. `accountID = 1` (~2.9k) is
  InfoWest's own space: core, servers and infrastructure. Any other value is a customer
  (`= authenticate.accounts.accountID` = Sonar account ID).
- Containment lookup for an address (no CTEs on 5.6). The prefix filter is only a cheap
  pre-filter, so widen it if the address could sit under a shorter top-level block:

```sql
SELECT net, parent, accountID, shortDescription, longDescription
FROM rwhois.networks
WHERE net LIKE '192.0.%'
  AND INET_ATON('192.0.2.10') BETWEEN INET_ATON(SUBSTRING_INDEX(net,'/',1))
      AND INET_ATON(SUBSTRING_INDEX(net,'/',1)) + POW(2, 32 - SUBSTRING_INDEX(net,'/',-1)) - 1
ORDER BY CAST(SUBSTRING_INDEX(net,'/',-1) AS UNSIGNED);   -- outermost first, most specific last
```

## `ips` — per-address assignments

PK `ip`. Columns: `net` (the containing `networks.net`), `userID`, `accountID`, `userType`
(22/23), `ipType` (→ `dataTypes`), `reserved`, `defaultGateway`, `hardwareID`,
`shortDescription` / `longDescription`, `locationID`, `date_created` / `date_modified`.

- **Most rows are placeholders.** About 60.9k are pre-populated with `accountID = 0`, `ipType = 0`
  and no description: the address exists in a carved block but nobody claimed it. Filter on
  `accountID <> 0 OR shortDescription <> ''` when you want real assignments.
- **InfoWest infrastructure and server IPs** follow a consistent shape. `accountID = 1`, plus:
  - `ipType = 13` (server), with `userID = 'serveradmin@infowest.com'` (~500 rows). The
    `shortDescription` is the hostname, often with a hint such as `<host>.infowest.com - VM` or
    `- jail on <host>`.
  - `ipType = 11` (netcore), mostly `userID = 'ipadmin@infowest.com'` (~2.4k rows): router
    interfaces, management VLANs, APs, PDUs and other tower gear. These are named by the device
    naming convention, not by a hostname.
  - `ptpwireless` / `leasedline` / `wireless` cover the remainder.
- **Customer static IPs** carry the customer's `accountID` and `userID` and `userType = 22`.
  `authenticate.service_static_ips` is the AMS-side assignment registry for these and can
  disagree. rwhois wins on *who holds the address*, AMS wins on *which service it is provisioned
  on*.
- `hardwareID` is almost always `0`: fewer than 25 rows link to the `hardware_*` tables, and
  `hardware_servers` is empty. Don't expect a device inventory here. The description is the
  device identity.
- 36 `ips` rows point at a `net` that no longer exists in `networks`. Use `LEFT JOIN` when joining
  up the tree.
- An IP's description says what was *registered*, not what is running now. Confirm a live host
  with DNS or the hypervisor before acting on it.

## History and notes

- `ips_logs` (`ip`, `adminID` = staff login, `date_changed` epoch, `modification` text) records
  every change as a human sentence ("Initial Creation", "Assigned IP to new accountID: …",
  "Changed IP ipType to: server", "Changed ShortName for IP to: …"). It is the only assignment
  history, so use it for "since when / who changed it". `modification` comes back as bytes
  (`b'…'`) through PyMySQL. Read it as text.
- `networks_logs` is the same thing for blocks. `ips_notes` (213) and `networks_notes` (133) hold
  free-text staff notes. `ips_services` / `networks_services` / `networks_transitions` are empty.
- `locations` (34) is IP-Admin's own site list (`locationID`, `shortDescription`, address, GPS). It
  is unrelated to `authenticate.sites` and to NetBox sites.

## "What is this IP?" — the lookup order

1. `rwhois.ips WHERE ip = ?`, joined to `ips_logs` for history. This covers servers, VMs, core and
   registered statics.
2. Containing block: the `networks` containment query above (owner `accountID`, block purpose).
3. If it's in customer or access space, check the device tables (`service_*_aps/_sms/_sus/_dns/_cns`,
   `service_fiber_smx_olt`, `service_voip_atas`, all with an `ip` column) and the live session
   (`radius.RADONLINE.FRAMEDIPADDRESS`). Customer DHCP addresses appear only in RADONLINE.

An address can be absent from every `authenticate` / `radius` IP column and still be fully
documented in `rwhois.ips`. Infrastructure VMs are the common case, so don't stop at step 3.

## What reaches NetBox (n8n "Netbox-IPadmin-Sync", `NKNzbU2Wmt39971G`)

The nightly sync (04:00 America/Denver) copies **only the block tree**. NetBox has no IP-address
objects for ip-admin space: 19 IP addresses exist in the whole instance as of 2026-10, all entered
by hand. So NetBox can say which prefix an address sits in but never which device holds it. The
two source queries:

- **Assigned Prefixes** (credential *Authenticate Connection*): `rwhois.networks` leaf rows
  (`LEFT JOIN networks n2 ON n1.net = n2.parent … WHERE n2.net IS NULL`) plus top-level rows, with
  `accountID <> 0`, joined to `dataTypes` for the type text and to
  `authenticate.accounts` → `contacts` **on `a.techID = c.contactID`** (the *tech* contact, not
  billing) for the tenant's name, address and phone. Because both joins are inner, a block whose
  account or tech contact is missing from `authenticate` silently never reaches NetBox.
- **Aggregate Prefixes** (credential *RWhois DB*): `networks WHERE parent = '' AND net <> ''`.

Prefix role on the NetBox side is derived from `accountID` + `dataTypes.dataText`. Any non-InfoWest
account → Customer-Assignments. For `accountID = 1`: server/webhost → Infrastructure-Services,
ptpwireless → Site-Allocation, netcore → ISP-Backbone (Site-Allocation if RFC-1918), and
leasedline/wireless → Customer-Assignments (Site-Allocation if RFC-1918). An untyped
(`netType = 0`) InfoWest block gets no role. That is why a `/24` holding servers can appear in
NetBox as ISP-Backbone: the role reflects the block's `netType`, not its contents. NetBox-side
ownership rules (tags, adoption, tenant overwrite) are in the `netbox-api` skill's
`instance-facts.md`.
