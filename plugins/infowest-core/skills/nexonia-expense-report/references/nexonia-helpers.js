// Nexonia (b.na2.system.nexonia.com) page helpers. Paste the whole file into one
// javascript_tool call on the report page (report open in its modal). They live on
// window, so they survive between calls until the page reloads; re-paste after a reload.
//
// Cell positions shift: the red "missing receipt" column exists only while some line still
// lacks a receipt, so the same report moves every cell one left once the last receipt is
// attached (and a fully receipted past report starts that way). __col() finds cells from
// anchors that hold in both layouts: the date cell, the memo cell (holds "Vendor: ...")
// and the total in the last cell.
//
// Return short plain strings from javascript_tool, never innerHTML. The extension blocks
// results that look like URLs or query strings ("[BLOCKED: Cookie/query string data]"),
// and card descriptors or labels with "&" or "=" can trip it too. Return line numbers and
// booleans, or read a screenshot; don't disguise the text to get past the filter.

const sleep = ms => new Promise(r => setTimeout(r, ms));
window.__sleep = sleep;

window.__rows = () => [...document.querySelectorAll('tr')].filter(r =>
  /Vendor:/.test(r.innerText) && r.querySelectorAll('td').length > 8 && r.querySelectorAll('tr').length === 0);

window.__field = label => {
  const l = [...document.querySelectorAll('td,div,span,label')].find(e =>
    e.offsetParent && e.children.length === 0 && e.innerText.trim() === label);
  if (!l) return null;
  const row = l.closest('tr');
  return row && row.querySelector('input[type=text]');
};

// Cell indexes for one row: {date, num, project, category, memo, department, total, flag}.
// flag is -1 when the report has no missing-receipt column. Its presence is inferred from
// the date sitting at 6 rather than 5, which holds in both views seen (approver column
// present); if __missing() disagrees with the paperclips on screen, check __cells().
window.__col = r => {
  const t = [...r.querySelectorAll('td')].map(x => x.innerText.trim());
  const date = t.findIndex(x => /^\w{3}, \d\d\/\d\d\/\d{4}$/.test(x));
  const memo = t.findIndex(x => /Vendor:/.test(x));
  return { date, num: date + 1, project: memo - 2, category: memo - 1, memo, department: memo + 1,
    total: t.length - 1, flag: date === 6 ? 2 : -1 };
};
// "NOANCHOR" when the date or memo anchor wasn't found, rather than reading the wrong cell.
window.__cell = (r, name) => {
  const c = __col(r);
  if (c.date < 0 || c.memo < 0) return 'NOANCHOR';
  return r.querySelectorAll('td')[c[name]].innerText.replace(/\s+/g, ' ').trim();
};
window.__isMissing = r => { const f = __col(r).flag; return f >= 0 && !!r.querySelectorAll('td')[f].querySelector('.cursorPointer'); };

// "i:text" for every cell of the first line, for when __col() looks wrong on a new view.
window.__cells = () => [...__rows()[0].querySelectorAll('td')]
  .map((x, i) => i + ':' + x.innerText.replace(/\s+/g, ' ').trim().slice(0, 30)).join(' | ');

window.__memo = () => { const t = [...document.querySelectorAll('textarea')].find(t => t.offsetParent); return t && t.value; };

const vis = t => [...document.querySelectorAll('a,button,div,td,span')].filter(e =>
  e.offsetParent && e.children.length === 0 && e.innerText && e.innerText.trim() === t);
window.__vis = vis;

// One line per item: "#|date|vendor|category|department|total|RECEIPT?"
window.__list = () => __rows().map(r => {
  const v = ((__cell(r, 'memo').match(/Vendor: ([^(]*?)(\(|Description)/) || [])[1] || '').trim();
  return [__cell(r, 'num'), __cell(r, 'date').replace(/^\w+, /, ''), v, __cell(r, 'category'),
    __cell(r, 'department'), __cell(r, 'total'), __isMissing(r) ? 'MISSING' : 'ok'].join('|');
}).join('\n');

window.__missing = () => __rows().filter(__isMissing)
  .map(r => __cell(r, 'num')).sort((a, b) => a - b).join(',');

// Open line <num> in the edit form (Action -> Edit). Resolves true once the form is up.
// Split sub-lines have no Action menu: edit them from the parent's split editor.
window.__openEdit = async num => {
  const r = __rows().find(r => __cell(r, 'num') === String(num));
  const act = r && [...r.querySelectorAll('a')].find(a => a.innerText.trim().startsWith('Action'));
  if (!act) return false;
  act.click();
  await sleep(400);
  const edit = [...document.querySelectorAll('*')].find(e => e.offsetParent && e.children.length === 0 && e.innerText && e.innerText.trim() === 'Edit');
  if (!edit) return false;
  edit.click();
  for (let i = 0; i < 20; i++) { await sleep(300); if (__field('Department:')) return true; }
  return false;
};

// Set a GWT SuggestBox (Category:, Department:, Project:) to an exact option label.
// Returns the label once the field holds it. A slow popup can leave the field blank, and
// the line then saves without a department, so it retries with longer waits and returns
// "NOOPT ..." (no option matched: check the label) or "FAIL ..." rather than a blank.
window.__pick = async (label, value) => {
  let got = '';
  for (const wait of [900, 1800, 3000]) {
    const inp = __field(label);
    inp.focus(); inp.click(); await sleep(300);
    inp.value = value;
    for (const t of ['keydown', 'keypress', 'input', 'keyup']) inp.dispatchEvent(new KeyboardEvent(t, { bubbles: true, key: 'a', keyCode: 65 }));
    inp.dispatchEvent(new Event('input', { bubbles: true }));
    await sleep(wait);
    const it = [...document.querySelectorAll('td.item,td.highlightLine,div.item')].filter(e => e.offsetParent && e.innerText.trim() === value);
    if (!it.length) { got = 'NOOPT'; continue; }
    const o = it[it.length - 1];
    for (const t of ['mouseover', 'mousedown', 'mouseup', 'click']) o.dispatchEvent(new MouseEvent(t, { bubbles: true }));
    await sleep(700);
    got = __field(label).value.trim();
    if (got === value) return got;
  }
  // Report what the field holds now, which an earlier attempt may have left behind.
  const now = __field(label).value.trim();
  return (got === 'NOOPT' ? 'NOOPT ' : 'FAIL ') + label + value + ' got ' + JSON.stringify(now);
};

// Save and Close the open edit form; waits until it is gone.
window.__save = async () => {
  vis('Save and Close')[0].click();
  for (let i = 0; i < 20; i++) { await sleep(400); if (!__field('Department:')) break; }
  await sleep(1200);
  return __field('Department:') ? 'STILL OPEN' : 'saved';
};

// Open line <num>, then Add Receipts -> Upload. Next: find "File #1 file input button
// in Upload dialog" and call file_upload with that ref, then __finish().
window.__openUpload = async num => {
  const ok = await __openEdit(num); await sleep(800);
  const a = [...document.querySelectorAll('a')].find(e => e.offsetParent && e.innerText.trim() === 'Add Receipts');
  if (!a) return 'noAdd:' + ok;
  a.click(); await sleep(500);
  const u = [...document.querySelectorAll('a')].find(e => e.offsetParent && e.innerText.trim() === 'Upload');
  if (!u) return 'noUpload';
  u.click(); await sleep(1200);
  return 'files:' + [...document.querySelectorAll('input[type=file]')].filter(e => e.offsetParent).length +
    ' memo:' + (__memo() || '').slice(0, 80);
};

// Click OK in the Upload dialog, accept "Link receipts? Yes" (multi-page PDFs become several
// receipts), then Save and Close. Check linked/all grew and formOpen is false.
window.__finish = async () => {
  const ok = vis('OK').pop(); if (!ok) return 'noOK';
  ok.click();
  let linked = '';
  for (let i = 0; i < 30; i++) {
    await sleep(500);
    if (/Link receipts/.test(document.body.innerText) && vis('Yes').length) {
      linked = (document.body.innerText.match(/link these (\d+) receipts?/i) || [])[1] || '?';
      vis('Yes').pop().click(); await sleep(1500); break;
    }
    if (i > 6 && ![...document.querySelectorAll('input[type=file]')].some(e => e.offsetParent)) break;
  }
  await sleep(1500);
  const L = (document.body.innerText.match(/Linked \((\d+)\)/) || [])[1];
  const A = (document.body.innerText.match(/All \((\d+)\)/) || [])[1];
  const s = vis('Save and Close')[0]; if (!s) return 'noSave';
  s.click(); await sleep(2500);
  return 'saved linkPrompt=' + linked + ' linked=' + L + ' all=' + A + ' formOpen=' + !!__field('Department:');
};

// Append a business-purpose note to the open line's description (the visible textarea,
// labelled "Description:" when the label is found). Keeps the imported text, since the
// list view's "Vendor:" text comes from it, and skips the note if it's already there.
// Follow with __save().
window.__setMemo = note => {
  const lab = [...document.querySelectorAll('td,div,span,label')].find(e =>
    e.offsetParent && e.children.length === 0 && /^(Description|Memo):$/.test(e.innerText.trim()));
  const t = (lab && lab.closest('tr') && lab.closest('tr').querySelector('textarea')) ||
    [...document.querySelectorAll('textarea')].find(x => x.offsetParent);
  if (!t) return 'NOMEMO';
  if (!t.value.includes(note)) t.value = t.value.trim() ? t.value.trim() + ' | ' + note : note;
  for (const ev of ['input', 'change', 'blur']) t.dispatchEvent(new Event(ev, { bubbles: true }));
  return t.value;
};

// Mark the open line "Receipt: No" (vendor gone, no receipt obtainable). Follow with __save().
window.__noReceipt = () => {
  const lab = [...document.querySelectorAll('td,div,span,label')].find(e => e.offsetParent && e.children.length === 0 && e.innerText.trim() === 'Receipt:');
  const sel = lab.closest('tr').querySelector('select');
  sel.value = 'false'; sel.dispatchEvent(new Event('change', { bubbles: true }));
  return sel.value;
};

// --- Split a shared charge (one card line across departments) ---
// The Split Item button raises a native confirm() that only the user can answer, so these
// start once the Split Panel Editor is open.

// In the "Add Expense Item" form the editor opens (Add Split Item, then each Save and New):
// set project, department and amount (a string, e.g. '120.50'), append a note to the
// imported memo, then Save and New, or Save and Close when last is true.
// Resolves "remaining <x>" (the amount Nexonia pre-fills in the next form), "closed" after
// the last one, "PICK ..." when a pick failed (nothing saved: fix the label and rerun), or
// "CHECK ..." when the form didn't visibly move on (an even split, or a rejected save:
// screenshot before going on).
window.__splitAdd = async (project, department, amount, note, last = false) => {
  amount = String(amount);
  const p = await __pick('Project:', project);
  const d = await __pick('Department:', department);
  if (p !== project || d !== department) return 'PICK ' + p + ' / ' + d;
  const t = __field('Total:'); t.focus(); t.value = amount;
  for (const ev of ['input', 'change', 'keyup', 'blur']) t.dispatchEvent(new Event(ev, { bubbles: true }));
  const m = [...document.querySelectorAll('textarea')].filter(x => x.offsetParent).pop();
  if (!m.value.includes(note)) m.value = m.value.trim() ? m.value.trim() + ' | ' + note : note;
  for (const ev of ['input', 'change', 'blur']) m.dispatchEvent(new Event(ev, { bubbles: true }));
  if (last) {
    vis('Save and Close').pop().click();
    for (let i = 0; i < 20; i++) { await sleep(500); if (!__field('Total:')) return 'closed'; }
    return 'CHECK still open after Save and Close';
  }
  vis('Save and New').pop().click();
  let moved = false;
  for (let i = 0; i < 20; i++) { await sleep(500); const n = __field('Total:'); if (n && n.value !== amount) { moved = true; break; } }
  await sleep(1000);
  const rest = (__field('Total:') || {}).value;
  return (moved ? 'remaining ' : 'CHECK remaining ') + rest;
};

// Reopen the split editor of an already split line. Its parent row shows no memo (so no
// line number to __openEdit by); find it by its total, e.g. '$1,234.56'. Returns
// "AMBIGUOUS" when two rows carry that total (open the right one from a screenshot).
window.__openSplitParent = async total => {
  const hits = [...document.querySelectorAll('tr')].filter(r => r.offsetParent && r.querySelectorAll('tr').length === 0 &&
    r.innerText.includes(total) && !/Vendor:/.test(r.innerText) && [...r.querySelectorAll('a')].some(a => a.innerText.trim().startsWith('Action')));
  if (hits.length > 1) return 'AMBIGUOUS';
  const r = hits[0];
  if (!r) return false;
  [...r.querySelectorAll('a')].find(a => a.innerText.trim().startsWith('Action')).click();
  await sleep(500);
  [...document.querySelectorAll('*')].find(e => e.offsetParent && e.children.length === 0 && (e.innerText || '').trim() === 'Edit').click();
  for (let i = 0; i < 20; i++) { await sleep(300); if (__splitRows().length) return true; }
  return false;
};

// The sub-lines listed in the open Split Panel Editor.
window.__splitRows = () => [...document.querySelectorAll('tr')].filter(r => r.offsetParent &&
  r.querySelectorAll('tr').length === 0 && [...r.querySelectorAll('a')].some(a => a.innerText.trim() === 'Actions'));

// Open sub-line <i> (0-based, as listed) for editing; then __splitTotal() to change its amount.
window.__editSplit = async i => {
  const row = __splitRows()[i];
  if (!row) return false;
  [...row.querySelectorAll('a')].find(a => a.innerText.trim() === 'Actions').click();
  await sleep(700);
  const edit = [...document.querySelectorAll('*')].filter(e => e.offsetParent && (e.innerText || '').trim() === 'Edit').pop();
  if (!edit) return false;
  for (const t of ['mouseover', 'mousedown', 'mouseup', 'click']) edit.dispatchEvent(new MouseEvent(t, { bubbles: true }));
  for (let k = 0; k < 15; k++) { await sleep(300); if (__field('Total:')) return true; }
  return false;
};

// Set the open sub-line's amount and save it, leaving the split editor open.
window.__splitTotal = async amount => {
  const t = __field('Total:'); t.focus(); t.value = amount;
  for (const ev of ['input', 'change', 'keyup', 'blur']) t.dispatchEvent(new Event(ev, { bubbles: true }));
  await sleep(300);
  vis('Save and Close').pop().click();
  for (let i = 0; i < 20; i++) { await sleep(400); if (!__field('Total:')) break; }
  await sleep(800);
  return __field('Total:') ? 'STILL OPEN' : 'saved';
};

'helpers loaded';
