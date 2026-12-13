# gojo2-reaction-agent

**Run with any harness and any AI agent.** This repo is just a **skill**: a playbook
([`AGENTS.md`](AGENTS.md)) plus a handful of small tools. There is no app to install, no daemon, no
harness dependency — any agent that can read files and run shell commands can use it.

**Agentic parsing of bloated reaction-video links into real, playable URLs.**

Give the agent a shady shortlink (`blog.linksflys.com/…`, `rinku.me/…`, …) and it walks the safelink
chain for you, records the destination + cookies, unlocks the video post, and appends everything to
a local interactive log. It also writes down what it learned in `AGENTS.md`, so the next link is
easier than the last one.

![the log](docs/screenshots/log-overview.png)

> This repo contains tooling only. It does not host, store or redistribute any video. Use it for
> content you are allowed to watch, with your own accounts and your own machine.

---

## How to use

1. **Clone the repo** to a path you want:

   ```powershell
   git clone https://github.com/EatMyLunch/gojo2-reaction-agent
   ```

2. **Open any coding-agent harness** (DeepSeek Harness, Claude Code, Codex CLI, Cursor, Windsurf,
   Cline, …) with that folder as the workspace. That is the whole installation.

3. **Start saying what you want**, for example:

   ```text
   extract https://blog.linksflys.com/0u0wH
   ```

   ```text
   extract all episodes from https://gojo2.com/carlie-ange-fate-zero/
   ```

   ```text
   extract these: https://rinku.me/GS6LB https://rinku.me/oWGC
   ```

   Using a **Discord bot**? Fetch the URL (or several) from the bot first, then hand the list to the
   agent — extracting multiple links at once works exactly the same way.

The agent resolves the chain, writes `runs/<code>/`, prints the destination + complete cookie jar,
updates `AGENTS.md` with anything new, and rebuilds `log.html`. That contract is the same for every
agent:

| harness / agent | how to run it |
|---|---|
| DeepSeek Harness | open this folder as the workspace — `AGENTS.md` is loaded automatically |
| Claude Code | `claude` in this folder (reads `AGENTS.md` / `CLAUDE.md`) |
| Codex CLI | `codex` in this folder |
| Cursor / Windsurf / Copilot / Cline | open the folder and let the agent read `AGENTS.md` |
| anything else | paste `AGENTS.md` into the agent and give it shell access |

## The loop

```
you ──URL──▶ agent ──▶ resolver (tools/*.py) ──▶ runs/<code>/ (destination, cookies, players)
                     │
                     ├─▶ AGENTS.md  (new quirks / fixes discovered on the way)
                     └─▶ tools/make-log.py ──▶ log.html  (local, gitignored, interactive)
```

## Quick start

```powershell
git clone https://github.com/EatMyLunch/gojo2-reaction-agent
cd gojo2-reaction-agent

python -m pip install -r requirements.txt

# one linksflys link (pure HTTP, ~12 s)
python tools\fast-chain.py https://blog.linksflys.com/0u0wH

# one rinku/sflink link (CloakBrowser, ~2 min)
python tools\rinku.py https://rinku.me/GS6LB

# unlock gojo2 posts with the site password + pull player embeds
python tools\unlock-gojo2.py runs --password gojo2.com

# rebuild the interactive log (and open it)
python tools\make-log.py --open
```

## What is in the box

| path | what |
|---|---|
| `AGENTS.md` | the agent playbook: both farms, every quirk, run logs (this is where learning is stored) |
| `tools/fast-chain.py` | linksflys resolver: shortlink → `gojo2.xyz/.../?v=%` + cookie jar (pure HTTP) |
| `tools/rinku.py` | rinku/sflink resolver: CloakBrowser, Cloudflare + gate walker |
| `tools/unlock-gojo2.py` | unlock password-protected gojo2 posts, extract player embeds |
| `tools/make-log.py` | scan `runs/` → `log.html` (+ `runs/index.json`) |
| `tools/log-template.html` | the self-contained log page template |
| `tools/shoot-log.py` | regenerate the README screenshots from `log.html` |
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

Filtered to one series:

![fate zero](docs/screenshots/log-fate-zero.png)

`log.html` is generated locally and **gitignored**: everybody's log is their own.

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
