---
name: calix-axos-olt
description: >-
  Work directly on Calix AXOS E7 OLTs over the CLI (SSH/serial), NETCONF (830), or SNMP, without
  SMx. Use whenever the user wants AXOS CLI commands or config, "ssh to the OLT", show ont-summary,
  `| display json`/csv output, PON bandwidth/utilization, rmon-session PM bins, NETCONF
  get/edit-config or YANG paths, AXOS SNMP config, OLT RBAC/read-only accounts, the AXOS sandbox, or
  an n8n/Python tool that queries E7s directly. NOT for the SMx REST API or SMx-driven provisioning
  (calix-smx-api), fleet ONT light-level history/alerts (librenms-api).
---

# Calix AXOS OLTs (E7) — direct CLI, NETCONF, SNMP

How to talk to an AXOS E7 directly: what each interface exposes, the commands that matter,
and the traps that bite scripts and operators. Use it for live single-OLT questions, CLI
work, and building on-demand tools that skip the SMx API.

**Provenance.** Unless marked otherwise, everything here was confirmed on the AXOS Sandbox
R26.3.0 (E7-2, XG402 card) with **no data plane**, first with no ranged ONTs and later with
simulated ONTs (`ontsim`). Command syntax, YANG paths, event behavior, and service structure are
solid; optics, counters, and timings come from simulated ONTs, not real plant.
Production OLTs are bigger and may run a different release.

## How to work

1. **Check the release first.** Run `show version` on the target E7 and compare it with
   R26.3 before trusting a path or command. YANG modules, show paths, and SNMP coverage move
   between AXOS releases.
2. **Production E7s are read-only by default.** Config applies the instant a line is entered
   (CLI) or an `edit-config` is sent (NETCONF). There is no candidate, no commit, no confirm
   timer. For anything beyond `show` / `get` / `get-config`, state the scope (OLT, card, PON,
   ONT count) and the blast radius first; the network engineers approve, Claude drafts.
   SMx also manages these boxes, so expect local config to conflict with or be overwritten by
   SMx (general SMx behavior; not tested in the sandbox).
3. **Experiment in the sandbox.** `references/sandbox.md` has the lab VM and its rollback
   snapshot. Try unknown commands and config there, never on a production OLT.
4. **Pick the interface by the data** (table below), and always filter: a broad read on a
   loaded OLT is exactly the load we're trying to avoid.
5. **Keep subscriber data out of outputs.** `subscriber-id`, `description`, and `location`
   on ONT records usually carry account numbers or addresses (CPNI).

## Which interface for which data

| Data | Best source |
|---|---|
| Provisioned ONTs (serial, profile, PON, subscriber-id) | NETCONF `get-config` `/config/system/ont`, or `show running-config ont \| display json` |
| Per-ONT oper-state, optics, BIP/FEC, uptime for a whole PON | `show ont-summary pon <p>` (`\| csv` / `\| display json`) or NETCONF `ont-summary` |
| One ONT deep dive, incl. its provisioned services (VLAN, rates) | `show ont <id> {status,detail,counters}` or NETCONF `/status/system/ont[ont-id]` |
| ONT port status, counters, MAC table | NETCONF `ietf-interfaces:interfaces-state/interface[name='<ont>/<port>']/ont-ethernet` (or `rg`), or `show interface ont-ethernet <ont>/<port>` |
| PON port status, bandwidth admitted vs max, utilization, top-5 users, Rx-power history | NETCONF `interfaces-state/interface[name='<p>']/pon`, or `show interface pon <p> ...` |
| Uplink/PON traffic graphs, ONT light trends over time | SNMP via LibreNMS (librenms-api) |
| Events (ONT arrival/departure, dying-gasp, low Rx) | NETCONF subscription to the `exa-events` stream |
| Binned history (15 min, 1 h, 1 day) | RMON `rmon-session` on the OLT (config change to enable) |

## Where to look

| Topic | File |
|---|---|
| CLI behavior, pipes (`display json/xml/xpath`, `csv`), SSH exec, exec-command safety table | `references/cli-behavior.md` |
| The show commands worth knowing, per-ONT field lists, PON views | `references/show-commands.md` |
| ONT provisioning model, config syntax, auto-created ports, RMON PM sessions | `references/provisioning-and-pm.md` |
| NETCONF capabilities, namespaces, filters, timings, RPCs, notifications | `references/netconf.md` |
| SNMP config, what a walk returns, Calix enterprise tables | `references/snmp.md` |
| Building an n8n/Python poller, Python snippets, `oper` role limits, custom RBAC | `references/automation.md` |
| The lab sandbox VM, rollback, ONT simulation limits | `references/sandbox.md` |

## The facts that bite most often

- **No commit.** Every CLI config line and every NETCONF `edit-config` is live immediately.
  NETCONF is `writable-running` only. Changes stay running-only until
  `copy running-config startup-config`; alarm `running-config-unsaved` stays up until then.
- **A multi-leaf line can partially apply.** `ont 1 profile-id X serial-number Y subscriber-id Z`
  sets the leading leaves, then errors on a later token and leaves the rest unset. After any
  error, re-read the object (`show running-config ont 1`) before retrying.
- **Leaf prompting hangs scripts.** Omit a mandatory key and the CLI asks
  `Value for 'num-back' :` and waits forever. Supply every key; PM reads always need
  `num-back` and `num-show`.
- **`clear` is a command family**, not a screen clear. It wipes counters, PM bins, logs, and
  sessions that other people rely on.
- **ONT serial is the hex part only.** `serial-number 1A0000` plus `vendor-id CXNK`;
  `CXNK1A0000` is rejected. (SMx strips `CXNK` the same way, and leading zeros too:
  `CXNK0012D4F6` is `12D4F6` there, per calix-smx-api.) Whether the OLT matches a zero-padded
  serial is untested; if `0012D4F6` finds nothing, retry as `12D4F6`.
- **Port and PON views live under `ietf-interfaces`, not `/status/interface`.** The CLI renders
  them from `gpon-interface-cli`, which NETCONF doesn't serve, so `| display xpath` points at a
  dead end. The same data is at `interfaces-state/interface[name]` with `gpon-interface-std`
  containers (`ont-ethernet`, `rg`, `pon`) and `bridge-std-ont` for MAC tables.
- **ONT events are not on the default NETCONF stream.** Subscribe to `exa-events`; the default
  stream carries only session and config-change events. `exa-events` supports replay.
- **Never send an unfiltered NETCONF `<get>`**, and never `/status/system/alarm` without a
  sub-filter (560 KB of definitions). A wrong namespace in a subtree filter can fall through
  to a broad read rather than returning empty.
- **No SSH keys.** `ssh authentication-method` is `password` or `keyboard-interactive` only;
  automation needs a dedicated local or RADIUS/TACACS account.
- **The built-in `oper` role is not read-only enough.** It blocks `configure` and
  `edit-config`, but still runs `perform channel-termination` (per help text, not executed, it can move ONTs off a PON),
  `perform estop-recovery`, and the PON rogue-detection override. Pollers need a custom
  `rbac` role (see `references/automation.md`).
- **Paging is on.** 24 lines by default; use `paginate false` or `| nomore` interactively.
  SSH exec without a PTY doesn't page.
- **Auto-provisioning may stand down on first local config.** On a freshly booted sandbox,
  the first manual change coincided with `auto-prov` disabling itself and uplinks gaining
  `role inni`. Inferred, not confirmed; matters if an E7 ever boots fresh and is touched
  locally before SMx picks it up.
