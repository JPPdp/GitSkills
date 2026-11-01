#!/usr/bin/env python3
"""Check every SKILL.md frontmatter for problems `claude plugin validate` misses.

Fails on stray carriage returns, unparseable frontmatter, plain-scalar
descriptions that YAML would reject, and descriptions over the 1024-char cap.
Also fails on `KEY=value  # note` lines in tracked docs' code fences and env samples,
because the shared env loader keeps an inline comment as part of the value.
Warns above 700 chars (the target is ~600): all installed skills share about 1% of the
context window for their listing, and least-used skills lose their
descriptions first when it overflows.

Stdlib only, so contributors don't need PyYAML. Run from the repo root.
"""

import re
import subprocess
import sys
from pathlib import Path

HARD_LIMIT = 1024
WARN_LIMIT = 700
KEY_RE = re.compile(r"^([A-Za-z_][\w-]*):(?:\s+(.*))?$")
ENV_COMMENT_RE = re.compile(r"^[A-Z][A-Z0-9_]*=.*\s#")
ENV_PREFIX_CMD_RE = re.compile(r"^[A-Z][A-Z0-9_]*=\S*\s+[a-z./~$]")
CODE_FENCES = {"python", "py", "js", "javascript", "ts", "json", "jsonc", "sql", "yaml", "yml", "xml", "html"}


def fold_block(lines: list[str], literal: bool) -> str:
    """Join an indented block scalar's lines the way YAML's > or | would."""
    stripped = [line.strip() for line in lines]
    if literal:
        return "\n".join(stripped).strip()
    return " ".join(s for s in stripped if s).strip()


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    """Return top-level frontmatter keys and parse errors for one SKILL.md."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, ["no opening '---' frontmatter fence"]
    try:
        end = lines.index("---", 1)
    except ValueError:
        return {}, ["no closing '---' frontmatter fence"]

    fields: dict[str, str] = {}
    errors: list[str] = []
    body = lines[1:end]
    i = 0
    while i < len(body):
        line = body[i]
        match = KEY_RE.match(line)
        if not match:
            i += 1
            continue
        key, value = match.group(1), (match.group(2) or "").strip()
        i += 1
        # Indented continuation lines belong to this key (block scalar or nested map).
        block: list[str] = []
        while i < len(body) and (body[i].startswith((" ", "\t")) or not body[i].strip()):
            block.append(body[i])
            i += 1
        if value[:1] in (">", "|"):
            fields[key] = fold_block(block, literal=value.startswith("|"))
        elif value[:1] in ('"', "'"):
            fields[key] = " ".join([value] + [b.strip() for b in block]).strip()[1:-1]
        else:
            full = " ".join([value] + [b.strip() for b in block if b.strip()]).strip()
            # YAML ends a plain scalar at ": " (new mapping key) or " #" (comment).
            if key == "description" and (": " in full or " #" in full):
                errors.append("plain-scalar description contains ': ' or ' #'; use a '>-' block")
            fields[key] = full
    return fields, errors


def check(path: Path) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one SKILL.md."""
    raw = path.read_bytes().decode("utf-8")
    errors: list[str] = []
    warnings: list[str] = []
    if "\r" in raw:
        line_no = raw[: raw.index("\r")].count("\n") + 1
        errors.append(f"carriage return (first on line {line_no})")
    fields, parse_errors = parse_frontmatter(raw.replace("\r", ""))
    errors.extend(parse_errors)
    fenced = not any("fence" in e for e in parse_errors)
    for key in ("name", "description"):
        if fenced and not fields.get(key):
            errors.append(f"missing '{key}'")
    desc_len = len(fields.get("description", ""))
    if desc_len > HARD_LIMIT:
        errors.append(f"description is {desc_len} chars (limit {HARD_LIMIT})")
    elif desc_len > WARN_LIMIT:
        warnings.append(f"description is {desc_len} chars (target ~600, warn above {WARN_LIMIT})")
    return errors, warnings


def env_comment_lines(path: Path) -> list[int]:
    """Line numbers of `KEY=value  # note` lines that users would copy into the env file.

    The shared _load_infowest_env() keeps an inline comment as part of the value. Env
    files are checked line by line; markdown only inside fences, skipping code fences
    in other languages and shell lines that run a command with an env prefix.
    """
    lines = path.read_bytes().decode("utf-8").replace("\r", "").split("\n")
    if path.suffix != ".md":
        return [n for n, line in enumerate(lines, 1) if ENV_COMMENT_RE.match(line)]
    hits, fence = [], None
    for n, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            fence = None if fence is not None else stripped[3:].strip().lower()
            continue
        if fence is None or fence.split(" ")[0] in CODE_FENCES:
            continue
        if ENV_COMMENT_RE.match(stripped) and not ENV_PREFIX_CMD_RE.match(stripped):
            hits.append(n)
    return hits


def main() -> int:
    """Check all pack skills and print one line per problem."""
    failed = False
    for path in sorted(Path("plugins").glob("*/skills/*/SKILL.md")):
        errors, warnings = check(path)
        for msg in errors:
            print(f"ERROR {path}: {msg}")
        for msg in warnings:
            print(f"warn  {path}: {msg}")
        failed = failed or bool(errors)
    tracked = subprocess.run(
        # -z: NUL-separated and unquoted, so paths with spaces or non-ASCII survive the split
        ["git", "ls-files", "-z", "plugins/*.md", "*env.example", "*.env.sample"],
        capture_output=True, encoding="utf-8", check=True,
    ).stdout.split("\0")
    for name in sorted(filter(None, tracked)):
        for n in env_comment_lines(Path(name)):
            print(f"ERROR {name}:{n}: inline '# comment' on a KEY= line; the env loader keeps it "
                  "as part of the value, so put the comment on its own line")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
