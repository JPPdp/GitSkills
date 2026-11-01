# Outage Post-Mortems

Template for blameless post-incident reviews at InfoWest. Focus on learning and improvement, not blame.

## When to Write a Post-Mortem

- Any `Critical - Multi-Area` or `High - Dispatch Now` incident with customer downtime (required)
- Any incident with extended or wide-scope customer downtime, per the Customer Downtime (Hours) field (required)
- Any incident with customer-visible impact >30 minutes (recommended)
- Any incident revealing a systemic issue (recommended)

## Post-Mortem Template

```
POST-MORTEM REPORT
==================

Incident: NOC-####
Date of Incident: [Date]
Post-Mortem Date: [Date]
Severity: [Critical - Multi-Area / High - Dispatch Now / Medium - Next Day / Low - No Impact / Informational]
Author: [Name]
Reviewers: [Names of post-mortem participants]

---

INCIDENT SUMMARY
[2-3 sentences: what happened, how long, who was affected]

DETAILED TIMELINE (all times Mountain Time; label MDT or MST)
| Time | Event |
|------|-------|
| HH:MM | [First indication of issue] |
| HH:MM | [Detection / alert fired] |
| HH:MM | [Response initiated] |
| HH:MM | [Key troubleshooting steps] |
| HH:MM | [Mitigation applied] |
| HH:MM | [Service restored] |
| HH:MM | [Full resolution confirmed] |

ROOT CAUSE ANALYSIS (5 Whys)
1. Why did [the symptom] happen?
   → [Because of X]
2. Why did [X] happen?
   → [Because of Y]
3. Why did [Y] happen?
   → [Because of Z]
4. Why did [Z] happen?
   → [Because of W]
5. Why did [W] happen?
   → [Root cause]

Root cause: [Single sentence summary]

IMPACT METRICS
- Duration: [total time from detection to resolution]
- Time to detect: [time from start of issue to first alert]
- Time to mitigate: [time from first response to mitigation]
- Customers affected: [count]
- Services affected: [list]
- SLA violations: [Yes/No, details]
- Revenue impact: [if quantifiable]

WHAT WENT WELL
- [Thing that worked: fast detection, good runbook, effective communication, etc.]
- [Thing that worked]

WHAT COULD BE IMPROVED
- [Area for improvement: slow escalation, missing monitoring, unclear runbook, etc.]
- [Area for improvement]

ACTION ITEMS
| # | Action | Owner | Priority | Due Date | Status |
|---|--------|-------|----------|----------|--------|
| 1 | [Preventive action] | [Name/Team] | [P1/P2/P3] | [Date] | Open |
| 2 | [Detective action] | [Name/Team] | [P1/P2/P3] | [Date] | Open |
| 3 | [Process improvement] | [Name/Team] | [P1/P2/P3] | [Date] | Open |
```

## Blameless Post-Mortem Principles

1. **Focus on systems, not people**: "The monitoring gap allowed..." not "John failed to..."
2. **Assume good intent**: Everyone was trying to do the right thing with the information they had
3. **Root cause is systemic**: If a person made an error, ask why the system allowed that error
4. **Action items prevent recurrence**: Every finding should map to a concrete action
5. **Share widely**: Post-mortems are learning opportunities for the whole organization

## Guidelines

- Hold the post-mortem meeting within **5 business days** of resolution
- Include representatives from all teams involved
- Publish the written report within **2 business days** of the meeting
- Review open action items in weekly team meetings
- Close the post-mortem formally when all P1 action items are complete
