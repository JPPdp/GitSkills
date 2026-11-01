# NOC Space Reference

**Space ID:** `90090114484`

The NOC space is split into four sub-organizations. Each has its own Change-Management and Incidents lists. Don't cross-post between orgs.

## Folders and Lists

### NOC-InfoWest (folder `90090311224`)
| List | ID |
|---|---|
| IW-NOC Change-Management | `900900874119` |
| NOC-IW Incidents | `900900568039` |
| IW-IT-Priority-Support | `901305886896` |

### NOC-FiberFastHomes (folder `90090311225`)
| List | ID |
|---|---|
| NOC-FFH Change-Management | `900900805373` |
| NOC-FFH Incidents | `901304470898` |

### NOC-AireBeam (folder `90090311226`)
| List | ID |
|---|---|
| NOC-AB Change-Management | `900900805386` |
| NOC-AB Incidents | `900900805389` |

### NOC-UtahBroadBand (folder `90090311228`)
| List | ID |
|---|---|
| NOC-UBB Change-Management | `900900805391` |
| NOC-UBB Dispatch | `900900805396` |

### Space-Level Lists (no folder)
| List | ID |
|---|---|
| Templates | `901302976092` |
| IW Sites | `901304281843` |

## NOC-IW Incidents — Workflow & Fields

**Task type:** Ticket (not Task) — `custom_item_id` `1003` on task objects.

### Statuses
Confirmed via MCP (folder-level, shared across NOC-InfoWest lists), Jul 2026:
`new` → `planned` → `in progress` → `on hold` → `postmortem` (done) / `rejected` (done) → `complete` (closed)

### Custom Fields (from list view and task detail)

IDs in the table are what `clickup_update_task` takes in `custom_fields: [{"id": …, "value": …}]`; a dropdown's value is the option's UUID, a number's value goes as a string (`"0"`). Fields without an ID listed here haven't been written through the API yet — `clickup_get_custom_fields` on the list gives them.

| Field | Type | Values / Notes |
|---|---|---|
| Severity | Dropdown (REQUIRED) | Field id `7ad51007-f1bc-44b0-a043-4e0a1245ed28`, same field on NOC-AB Incidents. `Critical - Multi-Area` (`eb330e73-c32d-4093-ae7b-90d31af0b86d`), `High - Dispatch Now` (`514b3f95-70a9-4872-b589-c7293bf01d87`), `Medium - Next Day` (`cfd4d635-6911-4387-94a5-cabf16d43d22`), `Low - No Impact` (`2631de45-37b8-49aa-8315-461f07769395`), `Informational` (`b4cc0e66-2da4-44ee-9bac-8294eec2e7d4`; carrier/backbone events where redundancy held — see Customer Downtime). Drives PagerDuty priority on a dispatched ticket — see below |
| Network Scope | Dropdown (single-select) | Field id `dfb06861-a1f9-48d3-93ce-8031a57a3263`. `Distribution - Backhaul or Switch`, `Power Issue (Impacting)`, `Power Issue (Non Impacting)`, `3rd Party Carrier` (`9447abe6-4100-4b86-bfc0-a7eb126a843e`), `Individual Customer`. One value per ticket, so a carrier failure that also drops one customer can't carry both |
| Dispatch Team | Dropdown | Field id `ec11f88c-8859-4683-9028-968b2f557f15`. `NOC` (`367090cc-1eec-4ad1-ac47-eb39ce9544c4`, internal — no page), `NetOps`, `InfraOps-SGU-CDC`, `InfraOps-RCH-BVR`, `InfraOps-OVR`, `IT Priority Support`, `InfraOps-Fiber-SGU`. **Every value but `NOC` pages that team in PagerDuty** — see below |
| Dispatch Team - AB | Dropdown | NOC-AB Incidents only (that list has no plain `Dispatch Team`). Field id `6fcbac9d-fe55-4d1d-ba5d-de6f7edb4ef9`: `NOC` (internal), `NetOps`, `TowerOps` |
| PD STATUS | Dropdown | Field id `d1477063-7ca0-4cfb-a6e8-1242ccb5c515`: `TRIGGERED`, `ACKNOWLEDGED`, `RESOLVED`, `Unacknowledged` (synced from PagerDuty) |
| PD ASSIGNEE | Text | Field id `dc33ef45-bfdd-4ee3-a70a-e5ce94c26731`. Comma-joined assignees and responders who joined, rewritten by the sync on status events |
| PD INCIDENT | Text | Field id `002bfe55-544c-4d8c-a70a-41a94175b242`. PagerDuty incident ID (e.g., `Q2GFVP59L6FU8X`); the sync's correlation key — never edit |
| PD INCIDENT URL | URL | Field id `54b137ff-39f2-4a7d-bbc8-bb01b11e069d` |
| Get PD Analytics | Checkbox | Triggers PD analytics pull |
| Dispatch Time to Resolution | Number | — |
| Site | Labels (multi-select) | Field id `581e7960-010e-4958-b805-11dc936f4f7b`, ~280 options, each `"<PREFIX> <Long Name> (<DOTTED.ALIAS>)"` — e.g. `NHY New Harmony Solar (NHY.NHS)`. Also on the Change-Management list. Often UNSET — see below |
| Region | Dropdown | `CDC`, `SGU`, etc. |
| Customer Downtime (Hours) | Number | Field id `1d45b2df-881f-4b81-b45e-44c295484576`; e.g., 12.5, sent as `"12.5"` |
| Cause of Outage | Text | — |
| Outage Resolution | Text | — |

### Customer Downtime (Hours): only subscriber-facing outage counts

Log hours only when subscribers actually lost service. When backup circuits carried the
traffic — the usual case for backbone and datacenter carrier tickets (Lumen maintenance, a
cut on a redundant 100G) — Customer Downtime is `0` and Severity is `Informational`, however
long the carrier circuit itself was down. Reports that sum this field read it as subscriber
impact, so a carrier ticket carrying its circuit outage duration inflates downtime for the
whole period; when a report's numbers look high, check the 3rd Party Carrier tickets first.

### PagerDuty sync (two n8n workflows)

The PagerDuty link isn't a native ClickUp integration. It's a pair of n8n workflows on
n8n.infowest.com that write as the **InfoWest API** ClickUp user (`32289444`). They cover NOC-IW
Incidents and NOC-AB Incidents. FFH and UBB lists aren't wired in.

**ClickUp → PagerDuty: *NOC-Dispatch*** (`9vr0JO2fTbRHO1TK`). ClickUp Automations on the incident
lists call its webhook when Dispatch Team or Severity changes, and on a PD-status-sync trigger.
- Dispatch Team set to anything but `NOC`, on a ticket with no `PD INCIDENT`: creates a PD incident
  on that team's service and **pages the on-call**. Then writes `PD INCIDENT`, `PD INCIDENT URL` and
  native priority back to the ticket. The PD incident's `incident_key` is the ClickUp task ID.
- Dispatch Team changed on a ticket that already has an incident: reassigns it to the new team's
  escalation policy (pages them). PD incidents can't be reopened, so if the old incident is
  already resolved, the workflow opens a new one and repoints the ticket. That only happens while
  the ticket is open. On a closed ticket it just posts a Slack note.
- Severity changed on a dispatched ticket: updates PD priority and urgency (Critical and High page
  at high urgency; Medium, Low and Informational are low) and ClickUp native priority (Critical 1
  … Low 4, Informational none).
- Dispatch Team `NOC` or empty: the workflow stops before PagerDuty. That's how a ticket stays
  internal.

**PagerDuty → ClickUp: *pagerduty-clickup-sync*** (`L90XhL0h3gmhcIIR`), from a PD webhook:
- Finds the ticket by `incident_key` (= task ID), else by searching `PD INCIDENT` on the list.
- **Creates the ticket if none exists.** Incidents raised in PagerDuty (monitoring, a manual page)
  get a ticket named after the PD title, with Dispatch Team and Severity set from the PD service
  and priority. Before opening a ticket for a PD alert, search `PD INCIDENT` for the incident ID.
- Status events write `PD STATUS` and `PD ASSIGNEE`. Priority changes write Severity and native
  priority; a cleared PD priority clears both. Notes, responder requests and resolutions arrive as
  comments prefixed `[PagerDuty]`, e.g. `[PagerDuty] <on-call name>: Resolution note: Had to swap
  radios out`.

What this means for ClickUp work:
- Writes through the MCP connector or REST trigger the same automations as the UI. Leave Dispatch
  Team at `NOC` or unset unless the user asked to dispatch. Before you change Dispatch Team or
  Severity on an existing ticket, confirm with the user.
- Don't edit `PD INCIDENT`, and don't create a second ticket for an incident that already has one.
  A `PD INCIDENT` value that matches two tickets makes the sync throw, and someone has to clean it
  up by hand.
- `PD STATUS` lags PagerDuty. Check PagerDuty itself when the exact state matters.
- Changes to the team-to-service mapping or the dropdown options have to be made in both
  workflows. Their docs live in the n8n workflows repo (`noc-dispatch/`,
  `pagerduty-clickup-sync/`).

When creating NOC incident tickets, set Severity and Network Scope at minimum. Site is standard.
Set Dispatch Team only when the user means to page someone.

### Filtering or reporting by site

The `Site` field is a **labels** field, so a task's value is an ARRAY — one incident can name
several sites (a regional power event). The API returns the chosen labels inline with a `.label`
string, so joined they read `"SGU Webb Hill (SGU.WBH), CDC Cedar Ridge (CDC.RDG)"`. Match by
**containment, never equality**, and note the parenthesised dotted alias is an exact join key to
the AMS site alias (`sites.alias`, and `site_directory.ams_alias` in the n8n site directory).

**Do not treat the tag as authoritative for "is there a ticket for this site".** In practice it is
frequently left unset: on 2026-09-19 the only open NOC incident for a site read
`Check on "GlennAnna" CAP 3 - Offline` with no `Site` label at all. Two consequences for anything
that scopes tickets by site:

- Fall back to the task title and description, not just the field.
- Titles usually drop the 3-letter town prefix (`GlennAnna`, not `RCH GlennAnna`), so match the
  de-prefixed name too. Do **not** match on the bare 3-letter alias suffix — `EST`, `WST` and `TWR`
  collide constantly in ordinary prose.

There is also a `Sites` **list_relationship** field (`2921a187-35f2-4d54-8501-3c6c700c69a3`) on the
incidents list, pointing at an `IW Sites` list. It is richer but its values need a second fetch;
the labels field is the practical one.

`GET /list/{list_id}/field` returns the whole space's field set (142–154 fields), not just the ones
used on that list — so finding a field there does not mean the list actually uses it.

### FFH and AireBeam lists: no `Site` field, the site list is in a Doc

Everything above about the `Site` labels field is InfoWest-only. On 2026-09-19 a filter for
`Site IS NOT NULL` across NOC-FFH Incidents (`901304470898`) and NOC-AB Incidents (`900900805389`)
returned zero tasks, so scoping sister-company tickets by that field finds nothing. The title
carries the site instead: FFH titles lead with the community name (`Lakeside at Hamlin - Lumen
Circuit Down`, `Whitson Woods - Power Outage`), AireBeam titles with the access-point code
(`ABAP152 - Offline`, `ABAP61-Omni-1 - DFS Hit`), occasionally a named site (`Check A/C at
Eloy.CO`). Match titles, and match AireBeam codes with a boundary — `ABAP1` is a substring of
`ABAP152`.

Each folder keeps its authoritative site list as a ClickUp Doc (read with
`clickup_list_document_pages` then `clickup_get_document_pages` with `content_format: text/md`):

| Folder | Doc | Page | What the site tables give you |
|---|---|---|---|
| NOC-FiberFastHomes | *Repository* `dmd38-41833` | `dmd38-9633` (single page) | **Site WAN Information** (site, state, provider, circuit id, service address), **Management IP's** (site ↔ **Name Prefix**, e.g. `East Quarter` ↔ `VA-CPTL-ETQT`, which is the LibreNMS sysName prefix — see the `librenms-api` skill's `ffh-instance.md`), **Site Power** (address, lat/long, utility). ~38 sites |
| NOC-AireBeam | *Site Repository* `dmd38-33893` | `dmd38-8553` "AireBeam Hosts" | `Group \| Display Name \| Host` for ~1,000 hosts, grouped `Infrastructure\AireBeam\<MARKET>\<SITE>` (markets `AZC`, `ELY`, `FLO`, `GB`, `STN`, `TPH`, `811`; sites are `ABAP<nn>` plus the COs). Last edited 2024-05, so newer ABAP codes seen in LibreNMS may be missing. Sibling pages: Circuits, Power Outages, AireBeam Links |

Both docs also hold **contact tables** — WAN-provider escalation contacts, FFH NetOps staff and
AireBeam call-center staff with personal phone numbers (FFH page; AB page "AireBeam Contacts").
That is personal data: read only the site tables you need, and never copy the contact rows into
a tool, a summary, or a workflow. The Hosts page is ~76 KB, so parse it with a script rather
than reading it inline.

## Notes
- **NOC-IW Incidents** (`900900568039`) = InfoWest network incidents. Task type is **Ticket**, not Task.
- **IW-NOC Change-Management** (`900900874119`) = planned maintenance, change windows for IW network.
- **IW-IT-Priority-Support** (`901305886896`) = escalated/priority IT support for IW.
- IW Sites (`901304281843`) = reference list of InfoWest physical sites.
- The shared NOC ClickUp user (IW NOC, ID `88003350`) is used for automated/system-generated tasks.
- The InfoWest API user (`32289444`) posts PagerDuty sync updates to incident tickets.
