// Nexonia approval-view helpers. Paste into one javascript_tool call with a report open from
// the Approvals tab. Re-paste after a page reload.
//
// Row cells seen on the approval view: [3]=paperclip (empty when no receipt), [5]=approver,
// [6]=date, [7]=line #, [9]=project, [10]=category, [11]=memo (card text, then the
// submitter's note after " | " when it was added by the nexonia-expense-report helpers),
// [12]=department, [17]=total. Run __cells() to confirm before trusting these.
//
// Only visible rows with the card's "Vendor:" text are read in full. Rows without it are only
// counted (see below), so __prescreen() starts with the counts: compare its items with the
// queue's lines count before approving.
//
// Split lines: a card charge split across departments shows as a parent row (checkbox,
// paperclip and total, but no line number or "Vendor:" text) followed by one row per piece
// (card text, its own line number, no checkbox, no paperclip). Rows are read in order: a
// checkbox-less card row is a piece only right after a parent, and prints the parent's
// receipt as "parent:rcpt" or "parent:none". Nexonia counts the parent, not the pieces, as an
// item. Any other row with a checkbox and an amount but no card text is a non-card line
// (out-of-pocket, mileage): counted, and listed at the end for screening from a screenshot.
//
// The extension cuts results off near 1,000 characters, so __prescreen() pages by length:
// call it again with the start it gives ("more: __prescreen(n)") until it says "end".
//
// Return plain strings: the extension blocks results that look like query strings, so
// "=", "&" and "?" are replaced with spaces.
//
// The block keeps the consts local, so the file can be pasted again without a reload.
{
const clean = s => s.replace(/\s+/g, ' ').trim().replace(/[=&?]/g, ' ');
const leaf = r => r.offsetParent && r.querySelectorAll('tr').length === 0;
const isCard = r => /Vendor:/.test(r.innerText) && r.querySelectorAll('td').length > 17;
const box = r => r.querySelector('td input[type=checkbox]');
const clip = r => {
  const t = r.querySelectorAll('td');
  return t.length <= 17 ? 'unk' : t[3].querySelectorAll('img,span,div,i,svg').length ? 'rcpt' : 'none';
};
// The last amount in the row: the total column is the right-most one.
const lastAmount = r => (r.innerText.match(/\$[\d,]+\.\d\d/g) || []).pop();

window.__rows = () => [...document.querySelectorAll('tr')].filter(r => leaf(r) && isCard(r));

window.__cells = () => {
  const r = __rows()[0];
  return r ? [...r.querySelectorAll('td')].map((x, i) => i + ':' + clean(x.innerText).slice(0, 30)).join(' | ')
    : 'no line rows';
};

// The submitter's own memo. The nexonia-expense-report helpers append it after " | ". Without
// that separator the note can't be told apart from the card text, so return the raw memo's
// tail marked "raw:" and let the reader judge.
const note = memo => {
  const i = memo.indexOf(' | ');
  return i >= 0 ? memo.slice(i + 3) : 'raw:' + memo.slice(-60);
};

const parseLine = (r, receipt, piece) => {
  const c = [...r.querySelectorAll('td')].map(x => x.innerText.replace(/\s+/g, ' ').trim());
  const vendor = ((c[11].match(/Vendor: ([^(]*?)(\(|Description| \| |$)/) || [])[1] || '').trim();
  return { n: parseInt(c[7]) || 0, date: c[6].replace(/^\w+, /, ''), vendor, project: c[9],
    category: c[10], dept: c[12].replace(/^BOB-/, ''), total: c[17], receipt, approver: c[5],
    memo: note(c[11]), piece, row: r };
};

// One pass over the line table, in order: card lines, split parents (with their pieces) and
// non-card lines.
const scan = () => {
  const first = __rows()[0];
  const out = { lines: [], parents: [], other: [] };
  if (!first) return out;
  const rows = [...first.closest('table').querySelectorAll('tr')].filter(leaf);
  let parent = null;
  rows.forEach((r, i) => {
    if (isCard(r)) {
      const piece = !box(r) && parent;
      const l = parseLine(r, piece ? 'parent:' + parent.receipt : clip(r), !!piece);
      if (piece) parent.pieces.push(l); else parent = null;
      out.lines.push(l);
      return;
    }
    parent = null;
    const total = lastAmount(r);
    if (!box(r) || !total) return;
    const next = rows[i + 1];
    if (next && isCard(next) && !box(next)) {
      parent = { row: r, total, receipt: clip(r), pieces: [] };
      out.parents.push(parent);
    } else out.other.push({ row: r, total, text: clean(r.innerText).slice(0, 60) });
  });
  out.lines.sort((a, b) => a.n - b.n);
  return out;
};

// Same vendor and amount within 7 days: a possible double charge worth a question. A split
// charge takes its first piece's vendor and date, and its parent's total.
const dupes = (lines, parents) => {
  const day = d => Date.parse(d) / 864e5;
  const items = lines.filter(l => !l.piece).map(l => ({ label: '#' + l.n, ...l }))
    .concat(parents.filter(p => p.pieces.length).map(p => ({ label: 'split #' + p.pieces[0].n,
      vendor: p.pieces[0].vendor, date: p.pieces[0].date, total: p.total })));
  if (items.some(x => isNaN(day(x.date)))) return 'not checked (dates unparsed)';
  const out = [];
  items.forEach((a, i) => items.slice(i + 1).forEach(b => {
    if (a.vendor && a.vendor === b.vendor && a.total === b.total &&
        Math.abs(day(a.date) - day(b.date)) <= 7) out.push(`${a.label} and ${b.label} ${a.vendor} ${a.total}`);
  }));
  return out.join('; ') || 'none';
};

window.__prescreen = (start = 0, budget = 900) => {
  const { lines, parents, other } = scan();
  const items = lines.filter(l => !l.piece).length + parents.length + other.length;
  let out = clean(`${lines.length} card lines read, ${parents.length} split parent(s),` +
    ` ${other.length} non-card line(s), ${items} items (compare with the queue count)`);
  const fmt = l => clean([l.n, l.date, l.vendor.slice(0, 22), l.project.slice(0, 20),
    l.category.slice(0, 20), l.dept.slice(0, 14), l.total, l.receipt, l.approver,
    l.memo.slice(0, 70)].join('|'));
  let i = start;
  for (; i < lines.length; i++) {
    const s = fmt(lines[i]);
    if (i > start && out.length + s.length + 1 > budget) break;
    out += '\n' + s;
  }
  const tail = '\n' + clean('end. Possible duplicates: ' + dupes(lines, parents)) +
    (parents.length ? '\n' + clean('Split parents: ' + parents.map(p =>
      `${p.total} ${p.receipt} (#${p.pieces.map(l => l.n).join(',')})`).join('; ')) : '') +
    (other.length ? '\n' + clean('Non-card lines, screen from a screenshot: ' +
      other.map(o => o.text).join('; ')) : '');
  if (i < lines.length || (i > start && out.length + tail.length > budget)) {
    return out + `\nmore: __prescreen(${i})`;
  }
  return out + tail;
};

// How many items are checked for Approve / Reject (lines, split parents and non-card lines;
// pieces have no checkbox of their own).
window.__checked = () => {
  const { lines, parents, other } = scan();
  const boxes = [...lines.map(l => l.row), ...parents.map(p => p.row), ...other.map(o => o.row)]
    .map(box).filter(Boolean);
  return boxes.filter(b => b.checked).length + ' of ' + boxes.length + ' items checked';
};
}

'approval helpers loaded';
