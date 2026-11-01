---
name: iw-research
description: >-
  Find and read InfoWest's private discovery research in the `research` group on
  git.infowest.dev: notes on legacy AMS and SiteAdmin (capabilities, hosted mail, schema
  snapshots), vendor specs and code (NetSapiens, Inteliquent, Incognito), Authentik, geocoding,
  RF propagation. Use when the user mentions a research repo, asks "is there research on X" or
  "what do we know about <vendor or legacy system>", wants a WSDL, Swagger spec or legacy schema,
  before working out how legacy AMS or SiteAdmin code behaves or porting it to IMS, or when a
  session turns up vendor or legacy behavior worth writing down. NOT for
  querying AMS data (ams-db), live vendor APIs, or app repo issues.
---

# InfoWest research

The private `research` group on git.infowest.dev holds discovery work, one repo per source. App
repos keep only brief bullets plus a link back to it. Each research repo's `README.md` is its
map: question, handling rules, sources, findings and a notes table. Notes usually live in
`notes/`. The group's own front door, rules and index are in `research/research`.

All commands go through `scripts/research.py` beside this file. It is read-only. It authenticates
with `IW_GITLAB_TOKEN` (read_api scope) from `~/.config/infowest/.env`, else glab's login for
git.infowest.dev. A 404 means the user lacks access to that repo or group: say so, and that a
`research` group owner grants Reporter, rather than guessing at its contents. A 403 usually
means the token lacks the read_api scope.

```bash
python3 <skill-dir>/scripts/research.py <command> [args]

research.py list                    # repos, last activity, one-line description
research.py search "<terms>" [repo] # file contents, all repos or one: repo:path:line: text
research.py tree <repo> [path]      # files in a repo
research.py read <repo> <path>      # one file from the default branch
research.py packages <repo>         # generic packages (large files): one download URL per file
research.py issues [opened|closed|all]  # research questions across the group
research.py clone <repo> <dir>      # SSH clone, when you need many files or the tools in it
```

## How to work

1. **Start narrow.** `list`, pick the likely repo, then `read <repo> README.md`. The README says
   what the repo covers and indexes its notes, so it usually answers "is there research on X".
2. **Search when the repo is unclear**, with one or two distinctive terms (a product name, a
   table, an API path). It is basic GitLab blob search per repo, so exact words work best.
3. **Read only the notes you need.** Prefer `read` over `clone`: a clone pulls everything,
   including vendor trees. Clone into the session's scratch directory or a path the user names,
   never into an app repo's working tree.
4. **Large files** (vendor packages, PDFs, decks) are generic packages, not repo files. Download
   one only when the user asks, from the URL `packages` prints, with the same token.

## Carrying research into other work

- Quote the finding in a few bullets and link the note
  (`https://git.infowest.dev/research/<repo>/-/blob/<default-branch>/<path>`, `main` in every
  research repo so far); do not paste whole notes.
- **Respect each README's Handling section.** Licensed vendor code and text never go into an app
  repo, an issue or an MR, even as examples: describe the idea in your own words.
- Research repos hold no secrets or real customer or staff rows. If you find one, stop and tell
  the user so it can be removed; do not copy it anywhere.
- Answering an app issue from research: add a note `Research: research/<repo>#<iid>` (or the note
  link) plus short bullets, per the group's CONTRIBUTING.md.

## Adding research: an open invite

The group is an open invite to everyone in the company, on any team, not only DevOps. Research
that looks too narrow to matter often pays off later: the more is written down, the faster the
next random feature request or question gets answered. Two illustrations, both solved before the
group existed by people reading source code and API docs, so neither has a research write-up (don't
search for one): Authentik SAML signing wouldn't work until someone traced it to a bug in
Authentik's core code (goauthentik/authentik#12306), and Hermes showed one thing for Inteliquent
porting documents until someone noticed the Inteliquent API disagreed.

- **Offer to write it up** when a session uncovers something like that: a vendor bug or quirk,
  legacy behavior nobody documented, docs or a tool that disagree with the real API. Ask first;
  don't push anything without the user's go-ahead. If the finding corrects an InfoWest skill (a
  `*-api` CLI or its docs), that belongs in `iw-skill-improve` instead; research is for findings
  no skill carries.
- **Where it goes:** a note in the repo whose source fits (check `list` and `search`), following
  the group's CONTRIBUTING.md; or an intake issue in `research/research` when no repo fits.
- **A new repo** is created with `scripts/new-repo.sh` and `template/` in `research/research`,
  only once nothing existing fits. This skill's CLI is read-only and does not do it.
- No access yet? Writing a note needs Developer (Reporter only reads); a `research` group owner
  grants it. The user doesn't need it to suggest the write-up.
