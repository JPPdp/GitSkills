# Fiber Fast Homes (FFH) Brand Guidelines Reference

Full FFH brand specifications, from the official FFH Brand Standard and the FFH "Gold Standard" presentation framework. FFH is a sister company of InfoWest under Boston Omaha Broadband. When work is for FFH, use this reference instead of the InfoWest brand spec.

## Corporate Name

"Fiber Fast Homes" in full, or "FFH" as the internal abbreviation. Website: www.fiberfasthomes.com.

Writing rules:
- Be concise, maintain clarity.
- Capitalize the "I" in Internet. Always.

## Color Palette

### Official Brand Colors

| Name | HEX | RGB | Meaning / Usage |
|------|-----|-----|-----------------|
| **Light Blue** | `#0FA5D9` | 15, 165, 217 | Trust, technology. Headlines, CTAs/buttons, QR codes, shapes, key data. |
| **Dark Blue** | `#1B262F` | 27, 38, 47 | Trust, technology. Backgrounds for documents and marketing materials. |
| **White** | `#FFFFFF` | 255, 255, 255 | Quality, safety. Text and headlines on dark backgrounds. |

### Core Usage Rule (from the brand standard)

Documents and marketing materials use dark blue for the background. Light blue is used for headlines, calls to action/buttons, QR codes, and shapes. White is used for text and headlines where fitting.

### Extended Working Palette (observed in the FFH Gold Standard deck, not in the official standard)

The official standard defines only three colors. FFH's own gold-standard presentations extend the palette with these tones. Use them for secondary elements when three colors aren't enough:

| Name | HEX | Usage observed |
|------|-----|----------------|
| Secondary Dark | `#2A333B` | Cards/panels on dark blue backgrounds, secondary structure |
| Gray Blue | `#6E7A85` | Secondary text, captions, muted labels |
| Deep Cyan | `#0B86B0` | Darker variant of light blue for hover/secondary accents |
| Pale Blue Gray | `#DCE4EA` | Light dividers, subtle borders on light backgrounds |
| Near-White Blue | `#F2F6F9` | Light background tint |
| Ice Blue | `#E8F7FC` | Pale callout/card fill |
| Sky Tint | `#BFE8F6` | Pale accent fill |

## Typography

### Primary Font: Montserrat

- Body text: Montserrat (or Montserrat Classic), regular weight
- Headings: Montserrat Bold, Semi Bold, or Extra Bold

Montserrat is a Google Font: `fonts.google.com/specimen/Montserrat`. Fallback stack: `Montserrat, Arial, sans-serif`.

**Bundled font files:** Montserrat TTFs (400 Regular, 600 SemiBold, 700 Bold, 800 ExtraBold) are in this skill's `assets/fonts/`. Install them before rendering docx, pptx, xlsx, or PDF output so the file uses real Montserrat (the install step is in `SKILL.md`, under Typography). For HTML artifacts, import from Google Fonts (`fonts.googleapis.com/css2?family=Montserrat:wght@400;600;700;800&display=swap`) with the fallback stack.

### Secondary Fonts

League Spartan and Gotham may also be used on marketing materials.

### Email

- Email body: Calibri, size 11, black.

### Email Signature Spec

- FFH logo on the left
- Name: Arial Nova, size 12, bold
- Title: Arial Nova, size 10, italicized
- "Fiber Fast Homes": Arial Nova, size 10
- Phone: office and/or cell, prefixed "O:" / "C:", Arial Nova, size 10
- www.fiberfasthomes.com: Arial Nova, size 10
- Required disclaimer in Calibri 7.5, second-to-lightest gray tone:

> This message is intended only for the use of the individual or entity to which it is addressed and may contain private and confidential information. If you are not the intended recipient of this message you are hereby notified that any review, dissemination, distribution or copying of this message or any attachments to this email is strictly prohibited. If you have received this e-mail in error, please immediately notify the sender by replying to this e-mail and delete the message and any attachment(s) from your system. Emails sent or received shall neither constitute acceptance of conducting transactions via electronic means nor shall create a binding contract in the absence of a fully signed written agreement.

## Logo Rules

### Formats

- **Horizontal** and **vertical** formats both approved; choose per placement.
- **Vertical format for sponsorships** (looks better on shirts and mixed with other sponsor logos).
- Icon-only mark exists.
- Must be used with no (transparent) background, and must remain clear and not blurry.

### White Variations

For dark backgrounds, the logo may be converted to all white, or just the "Fiber Fast Homes" text in white. Transparent background required.

### Never Do

- Place the logo on a non-transparent background when transparency is required
- Use blurry logo artwork
- Alter the logo appearance beyond approved variations

### Presentation Placement

Centered for high-impact presentations, or subtly in a corner for recurring templates, with light blue accents highlighting key elements.

## Imagery & Photography

- High-quality images evoking connectivity and innovation: modern homes, people using technology, fiber-optic infrastructure
- Example subjects: families or professionals using fast Internet at home, happy customers, high-tech devices, fiber cables
- Not heavily filtered; modern, moody feel
- Photos with people: mixed gender and race when available, upbeat, high resolution

## Tone of Voice

Friendly, professional, approachable, with emphasis on modern technology and innovation.

Example copy: "We're here to make your home smarter, faster, and more connected. Our fiber-optic Internet service is designed for the future."

Taglines:
- "More Speed. More Bandwidth. More Service. More Possibilities."
- "You've never experienced Internet like this before"

## Presentation Standards (FFH Gold Standard)

Six slide archetypes. Overall principles: simplicity, readability, professional tone, no unnecessary decorative elements, animations, or excess imagery.

### Title Slide
- Dark blue background
- Large, bold, concise headline (6-8 words max) in white; minimal supporting text
- Logo centered or in corner; light blue accents applied sparingly

### Section Break Slide
- Dark blue background, light blue accents, subtle geometric patterns
- Single impactful statement, large text, centered or left-aligned
- No body text, no bullet points

### Content Slide
- Single idea per slide; clean white background, bold dark blue titles
- 3-5 concise bullet points, short phrases (not full sentences)
- Whitespace and hierarchy over crowding; logos present but unobtrusive
- Charts, diagrams, icons kept simple

### Data / Metrics Slide
- One key insight per chart; remove gridlines, unnecessary labels, excess colors
- Light blue for key data, dark blue for structure and secondary elements
- Titles state the insight or conclusion, not just describe the data
- Supporting bullets brief and focused

### Strategy Slide
- Headline states the conclusion or recommendation directly
- Supporting bullets give rationale/evidence, minimal detail
- Deliberate light/dark blue use; clean, intuitive diagrams; no narrative paragraphs

### Closing Slide
- Follows the same dark blue system; confident, direct tone

## Not Specified in FFH Standards

The FFH standard does not define: RGB/CMYK/Pantone values (RGB above derived from hex), minimum logo size, clear-space/exclusion-zone measurements, placement grid, print sizing, web CSS standards, accessibility contrast requirements, page margin/grid systems, or heading/body sizes in points outside the email rules. Use reasonable professional judgment for these, consistent with the gold-standard deck's look.

## Bundled Logo Assets

Official FFH logo files (transparent PNG) are bundled in this skill's `assets/` directory. Use these actual files; never recreate or approximate the logo:

| File | Variant | Use on |
|------|---------|--------|
| `assets/ffh-logo-horizontal.png` | Horizontal, color, dark text | Light backgrounds |
| `assets/ffh-logo-horizontal-white-text.png` | Horizontal, color icon, white text | Dark backgrounds |
| `assets/ffh-logo-vertical.png` | Vertical, color, dark text | Light backgrounds; sponsorships |
| `assets/ffh-logo-vertical-white-text.png` | Vertical, color icon, white text | Dark backgrounds |
| `assets/ffh-logo-vertical-all-white.png` | Vertical, all white | Dark backgrounds when the color icon doesn't fit |
| `assets/ffh-logo-icon.png` | Icon-only mark | Small placements, favicons, watermarks |

No all-white horizontal version is currently available; use the white-text horizontal or the all-white vertical for dark backgrounds.
