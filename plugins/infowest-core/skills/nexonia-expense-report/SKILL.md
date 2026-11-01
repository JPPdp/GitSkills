---
name: nexonia-expense-report
description: >-
  Work a monthly Nexonia (BoB expenses) corporate-card report end to end: code each line's
  category and department from the user's prior reports, find invoices and receipts in Gmail,
  Apple Mail or ~/Downloads, attach them through Claude in Chrome, mark unobtainable ones
  "No receipt", and submit only when told. Use whenever the user mentions Nexonia, their
  expense report, Amex or company-card charges, coding expenses to departments, or attaching
  receipts or invoices to expenses, or a report the approver returned or rejected, even without
  naming Nexonia. NOT for approving other people's reports (nexonia-approvals).
---

# Nexonia monthly expense report

A cardholder's monthly report can hold dozens of lines: subscriptions, equipment,
contractors, hotels and meals. Two jobs make it slow:

- **Coding.** Each line needs the category and department accounting used for that merchant
  before.
- **Receipts.** Invoices are scattered across mailboxes and vendor portals.

Do the coding first. It's quick and gives you the final line list to match receipts against.

Don't trust the categories Nexonia auto-fills on imported card lines. It guesses from
merchant codes (a paging service lands in "Telephone & Internet", a marketplace order in
"Office Supplies"), and accounting expects them recoded. Code every line from history, even
when the default looks plausible.

## Setup

- **Browser.** Use Claude in Chrome. Only its `file_upload` tool can fill Nexonia's file
  inputs; the built-in browser can code lines but can't attach receipts.
  - The user signs in to Nexonia themselves, so never type their password.
  - Open the report from the list; it opens in a modal.
- **Helpers.** Paste `references/nexonia-helpers.js` into one `javascript_tool` call. Paste
  it again after any page reload.
  - `__list()` prints every line as `#|date|vendor|category|department|total|ok/MISSING`.
  - `__missing()` lists the lines still flagged for a missing receipt.
- **Working folder.** Collect receipts in a `<Month> receipts/` folder in the working
  directory, named `NN-Vendor-detail.pdf` where NN is the line number, so the user keeps a
  copy of everything attached.

## 1. Build the coding baseline

- Open the user's last 2–3 submitted reports and note how each recurring merchant was coded,
  project included.
- If the user keeps a personal notes file or memory with their merchant map, start from it
  and only check what's new.
- Ask in one batch about what history can't settle, and collect the memo facts (step 2)
  at the same time so the user answers once:
  - **Lodging and travel:** who traveled and why (event, job), which also sets the
    department.
  - **New merchants.**
  - **Sharp cost changes.**
- Offer to save the answers to the user's own notes so next month needs fewer questions.
  Keep that map out of shared skills, because it names people and vendors.

## 2. Code every line

For each line: `await __openEdit(n)`, then `await __pick('Category:', '<label>')`, then
`await __pick('Department:', '<label>')` (and `'Project:'` when history used one), then
`__setMemo('<note>')`, then `await __save()`. `__pick` retries a slow popup and returns
`FAIL ...` rather than leaving the field blank; don't save a line that got one.

**Write a memo on every line.** Approvers screen reports line by line, and a blank memo turns
every hotel night and large charge into a question. One short line answering who and why is
enough, and it doesn't repeat the vendor name:
- **Lodging and travel:** guest names and purpose, e.g. "J. Doe, A. Roe: tower climbing
  class" or "WISPA conference, room 2 of 3".
- **Contractor paid by card or PayPal:** the invoice number or dates and the work, e.g.
  "Conduit placement invoice 10/27–11/7". Card payments to a contractor can sidestep 1099
  tracking, so say so to the user if they don't already know accounting is aware.
- **Equipment coded as an asset:** what it is and where it's going, e.g. "Spare
  switches for core refresh".
- **Recurring subscriptions:** the service and period, e.g. "Monthly DPI license, Nov".
  Note when a charge jumped and why.

Take places and plan names from the receipt, not the card descriptor: payment processors
print their own city (a parking charge descriptor read "Reno" for a Las Vegas garage), and
the approver checks the memo against the attached receipt.

`__setMemo` appends to the imported text rather than replacing it, because the list view
reads the vendor from that text.

- Use the exact option text as the label.
- Customer and location usually carry over correctly. Imported lines get the no-project
  code (`ZZZ.NO.PROJECT...`), so set the project wherever history used one.
- Fiber Fast Homes costs on an InfoWest card go to project **FFH Interco Due to IW**,
  tax included, so Accounting can bill them back to FFH. Split a shared charge when only
  part of it is FFH's.
- Calls to `javascript_tool` time out after about 45 s. Do a handful of lines per call, or
  start a detached loop that logs to `window.__log` and poll it. A `__pick` that retries
  can take about 9 s, so once one has, go one line per call.
- When `__pick` returns `NOOPT`, the suggest box didn't filter. Retype the value (an extra
  keystroke usually fixes it) or check the label. Some options carry a trailing space, which
  is why the helper compares trimmed text.
- Make sure `__save()` returned `saved` before opening the next line. A form left open turns
  the next Action → Edit into a native `confirm()` that freezes the page.
- When `__setMemo` returns `NOMEMO`, the form has no visible description box. Take a
  screenshot to find the field rather than guessing.
- Finish by reading `__list()` back and checking every line, memo included.

### Split a shared charge

A seat-based bill (an AI team plan, a shared SaaS) is split so each department, and FFH,
carries its own seats.
- **Price from this month's invoice.** Take seat counts and unit prices from the invoice,
  not from an earlier report's split: tiers get repriced, and a wrong unit price means
  redoing every sub-line.
- **Per sub-line:** its seats at list price plus the invoice's tax rate. Round each, and
  let the largest department take the remainder so the sub-lines total the charge exactly.
  Open seats go to the department that owns the account.
- **Mid-month seat adds** arrive as separate small prorated invoices. When every seat is
  charged as a full month in the split, code them to the owning department.

In Nexonia:
1. `__pick` the line's category and save it, then click **Split Item** in the edit form.
   It raises a native `confirm()` that freezes Claude in Chrome. Ask the user to click OK.
2. In the Split Panel Editor, click **Add Split Item**, then per sub-line run
   `await __splitAdd(project, department, '<amount>', note)`, passing `true` as a fifth
   argument on the last one so it saves with Save and Close. Each Save and New pre-fills
   the remainder (`remaining <x>`), which tells you the math is on track. `PICK ...` means
   nothing was saved: fix the label and rerun. `CHECK ...` means the form didn't visibly
   move on (an even split, or a rejected save): screenshot before going on. Then check
   `__splitRows()` sums to the charge and save the editor.
3. Attach the invoice in the split editor (Add Receipts → Upload, then OK and link).
   `__missing()` no longer reports a split line, so check it yourself.

Sub-lines have no Action menu. To change one later, `await __openSplitParent('$<total>')`,
then `await __editSplit(i)` and `await __splitTotal('<amount>')`.

## 3. Find receipts

Match on **amount and date**, not vendor alone. Vendors send reminders, next month's bill
and duplicate folios, and only one of them belongs to the charge.

**Gmail connector.**
- Find threads with `search_threads`, then read them with `get_thread`. Use MINIMAL, and
  FULL_CONTENT only when you need the attachment list.
- Download with `download_gmail_attachment`, passing `attachmentIndex` when it asks for one.
- When the receipt is only the email body (payment confirmations, usage bills), save each
  as `<NN>-<vendor>.eml`: `From:`, `Date:` and `Subject:` lines, a blank line, then the
  thread's plain-text body. Run `scripts/eml_to_pdf.py` on that folder, as for Apple Mail.
- Check sent mail too: users forward folios to travel contacts or AP.
- Anthropic's mail comes back empty through the connector, and Claude in Chrome can't open
  claude.ai settings. Ask the user to download the invoices from claude.ai's Billing page.
  Each mid-month seat change is its own invoice.

**Apple Mail (macOS).** Mail.app is the practical way in: `~/Library/Mail` is
privacy-protected (Full Disk Access only) and Spotlight returns nothing. The bundled scripts drive it.
- **List headers:** `osascript scripts/list_mailbox.applescript "<account>" 40 INBOX > "<Month> receipts/inbox.tsv"`.
  - Keep the TSV in the receipts folder, not loose in the working directory: it lists
    every message header in that mailbox.
  - A big Inbox takes minutes, so run it in the background.
  - Grep the TSV for vendor names and sender addresses. Billing senders often lack the
    vendor's name.
  - A nested folder needs its parent as the fourth argument. Mail errors with -1728 if you
    skip it.
- **Export:** `osascript scripts/export_mail_sources.applescript <emlDir> "<account>" 40 INBOX - <id> …`
  (background). Use `-` as the parent for a top-level mailbox.
- **Convert:** `python3 -I scripts/eml_to_pdf.py <emlDir> <outDir>`.
  - It keeps PDF attachments as they are.
  - It converts Office attachments to PDF through LibreOffice, since Nexonia only takes
    PDF, JPG, PNG or GIF. That step needs LibreOffice and Python 3.10+ (macOS's built-in
    `python3` is 3.9; use a Homebrew `python3.12`). Without them it warns and does the rest.
  - It prints email-only receipts to PDF with scripts, images and network blocked.
  - An email forwarded as an attachment becomes its own `<id>-fwdN.eml` and is converted too.
- **Check:** read each result (the Read tool, or `pdftotext -layout` if installed) and
  confirm the amount before using it.

**~/Downloads.** For portal-only vendors, the user downloads the invoice. Read the newest
file and confirm the amount. If it hasn't arrived, say so rather than guessing.

**Matching patterns:**
- **Autopay bills** (phone carriers): a statement is charged weeks after it closes. The line
  matches the statement whose autopay date equals the charge date. That month's "your bill
  is ready" email is next month's charge.
- **Hotel folios:** match by room number and total, and expect duplicates. A folio total can
  exceed the card charge when part was paid another way; the card payment line is what has
  to match.
- **Rideshare:** the receipt total can include credits; the card payment line matches.
- **Several "order receipts" for one order:** use the one whose final total, after tax
  exemption or adjustments, equals the charge.

## 4. Attach receipts

Run one `browser_batch` per line:

1. `javascript_tool`: `await __openUpload(n)`. The memo it returns confirms the vendor.
2. `find`: "File #1 file input button in Upload dialog". Refs change every time, so find it
   fresh.
3. `file_upload` with that ref and the absolute path.
4. `javascript_tool`: `await __finish()`. It clicks OK, accepts "Link these N receipts?" (a
   multi-page PDF becomes N receipts) and saves.

You can chain the next line's steps 1 and 2 into the same batch.

After each line, check that `formOpen=false` and that `all=` grew. Before accepting a link
prompt, check the receipts panel shows Not linked (0), so a stray receipt never lands on the
wrong line.

When no receipt can be had (the vendor closed the account, say) and the user agrees, run
`await __openEdit(n)`, then `__noReceipt()`, then `await __save()`. The form takes a few
seconds to close.

Finish with `__missing()`, which should come back empty.

## 5. Submit, only when the user says so

- Submitting sends the report to the approver and can't be undone from here. Act only on an
  explicit instruction, and first say what's still missing.
- Clicking **Submit** raises a native `confirm()` that freezes Claude in Chrome (CDP
  timeouts). Ask the user to click OK in Chrome, then verify:
  - the Approver column has appeared,
  - the Submit button is gone,
  - Manage Receipts still shows the full count.
- The report list's items/receipts count can read `/0` right after submitting. That's a
  stale count, not lost receipts.
- Close the Chrome tab you opened.

## When the approver returns the report

A rejection arrives from noreply@nexonia.com as "Nexonia Expense Action Required: <name> -
Expenses have been returned to submitter". Its body names who returned it, quotes their
**Comment**, and lists every returned line as date, category and amount. Find it in Gmail
(`from:noreply@nexonia.com "returned to submitter"`) or the user's other mailbox. Mail
where the user is only cc'd is someone else's report: tell the user what it asks, but don't
fix another person's report.

1. Read the comment and do exactly what it asks. Most returns are one specific fix (recode
   a line, add a memo, attach a missing receipt), and lines the approver didn't mention
   stay as they are.
2. Match the comment to report lines by date and amount from the email list, since the
   list doesn't give line numbers.
3. Collect any facts the fix needs from the user in one batch. Receipts help less than
   you'd expect: hotel folios booked under the cardholder's name often lack the guest's.
4. Make the fixes with the same helpers. Returned lines need their receipts again only if
   `__missing()` says so.
5. Read `__list()` back, then resubmit only when the user says to, as in step 5. Tell the
   user what changed so they can reply to the approver if needed.

## Report back

Keep it short:
- what was coded, and any line still without a memo,
- where the receipts came from,
- a table of any lines still missing a receipt, with the reason,
- the report total, and whether it was submitted.
