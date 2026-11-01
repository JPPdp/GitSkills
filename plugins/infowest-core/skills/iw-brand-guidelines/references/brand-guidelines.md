# InfoWest Brand Guidelines Reference

Full brand specifications extracted from the official InfoWest Brand & Style Guide (2025 edition).

Amber's RGB is derived from its HEX. Both style guide editions misprint it (2021: `254, 198, 43`; 2025: `255, 193, 43`); `#FFC10E` is the value that never changed between editions, so it is canonical.

## Corporate Name

Always write as "InfoWest" (capital I, capital W, no space). Never "Infowest", "Info West", "INFOWEST", or "info west". This applies to all contexts: documents, presentations, emails, ads, press releases, print, code comments, alt text, etc.

Tagline: "The Internet People" (may be used separately as a text element, but never use the InfoWest logo without the tagline beneath it).

## Logo Rules

- Master logo must be used at all times; use variations only when the master won't work
- Logo shape must never be altered; always position horizontally
- Minimum size: 1.25" (print) / roughly 90px width (digital equivalent)
- Protect from folds, staples, hole-punches, and other obstructions
- Do not use the InfoWest logo without its tagline "The Internet People"
- The tagline may be used independently as a text element

### Logo Variations Available

1. **Master logo** (full color on white/light backgrounds) — default choice
2. **On blue background** (full color logo with white tagline on Orient)
3. **On white/transparent** (black outlined version)
4. **On black/dark background** (inverted for dark backgrounds)
5. **All white** (white outlined version, transparent, for Orient or Midnight Blue backgrounds)

Each variation ships in `assets/` as a PNG plus an SVG of the same name. The SVGs are the vector masters (built from the IMS frontend's logo component, the most complete source left); use them when a design needs a size the PNGs don't cover, and regenerate the PNGs from them after any change.

The on-blue variant uses flat Orient. Pre-2025 artwork sat on a bright radial blue gradient instead; `assets/reference/on-blue-gradient.svg` keeps a measured reconstruction of that background (reference only, not a brand color and not a logo file) in case the gradient is ever wanted back. The original raster is `assets/infowest-logo-on-blue.png` at iw-skills commit `615cd78`, which carries the retired tagline.

### Tagline Lettering

The tagline under the logo is set in Lato Black (900) with tightened tracking, per the 2025 style guide. Older artwork (2021 guide and earlier) set it in a geometric sans whose "h" stands noticeably taller than the "T"; that version is retired. If a file shows the tall "h", it's outdated: replace it with the bundled assets.

### Logo Misuse (Never Do)

- Alter the logo shape in any way
- Use without the tagline
- Place on busy/cluttered backgrounds without clear space
- Scale below minimum size
- Rotate, skew, or recolor

## Color Palette

### Core Brand Colors

| Name | HEX | RGB | Usage |
|------|-----|-----|-------|
| **Amber** | `#FFC10E` | 255, 193, 14 | Primary brand yellow/gold |
| **Orient** | `#005187` | 0, 81, 135 | Primary brand blue |
| **White** | `#FFFFFF` | 255, 255, 255 | Backgrounds, text on dark |
| **Black** | `#010101` | 1, 1, 1 | Text, dark backgrounds |

### Accent Colors

| Name | HEX | RGB | Usage |
|------|-----|-----|-------|
| **Midnight Blue** | `#003366` | 0, 51, 102 | Darker blue accent |
| **Mariner** | `#2A7DE1` | 42, 125, 225 | Lighter blue accent |
| **Fuel Yellow** | `#EDA928` | 237, 169, 40 | Darker gold accent |
| **Supernova** | `#FFCC00` | 255, 204, 0 | Brighter yellow accent |

### Neutral Colors

| Name | HEX | RGB | Usage |
|------|-----|-----|-------|
| **Cod Gray** | `#111111` | 17, 17, 17 | Near-black, dark text |
| **Dove Gray** | `#666666` | 102, 102, 102 | Secondary text |
| **Silver Chalice** | `#999999` | 153, 153, 153 | Muted text, borders |

All neutral colors may be used in various tints.

### Color Usage Guidance

- Amber + Orient are the primary pairing; use them as the dominant visual identity
- Use accent blues (Midnight Blue, Mariner) for depth and hierarchy within blue tones
- Use accent yellows (Fuel Yellow, Supernova) for variation within gold tones
- Neutrals (Cod Gray, Dove Gray, Silver Chalice) for text hierarchy and subtle elements
- White for backgrounds, cards, and breathing space

## Typography

### Primary Typeface: Lato

Lato is a Google Font, clean and sans-serif with subtle semi-serif flourishes. Use across all designs (print and digital).

- Google Fonts: `fonts.google.com/specimen/Lato`

### Recommended Weights

| Weight | Value | Use For |
|--------|-------|---------|
| Light | 300 | Subtle text, captions, footnotes |
| Regular | 400 | Body text |
| Bold | 700 | Emphasis, subheadings |
| Black | 900 | Headings, hero text, display, impact headings |

Google Fonts offers every weight in normal and italic; only Lato-Italic (400) is bundled. The 2025 guide also shows an 800 (Heavy) specimen. Google Fonts' Lato 900, which is the bundled face and what HTML artifacts load, is drawn from Lato 2.0's Heavy (identical glyph outlines to latofonts.com's Lato 2.015 Heavy, checked 2026-10-29), so 800 and 900 render the same. Use 900 wherever older material says 800 (never fall back to 700, which flattens the heading hierarchy), and separate heading levels by size. Don't install latofonts.com's full Lato 2.0 family alongside: its "Lato Black" is a heavier design under the same name, so Word and PDF output would stop matching the web.

### Size Guide

- Headings/display: 24pt and larger
- Subheadings: 16-20pt
- Body text: 10.5-12pt
- Captions/footnotes: 8-9pt, Lato 300

### Fallback and Bundled Fonts

Fallback stack: `Lato, Arial, sans-serif`. Bundled TTFs (Lato 300/400/700/900 plus Italic) live in this skill's `assets/fonts/`; install them before rendering docx, pptx, xlsx, or PDF output (the install step is in `SKILL.md`, under Typography). For HTML artifacts, import from Google Fonts (`fonts.googleapis.com/css2?family=Lato:wght@300;400;700;900&display=swap`, which loads no italic axis; add `ital,wght@0,300;0,400;0,700;0,900;1,400` if italics are needed) with the fallback stack.

### Typography Rules

- DO use clean and classic faces, with a preference for sans-serif
- DO avoid condensing, excessive tracking, or horizontal scaling
- DO use italicized styles sparingly
- DON'T use fonts that are overly stylized
- DON'T use outline type
- Lato is the primary and preferred typeface for all InfoWest materials

## Color Application by Artifact Type

### Documents

**Color assignments:**
- Headings: Orient (`#005187`), Lato 700 or 900
- Body text: Cod Gray (`#111111`), Lato 400
- Accents and dividers: Amber (`#FFC10E`) horizontal rules or sidebar lines
- Callout boxes: Light Amber tint background with Cod Gray text

**Table styling:**
- Header row: Orient background, White text, Lato 700
- Body rows: White background, Cod Gray text, alternating with a very light gray
- Borders: Silver Chalice (`#999999`) thin lines

**Footer conventions:**
- Dove Gray (`#666666`) text for page numbers, dates, and disclaimers
- Amber accent line above the footer
- Include "InfoWest" and tagline when appropriate

### Presentations

**Slide backgrounds:**
- Standard slides: White or very light neutral
- Section dividers: Orient (`#005187`) full background with White text
- Dark accent slides: Midnight Blue (`#003366`) background

**Title treatments:**
- Title bar: Orient background, White text, Lato 900
- Subtitle: Dove Gray or Amber, Lato 400
- Slide titles: Orient text on white backgrounds, Lato 700

**Data visualization colors:**
- Primary series: Orient (`#005187`)
- Secondary series: Amber (`#FFC10E`)
- Further series: Mariner (`#2A7DE1`), Midnight Blue (`#003366`), Fuel Yellow (`#EDA928`)
- Gridlines and axes: Silver Chalice (`#999999`)

### Email Communications

**Header and footer:**
- Header bar: Orient background with White logo and tagline
- Footer: Dove Gray text, include contact information and tagline

**CTA treatment:**
- Primary CTA buttons: Amber (`#FFC10E`) background, Cod Gray or Black text
- Secondary CTAs: Orient background, White text
- Link text: Orient or Mariner for inline links

**Body layout:**
- Body text: Cod Gray on White, Lato 400
- Keep layouts clean and scannable with generous line height
- Use Amber sparingly for emphasis, not for large blocks

### Marketing and Sales

**Color blocking:**
- Bold Amber and Orient sections create strong brand presence
- Use Supernova (`#FFCC00`) and Mariner (`#2A7DE1`) to inject energy
- Balance warm (Amber/Fuel Yellow) and cool (Orient/Mariner) for visual interest

**Headlines and callouts:**
- Headlines: Lato 900 for impact
- Key statistics or numbers: Amber with large weight for emphasis
- Subheadings: Orient, Lato 700

**Tagline placement:**
- Always include "The Internet People" when the logo appears
- May use the tagline as a standalone design element in marketing contexts

### Print Materials

**CMYK consideration:**
- Convert HEX/RGB values to CMYK for offset printing
- Proof colors before large print runs (screen colors differ from print)
- Request Pantone matches from the brand team for critical pieces

**Minimum logo size:**
- 1.25" width minimum for print
- Ensure clear space around the logo equal to at least the height of the "I" in InfoWest

**Layout guidance:**
- Generous white space, avoid crowding
- Orient for primary text elements, Amber for accents and visual breaks
- Cod Gray for body text (avoid pure Black `#010101` for large text blocks in print; Cod Gray reads cleaner)

### Reports and Data

**Chart color hierarchy:**
1. Orient (`#005187`) — primary data series
2. Amber (`#FFC10E`) — secondary data series (also the highlight color for emphasized data)
3. Mariner (`#2A7DE1`) — additional series
4. Midnight Blue (`#003366`) — additional series
5. Fuel Yellow (`#EDA928`) — additional series

**Table and grid treatment:**
- Header rows: Orient background, White text
- Gridlines: Silver Chalice, thin weight
- Highlighted rows or cells: Light Amber tint
- Footnotes: Dove Gray, Lato 300

**Data emphasis:**
- Use Amber to draw attention to key metrics or KPIs
- Orient for standard data labels
- Avoid using more than 4-5 colors in a single chart

## Bundled Logo Assets

Official InfoWest logo files are bundled in this skill's `assets/` directory. Use these actual files; never recreate or approximate the logo. All include the required tagline "The Internet People":

| File | Variant | Use on |
|------|---------|--------|
| `assets/infowest-logo-master.png` | Master logo, full color, transparent | White/light backgrounds (default; 1600 x 680 px) |
| `assets/infowest-logo-on-blue.png` | Full color on InfoWest blue (baked background) | When the blue-panel treatment is wanted |
| `assets/infowest-logo-black-outline.png` | Black outlined version, transparent | Light backgrounds where color won't work (grayscale print, etc.) |
| `assets/infowest-logo-inverted-on-black.png` | Inverted on black (baked background) | Black backgrounds |
| `assets/infowest-logo-all-white.png` | All-white, transparent (derived from inverted variant) | Dark backgrounds such as Midnight Blue or Orient slides |
| `assets/infowest-icon-180.png` | "IW" badge icon, 180px square | Apple touch icon, app icons, social avatars |
| `assets/infowest-icon-128.png` | "IW" badge icon, 128px square | Favicons (PNG) |
| `assets/infowest-icon.ico` | "IW" badge icon, 16 + 32px | Favicons (`favicon.ico`) |

Respect the minimum size: 1.25" print / ~90px digital width.

The icon is the one mark used without the tagline, and only where the full logo can't be legible (browser tabs, home-screen and app icons, avatars). It is raster only, at 180px at most; there is no vector master yet, so don't scale it up for print or large display, and don't rebuild it from the logo SVG.
