# Pipedrive at an ISP: design rules and the Sonar handoff

Read this before designing pipelines, fields, or any Pipedrive↔Sonar integration. These are
durable rules. The current account layout is in `infowest-instance.md`, and whatever
restructure sales has adopted is decided outside this skill; check the account before
assuming a pipeline exists.

Contents: 1. What belongs in Pipedrive · 2. Pipelines · 3. Records and fields ·
4. Intake: leads · 5. The Sonar handoff · 6. Integration reliability · 7. Reporting

## 1. What belongs in Pipedrive

Pipedrive holds the sale for every line of business: **residential**, **business**,
**community solutions** (builders and housing developers), **MDU/HOA/property-manager
agreements**, and IT/security services. Residential is joining under the 2026-11 integration
design (spec: devops/pipedrive#1, a private repo; not yet built): residential gets its own
pipeline, and every non-archived Sonar account is mirrored as one Pipedrive org (residential
included) with its contacts as persons, so reps can match an incoming sale to a current or
former customer. A residential web request still becomes a **Sonar ticket**; under the design
it also becomes an unclaimed Pipedrive lead that carries the ticket ID. The infowest-com repo's
`GLOSSARY.md` defines the intake words ("Sonar ticket", "Pipedrive lead"); the old "lead
account" was retired 2026-10-24. Mirror customers as orgs and persons only, never as one deal
per subscriber: persons and orgs are uncapped, but leads and deals share a cap (see
`api-guide.md` §7).

Sonar is the **system of record** for accounts, addresses, services, billing, and install
jobs. Pipedrive is the system of record for the **sale**: who is selling, what stage it is
in, what was proposed, and why it was lost.

## 2. Pipelines

- **One pipeline per sales process**, never per rep, region, technology, or product. A
  process is a distinct sequence of steps with its own cycle length: a 30-day business-fiber
  sale and an 18-month developer agreement are different processes, while fiber vs fixed
  wireless for the same business is not (that's a field). Region, technology, and product
  go in fields and filters.
- Stages are customer milestones named for what happened ("Site survey done", "Proposal
  sent"), each with a clear exit criterion. Keep it to 5–8 per pipeline.
- **Won means contract signed.** Installation happens in Sonar (a job on the account), so
  install progress is mirrored into deal fields rather than tracked as post-sale stages.
  Stages like "Fiber build waiting" or "VoIP/IT install" mix sales and operations and make
  every win look open. The exception is a property deal whose *sale* is not done until the
  build is: there, a "Waiting for build" holding stage before Won is legitimate.
- Don't move deals between pipelines. It breaks stage-conversion reporting. If a business
  deal uncovers a build that needs a developer agreement, open a second deal in the
  property pipeline and link the two (a note or an org relationship).
- "Stalled" is a status, not a stage. Use Lost with a reason, or leave the deal in its
  stage and let rotting flag it. Set rotting per stage to roughly that stage's normal
  dwell time; long-cycle property pipelines need long thresholds.
- Set stage probabilities only when there is close-rate history to back them. Every stage
  at 100 makes weighted forecasts meaningless.

Shapes that fit InfoWest's motions (adapt; don't copy blindly):

| pipeline | typical stages |
|---|---|
| Business | Qualified → Serviceability / site survey → Engineering estimate → Proposal sent → Negotiation → Won (contract signed) |
| Community solutions (developers/builders) | Prospect → Needs assessment → Design & estimate → Proposal / negotiation → Agreement + ROE signed → Waiting for build → Won (lit) |
| MDU / HOA | Prospect → Board / owner meeting → Proposal (bulk vs retail) → Agreement + ROE signed → Won |
| IT / security services | Qualified → Site walk → Quote sent → Won |
| Residential (planned, devops/pipedrive#1) | New → Contacted → Ready for Sonar (hand-off trigger) → Install scheduled → Won; names are final only once built |

## 3. Records and fields

- **Organization** = the business, builder, HOA, or property manager. **Person** = a contact
  there. **Deal** = one sale. A 300-lot development is one org and one deal per phase, never
  one deal per lot or unit. Units and lots live in Sonar (anchor and linked serviceable
  addresses) and SDI, and take rate per property is reported from Sonar.
- Give every field exactly one writer. Sales-owned fields are edited in Pipedrive. Mirror
  fields (Sonar Account ID, Sonar account status, install job status/date) are written only
  by the integration. Name mirrors with a "Sonar " prefix so reps know not to edit them.
  Two writers on one field means the systems fight and nobody trusts either.
- Useful deal fields: service address (address type, for map views and geocoding),
  technology (enum: fiber, fixed wireless, cnWave, …), bandwidth/plan, MRC, NRC, term
  (months), passings/units (property deals), bulk vs retail (MDU), ROE status,
  serviceability result + date, lead source (enum), Sonar Account ID (varchar), Sonar Job
  ID, install date.
- Enum options over free text wherever reports group by the value. Lost reasons especially
  belong in a fixed list.
- Field types can't change after creation, and every plan caps the number of fields. Decide
  the type before `add-field`.
- Recurring revenue: either price products with a monthly billing frequency (Pipedrive then
  computes deal MRR/ARR) plus one-time products for NRC, or keep a single MRC field.
  Products give better reporting but disable installments and model "no end date" as 12
  months. Pick one approach per pipeline and stick to it.

## 4. Intake: leads

- Unqualified inbound (business web forms, Home Security requests, phone and email
  inquiries) lands in the **Leads Inbox**, not as deals. A rep converts a lead to a deal
  after a real conversation and a serviceability answer.
- Dedupe before creating. The site's rule is **one open lead per person, business,
  product, and service address**. A repeat submission adds a note to the existing lead
  instead of opening another. Search persons by email/phone and orgs by name first, and
  reuse them.
- Record what the visitor saw: the availability-lookup result (technologies and speeds at
  that address) belongs on the lead (fields or a note), so the rep doesn't recheck it.
- Lead labels don't carry over on conversion. Anything that must survive into the deal
  belongs in a deal custom field (leads use the deal fields).

## 5. The Sonar handoff

Prior art: the GoHighLevel era built and ran this in production as the n8n flows
`ghl-sonar-create`, `sonar-ghl-sync-v2`, and `sonar-ghl-jobs` (now inactive; their docs
stay in the n8n repo). Port their logic to Pipedrive rather than redesigning. The Sonar side
of each step (mutations, status ids, address dedup, webhook payload quirks) is in the
**sonar-api** skill.

1. **Deal → Sonar account.** Trigger on entry to a designated stage with a Pipedrive
   automation whose action calls the n8n webhook: one call per hand-off. A webhook v2
   subscription can't be filtered by stage or field, so it would fire (and bill an n8n
   execution) on every deal update.
   1. Skip if the deal already has a Sonar Account ID (idempotency).
   2. Search Sonar for the address (sonar-api address dedup search) and the org/person.
   3. If another account holds the serviceable address, resolve that first: `createAccount`
      can't take a held address. The rule per holder (devops/pipedrive#1; status ids from
      sonar-api):
      - Free: create the serviceable address (under its anchor for MDU units), then the account.
      - Lead-status account (1/14/20) whose contact matches the buyer: reuse it, update
        contacts, set status 18.
      - Premade pre-installed unit (status 53): reuse it, set status 18.
      - Lead-status account for someone else: retire it (status 20, release the address),
        then create new.
      - Inactive account of the same person (former customer): reuse it, and warn on the
        deal if it carries a balance.
      - Inactive account of a different person (a move-in): release the address, then
        create new.
      - Active account: stop, write the result to the deal, and create a CSR task.
      sonar-api `queries-entities.md` covers held addresses and the assignment history.
   4. Create the serviceable address with real coordinates if it's missing.
   5. `createAccount` in status **Lead - Pending Install** (status id from sonar-api), with
      the contacts.
   6. Add the package/services and contract.
   7. `createJob` for the install.
   8. Write the Sonar Account ID and Job ID back to the deal.
   A partially failed run must be safe to re-run, so check for each object before creating
   it.
2. **Sonar → Pipedrive status.** Poll Sonar on a schedule (intraday for new and changed
   accounts, nightly for a full reconcile) rather than subscribing to webhooks. InfoWest's
   n8n bills per execution, a webhook is one execution per delivery, and bill day alone fires
   roughly 27K `account.updated` events; a scheduled run is one execution however much it
   reads. Keep sync state in the Pipedrive mirror fields keyed by Sonar IDs rather than in an
   n8n data table or Sonar custom fields. Look up the deal by Sonar Account ID and update the
   mirrors: install scheduled/completed, account active.
3. **Serviceability at intake.** The website's availability lookup (SDI) already answers per
   address. For leads that arrive another way, run the same SDI lookup from n8n and write
   the answer to the lead. Sonar has no serviceability query.
4. **Expansion and win-back.** A scheduled job queries Sonar for business accounts worth a
   conversation (contract ending, plan below what the address now supports, recent
   disconnects with a reason) and creates Pipedrive leads, deduped against open leads and
   deals for the same org. Residential churn stays in Sonar.
5. **Zero-sync linking.** Store the Sonar Account ID on the deal and org. A Sonar custom link
   (Sonar Settings) can point back at the Pipedrive record, so both systems open each other
   in one click without syncing anything else.

## 6. Integration reliability

- Run integrations as a **dedicated integration user** in both systems. Pipedrive tokens die
  with the user, and Sonar rate-limits per user.
- InfoWest's design polls Sonar rather than subscribing to its webhooks (§5.2), and fires the
  hand-off from a Pipedrive automation. Wherever webhooks are used, they drop events: Pipedrive bans a failing endpoint for 30 minutes,
  losing events, and deletes it after 3 days; Sonar retries for 4 hours, then stops. So
  answer 2xx immediately, queue the work, dedupe on the event id, and run a **nightly
  reconcile** comparing Sonar status against the Pipedrive mirror fields.
- Prevent loops: ignore Pipedrive events where `meta.change_source == "api"` and
  `meta.user_id` is the integration user, and only react to fields the other side owns.
- Resolve identity by key (Sonar Account ID, email, org name + address), never by display
  name alone. Pipedrive merges can't be undone, and deals have no duplicate detection.
- Keep PII out of n8n execution logs where possible (prune executions; don't log full
  payloads).

## 7. Reporting

- **MRC won by month per pipeline** (from the MRC field or product MRR), **sales cycle** per
  pipeline (add_time → won_time), **conversion by stage**, and **lost reasons** from a fixed
  list. `pipedrive.py summary` covers the basics.
- **Take rate**, installs, and active MRR come from Sonar, not Pipedrive. A won deal is a
  promise, and Sonar shows what actually turned on.
- Goals (Insights) per pipeline: deals won and MRC won per rep, plus activities completed
  for top-of-funnel discipline.
