# Legal Framework Reference

## Table of Contents
1. [Federal: Stored Communications Act (SCA)](#federal-stored-communications-act)
2. [Federal: FBI Administrative Subpoenas (§ 3486)](#federal-fbi-administrative-subpoenas)
3. [Federal: Cost Reimbursement](#federal-cost-reimbursement)
4. [Federal: Preservation Requests](#federal-preservation-requests)
5. [Federal: Emergency Disclosures](#federal-emergency-disclosures)
6. [Federal: Voluntary Disclosure Restrictions](#federal-voluntary-disclosure-restrictions)
7. [Federal: Non-Disclosure Orders](#federal-non-disclosure-orders)
8. [Utah State Law](#utah-state-law)
9. [ISP Safe Harbor](#isp-safe-harbor)

---

## Federal: Stored Communications Act

The Stored Communications Act (18 U.S.C. §§ 2701-2712) is the primary federal statute governing law enforcement access to stored electronic communications held by service providers.

### Tiered Disclosure Under § 2703

**§ 2703(a) - Content (stored 180 days or less):**
Requires a search warrant issued on probable cause. This is the highest standard.

**§ 2703(b) - Content (stored more than 180 days or held for storage/processing):**
Can be compelled by search warrant, OR by a § 2703(d) court order or administrative subpoena with prior notice to the subscriber. In practice, most law enforcement agencies use warrants for all content to avoid the notice requirement and potential challenges.

**§ 2703(c)(1) - Non-content records (transactional data, logs, metadata):**
Can be compelled by search warrant, court order under § 2703(d), or administrative subpoena. Includes session logs, connection records, IP assignment data.

**§ 2703(c)(2) - Basic subscriber information:**
Can be compelled by any of the above, including a simple subpoena. Covers:
- Name
- Address
- Local and long distance telephone connection records (toll records)
- Records of session times and durations
- Length of service and types of service utilized
- Telephone or instrument number (or other subscriber number/identity including temporarily assigned network address)
- Means and source of payment (including credit card or bank account number)

### What This Means for ISPs

For most law enforcement requests involving IP address lookups:
- **InfoWest's handling (2026-11-12):** every request goes through the CTO. Once a subpoena, search warrant, or court order is validated, InfoWest provides the records it asks for that InfoWest actually has; for requested items InfoWest doesn't keep, say so. The tiers above describe the statute, not a cap InfoWest applies by instrument type. Open scope questions (for example stored mail content) are pending with the CTO.
- A **warrant** is required for any stored content (email, voicemail, etc.)

In practice, search warrants are the most common instrument because they cover everything, and law enforcement prefers to avoid the notice requirements of lesser legal process.

---

## Federal: FBI Administrative Subpoenas

FBI administrative subpoenas are issued under **18 U.S.C. § 3486** (Public Law 106-544, § 5(a), enacted 2000). They are issued by the FBI itself, not by a court or grand jury, and don't require judicial approval. The form is **FD-1035**.

### Authorizing Predicates

§ 3486 authority is limited. The statute on its face allows administrative subpoenas in investigations of:

1. **Federal health care offenses** (whoever the AG designates as the issuing authority)
2. **Sexual exploitation or abuse of children** (18 U.S.C. §§ 1201, 1591, 2241(c), 2242, 2243, 2251, 2251A, 2252, 2252A, 2260, 2421, 2422, 2423) where the victim is under 18
3. **Threats against persons protected by the Secret Service** (§ 3056(a)(5), (6))

**Important nuance:** Post-9/11 amendments and other statutes have expanded administrative subpoena authority for terrorism investigations through different mechanisms (e.g., National Security Letters under § 2709). The page-2 "Authorization" text printed on the FD-1035 form lists the original § 3486 predicates but the FBI uses similar administrative subpoenas in other contexts under separate statutory authority. If a § 3486 subpoena arrives with a case classification that doesn't obviously align with the printed predicates (e.g., a domestic terrorism case classification 266), this is worth clarifying during the verification call but isn't on its own evidence of fraud.

### Scope of What § 3486 Can Compel

Limited to records and other things relevant to the investigation, equivalent to § 2703(c)(2) basic subscriber information for ISPs:
- Subscriber name, address, length of service
- Local and long-distance connection records, session times and durations
- Means and source of payment
- Temporarily assigned network addresses (IP assignments)
- Type of service used

§ 3486 **cannot** compel content of wire or electronic communications. The terminology page of the FD-1035 explicitly disclaims any request for communication content.

### Recognizing FD-1035

- Title: "U.S. DEPARTMENT OF JUSTICE/FEDERAL BUREAU OF INVESTIGATION SUBPOENA"
- Form number: FD-1035 (with revision date, currently Rev. 2017-06-30)
- Three pages: cover with directive, statutory authorization (page 2), terminology explanation (page 3)
- Signed by an SSA or higher, on behalf of the AG's designated authority
- Includes both subpoena number and case number

### Non-Disclosure Under § 3486

§ 3486 itself does not include a statutory non-disclosure mechanism. FBI subpoenas often include a "REQUEST not to disclose" notice in the cover letter, but this is voluntary; to compel non-disclosure, the FBI must obtain a separate § 2705(b) order. As a matter of cooperative practice, honor the request.

### Validation Specifics

- Confirm the signing official is an SSA or higher (not a regular SA)
- Confirm the form revision date is current
- Confirm the case classification aligns with the authorizing predicate (or be prepared to ask about it during verification)
- The compliance location should be a real FBI field office address (verifiable on fbi.gov)

---

## Federal: Cost Reimbursement

**18 U.S.C. § 2706** provides that a governmental entity obtaining records under §§ 2702, 2703, or 2704 shall pay the provider for "reasonably necessary" costs "directly incurred in searching for, assembling, reproducing, or otherwise providing such information."

**Fee determination:**
- Amount is set by mutual agreement between the ISP and the government entity
- If they can't agree, the court that issued the order decides
- The ISP can seek reimbursement for direct costs (labor, media, postage)
- The government can demand a detailed cost accounting if the fee seems unreasonable

**Exception:**
Reimbursement does not apply to telephone toll records and telephone listings obtained under § 2703, unless the court finds the request is "unusually voluminous in nature or otherwise caused an undue burden."

**Practical note:** Many small ISPs charge a flat fee (often $50-$200) per request for basic subscriber lookups and log pulls. Larger or more complex requests may justify higher fees. There is no federally mandated fee schedule; it's negotiated.

---

## Federal: Preservation Requests

**18 U.S.C. § 2703(f):** A provider shall, upon request of a governmental entity, "take all necessary steps to preserve records and other evidence in its possession" pending issuance of further legal process.

- Preservation period: **90 days**
- Can be extended for an additional 90 days upon renewed request
- Does NOT compel production; it only requires the ISP to not delete the data
- The government must follow up with proper legal process (warrant, subpoena, etc.) to actually obtain the data
- Preservation requests can be informal (letter, fax, email from LE) but should be in writing

**ISP obligation:** When you receive a preservation request, take a snapshot of the relevant data and hold it. This includes data that might otherwise be purged by normal retention policies. If the 90-day period expires without follow-up legal process, the ISP's preservation obligation ends (though the data isn't required to be deleted).

---

## Federal: Emergency Disclosures

**18 U.S.C. § 2702(b)(8) and (c)(4):** A provider MAY (but is not required to) voluntarily disclose customer records or content to a governmental entity if the provider "in good faith, believes that an emergency involving danger of death or serious physical injury to any person requires disclosure without delay."

**Key points:**
- This is VOLUNTARY, not compelled
- The ISP must make its own good-faith assessment of the emergency
- Law enforcement should articulate specific facts showing imminent danger
- The ISP is protected from liability if the disclosure is made in good faith
- If the facts don't support an emergency, the ISP can (and should) require formal legal process
- Document your assessment and reasoning if you make an emergency disclosure

---

## Federal: Voluntary Disclosure Restrictions

**18 U.S.C. § 2702(a):** A provider of electronic communication service or remote computing service shall NOT knowingly divulge the contents of a communication or customer records EXCEPT as authorized by the statute.

This means ISPs cannot simply hand over customer data on request. Legal process or a statutory exception (emergency, consent, etc.) is required.

---

## Federal: Non-Disclosure Orders

**18 U.S.C. § 2705(b):** A court may order the ISP to delay notifying the subscriber about the legal process if notification would:
- Endanger the life or physical safety of an individual
- Cause flight from prosecution
- Result in destruction of or tampering with evidence
- Result in intimidation of potential witnesses
- Otherwise seriously jeopardize an investigation or unduly delay a trial

The delay period is typically 90 days but can be longer. The court can extend it.

When an NDO is in place, the ISP must not:
- Notify the subscriber
- Flag the account in any customer-visible way
- Disclose the existence of the legal process to the subscriber or their representatives

---

## Utah State Law

### Utah Code § 77-23c (Electronic Information or Data Privacy)

Utah has its own electronic communications privacy statute that works alongside the federal SCA.

**§ 77-23c-102: Warrant required for disclosure.**
For criminal investigations, law enforcement may NOT obtain (without a search warrant issued on probable cause):
- Location information, stored data, or transmitted data of an electronic device
- Electronic information transmitted by the owner to a provider of remote computing service or through an electronic communication service

This is broadly consistent with (and in some respects stricter than) the federal SCA.

**§ 77-23c-103: Exceptions.**
Warrant is NOT required when:
- The device owner consents
- Emergency situation involving imminent risk of death or serious bodily injury
- The device is reported stolen
- The data is voluntarily provided by the device owner
- The data is available from a source other than a provider of electronic communication service or remote computing service
- The data is obtained pursuant to a valid search incident to arrest
- Federal law authorizes the search

**Provider liability protection:**
A provider (and its officers, employees, agents) may not be held liable for providing information in good faith reliance on the terms of a warrant, or for voluntary disclosure in emergency situations.

**Notification to subscriber:**
Under Utah law, law enforcement that executes a warrant under § 77-23c-102 must serve the owner with notice within 90 days after the data is obtained (but no later than 3 days after the investigation concludes). This notification can be delayed by court order.

### Utah Code § 77-23b (Interception of Communications)

Utah's wiretap statute, roughly parallel to federal Title III. Real-time interception of communications requires a court order with enhanced requirements beyond a standard search warrant.

### Utah Code § 77-23a (Pen Registers and Trap and Trace Devices)

Covers real-time collection of addressing information (who is communicating with whom, without content). Requires a court order.

### State Courts

Utah's District Courts are organized into eight judicial districts. Search warrants and court orders will come from the district court with jurisdiction over the county where the ISP operates or where the crime occurred. Know which judicial district covers your area so you can quickly validate jurisdiction on incoming legal process.

---

## ISP Safe Harbor

**18 U.S.C. § 2703(e):** No cause of action shall lie against any provider for providing information, facilities, or assistance in accordance with the terms of a court order, warrant, subpoena, statutory authorization, or certification under Chapter 121.

**Utah Code § 77-23c-102(5):** Similarly protects providers from liability for good-faith compliance with warrants or authorized emergency disclosures.

**Practical meaning:** If you receive valid legal process and comply with it in good faith, you're protected from civil liability from the subscriber. This safe harbor is one reason why validating the legal process is important; compliance with invalid or defective process may not be protected.
