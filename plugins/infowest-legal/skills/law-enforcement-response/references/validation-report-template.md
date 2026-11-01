# Validation Report Template

Use this template when producing a written validation report for a CTO, legal counsel, or anyone else who needs to review the work before responding. Required for high-stakes requests (CSAM, terrorism, anything that escalates). Optional but useful for routine requests when the requester asks for documentation.

Format the report as an InfoWest-branded `.docx` for distribution. Use the `iw-docx` skill for branding.

---

## Template Structure

```markdown
# Subpoena Validation Report
**[Document type and number] / Case [case number]**

**Prepared by:** [name, title]
**Date:** [date]
**Distribution:** [who is receiving this]

## Document Summary

| Field | Value |
|---|---|
| Document Type | [e.g., Federal administrative subpoena (FD-1035)] |
| Statutory Authority | [e.g., 18 U.S.C. § 3486] |
| Subpoena Number | [number] |
| Case Number | [number] |
| Issuing Agency | [agency, field office] |
| Authorizing Official | [name, title] |
| Serving Agent | [name, title] |
| Agent Email | [email] |
| Date Issued | [date] |
| Date Received | [date] |
| Compliance Deadline | [date, time, timezone] |
| Target Identifier | [IP, account, phone, etc.] |
| Date Range Requested | [start through end, timezone] |
| Scope | [brief summary of what was requested] |
| Non-Disclosure | [None / Requested / Court-ordered with expiration] |
| Seal Order | [None / Yes with expiration] |

## Validation Findings

Each finding is rated PASS, NEEDS CONFIRMATION, FAIL, or PENDING.

### Document authenticity: [STATUS]
- Bullet points covering: form revision, statutory citation, layout, completeness, signature

### Issuing office: [STATUS]
- Bullet points covering: address verification, jurisdiction, correct entity served

### Email domain: [STATUS]
- Domain check, authentication status if available

### Case classification: [STATUS]
- Decode of case number, alignment with stated authority

### Scope: [STATUS]
- Whether scope is within statutory authority, date range bounded, no content overreach

### Scam markers: [NONE DETECTED / FLAGGED]
- Comparison against known impersonation patterns:

| Scam indicator | Present |
|---|---|
| Payment / money demand | No |
| Urgency / threats of arrest | No |
| Compliance window unreasonably short | No |
| Request via informal channel | No |
| Spelling / grammar errors | No |
| Request for content beyond statutory authority | No |
| Suspicious or lookalike email domain | No |
| Request for emergency disclosure without proper basis | No |

### Agent verification: [PASS / PENDING]
- Public footprint check (note: agents without public footprint is expected for working investigators)
- Independent verification call status

## Risk Assessment

**Overall risk level: [LOW / MEDIUM / HIGH]**

Narrative paragraph summarizing the validation findings and the residual risk. Identify the principal threat vector (typically: compromised .gov email / forged document via stolen credentials) and the planned mitigation (typically: out-of-band verification call to independently-sourced phone number).

## Required Validation Step Before Response

Spell out the verification call:

**Call [agency] at [number]** (sourced from [agency website], not from the subpoena). On the call:

1. Confirm [named officials] are assigned to [office]
2. Confirm [subpoena number / case number] was issued
3. Clarify any open questions (classification mismatch, scope ambiguity, etc.)
4. Request agent call back at our published number to coordinate delivery
5. Document call: date, time, person spoken with, what was confirmed

## Recommendation

Brief statement: proceed/hold, what to do once verification clears, how to deliver the response.
```

---

## Style notes

- Use status keywords (PASS, FAIL, PENDING, NEEDS CONFIRMATION) consistently and color them in the rendered .docx (green for PASS, amber for NEEDS CONFIRMATION/PENDING, red for FAIL)
- Header should read "CONFIDENTIAL — LAW ENFORCEMENT SENSITIVE" on every page
- Keep findings to bullet points, no paragraphs inside finding sections
- Risk assessment is the one place for prose
- Total length should be 2-4 pages at standard density. Don't pad.
