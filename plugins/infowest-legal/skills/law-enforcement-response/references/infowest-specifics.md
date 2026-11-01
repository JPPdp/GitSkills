# InfoWest-Specific Operational Reference

InfoWest-specific contacts, data sources, conventions, and escalation paths for law enforcement responses. This file holds the operational details that the general skill doesn't know about.

Authoritative source for the facts in this file: the legal-process disclosure letter sent by Cassidy Larson (CTO) to an out-of-state ICAC unit, May 2026. If a law enforcement agency asks for an updated agency-records form, the answers below are the canonical ones to reuse.

## Legal Identity and Service Address

| Field | Value |
|---|---|
| **Legal business name** | FIF St. George, LLC (dba InfoWest) |
| **Service address** | 435 E Tabernacle, St. George, UT 84770 |
| **Attention line for mailed legal process** | Attn: Legal / Compliance |

All subpoenas, court orders, and search warrants must be addressed to the **legal name** above, not "InfoWest." If a document is issued to "InfoWest" only, accept it but note the legal name in the response and ask the agency to use it going forward.

## Accepted Methods for Serving Legal Process

| Method | Accepted? | Detail |
|---|---|---|
| **Email** | Yes (preferred) | `subpoenaresponse@infowest.com` |
| **Physical mail** | Yes | Service address above, Attn: Legal / Compliance |
| **Fax** | No | Do not provide a fax number, even if asked |
| **Portal** | Not available | InfoWest has no agency portal |
| **In-person service** | Yes | Service address above, business hours |

## Emergency Disclosure Requests (ECPA 18 U.S.C. § 2702(b)(8) / (c)(4))

For imminent danger of death or serious physical injury, including active ICAC and human-trafficking investigations:

- **Email**: `subpoenaresponse@infowest.com` with subject line **`EMERGENCY DISCLOSURE REQUEST`**
- **Required attachment**: completed emergency disclosure form on agency letterhead, signed by a sworn officer
- **Response target**: typically within a few hours during business hours; as available outside business hours

The required-letterhead + sworn-signature line is the gate. Do not act on a phone call or unsigned email alone, no matter the urgency claimed. Escalate to Cassidy Larson (CTO) the moment one of these comes in (see Escalation Paths below).

## Response Time SLAs Communicated to Agencies

These are the response windows InfoWest has stated to law enforcement. Treat them as commitments:

| Process type | Response window |
|---|---|
| Subpoena | 14 business days from receipt |
| Court order (§ 2703(d)) | 14 business days from receipt |
| Search warrant | 14 business days from receipt, expedited where the warrant specifies |
| Emergency disclosure | Few hours during business hours; as available outside |
| Preservation request | Acknowledge in writing; preserve for 90 days per § 2703(f) |

When drafting a response, calendar the deadline against these windows. If anything will slip, send a written status update to the agent before the deadline rather than going silent.

## Data Retention (As Disclosed to Agencies)

| Data category | Retention |
|---|---|
| Subscriber information | 24 months minimum |
| IP assignment logs (RADIUS / DHCP) | 6 months |
| Historical IP logs | 6 months minimum |

These windows reflect what InfoWest has told agencies in writing. Operational retention may be longer in some systems; do not represent shorter windows to agencies without coordinating with the CTO. Before stating a window on a specific request, check actual per-server RADIUS retention ("RADIUS Session Logging" below).

If an agency asks why the IP window is 6 months: "These reflect current practice and are subject to change. We recommend serving process as promptly as possible once a target timeframe is known."

## RADIUS Username Realms

The RADIUS User-Name is a standard field in responses ("InfoWest Username"). The realm encodes service type, useful when sanity-checking a pull:

| Realm pattern | Service |
|---|---|
| `name@ppp.infowest.com` | Fixed wireless PPPoE (legacy-style named accounts) |
| `accountID@gofiber.iwfiber.net` | Fiber (GoFiber) |
| `accountID@infowest.net` | Numeric form (e.g., `1234567@infowest.net`). The local part is the account number (`radius-pull.md` step 6); the whole string is the AMS `userID` login, not the account number. |

Include the username as it appears in RADIUS; don't normalize it.

## IPv6 Delegation Convention

InfoWest delegates a **/56 prefix per subscriber**. Platform-reported IPv6 addresses are usually rotating privacy addresses inside that prefix, so multiple distinct IPv6 addresses in one subpoena commonly resolve to a single account and router. Match each address to its covering /56, state in the response when they're the same account, and include the delegated prefix alongside the IPv4 assignment.

## IP Address and Port Conventions

- **IPv4 and IPv6**: both accepted on legal process. Include the full address as observed, with any IPv6 prefix.
- **Port number + precise timestamp (with timezone)**: required for any lookup involving a **shared or CGNAT IPv4 address**.
- **Static or dedicated IPv4, and any IPv6**: port not required, but including it never hurts.
- **Default ask when CGNAT cannot be ruled out**: request the port and timestamp anyway. Easier to ignore an unneeded port than to go back to the agency for one.

## Official Contacts

| Contact | Address / Number | Use |
|---|---|---|
| Subpoena response email | `subpoenaresponse@infowest.com` | All inbound legal process, all outbound responses |
| Service address | 435 E Tabernacle, St. George, UT 84770 | In-person and mailed service |
| Main public phone | 435-674-0165 | Published number for independent verification call-backs from agents |
| CTO (primary compliance contact) | Cassidy B. Larson, `cbl@infowest.com` | Signs and sends responses; handles emergency disclosures and escalated matters |
| Director of Network Operations | Cody Anderson | Co-handles legal process with the CTO; pulls RADIUS and account data; signs and sends responses when CTO is unavailable |
| Director of Operations | Jackie Dearden | Receives in-person service of legal process at the front desk; forwards to Cassidy or Cody; backstop for account-level questions |

## Who Handles What

InfoWest keeps the legal-process workflow tight: Cassidy (CTO) and Cody (Director of NetOps) own it end-to-end. Cassidy is primary; Cody handles requests when Cassidy is unavailable. Whoever picks it up runs the whole thing, including pulling the RADIUS and account data themselves. Other teams are not involved by default.

| Step | Who |
|---|---|
| In-person intake at the office | Jackie Dearden (Director of Operations); she forwards the document to Cassidy or Cody |
| Email intake at `subpoenaresponse@infowest.com` | Cassidy or Cody, whoever is available |
| Validation, verification call, classification | Whoever picked it up (Cassidy or Cody) |
| RADIUS / IP assignment lookup | Cassidy or Cody, directly. Do not loop in DevOps or NetOps engineers for routine requests. |
| Account / Sonar lookup | Cassidy or Cody, directly |
| Account-level questions that require operational context (billing history, service history, payment-method nuance) | Jackie Dearden, on request |
| Drafting and signing the response | Whoever picked it up |
| Sending the response | From `subpoenaresponse@infowest.com`, or from the handler's own InfoWest address if the agency expects it |
| High-stakes matters (CSAM, terrorism, wiretap, emergency disclosure) | Cassidy signs. If Cassidy is unavailable, Cody handles validation and pulls data but coordinates with Cassidy before sending. |

**Why this matters for the workflow**: don't fan out to DevOps, NOC, or accounting for a routine subscriber-records subpoena. The handler pulls it themselves. This keeps internal exposure to legal process small (handler + CTO only) and shortens turnaround time.

**Jackie's role on intake**: when an officer walks in with paper, Jackie receives it, scans or photographs the document, and forwards it to Cassidy and Cody. The clock starts when she receives it, not when it lands in their inbox. Note the intake timestamp on the ClickUp tracker.

## Escalation Paths

| Trigger | Escalate to |
|---|---|
| CSAM / child exploitation (classification 305 or NCMEC CyberTip reference) | Cassidy Larson (CTO), then legal counsel |
| Terrorism (classification 265, 266) | Cassidy Larson (CTO), then legal counsel |
| Wiretap / Title III orders | Cassidy Larson (CTO), legal counsel |
| Foreign agency request, or out-of-state request with a genuine jurisdiction/scope question | Cassidy Larson (CTO). Routine out-of-state agencies (other-state municipal PDs, IRS-CI, federal OIGs) and grand jury subpoenas are handled normally once validated. |
| Suspected fake / forged subpoena | Cassidy Larson (CTO), do NOT respond until validated |
| Emergency disclosure request | Cassidy Larson (CTO); Cody Anderson handles validation and data pull if Cassidy is unavailable, but coordinates with Cassidy before sending |
| Routine federal/state subpoena for subscriber records | Cassidy Larson (CTO) primary; Cody Anderson (Director of NetOps) handles when CTO is unavailable. No other teams involved by default. |
| In-person service at the office | Received by Jackie Dearden (Director of Operations); forwarded to Cassidy and Cody |

## Data Sources

For legal-process responses, **Cassidy or Cody pulls the data directly**. Other teams are not looped in for routine requests. The table below shows where the data lives and who to consult if a non-routine question comes up.

| What's needed | System | Pulled by | Backstop for questions |
|---|---|---|---|
| Subscriber name, address, payment method | Sonar (account ID = AMS accountID; see `radius-pull.md` step 6) | Handler (Cassidy or Cody) | Jackie Dearden |
| RADIUS session logs (IP assignments, router MAC) | Radiator detail logs on `d3cradiusbng` and `tdcradiusbng`, searched per `radius-pull.md` | Handler (Cassidy or Cody) | DevOps (only if there's a data-availability issue, not for routine pulls) |
| Static IP assignments | Sonar + provisioning records | Handler (Cassidy or Cody) | DevOps (only if there's a data-availability issue) |
| Service location and plan type | Sonar | Handler (Cassidy or Cody) | Jackie Dearden |
| Account creation date, payment history, status changes | Sonar | Handler (Cassidy or Cody) | Jackie Dearden |
| Account-level operational context (service history, payment nuance, escalations) | Sonar tickets / institutional knowledge | Handler asks Jackie if needed | Jackie Dearden |
| Outside plant / fiber details | Vetro | Infrastructure Ops (rare for legal process) | |
| VoIP call records | Netsapiens | Do NOT pull without CTO sign-off (see "Voice / DID Requests" below); VoIP Ops assists once approved | |

**SDI does NOT have IP-level customer data.** SDI is a spatial database for serviceability analysis, not a subscriber identification system. Don't try to use SDI for IP-to-subscriber lookups.

## Voice / DID Requests (Netsapiens)

InfoWest's voice platform is Netsapiens. DIDs (phone numbers) are leased from an upstream carrier (Inteliquent, now part of Sinch), so number-based legal process may have been served on the upstream carrier instead of InfoWest, or may need to be served on both. No CALEA order or call-records production has been handled to date.

- **Subscriber info tied to an InfoWest phone number** (name, address, account): handle like any other subscriber-info request once the legal process is validated.
- **Call detail records (CDRs)**: no established production workflow, and CPNI (47 U.S.C. § 222) applies on top of the SCA. Escalate to Cassidy Larson (CTO) before pulling or producing any call records. VoIP Ops assists with the Netsapiens pull once approved.
- **CDR retention**: not disclosed to agencies and not confirmed internally. Do not state a call-records retention window to any agency without confirming with VoIP Ops and the CTO first.
- **Pen/trap or wiretap order targeting a phone number**: escalate immediately; the order may belong at the upstream carrier. Do not discuss technical feasibility with the agency before coordinating with the CTO and counsel.

## RADIUS Session Logging

Observed on an FBI subpoena pull in October 2026. The search procedure itself is in `radius-pull.md`.

- **Servers**: `d3cradiusbng.infowest.com` and `tdcradiusbng.infowest.com` (FreeBSD), logs in `/data/radiator/logs/bng.infowest.detail.YYYY-MM-DD.xz`, one file per local day; the current day's file is uncompressed.
- **Search both servers, every time.** Accounting is split between them: some records land on only one box. On the October 2026 pull, the interim record that proved one range existed only on d3cradiusbng.
- **Interim accounting interval**: 3600 seconds (`Acct-Interim-Interval`), so one `Alive` record per session per hour.
- **Time zone**: each record's header line is Mountain local time; its `Timestamp` attribute is Unix epoch. File dates are local.
- **Session type**: FiberWave (cnWave 60) subscribers authenticate by DHCP on the BNG with Option 82 tags, not PPPoE. Legacy `@ppp.infowest.com` accounts are PPPoE. Either way the evidence is the same accounting records.
- **Router MAC**: `client-mac-address`, with the router model in `dhcp-vendor-class` (e.g. `GS4220E` for the Calix managed router). It's the customer router when the radio/ONT bridges; `Calling-Station-Id` is the radio/ONT itself.
- **Actual retention**: differs per server. Because records are split across the two servers, the effective window is the shorter of the two. Before stating a window or reporting "no records", check each server's oldest `bng.infowest.detail.*` file against the oldest requested date, and raise any shortfall against the stated 6 months with the CTO before responding.
- **Stated retention to agencies**: 6 months minimum (see Data Retention above).
- **Long-running sessions**: sessions on fiber and fixed wireless commonly run continuously for months (one observed session ran for over 23 months). When a session spans the requested window, you won't have true start/stop events inside the window. Use interim accounting records bracketing the window instead (see "Long-running sessions" in main SKILL.md Step 5).

## Timezone Convention

Federal subpoenas often specify **US/Eastern**. InfoWest's data systems are typically in **Mountain Time** or **UTC**. Conversion:

- ET to MT: subtract 2 hours
- ET to UTC: add 4 hours (5 in winter)
- A fixed offset such as "GMT-6" is a fixed offset: it equals Mountain local time only during daylight time (MDT). In winter, Mountain is GMT-7.
- An explicit zone next to the times (often in Attachment A) overrides the front page's default ("US/Eastern unless otherwise indicated")
- Always pad the pull window by 2-4 hours on each side to catch edge cases
- Label timezones explicitly in the response (`session_start_et`, `session_start_utc`, etc.), don't make the agent guess

## Response Delivery

- **Email from `subpoenaresponse@infowest.com`**: the default for routine subscriber-records responses. For sensitive content, ask the agent during the verification call whether they use PGP, S/MIME, or a password-protected attachment with the password sent separately.
- **Agency secure portal**: the FBI and many state agencies have a secure portal for legal-process responses. Always ask the agent what they prefer.
- **Microsoft 365 encrypted message (OTP portal)**: used in practice for US Attorney's Office / grand jury responses. The recipient gets a one-time passcode to view. Acceptable for sensitive responses when the agency side initiates or expects it.
- **Physical media (CD-ROM, USB)**: rarely needed; only if the agent specifically requests it.
- **Unencrypted email**: avoid for any response containing subscriber PII beyond what's strictly necessary to confirm a match.

## Internal Tracking (Request Log)

Until a dedicated tracker exists, the canonical record for each request is (1) the email thread in the `subpoenaresponse@infowest.com` mailbox and (2) a log entry, in a ClickUp task or equivalent, with these minimum fields:

- Date received (intake timestamp; if Jackie received it in person, the timestamp from her, not the forward time)
- Document type and number
- Issuing agency, officer, contact info
- Target identifier(s): IP + timestamp, phone number, account
- Compliance deadline (against the SLA table above)
- Validation status (pending verification call / validated / responded)
- Verification call: date, time, number called, person spoken with, what was confirmed
- NDO / seal status and expiration
- Handler (Cassidy or Cody)
- Date response sent, delivery method
- Processing fee invoiced (if applicable)

Either handler should be able to reconstruct the full history of any request from the mailbox thread plus this entry. If a dedicated ClickUp list gets stood up later, keep these fields regardless of where the log lives.

## Processing Fee Policy

InfoWest **does** charge a record-retrieval fee under 18 U.S.C. § 2706 (confirmed by practice: AP setup requested from local agencies, 2024-2025). Workflow:

1. Check the billing system for an existing accounts payable record for the agency.
2. If none exists, ask the agent for an AP contact (name, address, phone, email) using Template 12. This ask can ride in the same thread as the data response, as its own message rather than inside the response.
3. Invoice separately. The data response goes out on time regardless of AP or payment status.

## Data Handling Posture

- **Do NOT transmit any subpoena document, response, or related PII to external LLMs, public cloud services, or unencrypted email.** This includes Gemini, ChatGPT, personal Claude accounts, public file shares, and personal email accounts. The exception is InfoWest's organization Claude account, which this skill runs in.
- Subpoena documents and responses are stored in [confirm: restricted ClickUp space, encrypted file share, or designated legal-process location with access controls]
- Limit internal knowledge of any specific request to: the person handling the response, the CTO (for escalated cases), and the data-pull operators. No broader distribution.

## Agency-Records Update Requests

When an agency (like an ICAC task force) sends a form asking for legal name, service address, retention windows, and accepted methods, the answers in the **Legal Identity**, **Accepted Methods**, **Emergency Disclosure**, **Response Time SLAs**, **Data Retention**, and **IP Address and Port Conventions** sections of this file are the canonical responses. Reuse the same numbers and wording so InfoWest's disclosures stay consistent across agencies.

The CTO (Cassidy Larson) signs these. Draft the reply, route it for signature, then send from `subpoenaresponse@infowest.com` or the CTO's address depending on the requesting agency's expectations.
