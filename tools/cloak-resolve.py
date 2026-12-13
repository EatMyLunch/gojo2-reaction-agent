"""CloakBrowser-based rinku.me / sflink resolver (vendor-recommended usage).

  python tools\\cloak-resolve.py [-Url https://rinku.me/CODE] [-OutDir runs\\CODE]
                                [-ProfileDir DIR] [-MaxMinutes 25] [-Dwell 18]

Why it is written this way (per CloakHQ/CloakBrowser README):
  * never block the sync API with a long time.sleep() while a challenge is on screen --
    that leaves the challenge stuck on "Verifying...". Instead idle in 1 s steps with a
    light Playwright call (page.context.cookies()) in between.
  * CDP input behaviour is patched inside the binary, so plain Playwright mouse/keyboard
    (humanized by humanize=True) is the correct, realistic input -- no OS-level clicks.
  * a fresh profile is challenged on first visit; a persistent profile warmed with
    --disable-http2 passes afterwards, so this tool keeps one profile per run folder.
  * page.wait_for_timeout() sends CDP commands, so waiting is done with the pump loop.

Writes into OutDir: destination-url.txt, cookies.txt (Netscape), cookie-header.txt,
cookies.json, destination.html, cloak.log
"""
import argparse
import json
import os
import re
import sys
import time
import traceback

from cloakbrowser import launch_persistent_context

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

DEST_HOSTS = ("patreaction.com", "gojo2.xyz")

STATE_JS = r"""
() => {
  const vis = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || st.opacity === '0') return false;
    return true;
  };
  const forms = [...document.querySelectorAll('form')].filter(vis).map(f => {
    let names = [];
    try { names = [...new FormData(f).keys()]; } catch (e) {}
    return {id: f.id || '', action: f.action || '', method: (f.method || 'get').toLowerCase(), names};
  });
  const btns = [...document.querySelectorAll('button, input[type=submit], a.button, a[id*="btn"], a[id*="go"]')]
    .filter(vis)
    .map(b => ({id: b.id || '', text: (b.innerText || b.value || '').trim().slice(0, 60)}))
    .slice(0, 25);
  const cnt = document.querySelector('#count');
  const bodyText = document.body ? document.body.innerText.replace(/\s+/g, ' ') : '';
  return {
    url: location.href,
    title: document.title,
    visi: document.visibilityState,
    focus: document.hasFocus(),
    head: bodyText.slice(0, 200),
    forms, btns,
    count: cnt ? cnt.innerText.trim() : null,
    prep: /preparing your content/i.test(bodyText),
    blocked: /you have been blocked/i.test(bodyText),
    dest_click: /click here to show the video player/i.test(bodyText),
  };
}
"""

SUBMIT_JS = r"""
(id) => {
  const f = document.getElementById(id);
  if (!f) return 'no-form';
  try { f.submit(); return 'submitted'; }
  catch (e) { return 'err:' + e.message; }
}
"""

CLICK_JS = r"""
(sel) => {
  const el = document.querySelector(sel);
  if (!el) return 'no-el';
  try { el.click(); return 'ok'; } catch (e) { return 'err:' + e.message; }
}
"""


class Log:
    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self.fh = open(path, "w", encoding="utf-8")

    def __call__(self, msg):
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        self.fh.write(line + "\n")
        self.fh.flush()

    def close(self):
        try:
            self.fh.close()
        except Exception:
            pass


def pump(page, seconds, log=None, why=""):
    """Idle for `seconds` without freezing Playwright (a blocking sleep stalls CF)."""
    t0 = time.time()
    while time.time() - t0 < seconds:
        try:
            page.context.cookies()
        except Exception:
            pass
        time.sleep(1)
    if why and log:
        log(f"  pumped {seconds:.0f}s ({why})")


def turnstile_box(page):
    """CSS box of the Turnstile iframe. It lives in a closed shadow root, so walk the CDP DOM."""
    cdp = page.context.new_cdp_session(page)
    try:
        cdp.send("DOM.enable")
        doc = cdp.send("DOM.getDocument", {"depth": -1, "pierce": True})

        def walk(node):
            if (node.get("nodeName") or "").upper() == "IFRAME":
                attrs = node.get("attributes") or []
                d = dict(zip(attrs[0::2], attrs[1::2]))
                if "challenges.cloudflare.com" in (d.get("src") or ""):
                    return node.get("nodeId")
            for key in ("children", "shadowRoots", "contentDocument"):
                for ch in node.get(key) or []:
                    r = walk(ch)
                    if r:
                        return r
            return None

        nid = walk(doc.get("root") or {})
        if not nid:
            return None
        model = cdp.send("DOM.getBoxModel", {"nodeId": nid})["model"]
        quad = model["content"]
        xs, ys = quad[0::2], quad[1::2]
        return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
    except Exception:
        return None
    finally:
        try:
            cdp.detach()
        except Exception:
            pass


def solve_cloudflare(page, log, max_rounds=6):
    """One humanized mouse click on the Turnstile checkbox, then let it settle while pumping."""
    for rnd in range(max_rounds):
        try:
            title = page.title() or ""
        except Exception:
            title = ""
        if "just a moment" not in title.lower() and "checking your browser" not in title.lower():
            return True
        box = turnstile_box(page)
        log(f"  cf round {rnd}: title={title!r} box={box}")
        if box:
            x, y = box[0] + 19, box[1] + 26
            try:
                page.mouse.move(x - 45, y - 28, steps=12)
                page.mouse.move(x - 7, y + 5, steps=14)
                time.sleep(0.5)
                page.mouse.click(x, y)
                log(f"  cf: clicked ({x:.0f},{y:.0f})")
            except Exception as exc:  # noqa: BLE001
                log(f"  cf click exc: {str(exc)[:120]}")
        pump(page, 25, log, "waiting out challenge")
    try:
        return "just a moment" not in (page.title() or "").lower()
    except Exception:
        return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-Url", default="https://rinku.me/oKB09F")
    ap.add_argument("-OutDir", default=r"runs\oKB09F")
    ap.add_argument("-ProfileDir", default=None)
    ap.add_argument("-MaxMinutes", type=float, default=25.0)
    ap.add_argument("-Dwell", type=float, default=18.0)
    args = ap.parse_args()

    outdir = args.OutDir
    profile = args.ProfileDir or os.path.join(outdir, "cloak-profile")
    os.makedirs(outdir, exist_ok=True)
    log = Log(os.path.join(outdir, "cloak.log"))
    deadline = time.time() + args.MaxMinutes * 60

    log(f"start url={args.Url} profile={profile}")
    ctx = launch_persistent_context(
        profile,
        headless=False,
        humanize=True,
        viewport=None,
        args=["--window-size=1280,900", "--window-position=40,40", "--disable-http2"],
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    loaded_at = time.time()
    last_key = None
    last_change = time.time()
    restarts = 0
    cf_rounds = 0

    def state():
        try:
            return page.evaluate(STATE_JS)
        except Exception:
            return {"url": getattr(page, "url", ""), "title": "", "forms": [], "btns": []}

    def goto(url):
        nonlocal loaded_at, last_key, last_change
        log(f"navigate {url}")
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception as exc:  # noqa: BLE001
            log(f"  goto exc: {str(exc)[:140]}")
        loaded_at = time.time()
        last_key = None
        last_change = time.time()

    def is_dest(u):
        m = re.match(r"https?://([^/]+)/", u or "")
        host = (m.group(1) if m else "").lower()
        return any(host == h or host.endswith("." + h) for h in DEST_HOSTS)

    def dump_and_finish():
        u = page.url
        title = page.title() or ""
        log(f"DESTINATION {u}")
        log(f"TITLE {title}")
        with open(os.path.join(outdir, "destination-url.txt"), "w", encoding="utf-8") as fh:
            fh.write(u + "\n" + title + "\n")
        cookies = ctx.cookies()
        with open(os.path.join(outdir, "cookies.json"), "w", encoding="utf-8") as fh:
            json.dump(cookies, fh, indent=1)
        lines = ["# Netscape HTTP Cookie File"]
        for c in cookies:
            dom = c.get("domain") or ""
            if c.get("httpOnly"):
                dom = "#HttpOnly_" + dom
            inc = "TRUE" if (c.get("domain") or "").startswith(".") else "FALSE"
            sec = "TRUE" if c.get("secure") else "FALSE"
            exp = int(c.get("expires") or 0)
            if exp < 0:
                exp = 0
            lines.append(
                f"{dom}\t{inc}\t{c.get('path') or '/'}\t{sec}\t{exp}\t{c.get('name') or ''}\t{c.get('value') or ''}"
            )
        with open(os.path.join(outdir, "cookies.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
        with open(os.path.join(outdir, "cookie-header.txt"), "w", encoding="utf-8") as fh:
            fh.write("Cookie: " + header + "\n")
        log(f"cookies total={len(cookies)}")
        try:
            with open(os.path.join(outdir, "destination.html"), "w", encoding="utf-8") as fh:
                fh.write(page.content())
        except Exception:
            pass
        print("\n=== DESTINATION ===\n" + u + "\n")
        print("=== COOKIES (Netscape) ===")
        print("\n".join(lines))
        print("\n=== COOKIE HEADER ===")
        print("Cookie: " + header)
        return True

    def finish():
        try:
            return dump_and_finish()
        finally:
            try:
                ctx.close()
            except Exception:
                pass

    goto(args.Url)

    last_url = None
    last_beat = 0.0

    while time.time() < deadline:
        st = state()
        u = st.get("url") or getattr(page, "url", "")
        title = st.get("title", "") or ""
        if u != last_url:
            last_url = u
            loaded_at = time.time()
        dwell = time.time() - loaded_at

        if is_dest(u):
            pump(page, 2, log, "settle on destination")
            return finish()

        key = f"{u}|{title}|{st.get('count')}|{st.get('prep')}|{st.get('blocked')}"
        if key != last_key:
            last_key = key
            last_change = time.time()
            forms = ",".join(f"{f['id']}" for f in (st.get("forms") or []))
            btns = " ".join(f"{b['id']}:{b['text']}" for b in (st.get("btns") or [])[:8])
            log(f"state {title!r} vis={st.get('visi')} dwell={dwell:.0f}s forms=[{forms}] count={st.get('count')!r} prep={st.get('prep')}")
            log(f"      url={u}")
            if btns:
                log(f"      btns {btns}")
        elif time.time() - last_beat > 15:
            last_beat = time.time()
            log(f"  beat dwell={dwell:.0f}s frozen={time.time() - last_change:.0f}s count={st.get('count')!r} title={title[:40]!r}")

        # --- Cloudflare -----------------------------------------------------------
        if "just a moment" in title.lower() or "checking your browser" in title.lower():
            cf_rounds += 1
            if cf_rounds <= 6:
                solve_cloudflare(page, log, max_rounds=1)
                continue
            log("  cf: too many rounds -> fresh navigation")
            cf_rounds = 0
            goto(args.Url)
            continue
        cf_rounds = 0

        # --- blocked / error ------------------------------------------------------
        if st.get("blocked") or "bypass.php" in u:
            restarts += 1
            wait = min(30, 8 + restarts * 4)
            log(f"  blocked page -> restart #{restarts} in {wait}s")
            pump(page, wait, log, "cooldown")
            goto(args.Url)
            continue

        if "google.com/sorry" in u:
            restarts += 1
            log(f"  google sorry -> restart #{restarts} in 25s")
            pump(page, 25, log, "cooldown")
            goto(args.Url)
            continue

        # --- sflink gates ---------------------------------------------------------
        all_forms = st.get("forms") or []
        gate_forms = [f for f in all_forms if re.match(r"^sf-frm2", f["id"] or "")]
        hash_forms = [f for f in all_forms if re.match(r"^[0-9a-f]{24,}$", f["id"] or "")]
        if gate_forms or hash_forms:
            countdown = (st.get("count") or "").strip().lower()
            still_counting = bool(re.search(r"\d+\s*(s|sec|second|min)", countdown))
            frozen = time.time() - last_change
            if (st.get("prep") or still_counting) and frozen < 20:
                pump(page, 2, log)
                continue
            if dwell < args.Dwell and frozen < 20:
                pump(page, min(3, max(1, args.Dwell - dwell)), log)
                continue
            pick = (hash_forms or gate_forms)[0]
            res = page.evaluate(SUBMIT_JS, pick["id"])
            log(f"  submit {pick['id']} hash={bool(hash_forms)} dwell={dwell:.0f}s frozen={frozen:.0f}s -> {res}")
            loaded_at = time.time()
            last_change = time.time()
            pump(page, 2, log)
            continue

        # --- countdown / next buttons --------------------------------------------
        btn_ids = {b["id"]: b["text"] for b in (st.get("btns") or [])}
        acted = False
        ordered = sorted(
            (bid for bid in btn_ids if bid.startswith("sf-go-btn") or bid == "redirect-link"),
            key=lambda b: (0 if b.startswith("sf-go-btn2") else 1 if b.startswith("sf-go-btn") else 2),
        )
        for bid in ordered:
            txt = (btn_ids[bid] or "").strip()
            if re.fullmatch(r"\d+\s*s?", txt.lower()):
                pump(page, 2, log)
                acted = True
                break
            if bid == "redirect-link" and dwell < 12:
                pump(page, 2, log)
                acted = True
                break
            res = page.evaluate(CLICK_JS, "#" + bid)
            log(f"  click #{bid} ({txt!r}) -> {res}")
            loaded_at = time.time()
            pump(page, 2, log)
            acted = True
            break
        if acted:
            continue

        if st.get("prep"):
            pump(page, 2, log)
            continue

        # --- watchdog -------------------------------------------------------------
        if time.time() - last_change > 120:
            restarts += 1
            log(f"  stuck 120s -> restart #{restarts}")
            goto(args.Url)
            continue

        pump(page, 1.2)

    log("TIMEOUT without destination")
    try:
        finish()
    except Exception:
        pass
    return False


if __name__ == "__main__":
    ok = False
    try:
        ok = main()
    except Exception:
        traceback.print_exc()
    finally:
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
    sys.exit(0 if ok else 2)

