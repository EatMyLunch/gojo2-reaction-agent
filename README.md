# gojo2-reaction-agent

**Agentic parsing of bloated reaction-video links into real, playable URLs.**

Give an AI agent a shady shortlink (`blog.linksflys.com/…`, `rinku.me/…`, …) and it walks the
safelink chain for you, records the destination + cookies, unlocks the video post, and appends
everything to a local interactive log. The agent also writes down what it learned in
[`AGENTS.md`](AGENTS.md), so the next link is easier than the last one.

> This repo contains tooling only. It does not host, store or redistribute any video. Use it for
> content you are allowed to watch, with your own accounts and your own machine.

---

## The loop

```
you ──URL──▶ agent ──▶ resolver (tools/*.py) ──▶ runs/<code>/ (destination, cookies, players)
                     │
                     ├─▶ AGENTS.md  (new quirks / fixes discovered on the way)
                     └─▶ tools/make-log.py ──▶ log.html  (local, gitignored, interactive)
```

1. **Give the agent a link.** It detects the farm and runs the right resolver.
2. **Artifacts land in `runs/<code>/`** (`destination-url.txt`, `cookies.txt`, `cookie-header.txt`,
   `unlocked.html`, `players.json`, …).
3. **The agent updates `AGENTS.md`** with anything new it had to figure out. That file is the
   project's memory, not a static README.
4. **`log.html` is rebuilt.** Every resolved link becomes a card with players, links, collapsible
   cookie jars and a note field. Your watched/notes state stays in the browser.

## Quick start

```powershell
git clone https://github.com/<you>/gojo2-reaction-agent
cd gojo2-reaction-agent

python -m pip install -r requirements.txt

# one linksflys link (pure HTTP, ~12 s)
python tools\fast-chain.py https://blog.linksflys.com/0u0wH

# one rinku/sflink link (CloakBrowser, ~2 min)
python tools\rinku.py https://rinku.me/GS6LB

# unlock gojo2 posts with the site password + pull player embeds
python tools\unlock-gojo2.py runs --password gojo2.com

# rebuild the interactive log
python tools\make-log.py --open
```

`log.html` is generated locally and **gitignored**: everybody's log is their own.

## What is in the box

| path | what |
|---|---|
| `AGENTS.md` | the agent playbook: both farms, every quirk, run logs (this is where learning is stored) |
| `tools/fast-chain.py` | linksflys resolver: shortlink → `gojo2.xyz/.../?v=%` + cookie jar (pure HTTP) |
| `tools/rinku.py` | rinku/sflink resolver: CloakBrowser, Cloudflare + gate walker |
| `tools/unlock-gojo2.py` | unlock password-protected gojo2 posts, extract player embeds |
| `tools/make-log.py` | scan `runs/` → `log.html` (+ `runs/index.json`) |
| `tools/log-template.html` | the self-contained log page template |
| `tools/legacy/` | retired probes and helpers (kept locally, not committed) |
| `docs/ARCHITECTURE.md` | how the chain, the artifacts and the log fit together |

## The log page

`log.html` is a single self-contained file (no CDN, works from `file://`):

- one card per resolved link, grouped by series, sorted by episode;
- a sticky player with prev/next (also `←`/`→`, `Esc` to close);
- per card: Abyss embed, Rumble / alt player, gojo2 post, shortlink;
- collapsible **cookie jars** (unlocked session jar + chain jar), headers and player URLs, all
  with copy buttons;
- search, farm filter, "hide watched", watched checkboxes and notes persisted in
  `localStorage`, plus **export / import state** so you can move them between machines.

## Supported farms

| farm | shape | state |
|---|---|---|
| linksflys | gate → 2 stages → `gojo2.xyz` post | fully reversed (pure HTTP) |
| rinku.me / sflink | Cloudflare + article gates → `patreaction.com` | fully reversed (CloakBrowser) |
| srnky.com | shrinkearn shortener → ad → post | probe documented, ad-hardwired |

The playbook documents all of them, including dead ends, so an agent does not have to rediscover
them.

## Requirements

- Python 3.10+
- `requests`
- `cloakbrowser` + a matching `playwright` (only for the rinku farm)
- an agent that can read `AGENTS.md` and run shell commands (DeepSeek Harness, Claude Code, …)

## Disclaimer

These are third-party websites that change often. The tooling is provided as-is, for personal
use, and may stop working at any time. Respect the sites' terms and the rights of the creators.

## License

MIT
