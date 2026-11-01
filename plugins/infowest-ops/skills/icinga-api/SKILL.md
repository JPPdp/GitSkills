---
name: icinga-api
description: >-
  Work with InfoWest's Icinga 2 monitoring (icinga.infowest.com) through a bundled stdlib Python
  CLI: what is DOWN or CRITICAL right now, host/service state with check output and perfdata,
  plus actions — ack/unack, schedule or remove downtime, force a recheck, add a comment (dry-run
  by default). Use whenever the user mentions Icinga or Icinga Web, asks what is down / alerting
  / critical right now, wants to ack an alert, put a device or site in maintenance, or recheck a
  service — even without "API". NOT for SNMP metrics, port rates, interface utilization, or RF
  levels (librenms-api), trap or log history (iw-network-logs), Cambium device detail (cnmaestro-api), or NetBox inventory
  (netbox-api).
---

# Icinga 2 API

Query and act on InfoWest's Icinga 2 master through a bundled Python CLI. Queries are free.
**Actions change production monitoring** (acks silence pages, downtimes suppress notifications
for everyone). The CLI dry-runs every action, listing exactly which objects match (the
`remove-*` commands only echo the name you gave), and does nothing until `--yes`; `raw` with a non-GET `--method` or an `actions/*` path likewise only
prints the request it would send. Show the user the dry run and get their go-ahead before adding `--yes`,
and always pass their name as `--author`.

## Setup

Auto-loaded from `~/.config/infowest/.env` (exported vars win):

```bash
# default if unset
ICINGA_URL=https://icinga.master.tdc.infowest.com:5665
# an ApiUser from api-users.conf
ICINGA_USER=...
ICINGA_PASSWORD=...
# optional: verify the master's own CA
ICINGA_CA_BUNDLE=/path/to/icinga-ca.crt
# fallback: skip TLS verification
# ICINGA_INSECURE=1
```

The master serves a certificate from Icinga's internal CA, so the system trust store rejects
it. Preferred fix is copying `/var/lib/icinga2/certs/ca.crt` off the master and pointing
`ICINGA_CA_BUNDLE` at it; `ICINGA_INSECURE=1` (or `--insecure`) is the fallback. The existing
`llmapi` user is **query-only** (`objects/query/*`): `status`, `types`, and every action
fail until it is granted `status/query`, `types`, and the `actions/*` entries listed in
`.env.sample`, which also shows how to create a user. A permission-denied action looks like
a 404 "no objects found" from Icinga; the CLI says so when the dry run had matched.

Port 5665 only answers over the InfoWest VPN, even from the office LAN. Off-VPN the connection is
silently dropped, so every command hangs for the full `--timeout` (60 s) and then fails with
`cannot reach ...: timed out`, while DNS and ping to the master still work. That's a
network-path problem, not a dead master or bad credentials: ask the user to connect the VPN.
For a quick reachability check, run with `--timeout 10`. Two default-timeout calls in one
shell command will overrun a 120 s tool limit.

## Usage

```bash
python3 <skill-dir>/scripts/icinga.py <command> [options]
```

Default output is a table of curated columns; `--all-columns` shows every field, `--json` raw
JSON (the Icinga `results[]` objects for single-object commands), `--csv` a spreadsheet
export. Row counts go to stderr. Object names are exact and case-sensitive; service objects
are named `host!service`.

**`--json` on a LIST command emits the CLI's flattened rows, not Icinga's object shape.** For
`problems`, `hosts`, `services`, `downtimes` and `comments` you get the same curated fields the
table shows, at the top level — there is no `attrs` and no `vars`. `vars` is flattened into the
fields worth having (`site_id`, `contact_group`), and values are rendered for humans: `state` is
`"DOWN"`, not `1`; `since` is an age string; `acked` is a bool. So scripting against
`r["attrs"]["vars"]["site_id"]` silently yields `None` for every row and reads as "nothing is
tagged with a site" — the fields are there, one level up:

```bash
python3 scripts/icinga.py hosts --down --json | jq -r '.[] | "\(.host) site=\(.site_id)"'
# without jq (works the same on Windows):
python3 scripts/icinga.py hosts --down --json | python3 -c "import json,sys; [print(r['host'], 'site=' + str(r['site_id'])) for r in json.load(sys.stdin)]"
```

When you need attributes the curated row drops, or Icinga's real nesting, ask for them by name
through `raw` instead — that returns `results[]` verbatim:

```bash
python3 scripts/icinga.py raw objects/hosts \
  --data '{"filter":"host.state == 1 && host.state_type == 1","attrs":["name","display_name","vars"]}'
```

### What's down right now (the usual first question)

```bash
python3 scripts/icinga.py problems                       # hosts DOWN + services not OK: hard state, unacked, no downtime
python3 scripts/icinga.py problems --fresh 48h           # only problems that started in the last 2 days
python3 scripts/icinga.py problems --include-acked       # also show acknowledged ones (acked column)
python3 scripts/icinga.py problems --site-id 123         # one site (host.vars.site_id = AMS sites.id)
python3 scripts/icinga.py problems --match "*cedar*"     # glob over host/service name and display_name; services also match on their host's name
python3 scripts/icinga.py hosts --down
python3 scripts/icinga.py services --state critical --problems
```

`--match` (a glob, or a bare substring) checks `name` and `display_name`. On `problems` and
`services` (with or without `--problems`) a service matches on its own name or its host's, so
`--match "*cedar*"` returns the services on cedar hosts too; with `--host` set, only the
service name is matched. `hosts --match` checks host names only.

Reading the list, in the order the NOC does:

- **Hard state only** by default (`state_type == 1`); `--soft` adds SOFT states, which are
  usually retries in flight, not outages.
- **Services on a DOWN host are hidden** (`--include-down-hosts` shows them). They are cascade
  noise; the host row is the incident.
- **Downtime and acks are excluded** by default because someone already knows. Use
  `--include-downtime` / `--include-acked` when asked "is anyone working on X".
- **`since`** is time in the current hard state. Problems older than ~90 days are stale —
  decommissioned gear nobody removed — and should be reported as such, not as incidents.
  Problems under 48 h are the ones that matter in a status question.
- **`contact_group`** is the team that gets paged (`vars.contact_groups[0]`, e.g.
  `TowerOps-STG`). `COLO-*` groups are customer colocation gear, not InfoWest network.
- **`site_id`** is the only site reference Icinga carries: a numeric AMS `sites.id`, and there
  is no site-name filter in Icinga itself. To go from a name to an id use the InfoWest **site
  directory** (`site_directory` on IW-VectorDB, rebuilt nightly by n8n `site-directory-builder`):
  it maps each `site_id` to the AMS name, the dotted alias and its bare suffix (`SGU.WBH`,
  `WBH`), the cnHeat / NetBox names, and the site's Icinga **host-name prefixes** — then pass
  `--site-id`. Icinga downtime objects carry no `site_id` at all; scope those by host prefix
  (see `references/infowest-instance.md`). The raw AMS `sites` table (ams-db skill) is the source
  the directory is built from.
- **Tier the results**: routers, APs, radios, and links are outages. UPS / PDU / camera / GPS
  hosts (name contains UPS, PDU, CAM but not CAMBIUM, or a Raspberry Pi GPS) are site health
  context — report them as a count or under the site, not as the headline. Several UPS alerts
  across sites at once usually mean a regional power event; say so.
- **Check output** is the first line of `last_check_result.output`. `output` is *not* a
  queryable attribute on this instance — always read it via `last_check_result`. Translate
  check names for humans: `check_epmp_gps` → GPS sync lost, `check_ospf_*` → routing neighbor
  down, `check_ifoperstatus_*` → interface down, `PING`/`check_ping` → device unreachable.
- **Two problems starting together are not one incident by default.** `since` shows the time in hard
  state and drops minutes past a day (`2d 3h`), so unrelated failures often read the same;
  compare `since_ts` (`--all-columns`) for exact start times. Link them only
  when the names show a shared path (an OSPF or interface check named for the other end, the same
  device, a core router at TDC/D3C failing ahead of the sites behind it) or a NOC Incidents /
  Change-Management task covers both. When a problem is gone on a later query it cleared; say so
  rather than calling the earlier report wrong. Backbone host names are in
  `references/infowest-instance.md`.
- cnWave (60 GHz) association checks read like `N of M (P%) active`; a high percentage with
  one or two offline nodes is normal churn, not an outage.

### Host and service detail

```bash
python3 scripts/icinga.py host stg-core-rtr1                 # exact name, or a unique glob/substring
python3 scripts/icinga.py host "*enoch*"                     # ambiguous → lists the candidates
python3 scripts/icinga.py service stg-core-rtr1 "OSPF Neighbors"   # full output + perfdata
python3 scripts/icinga.py services --host stg-core-rtr1
python3 scripts/icinga.py hosts --group "Cisco Routers"; python3 scripts/icinga.py groups servicegroups
```

`host` prints the host row and then every service on it, problems first. `service` prints the
full multi-line plugin output and the raw `performance_data` list. `services` refuses to dump
the whole fleet without a filter or `--all` (tens of thousands of objects).

### Past windows ("was anything down between 7 and 8 last night?")

The API serves current state only: no state history, no past check results. The nearest proxy
is objects whose last state change falls in the window (epoch seconds; 7 PM MST is 02:00 UTC
the next day):

```bash
python3 scripts/icinga.py raw objects/hosts --data '{"filter":"host.last_state_change >= s && host.last_state_change <= e","filter_vars":{"s":1794621600,"e":1794625200},"attrs":["name","address","state","last_state_change"]}'
```

The same filter works on `objects/services` with `service.`. It misses anything that changed
again after the window, and a host absent from Icinga (most customer IPs) never appears, so an
empty result doesn't mean nothing happened. For real history use LibreNMS (`eventlog`,
`alertlog`, `outages`), or for a customer address, Kentik flow.

### Downtimes and comments

```bash
python3 scripts/icinga.py downtimes --active                 # started and not yet ended
python3 scripts/icinga.py downtimes --host stg-core-rtr1
python3 scripts/icinga.py comments --host stg-core-rtr1      # acks leave a comment too
```

Downtime and comment `name` is the full object name (`host!service!uuid` or `host!uuid`) —
that string is what `remove-downtime` / `remove-comment` take. Their dry run only echoes that name and does not
check that the object exists, so list it with `downtimes` / `comments` first.

### Actions (confirm with the user first)

```bash
# 1. dry run — prints the matching objects and stops
python3 scripts/icinga.py ack --host stg-ap3 --service PING --author jdoe --comment "Power out at site, ETA 2h"
# 2. same command with --yes once the user confirms
python3 scripts/icinga.py ack --host stg-ap3 --service PING --author jdoe --comment "..." --yes --expiry +4h

python3 scripts/icinga.py downtime --host stg-ap3 --all-services --duration 2h --author jdoe --comment "Tower work"
python3 scripts/icinga.py downtime --host stg-ap3 --start "2026-09-20 22:00" --end "2026-09-21 02:00" --author jdoe --comment "..."
python3 scripts/icinga.py recheck --host stg-ap3 --service PING --yes
python3 scripts/icinga.py comment --host stg-ap3 --author jdoe --comment "Ticket #12345"
python3 scripts/icinga.py unack --host stg-ap3 --service PING --author jdoe --yes
python3 scripts/icinga.py remove-downtime 'stg-ap3!PING!2f4c…' --yes

# many objects at once: an Icinga filter with filter_vars (never interpolate names into the filter string)
python3 scripts/icinga.py downtime --filter 'host.vars.site_id == site' --var site=123 --type Host \
    --all-services --duration 3h --author jdoe --comment "Site maintenance"
```

Targets are `--host H [--service S]` (exact names) or `--filter EXPR` with `--var k=v` for
each variable (`k=v` is a string, `k:=v` raw JSON for numbers; `site_id` is a string in
Icinga, so `--var site=123`), never both: `--filter` with `--host`/`--service` is refused. Actions refuse when more than 25 objects match unless
`--max-objects` is raised. The cap counts the objects the filter matches: a Host-typed
`downtime --all-services` counts hosts, so 25 hosts can put hundreds of services in downtime. `ack` defaults: not sticky, no notification, comment removed on recovery — pass
`--sticky` for "stay quiet until it's actually OK", `--expiry +Nh` for a self-clearing ack.
`downtime` is fixed unless `--flexible`; a host downtime does **not** cover its services
without `--all-services`. Times accept `now`, `+2h`, epoch seconds, or `YYYY-MM-DD HH:MM`
local. `recheck` always forces (`force: true`).

### Status, types, everything else

```bash
python3 scripts/icinga.py status                              # component list; `status CIB` for check stats
python3 scripts/icinga.py status IcingaApplication            # version, node name, notifications enabled?
python3 scripts/icinga.py types Host                          # attribute names for a type
python3 scripts/icinga.py raw 'objects/hostgroups?attrs=display_name'
python3 scripts/icinga.py raw objects/notifications --data '{"filter":"notification.host_name == h","filter_vars":{"h":"stg-ap3"},"attrs":["users","last_notification"]}'
```

`raw` sends any `/v1` path; with `--data` it uses the JSON-body override (`POST` +
`X-HTTP-Method-Override: GET`) so `filter_vars` work. A GET (with or without `--data`) goes
straight out. `--method POST|PUT|DELETE`, and any `actions/*` path, prints the request it would
send and stops until `--yes`, so use the action subcommands above rather than `raw` for
actions (they preview the matched objects and enforce `--max-objects`; `raw` does neither).
Object create/delete exists in the API, but Director owns the config, so don't. The path must
not contain `#`, `..` or an encoded `.`/`/` (`%2e`, `%2f`); `raw` refuses those.
Host `vars` include the check command's `ARG1..n`, and `ARG1` is the SNMP community — the
CLI redacts those (and `community:` strings in check output) unless `--show-secrets`. For how the API itself behaves — filter language and functions, joins,
`X-HTTP-Method-Override`, every action's parameters, the event stream, config packages,
ApiUser permission syntax, error envelopes — answer from `references/icinga2-api.md` rather
than memory. Quirks of InfoWest's instance (what worked and what didn't when probed, object
counts, `vars` layout, contact-group naming, related n8n/iwbot tooling) are in
`references/infowest-instance.md`.

## Interpreting this instance

One Icinga 2 master monitors roughly 3,500 hosts: tower routers and switches, Cambium/Ubiquiti
APs and backhaul radios, cnWave nodes, Calix gear, UPS/PDU power, cameras, colo customers'
servers, and InfoWest servers. Host `vars` carry `site_id` (string), `contact_groups`, and
the check command's `ARG`s. Icinga is the source of *right now*: LibreNMS
holds the SNMP history and RF metrics, NetBox the inventory. iwbot's NetworkStatus agent reads
this same API through n8n, so its answers and this CLI's should agree.

## Data handling

Host names, addresses, and check output are internal infrastructure detail — fine to work
with, keep inside InfoWest systems. Check output occasionally quotes customer-facing detail
(CPE MACs, subscriber counts, and on some plugins the SNMP community — redacted by default);
don't paste it into external tickets, and never pass `--show-secrets` into anything logged. The ApiUser password is
`ICINGA_PASSWORD` only — never on a command line, never in a file in this repo. Every action
records `--author`; use the operator's real login so the Icinga audit trail is honest.
