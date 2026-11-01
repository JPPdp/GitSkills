# InfoWest's Kentik instance

Snapshot from the Kentik AI Advisor on 2026-10-09 (Mountain time), then checked with
`kentik.py` the same evening: devices, sample rates, sites, the GTT/Any2 classification quirk,
the mitigation platform and methods, and the policy list are confirmed live. When a session
confirms or corrects an item, update it and its date here rather than re-asserting it.

Orders of magnitude for sanity-checking a query (Friday ~20:30 MDT, 2026-10-09): about 86 Gbps
inbound across external interfaces, of which ~47 IX, ~27 free PNI, ~10 transit; an unfiltered
all-device total reads about 2x that because of double counting (SKILL.md). A result far off
these is more likely a wrong filter or dimension name than a real change.

## Devices

Six flow-sending border routers, all Cisco NCS (IOS-XR), sampling 1:512, BGP enabled:

| Device | Site |
|---|---|
| `d3c-ncs-border1` | D3C (St. George data center) |
| `TDC-NCS-BORDER-1.infowest.net` | TDC (St. George data center) |
| `SLC-NCS-BORDER1.infowest.net` | SLC (Salt Lake City data center) |
| `la2-ncs-border1` | LA2 (Los Angeles PoP) |
| `sjc-ncs-border1` | SJC (San Jose PoP) |
| `den-ncs-border1` | DEN (Denver PoP) |

Names are mixed case, some with the `.infowest.net` suffix and some without; `--device` needs the
exact string, so copy it from `kentik.py devices`.

Two kprobe hosts (`d3ckprobe`, `tdckprobe`) are registered at the St. George data centers
(1:1 sampling) but contributed no flow to a `-d i_device_id` query on 2026-10-09; if they start
reporting, they could add to all-device totals.

Five core routers (`tdc-ncs-core*`, `D3C-NCS-CORE*`, `d3c-ncs-core2`) are **SNMP-only**: no flow,
no site. They never appear in `top` results. Use librenms-api for their interface counters.

## Sites

D3C, TDC and SLC are data centers; LA2, SJC and DEN are connectivity PoPs. Use
`-d i_device_site_name` to split traffic by site.

## Connectivity types in use

Interfaces are classified, so transit vs peering questions can be answered with
`i_src_connect_type_name` / `i_dst_connect_type_name` and the provider with
`i_src_provider_classification` / `i_dst_provider_classification`:

| Type | Providers / examples |
|---|---|
| `transit` | Lumen, NTT, Cogent, Telia, Zayo, GTT |
| `ix` | Any2 (LA2), SJC IX, SLIX, SUPRNet, Equinix |
| `free_pni` | Google, Amazon, Facebook (LA2/SJC), FyberCom (DEN) |
| `embedded_cache` | Netflix and Google Global Cache at D3C |
| `customer` | downstream business customers and sister ISPs (AireBeam, Utah Broadband) |
| `aggregation_interconnect` | DEN LAG to Underline |
| `host`, `other` | loopbacks, out-of-band management |

Known classification quirks (from the Advisor's review):
- One LA2 Facebook PNI is classed `transit` with provider Zayo.
- The DEN Any2 IX port is classed `transit` with provider GTT (confirmed live 2026-10-09:
  it is the only `transit` interface on `den-ncs-border1`, and "GTT" ranked first among
  transit providers by p95). Treat GTT in a transit breakdown as IX traffic.
- Equinix cross-connects to Google at SJC are classed `ix`.

So a "transit only" total can include some peering. When precision matters, also group by
`i_dst_provider_classification` or interface and check the list with
`kentik.py interfaces <device> --external`.

Embedded-cache traffic (Netflix/GGC at D3C) is served from inside the network, so it appears in
total subscriber traffic but not on transit or peering ports. Account for it when comparing
"customer demand" with "upstream usage".

## Alerting and mitigation

Policies that fired in the 30 days before the snapshot: **UDP HIGH BPS** (most frequent, warning
and major), **Top ASN per site shift** (major), **DNS ATTACK** (severe). Also defined: a "V4"
DDoS series (TCP SYN/ACK/RST floods, UDP flood and fragments, ICMP flood, DNS flood, total
volumetric, invalid protocol), amplification/reflection, interface near-capacity and low-bps
policies (in/out), "No flow from device", and agent/device-access checks; 36 policies in all,
several disabled. Get the current list with `kentik.py policies`.

**UDP BADPORTS ATTACK** (severe, static threshold, dst IP key) auto-triggers RTBH.

Mitigation:
- Platform `kentik_blackhole_bgp`: RTBH (blackholes a single /32 by BGP) on every border router
  **except** `den-ncs-border1`. Method `Kentik_RTBH` also notifies Slack (#netops-private).
- Kentik peers iBGP (AS11071) directly with each border, from `208.76.14.223` and
  `2620:129:1:2::1`, as a `route-reflector-client`. Inbound policy `kentik-rtbh-inbound` matches
  community `11071:0` (`AS11071-blackhole-0`), sets `next-hop discard`, local-pref 200 and
  no-export, and drops everything else (border configs, 2026-11-13). The discard is set only by
  that policy on the Kentik session; the border-to-border and RR neighbor-groups are
  `allow-all` / `rr-allow-all`, so a border whose Kentik session carries no blackhole (DEN)
  learns the /32 reflected from the other borders and forwards traffic toward them instead of
  dropping it itself. Confirmed in flow on 2026-11-13: during an RTBH, LA2, TDC, SLC and SJC
  dropped the target (output port 0) while DEN kept forwarding it to D3C, and DEN's Kentik session had received no update in weeks. An attack entering at DEN
  crosses the backbone before a blackhole stops it.
- `address-family ipv4 flowspec` is configured under `router bgp` and on the Kentik neighbor on
  all six borders, with no top-level `flowspec` / `local-install` block and no Flowspec
  `hw-module profile` (configs, 2026-11-13). Whether received rules are programmed without
  `local-install` is unverified.
- An auto mitigation holds the blackhole for about an hour, even when the attack lasts a few
  minutes: the alarm took 30 minutes to clear, auto-stop followed the clear, and the route was
  withdrawn after a further 30-minute grace (2026-11-13).
- In Kentik's mitigation-platform settings, Flowspec is enabled only on `den-ncs-border1`; the configured Flowspec methods are test-named
  rate limits.
- No A10, Radware or Cloudflare scrubbing platforms.

An RTBH mitigation drops all traffic to the target IP, which is usually a customer address: the
customer is offline from the internet for the mitigation's duration. When reporting a
mitigation, name the target and how long it has been active so the NOC can judge whether it
should still be in place.
