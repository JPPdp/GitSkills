---
name: netbox-api
description: >-
  Work with InfoWest's NetBox 4.6 (netbox.infowest.com) and Fiber Fast Homes' separate
  NetBox via REST and GraphQL. Use whenever the user mentions NetBox, FFH NetBox or IPAM, or
  asks about prefixes, tenants, sites, circuits, IP allocation, the n8n IP-admin sync, or the in-house WISP
  plugin (sectors, subscriber attachments, tower power), or phrases it without naming NetBox —
  "carve a /29 for this customer", "which sectors are on Webb Hill", "write a script against our
  IPAM". Also covers the IW data-model plan: consult before adding roles, custom fields or
  tags. Bundles an API reference and CLI (nb.py). NOT the legacy AMS DB (ams-db), the
  NetBox migration/docker runbooks, or WISP-plugin dev.
---

# NetBox API (InfoWest production)

InfoWest's network source of truth: **NetBox 4.6.10** at
`https://netbox.infowest.com`. REST at `/api/`, GraphQL at `/graphql/`,
swagger at `/api/schema/swagger-ui/`. Everything requires a token —
`LOGIN_REQUIRED=True` means even `/api/status/` 403s anonymously.

All paths below are relative to this skill's directory unless they start
with `/api/`.

## Two instances: InfoWest and FFH

Fiber Fast Homes runs its own NetBox (4.6.2, no plugins) at
`https://netbox.ffh.infowest.com`, with its own sites, circuits and tokens. The
InfoWest instance holds no FFH data, so an FFH question (a Texas or Florida
community, an FFH circuit) answered against it just comes back empty. Pick the
instance by company: `--instance ffh` on `nb.py`, `nb_plan_apply.py` and
`nb_circuit_plan_apply.py`, which reads `NETBOX_FFH_TOKEN` (and `NETBOX_FFH_URL`
if set). The default stays `iw`. A plan for either plan script should carry
`"instance": "iw"` or `"ffh"`: its patches and deletes use numeric ids, which
mean unrelated objects on the other instance, so the key pins the target and a
conflicting `--instance` refuses.

Everything else in this skill (the n8n ip-admin sync, the WISP plugin, the
custom fields, the data-model plan, `instance-facts.md`) describes the InfoWest
instance. Don't assume it holds on FFH; query FFH to see what's there. FFH
circuit records are often partly filled (empty Z-side termination or install
date, a commit rate that disagrees with the carrier bill), so check the carrier
invoice before quoting a circuit's speed.

The two record circuit ends differently (as of the 2026-12-18 Lumen reconcile);
match the instance you're writing to.
FFH terminations leave `mark_connected` off and describe the far end and port
(`to CLT-DRT [TenGigE0/0/0/4]`); InfoWest's set `mark_connected` and name our
port (`patched to tdc-ncs-core1 TenGigE0/0/0/21`). Both use status
`deprovisioning` for a circuit being cancelled and `decommissioned` once the
carrier has disconnected it. `nb_circuit_plan_apply.py` defaults `mark_connected`
to each instance's convention.

## What's bundled

- **`references/api-overview.md`** — curated NetBox 4.6 API reference: auth
  (v1 `Token` vs v2 `Bearer nbt_...`), pagination (incl. 4.6 cursor mode),
  filtering lookups, bulk-write semantics, available-IP/prefix allocation,
  GraphQL, 4.3→4.6 breaking changes, pynetbox. Read it before writing any
  client code or nontrivial query.
- **`references/instance-facts.md`** — what production actually contains:
  object counts, the 39 custom fields (11 legacy ip-admin + 28 WISP-import
  `siteadmin_*`), the `synced-from-ipadmin` tag, the two live writers (n8n
  daily sync, manual WISP import), live-vs-plan vocabulary table, backup /
  staging state. Read it before any write and before interpreting "weird" data.
- **`references/planned-model.md`** — the target data model from
  `IW Netbox Plan v3.md` (incl. the 2026-07/08 appendix notes): tenancy
  rules, canonical role names, Customer Premises / Private Line pattern, IPv6
  plan, system boundaries (NetBox vs Site Admin/AMS vs planned IMS), scope
  boundaries (what deliberately stays OUT of NetBox), phase gates. Read it
  before creating roles/fields/tags or designing anything new.
- **`references/wisp-plugin.md`** — the in-house `netbox_wisp_plugin`
  (**beta**): 15 models under `/api/plugins/wisp/`, the `siteadmin_*` identity
  fields, and why its data is a snapshot of Site Admin/AMS rather than a
  source of truth. Read it before touching sectors, subscriber attachments, or
  tower power gear.
- **`references/rack-modeling.md`** — rack-elevation gotchas verified on 4.6
  (top-U vs position, front/rear depth clashes, between-U chassis, why
  reservations don't block space, 0U PDUs, per-type images). Read it before
  building or reconciling a rack.
- **`scripts/nb.py`** — stdlib-only CLI: token auto-detection (v1/v2),
  pagination (`--all`), counts, JSON writes, `upload-image` for device-type
  elevation images. Output is always JSON (`null` on 204). Needs `NETBOX_TOKEN`
  (or `NETBOX_FFH_TOKEN` with `--instance ffh`) set in `~/.config/infowest/.env`
  (auto-loaded; exported vars win) — raw v2 `nbt_` or v1 token, no `Bearer`
  prefix; nb.py adds the scheme itself. Runs on Python 3.9+.
- **`scripts/nb_plan_apply.py`** — applies a JSON plan (manufacturers, device
  types, DELETEs, PATCHes, devices — run in that order, so a placeholder is gone
  before its replacement takes the U) idempotently; dry-run by default, `--apply`
  to write. `--help` documents the plan format.
- **`scripts/nb_circuit_plan_apply.py`** — the same dry-run/`--apply` pattern for
  circuits: provider accounts, circuit PATCHes (refused unless NetBox's cid
  matches), new circuits (refused on a same-serial circuit), site terminations.
  Use it for carrier reconciles; `--help` documents the plan format.

## Choosing a workflow

- **API question** ("what endpoint / what fields / write me a client") →
  `references/api-overview.md`, then verify exact fields against
  `/api/schema/swagger-ui/` if precision matters.
- **Live data question** ("how many X / show me Y") → run `scripts/nb.py`.
  For sectors / subscriber radios / tower power, remember the plugin data is a
  manual import — say so, and point at the `ams-db` skill when the user needs
  current truth.
- **Data modeling or write task** ("create a role / import devices / retag
  prefixes / add a customer site") → read `references/planned-model.md` +
  `instance-facts.md` first, then act. New names must match the plan's
  canonical vocabulary, even though most existing data doesn't yet.
- **Rack / DC imports** ("build rack 7 from the sheet / reconcile NetBox to the
  audit") → read `references/rack-modeling.md`, then write the changes as a
  JSON plan and run `scripts/nb_plan_apply.py plan.json` (dry run), review the
  CREATE/PATCH/DELETE lines with the user, and re-run with `--apply`. Keep the
  plan file in the project so a partial failure is re-runnable; don't hand-roll
  another per-rack script around nb.py.
- **Carrier circuit reconciles** ("add the Lumen circuits from the bill / set
  install dates and accounts") → same flow with `scripts/nb_circuit_plan_apply.py`.
  After `--apply`, re-run the dry run: all SKIP is the proof it landed.

## Live queries

```bash
# Auth: NETBOX_TOKEN (FFH: NETBOX_FFH_TOKEN) comes from ~/.config/infowest/.env (auto-loaded); v2 nbt_ tokens and v1 both work
python3 scripts/nb.py status                       # version, plugins, workers
python3 scripts/nb.py count /api/tenancy/tenants/
python3 scripts/nb.py get /api/dcim/sites/ --params region=sgu --brief
python3 scripts/nb.py get /api/ipam/prefixes/ --params tag=synced-from-ipadmin --all
python3 scripts/nb.py get /api/tenancy/tenants/ --params cf_accountID=12345
python3 scripts/nb.py get /api/dcim/devices/ --params site_id=355 exclude=config_context --all   # several filters after one --params
python3 scripts/nb.py get /api/plugins/wisp/sectors/ --params site_id=120 fields=name,technology,azimuth,state
python3 scripts/nb.py --instance ffh get /api/circuits/circuits/ --params q=123456   # FFH's NetBox
```

If `NETBOX_TOKEN` (or `NETBOX_FFH_TOKEN` for `--instance ffh`) isn't set, say so and let the user export it — don't ask
for the secret in chat. Personal tokens come from the UI (user menu → API
Tokens). Don't reuse the `iwapi` token (n8n) or the `svc-*` service tokens.

`--params` accepts several `key=value` pairs and may also be repeated; both forms
are merged (before 2026-09-04 a repeated `--params` silently kept only the last one,
so `--params site_id=355 --params limit=200` returned every device in the instance).
For `get`/`count`, bare `key=value` pairs are query params with or without `--params`
and in any flag order; write verbs reject them (use `--params` / `--data`).

Filtering quick hits (full detail in api-overview.md): `?q=` free text,
`?cf_<name>=` custom fields, `?tag=<slug>`, lookup suffixes like
`name__isw=`, `?brief=true` or `?fields=id,name` to trim payloads,
`?limit=0` for everything up to MAX_PAGE_SIZE.

## Writes — safety rules

This is production with two automated writers and no Phase 1 data mutation
started yet. Nightly backups and a staging stack exist (see instance-facts.md),
but bulk transforms still get rehearsed in staging, not improvised in prod. So:

1. **Check ownership first.** Prefixes tagged `synced-from-ipadmin` belong to
   the n8n IP-admin sync — don't edit them; the next 04:00 America/Denver run
   may clobber the change. Fix those upstream in ip-admin instead. An *untagged*
   prefix whose CIDR ip-admin also has gets adopted (tagged, tenant/description
   overwritten) on the next run. Tenants are never tagged: the sync matches on
   `cf_accountID`, then name, and rewrites name/slug/custom fields from ip-admin —
   check for an existing tenant before creating one. Objects with
   any `siteadmin_*` custom field set (WISP plugin objects, ~130 tower sites)
   belong to the WISP import — fix those in Site Admin/AMS, not here.
2. **PATCH, not PUT.** PUT resets omitted fields.
3. **Dry-run bulk work**: GET the exact object set first, show the user
   what would change, then write. Bulk PATCH/DELETE is all-or-nothing
   (one bad row aborts the batch — useful, but means you validate first).
4. **Annotate automation writes** with `changelog_message`, and note the
   `X-Request-ID` for auditability
   (`/api/core/object-changes/?request_id=...`).
5. **Conform to the plan.** Before inventing a role, tag, or custom field,
   check `references/planned-model.md` — the vocabulary is canonical, and
   several tempting things (per-subscriber CPE, serviceability sites,
   tenant-per-Sonar-account) are explicitly out of scope. A site for a
   dedicated customer is allowed *only* as a `Customer Premises` site with
   InfoWest-managed gear on it, assigned to the customer's tenant.
6. **Respect required custom fields.** `accountID` on tenants and `ams_id` on
   sites are required; a POST without them 400s. Never invent an `accountID` to
   get past it — it is the Sonar/AMS account number the n8n sync keys on. An
   organization with hardware here but no account (CDN caches, colo partners)
   is a **Contact** assigned to its devices, not a tenant; the pattern and the
   exact error are in `instance-facts.md` → Custom fields.

## IP allocation (the ISP bread-and-butter)

"Give this business customer a /29" is a POST, not a search:

```bash
# next available /29 from a parent pool (prefix_length REQUIRED)
python3 scripts/nb.py post /api/ipam/prefixes/<parent-pk>/available-prefixes/ \
  --data '{"prefix_length": 29, "status": "active"}'
# then PATCH role/tenant onto the returned prefix
```

`available-ips/` works the same for single addresses (`prefix_length`
optional there). Both 400 when the parent is exhausted. GraphQL cannot
allocate — REST only.

**But check who owns the parent first.** Today every `Customer-Assignments`
prefix is `synced-from-ipadmin`: ip-admin allocates that space and NetBox only
mirrors it, so NetBox's "available" view there is unreliable and carving from
it can collide with ip-admin. For that space, allocate in ip-admin and let the
04:00 sync bring it in. Use the POST above only on parents NetBox actually owns
(untagged), e.g. the legacy GoFiber /24 containers.

## Gotchas worth surfacing proactively

- **Carrier circuit IDs aren't stored one way.** The same AT&T circuit can be
  `/BFEC/123456//ATI/` on one record and `BFEC.123456..ATI` on another. Searching
  for one punctuation finds nothing when the record uses the other. Search on the
  numeric core (`?q=123456`) and match the result.

- **NetBox can't tell you what device holds an address in ip-admin space.** The sync
  brings prefixes, tenants and aggregates, never IP addresses (19 hand-entered IPs
  exist instance-wide). An empty `/api/ipam/ip-addresses/?q=` means "look in
  ip-admin" (`rwhois.ips`, via the `ams-db` skill), not "unassigned". The prefix
  role reflects the block's ip-admin type, not what's in it, so a server-filled /24
  can show as ISP-Backbone.
- **`/api/status/` 403 ≠ outage.** It's `LOGIN_REQUIRED`. Probe `/login/`
  for availability checks.
- **Trailing slashes are mandatory** (302 redirects break non-GET verbs).
- **Two token header schemes**: v1 `Token <t>`, v2 `Bearer nbt_...`. Wrong
  scheme = confusing 403. nb.py auto-detects; hand-written curl must not.
- **The `iwapi` token is v1 (legacy)** — deprecated, removal targeted for
  NetBox 5.0. Reprovision it as v2 before any 5.0 upgrade.
- **Three different Sonar-ish identifiers.** Tenant custom field `accountID`
  (live, camelCase, ip-admin legacy); tenant custom field `sonar_account_id`
  (planned, doesn't exist); WISP `SubscriberAttachment.sonar_account_id`
  (live, native column, often null). Ask which one before filtering.
- **Live data diverges from the plan**: 6 flat legacy regions
  (CDC/CORE/DEN/OVR/RCH/SGU), two site groups, legacy device roles and circuit
  types. Don't "correct" data to plan standards ad hoc — reconciliation is a
  gated Phase 1 project with dry-runs. Use plan names only for *new* objects.
- **Counts drift daily** (n8n sync runs 04:00 America/Denver; its writes carry
  `changelog_message: "n8n ipadmin-sync"` — filter object-changes by it).
  Re-query rather than trusting cached numbers.
- **Device/VM list pulls**: add `?exclude=config_context` — the rendered
  context is expensive and usually unwanted.
- **`?tag=` repeats AND together**; other repeated filters OR.
- **One plugin is installed** — the in-house `netbox_wisp_plugin` (beta) at
  `/api/plugins/wisp/`. netbox-bgp / netbox-attachments are still planned, so
  those `/api/plugins/...` paths 404 today. Plugin data is a manual import from
  Site Admin/AMS, not a live sync — don't build on it as truth yet.
