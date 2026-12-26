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
import base64
import html
import json
import re
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "log-template.html"

SHORTLINK_HOST = {
    "linksflys": "https://blog.linksflys.com/",
    "rinku": "https://rinku.me/",
}

EPISODE_RE = re.compile(r"(?:episode|ep)[\s._-]*(\d+)", re.I)
SEASON_EP_RE = re.compile(r"(\d+)\s*[x×]\s*(\d+)", re.I)
# series names that differ only because of an uploader typo (AoT S2 2×6/2×7 use "ng-aot")
# AoT S4 uses the long form "nt-attack-on-titan" while S1–S3 use "nt-aot".
# Titles can also give us "NT AOT" / "NG – AOT" / "NT Attack on Titan" now that
# SEASON_EP_RE understands the Unicode multiplication sign.
SERIES_ALIAS = {
    "ng-aot": "nt-aot",
    "nt-attack-on-titan": "nt-aot",
    "nt aot": "nt-aot",
    "ng - aot": "nt-aot",
    "nt attack on titan": "nt-aot",
}
# AoT S3 3×13/3×14 are posted as "NT AOT Ep 50/51" (overall episode numbering) with
# slugs nt-aot-ep-50/51, so the usual "NxM" season probe finds nothing. Map them here.
ABSOLUTE_EPISODE = {
    "nt-aot-ep-50": (3, 13),
    "nt-aot-ep-51": (3, 14),
}

# Raw series names come from titles/slugs. These are the names a person actually
# recognises in the library. The original title is kept alongside for search.
DISPLAY_SERIES = {
    "nt-aot": "Attack on Titan · Natalie Gold",
    "CA Fate Zero": "Fate Zero · CARLIE_AND_ANGE",
    "CARLIE_AND_ANGE - Fate Zero": "Fate Zero · CARLIE_AND_ANGE",
    "HAYLOANDKISS - Edited The Apothecary Diaries": "The Apothecary Diaries · Edited",
    "HAYLOANDKISS - Full Length The Apothecary Diaries": "The Apothecary Diaries · Full Length",
    "DRUMROLLTONYREACTS - Dorohedoro": "Dorohedoro · DrumrollTonyReacts",
    "Hk Code Geass": "Code Geass",
    "Hk One Piece": "One Piece",
    "Nis Dark": "Dark",
}

TITLE_PREFIX_RE = re.compile(
    r"^(?:NT AOT|NG\s*[–—-]\s*AOT|NT Attack on Titan|CA Fate Zero|"
    r"Hk Code Geass|Hk One Piece|Nis Dark|"
    r"DRUMROLLTONYREACTS\s*-\s*Dorohedoro|"
    r"CARLIE_AND_ANGE\s*-\s*Fate Zero|"
    r"HAYLOANDKISS\s*-\s*(?:Edited|Full Length)\s+The Apothecary Diaries)\s+",
    re.I,
)

# Legacy rinku links keep their HTML in a URL fragment. Base64 "+" was once
# round-tripped through a form/query string and became "%20"; restore it before
# decoding, otherwise everything after the first title looks like noise.
B64_GARBAGE_RE = re.compile(r"%20")


# --------------------------------------------------------------------- helpers
def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def read_json(path: Path, default):
    try:
        return json.loads(read_text(path))
    except (OSError, json.JSONDecodeError):
        return default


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
    # drop only a trailing site suffix ("… – gojo2.xyz"); a dash inside the title is kept
    # ("NG – AOT 2×6 – gojo2.xyz" → "NG – AOT 2×6")
    t = re.sub(r"\s+[–|]\s+[A-Za-z0-9.-]+\.[A-Za-z]{2,}\s*$", "", t).strip()
    return re.sub(r"\s+", " ", t)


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


def decode_legacy_value(value: str) -> str:
    """Decode one base64 value from a legacy patreaction fragment."""
    value = unquote(B64_GARBAGE_RE.sub("+", value))
    # urllib's base64 tolerates missing padding and non-alphabet characters.
    try:
        raw = base64.b64decode(value + "==")
        return raw.decode("utf-8", "replace")
    except Exception:
        return ""


def parse_legacy_fragment(dest: str) -> dict:
    """Recover the title, embedded player and description from old rinku runs."""
    frag = urlparse(dest).fragment
    if not frag:
        return {}
    fields = {}
    for part in frag.split("&"):
        if "=" in part:
            k, v = part.split("=", 1)
            fields[k] = v
    content = decode_legacy_value(fields.get("content", "")) if "content" in fields else ""
    title = decode_legacy_value(fields.get("title", "")) if "title" in fields else ""
    if not title and content:
        m = re.search(r"<h4[^>]*>.*?<p[^>]*>(.*?)</p>", content, re.S | re.I)
        if m:
            title = html.unescape(re.sub(r"<[^>]+>", " ", m.group(1))).strip()
    out = {"title": clean_title(title), "content": content}
    if content:
        # Old reaction posts embed YouTube directly. Pick the first id from any
        # of the usual YouTube URL shapes and normalise it to an embed URL.
        m = re.search(
            r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)|youtu\.be/)([\w-]{6,})",
            content,
            re.I,
        )
        if m:
            out["youtube"] = f"https://www.youtube.com/embed/{m.group(1)}"
            out["youtube_id"] = m.group(1)
        out["description"] = legacy_description(content, title)
    return out


def legacy_description(content: str, title: str) -> str:
    """Turn the small HTML body into readable text, dropping embed boilerplate."""
    if not content:
        return ""
    text = re.sub(r"<(?:script|style)[^>]*>.*?</(?:script|style)>", " ", content, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</p>|</div>|</h\d>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    lines = []
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if not line:
            continue
        if title and line.lower() == title.lower():
            continue
        if line.lower().startswith("embed reaction link"):
            continue
        if line.startswith("http://") or line.startswith("https://"):
            continue
        lines.append(line)
    return "\n".join(lines).strip()[:2000]


def display_title(raw_title: str, season: int | None, episode: int | None) -> str:
    """Short, scannable card title; the full title stays in ``title``."""
    t = raw_title.strip()
    m = TITLE_PREFIX_RE.match(t)
    if not m:
        return t
    rest = t[m.end():].strip(" -–—:|")
    if not rest:
        return t
    if SEASON_EP_RE.search(rest) and season and episode:
        return f"S{season} E{episode}"
    if re.match(r"(?:episode|ep)\b", rest, re.I) and episode:
        return f"Episode {episode}"
    return rest


def parse_players(folder: Path, manifest: dict, media: dict) -> dict:
    players = {"abyss": "", "rumble": "", "youtube": "", "other": [], "mp4": ""}

    def eat(iframes):
        for u in iframes or []:
            if not u or not isinstance(u, str):
                continue
            if "abyssplayer.com" in u and not players["abyss"]:
                players["abyss"] = u
            elif "rumble.com" in u and not players["rumble"]:
                players["rumble"] = u
            elif "youtube.com/embed/" in u or "youtube-nocookie.com/embed/" in u:
                if not players["youtube"]:
                    players["youtube"] = u
                elif u not in players["other"]:
                    players["other"].append(u)
            elif u not in players["other"]:
                players["other"].append(u)

    pj = folder / "players.json"
    info = read_json(pj, {}) if pj.exists() else {}
    if isinstance(info, dict):
        eat(info.get("iframes"))
        players["mp4"] = next(iter(info.get("videos") or []), "") or players["mp4"]
    entry = manifest.get(folder.name)
    if isinstance(entry, dict):
        eat(entry.get("iframes"))
        players["mp4"] = media.get(folder.name, "") or players["mp4"]
    # Some older unlocked runs predate players.json; the post itself still has
    # the iframe. Only use it as a fallback so explicit player data wins.
    if not any([players["abyss"], players["rumble"], players["youtube"], players["other"]]):
        unlocked = read_text(folder / "unlocked.html")
        eat(re.findall(r"<iframe[^>]+src=[\"']([^\"']+)[\"']", unlocked, re.I))
    return players


def has_player(players: dict) -> bool:
    return bool(players.get("abyss") or players.get("youtube") or players.get("rumble") or players.get("other"))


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
def _has_destination(folder: Path) -> bool:
    dest_file = folder / "destination-url.txt"
    return dest_file.is_file() and bool(read_text(dest_file).strip())


def discover_runs(runs: Path) -> list[tuple[str, Path, Path]]:
    """Return ``(code, artifact_folder, destination_file)`` for real runs.

    A top-level run with its own destination wins; experiment subfolders under
    it (final/, verify/, py1/, …) are not separate links. A container such as
    ``carlie-fate/`` or ``batch1/`` has no destination of its own, so its child
    folders become the entries. A single nested folder (``GS6LB/first-pass``)
    keeps the shortlink code from the top-level folder.
    """
    out: list[tuple[str, Path, Path]] = []
    if not runs.exists():
        return out
    for top in sorted((p for p in runs.iterdir() if p.is_dir()), key=lambda p: p.name.lower()):
        if top.name.startswith("_") or top.name.lower() == "speed":
            continue
        direct = top / "destination-url.txt"
        if _has_destination(top):
            out.append((top.name, top, direct))
            continue
        children = sorted(
            (c for c in top.iterdir() if c.is_dir() and _has_destination(c) and not c.name.startswith("_")),
            key=lambda c: c.name.lower(),
        )
        if not children:
            continue
        if len(children) == 1:
            out.append((top.name, children[0], children[0] / "destination-url.txt"))
        else:
            for child in children:
                out.append((child.name, child, child / "destination-url.txt"))
    return out


def scan(runs: Path) -> list[dict]:
    manifest: dict = {}
    media: dict = {}
    for mf in runs.rglob("manifest.json"):
        rel = mf.relative_to(runs)
        if any(part.startswith("_") for part in rel.parts) or rel.parts[0].lower() == "speed":
            continue
        data = read_json(mf, None)
        if isinstance(data, list):
            for e in data:
                if isinstance(e, dict) and e.get("folder"):
                    manifest[e["folder"]] = e
    for mf in runs.rglob("media.json"):
        rel = mf.relative_to(runs)
        if any(part.startswith("_") for part in rel.parts) or rel.parts[0].lower() == "speed":
            continue
        data = read_json(mf, {})
        if isinstance(data, dict):
            media.update({str(k): v for k, v in data.items()})

    entries: dict[str, dict] = {}
    for code, folder, dest_file in discover_runs(runs):
        dest = read_text(dest_file).strip().splitlines()
        if not dest:
            continue
        dest = dest[0]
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

        legacy = parse_legacy_fragment(dest)
        players = parse_players(folder, manifest, media)
        if legacy.get("youtube") and not players.get("youtube"):
            players["youtube"] = legacy["youtube"]
        description = legacy.get("description", "")

        title = ""
        unlocked_html = folder / "unlocked.html"
        if unlocked_html.exists():
            m = re.search(r"<title>(.*?)</title>", read_text(unlocked_html), re.S)
            if m:
                title = clean_title(m.group(1))
        if not title:
            pj = folder / "players.json"
            if pj.exists():
                info = read_json(pj, {})
                if isinstance(info, dict):
                    title = clean_title(info.get("title", ""))
        if not title:
            title = legacy.get("title", "")
        if not title:
            entry = manifest.get(folder.name)
            if isinstance(entry, dict):
                title = clean_title(entry.get("title", ""))
        if not title:
            title_file = folder / "title.txt"
            if title_file.exists():
                candidate = clean_title(read_text(title_file))
                if candidate and candidate.lower() not in {"reaction | patreaction", "stream link | patreaction"}:
                    title = candidate

        title_is_fallback = not bool(title)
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
        # season-aware grouping: "Nis Dark 2x1" and "Nis Dark 3x1" must not share one group.
        sm = SEASON_EP_RE.search(title) or SEASON_EP_RE.search(slug)
        season = int(sm.group(1)) if sm else None
        fixed = ABSOLUTE_EPISODE.get(slug)
        if fixed:
            season, ep = fixed
            series = slug.rsplit("-ep-", 1)[0]
        series = SERIES_ALIAS.get(series.strip().lower().replace("–", "-").replace("—", "-"), series)
        series_name = DISPLAY_SERIES.get(series, series or "Unsorted")
        group = f"{series_name} · Season {season}" if season else series_name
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
            "display_title": display_title(title, season, ep),
            "series": group,
            "series_name": series_name,
            "season": season,
            "episode": ep,
            "kind": "stream" if ("#video=" in dest or "stream-link.html" in dest) else "episode",
            "gate": gate,
            "seconds": secs,
            "resolved_at": datetime.fromtimestamp(dest_file.stat().st_mtime, tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M"),
            "mtime": dest_file.stat().st_mtime,
            "players": players,
            "description": description,
            "chain": "\n".join("\t".join([d, "FALSE", "/", "FALSE", "0", n, v]) for d, n, v in chain_rows),
            "chain_header": cookie_header(chain_rows),
            "unlocked": "\n".join("\t".join([d, "FALSE", "/", "FALSE", "0", n, v]) for d, n, v in unlocked_rows),
            "unlocked_header": cookie_header(unlocked_rows),
            "_title_is_fallback": title_is_fallback,
        }
        old = entries.get(dest)
        if old:
            # same destination resolved twice: keep the newest, fill blanks from the other
            keep, drop = (entry, old) if entry["mtime"] >= old["mtime"] else (old, entry)
            for k, v in drop.items():
                if not keep.get(k) and v:
                    keep[k] = v
            # Never let a humanized slug beat a real title during a merge.
            if keep.get("_title_is_fallback") and not drop.get("_title_is_fallback"):
                for k in ("title", "display_title", "series", "series_name", "season", "episode"):
                    if drop.get(k):
                        keep[k] = drop[k]
            for k in ("abyss", "rumble", "youtube", "mp4"):
                if not keep["players"].get(k) and drop["players"].get(k):
                    keep["players"][k] = drop["players"][k]
            keep["players"]["other"] = list(dict.fromkeys(keep["players"]["other"] + drop["players"]["other"]))
            entries[dest] = keep
        else:
            entries[dest] = entry

    out = list(entries.values())
    for e in out:
        e.pop("mtime", None)
        e.pop("_title_is_fallback", None)
    out.sort(key=lambda e: (e["series_name"].lower(), e["season"] or 0, e["episode"] or 0, e["title"].lower()))
    return out


def build_data(entries: list[dict]) -> dict:
    return {
        "version": 2,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "stats": {
            "links": len(entries),
            "series": len({e["series_name"] for e in entries}),
            "playable": sum(1 for e in entries if has_player(e["players"])),
        },
        "entries": entries,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default=str(ROOT / "runs"))
    ap.add_argument("--out", default=str(ROOT / "log.html"))
    ap.add_argument("--open", action="store_true", help="open the generated page in the default browser")
    args = ap.parse_args()

    entries = scan(Path(args.runs))
    data = build_data(entries)
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", payload), encoding="utf-8")
    # machine-readable copy next to the runs, for other tools
    (Path(args.runs) / "index.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    stats = data["stats"]
    print(f"wrote {out} ({out.stat().st_size} bytes, {stats['links']} links, {stats['series']} series, {stats['playable']} playable)")
    if args.open:
        webbrowser.open(out.resolve().as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
