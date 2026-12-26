#!/usr/bin/env python3
"""Screenshot the generated log page for the README.

Writes ``docs/screenshots/*.png`` (committed).  Never expands the cookie jars:
those contain live values and must stay out of the repository.

Usage:
    python tools/shoot-log.py            # requires log.html (python tools/make-log.py)
"""
import pathlib

from cloakbrowser import launch_persistent_context

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"


def main() -> int:
    log = ROOT / "log.html"
    if not log.exists():
        raise SystemExit("log.html not found - run: python tools\\make-log.py")
    OUT.mkdir(parents=True, exist_ok=True)
    ctx = launch_persistent_context(
        str(ROOT / "runs" / "_shots_prof"), headless=True, humanize=False,
        viewport={"width": 1440, "height": 900},
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(log.as_uri(), wait_until="load", timeout=30000)
    # The persistent screenshot profile is shared between runs: start from a
    # clean viewing state so screenshots never show yesterday's progress.
    page.evaluate("() => localStorage.clear()")
    page.reload(wait_until="load", timeout=30000)
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "log-overview.png"))

    # a series filter
    page.fill("#search", "fate zero")
    page.wait_for_timeout(250)
    page.screenshot(path=str(OUT / "log-fate-zero.png"))

    # the narrow / phone layout
    page.fill("#search", "")
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(300)
    page.screenshot(path=str(OUT / "log-mobile.png"))

    ctx.close()
    print(f"wrote {len(list(OUT.glob('*.png')))} screenshots to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
