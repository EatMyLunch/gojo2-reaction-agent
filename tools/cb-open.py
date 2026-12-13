import sys, time, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from cloakbrowser import launch_persistent_context

prof = r"runs\oKB09F\cloak-profile2"
ctx = launch_persistent_context(prof, headless=False, humanize=True, viewport=None,
    args=["--window-size=1280,900","--window-position=40,40","--disable-http2",
          "--remote-debugging-port=9222"])
page = ctx.pages[0] if ctx.pages else ctx.new_page()
page.goto("https://rinku.me/oKB09F", wait_until="domcontentloaded", timeout=60000)
print("OPEN", json.dumps([p.url for p in ctx.pages]), flush=True)
open(r"runs\oKB09F\browser.pid","w").write(str(__import__("os").getpid()))
while True:
    ctx.cookies(); time.sleep(5)
