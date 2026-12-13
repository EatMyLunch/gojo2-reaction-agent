import sys, time, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

CMD = sys.argv[1] if len(sys.argv) > 1 else "state"
EXTRA = sys.argv[2] if len(sys.argv) > 2 else ""

def pump(ctx, sec):
    end = time.time() + sec
    while time.time() < end:
        ctx.cookies(); time.sleep(0.7)

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = b.contexts[0]
    page = ctx.pages[0]

    def cf_box(pg):
        cdp = ctx.new_cdp_session(pg)
        cdp.send("DOM.enable")
        doc = cdp.send("DOM.getDocument", {"depth": -1, "pierce": True})
        stack = [doc["root"]]
        while stack:
            nd = stack.pop()
            if nd.get("nodeName") == "IFRAME" and "challenges.cloudflare.com" in json.dumps(nd):
                try:
                    bm = cdp.send("DOM.getBoxModel", {"nodeId": nd["nodeId"]})
                    q = bm["model"]["content"]
                    return (q[0], q[1], q[2]-q[0], q[5]-q[1])
                except Exception:
                    pass
            stack.extend(nd.get("children") or [])
            stack.extend(nd.get("shadowRoots") or [])
        return None

    STATE = """(()=>{const g=(id)=>{const e=document.getElementById(id);return e?{t:(e.textContent||'').trim().slice(0,60),d:e.style.display,dis:!!e.disabled}:null};
    const tok=(document.getElementById('cf-turnstile-response')||document.getElementById('cf-token-field')||{}).value||'';
    return {url:location.href,title:document.title,visi:document.visibilityState,focus:document.hasFocus(),tok:tok.length,
      forms:Array.from(document.querySelectorAll('form')).map(f=>f.id),
      count:g('count'),lock:g('sf-lock'),nfo:g('nfo'),btn:g('sf-go-btn'),btn2:g('sf-go-btn2'),
      cookie:document.cookie.slice(0,120)}})()"""

    if CMD == "state":
        print(json.dumps(page.evaluate(STATE), indent=1, ensure_ascii=False))
    elif CMD == "cfcheck":
        try:
            t = page.title()
        except Exception:
            t = ""
        if "just a moment" in t.lower():
            bx = cf_box(page)
            print("box", bx)
            if bx and bx[2] > 10:
                page.mouse.move(bx[0]+bx[2]/2, bx[1]+bx[3]/2, steps=12); time.sleep(0.4)
                page.mouse.click(bx[0]+19, bx[1]+26)
            for _ in range(30):
                ctx.cookies(); time.sleep(1)
                try:
                    if "just a moment" not in page.title().lower():
                        break
                except Exception:
                    pass
        print("after", page.title(), page.url)
    elif CMD == "eval":
        print(json.dumps(page.evaluate(EXTRA), ensure_ascii=False))
    elif CMD == "js":
        print(page.evaluate(EXTRA))
    elif CMD == "html":
        open(r"runs\oKB09F\live.html","w",encoding="utf-8").write(page.content())
        js = page.evaluate("Array.from(document.querySelectorAll('script:not([src])')).map(s=>s.textContent)")
        open(r"runs\oKB09F\live-inline.js","w",encoding="utf-8").write("\n\n/* ===== SCRIPT ==== */\n\n".join(js))
        print("saved", len(page.content()), "scripts", len(js))
    elif CMD == "pages":
        print(json.dumps([{"i": i, "url": p.url[:120], "title": (p.title() if not p.is_closed() else "")[:40]} for i, p in enumerate(ctx.pages)], indent=1, ensure_ascii=False))
    elif CMD == "unfocus":
        np_ = ctx.new_page()
        np_.goto("about:blank")
        np_.bring_to_front()
        print("opened blank tab, focused; gate focus now", page.evaluate("document.hasFocus()"))
        pump(ctx, float(EXTRA or 20))
        print("after pump", json.dumps(page.evaluate(STATE), ensure_ascii=False))
    elif CMD == "refocus":
        page.bring_to_front()
        time.sleep(0.5)
        print("focus", page.evaluate("document.hasFocus()"))
    elif CMD == "click":
        sel = "#" + EXTRA
        page.evaluate("document.querySelector('%s').scrollIntoView({block:'center'})" % sel)
        time.sleep(0.4)
        box = page.evaluate("(()=>{const r=document.querySelector('%s').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()" % sel)
        page.mouse.move(box["x"], box["y"], steps=8)
        time.sleep(0.3)
        page.mouse.click(box["x"], box["y"])
        print("clicked", EXTRA, box)
    elif CMD == "click2":
        for i in range(2):
            page.evaluate("document.getElementById('sf-go-btn2').scrollIntoView({block:'center'})")
            time.sleep(0.4)
            box = page.evaluate("(()=>{const r=document.getElementById('sf-go-btn2').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()")
            page.mouse.move(box["x"], box["y"], steps=6)
            time.sleep(0.3)
            page.mouse.click(box["x"], box["y"])
            print("click2", i, page.evaluate("document.getElementById('sf-go-btn2').textContent"))
            pump(ctx, 6)
    elif CMD == "submit":
        print(page.evaluate("(()=>{const e=document.getElementById('%s'); if(!e) return 'missing'; e.submit(); return 'ok';})()" % EXTRA))
    elif CMD == "tab":
        ctx.pages[int(EXTRA)].bring_to_front()
        print("focused", EXTRA)
    elif CMD == "close":
        ctx.pages[int(EXTRA)].close()
        print("closed", EXTRA)
