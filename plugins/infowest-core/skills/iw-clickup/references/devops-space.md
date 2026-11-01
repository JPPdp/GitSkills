# DevOps Space Reference

---

## DevOps Space

**Space ID:** `26312483`

### WebDev (folder `110153274`)
| List | ID |
|---|---|
| AMS | `182625009` |
| IWAPI | `164138210` |
| Hermes | `158205763` |
| SiteAdmin | `182625013` |
| Misc WebDev | `158386181` |
| Self-Service Portal | `901304909239` |

### IMS Project (folder `90132645999`)
*IMS = InfoWest Management System — main internal platform project.*
| List | ID |
|---|---|
| Brainstorming | `901304686568` |
| API | `901304699793` |
| Webhooks | `901304845207` |
| Frontend | `901304845268` |

### SysAdmin (folder `110153282`)
| List | ID |
|---|---|
| NetSapiens | `158204907` |
| iRedMail | `901304686810` |
| ELK | `164146736` |
| Icinga | `164146673` |
| LibreNMS | `901304685639` |
| Server Maintenance | `158386762` |
| Xen | `158386440` |
| Misc SysAdmin | `900900061103` |

**Work Type field (live, verified Jul 2026)** — Dropdown on the SysAdmin folder, categorizes all server work, especially for security audit trails.

Field ID: `60d953f9-669d-4489-a99e-aea998ecb63d`

| Option | UUID |
|---|---|
| Security Patch | `7bd035ce-ccc4-4f9f-a9bd-3ea0d8ea1405` |
| Routine Update | `2d1e4ff5-9331-452a-88a5-892c24f0a49e` |
| Configuration Change | `7b95a53c-a9b6-4b7d-b301-11cbf3fabfcb` |
| Certificate Renewal | `64666e8c-d104-488f-90e3-0de30a101340` |
| Migration | `0cd26e96-f738-476d-86e1-2639e3cbeeb8` |
| Troubleshooting | `32374156-277e-478f-a28a-6c7c4d36b1eb` |

Set via `custom_fields: [{"id": "60d953f9-...", "value": "<option UUID>"}]` on create/update.

**KEV → remediation linking**: No relationship custom field exists (verified Jul 2026). Use `clickup_add_task_link` to link a KEV alert to its remediation task.

**CVE ID field** on the KEV Alerts list: `64d97e6c-d765-4a1a-91b9-bbff226a9ac7` (short_text, holds the bare CVE number, e.g. `CVE-2026-41940`).

### Security (folder `901318018535`)

Security vulnerability tracking, CISA KEV alert triage, and incident response.

| List | ID | URL |
|---|---|---|
| CISA KEV Alerts | `901326816218` | [link](https://app.clickup.com/14300264/v/l/li/901326816218) |
| Security Incidents | `901326816220` | [link](https://app.clickup.com/14300264/v/l/li/901326816220) |

**CISA KEV Alerts** — Auto-populated via n8n from the [CISA KEV JSON feed](https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json). Each task = one CVE, with the CVE ID in the task name.

Custom statuses:
| Category | Status |
|---|---|
| Not started | `NEW` |
| Active | `UNDER REVIEW` |
| Done | `NOT APPLICABLE` |
| Closed | `RESOLVED` |

Triage workflow: New → Under Review → if not affected, mark Not Applicable → if affected, create a remediation task in Server Maintenance (Work Type = Security Patch), link via `clickup_add_task_link`, close KEV alert as Resolved when remediation is done.

**Security Incidents** — Cybersecurity event tracking per the IR Runbook and Cybersecurity Plan Section 7.7. Severity: SEV-1 (Critical), SEV-2 (High), SEV-3 (Medium), SEV-4 (Low). Keep empty until needed.

Custom statuses:
| Category | Status |
|---|---|
| Not started | `REPORTED` |
| Active | `ACTIVE` |
| Done | `RESOLVED` |
| Closed | `CLOSED` |

Incident workflow: Reported → Active (investigation/containment) → Resolved (threat eliminated, systems restored) → Closed (post-incident review complete, lessons learned documented).

The Resolved/Closed split exists specifically for the post-incident review phase. Incidents stay visible in Done while the team writes up findings, then get closed and archived.

### Space-Level Lists (no folder)
| List | ID |
|---|---|
| Backend Script Projects | `164133215` |
| Requests / Bug Reports | `164137138` |

## Notes
- **Requests / Bug Reports** (`164137138`) in DevOps is for inbound requests to the DevOps team from other departments.
- **Backend Script Projects** (`164133215`) is for standalone automation/scripting work not tied to a specific app.
- **Security folder** is owned by the Director of Network Operations. KEV alerts are auto-fed by n8n (daily ~6am MT). Remediation tasks go in Server Maintenance (SysAdmin folder) with Work Type = Security Patch, not in the Security folder.
- **Server Maintenance** (`158386762`) is the single list for all server work (patching, updates, config changes). The "Work Type" dropdown field categorizes the work. Security patches get linked back to the originating KEV alert via `clickup_add_task_link`.
- The ClickUp MCP connector **cannot create custom fields** (only read them via `clickup_get_custom_fields`). Field creation and status customization must be done in the ClickUp UI.
