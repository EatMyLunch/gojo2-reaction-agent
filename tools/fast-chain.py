#!/usr/bin/env python3
"""linksflys -> patreaction/gojo2 resolver, pure HTTP, no browser.

Faster re-implementation of tools/fast-chain.ps1:
  * no session primer (the stage GET works with Referer: jobs.jobsady.com)
  * one keep-alive requests.Session (no curl.exe spawn / TLS handshake per hop)
  * tight POST polling from ~3.85 s instead of 350 ms sleep + 350 ms RTT cycles
  * batch mode: N links resolved concurrently (each dwell overlaps the others)

Usage:
  python tools/fast-chain.py https://blog.linksflys.com/YCv6Phvz
  python tools/fast-chain.py -f links.txt -Jobs 4 -OutRoot runs\\batch
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36 Edg/157.0.0.0")
BASE = "https://blog.linksflys.com"
POST_URL = BASE + "/links/go"
GATE_REF = "https://jobs.jobsady.com/"
# the gate host rotates (jobs.jobsady.com, ffnicknamestyle.com, ...). The stage GET only
# unlocks when the Referer is the *current* gate host, and that host is discoverable from
# the 302 an unreferenced GET returns. "auto" = probe it every run.
AUTO_REF = "auto"
# earliest the server has ever accepted a POST, measured from the GET *start*
# (probe5: boundary brackets 4.38..4.71 or 5.04..5.83; bimodal = integer-second
#  server clock, so the wait is ~4.5 s or ~5.4 s after the stage GET begins)
POLL_START = 3.4
MAX_POSTS = 40
RE_STAGE = re.compile(r"^https://blog\.linksflys\.com/([A-Za-z0-9]+)/?$")
RE_FORM = re.compile(r'(?s)<form[^>]*id="go-link".*?</form>')
RE_INPUT = re.compile(r'name="([^"]+)"[^>]*?value="([^"]*)"')
RE_GATE_LOC = re.compile(r"^https://([^/]+)/\?sid=")


class Clock:
    def __init__(self) -> None:
        self.t0 = time.monotonic()

    def __call__(self) -> float:
        return time.monotonic() - self.t0


def parse_form(html: str):
    m = RE_FORM.search(html)
    if not m:
        return None
    pairs = RE_INPUT.findall(m.group(0))
    if not pairs:
        return None
    return pairs


def form_body(pairs) -> str:
    return "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in pairs)


def post_links_go(s, page_url: str, body: str, log):
    t = time.monotonic()
    r = s.post(
        POST_URL,
        data=body.encode(),
        headers={
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Referer": page_url,
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        },
        timeout=20,
    )
    dt = time.monotonic() - t
    log(f"  POST {r.status_code} {dt * 1000:.0f}ms  date={r.headers.get('Date', '?')}")
    try:
        j = r.json()
    except Exception:
        return None, dt
    return j.get("url"), dt


def get_page(s, url: str, referer: str, log):
    t = time.monotonic()
    r = s.get(url, headers={"Referer": referer, "Accept": "text/html,*/*"}, timeout=20)
    dt = time.monotonic() - t
    log(f"  GET {r.status_code} {dt * 1000:.0f}ms len={len(r.content)} "
        f"date={r.headers.get('Date', '?')} final={r.url if r.url != url else '-'}")
    return r, t


def first_get(s, url: str, referer: str, log):
    """Fetch the stage page, auto-detecting the current gate host when referer == 'auto'."""
    if referer and referer != AUTO_REF:
        r, t = get_page(s, url, referer, log)
        return referer, r, t

    t = time.monotonic()
    r = s.get(url, headers={"Referer": GATE_REF, "Accept": "text/html,*/*"},
              timeout=20, allow_redirects=False)
    dt = time.monotonic() - t
    if r.status_code == 200 and RE_FORM.search(r.text):
        log(f"  GET {r.status_code} {dt * 1000:.0f}ms len={len(r.content)} (no gate redirect)")
        return GATE_REF, r, t
    loc = r.headers.get("Location", "") or ""
    m = RE_GATE_LOC.match(loc)
    if m:
        host = m.group(1)
        ref = f"https://{host}/"
        log(f"  gate host detected: {host} -> Referer {ref}")
        r2, t2 = get_page(s, url, ref, log)
        return ref, r2, t2
    log(f"  probe GET {r.status_code} loc={loc[:90]}")
    r2, t2 = get_page(s, url, referer or GATE_REF, log)
    return referer or GATE_REF, r2, t2


def _merge_set_cookie(s, host: str, header: str) -> None:
    parts = [p.strip() for p in header.split(";")]
    if not parts or "=" not in parts[0]:
        return
    name, value = parts[0].split("=", 1)
    attrs = {}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            attrs[k.strip().lower()] = v.strip()
        else:
            attrs[p.strip().lower()] = ""
    domain = attrs.get("domain") or host
    path = attrs.get("path") or "/"
    try:
        s.cookies.set(name.strip(), value, domain=domain, path=path)
    except Exception:
        pass


def raw_get(s, url: str, referer: str, log):
    """GET with the path sent byte-for-byte.

    requests normalises a lone '%' to '%25', and gojo2 only unlocks on the literal
    '?v=%' (probe: '%25' -> "Not Allowed", '%' -> password form), so the destination
    hop has to bypass requests' URL preparation.
    """
    u = urlsplit(url)
    path = u.path + (("?" + u.query) if u.query else "")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    conn = http.client.HTTPSConnection(u.netloc, timeout=25, context=ctx)
    cookie = "; ".join(f"{c.name}={c.value}" for c in s.cookies)
    headers = {
        "User-Agent": s.headers.get("User-Agent", UA),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": referer,
    }
    if cookie:
        headers["Cookie"] = cookie
    t = time.monotonic()
    conn.request("GET", path, headers=headers)
    resp = conn.getresponse()
    body = resp.read()
    dt = time.monotonic() - t
    for sc in (resp.msg.get_all("Set-Cookie") or []):
        _merge_set_cookie(s, u.netloc, sc)
    conn.close()
    log(f"  GET {resp.status} {dt * 1000:.0f}ms len={len(body)} (raw literal path)")
    return resp.status, body


def resolve(url: str, out_dir: Path | None, referer: str, skip_dest: bool,
            max_hop: int, verbose: bool):
    code = url.rstrip("/").rsplit("/", 1)[-1]
    clock = Clock()
    log_lines: list[str] = []

    def log(msg: str) -> None:
        line = f"[{clock():6.2f}s] {msg}"
        log_lines.append(line)
        if verbose:
            print(line, file=sys.stderr, flush=True)

    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})

    cur = url
    dest = None
    dest_html = None
    for hop in range(1, max_hop + 1):
        if hop == 1:
            referer, r, t_start = first_get(s, cur, referer, log)
        else:
            r, t_start = get_page(s, cur, referer, log)
        if r.status_code != 200:
            log(f"unexpected status {r.status_code}, stop")
            break
        pairs = parse_form(r.text)
        if not pairs:
            log("no go-link form, stop")
            break
        body = form_body(pairs)

        # tight poll: sleep once until just before the earliest possible accept, then
        # fire back-to-back POSTs (each ~0.3 s) until the server hands over the URL.
        # Measured from the GET *start*: the timer row is created while the page renders.
        target = t_start + POLL_START
        now = time.monotonic()
        if now < target:
            time.sleep(target - now)

        nxt = None
        for attempt in range(1, MAX_POSTS + 1):
            nxt, _ = post_links_go(s, cur, body, log)
            if nxt and not nxt.startswith("/"):
                break
            nxt = None
        log(f"  hop {hop}: POST attempts done -> {nxt}")
        if not nxt:
            log("no url from /links/go, stop")
            break
        m = RE_STAGE.match(nxt)
        if m:
            cur = nxt
            continue
        dest = nxt
        break

    if dest and not skip_dest:
        status, body = raw_get(s, dest, cur, log)
        dest_html = body.decode("utf-8", "replace") if status == 200 else None
        log(f"  destination: blocked={'Not Allowed' in (dest_html or '')} "
            f"passwordForm={'post-password-form' in (dest_html or '')}")

    jar_lines = ["# Netscape HTTP Cookie File"]
    header_parts = []
    for c in s.cookies:
        domain = c.domain or ""
        inc = "TRUE" if domain.startswith(".") else "FALSE"
        secure = "TRUE" if c.secure else "FALSE"
        exp = int(c.expires) if c.expires else 0
        jar_lines.append(f"{domain}\t{inc}\t{c.path or '/'}\t{secure}\t{exp}\t{c.name}\t{c.value}")
        header_parts.append(f"{c.name}={c.value}")
    jar = "\n".join(jar_lines) + "\n"
    header = "Cookie: " + "; ".join(header_parts)

    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "destination-url.txt").write_text((dest or "") + "\n", encoding="utf-8")
        (out_dir / "cookies.txt").write_text(jar, encoding="utf-8")
        (out_dir / "cookie-header.txt").write_text(header + "\n", encoding="utf-8")
        if dest_html:
            (out_dir / "destination.html").write_text(dest_html, encoding="utf-8")
        (out_dir / "fast-chain.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    return {
        "code": code,
        "dest": dest,
        "jar": jar,
        "header": header,
        "seconds": clock(),
        "log": "\n".join(log_lines),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="*", help="linksflys shortlinks")
    ap.add_argument("-f", "--file", help="file with one shortlink per line")
    ap.add_argument("-OutDir", "--out-dir", help="single-link output dir")
    ap.add_argument("-OutRoot", "--out-root", help="batch: runs/<code> under this dir")
    ap.add_argument("-Referer", "--referer", default=AUTO_REF,
                    help="'auto' (default) detects the current gate host; or pass an exact URL")
    ap.add_argument("-MaxHop", "--max-hop", type=int, default=6)
    ap.add_argument("-Jobs", "--jobs", type=int, default=1)
    ap.add_argument("-SkipDest", "--skip-dest", action="store_true")
    ap.add_argument("-q", "--quiet", action="store_true")
    args = ap.parse_args()

    urls = list(args.urls)
    if args.file:
        urls += [ln.strip() for ln in Path(args.file).read_text(encoding="utf-8").splitlines()
                 if ln.strip() and not ln.strip().startswith("#")]
    if not urls:
        ap.error("no urls given")

    verbose = not args.quiet
    results = []
    t_all = time.monotonic()
    if len(urls) == 1 and args.jobs <= 1:
        out = Path(args.out_dir) if args.out_dir else None
        results.append(resolve(urls[0], out, args.referer, args.skip_dest,
                               args.max_hop, verbose))
    else:
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as ex:
            futs = {}
            for u in urls:
                code = u.rstrip("/").rsplit("/", 1)[-1]
                out = Path(args.out_root) / code if args.out_root else None
                futs[ex.submit(resolve, u, out, args.referer, args.skip_dest,
                               args.max_hop, False)] = u
            for f in as_completed(futs):
                res = f.result()
                results.append(res)
                print(f"[done] {res['code']:12s} {res['seconds']:6.2f}s "
                      f"{(res['dest'] or 'FAILED')[:110]}", file=sys.stderr, flush=True)
    total = time.monotonic() - t_all

    print(f"\n=== TOTAL {total:.2f}s for {len(results)} link(s) ===", file=sys.stderr)
    for res in sorted(results, key=lambda r: r["code"]):
        print(f"{res['code']:12s} {res['seconds']:6.2f}s", file=sys.stderr)

    if len(results) == 1:
        res = results[0]
        print("\n=== DESTINATION ===")
        print(res["dest"] or "")
        print("\n=== COOKIES (Netscape) ===")
        print(res["jar"])
        print("=== COOKIE HEADER ===")
        print(res["header"])
        return 0 if res["dest"] else 1

    for res in sorted(results, key=lambda r: r["code"]):
        print(json.dumps({"code": res["code"], "dest": res["dest"],
                          "seconds": round(res["seconds"], 2)}))
    return 0 if all(r["dest"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
