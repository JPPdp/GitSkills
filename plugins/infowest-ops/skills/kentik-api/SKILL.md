---
name: kentik-api
description: >-
  Pull flow/traffic data and alerts from InfoWest's Kentik (api.kentik.com) through a read-only
  stdlib Python CLI: top-N traffic by ASN, interface, router, site, port or IP; transit
  vs IX/PNI vs embedded-cache splits; avg/p95/max bps with time series and CSV export; active
  and past alerts, DDoS attacks and RTBH/Flowspec mitigations. Use whenever the user mentions
  Kentik, NetFlow or flow data, top talkers, upstream/transit or peering usage, DDoS, or
  blackholed IPs, even without "API". Complements the Kentik AI Advisor MCP. NOT for SNMP
  port graphs (librenms-api), up/down monitoring alerts (icinga-api), or QoE (preseem-api).
---

# Kentik API (read-only)

Query Kentik flow data and alerting through a bundled Python CLI. Read-only by construction:
Kentik's list and query RPCs are POSTs, so the CLI allow-lists the exact read calls instead of
gating on the verb. Acks, manual mitigations, RTBH announcements and policy edits can't be sent
from it, which matters because a mitigation blackholes a customer IP on every border router.

## Setup

Auth is a header pair from `KENTIK_API_EMAIL` and `KENTIK_API_TOKEN` (the same names the Kentik AI
Advisor MCP uses). Each user with a Kentik login uses their own: the email is the Kentik login,
and the API token is on the profile's Authentication page,
https://portal.kentik.com/v4/profile/auth (copy it, or generate one if none is shown). Put both
in `~/.config/infowest/.env` (auto-loaded) or export them. If the user has no Kentik login, ask
NetOps for one rather than borrowing someone else's token.

Two things fail as a 401/403 even with a correct token, and the CLI's error names both:

- **Role**: a token carries its user's full rights; Kentik has no read-only token. The CLI
  can't write either way, but for a shared or service integration (n8n), use a Member-level
  user, which can read flow data and alerts but can't edit or mitigate.
- **API IP allow-list**: InfoWest's org may restrict API calls to listed source IPs (Kentik
  Settings > Access Control). A new workstation or n8n host may need adding.

## Usage

Run the CLI by its full path under this skill's base directory (shown when the skill loads):

```bash
python3 <skill-dir>/scripts/kentik.py <command> [options]
```

Default output is a table with rates humanized (`1.50 Gbps`); `--csv` gives raw numbers for
spreadsheets; `--json` gives the untouched API response.

### Inventory: get exact names first
Flow queries match device names exactly, and dimension values (interface aliases, connectivity
types) come from Kentik's classification. Look them up rather than guessing:

```bash
python3 scripts/kentik.py devices                       # names, site, sample rate (secrets redacted)
python3 scripts/kentik.py interfaces den-ncs-border1 --external   # connectivity type + provider per port
python3 scripts/kentik.py saved-filters                 # ids for --saved-filter
python3 scripts/kentik.py custom-dimensions             # c_* names usable as dimensions
```

### Flow queries (`top`)
`top` builds a V5 `topXdata` query. `-d` sets group-by dimensions (repeatable), `--since` a
relative window or `--start/--end` an explicit one, `--sort avg|p95|max` the ranking, `-n` the
row count. Times without an offset are UTC; pass `-06:00`/`-07:00` offsets for Mountain time.

```bash
# Top 10 source ASNs over the last 24h, all routers
python3 scripts/kentik.py top -d AS_src --since 24h

# Inbound transit per provider, p95, yesterday evening peak (Mountain time).
# Inbound enters on the transit port, so classify the src side; outbound uses i_dst_*.
python3 scripts/kentik.py top -d i_src_provider_classification --sort p95 \
  --filter i_src_connect_type_name = transit \
  --start 2026-10-08T19:00-06:00 --end 2026-10-08T23:00-06:00

# Busiest egress interfaces on one router, with the per-minute series as CSV
python3 scripts/kentik.py top -d InterfaceID_dst --device sjc-ncs-border1 --since 6h --series --csv
```

`--filter FIELD OP VALUE` (ANDed) and `--exclude FIELD OP VALUE` take Kentik *filter* field names,
which differ from *dimension* names (`AS_src` vs `src_as`, `Port_dst` vs `l4_dst_port`,
`InterfaceID_src` vs `input_port`). Read `references/query-api.md` before any query beyond the
examples above: it has the dimension and filter-field lists, metric/aggregate names, and the
traps that silently return wrong numbers.

Four behaviors that change the answer:
- **All-device totals double-count**: with no `--device` or filter, Kentik sums every router's
  flow, so traffic that crosses two border routers (e.g. LA2 to TDC) counts twice. For
  "how much internet traffic" questions, filter on the external boundary and connectivity type
  (`--filter i_src_network_bndry_name = external` for inbound); per-device or per-interface
  answers are unaffected.
- **Units**: `-m bytes` (the default) is reported in **bits/sec**; packets in pps.
- **Resolution**: windows of 24h or more default to Kentik's Fast dataseries (hour-snapped,
  ports above 32767 collapsed). For port-level or sub-hour precision over up to 72h, add
  `--resolution full`.
- **Sampling**: values are already scaled by each router's sample rate, so they estimate
  real traffic; small flows at 1:512 are noisy, so don't over-read single-IP or low-volume rows.

When a query needs something `top` can't express, build it in the Kentik portal's Data Explorer,
use its **Show API Call** JSON, and run it with `top --body query.json`. `--show-body` prints what
`top` would send, for debugging. Prefix rollups (e.g. top /24s) are one such case: `top` has no
flag for the query's `cidr`/`cidr6` fields, so set them in a `--body` file.

### Alerts and DDoS
These use Kentik's V6 alerting API (`v202505`).

```bash
python3 scripts/kentik.py alerts                         # active alerts, last 24h, policy names joined
python3 scripts/kentik.py alerts --state any --since 7d --severity major --severity critical
python3 scripts/kentik.py alert <alert-id> --json         # one alert with history and comments
python3 scripts/kentik.py mitigations --since 30d         # RTBH/Flowspec mitigations and their targets
python3 scripts/kentik.py mitigations --state starting --state manual_starting --state mitigating --state manual_mitigating \
  --state end_grace --state end_wait   # route announced now
python3 scripts/kentik.py policies                        # alert policy list
```

`mitigations` covers mitigations created in the last 7 days by default, archived ones included;
with `--state` and no `--since`/`--start` it covers 89 days, the most Kentik allows: it rejects
any window reaching back more than 90 days, so a mitigation created earlier can't be listed even
if it is still in effect. Both commands return at most 200 rows by default and warn on stderr
when more exist; raise `-n` to get them.

To see where an RTBH actually dropped traffic, group the target's flow by router and egress
interface across the mitigation window. IOS-XR still exports sampled flow for packets it
discards, with output port `0` (`--- : --- (0)`), so routers dropping the target show port 0
and routers still forwarding show a real egress port:

```bash
python3 scripts/kentik.py top -d i_device_id -d InterfaceID_dst --resolution full \
  --filter inet_dst_addr = <target> --start <mitigation start> --end <mitigation end> --sort max
```

If V6 alerting returns 403 for the user's role, `v5-alarms` (and `v5-alarms --history`) reads the
legacy endpoint. Field meanings, enum values and the endpoint allow-list are in
`references/alerting-api.md`.

`raw GET <path>` reaches any other read endpoint (V5 paths like `/device/123`, V6 like
`/v202505/mitigations/platforms`); non-GET paths are refused unless allow-listed.

## InfoWest's Kentik

Read `references/infowest-instance.md` before choosing devices, sites or connectivity filters, or
when interpreting alerts or mitigations. It covers the six IOS-XR border routers that send flow,
the SNMP-only core routers (they send no flow, so they never appear in `top`), the connectivity
types and providers in use, which routers can RTBH vs Flowspec, and the alert policies that
actually fire.

## CLI vs Kentik AI Advisor

If the `mcp__kentik-ai-advisor__*` tools are present, they answer open-ended questions ("why did
LA2 traffic jump last night?", "what's misclassified?") and inventory the CLI doesn't wrap
(saved views, interface classification audits). Use the CLI when the user wants exact numbers,
an export, a repeatable query, or a script/n8n flow. The Advisor's answers are model-generated:
before acting on a number from it (capacity planning, a customer conversation, a mitigation),
confirm it with a `top` query.

## Data handling

`IP_src`/`IP_dst`, subscriber prefixes, and mitigation targets identify customers; per-customer
traffic volumes are CPNI. Keep them in internal tools and files, out of web searches and anything
outbound. ASN, provider and router-level aggregates carry no subscriber identity. Device records
include SNMP and BGP secrets; the CLI redacts credential-looking fields in `devices`,
`mitigation-platforms`, `mitigation-methods` and `raw`, the only commands whose records carry them.
