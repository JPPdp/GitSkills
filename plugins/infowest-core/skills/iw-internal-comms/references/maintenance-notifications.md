# Maintenance Notifications

Templates for planned maintenance at InfoWest. Two versions: internal (technical) and customer-facing (simplified).

## Planning Requirements

- **Typically 72 hours' advance notice** (confirm with NetOps leadership) for planned maintenance affecting customers
- **Emergency maintenance** may proceed with shorter notice but requires NetOps leadership approval
- All times in **Mountain Time** (America/Denver); label MDT from mid-March to early November, MST otherwise
- Typical maintenance window: **Tuesday-Thursday, 1:00 AM - 5:00 AM Mountain Time** (confirm with NetOps leadership)

## Internal Maintenance Notification

```
PLANNED MAINTENANCE NOTIFICATION (INTERNAL)
============================================

Maintenance ID: [ClickUp task ID from the IW-NOC Change-Management list]
Date: [Date]
Window: [Start time] - [End time] [MDT|MST]
Duration: [Estimated duration]
Change Request: [ClickUp task link, if separate]

---

DESCRIPTION
[What work is being performed and why]

AFFECTED SYSTEMS
- [System/service 1]
- [System/service 2]

CUSTOMER IMPACT
- Expected impact: [None | Brief interruption | Extended outage]
- Customers affected: [count/segment: residential, business, all, specific area]
- Services affected: [Internet, VoIP, Email, DNS, etc.]

IMPLEMENTATION PLAN
1. [Step 1]
2. [Step 2]
3. [Step 3]

ROLLBACK PLAN
[How to revert if something goes wrong]

CONTACTS
- Lead engineer: [Name] ([phone/extension])
- NOC on-call: [standard NOC number]
- Escalation: [Name/role]
```

## Customer-Facing Maintenance Notification

```
SCHEDULED MAINTENANCE NOTICE
=============================

Dear InfoWest Customer,

We will be performing scheduled maintenance to improve your service.

WHEN: [Day, Month Date, Year], [Start time] - [End time] [MDT|MST]
WHAT: [Brief, non-technical description of the work]
IMPACT: [What the customer may experience, in plain language]

During this window, you may experience [brief interruptions to your internet service / temporary loss of VoIP service / etc.]. We expect the work to be completed by [end time] [MDT|MST].

No action is required on your part. Your service will resume automatically.

If you have questions or experience issues after the maintenance window, please contact us:
- Phone: [support number]
- Email: [support email]
- Online: [support URL]

Thank you for being an InfoWest customer.

InfoWest - The Internet People
```

## Guidelines

- **Internal version**: Technical detail, specific systems, rollback plan
- **Customer version**: Plain language, no jargon, what/when/impact/contact
- **Timing**: Send customer notification typically 72 hours before planned work
- **Follow-up**: Send "maintenance complete" confirmation when finished
