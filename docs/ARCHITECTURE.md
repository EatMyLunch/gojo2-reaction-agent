# Architecture

## Goal

Turn a "bloated" reaction-video shortlink into the URL you can actually watch, and keep a local
record of everything that was parsed along the way.

The hard part is not the video host: it is the safelink farms in front of it. Each farm is a chain
of gates, countdowns and rotating hosts that exists to show ads. The chain is walked by code; the
knowledge of *how* to walk it lives in `docs/PLAYBOOK.md` and is updated by the agent every time
something new is learned.

```
shortlink ──▶ farm gate(s) ──▶ second-stage shortlink ──▶ video post ──▶ player embed ──▶ video
   │              │                    │                       │
   └──────────────┴────────────────────┴───────────────────────┴──▶ runs/<code>/
```

## Components

| component | responsibility |
|---|---|
| `tools/fast-chain.py` | linksflys farm: detects the current gate host from the stage 302, replays the form, polls the server-side dwell, follows hops, fetches the destination with the literal `?v=%` |
| `tools/rinku.py` | rinku/sflink farm: CloakBrowser, Cloudflare Turnstile, article gates (`sf-frm2` → `sf-frm2-t`), hop redirector |
| `tools/unlock-gojo2.py` | gojo2 posts: GET the destination, POST the site password to `wp-login.php?action=postpass`, save `unlocked.html` + `cookies-unlocked.txt`, extract iframe/video/HLS URLs into `players.json` |
| `tools/make-log.py` | scan every run folder, normalise it into `runs/index.json` (series / season / episode, legacy stream metadata, players, jars), render `log.html` from the template |
| `tools/log-template.html` | self-contained UI: series sidebar, season groups, lazy details, modal player, localStorage state |
| `AGENTS.md` | the short entry point an agent reads first: commands and rules |
| `docs/PLAYBOOK.md` | the full playbook: farms, quirks, fixes, run logs. The "weights" of this project. |

## Run artifacts

Every folder under `runs/` is one resolved link. Files are added incrementally; the log tolerates
missing ones.

| file | written by | content |
|---|---|---|
| `destination-url.txt` | resolver | the unlocked destination (`https://gojo2.xyz/<post>/<slug>/?v=%`) |
| `cookies.txt` | resolver | Netscape jar of the shortlink chain |
| `cookie-header.txt` | resolver | same jar as a one-line `Cookie:` header |
| `fast-chain.log` | linksflys runner | timings, gate host, hop URLs, hotlink/password result |
| `destination.html` | linksflys runner | the destination page as fetched |
| `unlocked.html` | `unlock-gojo2.py` | the post after the password was accepted |
| `cookies-unlocked.txt` | `unlock-gojo2.py` | full jar including `wp-postpass_*` |
| `players.json` | `unlock-gojo2.py` | iframes, `<mux-player>`, `<video>` sources, HLS URLs |

## The log pipeline

```
runs/**/destination-url.txt ─┐
runs/**/cookies*.txt        ─┤
runs/**/players.json        ─┼─▶ make-log.py ─▶ runs/index.json ─▶ log.html
runs/**/manifest.json       ─┤
runs/**/media.json          ─┘
```

`make-log.py` derives, per entry: farm (from cookie domains), shortlink (rebuilt from the folder
code), series, season and episode (from the destination slug / page title), display title,
description, gate host and duration (from `fast-chain.log`), players and cookie jars. Series names
are normalised so the same show from different reactors stays distinct but the season is pulled out
into its own field. Legacy rinku destinations (`#content=` / `#video=` fragments) are decoded for
their original title, description and player embeds. Duplicate destinations are merged, newest wins.

### How the page stays fast

- The template precomputes a lowercase search index per entry and coalesces search renders to one
  per animation frame.
- Cards are rendered as small shells; the cookie jars, headers and notes for a card are built only
  when its **Details** section is opened.
- A group is rendered collapsed only when the user collapses it; opening a group costs nothing
  extra because its shells already exist. The series sidebar filters with one click.
- The player is a single modal iframe, so only one embed is ever mounted at a time.
- Watched / notes state is read once at start-up and written on change; export / import uses the
  same v1 JSON shape as before.

`log.html` is **generated and gitignored**. It embeds cookies and signed player URLs, so it must
never be committed. Per-user state (watched, notes) is not in the file: the page keeps it in
`localStorage` and can export/import it as JSON.

## The self-improving loop

1. The agent resolves a link with the existing tools.
2. Whatever was surprising (a rotated gate host, a new decoy, a faster wait) is written into
   `docs/PLAYBOOK.md` with the evidence.
3. If the surprise is repeatable, the resolver is patched so the next run does not need the extra
   step.
4. The run artifacts stay in `runs/`; the log shows the result.

Nothing in `runs/` is required to reproduce the *method*: the playbook plus the tools are the
reproducible part, the resolved links are personal output.

## Adding a farm

1. Probe it and write down every hop in `docs/PLAYBOOK.md`.
2. Implement the walker in `tools/<farm>.py` following the artifact contract above (at minimum
   `destination-url.txt` + `cookies.txt`).
3. `make-log.py` picks the folder up automatically; extend `farm_of()` if the farm has its own
   shortlink host.
