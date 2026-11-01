# Response Templates

These templates are based on actual ISP responses to law enforcement. They are intentionally short and factual. Do not add legal boilerplate, lengthy disclaimers, or formal letter formatting. These are plain emails.

## Template 1: Warrant or Subpoena Response (Dynamic IP - Most Common)

Use for the most common scenario: a dynamically assigned residential IP identified via RADIUS.

**Note:** You won't know whether the customer has a dynamic IP or a routed block until after pulling the data. Start with this template and switch to Template 2 if the data pull reveals a routed subnet.

```
[Rank] [Last Name],

IP address [target IP] was assigned to the following [ISP Name] subscriber
on [date] at [time] [TZ].

IP Address: [target IP]
[ISP Name] Account# [number]
Customer Name: [Subscriber Name]
Customer Router MAC Address: [MAC]
[ISP Name] Username: [RADIUS User-Name, e.g. subscriber@ppp.example.com]

Account Created: [date]
[Termination Date: [date]   <- only if the account is closed]

Service Address: [address]
Service Type: [plan, e.g. Fixed Wireless 100M / Fiber 1G]
Payment Method: [Card type] ending in [last 4] under "[Cardholder Name]"

Contact Phone: [phone]
Contact Email: [email]

[IPv6 Delegated Prefix: [prefix/56]   <- include when the account has one or the request involved IPv6]
[Session: [start] to [end] on [date]  <- include when the document asks for session detail]

Please address all future requests to subpoenaresponse@[isp].com.

Please let us know if you need anything else for this case.

Thank you,

[Name]
[Title]
[ISP Name]
```

**Notes:**
- The "I was forwarded your request" opener is optional (use when the request came through a channel other than the official LE contact email). Otherwise start with the IP info.
- Include the redirect to the official LE contact email if the request didn't come through that channel.
- Attach the original warrant/subpoena PDF back to the email.
- CC the official LE contact email if sending from a personal address.

---

## Template 2: Warrant or Subpoena Response (Routed Block / Business)

Use when the data pull reveals the target IP is part of a statically routed subnet assigned to a business customer. This is less common than dynamic IP requests.

```
[Rank] [Last Name],

IP address [target IP] was in use by the following [ISP Name] client on [date].

Account: [Business Name]
[ISP Name] Account# [number]
Service Address: [street address, city, state]
Contact: [Contact Name] - [email] - [phone(s)]
Account Payment: [Card type] ending in [last 4] [autopay/manual]
Customer has a full network routed, [subnet/mask], since [date].
[target IP] falls within this network.
Account Created: [date]

Please let us know if there are any further questions or information you
need for this case.

Thank you,

[Name]
[Title]
[ISP Name]
```

**Notes:**
- The subnet line ("Customer has a full network routed...") tells the detective this is a business with its own internal network. They will understand the ISP can only identify the business, not the individual end user.
- Do NOT add paragraphs explaining NAT, DHCP, or why the ISP can't see behind the business's router. The subnet info speaks for itself.

---

## Template 3: Preservation Request Acknowledgment

Use when responding to a 2703(f) preservation request.

```
[Rank] [Last Name],

This confirms receipt of your preservation request for account [number/identifier].
We have preserved all records associated with this account as of today's date,
[date]. Records will be retained for 90 days (through [expiration date]) per
18 U.S.C. Section 2703(f).

Please note that production of records will require a warrant, court order,
or subpoena. If you need the preservation extended beyond 90 days, please
send a renewal request before [expiration date].

Future correspondence can be directed to subpoenaresponse@[isp].com.

Thank you,

[Name]
[Title]
[ISP Name]
```

---

## Template 4: No Records / Unable to Identify

Use when you can't match the target to a subscriber.

```
[Rank] [Last Name],

We've searched our records for IP address [target IP] on [date/time] and
are unable to identify a subscriber account.

[Choose one:]
- This IP address is not within [ISP Name]'s address space.
- Our session logs do not cover the requested date (our retention period
  is [X days/months]).
- The IP was not assigned to any active subscriber at the specified timestamp.

[If you can point them in the right direction:]
ARIN records indicate this IP may be allocated to [other provider].

Please let us know if you have additional information that might help.

Thank you,

[Name]
[Title]
[ISP Name]
```

---

## Template 5: Quick Acknowledgment (Before Full Response)

Use when you need to acknowledge receipt but data pull will take time.

```
[Rank] [Last Name],

We've received your [warrant/subpoena] (Case [number]). We're pulling the
requested records and will have a response to you by [date].

If you need anything expedited, please reach out to subpoenaresponse@[isp].com.

Thank you,

[Name]
[Title]
[ISP Name]
```

---

## Template 6: Emergency Disclosure Response (Producing)

Use when the emergency disclosure gate is satisfied (signed form on agency letterhead, sworn officer signature, CTO sign-off on the good-faith emergency finding). Compliance is voluntary under 18 U.S.C. § 2702(b)(8)/(c)(4); document the internal assessment separately.

```
[Rank] [Last Name],

We received your emergency disclosure request dated [date] regarding
[one-line matter description]. Based on the facts in your signed request,
we are voluntarily disclosing the following records under 18 U.S.C.
Section 2702(b)(8) and (c)(4):

Account: [Subscriber Name]
[ISP Name] Account# [number]
Service Address: [address]
Contact: [Name] - [email] - [phone]
IP Assignment: [target IP] assigned via DHCP/RADIUS at [timestamp] [TZ]

Please follow up with formal legal process for any additional records.
Future requests can be directed to subpoenaresponse@[isp].com.

Thank you,

[Name]
[Title]
[ISP Name]
```

**Notes:**
- Do not send without CTO sign-off. The good-faith emergency finding is the ISP's to make, and the internal write-up of that finding is what protects the company.
- Scope the disclosure to what the emergency requires. If they need more, formal process follows.

---

## Template 7: Emergency Disclosure Request - Insufficient Basis

Use when the request doesn't satisfy the gate (no signed letterhead form, no sworn signature) or the facts don't support a good-faith emergency finding. Voluntary means voluntary; requiring process is the default when in doubt.

```
[Rank] [Last Name],

We received your emergency disclosure request dated [date]. Based on the
information provided, we are not able to make the good-faith emergency
finding required for voluntary disclosure under 18 U.S.C. Section 2702.

[Choose one or both:]
- If you can provide additional facts showing an imminent danger of death
  or serious physical injury, we will re-evaluate immediately.
- We can act quickly on a warrant, court order, or subpoena; please send
  it to subpoenaresponse@[isp].com.

In the meantime, we have preserved all records associated with
[account/identifier] as of today's date.

Thank you,

[Name]
[Title]
[ISP Name]
```

**Notes:**
- Preserving proactively costs nothing and keeps the posture cooperative.
- Keep the tone matter-of-fact, not adversarial. Most deficient emergency requests are missing paperwork, not bad faith.

---

## Template 8: Civil Subpoena Acknowledgment

Use for subpoenas issued in civil litigation (attorney-issued, not a criminal case). Civil subpoenas are an escalation trigger; this goes out only after CTO/counsel review, and the notification mechanics should be confirmed per matter.

```
[Counsel Name],

We received your subpoena in [case caption / number] on [date]. As a
broadband provider, we are required under 47 U.S.C. Section 551 to notify
the subscriber before producing personally identifiable information in
response to civil legal process.

We will notify the subscriber and, absent a motion to quash or a court
order directing otherwise, produce responsive records on or after
[date, typically 14+ days out].

Thank you,

[Name]
[Title]
[ISP Name]
```

**Notes:**
- The subscriber-notification step is what makes civil different from criminal. Do not skip it, and do not produce before the stated date.
- If the subpoena includes a request not to notify the subscriber, that alone doesn't override § 551; escalate.

---

## Template 9: Status Update / Deadline Slip

Use when the response will miss the committed SLA window. Send it before the deadline, not after; going silent is what burns the relationship.

```
[Rank] [Last Name],

A quick status update on your [warrant/subpoena] (Case [number]),
received [date]. The records pull is taking longer than expected
[optional one-line reason, e.g., "the requested window requires
retrieving archived session logs"]. We expect to have the complete
response to you by [new date].

If that timing creates a problem for your case, let us know and we
will prioritize accordingly.

Thank you,

[Name]
[Title]
[ISP Name]
```

---

## Template 10: Receipt Confirmation

Agencies frequently ask for confirmation of receipt. One line; don't commit to a date here unless you want to (the SLA table governs).

```
Receipt confirmed.

Thank you,

[Name]
```

---

## Template 11: Request Defect / Clarification Needed

Send before pulling any data when the document has a defect (Step 3 of the skill). Pick the variant; keep it to 2-4 lines.

**Variant A: Wrong IP in the warrant (amended document needed)**

```
[Rank] [Last Name],

Please note the warrant shows an IP that is not an [ISP Name] IP.
[document IP] belongs to [other provider per ARIN], while [intended IP]
(as appears in the [CSV/affidavit]) belongs to [ISP Name].
Can we get an updated warrant with the correct IP listed?

Thanks,

[Name]
```

Do not produce until the corrected document arrives. Once it does, respond with Template 1/2 referencing the corrected IP.

**Variant B: Missing date/time**

```
[Rank] [Last Name],

We need a date/time for the IP requested to narrow down your request.
Please reply, or amend the subpoena, with the date/time you are looking for.

Thank you,
```

A reply email supplying the timestamp is sufficient for subscriber-info requests; no re-issued document needed for a scope-narrowing clarification.

**Variant C: Identifier isn't ours / wrong provider**

```
[Rank] [Last Name],

We're not sure how [ISP Name] relates to the [email address / identifier]
in the subpoena. We would need an [ISP Name] IP address (with date/time)
to identify a subscriber. It's possible this was intended for a different
provider.

Thank you,
```

**Variant D: Case number mismatch**

```
[Rank] [Last Name],

The case number referenced in the subject does not match the case number
on the subpoena. Can you please confirm?

Thank you,
```

---

## Template 12: Accounts Payable Setup for Record Retrieval Fee

Use when the agency has no AP record in billing. Can be sent standalone or alongside the data response; never as a condition of producing.

```
[Rank] [Last Name],

Can you supply an accounts payable name, address, phone, and email for
invoicing the record retrieval request? It looks as though we do not have
anything in our billing system for [Agency Name] yet.

Thank you,
```

---

## Template 13: Pre-Service Inquiry Answers

Agents often email before serving anything. Short canonical answers:

**"Where do I send legal process?"**

```
Please email to subpoenaresponse@[isp].com.

Thanks,
```

**"Do you notify the customer?"**

```
Hi [Name],

It is not our procedure to alert customers.

Thanks,
```

**"Can I speak with someone by phone?"**

```
Hi [Name],

Happy to set up a call; let me know a couple of times you're available.
Just for note, any account data or details will require a signed court
order, warrant, or subpoena.

Thanks,
```

**Civil records-retrieval firm asking for "any and all records":**

```
[Name],

We are not able to provide account data or details without a signed court
order or subpoena specific to the records sought. You may submit legal
process to subpoenaresponse@[isp].com.

Thank you,
```

---

## General Guidelines

- **Attach the original warrant/subpoena** back to the response email.
- **CC the official LE contact email** on all responses for record-keeping.
- **Don't volunteer extra data.** Provide what's asked for. If they need more, they'll ask.
- **Don't editorialize.** No opinions on the case, no speculation about the subscriber.
- **Keep it to one page** of actual information. If you're writing more than that, you're over-explaining.
