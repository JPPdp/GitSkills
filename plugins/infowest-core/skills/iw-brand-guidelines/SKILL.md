---
name: iw-brand-guidelines
description: >-
  Apply InfoWest or Fiber Fast Homes (FFH) brand identity — the visual layer of any artifact.
  Provides InfoWest's palette (Amber #FFC10E, Orient blue #005187) and Lato typography, plus FFH's
  palette (Light Blue #0FA5D9, Dark Blue #1B262F) and Montserrat, with logo rules and design
  principles for both brands. Use when branding a document, deck, email, report, or marketing
  piece, or when the user mentions InfoWest or FFH brand colors, logos, fonts, or
  fiberfasthomes.com styling. Always trigger for anything naming Fiber Fast Homes or FFH. NOT the
  Word/PowerPoint mechanics (iw-docx, iw-pptx) or the writing itself
  (iw-internal-comms) — this is how an artifact looks.
---

# InfoWest Brand Guidelines

Universal brand identity reference for InfoWest-branded artifacts, plus the Fiber Fast Homes (FFH) brand for staff doing FFH work.

## Brand Selection (do this first)

InfoWest and Fiber Fast Homes are sister companies under Boston Omaha Broadband. Some staff handle work for both.

- **Default: InfoWest.** Use the InfoWest spec below.
- **Fiber Fast Homes:** If the request mentions Fiber Fast Homes, FFH, fiberfasthomes.com, or the artifact is clearly for FFH (FFH customers, FFH communities, FFH leadership), read `references/ffh-brand-guidelines.md` and use it instead of the InfoWest spec. FFH essentials: Light Blue `#0FA5D9`, Dark Blue `#1B262F`, White; Montserrat typography; dark blue backgrounds with light blue headlines/CTAs on documents and marketing materials; capitalize the "I" in Internet. Official FFH logo PNGs are bundled in this skill's `assets/` directory, and Montserrat TTFs in `assets/fonts/` (same install step as Lato below; fallback stack `Montserrat, Arial, sans-serif`).
- **Ambiguous:** If both companies are plausible, ask which brand before building.
- Never mix the two palettes in one artifact.

This skill is the visual brand layer: how an artifact looks (color, type, logo, name). It doesn't build files or write copy.

- **Files:** Build Word and PowerPoint files with `iw-docx` / `iw-pptx` where installed (Claude Code); otherwise (claude.ai) use the default `docx`, `pptx`, `xlsx`, or `pdf` skill and apply this skill's palette, fonts, and logos on top. Install the bundled fonts (see Typography) before rendering, and pull logos from `assets/` rather than recreating them.
- **Words:** This skill sets the look, not the message. Operational docs and internal comms follow `iw-internal-comms`; for marketing copy, write to the tone notes here (warm, trustworthy, established ISP) and the FFH writing rules when it's an FFH piece.

## Brand Essentials (Always Apply)

### Colors

**Core Pair:**
- **Amber** `#FFC10E` — primary gold, warmth and energy
- **Orient** `#005187` — primary blue, trust and authority

**Accents:**
- Midnight Blue `#003366` — depth, dark backgrounds
- Mariner `#2A7DE1` — lighter blue for variety and secondary elements
- Fuel Yellow `#EDA928` — warm gold variation
- Supernova `#FFCC00` — bright, high-energy yellow

**Neutrals:**
- Cod Gray `#111111` — primary text, near-black
- Dove Gray `#666666` — secondary text, captions
- Silver Chalice `#999999` — muted text, subtle borders

### Typography

**Lato** is the only approved typeface. Weight 400 for body text, 700 for subheadings, 900 (Black) for headings and display. The brand guide also shows 800 (Heavy), but Google Fonts' Lato 900, the bundled face, is drawn from Lato 2.0's Heavy, so 800 and 900 render the same: use 900 and separate heading levels by size. As a size guide: headings/display 24pt+, subheadings 16-20pt, body 10.5-12pt. No overly stylized fonts. Fallback stack: `Lato, Arial, sans-serif`.

**Bundled font files:** Lato (300/400/700/900 + Italic) and Montserrat (400/600/700/800, for FFH) TTFs are in `assets/fonts/`, with their license in `assets/fonts/OFL.txt`. Before rendering any docx, pptx, xlsx, or PDF, install them so the output uses the brand font instead of a silent fallback:

```bash
mkdir -p ~/.fonts && cp <skill-dir>/assets/fonts/*.ttf ~/.fonts/ && fc-cache -f   # Linux, claude.ai
cp <skill-dir>/assets/fonts/*.ttf ~/Library/Fonts/                                  # macOS
```

On Windows, select the TTFs in Explorer and choose Install. For HTML artifacts, load from Google Fonts instead (`fonts.googleapis.com/css2?family=Lato:wght@300;400;700;900`) with the fallback stack; bundled TTFs can't be embedded in an artifact.

### Corporate Name

Always "InfoWest" (capital I, capital W, no space). Never "Infowest", "Info West", "INFOWEST", or "info west".

**Tagline:** "The Internet People"

### Logo

- Master logo is the default; use variations only when the master won't work
- Always include the tagline "The Internet People" beneath the logo
- Minimum size: 1.25" (print) / 90px width (digital)
- Never alter the logo shape, rotation, or color
- **Official logo files are bundled in `assets/`** (infowest-logo-master.png plus on-blue, black-outline, inverted, and all-white variants, each also as a vector `.svg`; FFH logos also there). Use these files, never recreate the logo.
- **Icon:** the square "IW" badge (`infowest-icon-128.png`, `infowest-icon-180.png`, multi-size `infowest-icon.ico`) is for favicons, app icons, and avatars only, where the full logo can't be legible. It carries no tagline by design; anywhere the full logo fits, use the logo.
- The tagline is lettered in Lato Black. Artwork where the "h" in "The" stands taller than the "T" is the retired pre-2025 version; don't use it.

Read `references/brand-guidelines.md` for full palette tables with HEX/RGB values and complete typography spec.

## Design Principles

1. **Clean over clever** — readable layouts and clear hierarchy beat decorative flourishes
2. **Warm professionalism** — not cold corporate, not casual startup. Friendly and credible.
3. **Consistent brand presence** — every design should feel unmistakably InfoWest
4. **Purposeful color usage** — Amber draws the eye to what matters; Orient anchors and structures
5. **Generous spacing** — let content breathe. White space is a design element.

## Color Application by Artifact Type

### Documents (reports, proposals, memos)

- **Headings:** Orient `#005187`
- **Body text:** Cod Gray `#111111`
- **Accents and dividers:** Amber `#FFC10E` lines, callout boxes, key highlights
- **Table headers:** Orient background with white text
- **Secondary text and captions:** Dove Gray `#666666`
- **Footer:** "InfoWest | The Internet People" in Dove Gray, Amber accent line above

### Presentations

- **Title slides:** Orient background with white/Amber text, or white background with Orient text
- **Content slides:** White background, Orient headings, Cod Gray body
- **Accent slides:** Midnight Blue `#003366` background with white/Amber text
- **Charts and data:** Orient primary, Amber secondary, then Mariner, Midnight Blue, and Fuel Yellow for additional series

### Emails and Newsletters

- **Header bar:** Orient background with white text/logo
- **CTA buttons:** Amber background with dark text (Cod Gray or Black)
- **Body:** White background with Cod Gray text
- **Footer:** Dove Gray text, include tagline
- Keep formatting simple and scannable; avoid heavy design in email

### Marketing Materials (flyers, banners, ads)

- **Color blocking:** Bold Amber + Orient sections for strong brand presence
- **Energy and excitement:** Supernova `#FFCC00` and Mariner `#2A7DE1` for promotional pieces
- **Headlines:** Lato 900 for impact
- **Tagline:** Always include "The Internet People" when the logo appears
- Warm, approachable, trustworthy tone (established ISP, not startup)

## Aesthetic Guidance

InfoWest's identity is professional, warm, and trustworthy, not edgy or trendy.

- Amber/gold conveys warmth, reliability, and approachability
- Deep blue conveys trust, expertise, and stability
- Together they create a distinctive pairing that's recognizable and confident

**Avoid:** generic tech aesthetics, purple gradients, neon accents, dark-mode-everything, overly trendy patterns, cold/sterile layouts

## Quick Reference

| Element | Color / Style |
|---------|---------------|
| Primary background | White `#FFFFFF` |
| Primary text | Cod Gray `#111111` |
| Headings | Orient `#005187` |
| Accent / highlight | Amber `#FFC10E` |
| Secondary text | Dove Gray `#666666` |
| Subtle text / borders | Silver Chalice `#999999` |
| Dark backgrounds | Midnight Blue `#003366` |
| CTA / attention | Amber bg, dark text |
| Data visualization primary | Orient `#005187` |
| Data visualization secondary | Amber `#FFC10E` |
| Font | Lato, always (fallback: Arial, sans-serif) |

## Full Specifications

Load `references/brand-guidelines.md` for complete palette tables with HEX/RGB values, full typography specifications, logo variation details, and artifact-specific application guidance.
