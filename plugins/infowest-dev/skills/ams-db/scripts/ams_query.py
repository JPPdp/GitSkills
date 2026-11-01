#!/usr/bin/env python3
"""Read-only query CLI for InfoWest's authenticate (AMS) MySQL host.

SELECT/SHOW/DESCRIBE/EXPLAIN only, single statement. Credential-bearing
columns are redacted by name so row dumps can't leak device or user secrets;
their DEFAULTs are redacted too in SHOW CREATE TABLE and DESCRIBE/SHOW COLUMNS output.
Credential changes recorded in change logs (`history`: UPDATE/CHANGE ... community from
"x" to "y") are masked in any text cell.

Credentials come from AMS_DB_* env vars, set in ~/.config/infowest/.env (the
shared InfoWest env file; exported vars win; see .env.example). A .env next to
this skill still works as a legacy fallback but is wiped on plugin updates.
Uses PyMySQL if installed, else shells out to `mysql`.
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys


def _load_infowest_env() -> None:
    """Load KEY=VALUE lines from the shared InfoWest env file into os.environ.

    Already-set environment variables win. Path: $INFOWEST_ENV, else
    $XDG_CONFIG_HOME/infowest/.env, else ~/.config/infowest/.env.
    """
    path = os.environ.get("INFOWEST_ENV") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
        "infowest", ".env")
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, _, value = line.partition("=")
                os.environ.setdefault(name.strip(), value.strip().strip("'\""))
    except OSError:
        pass


ENV_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
# Same family of patterns iw-ams seed/generate_schema.py redacts, plus SSN and PIN columns
# (iwdata bamboohr_employee_ids.ssn, moonbeam_* PIN/ACCTACCESSPIN/PORTINGWIREPIN). Matched on
# the output column name, so an alias (`clearpasswd AS p`) is not redacted.
SENSITIVE = re.compile(
    r"pass|passwd|password|secret|snmp_r[ow]|_key$|^psk$|community|admin_enable|token|pin$|(^|_)ssn$",
    re.IGNORECASE,
)
READONLY = re.compile(r"^\s*(SELECT|SHOW|DESCRIBE|DESC|EXPLAIN)\b", re.IGNORECASE)
# A SELECT can still write a file or table (INTO OUTFILE/DUMPFILE/@var/tbl) or take locks.
NOT_READONLY = re.compile(r"\bINTO\b|\bFOR\s+(UPDATE|SHARE)\b|\bLOCK\s+IN\s+SHARE\s+MODE\b|\bGET_LOCK\b",
                          re.IGNORECASE)
SQL_SPACE = " \t\n\r\f\v"
SQL_DOLLAR_TAG = re.compile(r"\$([^\W\d$][\w]*)?\$")
SQL_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|\r(?!\n)")


def sql_tokens(sql: str, dialect: str, backslash: bool) -> list[tuple[str, str]]:
    """Split SQL into ("code" | "str" | "ident" | "comment", text) tokens in one
    left-to-right pass, the way a `dialect` ("mysql" or "postgres") server reads it.
    `backslash` says whether a backslash escapes inside a plain '...' (MySQL's default,
    off under NO_BACKSLASH_ESCAPES; Postgres only with standard_conforming_strings off);
    Postgres E'...' always escapes. Raises ValueError for what can't be read safely: an
    unclosed quote or comment, a MySQL /*! or /*M! comment (the server runs its body),
    or a control character (a lone CR ends a comment for Postgres but not for MySQL)."""
    if SQL_CONTROL.search(sql):
        raise ValueError("control character or lone carriage return")
    toks: list[tuple[str, str]] = []
    i, n = 0, len(sql)

    def quoted(start: int, q: str, esc: bool) -> int:
        j = start + 1
        while j < n:
            if esc and sql[j] == "\\":
                j += 2
            elif sql[j] == q and sql.startswith(q, j + 1):
                j += 2  # doubled quote
            elif sql[j] == q:
                return j + 1
            else:
                j += 1
        raise ValueError(f"unclosed {q} quote")

    while i < n:
        c = sql[i]
        if (sql.startswith("--", i) and (dialect == "postgres" or sql[i + 2:i + 3] in ("", *SQL_SPACE))
                or (c == "#" and dialect == "mysql")):
            j = sql.find("\n", i)
            j = n if j < 0 else j
        elif sql.startswith("/*", i):
            if dialect == "mysql":
                if sql.startswith(("/*!", "/*M!"), i):
                    raise ValueError("MySQL executable comment /*! or /*M! (the server runs its body)")
                j = sql.find("*/", i + 2)
                if j < 0:
                    raise ValueError("unclosed /* comment")
                j += 2
            else:  # Postgres block comments nest
                depth, j = 1, i + 2
                while depth:
                    if j >= n:
                        raise ValueError("unclosed /* comment")
                    if sql.startswith("/*", j):
                        depth, j = depth + 1, j + 2
                    elif sql.startswith("*/", j):
                        depth, j = depth - 1, j + 2
                    else:
                        j += 1
        else:
            j = None
        if j is not None:
            toks.append(("comment", sql[i:j]))
            i = j
            continue
        kind = None
        if c == "'":
            kind, j = "str", quoted(i, c, backslash)
        elif c == '"':
            kind, j = ("str", quoted(i, c, backslash)) if dialect == "mysql" else ("ident", quoted(i, c, False))
        elif c == "`" and dialect == "mysql":
            kind, j = "ident", quoted(i, c, False)
        elif c == "$" and dialect == "postgres" and SQL_DOLLAR_TAG.match(sql, i):
            tag = SQL_DOLLAR_TAG.match(sql, i).group(0)
            j = sql.find(tag, i + len(tag))
            if j < 0:
                raise ValueError(f"unclosed {tag} dollar quote")
            kind, j = "str", j + len(tag)
        elif c.isalpha() or c == "_":
            j = i + 1
            while j < n and (sql[j].isalnum() or sql[j] in "_$"):
                j += 1
            if dialect == "postgres" and sql[i:j] in ("e", "E") and sql.startswith("'", j):
                kind, j = "str", quoted(j, "'", True)
            else:
                kind = "code"
        if kind is None:
            kind, j = "code", i + 1
        toks.append((kind, sql[i:j]))
        i = j
    return toks



def load_env():
    if os.path.isfile(ENV_FILE):
        with open(ENV_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def check_sql(sql):
    """Refuse anything but one read-only statement, judged on the code as MySQL reads it
    (with and without NO_BACKSLASH_ESCAPES), so comments and literals can't hide a keyword."""
    for backslash in (True, False):
        try:
            toks = sql_tokens(sql, "mysql", backslash)
        except ValueError as exc:
            sys.exit(f"refused: {exc}")
        if any("\\" in t for k, t in toks if k != "str"):
            sys.exit("refused: backslash outside a string literal "
                     "(the mysql client runs \\g, \\G, \\! and the like as commands)")
        code = "".join(" " if k == "comment" else "''" if k == "str" else "`x`" if k == "ident" else t
                       for k, t in toks)
        if not READONLY.match(code):
            sys.exit("refused: only SELECT/SHOW/DESCRIBE/EXPLAIN are allowed")
        # one statement: no ; in the code except optionally trailing
        if ";" in code.rstrip().rstrip(";"):
            sys.exit("refused: single statement only")
        hit = NOT_READONLY.search(code)
        if hit:
            sys.exit(f"refused: {' '.join(hit.group(0).split()).upper()} writes or locks; read-only queries only")


def json_keys(columns):
    """Column names made unique for JSON objects: a repeated `id` becomes `id_2`, `id_3`."""
    out, used = [], set()
    for col in columns:
        name, k = str(col), 1
        while name in used:
            k += 1
            name = f"{col}_{k}"
        used.add(name)
        out.append(name)
    return out


# Column DEFAULTs carry shared device passwords too, and they come back as row data under
# generic headers: SHOW CREATE TABLE's `Create Table` text, and the Default column that
# DESCRIBE / SHOW COLUMNS / information_schema.COLUMNS pair with the column's name.
# Fail closed: on a sensitive column's line, everything after DEFAULT (column COMMENT included) is
# redacted, so introducers, parenthesised/concatenated defaults or a literal containing " COMMENT "
# can't leave part of the value behind.
DDL_DEFAULT = re.compile(r"^(\s*`((?:[^`]|``)+)`.*?\bDEFAULT\s+)(.*?)(,?)\s*$",
                         re.MULTILINE | re.IGNORECASE)
NAME_DEFAULT_PAIRS = (("field", "default"), ("column_name", "column_default"))
# Change logs (the AP tables' `history` column) record credential changes as text lines,
# `<ts>: UPDATE/CHANGE SNMP read-only community from "old" to "new"`, which redaction by column
# name can't see. Checked in every text cell, so an alias (`history AS h`) doesn't bypass it;
# fail closed: on a sensitive line, everything after "from" goes, through the closing quote of a
# value that spans lines. Labels may be snake_case (`wpa_key`, `admin_pin`), so `_` counts as a boundary.
CHANGE_LINE = re.compile(
    r'(UPDATE/CHANGE[ \t]+([^\n]*?)[ \t]+from[ \t]+)'
    r'((?:"[^"]*"|[^\s"]*)\s+to\s+(?:"[^"]*"|[^\n]*)[^\n]*|[^\n]*)',
    re.IGNORECASE)
SENSITIVE_LABEL = re.compile(
    r"pass|secret|community|psk|token|snmp_r[ow]|admin_enable|(?:\b|_)(?:key|pin|ssn)(?:\b|_)",
    re.IGNORECASE)


def _has_change_log(v):
    if isinstance(v, (bytes, bytearray)):  # a blob column comes back as bytes through PyMySQL
        return b"UPDATE/CHANGE" in bytes(v).upper()
    return isinstance(v, str) and "UPDATE/CHANGE" in v.upper()


def _text(v):
    return bytes(v).decode("utf-8", "replace") if isinstance(v, (bytes, bytearray)) else v


def _redact_change_log(text):
    def sub(m):
        if not SENSITIVE_LABEL.search(m.group(2)):
            return m.group(0)
        return m.group(1) + '"***REDACTED***" to "***REDACTED***"'
    return CHANGE_LINE.sub(sub, text)


def _redact_ddl(text):
    def sub(m):
        if not SENSITIVE.search(m.group(2)) or m.group(3).strip().upper() in ("NULL", "''"):
            return m.group(0)
        return m.group(1) + "'***REDACTED***'" + m.group(4)
    return DDL_DEFAULT.sub(sub, text)


def redact(columns, rows):
    lower = [str(c or "").lower() for c in columns]
    hot = [i for i, c in enumerate(columns) if SENSITIVE.search(c or "")]
    ddl = [i for i, c in enumerate(lower) if c == "create table"]
    pairs = [(lower.index(n), lower.index(d)) for n, d in NAME_DEFAULT_PAIRS if n in lower and d in lower]
    out = []
    for row in rows:
        row = [_redact_change_log(_text(v)) if _has_change_log(v) else v for v in row]
        for i in hot:
            if row[i] not in (None, ""):
                row[i] = "***REDACTED***"
        for i in ddl:
            if isinstance(row[i], str):
                row[i] = _redact_ddl(row[i])
        for n, d in pairs:
            if SENSITIVE.search(str(row[n] or "")) and row[d] not in (None, ""):
                row[d] = "***REDACTED***"
        out.append(row)
    return out


def run_pymysql(sql, db):
    check_sql(sql)
    import pymysql  # noqa: deferred import so mysql-client fallback works without it

    conn = pymysql.connect(
        host=os.environ["AMS_DB_HOST"],
        port=int(os.environ.get("AMS_DB_PORT", "3306")),
        user=os.environ["AMS_DB_USER"],
        password=os.environ["AMS_DB_PASSWORD"],
        database=db,
        charset=os.environ.get("AMS_DB_CHARSET", "latin1"),  # 277/284 tables are latin1
        read_timeout=int(os.environ.get("AMS_DB_TIMEOUT", "60")),
    )
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            columns = [d[0] for d in cur.description] if cur.description else []
            rows = cur.fetchall()
    finally:
        conn.close()
    return columns, [list(r) for r in rows]


def _unescape_batch(v):
    """Reverse mysql --batch escaping (\\n, \\t, \\\\, \\0) applied when --raw is off."""
    out, i = [], 0
    while i < len(v):
        c = v[i]
        if c == "\\" and i + 1 < len(v):
            out.append({"n": "\n", "t": "\t", "0": "\0", "\\": "\\"}.get(v[i + 1], v[i + 1]))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


# Homebrew's mysql-client is keg-only (not linked into PATH); check its usual prefixes.
MYSQL_FALLBACKS = (
    "/opt/homebrew/opt/mysql-client/bin/mysql",
    "/usr/local/opt/mysql-client/bin/mysql",
)


def find_mysql():
    found = shutil.which("mysql") or next((f for f in MYSQL_FALLBACKS if os.path.isfile(f)), None)
    if not found:
        sys.exit("no `mysql` client on PATH and PyMySQL not installed: `pip install pymysql`, "
                 "or install a mysql client (macOS: `brew install mysql-client`)")
    return found


# MySQL charset name -> Python codec; MySQL's latin1 is cp1252, as PyMySQL decodes it.
MYSQL_CODECS = {"latin1": "cp1252", "utf8": "utf-8", "utf8mb3": "utf-8", "utf8mb4": "utf-8"}


def run_mysql_client(sql, db):
    check_sql(sql)  # -e runs client commands too (\g, \!), so never skip the guard here
    charset = os.environ.get("AMS_DB_CHARSET", "latin1")  # same default as run_pymysql
    codec = MYSQL_CODECS.get(charset.lower(), charset)
    cmd = [
        find_mysql(),
        "-h", os.environ["AMS_DB_HOST"],
        "-P", os.environ.get("AMS_DB_PORT", "3306"),
        "-u", os.environ["AMS_DB_USER"],
        f"--default-character-set={charset}",
        "--batch",  # no --raw: mysql then escapes \n \t \\ inside values, so multi-line blobs stay one row
        db,
        "-e", sql,
    ]
    env = dict(os.environ, MYSQL_PWD=os.environ["AMS_DB_PASSWORD"])
    # bytes, not text=True: universal-newline mode would turn a bare \r inside a value
    # into \n and split the row (--batch escapes \n/\t/\0/\\ in values but NOT \r)
    res = subprocess.run(cmd, capture_output=True, env=env)
    if res.returncode != 0:
        sys.exit(res.stderr.decode("utf-8", "replace").strip())
    lines = res.stdout.decode(codec, "replace").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    # mysql.exe on Windows ends lines with \r\n; drop that \r (a value's own \r is never
    # last on the line because the \n that follows it is escaped to \\n)
    lines = [ln[:-1] if ln.endswith("\r") else ln for ln in lines]
    if not lines:
        return [], []
    parsed = [line.split("\t") for line in lines]
    cols = parsed[0]
    # --batch prints SQL NULL and the string 'NULL' identically, so both read back as None here;
    # PyMySQL keeps them apart
    rows = [[None if v == "NULL" else _unescape_batch(v) for v in r] for r in parsed[1:]]
    return cols, rows


def main():
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("sql", help="a single SELECT/SHOW/DESCRIBE/EXPLAIN statement")
    p.add_argument("--db", default=os.environ.get("AMS_DB_NAME", "authenticate"),
                   help="database to use (default: authenticate; siblings like radius work too)")
    p.add_argument("--format", choices=["table", "csv", "json"], default="table")
    p.add_argument("--no-redact", action="store_true",
                   help="skip credential-column and change-log redaction (avoid; secrets stay on this host)")
    args = p.parse_args()

    check_sql(args.sql)
    load_env()
    _load_infowest_env()
    for var in ("AMS_DB_HOST", "AMS_DB_USER", "AMS_DB_PASSWORD"):
        if var not in os.environ:
            sys.exit(f"missing {var}: set it in ~/.config/infowest/.env or export it (see .env.example)")
    try:
        try:
            import pymysql
            cols, rows = run_pymysql(args.sql, args.db)
        except ImportError:
            cols, rows = run_mysql_client(args.sql, args.db)
    except Exception as e:  # surface DB errors without a traceback
        msg = str(e)
        if "1044" in msg or "1142" in msg or "denied" in msg.lower():
            msg += "\n(per-table/per-DB grants: this user lacks SELECT there — ask the operator, don't rewrite the query)"
        sys.exit(msg)

    if not args.no_redact:
        rows = redact(cols, rows)

    if args.format == "json":
        keys = json_keys(cols)  # a.id, b.id would otherwise collapse into one key
        print(json.dumps([dict(zip(keys, r)) for r in rows], default=str, indent=2))
    elif args.format == "csv":
        w = csv.writer(sys.stdout)
        w.writerow(cols)
        w.writerows(rows)
    else:
        widths = [max(len(str(c)), *(len(str(r[i])) for r in rows)) if rows else len(str(c))
                  for i, c in enumerate(cols)]
        print("  ".join(str(c).ljust(w) for c, w in zip(cols, widths)))
        for r in rows:
            print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
        print(f"({len(rows)} row{'s' if len(rows) != 1 else ''})", file=sys.stderr)


if __name__ == "__main__":
    main()
