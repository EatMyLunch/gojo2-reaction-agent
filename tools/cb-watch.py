import sys, time, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = b.contexts[0]
    page = ctx.pages[0]

    def on_resp(r):
        try:
            if r.request.method == "POST":
                hdrs = r.headers
                body = ""
                try:
                    body = r.text()[:300]
                except Exception as e:
                    body = f"<no body: {e}>"
                print(f"POST {r.status} {r.url[:110]} sc={hdrs.get('set-cookie','')[:160]} body={body[:200]!r}", flush=True)
        except Exception as e:
            print("resp err", e, flush=True)

    def on_req(q):
        if q.method == "POST":
            print(f"REQ {q.url[:110]} data={ (q.post_data or '')[:200] }", flush=True)

    page.on("response", on_resp)
    page.on("request", on_req)
    page.on("framenavigated", lambda f: print("NAV", f.url[:120], flush=True) if f == page.main_frame else None)
    print("WATCHING", page.url, flush=True)
    end = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 600)
    while time.time() < end:
        ctx.cookies(); time.sleep(1)
