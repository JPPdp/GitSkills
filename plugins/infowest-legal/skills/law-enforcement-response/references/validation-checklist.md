# Validation Checklist

Detailed validation steps for each type of legal process. Use these to confirm a document is valid before responding.

## General Validation (All Types)

These checks apply regardless of the type of legal process:

- [ ] **Document is complete.** All pages are present (check "Page X of Y" footers).
- [ ] **Document is legible.** If scanned, text is readable. If redacted, note what's missing.
- [ ] **Issuing authority is identified.** Court name, grand jury, or agency.
- [ ] **Requesting officer/agent is identified.** Name, title, agency, and contact info.
- [ ] **Target is specified.** IP address, email, account name, phone number, or other identifier.
- [ ] **Scope is clear.** The document describes what data categories are being requested.
- [ ] **ISP is correctly named.** Confirm the document is directed at your company, not someone else.
- [ ] **Case number or reference is present.** Court case number, agency case number, or both.
- [ ] **Date of issuance is present.** The document is dated.
- [ ] **Document is not expired.** Warrants have return dates; subpoenas have compliance dates.

---

## Search Warrant Validation

Search warrants are the most common and the most complex. They compel production and are backed by a judge's probable cause finding.

### Must Have
- [ ] **Caption.** Identifies the court (e.g., "In the [Nth] District Court, [County], State of [State]").
- [ ] **Judicial signature.** Signed by a judge or magistrate. Look for "/s/" with a name and title, or a wet signature.
- [ ] **Probable cause statement.** The warrant should reference an affidavit establishing probable cause, or include a probable cause finding. Common language: "I am satisfied that the affidavit(s) establish probable cause..."
- [ ] **Description of place to be searched.** For ISP records, this is typically "the computer records of [ISP name]" or "accounts associated with [identifier]."
- [ ] **Description of things to be seized.** Specific data categories being requested.
- [ ] **Return date or compliance deadline.** When the ISP must produce the data.
- [ ] **Warrant number.** Usually at the top of the document.

### Check For (May or May Not Be Present)
- [ ] **Non-disclosure order.** Language ordering the ISP not to notify the subscriber. Note the duration.
- [ ] **Seal order.** Language ordering the warrant and supporting documents to be sealed. Note the expiration.
- [ ] **Affidavit.** Sometimes attached, sometimes filed separately (especially if sealed). You don't need the affidavit to comply; the warrant itself is sufficient.
- [ ] **Specific date range.** Some warrants request "all records" while others limit to a date range.
- [ ] **Delivery instructions.** How to provide the data (encrypted media, email, portal, etc.).

### Red Flags
- Warrant is unsigned or has a stamped/copied signature that looks wrong
- Warrant is from a court with no apparent jurisdiction (e.g., a court in another state for a state warrant, though federal warrants can come from anywhere)
- Warrant was issued months ago and is only now being served (may be stale)
- "Things to be seized" section is wildly overbroad (e.g., requests all data for all customers)
- Warrant references wiretap/real-time interception (this requires a Title III order, not a standard warrant)

---

## Subpoena Validation

Subpoenas are less formal than warrants. They compel testimony or production of documents but have a lower legal standard.

### Grand Jury Subpoena
- [ ] **Issued by or on behalf of a grand jury.** Usually states "Grand Jury Subpoena" or references grand jury proceedings.
- [ ] **District or jurisdiction identified.**
- [ ] **Return date.** When to appear or produce records.
- [ ] **Requested items listed.** Note which ones InfoWest has; the CTO decides scope (`legal-framework.md`, "What This Means for ISPs").

### Administrative Subpoena
- [ ] **Issued by an authorized agency.** Must be from an agency with statutory authority to issue administrative subpoenas.
- [ ] **Statutory authority cited.** The subpoena should reference the statute authorizing it.
- [ ] **Requested items listed.** Note which ones InfoWest has; the CTO decides scope (see Grand Jury Subpoena above).

### Civil Subpoena
- [ ] **Issued in connection with civil litigation.** Different rules apply.
- [ ] **Subscriber notification is typically required** (under 47 U.S.C. § 551 for cable/broadband providers) before producing records in response to a civil subpoena.
- [ ] **Consider whether a motion to quash is appropriate** if the subpoena is overbroad or burdensome.

### Red Flags
- Subpoena requests content (email body, messages) without a warrant or court order
- "Subpoena" is actually just a letter from a detective asking for information (not valid legal process)
- Subpoena is from an attorney in a civil case but doesn't include proper subscriber notification
- Subpoena appears to be from an unauthorized entity

---

## Court Order (§ 2703(d)) Validation

These are intermediate orders, less common than warrants or subpoenas.

- [ ] **Issued by a court of competent jurisdiction.**
- [ ] **References § 2703(d)** or equivalent state statute.
- [ ] **Contains the legal finding:** "specific and articulable facts showing that there are reasonable grounds to believe" the records are "relevant and material to an ongoing criminal investigation."
- [ ] **Signed by a judge or magistrate.**
- [ ] **Compliance deadline specified.**

---

## Preservation Request Validation

Preservation requests are the simplest form of legal process. They don't compel production; they only require the ISP to hold onto data.

- [ ] **Written request** from a governmental entity (letter, fax, or email is fine).
- [ ] **Identifies the data to be preserved** (account, IP, time range).
- [ ] **From a law enforcement or governmental entity** (not a private attorney or individual).
- [ ] **Note the date received** and set a 90-day calendar reminder for expiration.

There is no judicial approval required. If a law enforcement officer sends a written preservation request, comply by preserving the identified data.

---

## Emergency Disclosure Request Validation

Emergency requests are unusual and require the ISP to make a judgment call.

- [ ] **Articulates specific facts** showing imminent danger of death or serious physical injury.
- [ ] **Identifies the requesting officer/agency.**
- [ ] **Explains why normal legal process would take too long.**
- [ ] **Your assessment:** Do the facts actually support an emergency? Is the request reasonable in scope?

If the emergency facts are vague, request more detail before disclosing. You are permitted but not required to disclose, and your good-faith assessment protects you.

---

## FBI Administrative Subpoena (FD-1035) Specifics

### Must Have
- [ ] **Form identification.** "FD-1035" with revision date (current is Rev. 2017-06-30)
- [ ] **Header.** "U.S. DEPARTMENT OF JUSTICE/FEDERAL BUREAU OF INVESTIGATION SUBPOENA"
- [ ] **Subpoena number.** Top of page 1
- [ ] **Case number.** Format: `NNN[L]-XX-NNNNNNN` (classification-fieldoffice-serial); see `fbi-case-number-decoder.md`
- [ ] **Statutory citation.** 18 U.S.C. § 3486, often with reference to Public Law 106-544 §5(a)
- [ ] **Compliance location.** Should be a real FBI field office address (verify on fbi.gov)
- [ ] **Three pages.** Cover letter (page 1), authorization text (page 2), terminology (page 3)
- [ ] **Signed by Supervisory Special Agent or higher.** Look for "S/" or wet signature with name and title
- [ ] **Issue date.** "Issued this Nth day of Month, Year"

### Check For
- [ ] **Non-disclosure language.** Usually a request rather than a court-ordered NDO under § 3486. Honor the request the same way.
- [ ] **Delivery method.** Personal appearance or "in lieu of" email to a specific agent.
- [ ] **Scope.** List the requested items and note which ones InfoWest has; the CTO decides scope.

### Red Flags
- Form revision date doesn't match the current FD-1035 revision
- Signing official is below SSA (regular SAs aren't typically authorized to issue § 3486 subpoenas)
- Compliance address doesn't match any real FBI field office
- Classification code in the case number doesn't align with § 3486's authorizing predicates AND the agent can't explain why during verification
- Email response address uses a lookalike domain (`fbigov.com`, `fbi-gov.us`) rather than `fbi.gov`

---

## Authenticity Verification (All Types)

A facially valid document is not enough. The FBI has documented growing fraud activity involving stolen `.gov` email credentials being used to send forged subpoenas to ISPs and tech companies. The forged document can look perfect because the scammer has access to a legitimate email account at a real police department or agency.

### Internet Research Step

Before responding to any legal process, do these checks:

- [ ] **Verify the issuing agency exists** and the field office/jurisdiction is correct (search the agency's official `.gov` site)
- [ ] **Verify the compliance address** matches a real office of the issuing agency
- [ ] **Verify the form number and revision date** are current (search the form number on the agency site)
- [ ] **Verify the statutory citation** is real and authorizes the type of compulsion being demanded
- [ ] **Verify the email domain** is the agency's actual official domain (not a lookalike)

Note: a working agent typically has no public internet presence. This is expected, not a red flag. Only senior officials (SACs, ASACs, PIOs) typically appear in press releases.

### Out-of-Band Verification Call (Required for All Legal Process)

This is the single most important validation step. The document might look real but be forged; only a phone call to an independently-sourced number proves it.

- [ ] **Look up the agency's phone number on their official `.gov` website.** Do NOT use any phone number on the subpoena.
- [ ] **Call that number.** Confirm:
  - The named officer/agent works at that office
  - The subpoena/case number is real and was issued
  - The serving agent is who they say they are
- [ ] **Ask the agent to call you back at your published main number.** This is a second independent verification channel.
- [ ] **Check email authentication** (SPF, DKIM, DMARC) when the agent replies via email. Failed authentication on an alleged `.gov` sender is the scam.
- [ ] **Document the verification call** in your subpoena tracker: date, time, person spoken with, what was confirmed.

A real agent will expect and welcome this step. A scammer will fail it.

---

## Jurisdiction Notes

For state-level legal process (warrants, court orders, subpoenas from state courts):
- The issuing court should generally have jurisdiction where the ISP operates or where the crime occurred.
- Utah courts have jurisdiction over Utah ISPs.
- Out-of-state warrants: Some states have enacted laws allowing their warrants to be served on out-of-state providers (e.g., California Penal Code § 1524.2). Check whether the issuing state's law authorizes this.

For federal legal process:
- Federal warrants and grand jury subpoenas can be issued from any federal district court.
- Federal court orders and administrative subpoenas may have specific jurisdictional requirements.

When in doubt about jurisdiction, comply while noting the concern, or consult counsel.
