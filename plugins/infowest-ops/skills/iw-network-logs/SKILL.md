---
name: iw-network-logs
description: >-
  InfoWest's network event logs in Elasticsearch (cluster `iw`): SNMP traps and the syslog
  stream, read-only through the `elastic` CLI and two bundled CLIs (traps.py, netlogs.py).
  Use whenever the user asks for traps, syslog or "the logs" of a router, switch, firewall,
  radio or AP, what a device logged, why it rebooted, flapping links, OSPF neighbors that
  won't stay up, low optic light, who fails SNMP auth, routers that went quiet, or what traps
  show that Icinga or LibreNMS don't alarm; also for connecting the elastic CLI to the iw
  cluster. NOT for polled SNMP metrics (librenms-api) or current alert state (icinga-api).
---

# InfoWest network logs (Elasticsearch)

InfoWest's devices send two event streams to the self-managed Elasticsearch cluster `iw`
(9.x, node `es1.d3c.infowest.com`):

- **SNMP traps**, `logs-infowest.snmptraps-default`, through one trap receiver. LibreNMS polls
  every five minutes and Icinga checks on a schedule; traps are the events between those
  polls: a PSU over-temperature spike that clears before the next poll, a fan shutdown, a
  pseudowire flap, a reboot. Many Cisco routers also forward their syslog as traps.
  CLI: `traps.py`.
- **Syslog**, `logs-infowest.syslog-default` (about 3.5M messages an hour from ~1,800
  senders, ~300 of them Cisco routers): the devices' own logs, including Cambium APs, switches,
  firewalls and some servers. It carries what traps don't: IOS-XR optics and fault alarms,
  OSPF adjacency changes, disk and license alarms, logins, an AP's lines before a reboot.
  Some routers send syslog but no traps at all. CLI: `netlogs.py`.

The two overlap but neither is complete: for "what did this router log", check both
(`traps.py syslog <ip>` and `netlogs.py host <ip>`). Use either to find events and history,
then confirm current state in LibreNMS, Icinga or the device before reporting something as
still broken.

## Setup

1. Install the CLI (`@elastic/cli` 0.7 needs Node 22.1+). On macOS, if the global npm prefix
   is root-owned and the install fails with `EACCES`, use a user prefix
   (`npm install -g --prefix ~/.npm-global @elastic/cli`) and put its `bin` on PATH.

   ```bash
   npm install -g @elastic/cli
   ```

2. Add a context. The API key goes to the OS keychain, not the config file:

   ```bash
   elastic config context add infowest --es-url https://es1.d3c.infowest.com:9200 --es-api-key <encoded-key>
   ```

   The key on the command line lands in shell history and the process list; clear it from
   history afterwards (or prefix the command with a space where `HISTCONTROL=ignorespace`).
   Create the key in Kibana under Stack Management → Security → API keys and copy the
   **Encoded** value. Querying needs `read` on `logs-infowest.*`, which covers both streams.
   Also grant cluster `monitor` (for `elastic es info` and status) and index
   `view_index_metadata` (for `cat indices` and mappings); without it, list streams with
   `elastic es indices resolve-index --name '*'` and fields with `elastic es field-caps`.

3. Trust the cluster's CA. The HTTP certificate comes from Elasticsearch's auto-configured CA,
   and the CLI (Node) has no CA option, so set `NODE_EXTRA_CA_CERTS` to that CA's PEM file in
   your shell profile, or set `ELASTIC_CA_BUNDLE=` to the same path in the shared InfoWest env
   file (both CLIs pass it on). Take the CA from `http_ca.crt` on the node, or from the chain
   the server presents, and compare its SHA-256 fingerprint before trusting it. A Claude
   session only sees a profile change after the app restarts.

4. Check: `elastic config context list` shows the context (starred), then `elastic es info`
   returns `cluster_name: iw`. Run the check on the machine Claude runs on: a `context add`
   run elsewhere, or one that errored, leaves "No contexts configured" here.

`ELASTIC_CA_BUNDLE` only reaches the CLI through `traps.py` and `netlogs.py`. Calling
`elastic` directly needs `NODE_EXTRA_CA_CERTS` exported in that shell
(`export NODE_EXTRA_CA_CERTS="$ELASTIC_CA_BUNDLE"`).

`Error: fetch failed` is network or TLS, never auth: port 9200 filtered from where you are
(firewall or VPN), or the CA not trusted. Auth problems come back as `security_exception`
naming the missing privilege.

## Where the data is

Other `logs-infowest.*` streams (`netelastic-default`, `netelastic-natlog`,
`ubiquiti-default`) exist but aren't covered here.

**Traps** key on `host.name`, the sender's **management IP as a string** (no `host.ip`).
`trap_oid` is the trap type, `varbinds` the variables as JSON stored as text, and
`@timestamp` is when the receiver got it, in UTC. Field details: `references/traps.md`.

**Syslog**:

- `@timestamp` is the **sending device's own clock**, parsed as Mountain time. Devices that
  log in UTC land 7 hours ahead in winter (6 in summer), and a few with wrong clocks are
  stamped months off (the stream's "oldest" 2025 and "newest" 2027 records are clock
  errors, not history). `netlogs.py` windows allow timestamps up to 8 hours ahead of now,
  so those devices still appear; in hand-written ES|QL add `@timestamp < NOW() + 8 hours`
  rather than leaving the upper bound open or stopping at now. `netlogs.py skew` lists them.
- Cisco IOS-XE/XR lines carry their own time and zone in the text
  (`RP/0/RP0/CPU0:Dec  3 20:54:51.828 MST: ...`). Quote that when it differs from
  `@timestamp`. A few routers log in PST.
- Host fields: use `host.ip.keyword`. The stream's two backing indices map `host.ip` and
  `host.hostname` as different types, so ES|QL refuses the plain names ("Cannot use field
  [...] due to ambiguities"). The first index (2026-12-02 before about 23:15 UTC) has no
  `.keyword` subfield and is invisible to a host filter.
- `message.keyword` is the text after the syslog header; `event.original.keyword` is the raw
  line with the PRI and header. `log.syslog.severity.code` and `process.name.keyword` (e.g.
  `CANOPY` on Cambium) are filled for Linux-style senders and Cambium, and mostly empty for
  Cisco, whose severity is the digit in `%FAC-<0-7>-NAME`; `netlogs.py` reads it from there.
- History starts on 2026-12-02. Anything older about a device is in LibreNMS (event log,
  sensor graphs) or the device's own buffer, not here.

InfoWest is Mountain: UTC−7 (MST) in winter, UTC−6 (MDT) in summer. LibreNMS's eventlog
prints Mountain time, so convert before matching a LibreNMS reboot to a trap.

To find which device an IP is, use librenms-api (`device <ip>`; hostnames are management IPs,
and it also matches an interface address such as a loopback). Some routers send from another
address than the one LibreNMS polls; when `device` finds nothing, `traps.py routerid <ip>`
reads the OSPF router ID the router reports in its own traps (`references/traps.md`).

## The CLIs

Prefer them over hand-written ES|QL: they carry the DISSECT/GROK patterns, the pairing logic
and the mapping workarounds, quote inputs, and print hints for the two common errors.

```bash
# traps.py: the trap stream
python3 scripts/traps.py host 192.0.2.10                      # trap types from one device, first/last seen (7 d)
python3 scripts/traps.py syslog 192.0.2.10 --hours 12         # Cisco syslog carried as traps, decoded
python3 scripts/traps.py syslog --all --min-severity error    # fleet-wide, grouped by message (24 h)
python3 scripts/traps.py top                                   # trap types by volume (7 d)
python3 scripts/traps.py pairs [--kind pseudowire]             # last down with no later up: UNCONFIRMED leads
python3 scripts/traps.py silent                                # routers whose hourly heartbeat stopped
python3 scripts/traps.py authfail [192.0.2.10]                 # sources of unknown-community SNMP requests
python3 scripts/traps.py flaps [192.0.2.10]                    # interfaces going down and up, per port (7 d)
python3 scripts/traps.py churn [192.0.2.10]                    # OSPF/OSPFv3 neighbor state changes (7 d)
python3 scripts/traps.py optics [192.0.2.10] [--param all]     # optic DOM alarms on lit ports (7 d)
python3 scripts/traps.py routerid 192.0.2.10                   # OSPF router ID a trap source reports

# netlogs.py: the syslog stream
python3 scripts/netlogs.py host 192.0.2.10                       # one device, newest first (24 h)
python3 scripts/netlogs.py host 192.0.2.10 --grep 0/0/0/16       # lines containing a string
python3 scripts/netlogs.py host 192.0.2.10 --quiet               # without routine Cambium lines
python3 scripts/netlogs.py host 192.0.2.10 --min-severity error  # by Cisco tag, else syslog PRI
python3 scripts/netlogs.py boots 192.0.2.10 --quiet              # lines around each reboot trap (3 d)
python3 scripts/netlogs.py cisco --min-severity error            # fleet-wide routers, grouped
python3 scripts/netlogs.py cisco 192.0.2.10 --hours 6            # one router, decoded
python3 scripts/netlogs.py grep "LOW ALARM" --days 2             # which devices logged it
python3 scripts/netlogs.py top                                   # senders by volume (last hour)
python3 scripts/netlogs.py skew                                  # senders stamped in the future

# either: any ES|QL, same plumbing
python3 scripts/netlogs.py esql 'FROM logs-infowest.syslog-default | LIMIT 5'
```

All take `--dry-run` (print the ES|QL), `--format tsv|csv|txt|json` and `--context` (or
`ELASTIC_CONTEXT`). All but `esql` take `--limit` (default 50; `traps.py host` 100; `boots`
counts boots, default 10); put a `LIMIT` in an `esql` query yourself. `traps.py` flag details
(`pairs`, `flaps`, `churn`, `optics`, `authfail`) are in `references/traps.md`.

netlogs.py specifics:

- `netlogs.py` windows reach 8 hours past now, so a device whose clock runs ahead shows that
  much extra real history (a UTC-clocked device's `--hours 1` covers about 8 real hours).
  `top` defaults to 1 hour, `skew` takes no window, the rest 1 day.
- `--grep` and `grep` match anywhere in the message, case-sensitive, with `*` and `?` as
  wildcards and `\` escaping them (so a literal backslash is `\\`).
- `host --grep`/`--quiet` filter the device's newest `--scan-limit` lines (10,000) in the
  window, and a note on stderr says when the window holds more. Without them it does nothing.
  10,000 is ES|QL's row cap; whether a larger value really searches more is unverified.
- `--quiet` hides routine Cambium lines in the query itself: NTP clock ticks, **every** admin
  login and idle-out (the pollers' every ~10 minutes, but also a person's), session-table
  updates, and the subscriber re-registration flood after an AP boots. `sm_dereg` stays.
  Drop `--quiet` when asking who logged in, and when dating when a device went silent: the
  NTP ticks (every ~5 minutes) are its heartbeat, so with them hidden the last line shown can
  be 10+ minutes before it actually stopped.
- `boots <ip>` finds the device's `coldStart`/`warmStart` traps and, for each, prints the
  syslog from `--before` minutes earlier (15) to `--after` minutes later (3). A summary line on
  stderr gives the **silent gap**: from the last line before the reboot to the first line
  after it, measured on all lines, `--quiet` or not. Every row carries its `boot`. Lines from
  `--lead-seconds` (30) before the trap count as after the reboot; that is tuned on Cambium
  PMP 450, whose first boot line follows the trap by about 5 s, so widen it for gear that
  logs earlier in its boot. It warns when the device's clock runs ahead (windows misaligned)
  and when a window is empty or capped (`--window-limit`, 2000). Each boot costs three CLI
  calls.
- Fleet-wide `cisco` leaves out Cisco ASAs (their translations and denies would bury the
  routers); `cisco <asa-ip>` and `host <asa-ip> --min-severity` decode an ASA's
  `%ASA-<sev>-<number>` tags.

`host --quiet` has been run live (2026-12-04, and after the scan-limit change 2026-12-17);
`boots` was checked offline only so far (2026-12-03), so confirm its first live run's output looks right before relying on the gap.

## Reading the results

Before calling a trap type a problem or noise, read `references/trap-catalog.md`; for who
sends what to the syslog stream, `references/senders.md`. For traps-specific reading (pairs,
"is it alarmed", silent routers, auth-failure sources) and the sweep for problems nothing
alarms, see `references/traps.md`.

- **Severity comes from the Cisco tag.** `netlogs.py cisco --min-severity error` catches
  `%PLATFORM-DPA-2-RX_FAULT` (local or remote fault on a port), `%PKT_INFRA-FM-3-FAULT_MAJOR`
  with `OPTICS RX POWER ... LOW ALARM` or `RX LOS` (low or no light), `%HA-HA_WD-3-DISK_ALARM`
  (`/var/log` filling), `%LICENSE-PLAT_CLIENT-2-SIA_EVAL_EXPIRED` (IOS-XR upgrades blocked
  until the SIA license is renewed), and the same `SFF8472` and `SNMP AUTH_FAIL` lines
  `traps.py syslog` sees. Info-level `LOGIN_SUCCESS`/`LOGOUT` from every router is the hourly
  Oxidized backup, not a person.
- **A port's whole story is usually a few lines apart.** On IOS-XR a fault logs
  `RX_FAULT`, then `LINEPROTO-5-UPDOWN`, then `ROUTING-OSPF-5-ADJCHG` on its subinterface;
  `netlogs.py host <ip> --grep <port>` shows them together. For "has this always been bad",
  the syslog stream only goes back to 2026-12-02: use librenms-api sensor graphs and event
  log for history.
- **Why did it reboot? Read the syslog before the gap** (`netlogs.py boots <ip> --quiet`). A
  device that loses power stops mid-stream: routine lines, silence, then a fresh boot and a
  `coldStart` trap. A software reset, watchdog, upgrade or operator reboot usually logs a
  reason first, often a login just before. A Cambium PMP 450 that logs nothing unusual
  before the gap, then "Acquired sync pulse from Main/Power Port" after it (power and sync
  from a CMM over one cable), points at that power feed: the CMM port, cable, connectors or
  surge suppressor, unless its neighbors on the same CMM rebooted at the same time. A hard
  hang looks the same, so call it "points at power", not proven. A device that went silent
  and is still down has no boot to read; if it has a fiber uplink, check the far end's optic
  before saying power (librenms-api `sensors <router> --class dbm`, `port` column, with the
  router's `last_polled` after the drop, since a steady optic keeps its old `lastupdate`). Rx
  still at its usual level means the device's laser is lit, so it has power: a hang, or the
  other strand. Admin logins every ~10 minutes from one address are a poller, not a person.
- **A Cambium AP's `sm_dereg` line is the SM's last link report.** It carries the SM's
  `uptime`, `lastpowerLevel` (uplink power at the AP), `uplink SNR=V / H` and
  `LQI(downlink/uplink)`. A downlink LQI near 0 with healthy power and SNR points to the SM
  losing the downlink: noise or interference at the SM end, which the AP's own receive stats
  won't show (cnmaestro-api's "Diagnosing a PMP 450 sector that is shedding SMs" recipe
  confirms it from SNR history). `uptime=00:00:00` with `lastpowerLevel=NA` and
  `LQI 0/272898872` is a failed re-entry; that uplink figure is a placeholder, not a reading
  (seen 2026-12-05). `sm_auth_failure` lines don't name the SM. To tell one sector's trouble
  from an area-wide source, find which APs logged drops
  (`netlogs.py grep "event; sm_dereg;" --days 3`), then count them per AP per hour across
  the sector and its co-channel neighbors; bursts that line up across APs point at a shared
  source:

  ```bash
  python3 scripts/netlogs.py esql 'FROM logs-infowest.syslog-default
  | WHERE @timestamp > NOW() - 3 days AND @timestamp < NOW() + 8 hours
      AND host.ip.keyword IN ("192.0.2.10", "192.0.2.11")
      AND message.keyword LIKE "*event; sm_dereg;*"
  | EVAL h = DATE_TRUNC(1 hour, @timestamp)
  | STATS a = COUNT(*) WHERE host.ip.keyword == "192.0.2.10",
          b = COUNT(*) WHERE host.ip.keyword == "192.0.2.11" BY h
  | SORT h | LIMIT 200'
  ```
- **Steady rates beat bursts.** A message every N seconds for days is a condition or a bug;
  a burst then silence is an event. Group by day or hour before judging.
- **Firewall, NAT and mail logs are the syslog volume.** The biggest senders are a MikroTik
  NAT log, ASAs and the mail servers; filter on host or message before any fleet-wide
  `STATS`, or a query scans tens of millions of rows.

## ES|QL notes

- Conditional counts are `COUNT(*) WHERE <cond>`; there is no `COUNT_IF`. `first` and `last`
  are reserved; name columns `first_seen` / `last_seen`. Strings take double quotes.
- Filter on time and host first (`host.name` and `trap_oid` for traps, `host.ip.keyword` for
  syslog), then on text. A `LIKE` over `message` across every `logs-infowest.*` stream scans
  billions of rows and times out. Even beside a host filter, a `LIKE` on `message.keyword` in
  the first `WHERE` took 60-90 s for one AP's 24 hours (2026-12-17). Applied after
  `SORT @timestamp DESC | LIMIT <n>`, the same filter returns in seconds, which is how
  `host --grep`/`--quiet` run it.
- `LIKE` takes only `*` and `?`; character classes need `RLIKE` (whole-string regex) or
  `GROK` (named captures, as `netlogs.py` uses for the Cisco tag).
- The `elastic` CLI reads a request body from stdin when stdin isn't a terminal, so inside a
  heredoc or `while read` loop it swallows the rest of the script ("stdin: invalid JSON").
  Both CLIs close stdin for it; add `</dev/null` when calling `elastic` yourself.
- Trap-specific patterns (DISSECT on `varbinds`, log-history indexes, IPv6 hex keys, OSPFv3
  router IDs): `references/traps.md`.

## Data handling

Traps carry InfoWest infrastructure detail and, in auth-failure and DIA port messages,
customer IPs and names. The syslog stream's NAT, firewall and mail logs carry customer IPs,
MAC addresses and email addresses, and Cambium AP syslog carries subscriber radio MACs
(`sm_register`, `sm_dereg`): fine for diagnosis, but leave them out of posts and tickets
unless needed. Keep results inside InfoWest systems; don't paste source-IP tables or port
aliases into external tickets or tools, and ask before sending source IPs to an outside whois
or reputation lookup. Leave customer identifiers out of anything written back into a skill.
The API key lives in the CLI's keychain entry; have the user run `context add` themselves
rather than passing their key through a session, and never put it in a file or this repo.
