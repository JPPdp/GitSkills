# Footage & Materials Extraction Patterns

This is the shared parsing reference for both the **weekly fiber footage report** and **ad-hoc footage pulls**. Field techs write comments in their own shorthand, but the shapes are consistent enough that a small set of regex patterns covers most cases.

The principle: extract what the crew member *stated*. If they say "1,720 ft / 12ct with 280 ft of waste," use 1,720, because that matches their drum usage. Tyler Buchanan in particular reports drum totals (waste included). Don't try to net out waste.

---

## Fiber Patterns

### Strand-count patterns

Most fiber comments include `<footage>ft/<count>ct` or `<footage> ft. of <count> count`. Track each strand count separately — Randon's report breaks 12ct out from 48/96/144.

| Pattern (regex-ish) | Example | Strand count |
|---|---|---|
| `\d[\d,]* ?ft\s*/\s*12 ?ct` | `880ft/12ct`, `1,720 ft / 12 ct` | 12 |
| `\d[\d,]* ?ft\s*/\s*48 ?ct` | `260ft # 23532512` followed by "48 count" | 48 |
| `\d[\d,]* ?ft\s*/\s*96 ?ct` | `2,640ft/96ct` | 96 |
| `\d[\d,]* ?ft\s*/\s*144 ?ct` | `8,220ft/144ct` | 144 |
| `\d[\d,]* ?ft\.? of \d+ count` | `422 ft. Of 12 count pulled` | parse the count |
| `\d[\d,]* ?ft\s+\d+ ?ct` (no slash) | `1,580ft 12ct` | parse the count |

When extracting, normalize comma-separated thousands (`1,720` → 1720).

### Drum / reel numbers

Drum prefix tells you cable type:

- `#25167xxx`, `#22030xxx`, `#22040xxx`, `#23xxxxxx`, `#24xxxxxx` → fiber drums (lot prefixes vary by manufacturer, from 2 to 5 digits)
- `#1YZ000xxx` → conduit drums (InfoWest's internal numbering)

Patterns to grab the drum number:
- `Drum#\d+[A-Z]?` → `Drum#25167607`, `Drum#23325559A`
- `Drum #\d+` → `Drum #1YZ000054`
- `#\d{6,}` after a footage line → `880ft/12ct. #25167607`
- `Reel ?# ?\d+` → `Reel # 1YZ000056`

Always log the drum number in the activity entry — it's how Randon ties pulls back to inventory.

---

## Conduit Patterns

### Drop totals

Conduit comments almost always reference the orange 1.25" HDPE drum:

| Pattern | Example |
|---|---|
| `Dropped conduit.*?\d[\d,]* ?ft.*?#1YZ\d+` | `Dropped conduit 1,240ft #1YZ000086.` |
| `Used N reels` followed by per-reel footage | `Used 2 reels - 1,410ft #079. 1,800ft #073.` (sum 3210 ft from drum 1YZ000079 and 1YZ000073) |
| `Dropped \d[\d,]* ?ft.*?#1YZ\d+` | `Dropped 1,050 feet. #1YZ000030` |
| `\d[\d,]* ?ft #(?:1YZ)?\d+` | `230ft #1YZ000081` |
| `\d[\d,]* of 1.25"? (orange )?ducting from drum#?\d+` | `3892' of 1.25" ducting used from drum #1YZ000022` |

If a comment lists multiple reels with separate footages, sum them and credit the total. Note each drum number.

### Couplers

Couplers are usually called out as `Used N coupler(s)` or `Used N couplers` after the footage. Count them — Randon tracks couplers separately from footage.

### Don't count

- `Dropped off conduit reel. Drum#1YZ000065` — reel delivery, no installation
- `Sent a message about a Monday Drop` — coordination, not work
- Bluestakes ticket entries (`A60500614`, `C60630364` etc.) — locate requests
- Map uploads, redline PDFs, polymap transfers
- `Vetro & Polymap Transfer done`
- `@<name> assigned as Project Manager` (ClickBot auto-comments)

---

## Materials Patterns

Crews call out materials inconsistently. Look for these forms:

### Vaults & enclosures

| Phrase | What it means |
|---|---|
| `flared vault`, `17/30 flared`, `17x30 flare` | standard flared underground vault |
| `large vault`, `24x36` | upgraded vault for splice points |
| `flower pot` | small handhole, single-lid |
| `Set N flared vaults` | count N |
| `Set N flower pots` | count N |
| `12x12 wall mount box`, `12x12x8 box` | exterior box for ShowMe / drop terminations |
| `Mounted box for <vault id>` | wall-mount install at a customer location |

### Splicing materials

| Phrase | What it means |
|---|---|
| `tyco D can` / `tyco c can` / `D tray` / `c tray` | splice closure body and internal tray (D = larger, C = smaller) |
| `1:8 splitter`, `1:8 bare splitter`, `1:8 pluggable splitter`, `1:12` | PON splitters; "bare" feeds spliced strands, "pluggable" uses SC/APC |
| `ShowMe 8 port` | InfoWest's standard MDU patch enclosure |
| `OFDC C` | outdoor fiber distribution closure (Tyco) |
| `pre-term`, `pre-terms used` | pre-terminated drop cable (commonly 200', 300', 400', 500') |
| `peelable drop` | preconnectorized drop with peelable jacket for MDU runs |

### Conduit fittings & EMT

| Phrase | What it means |
|---|---|
| `coupler`, `1 1/4" coupler` | inline HDPE coupler |
| `3/4" male end connector`, `male emt connector` | EMT-to-conduit transition |
| `stick of 3/4" emt`, `ft of flex` | rigid or flex conduit on customer riser |
| `riser pipe`, `unistrut clamp`, `stand off mount` | overhead/wall riser hardware |

### Notes for the report

- The weekly report tracks footage primarily and notes materials in the per-day activity log. Don't try to total materials across the week unless asked.
- An ad-hoc daily pull often *does* want a materials line per entry — see `ad-hoc-footage-pull.md` for output format.
- "Used X" lists are usually inventory call-outs at the end of a shift — pull them verbatim into the activity log.

---

## Comment Author = Submitter

The `user.username` field on a comment is the submitter. For footage reports, that name is the person credited with the work. Examples from real comments:

- Tyler Buchanan — primary STG/HUR/WAS puller (most comments)
- Mark Hansen — CDC fiber/conduit puller
- Ryan Cooke — Long Valley / CDC
- Joey Santos — RCH and customer drops (Slack-primary, see weekly procedure)
- Kellen Vernon — drops, planning
- Gab Tremblay — coordination + occasional pulls
- Matt Fort / Collin Shumway / Drew Hansen — splicing

ClickBot comments (`user.id === -1`) are auto-generated status messages — skip them.

---

## Worked Example

Raw comment text:
```
Installed fiber from
DV014-015.
DV015-016
DV016-017.
Total- 1,720ft/12ct #25167607. With 280ft of waste.
```

Extracted record:
```yaml
submitter: Tyler Buchanan
fiber_12ct: 1720           # stated total, includes waste
drum: "25167607"
nodes: ["DV014-015", "DV015-016", "DV016-017"]
notes: "280ft waste"       # log it, but don't subtract
```
