Forked from anthropics/skills — docx.
Last synced: commit 3b3fad9 (2026-08-21).
Vendored/adapted this sync: the office tree (scripts/office/ — validate.py, validators/, helpers/, schemas/), scripts/merge_runs.py, scripts/comment.py; scripts/office/soffice.py rewritten for cross-platform use (PATH + macOS/Windows fallbacks, no sandbox shims).

scripts/document.py adapted to import DOCXSchemaValidator/RedliningValidator from the vendored office tree (scripts/office/validators/) — it inserts scripts/office/ onto sys.path so the validators' internal absolute imports resolve. The old ooxml/scripts/{validate.py,validation/} and ooxml/schemas/ trees were removed once nothing referenced them; ooxml/scripts/ keeps only pack.py and unpack.py.

InfoWest adaptations to carry across syncs:
- ooxml/scripts/pack.py (byte-identical with iw-pptx's copy; keep it that way): soffice validation runs through scripts/office/soffice.py's `run_soffice` (it inserts `<skill>/scripts` onto sys.path), and a missing soffice is an error that names `--force` instead of a silent "Skipping validation" exit 0 (2026-11-12).
- SKILL.md: the DOCX-to-PDF step runs `python3 scripts/office/soffice.py --headless --convert-to pdf ...` instead of bare `soffice`; commands use `python3`.
- docx-js.md: an additive "InfoWest override" note (brand fonts and colors replace upstream's Arial and black headings) plus two parenthetical notes on the Arial "ALWAYS" rules. The upstream text is otherwise untouched.
