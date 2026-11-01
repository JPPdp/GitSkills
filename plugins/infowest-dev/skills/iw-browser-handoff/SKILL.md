---
name: iw-browser-handoff
description: >-
  InfoWest's loop for testing web UIs in a browser someone is watching — driving playwright-cli
  headed (or Chrome DevTools MCP / Claude in Chrome) while flagging the human in the page itself
  with a checkpoint banner and numbered highlight boxes, so they can redirect from what they see.
  Use whenever Claude checks its own front-end work in a browser: "check it in the browser",
  "click through the new page", "reproduce this UI bug", "verify the fix on the Sites list", IMS or
  any internal web app. NOT the playwright-cli command reference (its own skill), Playwright test
  suites, or scraping (firecrawl).
---

# Browser testing with a human in the loop

When Claude drives a browser, the person usually has one screen: the browser is in front and the
terminal saying "done, take a look" is behind it. Left alone, Claude grades its own homework and
keeps going. This skill puts the handoff **in the window they are looking at**, at every
checkpoint, so they can alt-tab back and redirect from what they actually see.

The driver is `playwright-cli`. Its command reference is Microsoft's `playwright-cli` skill, which
ships inside the CLI so it always matches the installed version; this skill does not repeat it.
Checked against playwright-cli 0.1.22.

## Setup (once per machine)

- Node.js (nvm on Linux/macOS, the official installer on Windows), then
  `npm install -g @playwright/cli@latest`. Package installs may need the user's approval; ask.
- `playwright-cli install --skills` (add `-g` for every project) installs the matching command
  reference. If it isn't installed, `playwright-cli --help` prints the bundled SKILL.md path; read
  that before guessing at flags.
- The CLI writes snapshots, console logs and screenshots to `.playwright-cli/` in the current
  directory. In a project repo, make sure it is gitignored before committing anything.

## Step 1: open a browser the person can see

A visible browser takes over the person's screen, and every action can pull it back to the front
while they are working in another window. So get a go first: if they asked for this browser check
just now, that request is the go, including any verification pass it names ("reproduce, fix and
verify in the browser"); otherwise (the check is your idea, or a later pass to verify a fix they
didn't ask to see), ask in chat what you want to check and roughly how long, end the turn, and open
nothing until they say go. Each pass needs its own go. Headless runs (CI, an e2e suite in a
container) need none.

playwright-cli is **headless by default**, and a headless run defeats the whole point. Use one of:

- `playwright-cli open <url> --headed --config=<config>`: a fresh Chromium window.
- `playwright-cli attach --extension=chrome`: the person's own Chrome with their logins (needs the
  Playwright MCP Bridge extension). Prefer this when the app sits behind SSO.

## Step 2: load the handoff helper

`scripts/handoff.js` (in this skill's base directory) adds `window.iwHandoff` to the page. Two ways
to load it, both tested on a page with a strict `script-src` CSP:

- **Config `initScript`, preferred.** Write a small config outside the repo you are testing (the
  session scratch directory is fine) and pass it to `open`:

  ```json
  {"browser": {"initScript": ["<absolute path to skill>/scripts/handoff.js"]}}
  ```

  Use forward slashes in the path, Windows included (`C:/Users/...`): a backslash is an escape
  in JSON and the config fails to parse. The helper is then defined on every page, including after reloads and navigation. What was on
  screen is not: a full reload wipes the banner and boxes, so flag again afterwards.
- **One-off injection** into an already-open page (also the route for `attach`):

  ```bash
  playwright-cli eval "() => { $(cat '<skill>/scripts/handoff.js'); return typeof iwHandoff; }"
  ```

  Gone after the next full reload; re-run it. Re-running on a page that already has the helper
  keeps the old copy, so reload to pick up an edited `handoff.js`. Don't use `run-code` with `page.addScriptTag`: CSP
  blocks it.

Other drivers (Claude in Chrome `javascript_tool`, Chrome DevTools MCP `evaluate_script`) can take
the same `() => { <file contents>; return 'ok' }` wrapper. The DevTools MCP path is tested: write the
wrapped file to a scratch path and pass it as `evaluate_script`'s `sourcePath` rather than pasting
8 KB inline; boxes and `missing` behave as above. Simpler still (untested): pass `handoff.js` itself as
`sourcePath` with `format: "script"`, no wrapper needed. Both parameters are in chrome-devtools-mcp
1.13.0; older releases lack them, so paste the wrapper inline as `function` there. Claude in Chrome
is untested. With the DevTools
MCP, page ids change after a browser restart or reconnect, so call `list_pages` first.

## Step 3: the helper API

```js
iwHandoff.flag({ title, done, look, need, ready })  // one banner, replaces the previous one
iwHandoff.highlight([{ label, selector }, ...])      // numbered boxes; returns {placed, missing}
iwHandoff.clear()                                    // remove everything injected
iwHandoff.brand = 'ffh'                              // FFH palette for FFH work; default InfoWest
```

- `done`, `look`, `need`: what was done, what to look at, what you need from them. Short plain
  text, readable in a glance after an alt-tab, no internal jargon.
- `highlight` targets take `selector` (all matches become **one** union box, e.g. three meters as
  one target) or `el` / `els`. To box an element by its snapshot ref, let playwright-cli pass it:
  `playwright-cli eval "el => JSON.stringify(iwHandoff.highlight([{label:'Save', el}]))" e8`.
- **Check `missing`** before flagging. It lists the numbered labels (`'2 Save'`) that matched
  nothing visible, including invalid CSS such as Playwright's `:has-text()`. A box that didn't land
  leaves the person hunting for box 2. Pick selectors from the snapshot (roles, labels, ids), not
  styling classes.
- `missing` can't see clipping by an `overflow:hidden` parent, and only the first box is scrolled
  into view, so box things that fit on one screen. Content in a native `<dialog>` or popover sits
  above any overlay; don't box inside one.
- playwright-cli's own `highlight` command boxes one element with no number. Use
  `iwHandoff.highlight` so the numbering matches the chat reply.
- Boxes and the banner ignore the pointer (only the × takes clicks), so the page stays clickable
  under them. Boxes follow scroll, resize and re-renders, re-querying `selector` each time. On
  dense layouts the labels can overlap; box fewer things.
- If the app has its own toast region, using it for the message is fine; keep the boxes.
- The × (or Esc while it has focus) clears the banner and boxes. Esc elsewhere goes to the app
  as usual. Nothing touches the app's code.

## The loop

1. **Have a go, then announce.** Without a go from Step 1, ask and stop; announcing is not asking.
   With one, say in chat before driving ("switching to the browser to check the office filter"),
   so the last thing in the terminal says where to look.
2. **Flag at every checkpoint, not only the end.** A checkpoint is anything the person might want
   to redirect: a reproduced bug, a first render, a before/after.
3. **`ready: true` means stopped.** Show the green "your turn" banner only in the last call before
   ending the turn. Never show it and keep driving.
4. **Number things the same in both places.** Box 2 in the browser is item 2 in the chat reply,
   so they can cross-reference without reading the whole message.
5. **Restore what you borrowed** before the final flag: window size, the URL they were on, code
   borrowed from another branch to test with, and stale highlights from earlier steps.

For feedback in the other direction, `playwright-cli show --annotate` lets the person mark up the
page and hands Claude the annotated screenshot and notes.

On long runs, an OS notification (where the harness has one) can be a second signal, never a
replacement for the in-page flag.

## Verifying, not grading your own homework

- Reproduce the bug first, then verify the fix the same way: same clicks, same element.
- Click through snapshot refs (`playwright-cli click e8`), not `eval` with `.click()`. Some
  component libraries (Ark UI, for one) ignore synthetic clicks, so a broken flow looks fine or a
  working one looks broken. Same for forms: click the visible submit button.
- Screenshots are for Claude; the banner is for the person. Don't call something working from a
  screenshot when a measurement exists. At phone width, check `scrollWidth` against
  `clientWidth` before claiming overflow; screenshots there can look clipped when nothing is.
- Say what wasn't checked ("no map token locally, so no live thumbnail").

## Safety and data

- Local or seeded environments by default. On anything with real customer data, keep screenshots
  out of shared places and keep customer details out of banners and box labels.
- Never type real credentials. Local dev logins are fine; for SSO or production, flag "please log
  in, then tell me to continue" and stop.
- Save screenshots to a gitignored folder (`.playwright-cli/`, or the project's own convention).
