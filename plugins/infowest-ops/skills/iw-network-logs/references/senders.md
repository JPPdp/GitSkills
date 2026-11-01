# Who sends to logs-infowest.syslog-default

One hour on 2026-12-04, classified by message shape (counts move; the proportions are what
matter). Read this before a fleet-wide query, to know what to filter out.

| Kind | Hosts | Messages/hour | How to recognize it |
|---|---|---|---|
| Ubiquiti radios and switches | ~500 | ~2.3M | `process.name.keyword` `ustatsd`, `udapi-bridge`, `hostapd`, `mcad`; many log in UTC (see below) |
| MikroTik firewall/NAT logging | 2 | ~1.2M | `firewall,info srcnat: in:... out:...` with src MAC and IP:port pairs |
| Cisco ASA | 3 | ~0.7M | `%ASA-<sev>-<id>:` (translations, ACL denies, teardowns) |
| Mail servers | 4 | ~0.3M | `process.name.keyword` containing `postfix` or `dovecot` |
| Cisco IOS-XR (NCS540/5700, ASR9k) | ~100 | ~1.3K | `RP/0/RP0/CPU0:` or `LC/0/0/CPU0:` then `%FAC-SUB-<sev>-NAME :` |
| Cisco IOS / IOS-XE (ASR920, ASR901, 2960) | ~200 | ~1K | `<seq>: <date> MST: %FAC-<sev>-NAME:` |
| Everything else | ~1,400 | ~0.6M | kernel, audit, Linux daemons, other vendors |

The routers are about 0.05% of the volume. Any fleet-wide question about routers should
filter on the Cisco tag (`netlogs.py cisco`) or a host first; a bare `STATS ... BY host`
over a day scans 80M+ rows.

## Clock problems

`netlogs.py skew` lists senders stamped ahead of now. Most are Ubiquiti devices logging in
UTC (exactly 7.0 hours ahead in MST), several of which also loop on `ustatsd` "Too many open
files (24)", which is worth a firmware or reboot ticket of its own. A handful of devices have
wrong dates altogether. Fixing the device's timezone or NTP fixes its timestamps going
forward; existing records keep the wrong time.

## Customer data

The MikroTik NAT, ASA and mail logs identify subscribers (IPs, MACs, email addresses).
Don't export them or quote them outside InfoWest tools; for "who had this public IP at this
time", the CGNAT log stream (`logs-infowest.netelastic-natlog`) is the source, and that is
a legal-process question, not a network one.
