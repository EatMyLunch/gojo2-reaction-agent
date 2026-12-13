#!/usr/bin/env python3
"""Unlock password-protected gojo2 posts and extract their player embeds.

For every folder under the given roots that contains a ``destination-url.txt``
this script:

1. GETs the destination with the literal ``?v=%`` (the hotlink unlock),
2. POSTs the site password to ``wp-login.php?action=postpass``,
3. saves the unlocked page as ``unlocked.html`` and the full cookie jar as
   ``cookies-unlocked.txt`` (Netscape format),
4. writes ``players.json`` with the iframe / video / HLS URLs it found.

Usage:
    python tools/unlock-gojo2.py runs/carlie-fate --password gojo2.com
    python tools/unlock-gojo2.py runs/* --password gojo2.com --jobs 4
"""
from __future__ import annotations

import argparse
import html as htmlmod
import http.client
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlparse

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/146.0 Safari/537.36")


# --------------------------------------------------------------------------- jar
def parse_netscape(path: Path) -> dict[str, dict[str, str]]:
    jar: dict[str, dict[str, str]] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line or line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) == 7:
            jar.setdefault(f[0], {})[f[5]] = f[6]
    return jar


def cookie_header(jar: dict[str, dict[str, str]], host: str) -> str:
    out: list[str] = []
    for dom in sorted(jar):
        bare = dom.lstrip(".")
        if host == bare or host.endswith("." + bare):
            out += [f"{k}={v}" for k, v in jar[dom].items()]
    return "; ".join(out)


def merge_set_cookie(jar, host, headers) -> None:
    for raw in headers.get_all("Set-Cookie") or []:
        first = raw.split(";", 1)[0]
        if "=" not in first:
            continue
        name, val = first.split("=", 1)
        jar.setdefault(host, {})[name.strip()] = val.strip()


def dump_netscape(jar) -> str:
    lines = ["# Netscape HTTP Cookie File"]
    for dom, cookies in jar.items():
        for name, val in cookies.items():
            lines.append(f"{dom}\tFALSE\t/\tFALSE\t0\t{name}\t{val}")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------------- http
def fetch(jar, url, method="GET", body=None, ctype=None):
    u = urlparse(url)
    conn = http.client.HTTPSConnection(u.netloc, timeout=30)
    path = u.path or "/"
    if u.query:
        path += "?" + u.query
    headers = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}
    ck = cookie_header(jar, u.hostname)
    if ck:
        headers["Cookie"] = ck
    if ctype:
        headers["Content-Type"] = ctype
    conn.request(method, path, body=body, headers=headers)
    r = conn.getresponse()
    data = r.read()
    merge_set_cookie(jar, u.hostname, r.headers)
    status, loc = r.status, r.getheader("Location")
    conn.close()
    return status, loc, data


# ---------------------------------------------------------------------- extract
def extract(text: str) -> dict:
    title = re.search(r"<title>(.*?)</title>", text, re.S)
    iframes = re.findall(r"<iframe[^>]+src=[\"']([^\"']+)[\"']", text, re.I)
    iframes = [htmlmod.unescape(x) for x in iframes]
    mux = [htmlmod.unescape(m) for m in re.findall(r"<mux-player[^>]*>", text, re.I)]
    videos = [htmlmod.unescape(v) for v in
              re.findall(r"<(?:video|source)[^>]+src=[\"']([^\"']+)[\"']", text, re.I)]
    hls = sorted({htmlmod.unescape(h) for h in re.findall(r"https?://[^\s\"'<>]+\.m3u8[^\s\"'<>]*", text)})
    return {
        "title": htmlmod.unescape(title.group(1).strip()) if title else "",
        "iframes": iframes,
        "mux": mux,
        "videos": videos,
        "hls": hls,
        "password_form": "post-password-form" in text,
    }


# -------------------------------------------------------------------- one folder
def process(folder: Path, password: str, quiet: bool) -> dict:
    dest_file = folder / "destination-url.txt"
    if not dest_file.exists():
        return {"folder": str(folder), "ok": False, "error": "no destination-url.txt"}
    dest = dest_file.read_text(encoding="utf-8").strip().splitlines()[0]
    jar = parse_netscape(folder / "cookies.txt") if (folder / "cookies.txt").exists() else {}
    host = urlparse(dest).hostname
    entry: dict = {"folder": str(folder), "destination": dest, "ok": False}
    try:
        status, loc, body = fetch(jar, dest)
        post_url = urljoin(dest, loc) if loc else dest
        pw = f"post_password={password}&Submit=Enter"
        status2, loc2, _ = fetch(jar, f"https://{host}/wp-login.php?action=postpass",
                                method="POST", body=pw.encode(),
                                ctype="application/x-www-form-urlencoded")
        if loc2:
            st3, _, body3 = fetch(jar, urljoin(post_url, loc2))
            if st3 == 200 and b"post-password-form" not in body3:
                body = body3
        if b"post-password-form" in body:
            st4, _, body4 = fetch(jar, f"https://{host}{urlparse(dest).path}")
            if st4 == 200 and b"post-password-form" not in body4:
                body = body4
        text = body.decode("utf-8", "replace")
        (folder / "unlocked.html").write_text(text, encoding="utf-8")
        (folder / "cookies-unlocked.txt").write_text(dump_netscape(jar), encoding="utf-8")
        info = extract(text)
        (folder / "players.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        entry.update(info)
        entry["ok"] = not info["password_form"]
        entry["size"] = len(body)
        if not quiet:
            print(f"[{folder.name}] ok={entry['ok']} {info['title'][:60]!r} "
                  f"iframes={len(info['iframes'])}", flush=True)
    except Exception as exc:  # noqa: BLE001
        entry["error"] = repr(exc)
        if not quiet:
            print(f"[{folder.name}] ERROR {exc!r}", flush=True)
    return entry


def find_folders(roots: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    out: list[Path] = []
    for root in roots:
        if root.is_file():
            cand = [root.parent]
        else:
            cand = [p.parent for p in root.rglob("destination-url.txt")]
        for c in cand:
            if c not in seen and not any(part.startswith("_") for part in c.parts):
                seen.add(c)
                out.append(c)
    return sorted(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roots", nargs="*", default=[str(Path("runs"))], help="run folders or trees to scan (default: runs)")
    ap.add_argument("--password", default="gojo2.com", help="post password (default: gojo2.com)")
    ap.add_argument("--jobs", type=int, default=1, help="parallel folders (default 1)")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--out", default="", help="optional JSON summary path")
    args = ap.parse_args()

    folders = find_folders([Path(r) for r in args.roots])
    if not folders:
        print("no folders with destination-url.txt found")
        return 1
    if not args.quiet:
        print(f"{len(folders)} folders")
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        results = list(pool.map(lambda f: process(f, args.password, args.quiet), folders))
    ok = sum(1 for r in results if r.get("ok"))
    print(f"unlocked {ok}/{len(results)}")
    if args.out:
        Path(args.out).write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0 if ok == len(results) else 2


if __name__ == "__main__":
    raise SystemExit(main())
