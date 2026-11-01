"""Turn exported .eml files into files Nexonia accepts (PDF/JPG/PNG/GIF).

Usage: python3 -I eml_to_pdf.py <eml_dir> <out_dir>

For each <id>.eml in <eml_dir> it writes to <out_dir>:
  <id>-att-<name>         every attachment, as-is (usually the real invoice or folio)
  <id>-att-<name>.pdf     Office attachments (.xlsx/.xls/.docx/.doc/.csv) converted with
                          LibreOffice, because Nexonia rejects them
  <id>-email.pdf          the email body printed by headless Chrome/Chromium/Edge, with a
                          From/Date/Subject header (for receipts that live only in the body)
  <id>-fwdN.eml           an email forwarded as an attachment, processed like the others
                          (its own -email.pdf and attachments under the <id>-fwdN prefix)

The printed page carries a Content-Security-Policy that blocks scripts and every remote
load, <img>/<link>/<script>/<meta> tags are stripped, and the browser runs with a dead
proxy and a throwaway profile, so no tracking pixels, remote fetches or redirects fire.
Set CHROME_PATH if the browser isn't found. Prints one line per email:
  id | date | from | subject | files written
A message that can't be processed is reported on stderr and skipped.
"""
import email
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from email import policy
from email.message import EmailMessage
from pathlib import Path
from typing import Iterator, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from office.soffice import run_soffice  # noqa: E402

OFFICE_EXT = {".xlsx", ".xls", ".docx", ".doc", ".csv", ".ods", ".odt"}
_BROWSER_PATHS = {
    "darwin": [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ],
    "win32": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ],
}
# Blocks scripts (inline handlers included) and remote loads. scriptEnabled=false in
# --blink-settings would be simpler, but headless Chrome then writes no PDF at all.
_CSP = ('<meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none'; style-src 'unsafe-inline'\">")


def find_browser() -> Optional[str]:
    """Return a Chrome/Chromium/Edge executable path, or None."""
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).is_file():
        return env
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    for candidate in _BROWSER_PATHS.get(sys.platform, []):
        if Path(candidate).is_file():
            return candidate
    return None


def print_html(browser: str, html_path: Path, pdf_path: Path, profile_dir: str) -> None:
    """Print html_path to pdf_path with headless Chrome, network and images blocked."""
    subprocess.run(
        [browser, "--headless", "--disable-gpu", f"--user-data-dir={profile_dir}",
         "--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>",
         "--blink-settings=imagesEnabled=false", "--no-pdf-header-footer",
         f"--print-to-pdf={pdf_path}", Path(html_path).resolve().as_uri()],
        capture_output=True, timeout=90)


def _leaves(part: EmailMessage) -> Iterator[EmailMessage]:
    """Yield leaf parts and forwarded messages (message/rfc822), without entering the latter."""
    if part.get_content_type() == "message/rfc822":
        yield part
    elif part.is_multipart():
        for sub in part.get_payload():
            yield from _leaves(sub)
    else:
        yield part


def _strip_tags(content: str, tag: str) -> str:
    """Remove every <tag ...> until none is left, so nested tricks can't rebuild one."""
    pattern = rf"(?is)<{tag}\b.*?</{tag}\s*>" if tag == "script" else rf"(?is)<{tag}\b[^>]*>"
    while True:
        stripped = re.sub(pattern, "", content)
        if stripped == content:
            return content
        content = stripped


def _convert_office(att: Path, out: Path) -> Optional[Path]:
    """Convert an Office file to <att>.pdf via LibreOffice; warn and return None on failure."""
    final = out / f"{att.name}.pdf"
    final.unlink(missing_ok=True)
    # A private outdir, so soffice's <stem>.pdf can't overwrite a real PDF attachment.
    with tempfile.TemporaryDirectory(prefix="eml2pdf_lo_") as tmp:
        try:
            res = run_soffice(["--headless", "--convert-to", "pdf", "--outdir", tmp, str(att)],
                              capture_output=True, timeout=180)
        except Exception as exc:  # no LibreOffice, Python < 3.10, timeout
            print(f"warning: couldn't convert {att.name} to PDF ({type(exc).__name__}: {exc}); "
                  "it needs LibreOffice and Python 3.10+", file=sys.stderr)
            return None
        converted = Path(tmp) / f"{att.stem}.pdf"
        if res.returncode != 0 or not converted.exists():
            print(f"warning: LibreOffice couldn't convert {att.name} (exit {res.returncode})",
                  file=sys.stderr)
            return None
        shutil.move(str(converted), str(final))
    return final


def process(msg: EmailMessage, mid: str, out: Path, browser: Optional[str], profile: str) -> List[str]:
    """Write one message's attachments and printed body to out; return the file names."""
    written: List[str] = []
    used = set()
    fwd = 0
    for part in _leaves(msg):
        if part is msg:
            continue
        if part.get_content_type() == "message/rfc822":
            fwd += 1
            inner = part.get_payload(0)
            inner_id = f"{mid}-fwd{fwd}"
            (out / f"{inner_id}.eml").write_bytes(inner.as_bytes())
            written.append(f"{inner_id}.eml")
            written += process(inner, inner_id, out, browser, profile)
            continue
        name = part.get_filename()
        if not name:
            continue
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)
        stem, dot, ext = safe.rpartition(".") if "." in safe else (safe, "", "")
        n = 1
        while safe.lower() in used:
            n += 1
            safe = f"{stem}-{n}{dot}{ext}"
        used.add(safe.lower())
        att = out / f"{mid}-att-{safe}"
        att.write_bytes(part.get_payload(decode=True) or b"")
        written.append(att.name)
        if att.suffix.lower() in OFFICE_EXT:
            final = _convert_office(att, out)
            if final:
                written.append(final.name)
    body = msg.get_body(preferencelist=("html", "plain"))
    content = body.get_content() if body else ""
    if body is not None and body.get_content_type() == "text/plain":
        content = '<pre style="white-space:pre-wrap">' + html.escape(content) + "</pre>"
    for tag in ("script", "img", "link", "meta"):
        content = _strip_tags(content, tag)
    header = ('<div style="font:12px sans-serif;border-bottom:1px solid #999;margin-bottom:8px">'
              f"<b>From:</b> {html.escape(str(msg['from']))}<br><b>Date:</b> {html.escape(str(msg['date']))}<br>"
              f"<b>Subject:</b> {html.escape(str(msg['subject']))}</div>")
    html_path = out / f"{mid}.html"
    html_path.write_text('<meta charset="utf-8">' + _CSP + header + content, encoding="utf-8")
    if browser:
        pdf = out / f"{mid}-email.pdf"
        pdf.unlink(missing_ok=True)
        try:
            print_html(browser, html_path, pdf, profile)
        except (subprocess.TimeoutExpired, OSError) as exc:
            print(f"warning: couldn't print {mid} ({type(exc).__name__}: {exc})", file=sys.stderr)
        if pdf.exists():
            written.append(pdf.name)
    return written


def main() -> None:
    """Convert every .eml in argv[1] into Nexonia-ready files in argv[2]."""
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    # A piped stdout on Windows is cp1252, and receipt subjects often carry emoji.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    if not browser:
        print("warning: no Chrome/Chromium/Edge found (set CHROME_PATH); email bodies won't be printed",
              file=sys.stderr)
    profile = tempfile.mkdtemp(prefix="eml2pdf_")
    try:
        for eml in sorted(src.glob("*.eml")):
            mid = eml.stem
            try:
                msg = email.message_from_bytes(eml.read_bytes(), policy=policy.default)
                subj, frm, date = str(msg["subject"]), str(msg["from"]), str(msg["date"])
                written = process(msg, mid, out, browser, profile)
            except Exception as exc:  # one malformed message shouldn't stop the batch
                print(f"warning: skipped {eml.name} ({type(exc).__name__}: {exc})", file=sys.stderr)
                continue
            print(mid, "|", date[:16], "|", frm[:40], "|", subj[:70], "|", ", ".join(written))
    finally:
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
