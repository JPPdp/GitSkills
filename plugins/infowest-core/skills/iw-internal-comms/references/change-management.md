# Change Management

Template for change requests at InfoWest. All changes to production systems require documentation.

## Change Types

| Type | Definition | Approval | Lead Time |
|------|-----------|----------|-----------|
| **Standard** | Pre-approved, low-risk, routine | Auto-approved | None required |
| **Normal** | Planned change, moderate risk | Change review | Typically 72 hours |
| **Emergency** | Urgent fix for active incident | Post-approval | Immediate |

### Standard Changes (Examples)
- Firmware updates on CPE (customer premises equipment)
- DNS record additions/modifications
- Firewall rule additions for known services
- Scheduled certificate renewals
- Adding new monitoring targets

### Normal Changes (Examples)
- Router/switch configuration changes on core network
- BGP peering changes
- VLAN modifications
- Server OS upgrades
- New service deployments

### Emergency Changes (Examples)
- Hotfix for active outage
- Security vulnerability patching (critical/high)
- Emergency routing changes

## Change Request Template

```
CHANGE REQUEST
==============

Change ID: [ClickUp task ID from the IW-NOC Change-Management list]
Date Submitted: [Date]
Requested By: [Name], [Team]
Change Type: [Standard | Normal | Emergency]

---

DESCRIPTION
[What is being changed and why. Be specific about the systems involved.]

JUSTIFICATION
[Business or technical reason for the change]

RISK ASSESSMENT
- Risk Level: [High | Medium | Low]
- Risk Factors: [What could go wrong]
- Mitigation: [How risk is being reduced]

AFFECTED SYSTEMS
- [System 1]: [specific device, service, or component]
- [System 2]: [specific device, service, or component]

CUSTOMER IMPACT
- Expected: [None | Brief interruption | Extended outage]
- Affected customers: [count/segment]
- Notification required: [Yes/No]

IMPLEMENTATION PLAN
1. [Pre-change: backups, notifications, etc.]
2. [Step 1 of change]
3. [Step 2 of change]
4. [Verification steps]

ROLLBACK PLAN
1. [Step to revert change]
2. [Verification that rollback succeeded]
3. [Time estimate for rollback]

TESTING
- [How the change was tested before production: lab, staging, etc.]
- [What will be verified after implementation]

SCHEDULE
- Proposed date/time: [Date, Time MDT|MST]
- Duration: [Estimated time]
- Maintenance window required: [Yes/No]

APPROVAL
| Role | Name | Date | Decision |
|------|------|------|----------|
| Requestor | [Name] | [Date] | Submitted |
| Technical Lead | [Name] | [Date] | [Approved/Rejected] |
| Manager | [Name] | [Date] | [Approved/Rejected] |
```

## Guidelines

- **All Normal changes**: Typically submit 72 hours before planned implementation
- **Emergency changes**: Document retroactively within 24 hours
- **Failed changes**: Create incident report if customer-impacting; always document lessons learned
- **Change freeze**: No Normal changes during holidays or major events without approval from NetOps leadership (confirm the current freeze policy)
