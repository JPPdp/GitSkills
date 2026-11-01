# NOC Incident Reports

Template for documenting network incidents at InfoWest.

## The incident record is the ClickUp ticket

InfoWest keeps no separate incident register and no Sev1–Sev4 scale. Every network incident is a
**Ticket** in the NOC-IW Incidents list of the NOC ClickUp space (FFH and AireBeam incidents live in their own NOC-FFH and NOC-AB Incidents lists; see `noc-space.md` for IDs and don't source one org's report from another's list), with a custom ID of the form
`NOC-####` (for example `NOC-5792`), and the facts of the incident live in that ticket's custom
fields. A report or summary pulls from those fields; it does not invent its own IDs or severity
levels. List IDs, statuses, field types and dropdown values are documented in the
`iw-clickup` skill (`references/noc-space.md`) — read that for the authoritative field model.
The fields a report draws on:

| Ticket field | What it gives the report |
|---|---|
| Severity | `Critical - Multi-Area`, `High - Dispatch Now`, `Medium - Next Day`, `Low - No Impact`, or `Informational` |
| Network Scope | Single-select: `Distribution - Backhaul or Switch`, `3rd Party Carrier`, `Power Issue (Impacting)` / `(Non Impacting)`, `Individual Customer` |
| Customer Downtime (Hours) | Hours customers actually lost service — not how long the circuit or device was down |
| Site, Region | Site labels (`<PREFIX> <Long Name> (<ALIAS>)`) and region (`SGU`, `CDC`, …). Site is often unset; fall back to the ticket title |
| Cause of Outage, Outage Resolution | Free text; the raw material for the root cause and resolution sections |
| PD STATUS, PD ASSIGNEE, PD INCIDENT | Synced from PagerDuty: who handled it and the PagerDuty reference |
| Status | `new` → `planned` → `in progress` → `on hold` → `postmortem` / `rejected` → `complete` |

Timeline events come from the ticket's creation time, status changes, comments and the PagerDuty
resolution notes. ClickUp returns epoch milliseconds; convert to Mountain Time (America/Denver)
before quoting them.

### Redundancy held means no customer impact

Severity and Customer Downtime record whether anyone was affected. When a backbone, datacenter or
carrier circuit went down but redundancy carried the traffic, Customer Downtime (Hours) is **0**
and Severity is **Informational** — the hours the circuit itself was out do not belong in that
field. A stakeholder summary of such a ticket says so
plainly: "no customer impact, backups carried traffic." If a ticket logs downtime on an incident
where redundancy held, flag the discrepancy rather than repeating the number.

## Incident Report Template

```
INCIDENT REPORT
===============

Incident: NOC-#### — [ticket title]
Date: [Date] (Mountain Time)
Severity: [Severity from ticket]
Network Scope: [Network Scope from ticket]
Status: [ticket status]
PagerDuty: [PD INCIDENT, if set]
Author: [Name], NOC

---

SUMMARY
[1-2 sentence description of what happened]

IMPACT
- Customer downtime: [Customer Downtime (Hours) from ticket; "0 — redundancy held" when it applies]
- Customers affected: [count or estimate]
- Services affected: [list: Internet, VoIP, Email, DNS, etc.]
- SLA impact: [Yes/No, details if yes]
- Site / Region: [from ticket; from the title if Site is unset]

TIMELINE (all times Mountain Time; label MDT or MST)
- [HH:MM] - [Event: alarm triggered, issue detected, etc.]
- [HH:MM] - [Event: escalation, troubleshooting step, etc.]
- [HH:MM] - [Event: resolution applied, service restored, etc.]

ROOT CAUSE
[Expand on Cause of Outage. Be specific: hardware failure, config error, upstream provider issue, power event, etc.]

RESOLUTION
[Expand on Outage Resolution. Include specific actions taken.]

ACTION ITEMS
| # | Action | Owner | Due Date | Status |
|---|--------|-------|----------|--------|
| 1 | [Action item] | [Name/Team] | [Date] | [Open/Done] |
| 2 | [Action item] | [Name/Team] | [Date] | [Open/Done] |
```

## Stakeholder summary

When the ask is a message for someone who needs only the top-level details (management, sales, a
sister company), not the full report:

- One short paragraph per ticket, linked as `[NOC-####](ticket url)`, led by customer impact: who
  was affected, for how long, and whether redundancy held.
- Give the cause in one plain sentence ("a Lumen fiber cut", "a power maintenance at the upstream
  site"), or say the carrier gave none.
- Drop circuit IDs, carrier ticket numbers, light levels and device names; those belong in the
  ticket and the full report.

## Guidelines

- **Be specific**: "Example-Router-01 (hypothetical) lost its BGP session to peer 192.0.2.1" not "router had issues"
- **Timestamps in Mountain Time**: label MDT (mid-March to early November) or MST; always note the timezone
- **Quantify impact**: Number of customers, duration of outage, services affected
- **Root cause**: If unknown at time of report, say "Under investigation" and update later
- **Action items**: Every `Critical - Multi-Area` or `High - Dispatch Now` incident must have at least one action item with an owner
