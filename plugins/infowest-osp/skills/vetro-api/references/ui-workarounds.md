# Vetro UI Workarounds

Techniques for things the Vetro FiberMap UI or API can't do directly. All verified on InfoWest's instance.

## High-resolution map export (print-quality)

Vetro's native map/PDF export renders the Mapbox WebGL canvas at device pixel ratio (DPR) 1 — about 1920 px wide, ~116 DPI on an A3 page. Too soft for print. Three ways to get print-resolution output; **Method 0 is the one to use**:

### Method 0 — fully scripted capture via the browser console (best; no DevTools UI)

Verified 2026-09-08 on the Twin Lakes STG.MDU.3626 export. Produces a clean map-only PNG
(no sidebar/toolbar), at a chosen sheet aspect and scale, entirely from `javascript_tool`
/ the console. Four facts make it work:

1. **DPR is cached at map creation, but Vetro remounts the map on SPA route change.**
   Patch `Object.defineProperty(window,'devicePixelRatio',{get:()=>3,configurable:true})`,
   then click a different top-nav app (SLD icon) and back to **FM**. The new Mapbox instance
   reads DPR 3 -> canvas backing store becomes 3x the CSS size. No page reload needed
   (a reload would wipe the patch).
2. **Chrome clamps the WebGL drawing buffer at ~33.2 megapixels.** Above that,
   `gl.drawingBufferWidth/Height` silently comes back smaller than `canvas.width/height` and
   readback returns transparent. Check `gl.drawingBufferWidth === canvas.width` after resizing.
   Practical ceiling at 3:2 is **7050x4698** (33.1 MP) = 196 DPI on a 36x24 sheet. 10800x7200
   (300 DPI) gets clamped -- do not bother.
3. **When the Chrome window is not the foreground window, `document.hidden` is true and
   requestAnimationFrame is paused**, so `map.triggerRepaint()` and the `render` event never
   fire and the buffer stays empty. Call **`map._render(0)`** to render one frame synchronously
   instead. This also drives tile loading: loop `_render(0)` + short sleep until
   `isStyleLoaded() && areTilesLoaded() && !_sourcesDirty && !_styleDirty`.
4. **`preserveDrawingBuffer` is false and cannot be turned on after context creation.**
   Patching `HTMLCanvasElement.prototype.getContext` to force it makes
   `getContextAttributes()` lie (reports `true`) without working, and broke the map mount --
   don't. Instead read the buffer with **`gl.readPixels` in the same synchronous task as
   `_render(0)`**, in horizontal bands, flipping each band's rows (GL is bottom-up) into a
   2D canvas via `putImageData`. 18 bands of 261 rows captured 33 MP in ~240 ms.

Sizing the sheet. Pick the CSS container size, not the pixel size: canvas = CSS x DPR.
For a 36 in wide sheet at 3:2, `W=2350, H=1566` CSS -> 7050x4698. Then
`cssPerInch = W/36` (65.33), and for a round engineering scale
`targetMpp = ft_per_inch * 0.3048 / cssPerInch`. Mapbox uses **512 px tiles**, so
`zoom = log2(78271.51696 * cos(lat) / targetMpp)` -- the 156543.03392 (256 px) constant is
off by exactly one zoom level. 1 in = 30 ft at this size is z 18.765.

Label legibility is why DPR matters: at DPR 3 a 12 CSS px label prints ~0.18 in (13 pt).
Scaling by container enlargement alone (old Method 2) keeps labels at their CSS size, so they
shrink to ~4 pt on the sheet -- unreadable. Always get DPR up first.

Sequence:

```
patch DPR -> remount (SLD icon, then FM) -> verify canvas.width == 3 * clientWidth
set container: position:fixed; left/top 0; width/height = chosen CSS size; z-index 99999
map.resize(); map.jumpTo({center, zoom, bearing:0, pitch:0})
loop map._render(0) until style + tiles loaded
map._render(0); readPixels in bands -> white-filled 2D canvas (getContext('2d',{alpha:false}))
canvas.toBlob(..., 'image/png') -> object URL -> <a download>.click()
restore the container style, map.resize(), and put the basemap back to what the user had
```

Add a `pHYs` chunk afterwards so the file opens at true sheet size instead of at 72 DPI:
`px_per_meter = round(width / sheet_inches * 39.3701)` (7709 for 7050 px over 36 in).
Vetro's own UI state (basemap choice, plan visibility) is server-side per user, so anything
you change in the session persists for them -- change it back when you're done.

File sizes at 7050x4698: satellite ~47 MB PNG, light/vector ~3 MB.

### Method 1 — Chrome DevTools DPR capture (manual, no code)

1. F12 → device toolbar (Ctrl+Shift+M).
2. Show the hidden DPR control: **⋮ (right end of device toolbar) → Add device pixel ratio**. A DPR dropdown appears.
3. Set **DPR = 3**.
4. **Reload the page (Ctrl+R)** — critical. Vetro's Mapbox build caches devicePixelRatio at map creation; without a reload the canvas stays 1x.
5. Compose the view (basemap, layers, framing), then Ctrl+Shift+P → **Capture screenshot**.

Result: ~3x linear resolution. Confirmed 7314×4944 px = ~442 DPI on A3 (2026-07-28).

### Method 2 — container enlargement only (deprecated; shrinks labels, see Method 0)

Paste into the Vetro tab's console. Uses `window.map` (Vetro exposes the Mapbox instance globally). Approach: enlarge the map container ×scale, bump zoom by log2(scale) to hold the same framing, wait for `idle`, capture inside a `render` event handler via `canvas.toDataURL` (the WebGL draw buffer is NOT preserved, so capture must happen in-frame), trigger download, then restore container size + zoom.

### Why the obvious shortcuts fail on this build

- `map.setPixelRatio()` doesn't exist (older Mapbox GL version).
- Overriding `window.devicePixelRatio` + `map.resize()` does nothing — DPR is cached at map creation.
- Plain `canvas.toDataURL()` after the fact returns a near-blank buffer (`preserveDrawingBuffer` is false).

### Tips

- Light/gray basemap reads cleaner than satellite for conduit exhibits (less noise behind line work).
- For adding legends or colored reference markers on top of an exported PNG: build a self-contained HTML tool with the PNG embedded as a base64 data URI plus a canvas overlay (click to drop categorized dots, editable legend, full-res composite export). The data-URI embed avoids canvas tainting so `toDataURL` export works. Note: external schematics (e.g. an electrician's plan) are generally NOT spatially aligned with the Vetro aerial, so markers can't be auto-transferred by pixel matching — place them by eye.

## Validate & Build (UI-only)

Documented in SKILL.md Production Gotchas #12 and #15 — no API endpoint exists; Build splits cables and changes feature counts/IDs. Kept there, not duplicated here.
