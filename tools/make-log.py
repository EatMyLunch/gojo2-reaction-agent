#!/usr/bin/env python3
"""Collect every resolved link under ``runs/`` and render the local log page.

The log is intentionally *local*: it embeds cookies and signed player URLs, so
``log.html`` and ``runs/`` are gitignored.  Per-user state (watched, notes) is
kept by the page itself in ``localStorage`` and can be exported/imported.

Usage:
    python tools/make-log.py                # -> log.html
    python tools/make-log.py --open         # ... and open it in the browser
    python tools/make-log.py --runs runs --out log.html
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "log-template.html"

SHORTLINK_HOST = {
    "linksflys": "https://blog.linksflys.com/",
    "rinku": "https://rinku.me/",
}

EPISODE_RE = re.compile(r"(?:episode|ep)[\s._-]*(\d+)", re.I)
SEASON_EP_RE = re.compile(r"(\d+)\s*x\s*(\d+)", re.I)


# --------------------------------------------------------------------- helpers
def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def parse_netscape(path: Path) -> list[tuple[str, str, str]]:
    out = []
    for line in read_text(path).splitlines():
        if not line or line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) == 7:
            out.append((f[0], f[5], f[6]))
    return out


def cookie_header(rows: list[tuple[str, str, str]]) -> str:
    return "; ".join(f"{name}={value}" for _, name, value in rows)


def clean_title(raw: str) -> str:
    t = html.unescape(raw or "").strip()
    t = re.split(r"\s+[–|]\s+", t)[0].strip()  # drop " – gojo2.xyz"
    return t


def humanize(slug: str) -> str:
    return " ".join(w.capitalize() for w in re.split(r"[-_]+", slug) if w)


def episode_of(text: str) -> tuple[int | None, str]:
    m = EPISODE_RE.search(text)
    if m:
        return int(m.group(1)), text[:m.start()].strip(" -_.")
    m = SEASON_EP_RE.search(text)
    if m:
        return int(m.group(2)), text[:m.start()].strip(" -_.")
    return None, ""


def parse_players(folder: Path, manifest: dict, media: dict) -> dict:
    players = {"abyss": "", "rumble": "", "other": [], "mp4": ""}

    def eat(iframes):
        for u in iframes or []:
            if not u:
                continue
            if "abyssplayer.com" in u and not players["abyss"]:
                players["abyss"] = u
            elif "rumble.com" in u and not players["rumble"]:
                players["rumble"] = u
            elif u not in players["other"]:
                players["other"].append(u)

    pj = folder / "players.json"
    if pj.exists():
        try:
            info = json.loads(read_text(pj))
            eat(info.get("iframes"))
            players["mp4"] = next(iter(info.get("videos") or []), "") or players["mp4"]
        except json.JSONDecodeError:
            pass
    entry = manifest.get(folder.name)
    if entry:
        eat(entry.get("iframes"))
        players["mp4"] = media.get(folder.name, "") or players["mp4"]
    return players


def farm_of(rows: list[tuple[str, str, str]]) -> str:
    domains = {d.lstrip(".") for d, _, _ in rows}
    for farm, probe in (("linksflys", "blog.linksflys.com"), ("rinku", "rinku.me"), ("srnky", "srnky.com")):
        if any(probe == d or d.endswith("." + probe) for d in domains):
            return farm
    return "other"


def gate_and_seconds(folder: Path) -> tuple[str, float | None]:
    log = read_text(folder / "fast-chain.log")
    gate = ""
    m = re.search(r"gate host detected:\s*([^\s]+)", log)
    if m:
        gate = m.group(1)
    secs = None
    times = [float(x) for x in re.findall(r"\[\s*([\d.]+)s\]", log)]
    if times:
        secs = max(times)
    return gate, secs


# ------------------------------------------------------------------------ scan
def scan(runs: Path) -> list[dict]:
    manifest: dict = {}
    media: dict = {}
    for mf in runs.rglob("manifest.json"):
        try:
            data = json.loads(read_text(mf))
        except json.JSONDecodeError:
            continue
        if isinstance(data, list):
            for e in data:
                if isinstance(e, dict) and e.get("folder"):
                    manifest[e["folder"]] = e
    for mf in runs.rglob("media.json"):
        try:
            data = json.loads(read_text(mf))
            media.update({str(k): v for k, v in data.items()})
        except json.JSONDecodeError:
            pass

    entries: dict[str, dict] = {}
    for dest_file in runs.rglob("destination-url.txt"):
        folder = dest_file.parent
        if any(part.startswith("_") for part in folder.parts):
            continue
        dest = read_text(dest_file).strip().splitlines()
        if not dest:
            continue
        dest = dest[0]
        code = folder.name
        chain_rows = parse_netscape(folder / "cookies.txt")
        unlocked_rows = parse_netscape(folder / "cookies-unlocked.txt")
        farm = farm_of(chain_rows or unlocked_rows)
        url = urlparse(dest)
        slug = ""
        post = ""
        parts = [p for p in url.path.split("/") if p]
        if len(parts) >= 2 and parts[0].isdigit():
            post, slug = parts[0], parts[1]
        elif parts:
            slug = parts[-1]
        title = ""
        unlocked_html = folder / "unlocked.html"
        if unlocked_html.exists():
            m = re.search(r"<title>(.*?)</title>", read_text(unlocked_html), re.S)
            if m:
                title = clean_title(m.group(1))
        pj = folder / "players.json"
        if not title and pj.exists():
            try:
                title = clean_title(json.loads(read_text(pj)).get("title", ""))
            except json.JSONDecodeError:
                pass
        if not title:
            title = humanize(slug or code)
        ep, series_from_title = episode_of(title)
        if ep is None:
            ep, series_from_slug = episode_of(slug)
            series = series_from_slug
        else:
            series = series_from_title
        if not series:
            series = humanize(slug) if slug else ""
        gate, secs = gate_and_seconds(folder)
        entry = {
            "id": dest,
            "code": code,
            "farm": farm,
            "shortlink": SHORTLINK_HOST.get(farm, "") + code if farm in SHORTLINK_HOST else "",
            "dest": dest,
            "post": post,
            "slug": slug,
            "title": title,
            "series": series,
            "episode": ep,
            "kind": "stream" if ("#video=" in dest or "patreaction.com" in dest) else "episode",
            "gate": gate,
            "seconds": secs,
            "resolved_at": datetime.fromtimestamp(dest_file.stat().st_mtime, tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M"),
            "mtime": dest_file.stat().st_mtime,
            "players": parse_players(folder, manifest, media),
            "chain": "\n".join("\t".join([d, "FALSE", "/", "FALSE", "0", n, v]) for d, n, v in chain_rows),
            "chain_header": cookie_header(chain_rows),
            "unlocked": "\n".join("\t".join([d, "FALSE", "/", "FALSE", "0", n, v]) for d, n, v in unlocked_rows),
            "unlocked_header": cookie_header(unlocked_rows),
        }
        old = entries.get(dest)
        if old:
            # same destination resolved twice: keep the newest, fill blanks from the other
            keep, drop = (entry, old) if entry["mtime"] >= old["mtime"] else (old, entry)
            for k, v in drop.items():
                if not keep.get(k) and v:
                    keep[k] = v
            for k in ("abyss", "rumble", "mp4"):
                if not keep["players"].get(k) and drop["players"].get(k):
                    keep["players"][k] = drop["players"][k]
            keep["players"]["other"] = list(dict.fromkeys(keep["players"]["other"] + drop["players"]["other"]))
            entries[dest] = keep
        else:
            entries[dest] = entry
    out = list(entries.values())
    for e in out:
        e.pop("mtime", None)
    out.sort(key=lambda e: (e["series"] or "~", e["episode"] or 0, e["title"]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default=str(ROOT / "runs"))
    ap.add_argument("--out", default=str(ROOT / "log.html"))
    ap.add_argument("--open", action="store_true", help="open the generated page in the default browser")
    args = ap.parse_args()

    entries = scan(Path(args.runs))
    data = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "entries": entries,
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out = Path(args.out)
    out.write_text(TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", payload), encoding="utf-8")
    # machine-readable copy next to the runs, for other tools
    (Path(args.runs) / "index.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size} bytes, {len(entries)} links)")
    if args.open:
        webbrowser.open(out.resolve().as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
