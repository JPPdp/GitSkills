#!/usr/bin/env python3
"""Query the syslog stream InfoWest's network gear sends to Elasticsearch (`iw` cluster).

Read-only. Each subcommand builds an ES|QL query against logs-infowest.syslog-default and
runs it with `elastic es esql query`, so credentials stay in the CLI's context (OS keychain),
never in this script. Stdlib only. Shares its plumbing and setup with traps.py (_esql.py).

    python3 netlogs.py host 10.0.0.1                     # one device's messages, newest first
    python3 netlogs.py host 10.0.0.1 --grep 0/0/0/16     # ...only lines containing a string
    python3 netlogs.py host 10.0.0.1 --quiet             # ...without routine Cambium lines
                                                         #    (--grep/--quiet search the newest
                                                         #    --scan-limit lines, 10000)
    python3 netlogs.py boots 10.0.0.1                    # lines around each reboot trap
    python3 netlogs.py cisco --min-severity error        # fleet-wide Cisco %FAC-SEV-NAME, grouped
    python3 netlogs.py cisco 10.0.0.1                    # one router's Cisco messages, decoded
    python3 netlogs.py grep "LOW ALARM"                  # which devices logged a string
    python3 netlogs.py top                               # senders by volume
    python3 netlogs.py skew                              # senders whose timestamps run ahead
    python3 netlogs.py esql 'FROM ... | LIMIT 10'        # any ES|QL query, same plumbing

@timestamp is the sending device's own clock: devices that log in UTC land 6-7 hours in the
future, so every window here also allows timestamps up to SKEW_HOURS ahead of now. Times are
UTC as Elasticsearch stores them. Every subcommand accepts --dry-run (print the ES|QL and
stop), --format tsv|csv|txt|json and --context <elastic CLI context>; all but esql take
--limit (row cap, default 50; boots: number of boots, default 10).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys

from _esql import (SEVERITIES, _load_infowest_env, esql_str, ip_type, limit, non_negative_int,
                   positive_int, query_rows, run)

LOGS = "logs-infowest.syslog-default"
# host.ip/host.hostname are mapped differently in the stream's two backing indices (ip/keyword
# vs text), so ES|QL refuses the plain names; the .keyword subfields work.
HOST = "host.ip.keyword"
MSG = "message.keyword"
# Devices that log in UTC are stamped 6 (MDT) or 7 (MST) hours ahead; allow 8.
SKEW_HOURS = 8
# Cisco IOS-XE, IOS-XR and ASA all embed %FACILITY[-SUB]-<0-7>-MNEMONIC in the text (ASA's
# mnemonic is a number, e.g. %ASA-6-302013); the stream's own severity field is mostly empty
# for them, so severity comes from this tag.
CISCO_GROK = (r'GROK message.keyword "%(?<fac>[A-Z][A-Z0-9_]*(?:-[A-Z0-9_]+)*)'
              r'-(?<sevn>[0-7])-(?<name>[A-Z0-9][A-Z0-9_]*)"')
# Routine Cambium lines that say nothing about a fault, hidden by --quiet: the NTP tick, admin
# logins and session-table updates (every login, pollers' included), and the per-subscriber
# re-registration flood after an AP boots. sm_dereg lines are kept.
QUIET_LIKE = ["*table=NTP; Event=Clock Updated*", "*event; auth_login;*", "*event; auth_idle;*",
              "*table=APAuthor[*", "*table=APAuthen[*", "*table=APSession[*",
              "*event; sm_register;*", "*event; sm_auth_success;*"]
TRAPS = "logs-infowest.snmptraps-default"
BOOT_OIDS = ("SNMPv2-MIB::coldStart", "SNMPv2-MIB::warmStart")
BOOT_COLS = ["boot", "@timestamp", "sev", "proc", "message"]


ip_arg = ip_type("host.ip")


def window(args: argparse.Namespace) -> str:
    """The @timestamp filter for --days/--hours (default 1 hour), plus SKEW_HOURS ahead.

    A device stamped ahead by its clock gets that much extra real history in the window."""
    if args.hours is not None:
        span = f"{args.hours} hours"
    elif args.days is not None:
        span = f"{args.days} days"
    else:
        span = "1 hours"
    return f"@timestamp > NOW() - {span} AND @timestamp < NOW() + {SKEW_HOURS} hours"


def like_arg(text: str) -> str:
    """A LIKE pattern matching text anywhere; * and ? in the text stay wildcards."""
    return esql_str("*" + text + "*")


def sev_filter(args: argparse.Namespace) -> str:
    """ES|QL condition keeping sevn at or above --min-severity."""
    return f"sevn <= {SEVERITIES.index(args.min_severity)}"


def sev_name() -> str:
    """ES|QL EVAL naming the numeric severity sevn."""
    cases = ", ".join(f'sevn == {i}, "{n}"' for i, n in enumerate(SEVERITIES))
    return f"sev = CASE({cases}, null)"


def quiet_filter() -> str:
    """ES|QL condition dropping QUIET_LIKE lines; lines too long for message.keyword stay."""
    likes = " OR ".join(f"{MSG} LIKE {esql_str(p)}" for p in QUIET_LIKE)
    return f"({MSG} IS NULL OR NOT ({likes}))"


def cmd_host(args: argparse.Namespace) -> int:
    """One device's messages, newest first.

    --grep and --quiet filter after a SORT | LIMIT of the device's newest --scan-limit lines.
    In the WHERE beside the host filter, a LIKE on message.keyword took 60-90 s even for a
    one-host, 24-hour window (2,300 lines) and often ran past the CLI's timeout; on the
    limited rows it takes seconds (2-5 s for 2,300-50,000 lines, 2026-12-17). The default
    scan limit is 10,000, ES|QL's row cap: whether that cap also clamps a mid-query LIMIT is
    unverified, so a larger --scan-limit may search fewer lines than the note implies."""
    where = f"{HOST} == {esql_str(args.ip)} AND {window(args)}"
    text = []
    if args.grep:
        text.append(f"{MSG} LIKE {like_arg(args.grep)}")
    if args.quiet:
        text.append(quiet_filter())
    # base is everything before KEEP, so the scan-limit note counts the same rows the
    # LIMIT sees (--min-severity drops lines before the limit).
    base = f"""FROM {LOGS}
| WHERE {where}"""
    if args.min_severity:
        base += f"""
| {CISCO_GROK}
| EVAL sevn = COALESCE(TO_INTEGER(sevn), TO_INTEGER(log.syslog.severity.code))
| WHERE sevn IS NOT NULL AND {sev_filter(args)}"""
    q = base + f"""
| KEEP @timestamp, {MSG}
| SORT @timestamp DESC"""
    if text:
        q += f"""
| LIMIT {args.scan_limit}
| WHERE {" AND ".join(text)}"""
        if not args.dry_run:
            n = query_rows(base + "\n| STATS n = COUNT(*)", args)
            if n and (n[0].get("n") or 0) > args.scan_limit:
                print(f"note: {args.ip} logged {n[0]['n']} lines in the window; --grep/--quiet "
                      f"only searched the newest {args.scan_limit} (raise --scan-limit or "
                      "narrow the window)", file=sys.stderr)
    q += f"""
| LIMIT {limit(args)}"""
    return run(q, args)


def iso(t: dt.datetime) -> str:
    """An ES|QL datetime literal for an aware datetime."""
    return esql_str(t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")[:-4] + "Z")


def parse_ts(value: str) -> dt.datetime:
    """Parse an ES|QL @timestamp (ISO 8601, Z suffix)."""
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def boot_lines_query(ip: str, start: str, end: str, order: str, cap: int, quiet: bool) -> str:
    """One device's syslog lines between two ES|QL datetime literals (or templates)."""
    where = f"{HOST} == {esql_str(ip)} AND @timestamp >= {start} AND @timestamp < {end}"
    if quiet:
        where += f" AND {quiet_filter()}"
    return f"""FROM {LOGS}
| WHERE {where}
| EVAL sevn = TO_INTEGER(log.syslog.severity.code), proc = process.name.keyword
| EVAL {sev_name()}
| KEEP @timestamp, sev, proc, {MSG}
| RENAME {MSG} AS message
| SORT @timestamp {order}
| LIMIT {cap}"""


def cmd_boots(args: argparse.Namespace) -> int:
    """Syslog around each coldStart/warmStart trap, with the silent gap before it."""
    cap = limit(args, 10)
    oids = ", ".join(esql_str(o) for o in BOOT_OIDS)
    span = f"{args.hours} hours" if args.hours is not None else f"{args.days} days"
    q_boot = f"""FROM {TRAPS}
| WHERE @timestamp > NOW() - {span} AND host.name == {esql_str(args.ip)} AND trap_oid IN ({oids})
| KEEP @timestamp, trap_oid
| SORT @timestamp DESC
| LIMIT {cap}"""
    q_skew = f"""FROM {LOGS}
| WHERE {HOST} == {esql_str(args.ip)} AND @timestamp > NOW() + 10 minutes
| STATS n = COUNT(*), newest = MAX(@timestamp)"""
    if args.dry_run:
        print(q_boot)
        print("\n-- clock check:")
        print(q_skew)
        print("\n-- then, per boot: the lines in its window, the last line before the cut, "
              "and the first line at or after it:")
        print(boot_lines_query(args.ip, '"<boot - before>"', '"<boot + after>"', "ASC",
                               args.window_limit, args.quiet))
        print(boot_lines_query(args.ip, '"<cut - 2 days>"', '"<cut>"', "DESC", 1, False))
        print(boot_lines_query(args.ip, '"<cut>"', '"<cut + 1 day>"', "ASC", 1, False))
        return 0
    boots = query_rows(q_boot, args)
    skew = query_rows(q_skew, args)
    if boots is None or skew is None:
        return 1
    if skew and skew[0].get("n"):
        print(f"warning: {args.ip} has {skew[0]['n']} syslog lines stamped in the future "
              f"(newest {skew[0]['newest']}), so its clock is not Mountain time and the windows "
              "below are misaligned with its traps; see `netlogs.py skew`", file=sys.stderr)
    if len(boots) >= cap:
        print(f"note: hit the {cap}-boot cap; older boots in the window may be missing "
              "(raise --limit or narrow the window)", file=sys.stderr)
    if not boots:
        print(f"no coldStart/warmStart traps from {args.ip} in the window", file=sys.stderr)
        return 0
    boots.reverse()
    # A device can send coldStart and warmStart for one reboot; keep the first of a cluster.
    kept: list[dict] = []
    for b in boots:
        if kept and (parse_ts(b["@timestamp"]) - parse_ts(kept[-1]["@timestamp"])
                     ).total_seconds() < 60:
            continue
        kept.append(b)
    out = []
    rc = 0
    for b in kept:
        t = parse_ts(b["@timestamp"])
        # The trap goes out as the device comes back up; a Cambium PMP 450 logs its first
        # boot line about 5 s after it. Lines from --lead-seconds before the trap on count as
        # after the reboot, so the silence measured is the outage plus the boot.
        cut = t - dt.timedelta(seconds=args.lead_seconds)
        lines = query_rows(boot_lines_query(
            args.ip, iso(t - dt.timedelta(minutes=args.before)),
            iso(t + dt.timedelta(minutes=args.after)), "ASC", args.window_limit, args.quiet), args)
        prior = query_rows(boot_lines_query(
            args.ip, iso(cut - dt.timedelta(days=2)), iso(cut), "DESC", 1, False), args)
        after = query_rows(boot_lines_query(
            args.ip, iso(cut), iso(cut + dt.timedelta(days=1)), "ASC", 1, False), args)
        if lines is None or prior is None or after is None:
            # Keep what earlier boots already cost; report them, then fail.
            print(f"error: a query for the boot at {b['@timestamp']} failed; showing the boots "
                  "before it", file=sys.stderr)
            rc = 1
            break
        last = prior[0]["@timestamp"] if prior else None
        first = after[0]["@timestamp"] if after else None
        gap = (parse_ts(first) - parse_ts(last)).total_seconds() if last and first else None
        note = None
        if len(lines) >= args.window_limit:
            note = (f"hit the {args.window_limit}-line window cap; later lines are missing "
                    "(raise --window-limit, shorten --before/--after, or add --quiet)")
        elif not lines:
            note = ("no syslog in this window: the device may log from another address, or its "
                    "clock may be off (`netlogs.py skew`)")
        out.append({"boot": b["@timestamp"], "trap_oid": b["trap_oid"],
                    "last_line_before": last, "first_line_after": first,
                    "silent_seconds": gap, "note": note,
                    "lines": [{"boot": b["@timestamp"], **r} for r in lines]})
    if args.format == "json":
        print(json.dumps(out, indent=2))
        return rc
    writer = csv.writer(sys.stdout, lineterminator="\n") if args.format == "csv" else None
    if writer:
        writer.writerow(BOOT_COLS)
    else:
        print("\t".join(BOOT_COLS))
    for o in out:
        if o["silent_seconds"] is not None:
            gap = f"{o['silent_seconds'] / 60:.1f} min"
        elif o["first_line_after"] and not o["last_line_before"]:
            gap = "over 2 days (no line in the 2 days before)"
        else:
            gap = "? (no line found after the boot)"
        # stdout is flushed first so each summary lands next to its rows under a pipe.
        sys.stdout.flush()
        print(f"== {o['trap_oid'].split('::')[1]} {o['boot']}: silent {gap} "
              f"(last line {o['last_line_before']}, first after {o['first_line_after']})",
              file=sys.stderr, flush=True)
        if o["note"]:
            print(f"note: {o['note']}", file=sys.stderr, flush=True)
        for r in o["lines"]:
            vals = ["" if r.get(c) is None else str(r[c]) for c in BOOT_COLS]
            if writer:
                writer.writerow(vals)
            else:
                print("\t".join(v.replace("\t", " ").replace("\n", " ") for v in vals))
    return rc


def cmd_cisco(args: argparse.Namespace) -> int:
    """Cisco tagged messages: fleet-wide grouped (routers only), or one device decoded."""
    where = f"{window(args)} AND {MSG} LIKE \"*%*-*\""
    if args.ip:
        where = f"{HOST} == {esql_str(args.ip)} AND " + where
    q = f"""FROM {LOGS}
| WHERE {where}
| {CISCO_GROK}
| EVAL sevn = TO_INTEGER(sevn)
| WHERE sevn IS NOT NULL AND {sev_filter(args)}"""
    if not args.ip:
        # ASA translations and denies would bury the routers; query an ASA by IP instead.
        q += '\n| WHERE fac != "ASA"'
    q += f"""
| EVAL {sev_name()}"""
    if args.ip:
        q += f"""
| KEEP @timestamp, sev, fac, name, {MSG}
| SORT @timestamp DESC
| LIMIT {limit(args)}"""
    else:
        q += f"""
| STATS n = COUNT(*), hosts = COUNT_DISTINCT({HOST}), host_list = VALUES({HOST}),
        last_seen = MAX(@timestamp), example = MV_FIRST(VALUES({MSG})) BY sev, fac, name
| EVAL host_list = MV_SLICE(host_list, 0, 4)
| SORT n DESC
| LIMIT {limit(args)}"""
    return run(q, args)


def cmd_grep(args: argparse.Namespace) -> int:
    """Devices that logged a string, by count."""
    where = f"{window(args)} AND {MSG} LIKE {like_arg(args.text)}"
    if args.ip:
        where = f"{HOST} == {esql_str(args.ip)} AND " + where
    q = f"""FROM {LOGS}
| WHERE {where}
| STATS n = COUNT(*), first_seen = MIN(@timestamp), last_seen = MAX(@timestamp),
        example = MV_FIRST(VALUES({MSG})) BY {HOST}
| SORT n DESC
| LIMIT {limit(args)}"""
    return run(q, args)


def cmd_top(args: argparse.Namespace) -> int:
    """Senders by message volume."""
    q = f"""FROM {LOGS}
| WHERE {window(args)}
| STATS n = COUNT(*), process = MV_FIRST(VALUES(process.name.keyword)),
        last_seen = MAX(@timestamp) BY {HOST}
| SORT n DESC
| LIMIT {limit(args)}"""
    return run(q, args)


def cmd_skew(args: argparse.Namespace) -> int:
    """Senders stamped in the future."""
    q = f"""FROM {LOGS}
| WHERE @timestamp > NOW() + {args.ahead_minutes} minutes
| STATS n = COUNT(*), newest = MAX(@timestamp), example = MV_FIRST(VALUES(event.original.keyword))
        BY {HOST}
| EVAL hours_ahead = ROUND(DATE_DIFF("minute", NOW(), newest) / 60.0, 1)
| KEEP {HOST}, hours_ahead, n, newest, example
| SORT n DESC
| LIMIT {limit(args)}"""
    return run(q, args)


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
                        help="row cap (default 50; boots: number of boots, default 10; "
                             "not applied to esql)")

    def timed(s: argparse.ArgumentParser, days: int | None) -> None:
        s.add_argument("--days", type=positive_int, default=days)
        s.add_argument("--hours", type=positive_int,
                       help="window in hours (overrides --days)")

    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("host", parents=[common], help="one device's messages, newest first")
    s.add_argument("ip", type=ip_arg)
    s.add_argument("--grep", help="only lines containing this text (* and ? are wildcards)")
    s.add_argument("--min-severity", choices=SEVERITIES,
                   help="only lines at or above this severity (Cisco tag, else syslog PRI)")
    s.add_argument("--quiet", action="store_true",
                   help="hide routine Cambium lines: NTP ticks, every admin login (pollers' "
                        "and people's), session tables, post-boot re-registrations")
    s.add_argument("--scan-limit", type=positive_int, default=10000,
                   help="--grep/--quiet search the device's newest N lines in the window "
                        "(default 10000; a note says when the window holds more). Ignored "
                        "without --grep or --quiet")
    timed(s, 1)
    s.set_defaults(func=cmd_host)

    s = sub.add_parser("boots", parents=[common],
                       help="syslog around each coldStart/warmStart trap, with the silent gap "
                            "(three CLI calls per boot; --limit caps boots, default 10)")
    s.add_argument("ip", type=ip_arg)
    s.add_argument("--quiet", action="store_true",
                   help="hide routine lines in each window (not when measuring the gap)")
    s.add_argument("--before", type=positive_int, default=15, help="minutes before a boot")
    s.add_argument("--after", type=positive_int, default=3, help="minutes after a boot")
    s.add_argument("--lead-seconds", type=non_negative_int, default=30,
                   help="lines from this long before the trap count as after the reboot "
                        "(tuned on Cambium PMP 450, whose first boot line follows the trap)")
    s.add_argument("--window-limit", type=positive_int, default=2000,
                   help="line cap per boot window")
    timed(s, 3)
    s.set_defaults(func=cmd_boots)

    s = sub.add_parser("cisco", parents=[common],
                       help="Cisco %%FAC-SEV-NAME messages: fleet-wide grouped, or one router")
    s.add_argument("ip", nargs="?", type=ip_arg)
    s.add_argument("--min-severity", default="error", choices=SEVERITIES)
    timed(s, 1)
    s.set_defaults(func=cmd_cisco)

    s = sub.add_parser("grep", parents=[common], help="devices that logged a string, by count")
    s.add_argument("text")
    s.add_argument("ip", nargs="?", type=ip_arg)
    timed(s, 1)
    s.set_defaults(func=cmd_grep)

    s = sub.add_parser("top", parents=[common], help="senders by message volume (default 1 hour)")
    timed(s, None)
    s.set_defaults(func=cmd_top)

    s = sub.add_parser("skew", parents=[common],
                       help="senders stamped in the future (UTC clocks, wrong dates)")
    s.add_argument("--ahead-minutes", type=positive_int, default=10)
    s.set_defaults(func=cmd_skew)

    s = sub.add_parser("esql", parents=[common], help="run any ES|QL query")
    s.add_argument("query")
    s.set_defaults(func=cmd_esql)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
