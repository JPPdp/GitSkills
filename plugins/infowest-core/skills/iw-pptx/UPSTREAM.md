Forked from anthropics/skills — pptx.
Last synced: commit 3b3fad9 (2026-08-21).
Vendored/adapted this sync: the office tree (scripts/office/ — validate.py, validators/, helpers/, schemas/), scripts/add_slide.py, scripts/clean.py; scripts/office/soffice.py rewritten for cross-platform use (PATH + macOS/Windows fallbacks, no sandbox shims).

Not re-synced at 3b3fad9 (still the older upstream versions that 9a99217b imported), with InfoWest edits; three-way diff these against the old upstream on the next sync:
- ooxml/scripts/pack.py and unpack.py (byte-identical with iw-docx's ooxml/; keep it that way). pack.py's soffice validation runs through scripts/office/soffice.py's `run_soffice` (it inserts `<skill>/scripts` onto sys.path), and a missing soffice is an error that names `--force` instead of a silent "Skipping validation" exit 0 (2026-11-12).
- scripts/thumbnail.py: PDF conversion runs through `run_soffice` (2026-11-12; it inserts its own directory onto sys.path) and a missing pdftoppm gets a clean error (d0041495).
- scripts/inventory.py: Windows font directories for the overflow font lookup (d0041495).
- scripts/html2pptx.js: Windows fixes for tmpdir, the Playwright env and file:// URLs (d0041495).
- html2pptx.md: `os.tmpdir()` default (d0041495); the "Chart and XML footguns" section ported from 3b3fad9's pptxgenjs guidance (e7fc23c2); an additive "InfoWest override" line after the web-safe-fonts rule (2026-11-12).
- scripts/replace.py, scripts/rearrange.py and ooxml.md: no InfoWest edits since the import.
- SKILL.md carries the brand layer; its commands use `python3`, and its PPTX-to-PDF step runs `python3 scripts/office/soffice.py` instead of bare `soffice`.
