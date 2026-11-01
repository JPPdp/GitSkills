# Kentik Query API (V5 topXdata) reference

Contents:
1. Status and endpoints
2. Request shape
3. Metrics and sort (outsort) names
4. Dimensions vs filter fields
5. Filters
6. Response shape
7. Limits and resolution
8. Traps

Sources: kb.kentik.com `query-api.md`, `general-dimensions.md`, `routing-dimensions.md`,
`resolution-overview.md`, `apis-overview.md`; Kentik's official Python and Go SDKs. Researched
2026-10-09; items marked *unverified* weren't confirmed by a primary source or a live call.

## 1. Status and endpoints

Kentik labels V5 "deprecated", but there is no V6 flow-query API, so `topXdata` remains the only
REST path to flow data. Base: `https://api.kentik.com/api/v5` (EU: `api.kentik.eu`).

| POST path | Returns |
|---|---|
| `/query/topXdata` | `{"results":[...]}`: table rows plus time series |
| `/query/topXchart` | `{"dataUri":"data:image/svg+xml;base64,..."}`: rendered chart |
| `/query/url` | a quoted JSON string: a portal short URL for the query |
| `/query/sql` | removed 2025-05-01 |

The SDKs use `/api/v5/query/...`; the KB shows `/api/next/v5/query/...`. Both answered
identically on 2026-10-09; the CLI uses the former and falls back to the latter on 404.

## 2. Request shape

```json
{"queries": [{"query": {...}, "bucket": "Left +Y Axis", "bucketIndex": 0, "isOverlay": false}]}
```

Inner `query` fields the CLI sets (everything else is optional):

| Field | Meaning |
|---|---|
| `metric` | `bytes` (default), `in_bytes`, `out_bytes`, `packets`, `in_packets`, `out_packets`, `fps`, `unique_src_ip`, `unique_dst_ip`, `tcp_retransmit`, `perc_retransmit`, `client_latency`, `server_latency`, `appl_latency`, ... |
| `dimension` | array of group-by dimensions (section 4). `["Traffic"]` = one total row. |
| `topx` | 1-40: rows that get a time series |
| `depth` | 25-250: rows returned (the pool topx is chosen from) |
| `outsort` | aggregate to rank by (section 3); required when you send more than one explicit aggregate |
| `lookback_seconds` | relative window. **Any non-zero value overrides the explicit times.** |
| `starting_time` / `ending_time` | `"YYYY-MM-DD HH:MM:00"`, UTC; only honored when `lookback_seconds` is 0 |
| `device_name` + `all_selected` | exact device names, or `all_selected: true` with `device_name: []` |
| `device_labels` | label **ids** (not names) |
| `fastData` | `Auto` / `Fast` / `Full` (section 7) |
| `hostname_lookup` | reverse DNS on IP dimensions; off by default in the CLI because it's slow |
| `filters_obj` | section 5 |
| `saved_filters` | `[{"filter_id": 123, "is_not": false}]` |
| `cidr` / `cidr6` | aggregate IP dimensions to a prefix length (e.g. 24 / 48) |
| `aggregates` | explicit aggregate list; omit it and Kentik derives avg/p95/max from `metric` |

The easiest way to get exact JSON for an unusual query is Data Explorer > Show API Call; run it
with `kentik.py top --body file.json`. Kentik's KB examples contain trailing commas; strip them.

## 3. Metrics and sort (outsort) names

With `aggregates` omitted, Kentik generates these per metric; `--sort avg|p95|max` picks one:

| metric | aggregate names (units) |
|---|---|
| bytes | `avg_bits_per_sec`, `p95th_bits_per_sec`, `max_bits_per_sec` (bits/s) |
| in_bytes / out_bytes | `avg_in_bits_per_sec`... / `avg_out_bits_per_sec`... |
| packets (and in_/out_) | `avg_pkts_per_sec`, `p95th_pkts_per_sec`, `max_pkts_per_sec` |
| fps | `avg_flows_per_sec`, `p95th_flows_per_sec`, `max_flows_per_sec` |
| unique_src_ip / unique_dst_ip | `max_ips` (pass `--outsort max_ips`) |

Other metrics (retransmits, latency) have their own names in kb.kentik.com `query-api.md`
("Kentik sortby options"); pass them with `--outsort`.

## 4. Dimensions vs filter fields

The two vocabularies differ, and the API rejects or silently ignores a name from the wrong one.

| Concept | `dimension` (`-d`) | `filterField` (`--filter`) |
|---|---|---|
| Source / dest ASN | `AS_src` / `AS_dst` | `src_as` / `dst_as` |
| Source / dest IP | `IP_src` / `IP_dst` | `inet_src_addr` / `inet_dst_addr` |
| Source / dest port | `Port_src` / `Port_dst` | `l4_src_port` / `l4_dst_port` |
| Protocol | `Proto` | `protocol` |
| Input / output interface | `InterfaceID_src` / `InterfaceID_dst` | `input_port` / `output_port`, or `i_input_snmp_alias`, `i_input_interface_description` (and output_) |
| Geography | `Geography_src` / `Geography_dst` | `src_geo` / `dst_geo` |
| Device | `i_device_id` | `i_device_name` |
| Site | `i_device_site_name` | `i_device_site_name` |
| Next-hop ASN | `src_nexthop_asn` / `dst_nexthop_asn` | `src_nexthop_as` / `dst_nexthop_as` |
| AS path | `src_bgp_aspath` / `dst_bgp_aspath` | same |
| BGP community | `src_bgp_community` / `dst_bgp_community` | same |
| Route prefix length | `src_route_length` / `dst_route_length` | same |

Classification columns (connectivity type, boundary, provider) use the same `i_*` name as both a
dimension and a filter field (both uses verified live 2026-10-09):

- `i_src_connect_type_name` / `i_dst_connect_type_name`: `transit`, `ix`, `free_pni`,
  `paid_pni`, `customer`, `embedded_cache`, `backbone`, `aggregation_interconnect`, `host`, ...
- `i_src_network_bndry_name` / `i_dst_network_bndry_name`: `internal` / `external`
- `i_src_provider_classification` / `i_dst_provider_classification`: provider name as set on the
  interface (Lumen, Cogent, Any2, Netflix, ...)
- `i_trf_origination` / `i_trf_termination`: `inside` / `outside`; `i_trf_profle` (sic): traffic profile
- Ultimate exit (where traffic leaves the network, from BGP): `i_ult_exit_connect_type_name`,
  `i_ult_provider_classifcation` (sic), `i_ult_exit_site`, `i_ult_exit_device_name`

Direction rule: on a border router, **inbound from the internet** enters on an external
interface, so use `_src` classification (`i_src_connect_type_name = transit`); **outbound** uses
`_dst`. Kentik's own example for "traffic leaving to the internet" filters
`i_dst_network_bndry_name = external` and `i_trf_termination = outside`.

Custom dimensions use their `c_*` name (from `custom-dimensions`) in both places.

## 5. Filters

```json
"filters_obj": {"connector": "All", "filterGroups": [
  {"connector": "All", "not": false,
   "filters": [{"filterField": "l4_dst_port", "operator": "=", "filterValue": "443"}]}]}
```

- `--filter` triples go into one group with `not: false`; `--exclude` triples into a second group
  with `not: true`. Groups and filters are ANDed (`"All"`); OR (`"Any"`) is *unverified*, so for
  OR logic run separate queries or use a saved filter built in the portal.
- Operators: `=`, `<>`, `ILIKE`, `NOT ILIKE`, `~` (regex), `!~`, `>`, `<`, `&` (bitwise).
  `ILIKE` takes SQL wildcards: `--filter i_input_snmp_alias ILIKE '%lumen%'`.
- IP fields (`inet_src_addr`, `inet_dst_addr`) take only `ILIKE` / `NOT ILIKE`; `=`, `<<` and
  `~` return a 400 "does not support the operator". The value is a CIDR and matches addresses
  inside it (`8.10.0.0/24` matches every host in the /24). The CLI rewrites `=` / `<>` on
  `inet_*` fields to `ILIKE` / `NOT ILIKE` and adds `/32` (or `/128`) to a bare address
  (verified 2026-11-13).
- `filterValue` is always a string; the CLI converts.

## 6. Response shape

```json
{"results": [{"bucket": "Left +Y Axis", "data": [
  {"key": "AS64500", "AS_src": "AS64500",
   "avg_bits_per_sec": 1.5e9, "p95th_bits_per_sec": 2.1e9, "max_bits_per_sec": 2.5e9,
   "timeSeries": {"both_bits_per_sec": {"flow": [[1760000000000, 1.2e9, 60], ...]}}}]}]}
```

- One `results[]` per query; `data[]` holds up to `depth` rows, best first by `outsort`.
- **`timeSeries` is empty unless the query sends explicit `aggregates` with `"raw": true`.**
  Kentik's auto-generated aggregates return totals only (live-verified 2026-10-09). `top
  --series` sends them for you. Confirmed columns: `f_sum_both_bytes`, `f_sum_in_bytes`,
  `f_sum_out_bytes`, `f_sum_both_pkts`, `f_sum_in_pkts`, `f_sum_out_pkts`; the series is then
  named `both_bits_per_sec`, `in_bits_per_sec`, `both_pkts_per_sec`, and so on.
- Only the top `topx` rows carry `timeSeries`; points are `[epoch_ms, value, period_seconds]`
  (60 s buckets for short windows).
- Row columns don't always echo the dimension name: `AS_src` rows carry `i_src_as_name`
  (`"Google,US (15169)"`), `i_device_id` rows carry `i_device_name`, and a `Traffic` query
  returns one row keyed `Total`.
- Kentik can return duplicate points (the CLI de-duplicates) and a partial last bucket with an
  off-grid timestamp; drop or flag the last point before computing a trend.
- Some dimensions expand to differently named columns: `InterfaceID_src` / `InterfaceID_dst`
  rows carry `input_port` / `output_port` as `<interface> : <description> (<snmp index>)`, e.g.
  `Bundle-Ether8 : "LAG Bundle to AireBeam in LA2" (98)`. The device is never in it; it is in
  the separate `i_device_name` column. Descriptions are cut at 64 characters counting the
  opening quote, often losing the closing quote (the SNMP index still follows), so circuit IDs
  near the end can be cut off. Some descriptions are unquoted, and `---` means none
  (`--- : --- (0)` when there is no interface either). Take the interface by splitting on the first `" : "` (seen live
  2026-12-17).

## 7. Limits and resolution

Rate limits are per org, shared with every Kentik user and integration:

| | Query API | Admin/other APIs |
|---|---|---|
| Concurrent | 4 | 1 |
| Soft limit / minute (server adds delay) | 30 | 20 |
| Hard limit / minute (429) | 100 | 60 |
| Rolling hourly (429) | 1500 | 3750 |

The CLI runs serially and retries 429/502/503/504 with backoff. Loops that issue one query per
customer or per hour of history should pause between calls.

Dataseries:

| | Default for | Can be forced for | Effect |
|---|---|---|---|
| Full | windows < 24h | up to 72h | every flow record |
| Fast | windows >= 24h | 3h and longer; always used > 72h | hour-snapped edges; ports > 32767 collapsed to 65535 |

Maximum lookback depends on the org's retention plan (*unverified*; not published in the API docs).

## 8. Traps

- An all-devices query sums every router's view of a flow, so traffic that crosses two
  flow-exporting routers counts twice; the unfiltered `Total` overstates network throughput.
  For internet volume, filter `i_src_network_bndry_name = external` (inbound) or
  `i_dst_network_bndry_name = external` (outbound) and group by connectivity type. External
  boundaries include downstream `customer` handoffs, so exclude those when you mean upstream.
- Explicit times with non-zero `lookback_seconds` silently return the lookback window. The CLI
  sends 0 whenever `--start` is given.
- `metric: bytes` reports bits/s. Dividing by 8 again (or labelling it bytes) is a common error.
- A dimension name used as a filter field (or vice versa) can return all traffic unfiltered rather
  than an error. Sanity-check the total against an unfiltered `-d Traffic` query.
- `device_name` must match exactly; resolve with `devices` first. SNMP-only devices return no flow.
- HTTP 200 without a `results` list is treated as an error by the CLI (Kentik error bodies are
  `{"error": "..."}`).
