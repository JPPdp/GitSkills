# Building tools against E7s (n8n, Python)

Goal: on-demand reads straight from the OLT without hammering the SMx API. Validate timings on
one production OLT first; the sandbox's timings come from simulated ONTs, not real plant.

## Design

| Need | Use | Why |
|---|---|---|
| "Show me this PON / this ONT now" | NETCONF `<get>` with a tight filter (`ont-summary/pon[...]`, `ont[ont-id]/detail`) | 0.1-0.3 s, structured, one session serves many gets |
| PON bandwidth, utilization, top users, Rx history | NETCONF `interfaces-state/interface[name='<p>']/pon/<container>`, or SSH exec `show interface pon <p> <view> \| display json` | Same data; NETCONF on a held session is faster |
| Provisioned inventory (serial ↔ subscriber-id ↔ PON) | NETCONF `get-config /config/system/ont`, cached | Changes only on provisioning |
| Port traffic, ONT light trends | LibreNMS (librenms-api) | Already polled |
| Alarms, ONT arrival/departure | NETCONF subscription to the `exa-events` stream (not the default) | Push, no polling, replay after reconnect |
| Last N × 15 min | RMON bins read on demand | One read returns N bins |

n8n: the **SSH node** runs `show ... | display json` and a Code node parses stdout; no extra
dependencies. NETCONF needs a small Python helper (Execute Command step, or a tiny HTTP service
n8n calls).

## Production safety

**Scope / blast radius:** every production E7. A tool built on this must be read-only by
construction, not by convention.

| Rule | Reason |
|---|---|
| Dedicated account, never admin; ideally a custom `rbac` role limited to `show` | `edit-config` and CLI config apply instantly; an admin-role bug changes live subscriber config |
| Allow only `get`, `get-config`, `get-schema`, `create-subscription`, and `show` | `clear` wipes shared counters; `perform` drops customers |
| Always filter NETCONF reads | Unfiltered reads walk the whole operational tree |
| Never read `/status/system/alarm` or `ietf-interfaces:interfaces-state` unfiltered; name-keyed `interface[name]` reads are fine | Seconds and hundreds of KB even on an empty sandbox |
| One in-flight request per OLT, a few per second at most | The control plane is one controller card on many chassis |
| Reuse one NETCONF session per OLT for a burst | The SSH handshake dominates cost |
| Supply every key leaf in CLI commands | Leaf prompting blocks forever |
| Enabling SNMP, RMON sessions, or IPFIX is a config change | Needs change control; RMON per ONT costs memory/CPU |

## What the built-in `oper` role allows (sandbox-tested)

| Action | Result |
|---|---|
| NETCONF `get-config` / filtered `get` | Allowed |
| NETCONF `edit-config` | Denied (`access-denied`) |
| CLI `configure` | Not available |
| CLI `clear` | Only `clear debug` |
| CLI `show ...` with `\| display json`, `\| csv` | Allowed |
| `perform channel-partition`, `perform channel-termination` (per help text, not executed: can move ONTs off a PON), `perform estop-recovery`, `perform interface pon` (rogue-detection override), `ont-ua` ping | **Still allowed** |
| `redundancy`, `upgrade`, `tcpdump`, `customer-support`, `start`/`stop`, `install`/`uninstall`, `send` | Still listed (not individually tested) |

So `oper` is not a safe automation role. Build a custom role under `rbac` (`show rbac-status`;
RPC `rbac-apply-aaa`) that permits only `show` plus NETCONF `get`/`get-config`, or enforce
read-only command authorization in RADIUS/TACACS. Not yet built or tested; prove it in the
sandbox first, and confirm an `edit-config` and a `perform` are both rejected before trusting it.

## Python snippets

`pip install ncclient` inside a venv (pulls in paramiko and lxml; PEP 668 distros refuse system-wide pip). Credentials from the environment
(`AXOS_HOST`, `AXOS_USER`, `AXOS_PASS`); never hardcode them.

SSH exec, one CLI command:

```python
import json, os
import paramiko

def axos_exec(cmd: str) -> str:
    """Run one AXOS show command over SSH exec and return stdout."""
    c = paramiko.SSHClient()
    c.load_system_host_keys()  # add the OLT first: ssh once or ssh-keyscan >> ~/.ssh/known_hosts
    c.set_missing_host_key_policy(paramiko.RejectPolicy())
    c.connect(os.environ["AXOS_HOST"], username=os.environ["AXOS_USER"],
              password=os.environ["AXOS_PASS"], look_for_keys=False, allow_agent=False, timeout=30)
    try:
        _, out, _ = c.exec_command(cmd, timeout=120)
        return out.read().decode()
    finally:
        c.close()

rows = json.loads(axos_exec("show ont-summary pon 1/1/xp1 | display json"))
```

`look_for_keys=False, allow_agent=False` matters: AXOS offers no key auth, and paramiko trying
local keys first can burn auth attempts.

NETCONF filtered get:

```python
import os
from ncclient import manager

FLT = """<status xmlns="http://www.calix.com/ns/exa/base"><system>
  <ont-summary xmlns="http://www.calix.com/ns/exa/gpon-interface-base">
    <pon><pon-interface>1/1/xp1</pon-interface></pon>
  </ont-summary></system></status>"""

with manager.connect(host=os.environ["AXOS_HOST"], port=830,
                     username=os.environ["AXOS_USER"], password=os.environ["AXOS_PASS"],
                     hostkey_verify=True, allow_agent=False, look_for_keys=False,
                     timeout=120) as m:
    reply = m.get(filter=("subtree", FLT))
    print(reply.xml)
```

Use `m.get_config(source="running", filter=(...))` for `/config` paths. For events, use
`m.create_subscription(stream_name="exa-events")` (add `start_time="<ISO-8601>"` to replay after a
reconnect) plus `m.take_notification(timeout=...)`. The default stream has no ONT or alarm events.

## First test on a production OLT (read-only)

1. `show version`: compare release against R26.3.
2. Time `get-config /config/system/ont` and `get ont-summary/pon[x]` on the busiest PON.
3. Time SSH exec `show ont-summary card 1/1 | display json`.
4. Confirm the automation account's role rejects `edit-config` before trusting it.
