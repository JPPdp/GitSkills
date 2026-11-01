// Browser handoff overlay: a checkpoint banner and numbered highlight boxes, injected at
// runtime so the person watching the browser knows where to look. Nothing touches the app's
// code; a full reload clears it. Plain script (not a module) so it works as a Playwright
// initScript, a page script tag, or pasted inside a `() => { ... }` for an evaluate tool.
(() => {
    // Already loaded on this page: keep the existing instance (a reload picks up file edits).
    if (window.iwHandoff) return;

    const PALETTES = {
        infowest: { checkpoint: '#005187', accent: '#FFC10E', ready: '#0b6b3a' },
        ffh: { checkpoint: '#1B262F', accent: '#0FA5D9', ready: '#0b6b3a' },
    };
    const ROOT_ID = 'iw-handoff';
    let boxes = [];
    let frame = 0;
    let observer = null;

    const palette = () => PALETTES[String(window.iwHandoff.brand).toLowerCase()] || PALETTES.infowest;

    function root() {
        let el = document.getElementById(ROOT_ID);
        if (!el) {
            el = document.createElement('div');
            el.id = ROOT_ID;
            // pointer-events:none on the layer keeps the page usable underneath.
            el.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:2147483647;font:14px/1.45 system-ui,sans-serif';
            document.documentElement.appendChild(el);
        }
        return el;
    }

    // Selectors are re-queried on every placement so a box follows an SPA re-render. An invalid
    // selector (e.g. Playwright's `:has-text()`) matches nothing instead of throwing.
    function resolve(target) {
        if (target.el) return [target.el];
        if (target.els) return [...target.els];
        if (!target.selector) return [];
        try { return [...document.querySelectorAll(target.selector)]; } catch { return []; }
    }

    const visible = (e) => {
        if (!e.isConnected) return false;
        const r = e.getBoundingClientRect();
        if (!r.width && !r.height) return false;
        return e.checkVisibility ? e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) : true;
    };

    // Positions every box and returns the labels of the ones with nothing visible to box.
    function place() {
        const missing = [];
        for (const { box, tag, target, label } of boxes) {
            const rects = resolve(target).filter(visible).map((e) => e.getBoundingClientRect());
            if (!rects.length) { box.style.display = tag.style.display = 'none'; missing.push(label); continue; }
            // One union box per group, so "the three meters" is one target, not three.
            const top = Math.min(...rects.map((r) => r.top)) - 6;
            const left = Math.min(...rects.map((r) => r.left)) - 6;
            const right = Math.max(...rects.map((r) => r.right)) + 6;
            const bottom = Math.max(...rects.map((r) => r.bottom)) + 6;
            Object.assign(box.style, { display: 'block', top: `${top}px`, left: `${left}px`, width: `${right - left}px`, height: `${bottom - top}px` });
            // Label above the box, else below it, else inside its top edge; always on screen.
            tag.style.display = 'block';
            let tagTop = top >= 30 ? top - 26 : bottom + 4;
            if (tagTop > innerHeight - 26) tagTop = Math.max(4, top + 6);
            const tagLeft = Math.max(4, Math.min(left, innerWidth - tag.offsetWidth - 4));
            Object.assign(tag.style, { top: `${tagTop}px`, left: `${tagLeft}px` });
        }
        return missing;
    }

    const onMove = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(place); };
    window.addEventListener('scroll', onMove, true);
    window.addEventListener('resize', onMove);

    window.iwHandoff = {
        brand: 'infowest',

        // Show or replace the single checkpoint banner. ready:true means Claude has stopped
        // and is waiting; only set it in the last call before ending the turn.
        flag({ title, done = '', look = '', need = '', ready = false } = {}) {
            document.getElementById(`${ROOT_ID}-banner`)?.remove();
            const p = palette();
            const banner = document.createElement('div');
            banner.id = `${ROOT_ID}-banner`;
            banner.setAttribute('role', 'status');
            // pointer-events:none so clicks (Claude's and the person's) reach the app under the
            // banner; only the × takes clicks.
            banner.style.cssText = `position:fixed;left:50%;bottom:20px;transform:translateX(-50%);width:min(560px,calc(100vw - 32px));box-sizing:border-box;pointer-events:none;background:${ready ? p.ready : p.checkpoint};color:#fff;border-radius:10px;box-shadow:0 8px 28px rgba(0,0,0,.35);padding:12px 16px;border-top:4px solid ${p.accent}`;

            const head = document.createElement('div');
            head.style.cssText = 'display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:4px';
            const strong = document.createElement('strong');
            strong.textContent = `Claude: ${title || (ready ? 'Your turn' : 'Checkpoint')}`;
            const x = document.createElement('button');
            x.textContent = '×';
            x.setAttribute('aria-label', 'Dismiss');
            x.style.cssText = 'pointer-events:auto;border:0;border-radius:6px;padding:0 9px;cursor:pointer;font:inherit;font-size:18px;background:rgba(255,255,255,.15);color:#fff';
            x.onclick = () => window.iwHandoff.clear();
            // Esc only while the × has focus, so Esc meant for the app's own dialogs and menus
            // doesn't wipe the overlay.
            x.onkeydown = (e) => { if (e.key === 'Escape') window.iwHandoff.clear(); };
            head.append(strong, x);
            banner.append(head);

            for (const [label, value] of [['Done', done], ['Look at', look], ['Need from you', need]]) {
                if (!value) continue;
                const line = document.createElement('div');
                const b = document.createElement('b');
                b.textContent = `${label}: `;
                line.append(b, value);
                banner.append(line);
            }
            root().appendChild(banner);
            return 'flagged';
        },

        // Draw numbered boxes. Each target is {label, selector} or {label, el} / {label, els}.
        // Returns the numbered labels ('3 Save') that found nothing visible, because a missed
        // selector fails silently on screen.
        highlight(targets = []) {
            for (const { box, tag } of boxes) { box.remove(); tag.remove(); }
            const p = palette();
            boxes = targets.map((t, i) => {
                const box = document.createElement('div');
                box.style.cssText = `position:fixed;display:none;border:3px solid ${p.accent};border-radius:8px;box-shadow:0 0 0 4px ${p.accent}40`;
                const tag = document.createElement('div');
                tag.textContent = `${i + 1} ${t.label || ''}`.trim();
                tag.style.cssText = `position:fixed;display:none;background:${p.accent};color:#1b1b1b;font-weight:600;font-size:12px;padding:2px 8px;border-radius:5px;white-space:nowrap`;
                root().append(box, tag);
                return { box, tag, target: t, label: tag.textContent };
            });
            // Re-place when the app re-renders without scrolling (list re-fetch, accordion).
            // childList only: place() changes styles, so it can't retrigger itself.
            if (!observer) {
                observer = new MutationObserver(onMove);
                observer.observe(document.documentElement, { childList: true, subtree: true });
            }
            for (const b of boxes) {
                const first = resolve(b.target).find(visible);
                if (first) { first.scrollIntoView({ block: 'center' }); break; }
            }
            const missing = place();
            return { placed: boxes.length - missing.length, missing };
        },

        // Remove everything this helper injected. Call before the final flag of a session
        // if earlier highlights no longer apply, and when restoring the page.
        clear() {
            boxes = [];
            observer?.disconnect();
            observer = null;
            document.getElementById(ROOT_ID)?.remove();
            return 'cleared';
        },
    };
})();
