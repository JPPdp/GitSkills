# Access methods for the `authenticate` DB

Four ways in, ordered by preference. All reads; the write path is last and always operator-gated.

## 1. Read-only CLI (`scripts/ams_query.py`)

A stdlib-friendly wrapper around PyMySQL (falls back to the `mysql` client binary). SELECT/SHOW/DESCRIBE/EXPLAIN only, one statement; redacts credential-bearing columns by output column name (an alias such as `clearpasswd AS p` is not redacted), and the DEFAULTs of those columns in `SHOW CREATE TABLE` text and in the `Default`/`COLUMN_DEFAULT` cell of DESCRIBE, SHOW COLUMNS and `information_schema.COLUMNS` rows.

The `mysql` client fallback passes `AMS_DB_CHARSET` as `--default-character-set`, like PyMySQL's connection charset. Its `--batch` output can't tell SQL NULL from the string `'NULL'`, so both come back as null there; install PyMySQL when that matters.

The guard reads the statement the way MySQL does (comments, `'...'`/`"..."` literals with `''` and `\'`, backtick identifiers) and judges only the code, so a literal can't hide a keyword and `SELECT 'a;b'` is fine. It refuses `INTO` (OUTFILE, DUMPFILE, variables, tables), `FOR UPDATE`/`FOR SHARE`, `LOCK IN SHARE MODE`, `GET_LOCK`, `/*! ... */` and `/*M! ... */` comments (the server runs their contents), an unclosed quote or comment, and any backslash outside a string literal (the `mysql` client fallback runs `\g`, `\G`, `\!` as commands). `--format json` keeps every column: a repeated name gets a suffix (`id`, `id_2`), where csv and table show the header as returned.

Prerequisite (one-time, operator task): a SELECT-only MySQL user granted from the workstation's source IP, per-table grants like the n8n user. Until that user exists, this method is unavailable — use the n8n path instead.

Setup — credentials go in `~/.config/infowest/.env`, which `ams_query.py` auto-loads (no
shell sourcing needed). The variables are listed in `.env.example`:
`AMS_DB_HOST`, `AMS_DB_PORT`, `AMS_DB_USER`, `AMS_DB_PASSWORD`, `AMS_DB_NAME`,
`AMS_DB_CHARSET`. Exported vars win over the file.

```bash
pip install pymysql   # optional if the mysql client is installed
```

Without PyMySQL the script needs a `mysql` binary. It checks `PATH` and then Homebrew's
keg-only `mysql-client` prefixes (`/opt/homebrew/opt/mysql-client/bin`, `/usr/local/opt/...`),
so on macOS `brew install mysql-client` is enough; if neither is found it says so and names
both fixes (`pip install pymysql` or install a client).

Usage:
```bash
python3 <skill-dir>/scripts/ams_query.py "SELECT accountID, accountType FROM accounts LIMIT 5"
python3 <skill-dir>/scripts/ams_query.py --db radius "SELECT COUNT(*) FROM RADONLINE"
python3 <skill-dir>/scripts/ams_query.py --format csv "SELECT id, name, alias FROM sites WHERE active=1"
```

Never read the real `.env`; reference variable names only. `ER_TABLEACCESS_DENIED` / 1044 = missing grant, ask the operator.

Grants are per-user AND per-database: your read-only user only reaches the DBs the operator granted it. The typical initial grant (verified 2026-08-18) covers `authenticate`, `radius`, and `rwhois` — including cross-DB joins between them — but NOT `accounting`, `iwmailsystem`, `iwdata`, `iwmaps`, `intranet`, or `sites`. Queries touching ungranted DBs go through the n8n path or an operator.

## 2. Through an n8n-held credential (`n8n-api`)

When no direct DB access exists, the AMS DB is still reachable through n8n's mySql credential
**"Authenticate Connection"** (id `VbNLDSoRuMRhwoId`) — SELECT-only, per-table grants, covering
`authenticate` and cross-DB reads on the same host (`radius.*`, `rwhois.*`).

Don't hand-build a workflow for this. The `n8n-api` skill's CLI does the whole lifecycle —
throwaway workflow in the scratch folder, publish, run, delete in a `finally` — in one command:

```bash
python3 <n8n-api-skill-dir>/scripts/n8n.py probe sql \
    --credential "Authenticate Connection" \
    --sql "SELECT id, name, alias FROM sites WHERE active = 1"
```

Read `n8n-api` before running it: it owns the instance's quirks (the scratch folder that
`N8N_SCRATCH_FOLDER` must point at, the `IWBOT_EVAL_TOKEN` its webhook authenticates with, asynchronous unpublish, crowdsec pacing) and the reasons
teardown is retried. It refuses anything that isn't a single read-only statement, and on this
MySQL credential it also refuses a query carrying a `--` or `#` comment.

If you are writing a *real* workflow that reads AMS rather than running a one-off query, the
node is `n8n-nodes-base.mySql` typeVersion 2.5, `operation: executeQuery`, with the credential
above. These query-field rules are all live-verified failures:

- **No `--` or `#` comments** — the node goes green and returns ZERO rows silently. Keep
  commentary in local files.
- **One statement per line**; newline stripping welds tokens (`…daysFROM…`). Leading space
  before clause keywords if wrapping.
- **No `$1`/`$2` positional binding** with 2+ placeholders (silently misbinds all to slot 0)
  and no `?` (dropped in v2.5). Inline server-curated values via `{{ }}`; no `=` prefix on the
  query field.
- Set `returnAll: true` for anything that may exceed 50 rows.
- `executeOnce: true` on any node fed by a multi-item upstream.
- If a second query interpolates values from an upstream node (`{{ $json.accountID }}`), verify
  the interpolation with a known-real key before trusting results — a broken expression and a
  legitimately-empty result set look identical (zero rows, green node). A quick
  `SELECT COUNT(*)` sanity probe against the same table distinguishes "no match" from
  "broken query".

Node parameters and workflow logic beyond this are the workflows repo's domain, not this
skill's or `n8n-api`'s.

## 3. DDEV sandbox (iw-ams)

For schema exploration and destructive experiments: the iw-ams `ddev-local-env` branch ships a scrubbed seed (MySQL 5.6, ~1.4k-account referentially-closed sample, PII sanitized, external IDs neutralized, vendor air-gap). See `docs/ddev.md` and `docs/ddev-seed-db.md` in the iw-ams repo.

Caveats: seeded with `FOREIGN_KEY_CHECKS=0` (FK behavior untestable), and scale is nothing like prod — no performance conclusions.

## 4. Writes (operator-gated, out-of-band)

No automated write path exists on purpose. The established pattern (from the cnHeat RF backfills):

1. Generate a `.sql` file of **one-line, idempotent, per-row UPDATEs**, sectioned by field, each with a trailing comment naming the target:
   ```sql
   UPDATE service_canopy_aps SET channel_width = COALESCE(channel_width, 80) WHERE id = 690;  -- CAP03 Webb Hill
   UPDATE service_canopy_aps SET tilt = -2.0 WHERE id = 258 AND tilt IS NULL;                 -- CAP01 ...
   ```
   Idioms: `COALESCE(col, val)` to never overwrite set values; `AND col IS NULL` guards; bare targeted sets only for reviewed reconciliation.
2. State scope and blast radius (tables, row counts, which app features read those columns) before handing off.
3. An operator reviews and runs it via phpMyAdmin, one section at a time.

Verification pattern: write a small script that recomputes expected values and diffs against a post-run SELECT (the cnHeat syncs verify byte-identity of generated names, 99/99).
