# iw-skills

Skills for organizations that need the work to stay specific, checked, and fit to publish. These skills were made to make sure that no AI slop gets out: each one carries the real procedure, the names, and the check, so a document, a change, or an API call does not ship as generic filler.

The same layout fits other skills an organization adds later. Put the skill in the pack it belongs to, add a row to that pack's table, and everyone who has the pack installed picks up the update.

![A stern network engineer on the phone in a NOC: "I have a very particular set of skills. I will find your ONT. I will check its light levels. And I will ack your alert."](assets/particular-set-of-skills.jpg)

Skills ship as five role-based packs. Install only the ones that fit your role.

## Quick start

New here? Work through these in order. Each step links to the details.

**Everyone**

1. Install the base tools for your OS: Claude Code, git and Python 3. See [Prerequisites](#prerequisites).
2. Create an SSH key and add it to git.infowest.dev. See [Option A](#option-a-ssh-key-recommended).
3. Add the marketplace and install `infowest-core` plus the packs for your role. See [Which packs do I need?](#which-packs-do-i-need) and [Install](#install-one-time-per-person).
4. Create `~/.config/infowest/.env` and fill in credentials for the systems you use. See [Credentials](#credentials).

**Contributors** (anyone who will run `/iw-skill-improve` to send fixes back)

5. Ask the maintainer for the Developer role on the `infowest` group.
6. Install `glab` and sign it in with a personal access token. See [glab and an API token](#glab-and-an-api-token-contributors).

Your SSH key covers cloning, pushing and opening the MR, since `iw-skill-improve` opens it with git push options. `glab` is what lets Claude fill in the MR description for you. Without it, Claude hands you the description to paste into GitLab yourself. Maintainers reviewing MRs with `/review-mr` need `glab`.

## Which packs do I need?

| If you work in… | Install |
|---|---|
| Any role | `infowest-core` |
| NetOps, NOC, VoIP Ops, TowerOps, Infrastructure | `infowest-core` + `infowest-ops` |
| OSP engineering, fiber construction, design | `infowest-core` + `infowest-osp` |
| DevOps, integrations, reporting on Sonar/AMS/HR data | `infowest-core` + `infowest-dev` |
| Handling subpoenas and other legal process | `infowest-core` + `infowest-legal` + `infowest-dev` (for the Sonar/AMS lookups) |

Packs can be combined freely. Most skills that call a system's API also need credentials for that system; see [Credentials](#credentials).

## Packs

The tables below list every skill in each pack.

### `infowest-core`: everyone

| Skill | Use it for |
|---|---|
| iw-brand-guidelines | Organization colors, fonts and logo rules for any document, deck or email |
| iw-docx | Branded Word documents: create, edit, review |
| iw-pptx | Branded PowerPoint decks: create, edit, review |
| iw-internal-comms | SOPs, NOC incident reports, maintenance notices, post-mortems, change requests |
| iw-clickup | The organization's ClickUp workspace: IDs, custom fields, task types and team workflows |
| nexonia-expense-report | Monthly Nexonia card report: code lines from prior months, find receipts in email, attach them, submit |
| nexonia-approvals | Pre-screen Nexonia expense reports waiting on you, flag what to question, approve or return on your word |
| iw-skill-improve | Turn a session's lessons into an MR that fixes or adds a skill (contributors) |

### `infowest-ops`: NetOps, NOC, VoIP Ops, Infrastructure

| Skill | Use it for |
|---|---|
| calix-smx-api | Calix SMx: OLTs, ONTs, PON provisioning for each organization |
| calix-cloud-api | Calix Cloud: subscriber routers, Wi-Fi clients, QoE for each organization |
| calix-axos-olt | Working directly on AXOS E7 OLTs over CLI, NETCONF or SNMP |
| plume-api | Plume Wi-Fi for the organization: pods, gateways, customer locations |
| cnmaestro-api | Cambium cnMaestro: live PMP 450, ePMP and cnWave fleet |
| cnheat-api | cnHeat coverage predictions and "can we serve this address?" |
| tarana | Tarana BN/RN status and link health from telemetry |
| tarana-deploy | Planning, installing and bringing up Tarana sites |
| uisp-api | Ubiquiti UISP for the organization: wireless servers and UBNT OLTs/ONUs |
| librenms-api | LibreNMS SNMP data: device status, ports, RF levels, PON light across the organization's instances |
| icinga-api | What's down right now, ack alerts, schedule downtime |
| iw-ap-outage-triage | Runbook for one AP or tower radio that dropped: scope, timeline, power vs hang vs fiber, recovery |
| pagerduty-api | Incidents, on-call, ack/resolve, PagerDuty config |
| preseem-api | Preseem QoE: AP and subscriber scores, inventory |
| bequant-api | Bequant BQN optimizer: subscriber and site latency, congestion, rate policies, DPI app mix |
| kentik-api | Flow data: top talkers, transit vs peering, traffic alerts |
| netbox-api | NetBox IPAM: prefixes, sites, circuits, IP allocation |
| lumen-api | Lumen DevCenter APIs: circuit inventory vs bills (Intacct, NetBox), order tracking, traffic (Kentik) vs cost, router-config circuit audit and weekly drift, invoice PDFs, trouble tickets (drafted from our own down alerts), Icinga downtime for Lumen maintenance, ticket, maintenance and inventory webhooks |
| iw-cisco-routers | The organization's Cisco ASR/NCS routers: bench, ZTP, XR, routing conventions |
| iw-network-logs | SNMP traps and router, switch, firewall and radio syslog in Elasticsearch |
| netsapiens-api | VoIP: CDRs, queues, DIDs, phone registrations, voicemail |

### `infowest-osp`: OSP engineering, fiber construction

| Skill | Use it for |
|---|---|
| vetro-api | Vetro FiberMap: features, plans, exports, imports, naming, footage reports |
| iw-conduit-map | Turn an RMP design or civil plan PDF into the organization's 11x17 conduit map |
| iw-conduit-records | Confirm conduit is in the ground and who placed it; rank conduit build targets |
| iw-pet-qa | Manager verification of a PET against the Vetro plan and ClickUp task |
| iw-pet-finalize | Get a Vetro Plan Estimate export ready to post as a PET |
| busybusy-projects | Bulk-create and edit busybusy projects, load PET labor budgets |

### `infowest-dev`: DevOps, integration developers

| Skill | Use it for |
|---|---|
| sonar-api | Sonar billing and CRM: accounts, services, payments, tickets for each organization |
| ams-db | The legacy AMS MySQL database |
| iw-postgres | The organization's Postgres: queries, schema, RLS, PostGIS |
| n8n-api | n8n workflows: inspect, deploy, publish, debug executions |
| pipedrive-api | Pipedrive sales CRM: deals, leads, pipelines |
| bamboohr-api | BambooHR: directory, time off, timesheets |
| busybusy-api | busybusy crew hours, time entries, clock-in locations |
| linxup-api | The organization's Linxup fleet GPS: truck locations, trips, mileage |
| samsara-api | The organization's Samsara fleet telematics: vehicle locations, trips, idling, safety |
| sage-intacct-api | Sage Intacct: the organization's books, inventory, stock on hand |
| iw-google-users | Google Workspace bulk-user CSVs from BambooHR |
| iw-browser-handoff | Testing web UIs in a browser someone is watching |
| iw-research | Private research repos: vendor specs, legacy schemas, discovery notes |

### `infowest-legal`: legal-process handlers

| Skill | Use it for |
|---|---|
| law-enforcement-response | Subpoenas, warrants, court orders, preservation and emergency requests. The Sonar/AMS lookup steps also need `infowest-dev`. |

## Prerequisites

Everyone needs [Claude Code](https://code.claude.com/docs/en/setup) (CLI, desktop app or IDE extension; they share `~/.claude` and behave the same), `git`, Python 3, a git.infowest.dev login (any employee login works for installing; ask NetOps if you don't have one), and the office network or VPN.

Contributors also need `glab`. `jq` is optional; a few skills use it in examples. Pick your OS below.

### Linux (Ubuntu, Debian, Pop!_OS)

```bash
sudo apt install git python3 openssh-client
# contributors:
sudo apt install glab
# optional:
sudo apt install jq
```

Python 3 and the SSH client are usually installed already. On other distros, use your package manager's equivalents; `glab` is also available through Homebrew on Linux.

### macOS

```bash
xcode-select --install     # git, Python 3 and the SSH client
# contributors (needs Homebrew, https://brew.sh):
brew install glab
# optional:
brew install jq
```

Accepting the prompt that appears the first time you run `git` installs the same tools as `xcode-select --install`. Homebrew is required only for `glab` and the optional extras.

### Windows

Run in PowerShell:

```powershell
winget install Git.Git
winget install Python.Python.3.12
# contributors:
winget install GLab.GLab
# optional:
winget install jqlang.jq
```

Close and reopen your terminal (and Claude Code) afterwards so the new `PATH` takes effect.

- **Git for Windows is required.** Claude Code uses the system `git` to clone this marketplace, so without it the install below fails. It also provides Git Bash, which runs the bash-style examples in the skills as written.
  - Without Git for Windows, Claude Code runs commands through its **PowerShell** tool only.
  - With Git for Windows, Claude Code uses Git Bash for its **Bash** tool, and the PowerShell tool stays available alongside it (on by default for claude.ai accounts).
  - If Claude Code can't find Git Bash after installing it, add `"CLAUDE_CODE_GIT_BASH_PATH": "C:\\Program Files\\Git\\bin\\bash.exe"` under `"env"` in `~/.claude/settings.json`.
- **Python** is `python` or `py -3` on Windows, not `python3`. If typing `python` opens the Microsoft Store, the real Python isn't on `PATH` yet: reopen the terminal, or turn off the `python.exe` entries under Settings → Apps → Advanced app settings → App execution aliases.

### Check your setup

```bash
git --version
python3 --version        # Windows: python --version
ssh -V
glab --version           # contributors
```

### Extra tools for specific skills

Most skills need nothing beyond Python, because every `*-api` CLI is stdlib-only. These need more, and only when you use them:

| Skill | Needs |
|---|---|
| iw-docx, iw-pptx | LibreOffice, Poppler, pandoc, Node + Playwright. See the Dependencies sections in [iw-docx](plugins/infowest-core/skills/iw-docx/SKILL.md) and [iw-pptx](plugins/infowest-core/skills/iw-pptx/SKILL.md). |
| iw-pet-finalize | LibreOffice |
| iw-conduit-map | `pip install reportlab`, Poppler, and `ezdxf` for DXF export |
| ams-db | The `mysql` client, or `pip install pymysql` |
| vetro-api | `openpyxl` (optional) for `.xlsx` audit output instead of CSV |
| iw-network-logs | Node 22.1+ and `npm install -g @elastic/cli` |
| iw-browser-handoff | Node and `npm install -g @playwright/cli@latest` |

Claude asks before installing packages, so you can also let it set these up when a skill needs them.

- **Desktop app users**: the `claude plugin ...` commands below run in any terminal. The app's integrated terminal (Views menu, or Ctrl+`) works too.

## GitLab access

Everyone needs git access to `git.infowest.dev` before the install step. Use an SSH key (Option A) unless you have a reason not to. Contributors then add `glab` with an API token on top.

### Option A: SSH key (recommended)

SSH works for the initial install, Claude Code's background marketplace refresh, and pushing contributions. The commands are identical on macOS, Linux, Windows Git Bash, and Windows PowerShell:

```bash
ssh-keygen -t ed25519 -C "you@example.com"     # accept the default path; a passphrase is optional
cat ~/.ssh/id_ed25519.pub                        # PowerShell: Get-Content ~\.ssh\id_ed25519.pub
```

Paste the public key into GitLab: click your avatar → **Preferences** → **SSH Keys** → **Add new key**. Then test:

```bash
ssh -T git@git.infowest.dev
```

A `Welcome to GitLab, @you!` line means you're done. Platform notes:

- **macOS**: if you set a passphrase, store it in the keychain once with `ssh-add --apple-use-keychain ~/.ssh/id_ed25519`, and add `UseKeychain yes` under `Host *` in `~/.ssh/config` so it loads after reboots.
- **Windows**: the key lives in `C:\Users\<you>\.ssh`, which Git Bash and Windows OpenSSH both read. If you set a passphrase, start the **OpenSSH Authentication Agent** service (Services app, set Startup type to Automatic) and run `ssh-add` once; otherwise background refreshes will fail silently when they can't prompt for it.

### Option B: HTTPS personal access token

Use this only if SSH is blocked for you. In GitLab: avatar → **Preferences** → **Access Tokens** → **Add new token**, scope `read_repository` (contributors also need `write_repository`). Copy the token; GitLab shows it once.

Two ways to use it:

- **Credential manager (simplest)**: use the HTTPS URL in the install step and enter your username plus the token when prompted. Git for Windows bundles Git Credential Manager; macOS uses the keychain helper by default. This works for install and manual `marketplace update`, but Claude Code's **background** marketplace refresh disables credential helpers, so you'll only pick up new skills when you run the update commands yourself.
- **URL rewrite (auto-refresh works)**: embed the token in a global git URL rewrite so background pulls authenticate without a helper:

  ```bash
  git config --global url."https://oauth2:<TOKEN>@git.infowest.dev/infowest/iw-skills.git".insteadOf "https://git.infowest.dev/infowest/iw-skills.git"
  ```

  This stores the token in plaintext in your `~/.gitconfig`. Only do it with a `read_repository`-only token, and revoke it in GitLab if the machine is lost.

`iw-skill-improve` clones over SSH. If you use HTTPS instead, see [Contributing](#contributing) for the one extra step.

### glab and an API token (contributors)

`glab` is GitLab's CLI. It talks to the GitLab API, which an SSH key can't authenticate, so it needs its own personal access token. Install it with your OS's command under [Prerequisites](#prerequisites).

1. In GitLab: avatar → **Preferences** → **Access Tokens** → **Add new token**. Scopes `api` and `write_repository`. Set an expiry date and put a reminder in your calendar to renew it. Copy the token; GitLab shows it once.
2. Sign in, pointing `glab` at our GitLab rather than gitlab.com:

   ```bash
   glab auth login --hostname git.infowest.dev
   ```

   Paste the token when prompted. If asked for a git protocol, choose **SSH**. Don't pass the token with `--token` on the command line, where it lands in your shell history.
3. Make git.infowest.dev the default host so plain `glab` commands work without `GITLAB_HOST=git.infowest.dev` in front:

   ```bash
   glab config set -g host git.infowest.dev
   ```

4. Check it:

   ```bash
   glab auth status
   ```

This token can create and change things in GitLab. Never reuse it in the Option B URL rewrite, which stores the token in plaintext, and revoke it in GitLab if the machine is lost.

Pushing branches and opening MRs needs the Developer role on the `infowest` group; ask the maintainer.

## Install (one-time, per person)

Set up [Prerequisites](#prerequisites) and [GitLab access](#gitlab-access) first, then:

```bash
claude plugin marketplace add git@git.infowest.dev:infowest/iw-skills.git
# HTTPS instead of SSH:
# claude plugin marketplace add https://git.infowest.dev/infowest/iw-skills.git
claude plugin install infowest-core@infowest
# then whichever packs fit your role:
claude plugin install infowest-ops@infowest
claude plugin install infowest-osp@infowest
claude plugin install infowest-legal@infowest
claude plugin install infowest-dev@infowest
```

If you're signed in to Claude Code with the InfoWest org account, org policy has already registered the marketplace (see [Update](#update)), so you can skip `marketplace add` and go straight to the `plugin install` lines.

Or auto-enable for a whole project by committing this to that repo's `.claude/settings.json` (adjust the pack list; use the HTTPS URL if that's what you set up):

```json
{
  "extraKnownMarketplaces": {
    "infowest": {
      "source": {
        "source": "url",
        "url": "git@git.infowest.dev:infowest/iw-skills.git"
      }
    }
  },
  "enabledPlugins": {
    "infowest-core@infowest": true,
    "infowest-ops@infowest": true
  }
}
```

Restart Claude Code (or run `/reload-plugins`) after installing. Run `/plugin` to confirm the packs show as installed.

## Update

If you're signed in to Claude Code with the organization account, org policy registers this marketplace with auto-update: new commits download in the background and apply on your next launch (or `/reload-plugins`). It registers the marketplace only; no packs are installed for you, so still install the packs for your role. Otherwise, or to pull a change right away:

```bash
claude plugin marketplace update infowest
claude plugin update infowest-core@infowest   # repeat for each pack you have installed
```

The marketplace refresh alone leaves installed packs at their old commit, so run the per-pack update too. Updates are keyed to the repo commit, so every merge to `main` is picked up (the packs deliberately carry no `version` field — see CLAUDE.md).

Installs from before 2026-09-02 were pinned at `1.0.0` and served a stale copy; the per-pack update above fixes them, reporting `updated from 1.0.0 to <sha>`. Restart Claude Code to apply.

### Disk use

Each merge adds a cached copy of every pack you have installed. Claude Code deletes superseded copies 14 days later, so the plugin cache can reach about 1 GB in busy weeks and then shrinks on its own. No manual cleanup is needed.

## Credentials

The plugins install into `~/.claude/plugins/`, which is **replaced on every update** — never put real credentials inside the skill directories.

All bundled CLIs auto-load one shared env file: **`~/.config/infowest/.env`** (`C:\Users\<you>\.config\infowest\.env` on Windows). Set it up once.

macOS, Linux, Windows Git Bash:

```bash
mkdir -p ~/.config/infowest
cp ~/.claude/plugins/marketplaces/infowest/env.example ~/.config/infowest/.env
chmod 600 ~/.config/infowest/.env
# fill in only the systems you use
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.config\infowest" | Out-Null
Copy-Item "$env:USERPROFILE\.claude\plugins\marketplaces\infowest\env.example" "$env:USERPROFILE\.config\infowest\.env"
# optional: restrict the file to your account (your profile folder already is)
icacls "$env:USERPROFILE\.config\infowest\.env" /inheritance:r /grant:r "${env:USERNAME}:F" | Out-Null
```

`chmod` does nothing on Windows; the `icacls` line is the equivalent and is optional because `C:\Users\<you>` is already private to you.

The file is plain `KEY=value` lines. Don't write `export KEY=value` (bash) or `$env:KEY="value"` (PowerShell) — the loader can't parse either.

Running Claude Code inside **WSL**? `~/.claude` may not exist there — see the WSL note under Platform notes for the real `env.example` path.

Precedence: exported environment variables always win over the file (override path with `INFOWEST_ENV`). Also supported: a `./.env` in the working directory for preseem, which supplies `PRESEEM_API_KEY` only (other names there, including `PRESEEM_BASE_URL`, are ignored).

`calix-smx-api`, `calix-cloud-api`, `plume-api`, `cnmaestro-api` and `netbox-api` have their instances built in, so the env file only needs credentials for them. Set `SMX_<SLUG>_URL`, `CNMAESTRO_<SLUG>_URL`, `PLUME_<SLUG>_API_HOST` or `NETBOX_<SLUG>_URL` (the organization's own NetBox keeps `NETBOX_URL`) only to override a URL or add an instance; there is no separate instances file.

`bequant-api` has the organization's BQN built in and needs only `BQN_USER`/`BQN_PASSWORD`. `BQN_URL` overrides its address, and `BQN_<SLUG>_URL`/`_USER`/`_PASSWORD` add another, chosen with `--instance <slug>`.

**Desktop app users:** the app doesn't read PowerShell profiles on Windows, and on macOS it reads your shell profile only for `PATH`. If you need an override such as `INFOWEST_ENV`, put it under `"env"` in `~/.claude/settings.json` (or set it as a Windows user environment variable) rather than in `.bashrc`, `.zshrc`, or `$PROFILE`.

Ask NetOps for read-only credentials per system; `env.example` and each skill's SKILL.md name the variables.

## Platform notes (macOS / Windows)

- Works in the Claude Code CLI, desktop app, and IDE extensions on all three platforms — behavior is identical.
- **Windows shell:** with Git for Windows installed, Claude Code runs the skills' bash examples in Git Bash as-is, and also has a PowerShell tool available. Without Git for Windows, only PowerShell is available. When Claude (or you) runs an example in PowerShell: `export FOO=bar` becomes `$env:FOO="bar"`, a prefix like `FOO=bar cmd` becomes `$env:FOO="bar"; cmd`, and `curl` is an alias for `Invoke-WebRequest` (use `curl.exe` for real curl).
- Script examples use `python3`; on Windows the interpreter is `python` or `py -3` — Claude adapts, but keep it in mind when running commands by hand.
- **macOS:** nothing beyond the Xcode Command Line Tools `git`. If you installed Claude Code with Homebrew it does not auto-update — run `brew upgrade claude-code` periodically.
- **WSL:** when Claude Code's config dir lives on the Windows side, WSL's `~/.claude` does not exist and the `cp` in the setup block fails with `cannot stat '/root/.claude/plugins/marketplaces/infowest/env.example'`. The plugins are actually under `/mnt/c/Users/<you>/.claude/plugins/`, so copy from there:

  ```bash
  mkdir -p ~/.config/infowest
  cp /mnt/c/Users/<you>/.claude/plugins/marketplaces/infowest/env.example ~/.config/infowest/.env
  chmod 600 ~/.config/infowest/.env
  ```

  The CLIs still auto-load `~/.config/infowest/.env` from the **WSL** home (e.g. `/root/.config/infowest/.env`), not the Windows one — keep the file on the Linux side. `ls -la ~/.config/infowest/.env` confirms it. Alternatively `export CLAUDE_CONFIG_DIR=/mnt/c/Users/<you>/.claude` in your WSL shell profile so `~/.claude`-style paths in these docs work as written.
- Per-skill tool needs beyond Python are listed under [Extra tools for specific skills](#extra-tools-for-specific-skills).

## Skills show up by name only

Claude Code reserves about 1% of the context window for the list of installed skills. When that list overflows, it drops the descriptions of your least-used skills first. Claude still sees the name, but without a description it picks the skill only when you name the system ("check Sonar for…"). Install many plugins and most of these skills hit this until you've used them.

To fix it, give the listing more room in `~/.claude/settings.json`:

```json
{ "skillListingBudgetFraction": 0.03 }
```

Or shrink the competition: `"skillOverrides"` can set skills you never use to `"name-only"` or `"off"`. Run `/context` to see what the listing costs. Details: [Skill descriptions are cut short](https://code.claude.com/docs/en/skills#skill-descriptions-are-cut-short).

## Troubleshooting

- **"Failed to clone marketplace repository" at startup**: the org-managed marketplace entry clones over SSH, so this warning appears if you have no GitLab SSH key. It is harmless if you installed over HTTPS; set up [Option A](#option-a-ssh-key-recommended) to remove it.
- **Source-mismatch error when re-adding the marketplace**: this happens if you registered it with the HTTPS URL and the managed entry uses the SSH one. The managed entry still works; you don't need to re-add it.
- **Skills look out of date**: run both update commands under [Update](#update); the marketplace refresh alone doesn't update installed packs.
- **A skill shows only its name**: see [Skills show up by name only](#skills-show-up-by-name-only).
- **`python3: command not found` on Windows**: use `python` or `py -3`; see the Windows notes under [Prerequisites](#prerequisites).
- **`glab` talks to gitlab.com or says you're not logged in**: run the `glab auth login --hostname git.infowest.dev` and `glab config set -g host git.infowest.dev` steps under [glab and an API token](#glab-and-an-api-token-contributors).
- **`iw-skill-improve` push is rejected**: you need the Developer role on the `infowest` group; ask the maintainer.

## Contributing

- Skills live in `plugins/<pack>/skills/<name>/` — `SKILL.md` plus optional `scripts/`, `references/`, `evals/`.
- Credentials never go in this repo. Ship `.env.example` / `.env.sample` templates only (see Credentials above for where real values go).
- `iw-skill-improve` clones this repo over SSH. If you set up HTTPS access instead, clone it yourself first — `git clone https://git.infowest.dev/infowest/iw-skills.git ~/.cache/infowest/iw-skills` (or anywhere, with `IW_SKILLS_REPO` pointing at it) — and the skill will reuse that clone.
- If you have a local copy of a skill in `~/.claude/skills/`, remove it after installing the packs so the two don't drift.
- When adding a skill, add a row to its pack's table under [Packs](#packs).
- Run `claude plugin validate .` and `python3 scripts/check_skills.py` before pushing. The GitLab pipeline runs both (plus `py_compile` on every script) on each branch and MR, so a skipped check still shows up red before review.
