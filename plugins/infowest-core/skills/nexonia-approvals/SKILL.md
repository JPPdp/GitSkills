---
name: nexonia-approvals
description: >-
  Pre-screen and act on Nexonia (BoB expenses) reports waiting on the user as approver: read
  every line through Claude in Chrome, flag missing memos and receipts, inconsistent coding
  and unexplained purchases, draft a return comment, then approve or return only on the
  user's word. Use whenever the user mentions Nexonia approvals, "expenses to approve",
  approving or rejecting an expense report, reviewing an employee's card charges, or a
  pre-screen of expenses, even without naming Nexonia. NOT for filing the user's own report
  (nexonia-expense-report).
---

# Nexonia approvals

An approver's job is to catch what accounting will ask about: lines with no business
purpose, missing receipts, coding that doesn't fit the merchant. Reading 9–40 lines by hand is
where that slips. Read them all, hand the user a short list of real questions, and let them
decide. Approving and returning are both the user's call: never act on a report until they
say which.

## Setup

- **Browser.** Claude in Chrome. The user signs in to Nexonia themselves (often SSO). Never
  type a password.
- **Queue.** Open `https://system.nexonia.com/assistant/approval/showApproval.do` (the
  Approvals tab; it redirects to BoB's regional host). Each row is a report: code, employee,
  title, dates, `lines/receipts` count, submission date, total. "There are no expense reports
  to display" means nothing is waiting.
- **Open a report** by clicking its code. It opens in a modal with Approve and Reject buttons
  above the line table.
- **Helpers.** Paste `references/approval-helpers.js` into one `javascript_tool` call after
  the report is open. `__cells()` prints one row's cells so you can confirm positions first.

## 1. Pre-screen

Run `__prescreen()`. It starts with the card lines, split parents, non-card lines and items
it found, then prints each line as
`#|date|vendor|project|category|department|total|receipt|approver|memo`, a page at a time
(the extension truncates results near 1,000 characters): call the `more: __prescreen(n)` it
gives until it says `end`, where it lists possible duplicates, split parents with their
receipt, and non-card lines.
- **Check the items count** against the report's `lines/receipts` count in the queue. A charge
  split across departments counts once (its parent row) though its pieces print as separate
  lines with receipt `parent:rcpt` or `parent:none` (the parent's paperclip). Non-card lines
  (out-of-pocket, mileage) are counted but not read: screen them from a screenshot. A
  remaining gap means rows the helper missed.
- **Memo**: a note added by the `nexonia-expense-report` helpers shows on its own. Any other
  memo shows as `raw:` plus the end of the description. Read it: if it's only card text
  (reference number and date), the line has no memo.
- **Receipt**: before trusting the column, confirm one `rcpt` and one `none` line against a
  screenshot of the paperclip column.
- **Approver**: only lines routed to the user are theirs to question.

Look for:
- **No memo.** The most common return reason. Lodging needs who stayed and why, meals need the
  purpose and who attended, equipment needs what it's for.
- **No receipt.** `receipt` is `none` when the line has no paperclip (`parent:none` when a
  split piece's parent has none). Nexonia doesn't always flag these in red, possibly because a
  receipt policy exempts small charges. Say that rather than calling it a violation.
- **Inconsistent coding.** The same merchant and project coded to different departments or
  categories within the report.
- **Merchant that doesn't fit the category.** The card description carries the merchant type
  (e.g. "BOOK STORES" on an Office Supplies line). Mention it, don't assume.
- **Large or unusual charges** for that person, and contractor labor paid by card or PayPal
  (it can sidestep 1099 tracking).
- **Possible duplicates.** Same vendor and amount within a week (the helper lists them). Two
  subscriptions or a double charge: ask.
- **Who benefits.** A line whose memo names the approver (a seat, a meal) is better approved by
  someone else. Also personal plans on top of company seats for the same tool, seats paid for
  but unused, and charges from a personal account.
- **A resubmission.** If the report was returned earlier, find that email
  (`from:noreply@nexonia.com "returned to submitter"`) and check the requested fix was made.

To show the user a receipt, click the line's paperclip: a viewer opens below the table, and
the `zoom` action makes the receipt readable. A split piece has no paperclip; open its
parent's. Click by `find` ref rather than coordinates from `getBoundingClientRect`, which
don't match the screenshot's scale.

Report back as a short table of issues with line numbers, plus what looks fine. Then draft a
return comment that asks for specific fixes by line, so the submitter can act on it without
writing back.

## 2. Approve or return, only on the user's word

- **Select the lines first.** Approve and Reject act on checked lines. Clicking either with
  nothing checked shows "There are no selected items to approve or reject." Tick the header
  checkbox to select every line, and confirm `__checked()` selected them all. Lines with no
  checkbox (e.g. routed to another approver) aren't in its count.
- **Approve:** click the Approve button above the line table (the report has a second one
  lower down), then OK on "Approve all the selected items that need your approval?". These
  warnings are in-page dialogs, not browser popups, so Claude in Chrome can click them; a
  native `confirm()` would freeze the tab instead. Click OK by `find` ref: an OK clicked by
  coordinates once closed the dialog without saving the approval.
- **Return:** click Reject and enter the comment the user approved. Nexonia emails it to the
  submitter as "Expenses have been returned to submitter". (Not yet run through this skill:
  take a screenshot at each step and confirm the comment field before submitting.)
- **Verify:** reload the queue. The report should be gone from it. If it's still listed,
  reopen it: lines still unchecked and pending mean the approval didn't save, so select and
  approve again.
- Close the Chrome tab you opened.
