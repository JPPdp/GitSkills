---
name: pipedrive-api
description: >-
  Work with InfoWest's Pipedrive sales CRM (infowest.pipedrive.com) through a stdlib Python CLI
  or its REST API: deals, pipelines and stages, the Leads Inbox, people and organizations,
  activities, custom fields, sales summaries, plus dry-run writes and CSV imports. Use whenever
  the user mentions Pipedrive, or the CRM, sales pipeline, deals or leads without naming a
  system, business/MDU/HOA/developer sales, MRC won, restructuring pipelines, or a script or
  n8n flow linking Pipedrive with Sonar or the website. NOT for Sonar accounts, billing, or
  residential sales tickets (sonar-api).
---

# Pipedrive API

Query and change InfoWest's Pipedrive through a bundled Python CLI, and use the bundled
references when writing your own integration. Pipedrive is the sales CRM for business sales,
community solutions (builders/developers), MDU/HOA agreements, and IT/security work.
Residential sales are moving in too: since 2026-11 the design puts every Sonar account in
Pipedrive and gives residential its own pipeline (`references/isp-crm-playbook.md` §1).

## Setup

Two variables, auto-loaded from `~/.config/infowest/.env` (exported vars win):

```bash
# Pipedrive > profile > Personal preferences > API
PIPEDRIVE_API_TOKEN=...
PIPEDRIVE_API_BASE=https://api.pipedrive.com/v1
```

The token **carries every permission of the user who owns it**, and most InfoWest users are
global admins, so the API will not stop a mistaken write. That is why every write command
below dry-runs by default. `.env.sample` has the details.

## Usage

Run the CLI by its full path under this skill's base directory (shown when the skill loads):

```bash
python3 <skill-dir>/scripts/pipedrive.py <command> [options]
```

Output is a table of curated columns. `--all-columns` adds every field with **custom fields
shown by name**, `--json` gives raw JSON, and `--csv` gives a spreadsheet export. Row counts
go to stderr. Lists fetch every page. Names are accepted wherever ids are: `--owner`,
`--pipeline`, `--stage`, `--set stage=...`.

### Reading

```bash
pipedrive.py whoami                                  # token owner, admin?, daily API budget left
pipedrive.py pipelines                               # every stage with rot days, open deal count/value
pipedrive.py fields deal --custom                    # custom field names, hash codes, option ids
pipedrive.py users
pipedrive.py list deal                               # open deals (default --status open)
pipedrive.py list deal --status all --pipeline "Business" --since 2026-09-01
pipedrive.py list deal --stage "Proposal sent" --owner jdoe --columns id,title,owner,"Monthly Fee"
pipedrive.py list deal --where "Project Location=SG" --where labels=fiber   # filter on shown values
pipedrive.py list org --csv --all-columns > orgs.csv
pipedrive.py list lead                               # Leads Inbox (v1); --archived for archived
pipedrive.py list activity --done false --owner jdoe
pipedrive.py show deal 123                           # one deal, custom fields by name, products
pipedrive.py search "example dental" --type deal,org
pipedrive.py summary --months 6                      # open by stage/owner, won by month (Mountain time), lost reasons
pipedrive.py changes --since 2026-10-01 --items deal,person   # what changed (sync jobs)
pipedrive.py get /api/v2/deals/123/followers         # any GET; path must start /v1/ or /api/v2/
```

### Writing: dry run first, always

Every write prints the exact request (method, path, JSON body) and stops. For updates it also
prints old → new values. Show the user the dry run, get their go-ahead, then re-run with
`--yes`. There is deliberately no delete or merge command. Do those in the UI, where deleted
items stay recoverable for 30 days.

```bash
pipedrive.py create deal --set "title=Example Co fiber" --set pipeline=Pipeline \
  --set stage=Qualified --set org="Example Co" --set "Monthly Fee=149" --set "label=Business Fiber"
pipedrive.py update deal 123 --set stage="Proposal sent" --set "Passings=120"
pipedrive.py update person 45 --set email=new@example.com   # appends; never drops existing emails
pipedrive.py create lead --set "title=Example Co - DIA" --set org=678 --set value=2500 --set label=Warm
pipedrive.py create note --set deal_id=123 --set "content=Site survey booked"
pipedrive.py create activity --set deal_id=123 --set type=call --set "subject=Follow up" --set due_date=2026-10-15
pipedrive.py convert-lead <lead-uuid> --pipeline Business --stage Qualified
pipedrive.py add-field deal "Sonar Account ID" varchar --description "Written by the Sonar sync only"
pipedrive.py add-options deal "Project Location" "Hurricane,Washington"
pipedrive.py create pipeline --set name=Business     # also: create stage --set name=... --set pipeline_id=...
# ...then the same command with --yes once the user confirms
```

`--set` keys are field names (case-insensitive), field codes, or the aliases `stage`,
`pipeline`, `owner`, `org`, `person`, `label`, `email`, `phone`. Values are converted for you:
enum/set labels to option ids, users/stages/pipelines by name, orgs by exact name, persons by
email or exact name, monetary values as `149` or `149 USD`, address fields to the v2 object.
An empty value clears the field. Entities without field metadata (note, pipeline, stage) take
raw API keys.

### Importing from another tool

```bash
pipedrive.py import org orgs.csv --match name --map "Company=name" --map "Street=address" --map "Internal Notes="
pipedrive.py import person people.csv --match email --map "Company=org"
pipedrive.py import deal deals.csv --match "Sonar Account ID" --plan-out plan.json
# review the counts and rows, then add --yes
```

- The CSV header names Pipedrive fields, and `--map "Column=Field"` renames columns.
  `--map "Column="` skips a column. An unknown column fails the dry run up front, so map it,
  skip it, or `add-field` it first.
- `--match` makes the import an upsert. A row matching one existing record becomes an
  **update containing only the changed fields**. No match creates a new record. Several
  matches are reported as ambiguous and skipped, and so is a duplicate key within the file.
  Without `--match`, every row creates a record, so use it whenever the target could
  already hold the data.
- Empty cells are ignored (never blank a field). Emails and phones are appended, not
  replaced.
- Import in dependency order: **orgs → persons → deals → activities/notes**. Links resolve
  against what already exists (`org` by exact name, `person` by email), so a row whose org
  hasn't been imported yet errors instead of silently creating an orphan.
- Imports don't fire Pipedrive automations. `--plan-out` keeps a per-row record of what
  happened, including created ids. Keep it until the import is verified.

## Things that bite

- **v1 vs v2.** The CLI uses v2 for deals, persons, orgs, activities, products, pipelines,
  stages, fields, and search, and v1 (`/v1/...`) for leads, notes, users, and recents. The v1
  versions of the v2 entities are out of support since 2026-08-01, so don't write new code
  against `/v1/deals` or `/v1/persons`. A non-JSON HTML 404 means the path doesn't exist in
  that version.
- **Custom fields are 40-character hashes** that differ per account. Look them up by name
  (`fields deal --custom`) instead of hardcoding them. Leads use the deal fields; in a v2
  body they go under `custom_fields`, and in a v1 lead body at the top level.
- **Archived** deals and leads are missing from normal lists (`--archived` shows them, every
  status unless `--status` is given), and deleted items vanish after 30 days. `summary`
  counts archived deals in won and lost; its open-by-stage figures, like `pipelines`, leave
  them out.
- **Deal value is not MRC at InfoWest.** Monthly recurring is in the "Monthly Fee" field,
  products are unpriced, and v2's computed `mrr` is null. See
  `references/infowest-instance.md` before reporting revenue.
- **A token's write rights follow its user's permission set**, and `whoami` (`/v1/users/me`)
  proves only that the token is valid. Before an integration relies on a non-admin token, try
  the cheapest real call of each write it makes (create person, create org, create lead, add
  note); a missing right answers 403 on that call alone.
- Rate limits: a daily token budget shared by the whole company (810k at InfoWest; v2 list
  page 10, write 5) and a 2-second burst window. The CLI backs off on 429. Polling loops
  are the usual way to run out.

## Building integrations and restructuring

- `references/isp-crm-playbook.md`: **read before designing pipelines, fields, or anything
  that links Pipedrive with Sonar or the website.** It covers what belongs in Pipedrive vs
  Sonar, pipeline and field design for an ISP, lead intake rules, the deal-won → Sonar
  account handoff, and webhook reliability.
- `references/infowest-instance.md`: the account as it stands (pipeline, stages, fields,
  labels, plan hints, quirks). Check it before assuming a field or stage exists.
- `references/api-guide.md`: auth, v1/v2 split, pagination, rate limits, custom-field value
  shapes, lead conversion, incremental sync, webhooks v2, the official Pipedrive MCP server,
  and errors.
- `references/endpoint-catalog.md`: every v1 and v2 operation with token cost. Grep it,
  then read the operation in `references/openapi/v2.yaml` or `v1.yaml`.
- `references/upstream/*.md`: Pipedrive's own guide pages (custom fields, rate limiting,
  pagination, webhooks v2, labels, status codes).

Minimal request in any language: HTTPS to `https://api.pipedrive.com/api/v2/<path>` (or
`/v1/<path>`) with header `x-api-token: <token>`, JSON bodies, PATCH for v2 updates. Reuse
`_load_infowest_env()` from the CLI verbatim so credentials come from the shared env file.

## Privacy

Pipedrive holds customer contact details and deal notes. Prefer counts and summaries in
chat and shared docs, keep exports out of git and shared drives, and never put contact
data into external-facing content without approval.
