---
name: iw-ap-outage-triage
description: >-
  Runbook for one InfoWest wireless AP, sector or tower radio that dropped offline: scope it (one
  device or the whole site), date it, find its upstream router port and pseudowire, tell power
  loss from a hang or fiber fault, see who is already on it, and confirm recovery (SMs back, BNG
  sessions up). Use when someone reports an AP down, asks "is X related to the Y outage", "when
  did it go down", "is it back", even without naming tools. Chains icinga-api, iw-network-logs,
  librenms-api, ams-db. NOT for one customer's radio or a fleet what's-down list
  (icinga-api).
---

# AP outage triage

An AP outage report is usually one line in Slack ("AP01 is inaccessible and my customer is
offline"). Answering it well means crossing five systems in an order where each answer narrows
the next question. This runbook is that order. Every step runs on its own skill's CLI; read
that skill for syntax, and use this one for what to ask and how the clues fit together.

Everything here reads. Router port changes, reboots, pseudowire cleanup and Icinga acks are
production changes: give the user the commands and the blast radius, don't run them.

## 1. Scope: one device or the site?

Find the device in Icinga by its management IP (the Slack report or a cnMaestro/AMS screenshot
usually has it). `icinga.py host` matches names, so look it up by address:

```bash
python3 <icinga-api>/scripts/icinga.py raw objects/hosts \
  --data '{"filter":"host.address == a","filter_vars":{"a":"192.0.2.41"},"attrs":["name","display_name","state","last_state_change","last_hard_state_change","vars"]}'
```

Then list every host at the same site (`hosts --site-id <vars.site_id>`, or `hosts --match
"<name prefix>*"`). That one listing decides the path:

- **Only this device is down** and the site's router, switch, UPS and backhauls are up: it is
  the device, its cable/optic, or its switch port. Continue below.
- **The site's router or backhaul is down too**: it is power or transport, not the AP. Check
  UPS/PDU hosts, the backhaul radios, and utility outage maps (Rocky Mountain Power); this runbook's later steps
  don't apply.
- **Several sites at once**: a regional power or core event. Start from icinga-api `problems`.

## 2. Date it, in every system's clock

Get one minute-accurate time; later steps match events to it.

- Icinga: `last_state_change` (first failed check, soft) and `last_hard_state_change` (when the
  page went out). Epoch seconds; convert to Mountain. Both move again when the host recovers, so
  once it is back UP they date the recovery; take the down time from syslog and traps instead.
- The device's own syslog (iw-network-logs `netlogs.py host <ip> --hours 3`, **without
  `--quiet`**): Cambium APs log an NTP "Clock Updated" line every ~5 minutes, so the last line
  dates the silence to within 5 minutes. `--quiet` hides those ticks and makes the last line
  look 10+ minutes early.
- Clocks differ: Icinga is epoch, syslog `@timestamp` is the device's clock read as Mountain,
  traps are UTC, LibreNMS eventlog is Mountain, Cisco syslog lines carry their own zone in the
  text. Convert before lining events up.

Also read the last lines before the silence. A software fault, upgrade or operator reboot
usually logs a reason or a login first; nothing unusual, then silence, means the device lost
power or hung.

## 3. Find the upstream port, and what rides on it

The device's uplink is a port on the site's access router (ASR 920 / NCS 540) or its Netonix.
Interface descriptions carry the device IP, so:

```bash
python3 <librenms-api>/scripts/librenms.py ports <router-ip> --search <device-ip>
python3 <librenms-api>/scripts/librenms.py config <router-ip> --grep '<device-ip>|xconnect' -C 3
```

The config shows the port and its service instances: the bridged VLANs (BDIs) and, on most
APs, an `xconnect` pseudowire carrying subscriber traffic toward the BNG. Then read the router's
side of the outage (iw-network-logs `netlogs.py host <router-ip> --hours 3` and `traps.py host
<router-ip> --hours 3`, which lists each trap type with its first and last time): the port going
down (`%LINK-3-UPDOWN` on IOS-XE, `LINEPROTO-5-UPDOWN` on IOS-XR), its BDIs following, and a
`cpwVcDown` trap for the pseudowire, all within a second of the device going silent. iw-cisco-routers
`mpls_verify.py` confirms the pseudowire's state and its far end without SSH.

## 4. Power, hang, or fiber?

A device that stopped logging mid-stream looks the same whether it lost power or hung. On a
fiber uplink, the router's optic settles it:

```bash
python3 <librenms-api>/scripts/librenms.py sensors <router-ip> --class dbm
```

Read the `port` column for the device's port. It is empty on IOS-XR (NCS 540), where the
sensor description names the interface instead, and on a copper/SFP combo port running copper,
where the optic's reading says nothing about the link.

- **Rx still at its usual level** (say -4 dBm, unchanged since before the outage): the device's
  laser is lit, so it has power. With the link down, it is a hang, the router-to-device strand,
  or the device's SFP receiver. Power-cycle the device first; if it stays down, take a light
  reading at the device end.
- **Rx near -40 dBm**: no light from the device. Power, its SFP, or the fiber.

A steady optic keeps an old `lastupdate` while still being polled, so check that the router's
`last_polled` (`device <router-ip> --json`) is after the drop before trusting the reading. Don't
compare the two raw: `last_polled` is UTC, `lastupdate` server local time.

CBRS APs: a lost grant or a SAS/Domain Proxy problem logs `CBRS;` lines and stops transmitting
to SMs, but the AP keeps answering ping. 100% packet loss on the AP itself is not a CBRS issue.
The AP's routine CBRS lines ("Sent device information to Domain Proxy", "Reusing existing grant")
are normal.

## 5. Is someone already working it?

Before recommending a port bounce or a dispatch, look for hands already on it:

- Router syslog: `%LINK-5-CHANGED ... administratively down` then up (a port bounce) and
  `%SYS-5-CONFIG_I: Configured from console by <user> on vty0 (<addr>)`, which marks a config
  change. Don't read `ciscoConfigManEvent` traps as changes: nearly all of them are the hourly
  Oxidized backup reading the config.
- Icinga acks and comments (`comments --host <name>`), and the Slack thread itself.

Name who and when in the answer, so nobody repeats a step.

## 6. Confirm recovery

"It's back" has four layers; check each:

1. **Reachable**: Icinga host UP, and `check_cambium_ap_assoc` OK (it reads "N of M active SUs").
2. **SMs re-registered**: the AP's syslog `sm_register` count since it booted (`netlogs.py grep
   'sm_register' <ap-ip> --hours <since boot>`), against the SM count before the outage. Not
   `host --quiet`, which hides `sm_register`, and not a plain `host` listing, which stops at 50
   lines.
3. **Traffic flowing**: LibreNMS `ports <device-ip>` (and the switch port feeding it).
   `ifInOctets_rate`/`ifOutOctets_rate` are bytes per second; multiply by 8. Tens of Mbps toward
   subscribers is real use, not PPPoE/DHCP discovery.
4. **BNG sessions back**: ams-db's "Who's online on an AP or tower" query (in the
   `infowest-dev` pack). Only sessions whose `TIME_STAMP` is after the recovery prove a
   subscriber came back; DHCP sessions can survive a layer-2 outage on the BNG. Its
   active-service-with-no-session count is the follow-up list.

## 7. When the device came back on a different path

A fix in the field is often a re-home: the AP moved from its own fiber port to a copper port on
the site switch. Then:

- The old port's service instance and pseudowire stay configured and down. That leaves a
  pseudowire alarm that never clears and a port description that is now wrong; both mislead the
  next outage. Recommend updating the description and shutting or removing the old service
  instance (production change: commands only).
- LibreNMS's `config` is the last Oxidized backup (hourly) and may predate the field change. A
  `%SYS-5-CONFIG_I` line later than that backup means the live config differs; ask the user for
  `show run interface` on the new uplink rather than trusting the backup.
- The new uplink is shared with everything else on that switch; note it so the fiber repair gets
  scheduled.

## 8. The write-up

Lead with whether it is back and what is still open. Then a short timeline in Mountain time
(silence, link down, page, interventions, recovery), the evidence for power vs hang vs fiber,
and the next physical step for the tech (power-cycle, light reading at the device end, swap SFP).
Keep subscriber identifiers (usernames, SM MACs) out of channel posts; counts are enough.
