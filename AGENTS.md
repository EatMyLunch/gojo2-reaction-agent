# gojo2-reaction-agent

Short entry point. The **full playbook is [docs/PLAYBOOK.md](docs/PLAYBOOK.md)** — read it before
resolving a link. It has both farms, every quirk, the output contract and the run logs.

## What this repo does

Turn a reaction-video shortlink into the real, playable URL, then log it. When the user says
something like `extract <url>` or `extract all episodes from <series page>`, just do it.

If a gojo2 series page only exposes some episodes, don't assume the rest are missing: try the
WordPress exact-slug lookup in `tools\wp-slug.py` and the reusable recipe in `docs/PLAYBOOK.md`
§34. The same pattern is worth checking on other reactors' series pages too.

## Commands

| task | command |
|---|---|
| linksflys link | `python tools\fast-chain.py <url>` |
| rinku / sflink link | `python tools\rinku.py <url>` |
| unlock a gojo2 post | `python tools\unlock-gojo2.py runs --password <pw>` |
| rebuild the log | `python tools\make-log.py` |

## Rules

- Reply with the destination and the **complete** cookie jar inline (§14 of the playbook). Never
  truncate a value.
- Write artifacts to `runs/<code>/`. Never commit `runs/`, `log.html`, cookies or signed player URLs.
- After a run, write anything new into `docs/PLAYBOOK.md`; if it is repeatable, patch the tool too.
- `runs/` is the user's data: do not delete or overwrite another link's folder.

Works with any coding agent that can read files and run commands. Nothing to install.
