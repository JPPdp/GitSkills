#!/usr/bin/env python3
"""Query InfoWest's SNMP trap store (Elasticsearch `iw` cluster) through the `elastic` CLI.

Read-only. Each subcommand builds an ES|QL query against the trap data stream and runs it
with `elastic es esql query`, so credentials stay in the CLI's context (OS keychain), never
in this script. Stdlib only. Written for Linux and macOS; untested on Windows, where npm's
`elastic.cmd` shim may mangle multi-line queries.

    python3 traps.py host 10.0.0.1                 # trap types one device sent, with first/last seen
    python3 traps.py syslog 10.0.0.1               # Cisco syslog messages carried as traps, decoded
    python3 traps.py syslog --all --min-severity error   # fleet-wide errors, grouped by message
    python3 traps.py top                           # trap types fleet-wide by volume
    python3 traps.py pairs                         # down-without-later-up candidates (UNCONFIRMED)
    python3 traps.py silent                        # routers whose hourly config-backup heartbeat stopped
    python3 traps.py authfail [10.0.0.1]           # who sends SNMP requests with an unknown community
    python3 traps.py flaps                         # interfaces going down and up over and over
    python3 traps.py churn                         # OSPF/OSPFv3 neighbors that keep changing state
    python3 traps.py optics                        # optic DOM alarms on lit ports (no -40 dBm noise)
    python3 traps.py routerid 10.0.0.1             # OSPF router ID a trap source reports
    python3 traps.py esql 'FROM ... | LIMIT 10'    # any ES|QL query, same plumbing

Times are UTC as Elasticsearch stores them. Every subcommand accepts --dry-run (print the
ES|QL and stop), --format tsv|csv|txt|json, and --context <elastic CLI context>; all but
esql take --limit (row cap; default 100 for host, 50 elsewhere).
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import sys

from _esql import (SEVERITIES, _load_infowest_env, esql_str, ip_type, limit, positive_int,
                   query_rows, run)

TRAPS = "logs-infowest.snmptraps-default"
SYSLOG_OID = "CISCO-SYSLOG-MIB::clogMessageGenerated"
AUTHFAIL_OID = "SNMPv2-MIB::authenticationFailure"
HEARTBEAT_OID = "CISCO-CONFIG-MAN-MIB::ciscoConfigManEvent"

# Cisco syslog-as-trap varbinds are JSON stored as text; field order is facility, severity,
# name, text, each suffixed with the router's log-history index. DISSECT pulls them apart.
SYSLOG_DISSECT = (
    r'DISSECT varbinds "%{?a}clogHistFacility.%{?i1}\": \"%{fac}\", '
    r'%{?b}clogHistSeverity.%{?i2}\": \"%{sev}\", '
    r'%{?c}clogHistMsgName.%{?i3}\": \"%{name}\", '
    r'%{?d}clogHistMsgText.%{?i4}\": \"%{txt}\"%{?rest}"'
)

# Down/up trap pairs worth checking for "still down". The up half is not always sent
# (Cambium skips whispGPSInSync after a reboot), so results are leads to verify, not state.
PAIRS = {
    "pseudowire": ("CISCO-IETF-PW-MIB::cpwVcDown", "CISCO-IETF-PW-MIB::cpwVcUp"),
    "ldp": ("MPLS-LDP-STD-MIB::mplsLdpSessionDown", "MPLS-LDP-STD-MIB::mplsLdpSessionUp"),
    "link": ("IF-MIB::linkDown", "IF-MIB::linkUp"),
    "cambium-gps": ("WHISP-APS-MIB::whispGPSOutSync", "WHISP-APS-MIB::whispGPSInSync"),
    "siklu-modulation": ("RADIO-BRIDGE-MIB::trapLowestModulation",
                         "RADIO-BRIDGE-MIB::trapNoLowestModulation"),
    "cisco-alarm": ("CISCO-ENTITY-ALARM-MIB::ceAlarmAsserted",
                    "CISCO-ENTITY-ALARM-MIB::ceAlarmCleared"),
}

LINK_DOWN, LINK_UP = PAIRS["link"]
OSPF_NBR_OID = "OSPF-TRAP-MIB::ospfNbrStateChange"
OSPFV3_NBR_OID = "OSPFV3-MIB::ospfv3NbrStateChange"

# SFF8472 DOM text: "Te0/0/6: Rx power low alarm; Operating value: -19.2 dBm, Threshold
# value: -16.5 dBm." Values are space-padded on some platforms ("value:   0.71 dBm") and the
# log-history index after MsgText varies per message (never assume .0), so the numbers are
# split out with REPLACE after a loose DISSECT.
OPTICS_DISSECT = (
    r'DISSECT varbinds "%{?a}clogHistMsgText.%{?i}\": \"%{intf}: %{what}; '
    r'Operating value:%{valu}, Threshold value:%{thru}\"%{?rest}"'
    "\n"
    r'| EVAL val = TRIM(REPLACE(valu, "[ ]*[a-zA-Z%]+[ ]*$", "")), '
    r'unit = TRIM(REPLACE(valu, "^[ 0-9.-]+", "")), '
    r'thr = TRIM(REPLACE(thru, "[ ]*[a-zA-Z%]+[.]?[ ]*$", ""))'
)
# A transceiver in a shut or unlit port reads about -40 dBm; those alarms bury real low light.
DARK_DBM = -39.0


ip_arg = ip_type("host.name")


def window(args: argparse.Namespace) -> str:
    """ES|QL start of the --days/--hours window."""
    if args.hours is not None:
        return f"NOW() - {args.hours} hours"
    return f"NOW() - {args.days} days"


def cmd_host(args: argparse.Namespace) -> int:
    """Trap types one device sent, with first and last seen."""
    q = f"""FROM {TRAPS}
| WHERE host.name == {esql_str(args.ip)} AND @timestamp > {window(args)}"""
    if not args.include_authfail:
        q += f" AND trap_oid != {esql_str(AUTHFAIL_OID)}"
    q += f"""
| STATS n = COUNT(*), first_seen = MIN(@timestamp), last_seen = MAX(@timestamp) BY trap_oid
| SORT last_seen DESC
| LIMIT {limit(args, 100)}"""
    return run(q, args)


def cmd_syslog(args: argparse.Namespace) -> int:
    """Cisco syslog carried as traps: one router decoded, or fleet-wide grouped."""
    sev = SEVERITIES[: SEVERITIES.index(args.min_severity) + 1]
    sev_list = ", ".join(esql_str(s) for s in sev)
    where = f"@timestamp > {window(args)}"
    if args.ip:
        where = f"host.name == {esql_str(args.ip)} AND " + where
    q = f"""FROM {TRAPS}
| WHERE {where} AND trap_oid == {esql_str(SYSLOG_OID)}
| {SYSLOG_DISSECT}
| WHERE sev IS NULL OR sev IN ({sev_list})
| EVAL txt = COALESCE(txt, varbinds)"""
    if args.ip:
        q += f"""
| KEEP @timestamp, sev, fac, name, txt
| SORT @timestamp DESC
| LIMIT {limit(args)}"""
    else:
        q += f"""
| STATS n = COUNT(*), hosts = COUNT_DISTINCT(host.name), host_list = VALUES(host.name),
        last_seen = MAX(@timestamp), example = MV_FIRST(VALUES(txt)) BY sev, fac, name
| EVAL host_list = MV_SLICE(host_list, 0, 4)
| SORT n DESC
| LIMIT {limit(args)}"""
    return run(q, args)


def cmd_top(args: argparse.Namespace) -> int:
    """Trap types fleet-wide by volume."""
    q = f"""FROM {TRAPS}
| WHERE @timestamp > {window(args)}
| STATS n = COUNT(*), hosts = COUNT_DISTINCT(host.name), last_seen = MAX(@timestamp) BY trap_oid
| SORT n DESC
| LIMIT {limit(args)}"""
    return run(q, args)


def cmd_pairs(args: argparse.Namespace) -> int:
    """Hosts whose last down trap has no later up trap (leads, not state)."""
    names = args.kind or list(PAIRS)
    rc = 0
    for name in names:
        down, up = PAIRS[name]
        q = f"""FROM {TRAPS}
| WHERE @timestamp > {window(args)} AND trap_oid IN ({esql_str(down)}, {esql_str(up)})
| STATS last_down = MAX(@timestamp) WHERE trap_oid == {esql_str(down)},
        last_up = MAX(@timestamp) WHERE trap_oid == {esql_str(up)},
        downs = COUNT(*) WHERE trap_oid == {esql_str(down)} BY host.name
| WHERE last_down IS NOT NULL AND (last_up IS NULL OR last_down > last_up + 5 seconds)
| SORT last_down DESC
| LIMIT {limit(args)}"""
        # Header on stderr so --format json/csv output stays parseable.
        if not args.dry_run:
            print(f"== {name}: last {down.split('::')[1]} has no later "
                  f"{up.split('::')[1]} (UNCONFIRMED: check live state)", file=sys.stderr,
                  flush=True)
        rc = run(q, args) or rc
    return rc


def cmd_silent(args: argparse.Namespace) -> int:
    """Routers whose hourly config-backup heartbeat stopped."""
    q = f"""FROM {TRAPS}
| WHERE @timestamp > NOW() - {args.baseline_days} days
| STATS beats = COUNT(*) WHERE trap_oid == {esql_str(HEARTBEAT_OID)},
        last_beat = MAX(@timestamp) WHERE trap_oid == {esql_str(HEARTBEAT_OID)},
        last_any = MAX(@timestamp) BY host.name
| WHERE beats >= {args.min_beats} AND last_beat < NOW() - {args.quiet_minutes} minutes
| SORT last_beat DESC
| LIMIT {limit(args)}"""
    return run(q, args)


def cmd_authfail(args: argparse.Namespace) -> int:
    """Sources of SNMP requests a router rejected."""
    where = f"@timestamp > {window(args)} AND trap_oid == {esql_str(SYSLOG_OID)} " \
            'AND (varbinds LIKE "*unknown community from*" ' \
            'OR varbinds LIKE "*Authentication failure for SNMP req from*")'
    if args.ip:
        where = f"host.name == {esql_str(args.ip)} AND " + where
    q = f"""FROM {TRAPS}
| WHERE {where}
| DISSECT varbinds "%{{?a}}clogHistMsgText.%{{?i}}\\": \\"%{{txt}}\\"%{{?rest}}"
| EVAL source = MV_FIRST(SPLIT(REPLACE(txt, "^.*from (host )?", ""), " "))
| STATS n = COUNT(*), routers = COUNT_DISTINCT(host.name), router_list = VALUES(host.name),
        first_seen = MIN(@timestamp), last_seen = MAX(@timestamp) BY source
| EVAL router_list = MV_SLICE(router_list, 0, 4)
| SORT n DESC
| LIMIT {limit(args)}"""
    return run(q, args)


def host_filter(args: argparse.Namespace) -> str:
    """ES|QL clause limiting to the optional `ip` argument, or empty."""
    return f" AND host.name == {esql_str(args.ip)}" if getattr(args, "ip", None) else ""


def rate_columns() -> str:
    """ES|QL adding per_day: events per day since the first one in the window."""
    # Measured to now, not to the last event, so an old burst is diluted by the quiet
    # time after it instead of reading as a daily rate.
    return """| EVAL span_h = GREATEST(DATE_DIFF("hour", first_seen, NOW()), 1),
       per_day = ROUND(n * 24.0 / span_h, 1)"""


def cmd_flaps(args: argparse.Namespace) -> int:
    """Interfaces with repeated linkDown traps."""
    down, up = esql_str(LINK_DOWN), esql_str(LINK_UP)
    q = f"""FROM {TRAPS}
| WHERE @timestamp > {window(args)} AND trap_oid IN ({down}, {up}){host_filter(args)}
| DISSECT varbinds "%{{?a}}ifIndex.%{{?i}}\\": \\"%{{ifindex}}\\"%{{?rest}}"
| DISSECT varbinds "%{{?b}}ifDescr.%{{?j}}\\": \\"%{{ifdescr}}\\"%{{?rest2}}"
| EVAL intf = COALESCE(ifdescr, CONCAT("ifIndex ", ifindex))
| STATS n = COUNT(*) WHERE trap_oid == {down}, ups = COUNT(*) WHERE trap_oid == {up},
        first_seen = MIN(@timestamp), last_seen = MAX(@timestamp),
        last_down = MAX(@timestamp) WHERE trap_oid == {down},
        last_up = MAX(@timestamp) WHERE trap_oid == {up} BY host.name, intf
| WHERE n >= {args.min_downs}
{rate_columns()}
| EVAL last_state = CASE(last_up IS NULL OR last_down > last_up + 5 seconds, "down?", "up")
| RENAME n AS downs, per_day AS downs_per_day
| KEEP host.name, intf, downs, ups, downs_per_day, first_seen, last_seen, last_state
| SORT downs DESC
| LIMIT {limit(args)}"""
    return run(q, args)


def cmd_churn(args: argparse.Namespace) -> int:
    """OSPF/OSPFv3 neighbors that keep changing state."""
    v2, v3 = esql_str(OSPF_NBR_OID), esql_str(OSPFV3_NBR_OID)
    q = f"""FROM {TRAPS}
| WHERE @timestamp > {window(args)} AND trap_oid IN ({v2}, {v3}){host_filter(args)}
| DISSECT varbinds "%{{?a}}ospfNbrRtrId%{{?i}}\\": \\"%{{neighbor}}\\"%{{?rest}}"
| DISSECT varbinds "%{{?b}}ospfv3NbrState.%{{v3nbr}}\\": \\"%{{?rest3}}"
| EVAL neighbor = COALESCE(neighbor, v3nbr),
       proto = CASE(trap_oid == {v3}, "ospfv3", "ospf"),
       is_full = varbinds LIKE "*\\"full\\"*"
| STATS n = COUNT(*), reached_full = COUNT(*) WHERE is_full,
        first_seen = MIN(@timestamp), last_seen = MAX(@timestamp) BY host.name, proto, neighbor
| WHERE n >= {args.min_changes}
{rate_columns()}
| EVAL pct_full = ROUND(reached_full * 100.0 / n, 1)
| RENAME n AS changes, per_day AS changes_per_day
| KEEP host.name, proto, neighbor, changes, changes_per_day, reached_full, pct_full,
       first_seen, last_seen
| SORT changes DESC
| LIMIT {limit(args)}"""
    return run(q, args)


def cmd_optics(args: argparse.Namespace) -> int:
    """SFF8472 optic threshold alarms per port, unlit ports left out."""
    where = (f"@timestamp > {window(args)} AND trap_oid == {esql_str(SYSLOG_OID)} "
             f'AND varbinds LIKE "*THRESHOLD_VIOLATION*"{host_filter(args)}')
    q = f"""FROM {TRAPS}
| WHERE {where}
| {OPTICS_DISSECT}
| WHERE what IS NOT NULL"""
    if args.param == "rx":
        q += ' AND what LIKE "Rx power*"'
    elif args.param == "tx":
        q += ' AND what LIKE "Tx power*"'
    q += """
| EVAL v = TO_DOUBLE(val), t = TO_DOUBLE(thr)"""
    if not args.include_dark:
        q += f'\n| WHERE v IS NULL OR NOT (unit == "dBm" AND v <= {DARK_DBM})'
    q += f"""
| STATS n = COUNT(*), low = MIN(v), high = MAX(v), threshold = MAX(t),
        first_seen = MIN(@timestamp), last_seen = MAX(@timestamp) BY host.name, intf, what, unit
| EVAL swing = ROUND(high - low, 1), level = CASE(what LIKE "*alarm", 0, 1)
| KEEP host.name, intf, what, low, high, swing, threshold, unit, n, first_seen, last_seen, level
| SORT level, n DESC
| DROP level
| LIMIT {limit(args)}"""
    return run(q, args)


def cmd_routerid(args: argparse.Namespace) -> int:
    """Print the OSPF router IDs a trap source reports; json gives a list."""
    q = f"""FROM {TRAPS}
| WHERE host.name == {esql_str(args.ip)} AND @timestamp > {window(args)}
    AND (trap_oid LIKE "OSPF-TRAP-MIB::*" OR trap_oid LIKE "OSPFV3-MIB::*")
| DISSECT varbinds "%{{?a}}ospfRouterId%{{?i}}\\": \\"%{{rid}}\\"%{{?rest}}"
| DISSECT varbinds "%{{?b}}ospfv3RouterId\\": \\"%{{rid3}}\\"%{{?rest3}}"
| DISSECT varbinds "%{{?c}}ospfv3RouterId.%{{?k}}\\": \\"%{{rid3i}}\\"%{{?rest4}}"
| EVAL rid3 = COALESCE(rid3, rid3i)
| WHERE rid IS NOT NULL OR rid3 IS NOT NULL
| STATS n = COUNT(*), last_seen = MAX(@timestamp) BY rid, rid3
| SORT n DESC
| LIMIT {limit(args, 10)}"""
    rows = query_rows(q, args)
    if rows is None:
        return 0 if args.dry_run else 1
    found = []
    for r in rows:
        # snmptrapd prefixes a value whose SNMP type mismatches the MIB (e.g.
        # "Wrong Type (should be Gauge32 or Unsigned32): ") or names its type
        # ("Gauge32: "); keep the value only, for both columns.
        rid, rid3 = (v.rsplit(": ", 1)[-1].strip() if v else v
                     for v in (r.get("rid"), r.get("rid3")))
        if not rid and rid3:
            # OSPFv3 traps carry the router ID as a 32-bit integer, or dotted
            # from senders that mistype it; % 2**32 maps a signed INTEGER too.
            try:
                rid = str(ipaddress.IPv4Address(int(rid3) % 2**32))
            except ValueError:
                rid = rid3
        if rid and rid not in found:
            found.append(rid)
    if not found:
        print(f"no OSPF traps from {args.ip} in the window; try --days 90, or "
              "`host` to see what it does send", file=sys.stderr)
        return 1
    if args.format == "json":
        print(json.dumps(found))
    else:
        for rid in found:
            print(rid)
    if args.ip not in found:
        print(f"note: traps come from {args.ip} but the router identifies as "
              f"{', '.join(found)}; look that address up in LibreNMS (its hostname is "
              "usually the management IP, which is often the router ID)", file=sys.stderr)
    return 0


def cmd_esql(args: argparse.Namespace) -> int:
    """Run any ES|QL query."""
    return run(args.query, args)


def main() -> int:
    _load_infowest_env()
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--format", default="tsv", choices=["tsv", "csv", "txt", "json"])
    common.add_argument("--context", help="elastic CLI context (default: ELASTIC_CONTEXT, "
                        "else the CLI's current context)")
    common.add_argument("--dry-run", action="store_true", help="print the ES|QL and stop")
    common.add_argument("--limit", type=positive_int,
                        help="row cap (default 100 for host, 50 elsewhere; not applied to esql)")

    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("host", parents=[common], help="trap types from one device")
    s.add_argument("ip", type=ip_arg)
    s.add_argument("--days", type=positive_int, default=7)
    s.add_argument("--hours", type=positive_int)
    s.add_argument("--include-authfail", action="store_true")
    s.set_defaults(func=cmd_host)

    s = sub.add_parser("syslog", parents=[common], help="decoded Cisco syslog-as-trap messages")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("ip", nargs="?", type=ip_arg)
    g.add_argument("--all", action="store_true", help="fleet-wide, grouped by message")
    s.add_argument("--days", type=positive_int, default=1)
    s.add_argument("--hours", type=positive_int)
    s.add_argument("--min-severity", default="error", choices=SEVERITIES)
    s.set_defaults(func=cmd_syslog)

    s = sub.add_parser("top", parents=[common], help="trap types fleet-wide by volume")
    s.add_argument("--days", type=positive_int, default=7)
    s.add_argument("--hours", type=positive_int)
    s.set_defaults(func=cmd_top)

    s = sub.add_parser("pairs", parents=[common],
                       help="hosts whose last down trap has no later up trap (unconfirmed)")
    s.add_argument("--kind", action="append", choices=list(PAIRS))
    s.add_argument("--days", type=positive_int, default=7)
    s.add_argument("--hours", type=positive_int)
    s.set_defaults(func=cmd_pairs)

    s = sub.add_parser("silent", parents=[common],
                       help="routers whose hourly config-backup heartbeat stopped")
    # The baseline must be much longer than the quiet window, or a router dead for days has
    # too few beats left in it to qualify.
    s.add_argument("--baseline-days", type=positive_int, default=14,
                   help="window in which a router must have had --min-beats heartbeats")
    s.add_argument("--min-beats", type=positive_int, default=8)
    s.add_argument("--quiet-minutes", type=positive_int, default=150)
    s.set_defaults(func=cmd_silent)

    s = sub.add_parser("authfail", parents=[common],
                       help="sources of SNMP requests with an unknown community")
    s.add_argument("ip", nargs="?", type=ip_arg)
    s.add_argument("--days", type=positive_int, default=7)
    s.add_argument("--hours", type=positive_int)
    s.set_defaults(func=cmd_authfail)

    s = sub.add_parser("flaps", parents=[common],
                       help="interfaces with repeated linkDown traps, per interface")
    s.add_argument("ip", nargs="?", type=ip_arg)
    s.add_argument("--min-downs", type=positive_int, default=20)
    s.add_argument("--days", type=positive_int, default=7)
    s.add_argument("--hours", type=positive_int)
    s.set_defaults(func=cmd_flaps)

    s = sub.add_parser("churn", parents=[common],
                       help="OSPF/OSPFv3 neighbor state changes, with the share that reached full")
    s.add_argument("ip", nargs="?", type=ip_arg)
    s.add_argument("--min-changes", type=positive_int, default=20)
    s.add_argument("--days", type=positive_int, default=7)
    s.add_argument("--hours", type=positive_int)
    s.set_defaults(func=cmd_churn)

    s = sub.add_parser("optics", parents=[common],
                       help="SFF8472 optic threshold alarms per port, unlit ports left out")
    s.add_argument("ip", nargs="?", type=ip_arg)
    s.add_argument("--param", default="rx", choices=["rx", "tx", "all"],
                   help="rx/tx power, or all (adds voltage, temperature, bias)")
    s.add_argument("--include-dark", action="store_true",
                   help=f"keep readings at or below {DARK_DBM} dBm (unlit or shut ports)")
    s.add_argument("--days", type=positive_int, default=7)
    s.add_argument("--hours", type=positive_int)
    s.set_defaults(func=cmd_optics)

    s = sub.add_parser("routerid", parents=[common],
                       help="OSPF router ID a trap source reports (finds it in LibreNMS)")
    s.add_argument("ip", type=ip_arg)
    s.add_argument("--days", type=positive_int, default=30)
    s.add_argument("--hours", type=positive_int)
    s.set_defaults(func=cmd_routerid)

    s = sub.add_parser("esql", parents=[common], help="run any ES|QL query")
    s.add_argument("query")
    s.set_defaults(func=cmd_esql)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
