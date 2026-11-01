---
name: law-enforcement-response
description: >
  Process and respond to law enforcement legal process served on InfoWest: subpoenas, search
  warrants, court orders, preservation and emergency disclosure requests, CyberTipline/NCMEC
  reports. Use whenever the user mentions any of these, or asks to validate a served document,
  pull subscriber records, RADIUS logs or CDRs for an agency, map an IP/IPv6/MAC and timestamp
  to a customer, confirm receipt of a warrant, flag a wrong or non-InfoWest IP, answer an
  agency records-update form (ICAC), field pre-service or civil/attorney records requests, or
  set up AP for record-retrieval fees.
---

# Law Enforcement Response

Process incoming law enforcement legal requests, validate them, extract key details, map requests to available ISP data, and draft a response. This skill is built for a small/mid-size ISP that primarily holds subscriber info and IP assignment logs (not content hosted by third-party platforms).

**Important**: This skill assists with the operational workflow of responding to legal process. It does not provide legal advice. Generated responses should be reviewed by appropriate personnel before being sent.

## Workflow Overview

When a law enforcement request comes in, follow these steps in order:

1. **Classify** the legal process type
2. **Validate** that it's properly issued
3. **Triage request defects** before pulling any data
4. **Extract** key details and deadlines
5. **Map** requests to ISP data capabilities, then **pull** the data (`references/radius-pull.md`)
6. **Flag** restrictions and escalation triggers
7. **Draft** the response
8. **Summarize** follow-up actions and deadlines

Not everything that lands in the subpoena mailbox is a served document. Agents also send **pre-service inquiries** (where do I send this, will the customer be notified, can I call someone), agencies send **receipt-confirmation requests**, and civil records-retrieval firms send informal demands for "any and all records." Each has a short canonical answer; see Step 3 and `references/response-templates.md` (Templates 10-13).

---

## Step 1: Classify the Legal Process

Identify what type of legal process this is. The type determines what data can be compelled and what standard applies.

| Type | Legal Standard | What It Can Compel | Key Statute |
|------|---------------|-------------------|-------------|
| **Search Warrant** | Probable cause, judge-signed | Everything: content + metadata + subscriber info | 18 U.S.C. § 2703(a), Utah Code § 77-23c-102 |
| **Court Order (§ 2703(d))** | Specific and articulable facts | Transactional records, logs, metadata (not content) | 18 U.S.C. § 2703(d) |
| **Subpoena** (grand jury or administrative) | Relevance | Basic subscriber info (the § 2703(c)(2) list, which includes assigned network addresses and session times) | 18 U.S.C. § 2703(c)(2) |
| **FBI Administrative Subpoena** (FD-1035) | Relevance, limited predicates | Basic subscriber info (§ 2703(c)(2) equivalent) | 18 U.S.C. § 3486 |
| **Preservation Request** | Written request from LE | Nothing produced yet; requires ISP to preserve records for 90 days | 18 U.S.C. § 2703(f) |
| **Emergency Disclosure Request** | Imminent danger to life/serious injury | Voluntary disclosure permitted without legal process | 18 U.S.C. § 2702(b)(8), (c)(4) |
| **Pen Register / Trap & Trace Order** | Court order | Real-time collection of addressing info (not content) | 18 U.S.C. § 3121-3127 |
| **Wiretap Order (Title III)** | Probable cause + additional requirements | Real-time interception of content | 18 U.S.C. § 2510-2522 |

**InfoWest's handling (2026-11-12):** the "What It Can Compel" column describes the statutes; InfoWest doesn't use it to decide what to send. Every request goes through the CTO. Once a subpoena, search warrant, or court order is validated, InfoWest provides the records it asks for that InfoWest actually has. Requests often list items InfoWest doesn't keep: say so for those rather than producing anything else. Open scope questions are with the CTO (see `references/legal-framework.md`, "What This Means for ISPs").

**Common confusion:** Users often call everything a "subpoena." Check the actual document. Search warrants say "SEARCH WARRANT" and are signed by a judge with a probable cause finding. Court orders reference § 2703(d). Subpoenas come from a grand jury or prosecutor's office.

**FBI administrative subpoenas (FD-1035)** are a specific subtype with limited authorizing predicates: federal health care offenses, child sexual exploitation, and threats against Secret Service-protected persons. Post-9/11 amendments expanded the scope to include certain terrorism contexts, but the page-2 statutory authorization printed on the form may not list every applicable predicate. The form itself will say "U.S. DEPARTMENT OF JUSTICE/FEDERAL BUREAU OF INVESTIGATION SUBPOENA" and cite 18 U.S.C. § 3486. See `references/legal-framework.md` for details on § 3486 scope.

If the document doesn't clearly match one of these categories, flag it and recommend review before responding.

---

## Step 2: Validate the Legal Process

Read `references/validation-checklist.md` for the full checklist. Here's the quick version:

If the request is high-stakes (CSAM, terrorism, anything escalating to legal review) or the requester is asking for a written summary, produce a **validation report** using the template in `references/validation-report-template.md`. The report documents what was checked, what passed, what's pending, and the recommendation.

### For All Types
- [ ] Document is legible and complete (all pages present)
- [ ] Identifies the issuing authority (court, grand jury, agency)
- [ ] Identifies the requesting officer/agent with contact info
- [ ] Specifies what data is being requested
- [ ] Includes a case number or reference
- [ ] Directed at the correct entity (your ISP, not someone else)

### Search Warrant Specifics
- [ ] Signed by a judge or magistrate
- [ ] States probable cause finding
- [ ] Describes the "place to be searched" (your records/accounts)
- [ ] Describes the "things to be seized" (specific data categories)
- [ ] Includes a compliance deadline or return date
- [ ] Check for: non-disclosure order, seal order

### Subpoena Specifics
- [ ] Issued by a court, grand jury, or authorized agency
- [ ] Each item requested: note whether InfoWest has it (requests often include records InfoWest doesn't keep)
- [ ] Includes a return date or compliance deadline

### Preservation Request Specifics
- [ ] Written request from a government entity (can be a letter or fax)
- [ ] Identifies the account(s) or data to preserve
- [ ] Note: does NOT compel production, only preservation for 90 days

### Emergency Disclosure Request
- [ ] Articulates specific facts showing imminent danger of death or serious physical injury
- [ ] Note: compliance is voluntary, not compelled. Evaluate the facts.

**Red flags to escalate:**
- Warrant issued by a court with no apparent jurisdiction over the ISP
- Request scope seems unreasonably broad relative to the stated offense
- Document appears altered, unsigned, or missing pages
- Request asks for real-time interception (requires a wiretap order, not a warrant)
- Request comes via informal channel (phone call, text) without written legal process
- Payment demands, threats of arrest, or unusual urgency (these don't appear in real legal process)
- Email domain that mimics but isn't an official .gov domain (e.g., `fbigov.com`, `fbi-gov.us`)
- Lookalike form numbers or revision dates that don't match the current official version

### Verifying authenticity beyond the document

A facially valid document isn't enough. The FBI and Krebs on Security have documented a growing fraud pattern: criminals buying or stealing credentials for legitimate `.gov` email accounts (often local police departments) and using them to send fake subpoenas and emergency data requests to ISPs and tech companies. The forged document can look perfect, including a real agent's name, because the scammer has access to a real police email.

The defense is **out-of-band verification**:

1. **Independently source the issuing agency's phone number.** Look it up on the agency's official website (fbi.gov, the local PD's `.gov` site, the court's published number). Do NOT use any phone number on the subpoena itself.
2. **Call that number and confirm:**
   - The named officer/agent works at that office
   - The case number / subpoena number is real
   - The document was actually issued
3. **Ask the agent to call you back at your published main number** to coordinate response delivery. This adds a second independent verification channel.
4. **Check email authentication** (SPF, DKIM, DMARC) when the agent replies. Failed authentication for an alleged `fbi.gov` or `.gov` sender is the scam.
5. **Document the verification call** in the request log (see `references/infowest-specifics.md`, "Internal Tracking (Request Log)"): date, time, number called, person spoken with, what was confirmed.

**"Agent has no public footprint" is expected, not a red flag.** Working agents in active investigations (especially CSAM, terrorism, cyber, organized crime) deliberately stay off the public internet. Only SACs, ASACs, and PIOs typically appear in press releases. A working SSA or SA you can't find on LinkedIn is normal.

**Internet research helps but isn't sufficient.** Useful checks: confirm the field office address matches the agency's published address, confirm the form revision number is current, confirm the statutory citation is real. A real agent passes all these checks AND passes the phone verification. A scammer can pass the document checks but fails the phone call.

For FBI subpoenas, the case number format itself encodes useful information. See `references/fbi-case-number-decoder.md` for how to decode classifications and field office codes.

---

## Step 3: Triage Request Defects (Before Pulling Any Data)

A large fraction of real requests arrive with a defect that must be resolved before the data pull. Catching the defect first saves a wasted pull, and in the wrong-IP case, protects the ISP from producing records not actually authorized by the document. Check these in order:

### 1. Verify the target identifier belongs to InfoWest

**Always confirm IP ownership before anything else.** Check the IP against InfoWest's allocations (ARIN/whois plus internal records). Documents regularly contain typos: a real example had the warrant listing an IP one digit off from the InfoWest IP in the accompanying CSV (the warrant IP belonged to a cloud provider). Transposed digits and copy-paste errors from platform reports are common.

- **IP is not InfoWest's at all**: respond that the IP is outside InfoWest's address space; point to the ARIN-listed provider if helpful (Template 4).
- **Warrant IP is wrong but the intended InfoWest IP is evident** (e.g., correct IP appears in an attached CSV or affidavit): do NOT produce against the defective document. Reply pointing out the discrepancy and **request a corrected/amended warrant** listing the correct IP. Produce only after the corrected document arrives. Agencies fix this quickly and appreciate the catch.
- **Identifier is the wrong type entirely** (e.g., a subpoena for a third-party email address like a Yahoo account, a social media handle, or a phone number InfoWest doesn't serve): reply that InfoWest needs an InfoWest identifier (typically an IP address plus date/time) and that the process may have been intended for a different provider.

### 2. Confirm the request is answerable as written

- **Missing date/time on the IP**: dynamic assignments can't be resolved without a timestamp. Ask the agent to supply the date/time (or amend the document). For basic subscriber info, the agent supplying the timestamp by reply email is sufficient; you don't need a re-issued document for a clarification that narrows scope.
- **Case number mismatch** between the email subject/cover and the document itself: confirm with the agent before responding, so the response references the right case.
- **Vague scope** ("any and all records"): respond with what InfoWest actually holds for the identifier; don't chase records that don't exist.

### 3. Handle non-served correspondence with the canonical short answers

- **"Where do I send legal process?"** → email to `subpoenaresponse@infowest.com` is accepted service.
- **"Will the customer be notified?"** → "It is not our procedure to alert customers." (One line. Don't elaborate on NDO law.)
- **"Can I talk to someone by phone?"** → offer a call, but note that any account data or details require a signed court order, warrant, or subpoena.
- **"Please confirm receipt."** → "Receipt confirmed." (One line.)
- **Civil records-retrieval firms / insurance vendors** asking for "any and all records" of an account holder: no data without signed legal process. They may submit a civil subpoena via `subpoenaresponse@infowest.com`. Civil subpoenas then follow the civil path (subscriber notification under 47 U.S.C. § 551, escalation per Step 6).

Templates for all of these are in `references/response-templates.md` (Templates 10-13).

---

## Step 4: Extract Key Details

Pull these fields from the document and present them in a summary table:

| Field | What to Look For |
|-------|-----------------|
| **Document Type** | Search warrant, subpoena, court order, etc. |
| **Case Number** | Court case number or agency case number |
| **Warrant/Order Number** | If applicable |
| **Court/Issuing Authority** | Court name, jurisdiction |
| **Judge/Magistrate** | Name and title of signing judicial officer |
| **Requesting Officer** | Name, title, agency |
| **Officer Contact** | Email, phone |
| **Offense/Matter** | What crime or case this relates to |
| **Target Identifier** | IP address, email, account name, phone number, etc. |
| **Target Timestamp** | Specific date/time associated with the target identifier |
| **Date Range** | Time period for which data is requested |
| **Compliance Deadline** | When data must be produced |
| **Non-Disclosure Order** | Is there a gag order? Duration? |
| **Seal Order** | Is the document sealed? Until when? |
| **Delivery Instructions** | How/where to send responsive data |
| **Date Received** | When the ISP received the document |

Also note:
- **CyberTipline reference** if present (indicates NCMEC/CSAM origin)
- **Statutory references** cited in the document
- Any **special instructions** about format or encryption

---

## Step 5: Map Requests to ISP Data Capabilities

This is where things get practical. Law enforcement requests (especially search warrants using boilerplate language) often ask for far more than an ISP actually has. The request language is typically written for large content platforms (Google, Meta, Snapchat) and gets reused when served on ISPs.

**Pulling the data:** once the request is mapped, follow `references/radius-pull.md` to search both RADIUS servers, prove each requested range, and pull the subscriber details from Sonar. It needs Claude Code with SSH to the RADIUS servers.

### What an ISP Typically Has

| Data Category | Typically Available | Source System | Notes |
|--------------|-------------------|---------------|-------|
| Subscriber name, address, phone, email | Yes | Billing/CRM | Core subscriber info |
| Account number, status, service dates | Yes | Billing/CRM | Start date, current status |
| Service type and plan | Yes | Billing/CRM | Residential, business, plan tier |
| Payment method and billing records | Yes | Billing/CRM | Card type, billing history |
| Static IP assignments | Yes | Provisioning/RADIUS | For customers with static IPs or blocks |
| DHCP/RADIUS session logs | Yes | RADIUS database | IP assignment, session start/end, MAC address |
| Support ticket history | Yes | Ticketing system | Interactions with support |
| Email content (if ISP-hosted) | Maybe | Mail server | Only if customer has @isp.com email |
| NAT/PAT translation logs | Depends | NAT logging system | Only if CG-NAT is deployed and logged |

### What an ISP Typically Does NOT Have

| Data Category | Why Not |
|--------------|---------|
| Browsing history | ISPs don't typically log DNS queries or HTTP traffic |
| Snapchat/social media content | Hosted by third-party platforms |
| Chat messages, app communications | Hosted by third-party platforms |
| Photos, videos, documents | Hosted by third-party platforms or on user devices |
| GPS/location data | ISPs know the service address, not real-time device location |
| Passwords/encryption keys | For third-party services, ISP has no access |
| Contact lists, call logs | For VoIP/phone, maybe; for apps, no |

### Special Situations

**Most requests: Dynamic IP (residential customers)**
The majority of requests involve a dynamically assigned IP. RADIUS logs show which subscriber was assigned a given IP at a specific time. For dynamic assignments, timestamp precision matters. Always match the exact timestamp from the request. This is the standard, straightforward case.

**Less common: Static IP blocks assigned to businesses (e.g., hotels, offices)**
Some business customers have a routed subnet (e.g., /29, /28). You won't know this until after pulling the account data. When the target IP is part of a static block assigned to a business, the ISP can only identify the business subscriber, not individual users behind the business's NAT. Include the subnet info in the response (see Step 7) and the detective will understand they need to pursue the business's own network logs next.

**IPv6 requests:**
Subpoenas increasingly list IPv6 addresses, often several of them, because platforms report the rotating privacy addresses (RFC 4941) a device generates over time. Multiple distinct IPv6 addresses in one request frequently resolve to a **single account and router**: they all fall within one delegated prefix (InfoWest delegates /56 per subscriber). Workflow:

1. Match each listed IPv6 address to its covering delegated prefix.
2. If they all land in the same prefix, state that plainly in the response: the addresses belong to the same individual account using the same router.
3. Include the **IPv6 delegated prefix** and the account's IPv4 assignment in the response; the agent may see either in future evidence.

**CG-NAT environments:**
If CG-NAT is deployed, both the IP address AND the source port are needed to identify the subscriber. Without port-level NAT logging, identification may not be possible. If your ISP is transitioning to CG-NAT, note your current logging capabilities in the response.

**Long-running sessions (fixed wireless, fiber):**
A continuous session (PPPoE, or DHCP on the BNG as FiberWave uses) can run for weeks or months; the customer's session may have started long before the requested window and still be active. In this case there are no true session start/stop events inside the window to report. Use **RADIUS interim accounting records** bracketing the window instead: an interim before the window start and an interim after the window end, both showing the same IP assignment and a monotonically increasing `Acct-Session-Time`, prove the session was continuously active. Note the interim accounting interval (60 minutes at InfoWest) in the response so the agent understands what they're looking at. `references/radius-pull.md` computes this per range.

**Requests targeting a phone number or call records (VoIP):**
The ISP operates its own voice platform, so a request can arrive targeting a phone number instead of an IP. Treat this as a different category, not a routine subscriber lookup:

- **Basic subscriber info tied to a phone number** (name, address, account) can be handled like any other subscriber-info request once the legal process is validated.
- **Call detail records (who called whom, when)** are a different matter. CPNI rules (47 U.S.C. § 222) apply on top of the SCA, and there is no established internal workflow for producing CDRs yet. Do not pull or produce call records on your own; escalate first (see `references/infowest-specifics.md`, "Voice / DID Requests").
- **DIDs are leased from an upstream carrier.** Number-based legal process is often served on the carrier of record; the agency may not realize this ISP is the end provider, or may also need to serve the upstream carrier. Flag this in the escalation.

**Timezone handling:**
Subpoenas frequently specify US/Eastern, our logs may be in UTC or local time. Always:
- Note the timezone of the request explicitly
- Convert to whatever timezone matches our log storage
- Pad the pull window by a few hours on each side to catch edge cases
- Label the timezone clearly in the response (`session_start_et` or `session_start_utc`), don't make the agent guess

**InfoWest-specific data sources, contacts, conventions, and disclosure SLAs:**
See `references/infowest-specifics.md` for InfoWest's legal business name, official subpoena response address, accepted service methods, emergency disclosure procedure, response-time SLAs, data retention windows, RADIUS data sources, accounting interval, and other operational specifics. Consult that file before drafting any agency-records reply or external communication so disclosures stay consistent.

---

## Step 6: Flag Restrictions and Escalation Triggers

### Restrictions to Comply With

**Non-Disclosure Orders (Gag Orders):**
If the legal process includes a non-disclosure order (under 18 U.S.C. § 2705 or state equivalent), the ISP is prohibited from notifying the subscriber about the request. This means:
- Do not contact the customer about the request
- Do not flag the account in any customer-visible system
- Limit internal knowledge to personnel required to fulfill the request
- Note the expiration date of the non-disclosure period

**Non-Disclosure Requests (not court-ordered):**
Many subpoenas, especially FBI § 3486 administrative subpoenas, include language like "YOU ARE REQUESTED NOT TO DISCLOSE." This is a **request**, not a court-ordered NDO under § 2705. There's no statutory enforcement, the agency would need a separate § 2705(b) order to compel silence. As a matter of practice, honor the request the same way you would a court order: no customer notification, no account flagging, limited internal access. Cooperative posture by default.

**Seal Orders:**
If the legal process is sealed, the documents themselves are confidential. Store them securely and limit access.

### Escalation Triggers

Flag these situations for senior review or counsel:

- **CSAM/child exploitation** cases (CyberTipline reports, 18 U.S.C. § 2252A references)
- **Wiretap or real-time interception** requests (complex legal and technical requirements)
- **Requests from out-of-state or federal agencies** where a genuine jurisdiction question arises. In practice, out-of-state agencies (municipal PDs in other states, IRS-CI, federal OIGs) and federal grand jury subpoenas are handled routinely once validated; escalate only when something about jurisdiction or scope is actually off, not merely because the agency is distant.
- **Overbroad scope** that would require producing data about uninvolved customers
- **Request conflicts** with another legal obligation (e.g., conflicting preservation holds)
- **Emergency disclosures** where you need to evaluate whether the facts justify voluntary production
- **Civil subpoenas** (different rules apply; subscriber notification is typically required under 47 U.S.C. § 551)

**Civil / third-party subpoenas: brief triage before escalating.** When the ISP receives a subpoena in civil litigation (attorney-issued, records-retrieval vendor, insurance matter), it's a third-party document subpoena: InfoWest is not a party, someone wants InfoWest's records. Before routing to CTO/counsel, do a quick first pass so the escalation is useful:

- **Deadline**: note the response/objection date and calendar it. Objection windows are short and often run from service, not the compliance date.
- **Scope**: do the categories map to data InfoWest plausibly has? "Any and all records" usually reduces to subscriber info plus session logs; flag anything overbroad.
- **Not possessed / wrong entity**: if the identifier isn't InfoWest's or the data doesn't exist (browsing history, third-party content), say so with specificity; that's a complete answer, not an objection.
- **Subscriber notification**: § 551 notification applies before producing PII in civil matters (unlike criminal process). This is the key difference; don't skip it.

This is a first pass for the escalation packet, not legal analysis. Counsel decides objections, motions to quash, and anything jurisdiction-specific.

**Pen register / trap-and-trace and wiretap orders: stop and escalate immediately.** These compel real-time collection, which raises CALEA capability questions this ISP has not had to answer before (no such order has been served to date). For voice targets, the order may belong at the upstream DID carrier rather than the ISP. Do not attempt to fulfill in-house or estimate technical feasibility to the agency; coordinate with the CTO and counsel before responding at all.

---

## Step 7: Draft the Response

### Critical: Keep It Short

Real-world ISP responses to law enforcement are short, factual emails, not formal legal letters. A typical response is 10-15 lines. The detective needs account info, not a legal treatise.

**Do NOT over-engineer the response.** No lengthy NAT explanations, no multi-paragraph ISP capability disclaimers, no legal boilerplate. State the facts. The routing/subnet info speaks for itself. If the IP belongs to a business with a routed block, say so in one line. The detective will figure out the implications.

### Response Format

The response is a plain email (not a formal letter). Structure it like this:

1. **One-line opener**: state that the IP was in use by the following client on the date in question
2. **Account info block** (simple list, not a table). Fields used in practice:
   - IP address (as verified, not necessarily as mistyped in the document)
   - Account number and customer name
   - Customer router MAC address
   - InfoWest username (the RADIUS User-Name; the realm encodes service type, see `references/infowest-specifics.md`)
   - Account created date (and termination date if the account is closed)
   - Service address and service type/plan (e.g., "InfoWest Fixed Wireless 100M")
   - Payment method (card type, last 4, cardholder name)
   - Contact phone and email
   - IPv6 delegated prefix, when the account has one or the request involved IPv6
   - IP assignment info (see below for dynamic vs static)

   Not every response needs every field; match what the document asks for. Router MAC and RADIUS username are cheap to include and frequently useful to the investigator.
3. **Closing**: "Please let us know if there are any further questions or information you need for this case."
4. **Redirect** (if applicable): "Please address all future subpoena related requests directly to [official LE contact email]."
5. **Attach the original warrant/subpoena** back to the email as a reference

### IP Assignment Info (Dynamic vs Static)

Most residential customers have a **dynamic IP** assigned via DHCP/RADIUS. The IP assignment line in the response is straightforward: the RADIUS logs show which account held that IP at the requested timestamp.

Some business customers have a **statically assigned subnet** (e.g., a /29 or /28 routed to their premises). This only becomes apparent after pulling the account data. If the target IP falls within a routed block, include the subnet info in the response:

> "Customer has a full network routed, [subnet/mask], since [date]. [target IP] falls within this network."

This one line tells the detective everything they need to know. It implies the business runs its own network behind that block and the ISP can't identify the individual end user. Don't belabor the point with NAT explanations.

### Tone

- Short, professional, cooperative
- Plain email, not a formal letter
- "Thank you," sign-off, not "Respectfully,"
- Address the officer by rank/name as shown on the document
- CC the official subpoena response email address

### What NOT to Include in the Response

- No lengthy explanations of what an ISP does or doesn't store
- No paragraphs about NAT limitations (the subnet info is sufficient)
- No legal citations or statutory references
- No disclaimers about third-party platforms
- No processing fee language (the AP ask goes in its own message; see Processing Fee below)
- No explicit mention of NDO/seal compliance (just comply with it, don't narrate it)

### Processing Fee

Under 18 U.S.C. § 2706, ISPs may seek reimbursement for "costs as are reasonably necessary and which have been directly incurred in searching for, assembling, reproducing, or otherwise providing" the requested information. The fee is set by mutual agreement between the ISP and the government entity; if they can't agree, the issuing court decides.

**InfoWest charges a record-retrieval fee.** The workflow, confirmed by practice:

1. Check whether the agency already has an accounts payable record in the billing system.
2. If not, ask the agent for an **accounts payable contact: name, address, phone, email** for invoicing. This can go in the same email thread as a separate message, before or alongside the data response (Template 12).
3. Send the responsive data on time regardless of AP setup or payment status. Don't hold data hostage pending payment, and keep the fee ask to one short paragraph, not boilerplate.

### Template

See `references/response-templates.md` for examples.

---

## Step 8: Follow-Up Actions

After drafting the response, present a checklist of follow-up actions:

- [ ] **Validate** legal process with appropriate personnel
- [ ] **Verification call** to independently-sourced agency phone number (confirm agent, case number, subpoena exists)
- [ ] **IP ownership verified** against InfoWest allocations before any data pull; corrected/amended document requested and received if the document listed a wrong IP (Step 3)
- [ ] **AP contact on file** for the agency, or requested via Template 12 (record retrieval fee)
- [ ] **Validation report** produced and shared with CTO / legal review (high-stakes or escalated requests)
- [ ] **Pull data** from RADIUS/billing systems for the identified account and time range (handler pulls directly per `references/radius-pull.md`; see `references/infowest-specifics.md` "Who Handles What")
- [ ] **Peer review** (only for high-stakes matters: CSAM, terrorism, wiretap, emergency disclosure, or anything escalated). For routine subscriber-records requests, the handler signs and sends.
- [ ] **Send response** via specified delivery method (encrypted email, physical media, in-person, agency secure portal)
- [ ] **Status update** sent to the agent if the response will slip past the committed SLA window (Template 9, see `references/response-templates.md`)
- [ ] **Confirm SPF/DKIM/DMARC** on the agent's reply email before transmitting sensitive data
- [ ] **Invoice** the processing fee
- [ ] **File** the legal process document securely with restricted access
- [ ] **Log entry** created/updated in the request log (see `references/infowest-specifics.md`, "Internal Tracking (Request Log)")
- [ ] **Calendar: Compliance deadline** (date from the document)
- [ ] **Calendar: NDO expiration** (if applicable)
- [ ] **Calendar: Seal expiration** (if applicable)
- [ ] **Calendar: Preservation hold expiration** (if applicable, 90 days)
- [ ] **Do NOT** notify the subscriber (if NDO is in place, or NDO is requested)
- [ ] **Do NOT** transmit any subpoena document or response to external LLMs (other than InfoWest's organization Claude account), public file shares, or unencrypted email

---

## Reference Files

For detailed information, read these files as needed:

- `references/legal-framework.md` - Deep dive on SCA tiers, Utah Code 77-23c, § 3486 administrative subpoena scope, and statutory obligations
- `references/validation-checklist.md` - Detailed validation steps for each legal process type
- `references/response-templates.md` - Response letter templates for different scenarios
- `references/validation-report-template.md` - Written validation report template for high-stakes requests (CSAM, terrorism, anything escalating to CTO/legal)
- `references/fbi-case-number-decoder.md` - How to decode FBI case number formats (classification codes, field office codes, case serials)
- `references/infowest-specifics.md` - InfoWest-specific operational data: legal business name (FIF St. George, LLC dba InfoWest), service address, accepted service methods, emergency disclosure procedure, response-time SLAs, data retention windows, IP/port conventions, RADIUS servers and logging facts, accounting intervals, internal escalation paths, and canonical answers for agency-records-update forms (ICAC, etc.)
- `references/radius-pull.md` - The data pull: targets file, searching both RADIUS servers, per-range coverage proof, router MAC, and the Sonar subscriber query (needs Claude Code + SSH)
