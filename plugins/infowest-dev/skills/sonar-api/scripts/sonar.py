#!/usr/bin/env python3
"""Run one GraphQL document against Sonar and print its `data` as JSON.

Three instances (INSTANCES below), each with its own URL/token pair:
  iw   InfoWest production    SONAR_URL / SONAR_TOKEN
  ffh  Fiber Fast Homes       SONAR_FFH_URL / SONAR_FFH_TOKEN
  dev  InfoWest dev tenant    SONAR_DEV_URL / SONAR_DEV_TOKEN
Pick one with --instance (--dev is short for --instance dev); the default is
$SONAR_DEFAULT_INSTANCE, else iw. IW and FFH are separate tenants with
separate logins, so each token only reaches its own company's data.

Credentials may live in ~/.config/infowest/.env (shared InfoWest env file).
The script loads that file itself, so a session never needs to source or
read it; the token is never printed.

Read-only by default: a document containing a mutation is refused unless
--write is passed. Sonar is production billing, so test writes with --dev.
A document selecting a SENSITIVE_FIELDS name (VoIP CDRs, view history,
the All Logs change history, payment tokens, stored passwords and secrets)
is refused unless --allow-sensitive is passed. --list-instances shows which
instances have a token configured, without printing any token.

Sonar answers RBAC and validation failures with HTTP 200 plus an errors[]
array. This script treats a non-empty errors[] as failure: it prints the
errors to stderr and exits 1, even when partial data came back.

Examples:
  sonar.py '{ ticket_groups { entities { id name } } }'
  sonar.py -f query.graphql --vars '{"id": 12345}'
  echo '{ inbound_mailboxes { entities { id name } } }' | sonar.py -
  sonar.py --instance ffh -f query.graphql --vars '{"id": 12345}'
  sonar.py --dev --write -f create_ticket.graphql --vars-file vars.json
  sonar.py --list-instances
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Iterator

# slug -> (default endpoint, env var prefix). Not secrets; <PREFIX>_URL in the
# env overrides the endpoint and <PREFIX>_TOKEN carries the token.
INSTANCES: dict[str, tuple[str, str]] = {
    "iw": ("https://infowest.sonar.software/api/graphql", "SONAR"),
    "ffh": ("https://ffh.sonar.software/api/graphql", "SONAR_FFH"),
    "dev": ("https://infowest-dev.sonar.software/api/graphql", "SONAR_DEV"),
}

# Field names refused without --allow-sensitive: CPNI (call_detail_records),
# who viewed a record (access_logs), the All Logs change history (logs), and
# stored payment tokens, passwords and integration secrets. Matched on the
# name alone, whatever type it is on (call_logs and disconnection_logs differ).
SENSITIVE_FIELDS = frozenset({
    "call_detail_records", "access_logs", "logs",
    "token", "token_id", "creation_token", "customer_profile_id",
    "routing_number", "full_processor_response",
    "password", "api_key", "api_token", "client_secret", "coa_secret",
    "secret_data", "personal_access_tokens", "slack_webhook_url",
    "snmp_community", "snmp3_auth_passphrase", "snmp3_priv_passphrase",
    "smx_credentials", "credential",
})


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


def _names(document: str) -> Iterator[tuple[str, int]]:
    """Yield (name, brace depth) for each name token in a GraphQL document.

    A minimal GraphQL lexer rather than a regex, so it agrees with the
    server: commas and a BOM are ignored tokens, block strings may contain
    an escaped \\\""", and names inside strings, comments, or $variables
    are skipped.
    """
    i, n, depth = 0, len(document), 0
    while i < n:
        c = document[i]
        if document.startswith('"""', i):
            i += 3
            while i < n and not document.startswith('"""', i):
                i += 4 if document.startswith('\\"""', i) else 1
            i += 3
        elif c == '"':
            i += 1
            while i < n and document[i] not in '"\r\n':
                i += 2 if document[i] == "\\" else 1
            i += 1
        elif c == "#":
            while i < n and document[i] not in "\r\n":
                i += 1
        elif c == "$" or c.isalpha() or c == "_":
            j = i + 1
            while j < n and (document[j].isalnum() or document[j] == "_"):
                j += 1
            if c != "$":
                yield document[i:j], depth
            i = j
        else:
            depth += (c == "{") - (c == "}")
            i += 1


def has_mutation(document: str) -> bool:
    """True if any top-level name token in the document is `mutation`.

    Names inside selections don't count. Errs toward True (a fragment named
    `mutation` is refused too).
    """
    return any(name == "mutation" and depth == 0 for name, depth in _names(document))


def sensitive_fields(document: str) -> list[str]:
    """SENSITIVE_FIELDS names used inside the document's selections."""
    return sorted({name for name, depth in _names(document)
                   if depth > 0 and name in SENSITIVE_FIELDS})


def run(url: str, token: str, document: str, variables: dict[str, Any],
        idempotent: bool) -> dict[str, Any]:
    """POST one document, up to 3 attempts.

    429 is always retried (Sonar rejected the request). 502-504 and network
    errors are retried only when idempotent: a mutation may already have
    landed, and resending a payment or ticket would duplicate it.
    """
    body = json.dumps({"query": document, "variables": variables}).encode("utf-8")
    last_exc: Exception | None = None
    for attempt in range(3):
        if attempt:
            time.sleep(2 ** attempt)
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            if exc.code == 429 or (idempotent and exc.code in (502, 503, 504)):
                last_exc = exc
                continue
            # A bare 500 usually means an unknown field in an inline input
            # literal; moving that input into variables gets a readable error.
            sys.exit(f"HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:500]}")
        except urllib.error.URLError as exc:
            if not idempotent:
                sys.exit(f"request failed: {exc} (mutation not retried; check Sonar before re-running)")
            last_exc = exc
    sys.exit(f"request failed after retries: {last_exc}")


def main() -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    p.add_argument("query", nargs="?", help="GraphQL document, or - for stdin")
    p.add_argument("-f", "--file", help="read the GraphQL document from a file")
    p.add_argument("--vars", help="variables as a JSON object")
    p.add_argument("--vars-file", help="variables from a JSON file")
    p.add_argument("--instance", choices=sorted(INSTANCES),
                   help="iw, ffh or dev (default: $SONAR_DEFAULT_INSTANCE, else iw)")
    p.add_argument("--dev", action="store_true", help="same as --instance dev")
    p.add_argument("--write", action="store_true", help="allow mutations")
    p.add_argument("--allow-sensitive", action="store_true",
                   help="allow selecting SENSITIVE_FIELDS (CDRs, view history, tokens, secrets)")
    p.add_argument("--list-instances", action="store_true",
                   help="show which instances have a token configured, then exit")
    p.add_argument("--compact", action="store_true", help="print JSON on one line")
    args = p.parse_args()

    if args.list_instances:
        _load_infowest_env()
        default = os.environ.get("SONAR_DEFAULT_INSTANCE") or "iw"
        for slug, (default_url, prefix) in INSTANCES.items():
            state = "token set" if os.environ.get(f"{prefix}_TOKEN") else "no token"
            mark = " (default)" if slug == default else ""
            print(f"{slug}\t{state}\t{os.environ.get(f'{prefix}_URL') or default_url}{mark}")
        return

    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            document = fh.read()
    elif args.query == "-":
        document = sys.stdin.read()
    elif args.query:
        document = args.query
    else:
        p.error("give a query, -f FILE, or - for stdin")

    variables: dict[str, Any] = {}
    if args.vars_file:
        with open(args.vars_file, encoding="utf-8") as fh:
            variables = json.load(fh)
    elif args.vars:
        variables = json.loads(args.vars)

    is_mutation = has_mutation(document)
    if is_mutation and not args.write:
        sys.exit("refusing a mutation without --write (Sonar is production billing; test with --dev)")
    sensitive = sensitive_fields(document)
    if sensitive and not args.allow_sensitive:
        sys.exit(f"refusing to select {', '.join(sensitive)} without --allow-sensitive "
                 "(CPNI, view history or stored secrets; select only what the task needs)")

    _load_infowest_env()
    if args.dev and args.instance not in (None, "dev"):
        p.error("--dev conflicts with --instance " + args.instance)
    slug = "dev" if args.dev else args.instance or os.environ.get("SONAR_DEFAULT_INSTANCE") or "iw"
    if slug not in INSTANCES:
        sys.exit(f"unknown SONAR_DEFAULT_INSTANCE {slug!r}; use one of {', '.join(sorted(INSTANCES))}")
    default_url, prefix = INSTANCES[slug]
    url = os.environ.get(f"{prefix}_URL") or default_url
    token = os.environ.get(f"{prefix}_TOKEN")
    if not token:
        sys.exit(f"{prefix}_TOKEN is not set for instance {slug} "
                 "(export it or add it to ~/.config/infowest/.env)")

    payload = run(url, token, document, variables, idempotent=not is_mutation)
    errors = payload.get("errors") or []
    if errors:
        print(json.dumps(errors, indent=2), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(payload.get("data"), indent=None if args.compact else 2))


if __name__ == "__main__":
    main()
