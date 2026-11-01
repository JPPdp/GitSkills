// Lumen Ticketing & Scheduled Maintenance webhook -> NOC routing.
// Pure functions, shared by the n8n Code nodes (pasted in by build_workflow.js) and the local tests.
// Payload shapes: Lumen spec "Ticketing and Scheduled Maintenance" 4.0.5:
//   outboundTroubleTicketNotificationsV3, outboundPctTicketNotificationsV2 (potential trouble),
//   outboundScheduledMaintenanceNotificationsV2 and OutboundServiceInventoryNotificationsV1.

// Carrier IDs are written several ways ("69.KJFS.111111..MS", "69/KJFS/111111//MS", "400000001").
// Compare on the longest digit run (the circuit serial), falling back to the squashed string.
function circuitKey(id) {
  const s = String(id || '').toUpperCase();
  const runs = s.match(/\d{5,}/g);
  if (runs) return runs.sort((a, b) => b.length - a.length)[0];
  return s.replace(/[^A-Z0-9]/g, '');
}

// Spec statuses: Scheduled, Postponed, Cancelled, Completed. Match whole words so a value such as
// "Extended" isn't read as completed.
const CANCELLED = /^\s*cancel/i;
const COMPLETED = /^\s*completed?\b/i;

// The spec documents only "Outage" as an impactType. Treat other wording as an outage only when it
// says so and isn't negated ("No Outage Expected", "Potential Outage").
function isOutageImpact(impact) {
  const t = String((impact && impact.impactType) || '');
  if (CANCELLED.test((impact && impact.status) || '')) return false;
  if (/\b(no|none|not|non|potential|possible)\b/i.test(t)) return false;
  return /outage|down|hit/i.test(t);
}

function normalize(body) {
  const b = body || {};
  if (b.schedMaintId || /Maintenance/i.test(b.apiName || '')) {
    const windows = b.windows || [];
    const impacts = b.serviceImpacts || [];
    const w = windows.find(x => !CANCELLED.test(x.status || '')) || windows[0] || {};
    const status = String(b.status || w.status || '');
    return {
      kind: 'maintenance',
      lumenId: b.schedMaintId,
      status,
      cancelled: CANCELLED.test(status),
      completed: COMPLETED.test(status),
      summary: b.summary || '',
      windowStart: w.startDate || null,
      windowEnd: w.endDate || null,
      windows: windows.filter(x => x.startDate && x.endDate && !CANCELLED.test(x.status || ''))
        .map(x => ({ start: x.startDate, end: x.endDate })),
      circuits: impacts.map(i => ({
        id: i.circuitId, alt: i.altCircuitId, impact: i.impactType || '',
        durationMin: i.durationMs ? Math.round(i.durationMs / 60000) : null,
        a: i.aLocation || '', z: i.zLocation || '',
      })),
      outage: impacts.some(isOutageImpact),
      dedupeKey: `lumen-maint-${b.schedMaintId}`,
    };
  }
  if (Array.isArray(b.serviceInventory) || /Service Inventory/i.test(b.apiName || '')) {
    // Lumen's daily push of every ticketable service. No change flag: compare with the last push.
    const services = (b.serviceInventory || []).map(x => ({
      id: x.serviceId, alt: x.parentServiceId, impact: '',
      product: [x.product, x.bandwidth].filter(Boolean).join(' '),
      a: x.aCity || '', z: x.zCity || '', ban: x.billAccountId || '',
    }));
    return { kind: 'inventory', lumenId: null, status: `${services.length} services`, circuits: services,
             outage: false, dedupeKey: `lumen-inventory-${new Date().toISOString().slice(0, 10)}` };
  }
  if (b.ticket && (/potential/i.test(b.ticketType || '') || /Potential/.test(b.apiName || ''))) {
    // Lumen's monitoring saw trouble on our service. We dismiss it or convert it to a real ticket.
    const note = (b.notesHistory || []).slice(-1)[0] || {};
    return {
      kind: 'potential',
      lumenId: b.ticket,
      status: b.notificationType || '',
      created: /created/i.test(b.notificationType || ''),
      // As for trouble tickets, "Auto Close" only schedules a close; the task stays open until it closes.
      closed: /ticket closed|dismiss/i.test(b.notificationType || ''),
      summary: [b.product, b.bandwidth, b.symptom].filter(Boolean).join(' · '),
      symptom: b.symptom || '',
      latestNote: note.noteContent || '',
      circuits: [{ id: b.serviceIdentifier, alt: b.ticketCreatedOn, impact: b.symptom || '' }],
      outage: /down|outage|hard/i.test(b.symptom || ''),
      dedupeKey: `lumen-pct-${b.ticket}`,
    };
  }
  if (b.ticket) {
    const note = (b.notesHistory || []).slice(-1)[0] || {};
    return {
      kind: 'ticket',
      lumenId: b.ticket,
      status: b.notificationType || '',
      // "Auto Close" only schedules a close (autoCloseDate) unless we reply; "Ticket Closed" follows
      // when it really closes, so only that resolves the page.
      closed: /ticket closed/i.test(b.notificationType || ''),
      autoClose: /auto close/i.test(b.notificationType || ''),
      ticketType: b.ticketType || '',
      summary: [b.product, b.bandwidth, b.symptom].filter(Boolean).join(' · '),
      parentTicket: b.parentTicketId || null,
      latestNote: note.noteContent || '',
      nextUpdate: b.nextUpdateTime || b.nextUpdateComment || null,
      circuits: [{ id: b.serviceIdentifier, alt: b.ticketCreatedOn, impact: b.symptom || '' }],
      outage: /down|outage|hard/i.test(b.symptom || ''),
      dedupeKey: `lumen-ticket-${b.ticket}`,
    };
  }
  return { kind: 'unknown', dedupeKey: null, circuits: [], raw: Object.keys(b) };
}

// netbox: results of /api/circuits/circuits/ (provider Lumen + Century Link).
// A cid may hold two Lumen IDs ("448657440/448657441": a DIA and its wave): index each of its longest
// digit runs too, after every record's own key, so a record's own key wins (as netbox_aliases() in lumen.py).
function matchCircuits(n, netbox) {
  const byKey = new Map();
  for (const c of netbox || []) byKey.set(circuitKey(c.cid), c);
  for (const c of netbox || []) {
    const runs = String(c.cid || '').match(/\d{5,}/g) || [];
    const longest = Math.max(0, ...runs.map(r => r.length));
    for (const r of runs) if (r.length === longest && !byKey.has(r)) byKey.set(r, c);
  }
  return n.circuits.map(ci => {
    const c = byKey.get(circuitKey(ci.id)) || byKey.get(circuitKey(ci.alt));
    const term = t => (t && t.termination && (t.termination.name || t.termination.display)) || '';
    return {
      ...ci,
      netboxId: c ? c.id : null,
      netboxCid: c ? c.cid : null,
      description: c ? (c.description || '') : '',
      aSite: c ? term(c.termination_a) : '',
      zSite: c ? term(c.termination_z) : '',
      netboxUrl: c ? `https://netbox.infowest.com/circuits/circuits/${c.id}/` : null,
    };
  });
}

// Inventory push vs the stored baseline and NetBox. store: { rows: [{id, alt}], partialSize } from workflow
// static data (null on the first push). Compared per service (serviceId): Lumen sends one row per
// component, and a child service under an existing parent has its own serviceId.
// A push under half the baseline is treated as partial (no removals, baseline kept) unless the push
// before it was also that small: a shrink that repeats is real and becomes the new baseline.
// next is what to store; the workflow saves it only after the ClickUp step succeeds.
function inventoryDiff(matched, store) {
  const key = m => circuitKey(m.id);
  const services = [...matched.reduce((acc, m) => {
    const k = key(m), had = acc.get(k);
    if (!had || (!had.netboxId && m.netboxId)) acc.set(k, m);
    return acc;
  }, new Map()).values()];
  const previous = store && Array.isArray(store.rows) ? store.rows : null;
  const now = new Set(services.map(key));
  const before = new Set((previous || []).map(key));
  const small = !!previous && services.length < previous.length / 2;
  const lastSmall = store && store.partialSize;
  const repeated = small && !!lastSmall && Math.abs(services.length - lastSmall) <= Math.max(2, lastSmall * 0.1);
  const partial = small && !repeated;
  return {
    first: !previous,
    partial,
    services,
    added: previous ? services.filter(m => !before.has(key(m))) : [],
    removed: previous && !partial ? previous.filter(m => !now.has(key(m))) : [],
    notInNetbox: services.filter(m => !m.netboxId),
    next: partial ? { rows: previous, partialSize: services.length }
                  : { rows: services.map(m => ({ id: m.id, alt: m.alt })), partialSize: null },
  };
}

// Decide what the NOC gets:
//   page  - PagerDuty trigger: a Lumen ticket that says the service is down
//   resolve - PagerDuty resolve: that ticket closed ("Auto Close" is only logged: the ticket is still open)
//   task  - ClickUp task: maintenance with an outage on one of our circuits (the workflow updates the
//           open task tagged with dedupeKey, or creates one)
//   close - ClickUp: maintenance cancelled or completed
//         also: a new potential trouble (Lumen-detected), and an inventory push that changed
//   log   - everything else (non-impacting maintenance, ticket and potential-trouble updates,
//           an unchanged inventory push)
// Potential troubles never page: Lumen saw something, but our own monitoring pages if it's real.
function route(n, matched, diff) {
  if (n.kind === 'inventory') return routeInventory(n, matched, diff || inventoryDiff(matched, null));
  const known = matched.filter(m => m.netboxId);
  const unknown = matched.filter(m => !m.netboxId);
  const fmt = t => (t ? new Date(t).toLocaleString('en-US', { timeZone: 'America/Denver', dateStyle: 'medium', timeStyle: 'short' }) + ' MT' : 'TBD');
  const lines = matched.map(m =>
    `• ${m.netboxCid || m.id}${m.netboxId ? ` (${m.aSite} → ${m.zSite})` : ' (not in NetBox)'}` +
    `${m.impact ? ` — ${m.impact}` : ''}${m.durationMin ? `, ~${m.durationMin} min` : ''}`);

  let action = 'log';
  if (n.kind === 'ticket') action = n.closed ? 'resolve' : (n.autoClose ? 'log' : (n.outage ? 'page' : 'log'));
  if (n.kind === 'maintenance') action = (n.cancelled || n.completed) ? 'close' : (n.outage ? 'task' : 'log');
  if (n.kind === 'potential') action = n.closed ? 'close' : (n.created ? 'task' : 'log');

  const title = n.kind === 'maintenance'
    ? `Lumen maint ${n.lumenId}: ${fmt(n.windowStart)} – ${fmt(n.windowEnd)}${n.outage ? ' (OUTAGE)' : ''}`
    : n.kind === 'potential'
      ? `Lumen sees trouble (potential ${n.lumenId}): ${n.summary}`
      : `Lumen ticket ${n.lumenId}: ${n.status} — ${n.summary}`;
  const body = [
    n.summary && n.kind === 'maintenance' ? n.summary : null,
    `Status: ${n.status}`,
    n.kind === 'ticket' && n.parentTicket ? `Parent (network) ticket: ${n.parentTicket}` : null,
    n.kind !== 'maintenance' && n.latestNote ? `Latest Lumen note: ${n.latestNote}` : null,
    n.kind === 'ticket' && n.nextUpdate ? `Next update: ${n.nextUpdate}` : null,
    'Circuits:', ...lines,
    unknown.length ? `⚠ ${unknown.length} circuit(s) not found in NetBox — add them or check the ID.` : null,
    ...known.map(m => m.netboxUrl),
    n.kind === 'potential' ? [
      '',
      'Lumen opened this from its own monitoring. Check our side, then either:',
      `  lumen.py ticket-dismiss ${shellId(n.lumenId, '<ticket ID>')} --note "No trouble seen on our side" --submit`,
      `  lumen.py ticket-convert ${shellId(n.lumenId, '<ticket ID>')} --service ${shellId(matched[0] && matched[0].id, '<parentServiceId>')} --symptom "<from ticket-metadata>" --note "..." --submit`,
    ].join('\n') : null,
    maintSilence(n, action),
  ].filter(Boolean).join('\n');

  return { action, title: title.slice(0, 250), body, dedupeKey: n.dedupeKey, outage: !!n.outage,
           knownCount: known.length, unknownCount: unknown.length };
}

// ---- polling (when Lumen's webhooks aren't set up): the notification feed carries the same bodies.
// Window: from the last successful poll minus 10 minutes of overlap; identifiers already seen are skipped.
function pollWindow(store, nowMs) {
  const last = store && store.lastPoll ? Date.parse(store.lastPoll) : nowMs - 24 * 3600 * 1000;
  return { createdAfter: new Date(last - 10 * 60 * 1000).toISOString().replace(/\.\d{3}Z$/, 'Z'),
           pollStarted: new Date(nowMs).toISOString() };
}

// Throws (so the poll window doesn't move) when Lumen reports an error as a 200 with dataException, or
// when the page holds fewer notifications than totalRecords says exist.
function newNotifications(summaryResponse, seen) {
  const body = (summaryResponse && summaryResponse.ExternalApiGetNotificationSummaryResponse) || summaryResponse || {};
  const errs = body.dataException || [];
  if (errs.length) throw new Error(`Lumen notifications: ${JSON.stringify(errs).slice(0, 300)}`);
  const all = body.notificationSummary || [];
  if (body.totalRecords != null && Number(body.totalRecords) > all.length)
    throw new Error(`Lumen notifications: ${body.totalRecords} in the window, one page holds ${all.length}; read the rest with lumen.py tickets`);
  const known = new Set(seen || []);
  const fresh = all
    .filter(x => x.identifier && !known.has(x.identifier))
    .sort((a, b) => String(a.createdTime).localeCompare(String(b.createdTime)));
  return { fresh };
}

// The poll state after notices `ids` finished a success path (PagerDuty, ClickUp or log). freshIds: every
// identifier "New notifications" returned this run. lastPoll moves to pollStarted only once all of them are
// seen, so a notice whose step failed keeps the window open and is read again next poll; seen stops the
// others repeating. Empty ids return the store unchanged.
function commitSeen(lumenPoll, ids, freshIds, pollStarted) {
  const store = lumenPoll || {};
  if (!ids || !ids.length) return store;
  const all = [...(store.seen || [])];
  const have = new Set(all);
  for (const id of ids) if (!have.has(id)) { have.add(id); all.push(id); }
  const next = { ...store, seen: all.slice(-1000) };
  if ((freshIds || []).every(id => have.has(id))) next.lastPoll = pollStarted;
  return next;
}

function bodyFromDetail(detailResponse) {
  const d = (detailResponse && detailResponse.ExternalApiGetNotificationDetailResponse) || detailResponse || {};
  return d.ticket || d.change || null;
}

// details[i] is the detail read for notice ids[i]. A notice with no ticket/change body has nothing downstream
// that can fail, so it goes in noBody to be marked seen at once; index pairs each item back to its detail.
function detailBodies(details, ids) {
  const items = [], noBody = [];
  (details || []).forEach((d, index) => {
    const body = bodyFromDetail(d);
    if (body) items.push({ index, body, pollIds: [ids[index]] });
    else noBody.push(ids[index]);
  });
  return { items, noBody };
}

// Several notices for one maintenance in a single poll would each find no task and each create one:
// keep the last 'task' item per dedupeKey (they arrive oldest first). It carries every merged notice's
// pollIds, so all of them are marked seen once that one task update succeeds.
function lastTaskPerKey(items) {
  const last = new Map(), ids = new Map();
  items.forEach((r, i) => {
    if (r.action !== 'task') return;
    last.set(r.dedupeKey, i);
    ids.set(r.dedupeKey, [...(ids.get(r.dedupeKey) || []), ...(r.pollIds || [])]);
  });
  return items.flatMap((r, i) => r.action !== 'task' ? [r]
    : last.get(r.dedupeKey) === i ? [{ ...r, pollIds: ids.get(r.dedupeKey) }] : []);
}

// ---- ClickUp upsert / close by dedupe tag
function openTaskFor(tasksResponse, dedupeKey) {
  const tag = String(dedupeKey || '').toLowerCase();
  return ((tasksResponse && tasksResponse.tasks) || []).find(t =>
    (t.tags || []).some(x => String(x.name).toLowerCase() === tag) &&
    !/closed|done|complete/i.test((t.status && (t.status.type || t.status.status)) || '')) || null;
}

function closeComment(r) {
  return [`Closed by the Lumen flow: ${r.title}`, r.body].filter(Boolean).join('\n\n');
}

// ---- our own alerts: a PagerDuty v3 webhook for an Icinga incident, plus that incident's alerts
// (GET /incidents/{id}/alerts). Icinga's details are read under several key spellings; failing that,
// the incident title ("HOST/SERVICE is CRITICAL" or "SERVICE on HOST is CRITICAL").
function alertFromPagerDuty(event, alertsResponse) {
  const e = (event && event.event) || event || {};
  const data = e.data || {};
  const alert = ((alertsResponse && alertsResponse.alerts) || [])[0] || {};
  const det = (alert.body && (alert.body.details || (alert.body.cef_details || {}).details)) || {};
  const pick = (...ks) => { for (const k of ks) if (det[k]) return String(det[k]); return ''; };
  let host = pick('host', 'hostname', 'host_name', 'HOSTNAME', 'Host');
  let service = pick('service', 'service_name', 'SERVICEDESC', 'servicedesc', 'Service');
  const output = pick('output', 'service_output', 'SERVICEOUTPUT', 'plugin_output', 'Output');
  const title = String(data.title || '');
  if (!host || !service) {
    const on = title.match(/^(.+?) on (\S+) is [A-Z]+/);          // "SERVICE on HOST is CRITICAL"
    const slash = !on && title.match(/^([^\s/]+)\/(.+?) is [A-Z]+/); // "HOST/SERVICE is CRITICAL"
    if (on) { service = service || on[1]; host = host || on[2]; }
    if (slash) { host = host || slash[1]; service = service || slash[2]; }
  }
  return { incidentId: data.id || null, eventType: e.event_type || '', serviceId: (data.service || {}).id || '',
           host, service, output, since: data.created_at ? Date.parse(data.created_at) : null, title };
}

// Our monitoring saw a port go down (an Icinga alert as PagerDuty or n8n gets it: host, service, output).
// Returns the `lumen.py ticket-draft` command for the NOC, or null when the alert isn't about an interface
// or a carrier circuit. The command never submits: it drafts, a person reads it and runs ticket-open --submit.
// The label must stand alone: 'VCID 1234567' (a pseudowire) is not a circuit ID.
const CID_RES = [
  /Lumen\s*(?:SLC\s*UNI\s*)?CID\s*[:#]?\s*([0-9]{7,})/i,
  /(?<![A-Za-z])(?:CLCID|CircuitID|Circuit\s*ID|CID)\s*[:#/]?\s*([0-9]{2}[./][A-Z]{4}[./][0-9]{5,7}(?:[./]{1,2}[A-Z]{2,4})?)(?![0-9A-Za-z])/i,
  /(?<![A-Za-z])(?:CLCID|CircuitID|Circuit\s*ID|CID)\s*[:#/]?\s*([A-Z]{2}\/[A-Z]{4}\/[0-9]{5,7}\/[A-Z]{3,4})(?![0-9A-Za-z])/i,
  /(?<![A-Za-z])(?:CLCID|CircuitID|Circuit\s*ID|CID)\s*[:#/]\s*([A-Z]{4}[0-9]{4,})/i,
  /(?<![A-Za-z])ServiceID\s*#\s*([0-9]{7,})/i,
  /(?<![A-Za-z])(?:CLCID|CircuitID|Circuit\s*ID|CID)\s*[:#/]?\s*([0-9]{7,})/i,
];
const IF_RE = /(?<![A-Za-z0-9])((?:TwentyFiveGigE|TenGigabitEthernet|TenGigE|HundredGigE|FortyGigE|GigabitEthernet|Bundle-Ether|Te|Hu|Gi|Fo|BE)\d+(?:\/\d+)*(?:\.\d+)?)(?![0-9/])/;

function cidFromText(text) {
  for (const rx of CID_RES) {
    const m = String(text || '').match(rx);
    if (m) return m[1].replace(/[./]+$/, '');
  }
  return null;
}

function circuitDownCommand(alert) {
  const a = alert || {};
  const text = [a.service, a.display_name, a.output].filter(Boolean).join(' ');
  // Icinga's last_state_change is epoch seconds; Date wants milliseconds. An unreadable time is left out.
  const raw = typeof a.since === 'string' && /^\d+(\.\d+)?$/.test(a.since) ? Number(a.since) : a.since;
  const when = raw == null || raw === '' ? null : new Date(typeof raw === 'number' && raw < 1e12 ? raw * 1000 : raw);
  const started = when && !isNaN(when) ? ` --started ${when.toISOString().replace(/\.\d{3}Z$/, 'Z')}` : '';
  const cid = cidFromText(text);
  if (cid) return `lumen.py ticket-draft --circuit ${shellArg(cid, '<circuit ID>')}${started}`;
  const m = text.match(IF_RE);
  if (m && a.host) {
    return `lumen.py ticket-draft --device ${shellArg(a.host, '<host>')} --interface ${shellArg(m[1], '<interface>')}${started}`;
  }
  return null;
}

// The PagerDuty note for an Icinga incident on a carrier circuit. It only suggests the command: the draft
// checks for maintenance and open Lumen tickets, and nothing is sent to Lumen until someone runs ticket-open.
function circuitDownNote(cmd) {
  return ['If this is a Lumen circuit, draft the Lumen ticket (checks maintenance and open tickets; never submits):',
          `  ${cmd}`].join('\n');
}

// The Icinga downtime commands for the NOC. Dry run first; --yes schedules (or removes) it.
// Downtimes are tagged [lumen-maint-<id>], so a reschedule re-run replaces them and a cancel removes them.
// Every window goes in one command: a re-run replaces all of the maintenance's downtimes.
// The scheduling task also carries the --cancel command, in case the close notice never reaches the flow.
function maintSilence(n, action) {
  if (n.kind !== 'maintenance' || !n.lumenId) return null;
  const id = shellArg(n.lumenId, '<maintenance ID>');
  const cancel = `  lumen.py maint-silence --id ${id} --cancel --author <you>`;
  if (action === 'close' && n.cancelled) {
    return ['', 'Remove the Icinga downtime for this maintenance (dry run, then add --yes):', cancel].join('\n');
  }
  const windows = n.windows || [];
  if (action !== 'task' || !windows.length) return null;
  const circuits = n.circuits.filter(c => c.id).map(c => `--circuit ${shellArg(c.id, '<circuit ID>')}`).join(' ');
  const spans = windows.map(w => `--start ${shellArg(w.start, '<start>')} --end ${shellArg(w.end, '<end>')}`).join(' ');
  return ['', 'Silence Icinga on these circuits for the window(s) (dry run, then add --yes):',
          `  lumen.py maint-silence --id ${id} ${circuits} ${spans} --author <you>`,
          'If Lumen cancels it, remove the downtime (dry run, then add --yes):', cancel].join('\n');
}

// Ticket and service IDs pasted into a shell command in the task: only letters, digits and '-' (as lumen.py's
// ticket_path accepts), else a placeholder, so a crafted ID in a webhook body can't become a different command.
function shellId(v, placeholder) {
  return /^[A-Za-z0-9][A-Za-z0-9-]*$/.test(String(v || '')) ? String(v) : placeholder;
}

// A value pasted into a shell command: letters, digits and . _ / : - only, not starting with '-', else a
// placeholder, so a crafted value in a webhook body can't become a different command or option.
function shellArg(v, placeholder) {
  return /^[A-Za-z0-9][A-Za-z0-9._/:-]*$/.test(String(v || '')) ? String(v) : placeholder;
}

function routeInventory(n, matched, d) {
  const name = m => `${m.netboxCid || m.id}${m.product ? ` (${m.product}${m.a ? `, ${[m.a, m.z].filter(Boolean).join(' → ')}` : ''})` : ''}`;
  const count = d.services.length;
  const changed = d.added.length + d.removed.length > 0;
  const action = (d.first || changed || d.partial) ? 'task' : 'log';
  const parts = [];
  if (d.added.length) parts.push(`${d.added.length} new`);
  if (d.removed.length) parts.push(`${d.removed.length} gone`);
  if (d.notInNetbox.length) parts.push(`${d.notInNetbox.length} not in NetBox`);
  const nb = d.notInNetbox.length ? `, ${d.notInNetbox.length} not in NetBox` : '';
  const title = d.first ? `Lumen inventory baseline: ${count} services${nb}`
    : d.partial ? `Lumen inventory push looks partial: ${count} services${parts.length ? ` (${parts.join(', ')})` : ''}`
      : changed ? `Lumen inventory changed: ${parts.join(', ')}`
        : `Lumen inventory unchanged: ${count} services${nb}`;
  const body = [
    `Lumen's daily inventory push: ${count} ticketable services.`,
    d.first ? 'First push seen: this is the baseline, later pushes are compared with it.' : null,
    d.partial ? `⚠ Under half of the last full push: treated as partial, removals not reported and the baseline kept. If the next push is this size too, it becomes the baseline and the removals are reported.` : null,
    d.added.length ? 'New at Lumen (order turned up, or a new service on the bill):' : null,
    ...d.added.map(m => `• ${name(m)}${m.netboxId ? '' : ' — not in NetBox'}`),
    d.removed.length ? 'Gone from Lumen (disconnected? check the next bill and NetBox):' : null,
    ...d.removed.map(m => `• ${m.id}`),
    d.notInNetbox.length ? `Not in NetBox (${d.notInNetbox.length}):` : null,
    ...d.notInNetbox.map(m => `• ${name(m)}`),
  ].filter(Boolean).join('\n');
  return { action, title: title.slice(0, 250), body, dedupeKey: n.dedupeKey, outage: false,
           knownCount: count - d.notInNetbox.length, unknownCount: d.notInNetbox.length,
           inventoryStore: d.next };
}

if (typeof module !== 'undefined') module.exports = { pollWindow, newNotifications, commitSeen, lastTaskPerKey, bodyFromDetail, detailBodies, openTaskFor, closeComment, alertFromPagerDuty, circuitDownCommand, circuitDownNote, cidFromText, maintSilence, shellArg, shellId, circuitKey, isOutageImpact, normalize, matchCircuits, inventoryDiff, route };
