import sys, time, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = b.contexts[0]
    page = ctx.pages[0]

    def cf_box():
        try:
            cdp = ctx.new_cdp_session(page)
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
        except Exception:
            pass
        return None

    def title():
        try:
            return page.title()
        except Exception:
            return ""

    t0 = time.time()
    clicked = 0
    while time.time() - t0 < 150:
        t = title()
        if "just a moment" not in t.lower() and t:
            print("PASSED", t, page.url, flush=True); break
        bx = cf_box()
        if bx and bx[2] > 100 and clicked < 2:
            page.mouse.move(bx[0]+bx[2]/2, bx[1]+bx[3]/2, steps=14)
            time.sleep(0.5)
            page.mouse.click(bx[0]+19, bx[1]+26)
            clicked += 1
            print("click", clicked, bx, flush=True)
        for _ in range(4):
            ctx.cookies(); time.sleep(0.5)
    print("final", title(), page.url, flush=True)
