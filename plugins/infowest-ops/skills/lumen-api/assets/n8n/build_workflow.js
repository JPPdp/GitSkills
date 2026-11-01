// node assets/n8n/build_workflow.js [out.json]  ->  ./lumen-notify.workflow.json by default
// (inactive; import, then bind credentials). Written to the current directory, not next to this file,
// which sits in the plugin cache after install.
//
// Three ways in, one routing path:
//   A. Lumen's webhooks (POST /webhook/lumen-notify/:endpoint), once Lumen has them set up for us.
//   B. Polling the notification feed every 5 minutes, for when webhooks aren't set up. Ships DISABLED:
//      enable "Every 5 min (poll mode)" only if A isn't used, or every notification arrives twice.
//   C. Our own alerts: a PagerDuty v3 webhook for Icinga NetOps incidents. When the alert names a carrier
//      circuit, the incident gets a note with the `lumen.py ticket-draft` command (never a Lumen ticket).
// After import replace every SET_ME_* value and bind every credential named SET_ME.
const fs = require('fs');
const path = require('path');

const logic = fs.readFileSync(path.join(__dirname, 'lumen_notify_logic.js'), 'utf8')
  .replace(/^if \(typeof module.*$/m, '');

const code = body => `${logic}\n// ---- node body\n${body}`;
const pos = (x, y) => [x, y];
const CLICKUP_LIST = 'SET_ME_NOC_LIST_ID';
const CLICKUP_CLOSED = 'SET_ME_CLOSED_STATUS';        // the NOC list's closed status name, e.g. "complete"
const PD_NOC_SERVICE = 'PTH2ZTR';                     // Icinga NetOps
const LUMEN = 'https://api.lumen.com/ServiceAssurance/v4/Trouble/ticket/notifications';
const COMMIT = 'Commit success (seen, inventory)';  // where every success path ends

const clickupAuth = { authentication: 'genericCredentialType', genericAuthType: 'httpHeaderAuth' };
const clickupCred = { httpHeaderAuth: { id: 'SET_ME', name: 'ClickUp API (Authorization: pk_...)' } };
const pdCred = { httpHeaderAuth: { id: 'SET_ME', name: 'PagerDuty REST (Authorization: Token token=...)' } };
const lumenCred = { oAuth2Api: { id: 'SET_ME', name: 'Lumen API (OAuth2 client credentials)' } };

const nodes = [
  // ---- A. webhook
  {
    name: 'Lumen notification', type: 'n8n-nodes-base.webhook', typeVersion: 2, position: pos(0, 300),
    webhookId: 'lumen-notify',
    // Lumen POSTs to <our base URL>/<endpoint>: /OutboundTblTktNotifyV3, /OutboundPctTktNotifyV2,
    // /OutboundSchedMaintNotifyV2, /OutboundServiceInventoryNotifyV1. Normalize tells them apart by body.
    // n8n serves a path with a route parameter under the webhookId, so this listens on
    // /webhook/lumen-notify/:endpoint and the base URL to give Lumen is https://<n8n>/webhook/lumen-notify.
    parameters: { httpMethod: 'POST', path: ':endpoint', authentication: 'headerAuth',
                  responseMode: 'onReceived', options: {} },
    credentials: { httpHeaderAuth: { id: 'SET_ME', name: 'Lumen webhook header (authorization)' } },
  },
  // ---- B. polling
  {
    name: 'Every 5 min (poll mode)', type: 'n8n-nodes-base.scheduleTrigger', typeVersion: 1.2, position: pos(-880, 560),
    disabled: true,
    parameters: { rule: { interval: [{ field: 'minutes', minutesInterval: 5 }] } },
  },
  {
    name: 'Poll window', type: 'n8n-nodes-base.code', typeVersion: 2, position: pos(-660, 560),
    parameters: { jsCode: code("return [{ json: pollWindow($getWorkflowStaticData('global').lumenPoll, Date.now()) }];") },
  },
  {
    name: 'Lumen notifications', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: pos(-440, 560),
    parameters: { url: LUMEN, authentication: 'genericCredentialType', genericAuthType: 'oAuth2Api', sendQuery: true,
      // includeReadNotifications: a notification someone already opened (lumen.py ticket-show) still counts.
      queryParameters: { parameters: [{ name: 'createdAfter', value: '={{ $json.createdAfter }}' },
                                       { name: 'includeReadNotifications', value: 'true' },
                                       { name: 'pageNumber', value: '1' }, { name: 'pageSize', value: '500' }] },
      options: {} },
    credentials: lumenCred,
  },
  {
    name: 'New notifications', type: 'n8n-nodes-base.code', typeVersion: 2, position: pos(-220, 560),
    parameters: { jsCode: code(
`const store = $getWorkflowStaticData('global');
store.lumenPoll = store.lumenPoll || {};
const { fresh } = newNotifications($input.first().json, store.lumenPoll.seen);
// Nothing new: move the window on now. Otherwise each notice is marked seen, and the window moved once all
// are, by "Detail to body" (no body to route) or "Commit success (seen, inventory)" (its step succeeded).
if (!fresh.length) store.lumenPoll.lastPoll = $('Poll window').first().json.pollStarted;
return fresh.map(x => ({ json: x }));`) },
  },
  {
    name: 'Lumen notification detail', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: pos(0, 560),
    parameters: { url: `=${LUMEN}/{{ encodeURIComponent($json.identifier) }}`,
                  authentication: 'genericCredentialType', genericAuthType: 'oAuth2Api', options: {} },
    credentials: lumenCred,
  },
  {
    name: 'Detail to body', type: 'n8n-nodes-base.code', typeVersion: 2, position: pos(220, 560),
    parameters: { jsCode: code(
`const store = $getWorkflowStaticData('global');
const freshIds = $('New notifications').all().map(i => i.json.identifier);
// Each detail's notice, by paired item rather than position.
const ids = $input.all().map((_, i) => $('New notifications').itemMatching(i).json.identifier);
const { items, noBody } = detailBodies($input.all().map(i => i.json), ids);
// A notice with no body has nothing left that can fail: seen now. The rest are committed after their step.
store.lumenPoll = commitSeen(store.lumenPoll, noBody, freshIds, $('Poll window').first().json.pollStarted);
return items.map(x => ({ json: { body: x.body, pollIds: x.pollIds }, pairedItem: { item: x.index } }));`) },
  },
  // ---- shared routing
  {
    name: 'Normalize', type: 'n8n-nodes-base.code', typeVersion: 2, position: pos(440, 300),
    // pollIds (poll mode only) ride along so the commit node can mark the notice seen; webhook items get [].
    parameters: { jsCode: code('return $input.all().map(i => ({ json: { ...normalize(i.json.body), pollIds: i.json.pollIds || [] } }));') },
  },
  {
    name: 'Known notification?', type: 'n8n-nodes-base.if', typeVersion: 2, position: pos(660, 300),
    parameters: { conditions: { options: { caseSensitive: true, typeValidation: 'loose' }, combinator: 'and',
      conditions: [{ leftValue: '={{ $json.kind }}', rightValue: 'unknown',
                     operator: { type: 'string', operation: 'notEquals' } }] } },
  },
  {
    name: 'NetBox Lumen circuits', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: pos(880, 280),
    executeOnce: true,
    // A NetBox outage must not swallow a "service down" page: retry, then carry on with no circuits
    // (matchCircuits marks them all "not in NetBox").
    retryOnFail: true, maxTries: 3, waitBetweenTries: 2000, onError: 'continueRegularOutput',
    parameters: {
      // Repeated provider_id in the URL itself: n8n's query-parameter list may collapse or bracket duplicates.
      url: 'https://netbox.infowest.com/api/circuits/circuits/?provider_id=1&provider_id=5&limit=0',
      authentication: 'genericCredentialType', genericAuthType: 'httpHeaderAuth',
      options: {},
    },
    credentials: { httpHeaderAuth: { id: 'SET_ME', name: 'NetBox read-only (Authorization: Bearer nbt_...)' } },
  },
  {
    name: 'Match & route', type: 'n8n-nodes-base.code', typeVersion: 2, position: pos(1100, 280),
    parameters: { jsCode: code(
`const nb = $input.first().json.results || [];
const store = $getWorkflowStaticData('global');
// Poll mode can bring several notifications at once: route each one.
return lastTaskPerKey($('Known notification?').all(0).map(item => {
  const n = item.json;
  const matched = matchCircuits(n, nb);
  // Read only here: "Commit success (seen, inventory)" stores diff.next once the ClickUp step has succeeded,
  // so a failed task doesn't swallow the change.
  const diff = n.kind === 'inventory' ? inventoryDiff(matched, store.lumenInventory || null) : null;
  return { ...route(n, matched, diff), kind: n.kind, lumenId: n.lumenId, matched, pollIds: n.pollIds || [] };
})).map(json => ({ json }));`) },
  },
  {
    name: 'Route', type: 'n8n-nodes-base.switch', typeVersion: 3, position: pos(1320, 280),
    parameters: {
      rules: { values: ['page', 'resolve', 'task', 'close'].map(a => ({
        outputKey: a, renameOutput: true,
        conditions: { options: { caseSensitive: true, typeValidation: 'strict' }, combinator: 'and',
          conditions: [{ leftValue: '={{ $json.action }}', rightValue: a,
                         operator: { type: 'string', operation: 'equals' } }] } })) },
      options: { fallbackOutput: 'extra', renameFallbackOutput: 'log' },
    },
  },
  ...['trigger', 'resolve'].map((ev, i) => ({
    name: `PagerDuty ${ev}`, type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, retryOnFail: true, maxTries: 3, position: pos(1560, i * 140),
    parameters: {
      method: 'POST', url: 'https://events.pagerduty.com/v2/enqueue', sendBody: true, specifyBody: 'json',
      jsonBody: `={{ JSON.stringify({
  routing_key: 'SET_ME_NOC_SERVICE_INTEGRATION_KEY',
  event_action: '${ev}',
  dedup_key: $json.dedupeKey,
  payload: { summary: $json.title, source: 'lumen', severity: 'critical', component: 'carrier-circuit',
             custom_details: { details: $json.body, lumen_id: $json.lumenId } }
}) }}`,
      options: {},
    },
  })),
  // task: update the open task tagged with dedupeKey, else create one (a rescheduled maintenance updates, not duplicates).
  // close: comment on and close that task; nothing open means nothing to do.
  ...['task', 'close'].map((kind, i) => ({
    name: `Find open task (${kind})`, type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: pos(1560, 300 + i * 260),
    alwaysOutputData: true,
    // The tag goes in the URL itself: n8n's query-parameter list may bracket or collapse 'tags[]'.
    parameters: { url: `={{ 'https://api.clickup.com/api/v2/list/${CLICKUP_LIST}/task?tags[]=' + encodeURIComponent($json.dedupeKey) }}`,
      ...clickupAuth, options: {} },
    credentials: clickupCred,
  })),
  ...['task', 'close'].map((kind, i) => ({
    name: `Pick task (${kind})`, type: 'n8n-nodes-base.code', typeVersion: 2, position: pos(1780, 300 + i * 260),
    parameters: { mode: 'runOnceForEachItem', jsCode: code(
`const r = $('Route').item.json;
const t = openTaskFor($json, r.dedupeKey);
return { json: { ...r, existingTaskId: t ? t.id : '', closeNote: closeComment(r) } };`) },
  })),
  ...['task', 'close'].map((kind, i) => ({
    name: `Open task exists? (${kind})`, type: 'n8n-nodes-base.if', typeVersion: 2, position: pos(2000, 300 + i * 260),
    parameters: { conditions: { options: { caseSensitive: true, typeValidation: 'loose' }, combinator: 'and',
      conditions: [{ leftValue: '={{ $json.existingTaskId }}', rightValue: '',
                     operator: { type: 'string', operation: 'notEmpty', singleValue: true } }] } },
  })),
  {
    name: 'Update ClickUp task', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, retryOnFail: true, maxTries: 3, position: pos(2220, 240),
    parameters: { method: 'PUT', url: '=https://api.clickup.com/api/v2/task/{{ $json.existingTaskId }}', ...clickupAuth,
      sendBody: true, specifyBody: 'json',
      jsonBody: '={{ JSON.stringify({ name: $json.title, description: $json.body }) }}', options: {} },
    credentials: clickupCred,
  },
  {
    name: 'Create ClickUp task', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, retryOnFail: true, maxTries: 3, position: pos(2220, 380),
    parameters: { method: 'POST', url: `https://api.clickup.com/api/v2/list/${CLICKUP_LIST}/task`, ...clickupAuth,
      sendBody: true, specifyBody: 'json',
      jsonBody: "={{ JSON.stringify({ name: $json.title, description: $json.body, tags: ['lumen', $json.dedupeKey] }) }}",
      options: {} },
    credentials: clickupCred,
  },
  {
    name: 'Comment on task', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: pos(2220, 520),
    parameters: { method: 'POST', url: '=https://api.clickup.com/api/v2/task/{{ $json.existingTaskId }}/comment',
      ...clickupAuth, sendBody: true, specifyBody: 'json',
      jsonBody: '={{ JSON.stringify({ comment_text: $json.closeNote, notify_all: false }) }}', options: {} },
    credentials: clickupCred,
  },
  {
    name: 'Close ClickUp task', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: pos(2440, 520),
    parameters: { method: 'PUT', url: "=https://api.clickup.com/api/v2/task/{{ $('Pick task (close)').item.json.existingTaskId }}",
      ...clickupAuth, sendBody: true, specifyBody: 'json',
      jsonBody: `={{ JSON.stringify({ status: '${CLICKUP_CLOSED}' }) }}`, options: {} },
    credentials: clickupCred,
  },
  { name: 'Log only', type: 'n8n-nodes-base.noOp', typeVersion: 1, position: pos(1560, 860), parameters: {} },
  // ---- C. our own alerts (a PagerDuty v3 webhook subscription on Icinga NetOps, with a custom auth header)
  {
    name: 'Our alert (PagerDuty)', type: 'n8n-nodes-base.webhook', typeVersion: 2, position: pos(0, 1100),
    webhookId: 'lumen-notify-alert',
    parameters: { httpMethod: 'POST', path: 'lumen-notify-alert', authentication: 'headerAuth',
                  responseMode: 'onReceived', options: {} },
    credentials: { httpHeaderAuth: { id: 'SET_ME', name: 'PagerDuty webhook custom header' } },
  },
  {
    name: 'Parse PD event', type: 'n8n-nodes-base.code', typeVersion: 2, position: pos(220, 1100),
    parameters: { jsCode: code('const raw = $input.first().json.body;\nreturn [{ json: { ...alertFromPagerDuty(raw, null), raw } }];') },
  },
  {
    name: 'New Icinga NetOps incident?', type: 'n8n-nodes-base.if', typeVersion: 2, position: pos(440, 1100),
    parameters: { conditions: { options: { caseSensitive: true, typeValidation: 'loose' }, combinator: 'and',
      conditions: [
        { leftValue: '={{ $json.eventType }}', rightValue: 'incident.triggered', operator: { type: 'string', operation: 'equals' } },
        { leftValue: '={{ $json.serviceId }}', rightValue: PD_NOC_SERVICE, operator: { type: 'string', operation: 'equals' } }] } },
  },
  {
    name: 'Incident alerts', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: pos(660, 1080),
    parameters: { url: '=https://api.pagerduty.com/incidents/{{ $json.incidentId }}/alerts',
      authentication: 'genericCredentialType', genericAuthType: 'httpHeaderAuth', options: {} },
    credentials: pdCred,
  },
  {
    name: 'Draft command', type: 'n8n-nodes-base.code', typeVersion: 2, position: pos(880, 1080),
    parameters: { jsCode: code(
`const ev = $('Parse PD event').first().json;
const cmd = circuitDownCommand(alertFromPagerDuty(ev.raw, $input.first().json));
return cmd ? [{ json: { incidentId: ev.incidentId, note: circuitDownNote(cmd) } }] : [];`) },
  },
  {
    name: 'Note on incident', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: pos(1100, 1080),
    parameters: { method: 'POST', url: '=https://api.pagerduty.com/incidents/{{ $json.incidentId }}/notes',
      authentication: 'genericCredentialType', genericAuthType: 'httpHeaderAuth',
      sendHeaders: true, headerParameters: { parameters: [{ name: 'From', value: 'SET_ME_PD_USER_EMAIL' }] },
      sendBody: true, specifyBody: 'json',
      jsonBody: '={{ JSON.stringify({ note: { content: $json.note } }) }}', options: {} },
    credentials: pdCred,
  },
  {
    name: COMMIT, type: 'n8n-nodes-base.code', typeVersion: 2, position: pos(2660, 300),
    // Every success path (PagerDuty, ClickUp, log) ends here, per item, so a failed step commits nothing:
    // the inventory baseline isn't replaced and a polled notice isn't marked seen, so the next poll reads it
    // again. Static data is saved only for production (active) runs.
    parameters: { mode: 'runOnceForEachItem', jsCode: code(
`const store = $getWorkflowStaticData('global');
// An HTTP node's output is its response, so routed items are read back at "Match & route" (paired item).
// Unknown kinds never reach it: they come to "Log only" from Normalize with pollIds still in their json.
let r = null;
try { r = $('Match & route').isExecuted ? $('Match & route').item.json : null; } catch (e) { r = null; }
if (r && r.kind === 'inventory' && r.inventoryStore) store.lumenInventory = r.inventoryStore;
const ids = r ? r.pollIds : $json.pollIds;
// Webhook runs leave the poll state alone. In poll mode, ids that can't be found would leave the notice
// unseen and the window stuck with nothing in the execution to say why: fail instead.
if ($('New notifications').isExecuted && !Array.isArray(ids)) throw new Error('Commit: no pollIds for this item');
if ($('New notifications').isExecuted && ids.length) {
  store.lumenPoll = commitSeen(store.lumenPoll, ids, $('New notifications').all().map(i => i.json.identifier),
                               $('Poll window').first().json.pollStarted);
}
return $input.item;`) },
  },
];

const link = (to, idx = 0) => ({ node: to, type: 'main', index: idx });
const connections = {
  'Lumen notification': { main: [[link('Normalize')]] },
  'Every 5 min (poll mode)': { main: [[link('Poll window')]] },
  'Poll window': { main: [[link('Lumen notifications')]] },
  'Lumen notifications': { main: [[link('New notifications')]] },
  'New notifications': { main: [[link('Lumen notification detail')]] },
  'Lumen notification detail': { main: [[link('Detail to body')]] },
  'Detail to body': { main: [[link('Normalize')]] },
  'Normalize': { main: [[link('Known notification?')]] },
  'Known notification?': { main: [[link('NetBox Lumen circuits')], [link('Log only')]] },
  'NetBox Lumen circuits': { main: [[link('Match & route')]] },
  'Match & route': { main: [[link('Route')]] },
  'Route': { main: [[link('PagerDuty trigger')], [link('PagerDuty resolve')], [link('Find open task (task)')],
                    [link('Find open task (close)')], [link('Log only')]] },
  'Find open task (task)': { main: [[link('Pick task (task)')]] },
  'Pick task (task)': { main: [[link('Open task exists? (task)')]] },
  'Open task exists? (task)': { main: [[link('Update ClickUp task')], [link('Create ClickUp task')]] },
  'Find open task (close)': { main: [[link('Pick task (close)')]] },
  'Pick task (close)': { main: [[link('Open task exists? (close)')]] },
  'Open task exists? (close)': { main: [[link('Comment on task')], [link('Log only')]] },
  'Comment on task': { main: [[link('Close ClickUp task')]] },
  'Our alert (PagerDuty)': { main: [[link('Parse PD event')]] },
  'Parse PD event': { main: [[link('New Icinga NetOps incident?')]] },
  'New Icinga NetOps incident?': { main: [[link('Incident alerts')], []] },
  'Incident alerts': { main: [[link('Draft command')]] },
  'Draft command': { main: [[link('Note on incident')]] },
  'PagerDuty trigger': { main: [[link(COMMIT)]] },
  'PagerDuty resolve': { main: [[link(COMMIT)]] },
  'Update ClickUp task': { main: [[link(COMMIT)]] },
  'Create ClickUp task': { main: [[link(COMMIT)]] },
  'Close ClickUp task': { main: [[link(COMMIT)]] },
  'Log only': { main: [[link(COMMIT)]] },
};

const wf = { name: 'Lumen tickets, maintenance, inventory & our circuit alerts → NOC (draft)', active: false, nodes,
             connections, settings: { executionOrder: 'v1' }, tags: [] };
const out = path.resolve(process.argv[2] || 'lumen-notify.workflow.json');
fs.writeFileSync(out, JSON.stringify(wf, null, 2));
console.log(`wrote ${out} (${nodes.length} nodes)`);
