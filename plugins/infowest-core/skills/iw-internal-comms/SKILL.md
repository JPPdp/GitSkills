---
name: iw-internal-comms
description: >-
  Writes InfoWest and Fiber Fast Homes (FFH) operational docs and comms: SOPs/work instructions,
  NOC incident reports and stakeholder summaries of NOC-#### ClickUp tickets, maintenance
  notifications, outage post-mortems, change requests, 7-7-0 weekly status reports, and customer
  notifications. Use for an "SOP", "work instruction", "procedure", "write a process for",
  "document the steps for", or "top-level details" of an incident, for NOC, Network Engineering,
  DevOps, VoIP Ops, Field Operations, or IT. NOT the brand layer (iw-brand-guidelines) or
  Word/PowerPoint mechanics (iw-docx, iw-pptx).
---

## When to use this skill

Write internal or customer-facing communications and operational documentation for InfoWest using standardized templates:

- **SOPs / Work Instructions** (AS9100-style format with numbered sections)
- NOC incident reports
- Maintenance notifications (internal + customer-facing)
- Outage post-mortems
- Change management requests
- Weekly status reports (7-7-0 format)
- Customer notifications (service advisories, upgrades, billing changes)

## How to use this skill

1. **Identify the communication type** from the request
2. **Load the appropriate reference file**:
   - `references/sop-work-instructions.md` - For SOPs, work instructions, process documentation, or any "write a procedure for..." request
   - `references/noc-incident-reports.md` - For NOC incident documentation and stakeholder summaries built from NOC-#### ClickUp tickets
   - `references/maintenance-notifications.md` - For planned maintenance (internal + customer versions)
   - `references/outage-post-mortems.md` - For post-incident analysis (blameless)
   - `references/change-management.md` - For change requests (Standard/Normal/Emergency)
   - `references/weekly-status-reports.md` - For 7-7-0 weekly updates per team
   - `references/customer-notifications.md` - For customer-facing notices
3. **Follow the template structure** in that file for formatting, tone, required fields, and ISP-specific context
4. **For SOPs as Word docs**: Combine with the `iw-docx` skill for branded output (Lato font, Orient blue headings, Amber accents, InfoWest footer)

## InfoWest Context

- **Company**: InfoWest ("The Internet People"), ISP based in Southern Utah
- **Teams**: NOC (Network Operations Center), Network Engineering, DevOps, VoIP Ops, Field Operations, IT
- **Timezone**: Mountain Time (America/Denver); label times MDT from mid-March to early November, MST otherwise
- **Tone**: Professional but approachable; warm, direct, solution-oriented
- **Audience**: Internal teams, management, and (for customer notifications) residential/business subscribers

## Fiber Fast Homes (FFH) Context

Some staff also handle work for sister company Fiber Fast Homes (both are Boston Omaha Broadband subsidiaries). When a communication is for FFH:

- **Company**: Fiber Fast Homes (FFH), fiber-to-the-home ISP; website www.fiberfasthomes.com
- **Name usage**: "Fiber Fast Homes" in customer-facing text, "FFH" acceptable internally
- **Tone**: Friendly, professional, approachable; emphasis on modern technology and innovation
- **Writing rules**: Be concise; capitalize the "I" in Internet
- **Branded output**: For FFH Word docs or decks, combine with `iw-docx` / `iw-pptx` and use their FFH brand defaults (Montserrat, Light Blue #0FA5D9, Dark Blue #1B262F), not InfoWest branding
- Use the same templates in this skill; swap company name, tone notes, and branding accordingly

## Keywords

SOP, standard operating procedure, work instruction, procedure, process documentation, incident report, maintenance window, post-mortem, change request, weekly status, 7-7-0, customer notification, NOC, outage, service advisory, document the steps, write a process
