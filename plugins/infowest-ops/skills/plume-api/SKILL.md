---
name: plume-api
description: >-
  Query Fiber Fast Homes' Plume Cloud (Gamma) read-only through a stdlib Python CLI, or build on its REST API: find a customer by Sonar account ID, email, name or pod/gateway serial, then read locations, nodes (online state, health, firmware, channels, backhaul), connected devices, topology, speed test history, App QoE and HomePass service level. Use whenever the user mentions Plume, HomePass, Frontline, Plume pods or SuperPods, OpenSync, or FFH Wi-Fi or mesh status. Bundles the live Swagger spec and plume.py. NOT for Calix routers (calix-cloud-api) or ONTs (calix-smx-api).
---

# Plume Cloud API (Fiber Fast Homes)

Plume Cloud is the controller behind FFH's Plume Wi-Fi: the gateway pod (router mode) and
extender pods at each home, their clients, Wi-Fi health and QoE, and the HomePass
subscription (FFH is on HomePass, not WorkPass or Uprise). Frontline is Plume's support UI on top of it. The REST API lives at
`https://piranha-gamma.prod.us-west-2.aws.plumenet.io/api` (FFH is on the Gamma cloud,
us-west-2).

All paths below are relative to this skill's directory unless they look like API routes.

## What's bundled

- **`scripts/plume.py`**: stdlib-only CLI. It mints and caches the bearer token, runs GETs
  freely, and requires `--yes` for writes. It masks PSKs, passwords, tokens and keys in output
  (including the backhaul `wpaKey` and each item of an `encryptionKeys` list).
  Commands: `instances`, `token`, `find`, `summary`, `get/post/put/patch/delete`, `spec`.
- **`references/endpoints-cheatsheet.md`**: the live-verified calls with real response
  fields. Start here.
- **`references/overview.md`**: auth and credential setup, rate limits, error codes, the
  Panorama reports API, and gotchas.
- **`references/path-index.md`** (generated): all 840 operations, one line each, by tag.
- **`references/specs/plume-gamma-customer.json`**: the live Swagger 2.0 spec (Plume Cloud
  1.166.0). It came from behind Plume's partner login, so keep it in this private repo only.

## Instance and credentials

| Slug | Org | Credentials |
|------|-----|-------------|
| `ffh` | Fiber Fast Homes, Gamma | `PLUME_FFH_TOKEN_URL`, `PLUME_FFH_AUTH_HEADER`, `PLUME_FFH_SCOPE` |

Credentials live in `~/.config/infowest/.env`; never ask for them in chat. `PLUME_FFH_API_HOST`
can override the built-in host. Run `plume.py instances` first: it shows whether credentials
are set (never the values). `references/overview.md` explains how to generate them in the Plume
Portal. Every answer comes from FFH: say so.

## Workflow

1. **Find the customer.**
   - **From a Sonar account**, in this order, and confirm any hit by name or address
     against Sonar:
     1. `find --account <FFH Sonar ID>`. 1,770 of 3,905 Plume customers (45%) carry the
        Sonar ID after a verified backfill on 2026-11-10. The rest still have Plume's default
        UUID or a number that needs review.
     2. `find --email <email>` with the Sonar account's contact emails.
     3. `find --name <name>` (add `--partial` for a prefix match). Plume's name can be a
        secondary Sonar contact, such as the Account Manager, not the primary.

     Sonar's equipment doesn't list Plume pods or serials (only the Calix ONT); Plume shows
     there only as a service line such as "Plume 5 Router Rental".
   - From a pod or gateway serial: `find --serial <serial>`. It returns `customerId` and
     `locationId`, or only inventory data if the node isn't claimed.
   - **Node `connectionState: "unavailable"`** means the pod is claimed but has never
     reached Plume's cloud, or is pre-provisioned or suspended (Plume Support, 2026-11-11).
     Treat it as offline.
2. **`summary <customerId>`**: each location's service level and every node's
   `connectionState`, health score, model, mode, backhaul, firmware and client count.
3. **Dig in** with `get`: devices, topology (`forceGraph`), speed tests, QoE. The cheat sheet
   has the paths and fields for each. App QoE is not enabled for FFH (Plume Support confirmed
   2026-11-24), so it comes back empty until Plume turns it on.
4. **Answer** with the customer ID, the node serial and the time the data is from.

```bash
python3 scripts/plume.py instances
python3 scripts/plume.py token
python3 scripts/plume.py find --email someone@example.com
python3 scripts/plume.py find --serial AB1CD23456
python3 scripts/plume.py summary <customerId>
python3 scripts/plume.py get /Customers/<customerId>/locations/<locationId>/devices
```

## Rules

- **Read-only unless the user asks.** The M2M credential is `partnerIdAdmin`, which has full
  read/write access to every FFH customer, including reboot, SSID and PSK changes, unclaiming
  nodes and deleting customers. Plume has no read-only M2M role and no IP restriction on
  M2M credentials (confirmed by Plume Support 2026-11-11; both are on Plume's roadmap as of
  2026-11-19), so the CLI is the guard:
  - Anything but GET needs `--yes`. The only exception is a short allowlist of POSTs that
    only return stats (`READ_ONLY_POSTS`), matched in full against the path actually sent.
    Paths with `#`, `..` or an encoded `.`/`/` (`%2e`, `%2f`) are refused outright, since a
    `#` fragment is dropped before sending and would let the checked path differ.
  - Before any write, state the customer, location and node, what the call does and how many
    homes it affects, then wait for confirmation.
  - Unclaim, location delete and customer delete free Plume licenses and take the home
    offline. A customer delete also starts a GDPR erase. Never run them without an explicit
    request.
- **One customer at a time.** Don't sweep every customer:
  - The WAF blocks an IP for the rest of the 5-minute window after 2000 calls (HTTP 403 with
    an HTML body). The limit is per source IP, so every tool behind the same IP shares it.
    The CLI spaces calls 0.2 s apart.
  - Customer create, login, exists and reset are limited to 50 calls a minute.
  - For fleet-wide numbers, use the Panorama reports (`references/overview.md`). For a full
    customer list or count, Plume recommends the Partner Portal CSV export.
- **Don't build on `/gateway/*` paths.** Plume says they're internal routes, not partner
  endpoints. Use the `/Customers/...` and `/partners/...` paths.
- **One claim-type write per customer.** Claim, unclaim, delete location and delete customer
  can't overlap for the same customer; a second one in flight gets a 429.
- **Customer data.** Results carry names, emails, client hostnames, MACs and IPs. Keep them
  out of files, commits and other tools unless the user asks, and never put them in skill
  examples. PSKs are masked; pass `--show-secrets` only when the user needs the real
  Wi-Fi password.
