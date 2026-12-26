#!/usr/bin/env python3
"""Find gojo2 WordPress posts by exact slug, bypassing the shortlink gate.

gojo2.xyz's REST search is unreliable, but an exact slug query returns the
post even when its page is password-protected. Keep the field list small and
use a plain browser UA: a full Chrome UA / large _fields can hit a Hostinger
hcdn "Checking your browser" 403.

Usage:
  python tools\\wp-slug.py ca-erased-episode-5
  python tools\\wp-slug.py --pattern "ca-erased-episode-{n}" --start 1 --end 12
  python tools\\wp-slug.py --pattern "ca-erased-episode-{n}" --end 12 --out runs\\posts.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

import requests

API = "https://gojo2.xyz/wp-json/wp/v2/posts"
UA = "Mozilla/5.0"


def slug_from_arg(value: str) -> str:
    if "://" in value:
        return unquote(urlsplit(value).path.rstrip("/").rsplit("/", 1)[-1])
    return value


def lookup(session: requests.Session, slug: str, timeout: int) -> dict:
    response = session.get(
        API,
        params={"slug": slug, "_fields": "id,slug,link,title"},
        timeout=timeout,
    )
    response.raise_for_status()
    posts = response.json()
    exact = next((post for post in posts if post.get("slug") == slug), None)
    if not exact:
        raise LookupError(f"no exact post for slug {slug!r} (got {len(posts)} result(s))")
    title = exact.get("title", {}).get("rendered", "")
    return {
        "slug": exact["slug"],
        "id": exact["id"],
        "title": title,
        "link": exact["link"],
        "destination": exact["link"].rstrip("/") + "/?v=%",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slugs", nargs="*", help="post slug(s) or gojo2 post URLs")
    parser.add_argument("--pattern", help="numbered slug pattern, e.g. 'ca-erased-episode-{n}'")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int)
    parser.add_argument("--out", help="optional JSON output path")
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--sleep", type=float, default=0.4)
    args = parser.parse_args()

    slugs = [slug_from_arg(value) for value in args.slugs]
    if args.pattern:
        if args.end is None:
            parser.error("--pattern requires --end")
        if args.end < args.start:
            parser.error("--end must be >= --start")
        slugs.extend(args.pattern.format(n=n) for n in range(args.start, args.end + 1))
    if not slugs:
        parser.error("give at least one slug, a post URL, or --pattern ... --end N")

    session = requests.Session()
    session.headers["User-Agent"] = UA
    rows: list[dict] = []
    failed = False
    for index, slug in enumerate(slugs):
        try:
            row = lookup(session, slug, args.timeout)
            rows.append(row)
            print(f"{row['slug']}\t{row['id']}\t{row['title']}\t{row['destination']}")
        except Exception as exc:  # noqa: BLE001
            failed = True
            print(f"ERROR {slug}: {exc}", file=sys.stderr)
        if index + 1 < len(slugs) and args.sleep:
            time.sleep(args.sleep)

    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {len(rows)} row(s) to {path}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
