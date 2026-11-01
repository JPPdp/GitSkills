# PON in LibreNMS: OLT ports and ONT/ONU statistics

Observed 2026-09-19 on all three instances. LibreNMS polls the OLT only; everything it knows
about an ONT comes from the OLT's MIB, so ONT data lives as **sensors and ports on the OLT
device**, never as a device of its own. The CLI's `onts <olt>` and `olt <olt>` commands
assemble the rows described here; use them before reaching for `sensors` or `raw`.

## Which OLTs exist where

| Instance | Calix AXOS E7-2 (`os=axos`) | Ubiquiti UFiber (`os=edgeosolt`) |
|---|---|---|
| `iw` | ~29 (XG801 XGS-PON, GPON-8, XG1601, NGPON2-4 cards); ~4,600 ONTs, ~1.5% oper-down | none |
| `ab` | ~20 (XG801); ~5,000 ONTs, ~35% oper-down (provisioned, not yet lit — not an outage) | ~53; ~5,600 ONUs, ~40% offline on some OLTs for the same reason |
| `ffh` | ~30 (XG801, one XG402); ~200 ONTs per OLT, ~2% down | ~15; ~65 ONUs each |

Find them with `devices --os axos` / `devices --os edgeosolt`, or the groups (`Calix OLTs`,
`UBNT OLTs` on ffh; `Calix E7-2`, `UBNT PON` on ab).

## What an ONT looks like (Calix AXOS)

Per ONT, five sensors and its Ethernet interfaces:

| Data | Where | Values |
|---|---|---|
| Operational state | state sensor `ONT <name> Oper Status` (`sensor_type` `axosOntOperStatus`) | 1 up, 2 down |
| Admin state | state sensor `ONT <name> Admin Status` (`axosOntAdminStatus`) | 1 enabled; admin-down is rare |
| Light at the ONT (downstream) | dbm sensor `ONT <name> RX Power` | typical -8 to -27 dBm; below about -28 is weak; the OLT reports 0 or -60 for no light, which `onts` shows as empty |
| ONT laser | dbm sensor `ONT <name> TX Power` | typical +0.5 to +5 dBm |
| Light from that ONT at the OLT (upstream) | dbm sensor `ONT <name> OLT RX Signal Level` | typical -10 to -28 dBm; the number that shows a dirty/bent drop or a weak ONT laser |
| Subscriber Ethernet ports | ports named `<name>/g1` (1 GbE), `<name>/x1` (2.5 / 10 GbE); ordinary `ifOperStatus`, `ifSpeed`, rates, errors, MAC | `onts` sums them per ONT as `eth_up/eth_ports`, `in_bps`, `out_bps` |

None of the ONT dBm sensors have limits configured, so `sensors --alerting` never flags them
and no alert rule watches them on any instance. ffh's "10+ Calix ONTs offline" (rule 97) and
"10+ UBNT ONUs offline" (rule 55) are both disabled, and both have `override_query` on: what
would run is a stored procedure (`CALL calix_online_olt_alert(?, 10)` / `CALL ffh_ubnt_olts(?,
10)`) in the LibreNMS database, not the builder the API and UI show (which is a UFiber
`ubntOnusTable` clause on both). Read the `query` field, not `builder`, on any rule whose
`extra.options.override_query` is `on`. Judge light levels against the windows above.

**`<name>` is whatever the operator provisioned as the ONT id**, and it differs per instance:
`iw` uses the numeric ONT id, `ab` uses `sonar_item_<id>` (the Sonar inventory item — the
join key to the billing record), `ffh` uses the lot/street (`Lot_<n>_<n>_<Street>`). Match it
with `onts <olt> --search <fragment>` (or `--ont <name>` for one exact name); to find which OLT holds an ONT, `port-search
<fragment>` searches ifName/ifAlias across the instance and the `device_id` is the OLT.

## What an ONU looks like (Ubiquiti UFiber)

| Data | Where | Values |
|---|---|---|
| Connection state | state sensor `ONU <name> Connection State` (`ubntOnusTable`) | 1 connected, 2 offline |
| Light at the ONU | dbm sensor `ONU <name> RX Power` (group `ONUs RX`) | typical -10 to -27 dBm; the OLT reports **0 for an offline ONU**, which `onts` shows as empty |
| ONU laser | dbm sensor `ONU <name> TX Power` | typical +1 to +5; an unlit ONU reports thousands — garbage the CLI drops |
| OLT summary | count sensor `Number of ONU's`; state `pon1`..`pon8` (`ubntSfpsTable`, 1 up, 2 down); `Temperatures N`, `Fan #N` | |

There is no OLT-side receive level per ONU and no per-ONU port table; PON ports exist as
`pon1`..`pon8` interfaces with no `ifType`. `<name>` is `(<onu-index>) <label>` on ffh
(label = lot/street) and `MBR # <id> - <label>` on ab (an unlabeled ONU shows as its MAC), where the label is often the
**subscriber's name** — treat `onts` output on ab UFiber OLTs as CPNI (read it, don't paste
it). ffh sets RX limits (-35 / -4) on some ONUs; ab sets none.

## What a PON port looks like

AXOS: `1/1/xp1`..`xp8` (XGS-PON, `ifType gpon`, 9.8 Gbit/s) or `1/1/gp1`..`gp8` (GPON,
2.48 Gbit/s), each with a `Status` state sensor and transceiver `Rx Power`, `Tx Power`,
`Temperature`, `Voltage`, `TX Bias` sensors (limits set on temperature and voltage only).
Port `Rx Power` here is the aggregate upstream light, not any one ONT. `olt <device>` lists
them with traffic; a `gp` port at -60 dBm with `status down` is an unused port, not a fault.
UFiber: `pon1`..`pon8` state only, plus `sfp1`/`sfp2` uplinks.

## Reading the numbers

- An ONT with `oper=down`, `ont_rx_dbm` empty and no `olt_rx_dbm` is unlit (never installed,
  or power/fiber gone). On ab about a third of ONTs and ONUs are in this state by design.
- `oper=up` with `ont_rx_dbm` below about -28 or `olt_rx_dbm` below about -29 is a marginal
  drop; compare with neighbors on the same OLT (`onts <olt> --rx-below -27`).
- `olt_rx_dbm` much lower than `ont_rx_dbm` (more than ~8 dB apart) points at the ONT side
  (dirty connector at the ONT, weak laser); both low points at the splitter or feeder.
- `eth_up = 0` on an `oper=up` ONT means the customer's router is off or unplugged, not a
  PON problem. Rates are bits per second from the last poll.
- `lastupdate` is per sensor and moves only when the sensor's value changes; `onts` shows the
  newest of an ONT's rows. On an `oper=up` ONT the light levels drift every poll, so rows
  hours old mean the OLT stopped polling: check `device <olt>` before believing them. On an
  `oper=down` ONT nothing changes after it goes dark, so `lastupdate` is roughly when it went
  down. Split "down since today" from "down since June" before reporting offline ONTs.
  Long-dark ONTs are usually vacant lots, disconnects or removed ONTs, not incidents.

## Per-ONT history from the event log

An ONT going dark or coming back is an eventlog row of type `State` on the OLT
(`State sensor ONT <name> Oper Status has changed from Enabled(1) to Disabled (2)`). The API has
no type filter and an OLT's log is almost all `interface` rows: one busy `iw` OLT wrote about
70,000 rows in 7 days (2026-11-18), so the newest 500 covered 10 minutes and the newest 5,000
(1.5 MB, under a second) about 2.5 hours, with 4 `State` rows among them. So an unbounded read
never reaches back days. Bound both ends instead and size `--limit` to the `total` on stderr:
`eventlog <olt> --start "<from>" --end "<to>" --asc --limit 200000 --type State` returned a full
7 days of the busiest `iw` OLT (about 110,000 rows, 98 of them `State`) in one request of about
6 s (2026-11-18); see *Eventlog windows* in `infowest-instance.md`. For a down ONT the
`lastupdate` that `onts` shows is roughly when it went dark (above); for an up ONT it is only the
last poll. Say how far back the rows you read actually reached.

## What LibreNMS does *not* have

Provisioning, service profiles, ONT serial numbers, MAC/IP behind the ONT, and per-ONT
alarms/history on Calix are calix-smx-api territory; LibreNMS carries the chassis inventory
only (`inventory <olt>` is one row). For FFH's UFiber, uisp-api (`--instance ffh`) also reads
ONU optical power, PON port and parent OLT from UISP; for ab's UFiber OLTs no UISP server is
covered, so LibreNMS is the source for ONU light and state there. Fleet-wide "which ONTs are down everywhere" means one
`onts --down` per OLT (or `/resources/sensors` filtered by `sensor_type` on instances where
that route works). On `ffh` that is the only option, and it takes minutes (see
`ffh-instance.md`, *PON*). Loop over the live OLTs from `devices --os axos --type up --json` and
`devices --os edgeosolt --type up --json`, each a JSON list of device rows. Run `onts <device_id> --json`
on each OLT and keep the stderr summary line (`<olt>: N ONTs, N up, N down`) for the
per-OLT counts.
