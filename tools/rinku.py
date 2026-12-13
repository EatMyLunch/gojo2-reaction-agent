"""One-command rinku.me -> patreaction.com resolver (CloakBrowser).

  python tools\\rinku.py https://rinku.me/CODE
  python tools\\rinku.py https://rinku.me/CODE -OutDir runs\\CODE -Isolated -Dwell 18

Verified end to end on 2026-11-17 (rinku.me/oKB09F -> DRUMROLLTONYREACTS, Dorohedoro Ep 2).

The gate, in order, is only ever:

  1. Cloudflare "Just a moment..."  -> ONE plain Playwright click on the Turnstile checkbox
     (page.mouse, humanize=True does the rest). No OS input, no repeated clicking.
  2. sflink step 1: form `sf-frm2` with a filled `cf-turnstile-response` -> form.submit()
  3. sflink step 2: form `sf-frm2-t`, its `#redirect-link` countdown must finish first
     (the countdown only ticks while the page has focus) -> form.submit()
  4. <host>/backup/w/?get=<code>&short=rinku.me   (next rotating host, back to 1)
  ... repeat until the URL host is patreaction.com / gojo2.xyz.

Do NOT submit the 64-hex-id form that appears on step-2 pages: it is a decoy that just
serves another article (that is what made the old resolver loop forever).
Do NOT click `sf-go-btn*`: the page's click guard cancels it unless the tab was left alone
for >= 15 s. Always form.submit() from JS.

Why the pump loop: the sync Playwright API freezes Cloudflare if you block in time.sleep()
while the challenge is on screen. Idle in 1 s steps with page.context.cookies() in between.
"""
import argparse
import json
import os
import re
import sys
import time
import traceback

from cloakbrowser import launch_persistent_context

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

DEST_HOSTS = ("patreaction.com", "gojo2.xyz")
CHAIN_FALLBACK = ("rinku.me", "patreaction.com")

STATE_JS = r"""
() => {
  const vis = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    const st = getComputedStyle(el);
    return !(st.display === 'none' || st.visibility === 'hidden' || st.opacity === '0');
  };
  const val = (f, name) => {
    try { const el = f.querySelector('[name="' + name + '"]'); return el ? (el.value || '') : ''; }
    catch (e) { return ''; }
  };
  const forms = [...document.querySelectorAll('form')].filter(vis).map(f => ({
    id: f.id || '',
    names: (() => { try { return [...new FormData(f).keys()]; } catch (e) { return []; } })(),
    token: val(f, 'cf-turnstile-response').length,
  }));
  const body = document.body ? document.body.innerText.replace(/\s+/g, ' ') : '';
  const rl = document.getElementById('redirect-link');
  return {
    url: location.href,
    title: document.title,
    visi: document.visibilityState,
    focus: document.hasFocus(),
    body: body.slice(0, 160),
    forms,
    count: (document.querySelector('#count') || {}).innerText || null,
    redirectShown: rl ? getComputedStyle(rl).display !== 'none' : false,
    prep: /preparing your content/i.test(body),
    blocked: /you have been blocked/i.test(body),
    player: /click here to show the video player/i.test(body),
  };
}
"""

SUBMIT_JS = r"""
(id) => { const f = document.getElementById(id); if (!f) return 'no-form';
          try { f.submit(); return 'submitted'; } catch (e) { return 'err:' + e.message; } }
"""


class Log:
    def __init__(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.fh = open(path, "a", encoding="utf-8")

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
        m = cdp.send("DOM.getBoxModel", {"nodeId": nid})["model"]["content"]
        xs, ys = m[0::2], m[1::2]
        return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
    except Exception:
        return None
    finally:
        try:
            cdp.detach()
        except Exception:
            pass


def solve_cloudflare(page, log, rounds=3):
    """Wait for the widget, click it once after it settles, then poll instead of sleeping 30 s.

    Measured 2026-12-06: the interstitial is gone 11-17 s after the click; the old fixed
    `pump(30)` after the click would look again only at 30 s, and the whole gate cost ~60 s.
    """
    for rnd in range(rounds):
        try:
            if "just a moment" not in (page.title() or "").lower():
                return True
            page.bring_to_front()
        except Exception:
            pass
        box = None
        t_wait = time.time()
        while time.time() - t_wait < 25:
            box = turnstile_box(page)
            if box and box[2] > 100:
                break
            pump(page, 1.0)
        log(f"  cf round {rnd}: box={box}")
        if box and box[2] > 100:
            # the widget is present but not loaded yet; one click too early re-challenges forever
            pump(page, 8)
            x, y = box[0] + 19, box[1] + 26
            try:
                page.mouse.move(x - 90, y - 55, steps=14)
                page.mouse.move(x - 8, y + 4, steps=16)
                time.sleep(0.4)
                page.mouse.click(x, y)
                log(f"  cf: clicked ({x:.0f},{y:.0f})")
            except Exception as e:
                log(f"  cf click exc: {str(e)[:100]}")
        t0 = time.time()
        while time.time() - t0 < 45:
            try:
                if "just a moment" not in (page.title() or "").lower():
                    log(f"  cf: passed in {time.time() - t0:.0f}s after click")
                    return True
            except Exception:
                pass
            pump(page, 1.5)
        log(f"  cf round {rnd}: still challenged")
    try:
        return "just a moment" not in (page.title() or "").lower()
    except Exception:
        return True


def netscape(cookies, http_only=True):
    out = []
    for c in cookies:
        base = c.get("domain") or ""
        dom = ("#HttpOnly_" + base) if (http_only and c.get("httpOnly")) else base
        inc = "TRUE" if (c.get("domain") or "").startswith(".") else "FALSE"
        sec = "TRUE" if c.get("secure") else "FALSE"
        exp = int(c.get("expires") or 0)
        if exp < 0:
            exp = 0
        out.append("\t".join([dom, inc, c.get("path") or "/", sec, str(exp),
                              c.get("name") or "", c.get("value") or ""]))
    return out


def main():
    ap = argparse.ArgumentParser(
        description="Resolve a rinku.me safelink to its patreaction.com stream link (CloakBrowser).")
    ap.add_argument("url", nargs="?", default=None, metavar="URL", help="https://rinku.me/CODE")
    ap.add_argument("-Url", dest="url2", default=None, metavar="URL")
    ap.add_argument("-OutDir", default=None, metavar="DIR", help="default: runs\\<code>")
    ap.add_argument("-Profile", default=None, metavar="DIR", help="default: <OutDir>\\prof")
    ap.add_argument("-Dwell", type=float, default=0.0, metavar="SEC",
                    help="extra seconds to wait on a gate before submitting (default 0: the page's own "
                         "countdown is the real minimum; raises itself to 18 automatically if a run is blocked)")
    ap.add_argument("-MaxMinutes", type=float, default=25.0, metavar="MIN")
    ap.add_argument("-Fresh", action="store_true", help="delete the profile first")
    ap.add_argument("-Isolated", action="store_true", help="use <OutDir>\\prof instead of the shared runs\\_prof")
    args = ap.parse_args()

    url = args.url or args.url2
    if not url:
        ap.error("need a rinku URL")
    code = (re.search(r"/([A-Za-z0-9_-]+)/?$", url) or [None, "run"])[1]
    outdir = args.OutDir or os.path.join("runs", code)
    # Shared profile by default: cf_clearance is remembered per rotating host, and those hosts repeat
    # across links, so the second and later runs skip most of the Cloudflare wait.
    profile = args.Profile or (os.path.join(outdir, "prof") if args.Isolated else os.path.join("runs", "_prof"))
    if args.Fresh and os.path.isdir(profile):
        import shutil
        shutil.rmtree(profile, ignore_errors=True)
    os.makedirs(outdir, exist_ok=True)

    total_t0 = time.time()
    dwell_floor = args.Dwell
    log = Log(os.path.join(outdir, "rinku.log"))
    log(f"=== start {url} out={outdir} profile={profile} dwell={dwell_floor:g}")
    deadline = time.time() + args.MaxMinutes * 60
    hosts_seen = set()

    ctx = launch_persistent_context(
        profile, headless=False, humanize=True, viewport=None,
        args=["--window-size=1280,900", "--window-position=40,40", "--disable-http2"],
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    loaded_at = time.time()
    last_key, last_change = None, time.time()
    restarts = 0

    def st():
        try:
            return page.evaluate(STATE_JS)
        except Exception:
            return {"url": getattr(page, "url", ""), "title": "", "forms": []}

    def goto(u):
        nonlocal loaded_at, last_key, last_change
        log(f"navigate {u}")
        try:
            page.goto(u, wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            log(f"  goto exc: {str(e)[:120]}")
        loaded_at = time.time()
        last_key, last_change = None, time.time()

    def host_of(u):
        m = re.match(r"https?://([^/]+)/", u or "")
        return (m.group(1) if m else "").lower()

    def is_dest(u):
        h = host_of(u)
        return any(h == d or h.endswith("." + d) for d in DEST_HOSTS)

    def dump():
        u = page.url
        log(f"DESTINATION {u}")
        cookies = ctx.cookies()
        chain = [c for c in cookies if any(
            (c.get("domain") or "").lstrip(".").endswith(h) or (c.get("domain") or "").lstrip(".") == h
            for h in (set(CHAIN_FALLBACK) | hosts_seen))]
        chain.sort(key=lambda c: ((c.get("domain") or "").lstrip(".").endswith("rinku.me") is False, c.get("domain") or "", c.get("name") or ""))
        with open(os.path.join(outdir, "destination-url.txt"), "w", encoding="utf-8") as f:
            f.write(u + "\n")
        with open(os.path.join(outdir, "title.txt"), "w", encoding="utf-8") as f:
            f.write((page.title() or "") + "\n")
        with open(os.path.join(outdir, "cookies.json"), "w", encoding="utf-8") as f:
            json.dump(cookies, f, indent=1)
        with open(os.path.join(outdir, "cookies-all.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(["# Netscape HTTP Cookie File"] + netscape(cookies)) + "\n")
        with open(os.path.join(outdir, "cookies.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(["# Netscape HTTP Cookie File"] + netscape(chain)) + "\n")
        hdr_cookies = [c for c in cookies if (c.get("domain") or "").lstrip(".").split(":")[0] in ("rinku.me", "patreaction.com")
                       or (c.get("domain") or "").lstrip(".").endswith(".patreaction.com")]
        hdr = "; ".join(f"{c['name']}={c['value']}" for c in hdr_cookies)
        with open(os.path.join(outdir, "cookie-header.txt"), "w", encoding="utf-8") as f:
            f.write("Cookie: " + hdr + "\n")
        try:
            with open(os.path.join(outdir, "destination.html"), "w", encoding="utf-8") as f:
                f.write(page.content())
        except Exception:
            pass
        log(f"cookies total={len(cookies)} chain={len(chain)} header={len(hdr)}")
        print("\n=== DESTINATION ===\n" + u)
        print("\n=== COOKIES (Netscape) ===")
        print("\n".join(["# Netscape HTTP Cookie File"] + netscape(chain)))
        print("\n=== COOKIE HEADER ===\nCookie: " + hdr)
        return True

    goto(url)
    last_url = None
    while time.time() < deadline:
        s = st()
        u = s.get("url") or getattr(page, "url", "")
        title = s.get("title") or ""
        h = host_of(u)
        if h:
            hosts_seen.add(h)
        if u != last_url:
            last_url = u
            loaded_at = time.time()
        dwell = time.time() - loaded_at

        if is_dest(u):
            pump(page, 1.5, log, "settle")
            ok = dump()
            log(f"=== done in {time.time() - total_t0:.0f}s")
            return ok

        key = f"{u}|{title}|{s.get('count')}|{s.get('redirectShown')}|{s.get('focus')}"
        if key != last_key:
            last_key = key
            last_change = time.time()
            forms = ",".join(f"{f['id']}(tok{f['token']})" for f in s.get("forms") or [])
            log(f"state {title[:40]!r} vis={s.get('visi')} focus={s.get('focus')} dwell={dwell:.0f}s "
                f"count={s.get('count')!r} rl={s.get('redirectShown')} forms=[{forms}]")
            log(f"      url={u}")

        if "just a moment" in title.lower() or "checking your browser" in title.lower():
            solve_cloudflare(page, log)
            loaded_at = time.time()
            continue

        if s.get("blocked") or "bypass.php" in u:
            restarts += 1
            if dwell_floor < 15:
                dwell_floor = 18.0
                log(f"  blocked -> restart #{restarts} with dwell={dwell_floor:.0f}s (self-heal)")
            else:
                log(f"  blocked -> restart #{restarts}")
            pump(page, min(30, 8 + 4 * restarts), log, "cooldown")
            goto(url)
            continue

        probe_txt = f"{title} {s.get('body') or ''}".lower()
        if any(k in probe_txt for k in ("web server is returning", "520:", "521:", "522:", "523:",
                                        "524:", "this site can't be reached", "err_connection",
                                        "err_tunnel", "bad gateway")):
            restarts += 1
            log(f"  broken host page -> restart #{restarts}")
            pump(page, 6, log, "host cooldown")
            goto(url)
            continue

        forms = {f["id"]: f for f in s.get("forms") or [] if f.get("id")}
        step2 = forms.get("sf-frm2-t")
        step1 = forms.get("sf-frm2")
        others = [fid for fid in forms if fid.startswith("sf-frm2") and fid not in ("sf-frm2", "sf-frm2-t")]

        if step2:
            prep_now = bool(s.get("prep")) or "preparing" in (s.get("count") or "").lower()
            # "Preparing your content..." = the countdown has not started yet. One such early submit is
            # tolerated, two back-to-back are what trips bypass.php, so wait for the real countdown.
            waiting = dwell < dwell_floor or s.get("redirectShown") or (prep_now and dwell < 20)
            if waiting:
                if not s.get("focus") and time.time() - last_change > 8:
                    try:
                        page.bring_to_front()
                        page.mouse.click(4, 4)
                    except Exception:
                        pass
                pump(page, 1, log)
                continue
            log(f"  submit sf-frm2-t dwell={dwell:.1f}s count={s.get('count')!r}")
            log("  -> " + str(page.evaluate(SUBMIT_JS, "sf-frm2-t")))
            loaded_at, last_change = time.time(), time.time()
            pump(page, 1, log)
            continue

        if step1 or others:
            fid = "sf-frm2" if step1 else others[0]
            f = forms[fid]
            # The invisible Turnstile usually fills cf-turnstile-response within ~5-13 s, but a fresh
            # host without cf_clearance can stall for minutes. The old 18 s runner never waited for
            # the token, so after 45 s fall back to submitting without it instead of stalling.
            if dwell < dwell_floor or (f["token"] < 100 and fid == "sf-frm2" and dwell < 45):
                pump(page, 1, log)
                continue
            log(f"  submit {fid} dwell={dwell:.1f}s token={f['token']}")
            log("  -> " + str(page.evaluate(SUBMIT_JS, fid)))
            loaded_at, last_change = time.time(), time.time()
            pump(page, 1, log)
            continue

        if s.get("prep"):
            pump(page, 1, log)
            continue

        if time.time() - last_change > 60:
            restarts += 1
            log(f"  stuck 60s -> restart #{restarts}")
            goto(url)
            continue

        pump(page, 1.5)

    log("TIMEOUT")
    log(f"=== gave up after {time.time() - total_t0:.0f}s")
    try:
        dump()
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
        for s in (sys.stdout, sys.stderr):
            try:
                s.flush()
            except Exception:
                pass
    sys.exit(0 if ok else 2)
