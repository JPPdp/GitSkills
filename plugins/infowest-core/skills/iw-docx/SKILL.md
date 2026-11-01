---
name: iw-docx
description: "Create, edit, and analyze branded Word documents (.docx) for InfoWest or its sister company Fiber Fast Homes (FFH). Applies InfoWest's palette (Amber #FFC10E, Orient blue #005187) with Lato typography by default, or FFH's palette (Light Blue #0FA5D9, Dark Blue #1B262F) with Montserrat when the document is for Fiber Fast Homes. Always use this skill for any Word document mentioning InfoWest, Fiber Fast Homes, or FFH. Supports creation, editing with tracked changes, redlining, and content analysis."
---

# DOCX creation, editing, and analysis

## Overview

A user may ask you to create, edit, or analyze the contents of a .docx file. A .docx file is essentially a ZIP archive containing XML files and other resources that you can read or edit. You have different tools and workflows available for different tasks.

## Brand Selection (do this first)

- **Default: InfoWest.** Use the InfoWest defaults below.
- **Fiber Fast Homes (FFH):** If the document is for FFH (request mentions Fiber Fast Homes, FFH, fiberfasthomes.com, or FFH customers/communities), read `references/ffh-brand-colors-and-fonts.md` and use the FFH defaults in the section below instead. Same workflows and tools apply; only palette, font, and footer change.
- If ambiguous, ask which brand.

## InfoWest Document Defaults

All InfoWest documents must follow these brand standards. Read `references/brand-colors-and-fonts.md` for the complete color reference. Official InfoWest logo PNGs (master, on-blue, black-outline, inverted, all-white) are bundled in `assets/`; use those files when placing the logo.

### Typography
| Element | Font | Weight | Size |
|---------|------|--------|------|
| Heading 1 | Lato | 900 (Black) | 28pt |
| Heading 2 | Lato | 900 (Black) | 22pt |
| Heading 3 | Lato | 700 (Bold) | 16pt |
| Body text | Lato | 400 (Regular) | 11pt |
| Captions | Lato | 300 (Light) | 9pt |

H1 and H2 share the 900 weight and differ by size: Google Fonts' Lato 900 (the bundled face) is drawn from Lato 2.0's Heavy, so the brand guide's 800 renders the same as 900. Word has no 900 switch; `bold: true` gives Lato Bold (700), so select the Black face by name, as below. Install the fonts from `iw-brand-guidelines` (`assets/fonts/`, install step in its `SKILL.md`) before rendering to PDF.

### Colors
- **Headings**: Orient `#005187`
- **Body text**: Cod Gray `#111111`
- **Accent elements** (callout boxes, key highlights, horizontal rules): Amber `#FFC10E`
- **Table headers**: Orient `#005187` background with white text
- **Secondary text / captions**: Dove Gray `#666666`
- **Footer text**: Dove Gray `#666666`

### Page Layout
- **Margins**: 1" all sides (standard)
- **Line spacing**: 1.15 for body text
- **Paragraph spacing**: 6pt after paragraphs, 12pt before headings
- **Footer**: "InfoWest | The Internet People" in Dove Gray, right-aligned

### docx-js InfoWest Setup

When creating new documents with docx-js, use these InfoWest defaults:

```javascript
const doc = new docx.Document({
  styles: {
    default: {
      document: {
        run: { font: "Lato", size: 22, color: "111111" }, // 11pt body
        paragraph: { spacing: { line: 276, after: 120 } }, // 1.15 line spacing, 6pt after
      },
      // "Lato Black" selects the 900 face; bold must stay off or Word fakes extra weight on top
      heading1: {
        run: { font: "Lato Black", size: 56, bold: false, color: "005187" }, // 28pt
        paragraph: { spacing: { before: 240 } }, // 12pt before headings
      },
      heading2: {
        run: { font: "Lato Black", size: 44, bold: false, color: "005187" }, // 22pt
        paragraph: { spacing: { before: 240 } },
      },
      heading3: {
        run: { font: "Lato", size: 32, bold: true, color: "005187" }, // 16pt
        paragraph: { spacing: { before: 240 } },
      },
    },
  },
  sections: [{
    properties: {
      page: {
        margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 }, // 1 inch
      },
    },
    footers: {
      default: new docx.Footer({
        children: [new docx.Paragraph({
          alignment: docx.AlignmentType.RIGHT,
          children: [new docx.TextRun({
            text: "InfoWest | The Internet People",
            font: "Lato",
            size: 18, // 9pt
            color: "666666",
          })],
        })],
      }),
    },
    children: [/* document content */],
  }],
});
```

## Fiber Fast Homes (FFH) Document Defaults

Use only when the document is for FFH. Read `references/ffh-brand-colors-and-fonts.md` for the full palette and application rules.

### Typography
Montserrat for everything. Headings in Bold/Semi Bold/Extra Bold, body in Regular. Same size scale as InfoWest (H1 28pt, H2 22pt, H3 16pt, body 11pt).

### Colors
- **Headings**: Dark Blue `#1B262F` on white; Light Blue `#0FA5D9` or white on dark backgrounds
- **Body text**: near-black `#1B262F` or `#111111` on white; white on dark
- **Accents** (rules, callout borders, table headers): Light Blue `#0FA5D9`
- **Secondary text / captions / footer**: Gray Blue `#6E7A85`
- **Marketing-style docs** (one-pagers, flyers): Dark Blue `#1B262F` background, Light Blue headlines, white body
- **Footer**: "Fiber Fast Homes | www.fiberfasthomes.com" in Gray Blue, right-aligned

### docx-js FFH Setup

```javascript
const doc = new docx.Document({
  styles: {
    default: {
      document: {
        run: { font: "Montserrat", size: 22, color: "1B262F" }, // 11pt body
        paragraph: { spacing: { line: 276, after: 120 } }, // 1.15 line spacing, 6pt after
      },
      heading1: {
        run: { font: "Montserrat", size: 56, bold: true, color: "1B262F" }, // 28pt
        paragraph: { spacing: { before: 240 } }, // 12pt before headings
      },
      heading2: {
        run: { font: "Montserrat", size: 44, bold: true, color: "1B262F" }, // 22pt
        paragraph: { spacing: { before: 240 } },
      },
      heading3: {
        run: { font: "Montserrat", size: 32, bold: true, color: "0FA5D9" }, // 16pt
        paragraph: { spacing: { before: 240 } },
      },
    },
  },
  sections: [{
    properties: {
      page: {
        margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 }, // 1 inch
      },
    },
    footers: {
      default: new docx.Footer({
        children: [new docx.Paragraph({
          alignment: docx.AlignmentType.RIGHT,
          children: [new docx.TextRun({
            text: "Fiber Fast Homes | www.fiberfasthomes.com",
            font: "Montserrat",
            size: 18, // 9pt
            color: "6E7A85",
          })],
        })],
      }),
    },
    children: [/* document content */],
  }],
});
```

FFH writing rules apply: capitalize the "I" in Internet; be concise.

**Logo files**: official FFH logo PNGs are bundled in `assets/` (horizontal, vertical, white-text and all-white variants, icon mark). Use these files when placing the logo in documents; never recreate it. See `references/ffh-brand-colors-and-fonts.md` for the variant table.

## Workflow Decision Tree

### Reading/Analyzing Content
Use "Text extraction" or "Raw XML access" sections below

### Creating New Document
Use "Creating a new Word document" workflow

### Editing Existing Document
- **Your own document + simple changes**
  Use "Basic OOXML editing" workflow

- **Someone else's document**
  Use **"Redlining workflow"** (recommended default)

- **Legal, academic, business, or government docs**
  Use **"Redlining workflow"** (required)

## Reading and analyzing content

### Text extraction
If you just need to read the text contents of a document, you should convert the document to markdown using pandoc. Pandoc provides excellent support for preserving document structure and can show tracked changes:

```bash
# Convert document to markdown with tracked changes
pandoc --track-changes=all path-to-file.docx -o output.md
# Options: --track-changes=accept/reject/all
```

### Raw XML access
You need raw XML access for: comments, complex formatting, document structure, embedded media, and metadata. For any of these features, you'll need to unpack a document and read its raw XML contents.

#### Unpacking a file
`python3 ooxml/scripts/unpack.py <office_file> <output_directory>`

#### Key file structures
* `word/document.xml` - Main document contents
* `word/comments.xml` - Comments referenced in document.xml
* `word/media/` - Embedded images and media files
* Tracked changes use `<w:ins>` (insertions) and `<w:del>` (deletions) tags

To add a comment without hand-editing the comment parts, use the CLI: `python3 scripts/comment.py <input.docx|dir> "<comment text>" [--author NAME] [--parent COMMENT_ID] [-o out.docx]`. It wires up `comments.xml` and the related parts for you, but the comment stays invisible until you anchor it: add the `<w:commentRangeStart>`/`<w:commentRangeEnd>`/`<w:commentReference>` markers it prints to `word/document.xml`.

## Creating a new Word document

When creating a new Word document from scratch, use **docx-js**, which allows you to create Word documents using JavaScript/TypeScript.

### Workflow
1. **MANDATORY - READ ENTIRE FILE**: Read [`docx-js.md`](docx-js.md) (~500 lines) completely from start to finish. **NEVER set any range limits when reading this file.** Read the full file content for detailed syntax, critical formatting rules, and best practices before proceeding with document creation. Its examples use Arial and black headings; the brand fonts and colors above replace them.
2. Create a JavaScript/TypeScript file using Document, Paragraph, TextRun components (You can assume all dependencies are installed, but if not, refer to the dependencies section below)
3. Export as .docx using Packer.toBuffer()

## Editing an existing Word document

When editing an existing Word document, use the **Document library** (a Python library for OOXML manipulation). The library automatically handles infrastructure setup and provides methods for document manipulation. For complex scenarios, you can access the underlying DOM directly through the library.

### Workflow
1. **MANDATORY - READ ENTIRE FILE**: Read [`ooxml.md`](ooxml.md) (~600 lines) completely from start to finish. **NEVER set any range limits when reading this file.** Read the full file content for the Document library API and XML patterns for directly editing document files.
2. Unpack the document: `python3 ooxml/scripts/unpack.py <office_file> <output_directory>`
3. Create and run a Python script using the Document library (see "Document Library" section in ooxml.md)
4. Pack the final document: `python3 ooxml/scripts/pack.py <input_directory> <office_file>`

The Document library provides both high-level methods for common operations and direct DOM access for complex scenarios.

## Redlining workflow for document review

This workflow allows you to plan comprehensive tracked changes using markdown before implementing them in OOXML. **CRITICAL**: For complete tracked changes, you must implement ALL changes systematically.

**Batching Strategy**: Group related changes into batches of 3-10 changes. This makes debugging manageable while maintaining efficiency. Test each batch before moving to the next.

**Principle: Minimal, Precise Edits**
When implementing tracked changes, only mark text that actually changes. Repeating unchanged text makes edits harder to review and appears unprofessional. Break replacements into: [unchanged text] + [deletion] + [insertion] + [unchanged text]. Preserve the original run's RSID for unchanged text by extracting the `<w:r>` element from the original and reusing it.

Example - Changing "30 days" to "60 days" in a sentence:
```python
# BAD - Replaces entire sentence
'<w:del><w:r><w:delText>The term is 30 days.</w:delText></w:r></w:del><w:ins><w:r><w:t>The term is 60 days.</w:t></w:r></w:ins>'

# GOOD - Only marks what changed, preserves original <w:r> for unchanged text
'<w:r w:rsidR="00AB12CD"><w:t>The term is </w:t></w:r><w:del><w:r><w:delText>30</w:delText></w:r></w:del><w:ins><w:r><w:t>60</w:t></w:r></w:ins><w:r w:rsidR="00AB12CD"><w:t> days.</w:t></w:r>'
```

### Tracked changes workflow

1. **Get markdown representation**: Convert document to markdown with tracked changes preserved:
   ```bash
   pandoc --track-changes=all path-to-file.docx -o current.md
   ```

2. **Identify and group changes**: Review the document and identify ALL changes needed, organizing them into logical batches:

   **Location methods** (for finding changes in XML):
   - Section/heading numbers (e.g., "Section 3.2", "Article IV")
   - Paragraph identifiers if numbered
   - Grep patterns with unique surrounding text
   - Document structure (e.g., "first paragraph", "signature block")
   - **DO NOT use markdown line numbers** - they don't map to XML structure

   **Batch organization** (group 3-10 related changes per batch):
   - By section: "Batch 1: Section 2 amendments", "Batch 2: Section 5 updates"
   - By type: "Batch 1: Date corrections", "Batch 2: Party name changes"
   - By complexity: Start with simple text replacements, then tackle complex structural changes
   - Sequential: "Batch 1: Pages 1-3", "Batch 2: Pages 4-6"

3. **Read documentation and unpack**:
   - **MANDATORY - READ ENTIRE FILE**: Read [`ooxml.md`](ooxml.md) (~600 lines) completely from start to finish. **NEVER set any range limits when reading this file.** Pay special attention to the "Document Library" and "Tracked Change Patterns" sections.
   - **Unpack the document**: `python3 ooxml/scripts/unpack.py <file.docx> <dir>`
   - **Merge fragmented runs**: `python3 scripts/merge_runs.py <dir>` — Word splits a single run of text across many `<w:r>` elements (rsid, spell-check, and edit boundaries). Merging adjacent identically-formatted runs first is what makes grep and find/replace against `word/document.xml` actually match.
   - **Note the suggested RSID**: The unpack script will suggest an RSID to use for your tracked changes. Copy this RSID for use in step 4b.

4. **Implement changes in batches**: Group changes logically (by section, by type, or by proximity) and implement them together in a single script. This approach:
   - Makes debugging easier (smaller batch = easier to isolate errors)
   - Allows incremental progress
   - Maintains efficiency (batch size of 3-10 changes works well)

   **Suggested batch groupings:**
   - By document section (e.g., "Section 3 changes", "Definitions", "Termination clause")
   - By change type (e.g., "Date changes", "Party name updates", "Legal term replacements")
   - By proximity (e.g., "Changes on pages 1-3", "Changes in first half of document")

   For each batch of related changes:

   **a. Map text to XML**: Grep for text in `word/document.xml` to verify how text is split across `<w:r>` elements.

   **b. Create and run script**: Use `get_node` to find nodes, implement changes, then `doc.save()`. See **"Document Library"** section in ooxml.md for patterns.

   **Note**: Always grep `word/document.xml` immediately before writing a script to get current line numbers and verify text content. Line numbers change after each script run.

5. **Pack the document**: After all batches are complete, convert the unpacked directory back to .docx:
   ```bash
   python3 ooxml/scripts/pack.py unpacked reviewed-document.docx
   ```

   Then validate the tracked changes against the original to catch any text changed without `<w:ins>`/`<w:del>` wrappers:
   ```bash
   python3 scripts/office/validate.py reviewed-document.docx --original original.docx --author "Reviewer Name"
   ```

6. **Final verification**: Do a comprehensive check of the complete document:
   - Convert final document to markdown:
     ```bash
     pandoc --track-changes=all reviewed-document.docx -o verification.md
     ```
   - Verify ALL changes were applied correctly:
     ```bash
     grep "original phrase" verification.md  # Should NOT find it
     grep "replacement phrase" verification.md  # Should find it
     ```
   - Check that no unintended changes were introduced


## Converting Documents to Images

To visually analyze Word documents, convert them to images using a two-step process:

1. **Convert DOCX to PDF** (`scripts/office/soffice.py` finds LibreOffice even when `soffice` isn't on PATH, and uses a private profile so it works while LibreOffice is open):
   ```bash
   python3 scripts/office/soffice.py --headless --convert-to pdf document.docx
   ```

2. **Convert PDF pages to JPEG images**:
   ```bash
   pdftoppm -jpeg -r 150 document.pdf page
   ```
   This creates files like `page-1.jpg`, `page-2.jpg`, etc.

Options:
- `-r 150`: Sets resolution to 150 DPI (adjust for quality/size balance)
- `-jpeg`: Output JPEG format (use `-png` for PNG if preferred)
- `-f N`: First page to convert (e.g., `-f 2` starts from page 2)
- `-l N`: Last page to convert (e.g., `-l 5` stops at page 5)
- `page`: Prefix for output files

Example for specific range:
```bash
pdftoppm -jpeg -r 150 -f 2 -l 5 document.pdf page  # Converts only pages 2-5
```

## Code Style Guidelines
**IMPORTANT**: When generating code for DOCX operations:
- Write concise code
- Avoid verbose variable names and redundant operations
- Avoid unnecessary print statements

## Dependencies

Required dependencies (install if not available):

Commands in this skill use `python3`; on Windows, run them with `python` (or `py`) instead.

- **pandoc**: `sudo apt-get install pandoc` (Linux) / `brew install pandoc` (macOS) / `winget install JohnMacFarlane.Pandoc` (Windows) (for text extraction)
- **docx**: `npm install -g docx` (for creating new documents)
- **LibreOffice**: `sudo apt-get install libreoffice` (Linux) / `brew install --cask libreoffice` (macOS) / `winget install TheDocumentFoundation.LibreOffice` (Windows) (for PDF conversion). `soffice` may not be on PATH after install: macOS `/Applications/LibreOffice.app/Contents/MacOS/soffice`, Windows `C:\Program Files\LibreOffice\program\soffice.exe`. `scripts/office/soffice.py` and `ooxml/scripts/pack.py` check those locations automatically.
- **Poppler**: `sudo apt-get install poppler-utils` (Linux) / `brew install poppler` (macOS) / download Poppler for Windows and add its `bin/` directory to PATH (no reliable winget package) (for pdftoppm to convert PDF to images)
- **lxml**: `pip install lxml` (for XML parsing)
- **defusedxml**: `pip install defusedxml` (for secure XML parsing)
