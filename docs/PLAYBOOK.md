# Safelink resolver workspace — playbook

> This is the **full playbook**. [`AGENTS.md`](../AGENTS.md) is the short entry point an agent
> reads first; it tells you to read this file before resolving a link.

Two safelink farms are reverse-engineered into one-command tools. This file is the **agent
playbook** (quick start, folders, resolved links, farms, all quirks); the human-facing intro is
`README.md` and `docs\ARCHITECTURE.md` explains the pipeline.

Last verified: **2026-12-13**, CloakBrowser 0.6.5 (Chromium 146), Windows.
- **linksflys** (`https://blog.linksflys.com/<code>`) → `gojo2.xyz/<id>/<slug>/?v=%`, pure HTTP, ~11–12 s single / ~11 s for a whole batch (§18). The gate host **rotates** (`jobs.jobsady.com` → `ffnicknamestyle.com` on 2026-12-13); `fast-chain.py` now auto-detects it from the stage 302 — no `-Referer` needed (§21).
- **rinku.me** (`https://rinku.me/<code>`) → `patreaction.com/p/stream-link.html#video=…` (or `patreaction.com/p/reaction.html#content=…` for a plain YouTube-embed reaction post, §16), CloakBrowser, one command, **~2 min** typical (§16).

> **Output contract — answer in the chat, not in a file.** Every run ends with three things
> **inline in the reply**: (1) the destination URL, (2) the **complete** cookie jar in a fenced
> `text` block (Netscape format), (3) the same jar as a one-line `Cookie:` header.
> Never truncate a value (`…`), never say "full value in <file>". Files under `-OutDir` are optional
> bookkeeping and never replace the inline answer. Full spec: **§14**.

> **AI quick path (rinku) — read this first.** `python tools\rinku.py https://rinku.me/<code>` is the
> whole job: no flags, no manual browser, no gate clicking. It reuses the shared `runs\_prof` profile
> (Cloudflare clearance survives between links), submits each gate at the page's own countdown, and
> self-heals (blocked → dwell 18 s; 520/quiz host page → restart on a fresh rotating host). Expect
> **~2 min** (measured 140–176 s typical; a hostile host can stretch it to 4–5 min — the tool
> restarts itself rather than stalling). Two minutes of silence is normal — let it run to the
> `=== DESTINATION ===` block, then paste the three printed blocks (§14). Exit code 2 = timeout or
> failure; exit code 1 from the shell wrapper is only the CloakBrowser "Update available" banner on
> stderr. Everything else in this file is explanation, not steps.

> **Series page only exposes some episodes?** Don't assume the rest are missing. Try the gojo2
> WordPress exact-`slug` lookup with `tools\wp-slug.py` — the generic recipe in **§34** is worth
> checking for other reactors' series pages too, not just the Carlie & Ange example there.

## Quick start

**linksflys — no browser, ~11 s single link, ~11 s for a whole batch**

```powershell
python tools\fast-chain.py https://blog.linksflys.com/<code>
# batch: every link's 4-6 s dwell runs concurrently -> 4 links in ~10.8 s
python tools\fast-chain.py <url> <url> <url> <url> -Jobs 4 -OutRoot runs\batch1
```

Legacy PowerShell runner (same result, ~14 s, no batch mode, kept for reference):

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\fast-chain.ps1 `
  -Url 'https://blog.linksflys.com/<code>'
```

**rinku.me / sflink — CloakBrowser, one command, ~2 min**

```powershell
python tools\rinku.py https://rinku.me/<code>
# writes runs\<code>\destination-url.txt, cookies.txt, cookie-header.txt, rinku.log, destination.html
# first run of a profile also downloads nothing — CloakBrowser is already installed (§16)
```

`tools\rinku.py` launches CloakBrowser on the shared `runs\_prof` profile, clears Cloudflare with one
humanized click, walks every sflink gate (`sf-frm2` → `sf-frm2-t`), prints `=== DESTINATION ===`,
`=== COOKIES (Netscape) ===`, `=== COOKIE HEADER ===` at the end — paste those three blocks into the
answer (§14). Options: `-OutDir`, `-Profile`, `-Dwell` (0 = trust the page's own countdown, the default;
`-Dwell 18` = the old slow-but-safe mode), `-MaxMinutes` (25), `-Fresh` (wipe the shared profile),
`-Isolated` (per-run `runs\<code>\prof` instead of the shared one).
Legacy: `tools\resolve-sflink.ps1` (Edge/CDP) and `tools\cloak-resolve.py` are kept only as
reference — the old Edge path cannot pass Cloudflare any more.

## Folders

| path | what |
|---|---|
| `docs\PLAYBOOK.md` | this playbook — folders, tools, resolved links, both farms, all quirks |
| `AGENTS.md` | short entry point: what the repo is, the rules, where the playbook lives |
| `README.md` | human quick start, repo layout, the agent loop |
| `docs\ARCHITECTURE.md` | how a shortlink becomes a log entry (farms, artifacts, log pipeline) |
| `tools\make-log.py` | scans `runs\` and renders `log.html` + `runs\index.json` |
| `tools\log-template.html` | self-contained log UI (groups, player, collapsible jars, localStorage) |
| `tools\unlock-gojo2.py` | unlocks password-protected gojo2 posts, writes `unlocked.html` / `cookies-unlocked.txt` / `players.json` |
| `log.html` | generated local log — **gitignored**, per-user (watched/notes live in localStorage) |
| `runs\` | per-link artifacts, browser profiles, `index.json` — **gitignored** (~1.6 GB) |
| `tools\legacy\` | retired probes/helpers — **gitignored**, kept locally only |
| `tools\fast-chain.ps1` | linksflys → gojo2.xyz destination + cookie jar (pure HTTP, legacy ~14 s) |
| `tools\fast-chain.py` | **linksflys resolver, keep-alive + tight poll + batch mode (~11 s single, ~11 s for N links)** — §18 |
| `tools\rinku.py` | **rinku/sflink → patreaction.com destination + cookie jar (CloakBrowser, one command, ~2 min)** |
| `tools\resolve-sflink.ps1` | legacy Edge/CDP rinku runner — cannot pass Cloudflare any more, reference only |
| `tools\cloak-resolve.py` | legacy CloakBrowser prototype of `rinku.py` — reference only |
| `tools\cb-open.py`, `tools\cb.py`, `tools\cb-cfpass.py`, `tools\cb-dump.py`, `tools\cb-watch.py` | attach/inspect helpers for a live CloakBrowser run (CDP 9222), see §16 |
| `tools\cf-box.ps1` | locates the Cloudflare Turnstile iframe (closed shadow root) and prints its CSS position |
| `tools\cf-osclick.ps1`, `tools\cf-osmove.ps1`, `tools\cf-probe.ps1` | old Edge-era OS-cursor experiments for the Turnstile — **not needed with CloakBrowser**, see §16 |
| `tools\cdp.ps1`, `cdp-eval.ps1`, `cdp-call.ps1` | raw CDP helpers used by the scripts above |
| `runs\<code>\` | one folder per resolved link: destination-url.txt, cookies.txt, watch.html, … |
| `runs\_prof` | shared CloakBrowser profile — keeps `cf_clearance` per rotating host between rinku runs, so later links skip most of the CF wait; delete it to force a clean pass |
| `archive\` | zipped old runs / backups (nothing is lost, just out of the way; gitignored) |

## Resolved links

| shortlink | result | run folder |
|---|---|---|
| `rinku.me/GS6LB` | HAYLOANDKISS – The Apothecary Diaries 2x11 | `runs\GS6LB\` |
| `rinku.me/oWGC` | DRUMROLLTONYREACTS – Dorohedoro Ep 1 | `runs\oWGC\` |
| `rinku.me/oKB09F` | DRUMROLLTONYREACTS – Dorohedoro Ep 2 | `runs\oKB09F\` |
| `blog.linksflys.com/YCv6Phvz` | DRUMROLLTONYREACTS – Dorohedoro Ep 3 | `runs\YCv6Phvz\` |
| `rinku.me/mtYMehWt` | DRUMROLLTONYREACTS – Dorohedoro Ep 5 | `runs\mtYMehWt\` |
| `srnky.com/ar1Vk1hwI3m` | DRUMROLLTONYREACTS – Dorohedoro Ep 6 — patreaction stream-link (user-confirmed; the shortlink's own `d` is a Taboola ad, §19) | `runs\srnky-ar1\` |
| `rinku.me/dRJ9` | HAYLOANDKISS – The Apothecary Diaries 2x16 (E40 Festering Resentment), CloakBrowser walk 5 min 12 s on 2026-11-26 | `runs\dRJ9\` |
| `rinku.me/gxMk6z` | HAYLOANDKISS – The Apothecary Diaries 2x17 (E41 The Fox Village) — `/p/reaction.html#content=…` YouTube-embed reaction page, no extension needed, CloakBrowser walk 6 min 38 s on 2026-11-29 | `runs\gxMk6z\` |
| `rinku.me/5aOW6I` | HAYLOANDKISS – The Apothecary Diaries 2x18 (E42 Lantern Plant) — `/p/reaction.html#content=…` YouTube-embed reaction page, no extension needed, CloakBrowser walk 8 min 49 s on 2026-11-29 (first host served a quiz article, tool self-restarted) | `runs\5aOW6I\` |
| `rinku.me/6uOaSCq` | HAYLOANDKISS – The Apothecary Diaries 2x19 (E43 Festival), **Full Length watch-along** (reaction only — sync your own Crunchyroll copy) — `/p/stream-link.html#video=…` 2269-char URL, **needs the Patreaction Player extension**, CloakBrowser walk 5 min 23 s on 2026-12-06 | `runs\6uOaSCq\` |
| `rinku.me/bwna` | HAYLOANDKISS – The Apothecary Diaries 2x19 (E43 Festival), **edited reaction** (same episode as 6uOaSCq, shorter cut) — `/p/reaction.html#content=…` plain YouTube embed `youtu.be/NmXYw97JoZc`, no extension needed, CloakBrowser walk 4 min 57 s on 2026-12-06 | `runs\bwna\` |
| `rinku.me/TUnStrn` | HAYLOANDKISS – The Apothecary Diaries 2x20 (E44 The Stronghold) — `/p/reaction.html#content=…` plain YouTube embed `youtu.be/7iP1qwuFQ88`, no extension needed, CloakBrowser walk 4 min 25 s on 2026-12-06 | `runs\TUnStrn\` |
| `rinku.me/h5Ri` | HAYLOANDKISS – The Apothecary Diaries 2x21 (E45 Taibon) — `/p/reaction.html#content=…` plain YouTube embed `youtu.be/MCpRq7VVVbk`, no extension needed, CloakBrowser walk 5 min 0 s on 2026-12-06 | `runs\h5Ri\` |
| `blog.linksflys.com/0u0wH` | **CA Fate Zero Episode 1** — gojo2 post 584242 password-protected, gate host had rotated to `ffnicknamestyle.com`, fast-chain 12.4 s on 2026-12-13 (§21) | `runs\0u0wH\` |
| `rinku.me/lXim` | CARLIE_AND_ANGE – Fate Zero Ep 23 FULL REACTION! — `/p/stream-link.html#video=…` (1687-char URL), **needs the Patreaction Player extension**, CloakBrowser walk 2 min 40 s on 2026-12-13 | `runs\lXim\` |
| `rinku.me/OOF5xb7O` | CARLIE_AND_ANGE – Fate Zero Ep 24 FULL REACTION! — `/p/stream-link.html#video=…`, **needs the Patreaction Player extension**, CloakBrowser walk 2 min 41 s on 2026-12-13 | `runs\OOF5xb7O\` |

## How to watch the result — two destination shapes

The rinku destination is a normal `patreaction.com` page. Which shape you got decides how it plays:

- **`/p/reaction.html#content=…` — plain YouTube embed (most recent links).** The page carries a
  Blogger post with a `HAYLOANDKISS - Edited …` heading, an `Embed Reaction Link:` line and a plain
  `youtube.com/embed/<id>` iframe. It plays inline in any browser — **no extension, no password**.
- **`/p/stream-link.html#video=<token>…` — Patreaction stream.** Needs the **Patreaction Player**
  extension and a click on “Click here to show the video player!”. Some of these are full-length
  watch-along reactions (reaction only — you sync your own Crunchyroll copy and press Play on “Go”).

Patreaction Player, one-time install (Edge / Chrome-Brave-Opera / Firefox):
<https://microsoftedge.microsoft.com/addons/detail/patreaction-player/ocmbmldbflnjmiklooaiomgibjaljppf>,
<https://chromewebstore.google.com/detail/patreaction-player/gehjclimnnlnimdomdpjkepjkpefgeji>,
<https://addons.mozilla.org/firefox/addon/patreaction-player/>.

1. Open the destination (`runs\<code>\destination-url.txt` first line, or double-click the
   `WATCH - <title>.url` shortcut in that folder) in Edge.
2. Only for `stream-link.html`: click **“Click here to show the video player!”** — the episode plays.
   A `reaction.html` destination shows the YouTube embed immediately.

Not available on iPhone; on Android use Firefox + the Firefox add-on. Same steps on the site:
`https://www.patreaction.com/p/patreaction-extension.html`.

`watch.html` in a run folder was an attempt at extension-free playback (hls.js + the raw
`host.patreaction.com` HLS URL). The master playlist loads, but the Mux rendition URLs it returns
answer `403 not_authorized`, so that route does not play — use the extension (stream-link shape only).

---

## 0. Mental model (read this first)

The "shady" chain is a **3-hop safelink farm**, not a single gate:

```
linksflys shortlink  →  jobs.jobsady WordPress "safelink" gate  →  linksflys second-stage shortlink  →  real video host
      O0cYpFU                        captcha + 3 article steps                  IF014U                    gojo2.xyz/<post>
```

Two things make it feel like an infinite loop:

1. **The first `Get Link` always points back into the gate** (`jobs.jobsady.com/?sid=<shortlink>&plan=8`), so clicking it looks like the same page again. That is *by design* — you are collecting "steps" for the second stage.
2. **Only the second-stage shortlink exposes the real destination.** Its `Get Link` anchor `href` becomes the video host URL (e.g. `https://gojo2.xyz/839893/hk-code-geass-1x21/?v=%`). If the href still says `blog.linksflys.com/<code>`, you are still on stage 1.

Quick tell: on the linksflys page run this and look at the href.

```js
document.getElementById('get-link').getAttribute('href')
// 'https://blog.linksflys.com/IF014U'          → stage 1 (still loops)
// 'https://gojo2.xyz/839893/hk-code-geass-1x21/?v=%' → stage 2 (this is the destination)
```

---

## 1. Environment (already set up on this machine)

| thing | path / value |
|---|---|
| bsk daemon | running as background pwsh job, `bsk daemon start --foreground`, WS `127.0.0.1:52800`, pid varies |
| bsk CLI | `C:\Users\Puranda\.local\bin\bsk.exe` (on PATH) |
| extension | `C:\Users\Puranda\AppData\Local\BrowserSkill\extension` (id `idogcphmgpbjclggfihogplmmpibklnh`) |
| uBOL (MV3) | `C:\Users\Puranda\AppData\Local\BrowserSkill\uBOL` — **do not load it for this task**, see §7 |
| Edge profile | `C:\Users\Puranda\AppData\Local\BrowserSkill\edge-profile` |
| CDP helper | [`tools\cdp.ps1`](tools/cdp.ps1) — one-shot CDP call over WebSocket |
| step clicker | archived (`archive\tools-legacy-2026-11-17.zip`) — call the page function instead (§2) |

### Launch Edge (the only launch line that works)

```powershell
$ext = 'C:\Users\Puranda\AppData\Local\BrowserSkill\extension'
& 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe' `
  --user-data-dir=C:\Users\Puranda\AppData\Local\BrowserSkill\edge-profile `
  --load-extension=$ext --disable-extensions-except=$ext `
  --disable-features=DisableLoadExtensionCommandLineSwitch `
  --remote-debugging-port=9335 --no-first-run --no-default-browser-check `
  --disable-sync --window-size=1680,900 'https://blog.linksflys.com/O0cYpFU'
Start-Sleep -Seconds 22   # extension needs ~20 s to connect – do NOT check earlier
bsk browsers               # must show: 9a80268f edge 157.0.0.0 ext 0.5.0
```

- There is **no `bsk launch`** command; the browser must be started externally.
- `bsk browsers` → `(no browsers connected)` almost always means *you checked too early* or killed Edge too soon. Relaunch and wait 22 s.
- `--remote-debugging-port=9335` gives the CDP fallback used everywhere below (`http://127.0.0.1:9335/json/list`).

---

## 2. The gate on `jobs.jobsady.com` — where everybody gets stuck

The page ships this inline script (verbatim, minus whitespace):

```js
const verifyHuman = () => alert('Verify you are human!');          // DECOY button
function onVerify(token) {
  document.getElementById('verifyHuman').style.display = 'none';
  initialButton.style.display = "";
  initialButton.addEventListener('click', doSomethingBeforeRedirect);
}
function doSomethingBeforeRedirect(event) {
  event.preventDefault();
  setCookiee("user_step", "1", 1);
  window.location.href = "https://jobs.jobsady.com/2026/…/<article>/";  // randomized
}
```

Consequences:

- `#verifyHuman` ("I'M NOT ROBOT") only fires an `alert()`. Clicking it repeatedly = the classic frustration loop.
- The **real** button is `#initialButton` (also labelled "I'M NOT ROBOT"), `display:none` until `onVerify()` runs.
- `onVerify()` has **no server check** — the captcha only decides whether the button is shown.

### Fast path (no captcha at all)

```js
onVerify('x');                              // reveal the real button instantly
```

then trusted-click `#initialButton` (a plain `element.click()` also works — the handler is `addEventListener`, no `isTrusted` check).

If you *do* want the honest route: solve the reCAPTCHA v2 by hand (it expires in ~120 s and is single-use; `.recaptcha-checkbox-checked` stays `false` even when solved — trust the screenshot, not the DOM), then `#initialButton` appears by itself.

### Step articles

After the button: 3 articles in sequence, each with

```html
<div id="yuidea-snp" style="margin:0 auto; display:block">
  <a href="https://jobs.jobsady.com" class="yu-btn yu-blue" style="cursor:pointer">Continue</a>
</div>
```

- The div is **already `display:block` in the HTML** — what is missing at load time is the click *listener*. The page ships `var countdownDuration = 15; var countdownInterval = setInterval(… 1000)` and only when the countdown reaches 0 does it run `continueButton.addEventListener('click', doSomethingBeforeRedirect)`. **Clicking before the 15 s countdown finishes does nothing at all** (page looks frozen; this is the "clicked but the URL did not change" trap).
- `href` points at the homepage; the inline **JS handler** does the real navigation, so a plain href-follow just loops.
- Fast path — call the page's own global function instead of waiting 15 s:

```js
doSomethingBeforeRedirect({preventDefault(){}})   // sets user_step cookie + location.href = next article
```

- Slow/honest path: wait out the "Please wait N Seconds…" and trusted-click the link.
- Repeat on each article: step 1 → step 2 → step 3 → lands on the next `blog.linksflys.com/<code>` page.

Use the page function, one article per call (this is what the archived `stepclick.ps1` did):

```js
doSomethingBeforeRedirect({preventDefault(){}})
// sets the step cookie + navigates to the next article
```

---

## 3. Clicking things: what actually works

`bsk_interact click` / `bsk_page` navigation fail constantly on these pages:

```
This action requires an unused strict observation…
The strict observation changed before this action
Page interaction coverage changed
```

because every gate page runs timers and rewrites the DOM. Use **raw CDP** instead (it bypasses the whole observation model):

```powershell
# 1. measure
$expr = 'JSON.stringify((()=>{const a=document.querySelector("#yuidea-snp a");a.scrollIntoView({block:"center"});const r=a.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2};})())'
$raw = & tools\cdp.ps1 -WsUrl $ws -Method 'Runtime.evaluate' -ParamsJson (@{expression=$expr;returnByValue=$true}|ConvertTo-Json -Compress)
$c = ($raw | ConvertFrom-Json).result.result.value | ConvertFrom-Json
# 2. click
& tools\cdp.ps1 -WsUrl $ws -Method 'Input.dispatchMouseEvent' -ParamsJson (@{type='mousePressed';x=$c.x;y=$c.y;button='left';clickCount=1}|ConvertTo-Json -Compress) | Out-Null
& tools\cdp.ps1 -WsUrl $ws -Method 'Input.dispatchMouseEvent' -ParamsJson (@{type='mouseReleased';x=$c.x;y=$c.y;button='left';clickCount=1}|ConvertTo-Json -Compress) | Out-Null
```

Rules of thumb:

- `scrollIntoView({block:'center'})` **before** measuring, otherwise the y is off-screen and the click goes nowhere.
- Use `bsk` only for session start, `bsk_assist` dialogs/request-help and observation; do interaction over CDP.
- Get the page WS URL per page: `(Invoke-RestMethod http://127.0.0.1:9335/json/list | ? {$_.type -eq 'page' -and $_.url -like '*jobs.jobsady*'} | select -First 1).webSocketDebuggerUrl`
- Dismiss the `Verify you are human!` alert via `bsk_assist` `dialog-accept` (omit `text` for an alert) + `operation-await`, or just ignore it — it does not block JS.

---

## 4. The linksflys pages (`O0cYpFU` and `IF014U`)

Structure of both:

```html
<a id="get-link" href="<destination>">Get Link</a>
<form id="go-link" class="hidden" method="post" action="/links/go">
  <input name="_csrfToken" value="…">
  <input name="ad_form_data" value="<428-char token>">
</form>
```

- The page's JS rewrites `#get-link`'s `href` after load: stage pages keep `javascript: void(0)` (handler submits the form), and when it is the final stage the real destination is in the href.
- `alias` cookie on `jobs.jobsady.com` confirms which shortlink the gate is serving: `https%3A%2F%2Fblog.linksflys.com%2FIF014U`.
- To read the destination without clicking: eval the href (see §0). To advance, trusted-click `#get-link`.
- If a trusted click on `#get-link` only opens a blank popunder (`edge://newtab/`) and the tab does not move, **do not fight it** — build the handler's URL yourself. The handler always navigates to the *next hop* with a `sid`, i.e. `https://jobs.jobsady.com/?sid=<href of #get-link>&plan=8`:
  ```powershell
  # on https://blog.linksflys.com/6Ksw4Gz, #get-link href = https://blog.linksflys.com/ZeFMGXW
  Page.navigate https://jobs.jobsady.com/?sid=https://blog.linksflys.com/ZeFMGXW&plan=8
  ```
  Navigating to the next hop **without** `?sid=` (e.g. straight to `blog.linksflys.com/ZeFMGXW`) bounces back to the plain gate `https://jobs.jobsady.com/` and loops — the `sid` is mandatory, and the gate remembers it in the `alias` cookie.
- `?v=%` on the destination is the site's own template placeholder; **keep the literal `%`** — it is what the hotlink check on the video host keys off (see §9).
- The served HTML of a stage page only says `Please wait...` — the destination is decided **server-side** by `POST /links/go`. You can ask for it yourself from the page console:

  ```js
  const f = document.getElementById('go-link');
  fetch(f.getAttribute('action'), {
    method: 'POST', body: new FormData(f), credentials: 'include',
    headers: { 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*; q=0.01' }
  }).then(r => r.text()).then(console.log);
  // {"status":"success","message":"","url":"https:\/\/gojo2.xyz\/454504\/hk-code-geass-1x23\/?v=%"}
  ```

  Without `X-Requested-With` the endpoint answers `{"status":"error","message":"Bad Request.","url":""}`. This works even when the tab is still showing "Getting link…" and the popunder ate the navigation.

---

## 5. Retrieve the cookies (final step, ~10 s)

Cookies live per-domain, and the post-pass session is the one that matters. Get **all** of them from the *browser* target, not the page target:

```powershell
$base = 'C:\Users\Puranda\AppData\Local\BrowserSkill'
$ver  = Invoke-RestMethod 'http://127.0.0.1:9335/json/version'
& "$base\cdp.ps1" -WsUrl $ver.webSocketDebuggerUrl -Method 'Storage.getCookies' -ParamsJson '{}' |
  ConvertFrom-Json | % { $_.result.cookies } | ConvertTo-Json -Depth 6
```

⚠️ `Network.getCookies` on a **page** target returns only that one origin's cookies (2 for `gojo2.xyz`). Always use `Storage.getCookies` on the **browser** WebSocket.

Names seen on 2026-11-14 runs: `gojo2.xyz` → `PHPSESSID`, `wp-dark-mode-device`;
`jobs.jobsady.com` → `PHPSESSID`, `plan`, `alias`; `blog.linksflys.com` → `AppSession`,
`csrfToken`, `app_visitor`, `ab`, `ref<code>`. **Report the values you actually got — never an
example with `…` in it.**

**Print, don't file.** Convert to Netscape and paste the whole jar into the reply inside a fenced
`text` block (§14). Conversion:

```powershell
$sec = if ($c.secure) { 'TRUE' } else { 'FALSE' }
$inc = if ($c.domain.StartsWith('.')) { 'TRUE' } else { 'FALSE' }
$exp = if ($c.expires -gt 0) { [long]$c.expires } else { 0 }
"{0}`t{1}`t{2}`t{3}`t{4}`t{5}`t{6}" -f $c.domain,$inc,$c.path,$sec,$exp,$c.name,$c.value
```

- **Fast path:** `<OutDir>\cookies.txt` is already Netscape — `Get-Content` it and paste verbatim,
  do not retype (the `Q2FrZQ…`-style values contain `%2F`, `%2B`, `%3D` and break on a re-type).
- **Browser path:** the same expression over the `Storage.getCookies` objects.
- Also emit the one-line `Cookie:` header (§14).

---

## 6. Full run checklist

1. Daemon up (`bsk browsers` answers) → launch Edge with §1 line → wait 22 s → `bsk browsers` shows the instance.
2. `bsk_session start` (or reuse); note `tabId`.
3. Navigate to `https://blog.linksflys.com/<code>`.
4. If it bounces straight to `jobs.jobsady.com` → that is the gate for stage 1; go to 6 (no `?sid=` needed, the shortlink itself is the alias).
5. If a linksflys page with `#get-link` appears: read its href. If it is the video host → jump to 9. Otherwise the href is the stage-2 code (`https://blog.linksflys.com/<code2>`): trusted-click `#get-link`, or navigate to `https://jobs.jobsady.com/?sid=<href>&plan=8` when the click only opens a popunder.
6. `onVerify('x')` → `document.getElementById('initialButton').click()` (a synthetic click works; if a trusted click silently does nothing, use it).
7. Call `doSomethingBeforeRedirect({preventDefault(){}})` up to 4 times (step 2/3 → 3/3 → next page; one article may host two Continues).
8. You land on `blog.linksflys.com/<code2>` → read `#get-link` href → it should be the video host (`https://gojo2.xyz/<id>/<slug>/?v=%`). Click it, or open it with the linksflys page as referrer (§8).
9. On the video host: dump the cookies (fast path: `<OutDir>\cookies.txt`), then **print the
   destination + the complete jar in the reply** in a `text` code block — no file required (§14).
10. Done: destination URL + cookies **inline**. The site password only matters for *watching*,
   never for recording the chain result.

---

## 7. Pitfalls / lessons

- **uBlock Origin blocks the gate.** With uBOL loaded the ad iframes vanish *and* the step-gate modal never appears, so the chain stalls. Keep uBOL installed but **not** in `--load-extension` while running this chain.
- **reCAPTCHA v2 tokens expire ~120 s and are single-use.** Never solve by hand and then spend 30 s syncing — that produced "Verification expired. Check the checkbox again."
- **`bsk` strict/target observation model does not survive these pages.** Interaction → CDP; `bsk` only for dialogs/help.
- **`history.back()` needs `contextId` *and* the sync reply's top-level `observation_id`** — and even then it may land on the wrong hop; prefer re-reading the href instead of going back.
- **Don't dump whole page scripts.** `document.querySelectorAll('script')` on these pages is 90 KB+ of ad/anti-adblock bundles; grep the specific line (`location.href`, `onVerify`, `get-link`) instead.
- **Refs renumber on every observation** (`@e66`, `@e71`, `@e136` …) — never cache a ref across a sync.
- **Popups**: `#get-link` is class `xclude-popad`; the real handler sometimes wants a popunder. A raw `element.click()` follows the href (fine for advancing), a trusted CDP click runs the JS handler (needed when the href is `javascript: void(0)`).
- **The step Continue listener is bound only after a 15 s countdown** — early clicks are swallowed. Call `doSomethingBeforeRedirect({preventDefault(){}})` instead (§2).
- **`?v=%`** is literal in the href; the site strips the query on load (`history.replaceState`), so don't chase it.
- **gojo2 hotlink block.** Opening the video post **without the linksflys referrer** renders "You Are Not Allowed To Access The Video." plus the same "use the same browser" wording. Coming from the linksflys hop (or `Page.navigate` with `referrer='https://blog.linksflys.com/<code2>'`) shows the real page. It is not a cookie problem — a fresh request with only a `Referer` header already flipped it in `curl`.
- **The unlock is the `?v=%` query, kept literal.** Navigate to the exact href the stage-2 page reports (`https://gojo2.xyz/<id>/<slug>/?v=%`). `?v=%25` and the bare post URL both stayed on the "Not Allowed" page for post 454504 while the literal `%` version flipped it to the password form. After the first allowed request the session stays unlocked for that post.
- The gojo2 post is a WordPress **password-protected** post (`wp-login.php?action=postpass`); the player only renders after a `wp-postpass_<hash>` cookie exists. The chain cookies above do not include that unlock.

---

## 8. Browser-era run logs (2026-11-14 #2–#4) — historical

The first three links (`6Ksw4Gz`, `ZB9G5`, `GdG1`) were walked by hand in Edge/CDP before §12's
pure-HTTP reversal; the full hop tables are in `archive\linksflys-runs-2026-11-16.zip`. Destinations
they produced: `gojo2.xyz/297742/hk-code-geass-1x22/?v=%`, `…/454504/…1x23/?v=%`,
`…/357401/…1x24/?v=%`.

Lessons that still hold:

- The literal `?v=%` unlock was found there: `%25` and the bare post URL stay "Not Allowed".
- `#get-link` starts as `javascript: void(0)` and only fills to the destination after `POST /links/go`;
  poll the href up to ~12 s instead of reading it on load.
- `cdp.ps1` needs its 15 s `CancellationTokenSource` + reply-id filter, else it spins on `ReceiveAsync`
  and can return a stray CDP *event* instead of the reply.
- A dead debugger looks like "Unable to connect to the remote server"; `Invoke-RestMethod
  http://127.0.0.1:9335/json/version` is the 1 s health check, and `--remote-debugging-port` needs a
  fresh launch.
- uBOL stays out of `--load-extension` while running the chain (§7).

---

## 12. FULL REVERSAL — no browser at all (~14 s per link)

Tested on `GdG1`: the entire chain is resolvable with four plain HTTP calls. `tools\fast-chain.ps1` implements it.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File `
  'C:\Users\Puranda\source\repos\video_reaction\tools\fast-chain.ps1' `
  -Url 'https://blog.linksflys.com/<code>'
# optional: -OutDir, -Referer (default https://jobs.jobsady.com/)
```

### The four calls

```text
1  GET  https://blog.linksflys.com/<code2>        Referer: https://<gate host>/          (cookie jar, 302 first)
2  GET  https://blog.linksflys.com/<code>         Referer: https://<gate host>/          -> 200 + form
3  POST https://blog.linksflys.com/links/go       (all form fields, X-Requested-With)    -> {"url": next}
4  GET  <url from 3>                              Referer: the linksflys page            -> 200, unlocked

The gate host rotates (`jobs.jobsady.com`, `ffnicknamestyle.com`, …) and step 2 only unlocks with the
*current* one — an unreferenced GET's 302 `Location` names it (§21).
```

Repeat 2–3 while the returned `url` still matches `blog.linksflys.com/<code>`; otherwise it is the video-host URL.

### What turned out to be fake

| assumed requirement | reality |
|---|---|
| click "I'M NOT ROBOT" + solve reCAPTCHA | `onVerify(token)` never validates the token — it is client-side theatre |
| three article pages with 15 s countdowns | nothing on them is checked server-side |
| the gate must be walked before a shortlink unlocks | **only a `Referer: https://jobs.jobsady.com/` header**: no referer → 302 to the gate, that referer → 200 stage page |
| the destination is produced by JS after a wait | `POST /links/go` with the page's own form returns it as JSON |
| cookies need a logged-in browser | the jar from those four requests is enough (no `jobs.jobsady.com` cookies at all) |

### The one remaining wait

`POST /links/go` answers `{"status":"error","message":"Bad Request.","url":""}` for roughly the first 4–5 s after the page load, then succeeds with the same body. It is server-side pacing (not CSRF, not a token age) — the script therefore polls the POST every 350 ms, which is where ~9 s of the 14 s run go.

Form fields that must be replayed **all** of them, exactly as they appear in `#go-link`:

```text
_method=POST
_csrfToken=<128 hex>
ad_form_data=<428 chars>
_Token[fields]=<40 hex>
_Token[unlocked]=<adcopy_challenge%7Cadcopy_response%7C…>
```

Sending only `_csrfToken` + `ad_form_data` gets `{"message":"The request has been black-holed","code":400}` — CakePHP's FormProtection wants `_Token[fields]` / `_Token[unlocked]` too.

### Cookies in the fast path

`Storage.getCookies` is unnecessary: the Netscape jar written by curl already has `blog.linksflys.com` (`AppSession`, `csrfToken`, `app_visitor`, `ref<code>`) and `gojo2.xyz` (`PHPSESSID`). `jobs.jobsady.com` is skipped entirely.

The jar is only ~6 lines — there is no reason to hide it behind a file link: print it inline (§14).

---

## 13. Run log — 2026-11-14 #5 (`qvmoI` → `hk-code-geass-2x2`)

`fast-chain.ps1`, first pass, no intervention: **15.7 s**.

| hop | URL | notes |
|---|---|---|
| input | `https://blog.linksflys.com/qvmoI` | primer 302, sets `refqvmoI` |
| stage 1 done | `https://blog.linksflys.com/qvmoI` | `POST /links/go` after 4.9 s pacing → `https://blog.linksflys.com/OPe1T` |
| stage 2 done | `https://blog.linksflys.com/OPe1T` | after 3.0 s page serve + 5.1 s pacing → `https://gojo2.xyz/907837/hk-code-geass-2x2/?v=%` |
| **destination** | `https://gojo2.xyz/907837/hk-code-geass-2x2/` | `blocked=False`, `postid=988467`, WP password form present |

Run notes: archived in `archive\linksflys-runs-2026-11-16.zip`.

---

## 14. Reporting — output contract (answer in chat, no file needed)

**The reply is the deliverable.** The user copies the result straight out of the message; a path to
a file is only ever *additional*. Artifacts under `-OutDir` are bookkeeping for the next run.

Every run ends with these three blocks, inline and in this order:

1. **Destination URL** on its own line — the *unlocked* form exactly as `#get-link` /
   `POST /links/go` reported it, **with the literal `?v=%`**.
2. **The full cookie jar** in a fenced `text` block: Netscape format, one cookie per line, fields
   TAB-separated, **every value complete**.
3. **The same jar as a one-line `Cookie:` header**, for pasting into devtools or `curl -H`.

Template — fill from the run, do not ship the placeholders:

```text
https://gojo2.xyz/<id>/<slug>/?v=%
```

```text
# Netscape HTTP Cookie File
gojo2.xyz	FALSE	/	FALSE	0	PHPSESSID	<full value>
blog.linksflys.com	FALSE	/	FALSE	0	AppSession	<full value>
blog.linksflys.com	FALSE	/	FALSE	0	csrfToken	<full value>
blog.linksflys.com	FALSE	/	FALSE	0	app_visitor	<full value>
blog.linksflys.com	FALSE	/	FALSE	0	ref<code>	<full value>
```

```text
Cookie: PHPSESSID=<full value>; AppSession=<full value>; csrfToken=<full value>; app_visitor=<full value>
```

Then, still inline, one usage line:

```bash
curl -b cookies.txt -e 'https://blog.linksflys.com/<code2>' 'https://gojo2.xyz/<id>/<slug>/?v=%'
yt-dlp --cookies cookies.txt 'https://gojo2.xyz/<id>/<slug>/'
```

Rules:

- **Never truncate.** No `…`, no "(full value in cookies.json)", no shortened 40-hex hash. Values
  containing `%2F` / `%2B` / `%3D` must stay byte-for-byte.
- Fast path: `Get-Content "<OutDir>\cookies.txt"` and paste verbatim — do not retype.
- Browser path: `Storage.getCookies` on the **browser** target; keep `gojo2.xyz`,
  `blog.linksflys.com`, and `jobs.jobsady.com` when present; same block.
- The post is usually password-protected: **still print destination + jar**, and say in one line that
  the site password is the only remaining blocker. Never withhold the chain result because of it.
- Fence language must be `text` (not `json`) for the cookie blocks so nothing gets escaped or
  re-quoted.
- Keep the surrounding prose short — the user wants the answer, not the story.

---

## 15. Run log — 2026-11-16 #6 (`ZB9G5` re-run, fast path, 14.8 s)

Same input as §9; second reproducibility check of §12, and the first run under the inline-report rule.

| # | t | hop |
|---|---|---|
| 1 | 0.0 s | primer GET `ZB9G5` → 302 (`refZB9G5`) |
| 2 | 1.9 s | GET `ZB9G5` w/ `Referer: https://jobs.jobsady.com/` → 200, 14 560 B, `#go-link` present |
| 3 | 7.7 s | `POST /links/go` → `https://blog.linksflys.com/bAS2ZB` (5.8 s pacing) |
| 4 | 8.3 s | GET `bAS2ZB` → 200, 14 560 B |
| 5 | 13.2 s | `POST /links/go` → `https://gojo2.xyz/454504/hk-code-geass-1x23/?v=%` (4.9 s pacing) |
| 6 | 14.8 s | destination GET w/ linksflys referer → 200, 159 635 B, `blocked=False`, `post-password-form` present |

Post `988169`. Two extra probes, both closed:

- `https://gojo2.xyz/wp-json/wp/v2/posts/988169` → `status=publish`, `content.rendered.length == 0`.
- Destination HTML: no `<video>` / `<iframe>` / media URL anywhere outside the password form.

Jar: 6 cookies — `gojo2.xyz` → `PHPSESSID`; `blog.linksflys.com` → `AppSession`, `csrfToken`,
`app_visitor`, `refZB9G5`, `refbAS2ZB`. `jobs.jobsady.com` never touched.

---

## 16. rinku.me / sflink farm — CloakBrowser path (reverse-engineered 2026-11-17)

Second farm, same idea but a different shape and **not** doable in pure HTTP.

```
rinku.me/<code>  →  302  →  https://<rotating host>/backup/w/?get=<code>&short=rinku.me
                          →  Cloudflare Turnstile  →  article step 1 (`sf-frm2` + token)
                          →  same/next article step 2 (`sf-frm2-t` + countdown)
                          →  https://maxad.top/rinku/out/  →  next host `/backup/w/?get=…`
                          →  CF  →  another pair of steps  →  … (~2 min total)
                          →  https://www.patreaction.com/p/stream-link.html#video=<token>&title=<b64>&content=<b64>&data=<id>
```

`maxad.top/rinku/out/` is the hop redirector between hosts (title is briefly "Google Search");
`tools\rinku.py` just waits on it and the next CF page. The destination is detected on the URL
**host** (`patreaction.com` / `gojo2.xyz`) — a `google.com/sorry/index?continue=…` page must not count.

The host rotates per request (`noble.ogrenciyardim.net`, `biosjourney.com`, `echo.cararabic.com`,
`esladvice.com`, `prime.poetryinurdu.pk`, `noble.resultlogin.com.bd`, `echo.infotipsnet.com`,
`maxad.top`, …) — do not hardcode it.

### Tool — one command

```powershell
python tools\rinku.py https://rinku.me/<code>
# -Url, -OutDir runs\<code>, -Profile <dir>, -Dwell 0 (default; 18 = old safe mode),
# -MaxMinutes 25, -Fresh (wipe the shared profile), -Isolated (per-run profile)
```

It launches CloakBrowser on the **shared** `runs\_prof` profile, clears Cloudflare, walks every gate,
then prints `=== DESTINATION ===`, `=== COOKIES (Netscape) ===`, `=== COOKIE HEADER ===` (paste those
per §14) and writes `destination-url.txt`, `title.txt`, `cookies.txt`, `cookies-all.txt`,
`cookies.json`, `cookie-header.txt`, `destination.html`, `rinku.log` into `-OutDir`.

Dependencies (already installed): `cloakbrowser==0.6.5` (keyless) + `playwright==1.55.0`. If an
import fails with `ModuleNotFoundError: No module named 'playwright._impl._js_handle'`, run
`pip install --user playwright==1.55.0` — the newest playwright does not match this build.

The loop is fully automatic: it polls the page every ~1 s, submits whichever form exists, and logs one
`state …` line per visible change. A healthy run prints nothing else for the whole ~2 min.

### Why it is fast now (2026-12-06 speed pass)

The old runner slept a fixed `-Dwell 18` on every gate (8 gates ≈ 2.5 min of pure sleeping) plus two
30 s Cloudflare waits. The default `-Dwell 0` now trusts what the page itself reports and pays only
for real waits:

| wait | before | now |
|---|---|---|
| step 1 token | fixed 18 s | submit as soon as `cf-turnstile-response` is 730–752 chars (5–13 s, invisible Turnstile) |
| step 2 countdown | fixed 18 s + countdown display check | submit the moment `#redirect-link` computed display is `none` (the page's own 10–16 s countdown); "Preparing your content…" is waited out, not submitted |
| Cloudflare | 30 s sleep after load + 30 s sleep after click | wait for the box, ~8 s settle, ONE click, poll every 1.5 s — measured **2–5 s after click**, 12–25 s after navigation |
| hop `maxad.top` | 2 s | 1 s |
| destination settle | 3 s | 1.5 s |

Measured on `rinku.me/h5Ri`, same machine, same output:

| runner | wall time |
|---|---|
| old default (`-Dwell 18`, per-run profile) | 300 s |
| probe with countdown-only waits (fresh profile) | 115 s |
| `rinku.py -Fresh` (new default) | 140 s |
| `rinku.py` default (shared `runs\_prof`, one 520 host) | 176 s |
| `rinku.py` default, hostile run (quiz restart + 136 s step-1 token stall + slow countdowns) | 597 s worst seen; the caps below cut ~2.5 min off that path |

Two caps added after that hostile run: step 1 submits without its `cf-turnstile-response` after 45 s
(the old 18 s runner never waited for it), and a page with no form and no change for 60 s restarts
(was 150 s — a quiz-article host is exactly that case).

The floor is the six step-2 countdowns (~10–16 s each) plus ~5 s of Cloudflare per host. Neither can
be shortened: submitting early gets the page re-served and, twice in a row within ~3 s, a `bypass.php`
block (tested; see §20).

### Why CloakBrowser and not Edge/CDP

- Pure HTTP cannot pass Cloudflare: curl / curl_cffi (chrome, chrome136, edge101 impersonation) all
  get 403 "Just a moment..." even with the browser's own `cf_clearance` cookie replayed.
- Edge + CDP never passed reliably. The Turnstile widget is a closed-shadow-root OOPIF (its
  `document.body` has **no children**, so no element can be clicked — only coordinates work), and
  synthetic `Input.dispatchMouseEvent` never reached it. Real OS-cursor clicks with verified
  calibration (`client = screen − (18,183)` at DPR 1.5; widget box `(272,304,300,65)`) also failed.
- A blocking `time.sleep(30)` while waiting leaves the challenge on "Verifying…" forever. The vendor
  README rule: **wait in short steps with a light Playwright call each step** —
  `for _ in range(15): page.context.cookies(); time.sleep(1)`.
- CloakBrowser's binary patches CDP input behaviour, so plain `page.mouse` is realistic input.
  One humanized click at the widget clears Cloudflare in seconds instead of never.

### Cloudflare recipe (what actually works)

1. `turnstile_box(page)`: CDP `DOM.enable` + `DOM.getDocument {depth:-1,pierce:true}`, walk the tree
   for an `IFRAME` whose `src` contains `challenges.cloudflare.com`, then `DOM.getBoxModel`.
   Typical box for a 1280×900 window at `(40,40)`: **(185, 304, 300, 65)**.
2. Poll `ctx.cookies()` + ~0.5–1 s until the box exists (2–30 s), then **settle ~8 s** with the same
   light calls — clicking the instant the box appears can wedge the challenge on "Verifying…" forever.
3. **One** `page.mouse` move to `box+19,+26` and one click there, then poll in 1.5 s steps. Measured:
   page clears **2–5 s after the click**, 12–25 s after navigation. Never click twice.
4. If it is still `Just a moment...` after 45 s, reload (or restart from the shortlink, which gets a
   fresh host) and repeat — max 3 rounds. Never hammer the widget: repeated clicks cause an endless
   re-challenge. A reused `runs\_prof` profile often has `cf_clearance` already and skips steps 1–3.

### The real gate flow — three page types

| page | markup | how to advance |
|---|---|---|
| article **step 1** | `form#sf-frm2` with `hidden=hidden`, `cf-turnstile-response` (730–752 chars, invisible Turnstile auto-solves), `g-recaptcha-response`, `captcha-type=turnstile`, `<32-hex>=<32-hex>` nonce | submit as soon as `cf-turnstile-response` reaches 730–752 chars (5–13 s); `form.submit()` from JS. `-Dwell 18` forces the old flat 18 s wait instead. The `#sf-lock` overlay is cosmetic and `#sf-go-btn` is 0×0 until the callback — ignore both |
| article **step 2** | `form#sf-frm2-t` with only `hidden=hidden` + `<32-hex>=<32-hex>`, plus `#redirect-link` progress and `#count` ("12s remaining"), button `sf-go-btn2-t` | submit the moment `#redirect-link` computed `display` is `none` — that is the page's own 10–16 s countdown. `#count` saying "Preparing your content…" means it has not started: wait it out, never submit two of those back to back. `-Dwell 18` adds a flat floor. That POST 302s to the next hop |
| hop | `https://<host>/backup/w/?get=<code>&short=rinku.me` | Cloudflare recipe above → fresh article |

Hard rules learned the slow way:

- **The `<64-hex>` form is a decoy.** It appears when the countdown finishes; submitting it just
  re-serves another article and produces the endless carousel. Submit `sf-frm2-t` instead.
- **Never mouse-click `sf-go-btn*`.** The inline guard intercepts `click` on `BUTTON`:
  `event.preventDefault()` + `redirectToErrorPage()` unless `tabSwitched` and `timeAwayInSeconds ≥ 15`.
  JS `form.submit()` is the only safe advance.
- **Countdown branches on the `adScriptCooldown` cookie.** Present (`=1`, set after the first pass):
  10–15 s countdown that ticks **while focused**. Absent: the "Open an article for a moment"
  15–30 s timer that ticks only while **unfocused** — this is the old ad-dwell wizard, no human needed
  in the focused branch.
- **The countdown is the server-side gate, and following it is cheap.** Submitting step 2 before
  `#redirect-link` hides gets the page re-served and, twice in a row within ~3 s, a
  `https://<host>/bypass.php` "Oops! You have been blocked!". So the loop follows the page's own
  countdown instead of fighting it (10–16 s per page, ~6–8 pages per link). One early "Preparing your
  content…" submit is tolerated but buys nothing.
- **Self-healing replaced the old fixed waits.** `bypass.php` → dwell 18 s + restart from the
  shortlink; a host page with `520:`/`521:`/`522:`/`523:`/`524:`, "web server is returning",
  `err_connection`/`err_tunnel`/bad gateway → 6 s cooldown then restart; a host with only
  `quizForm*` → the 60 s stuck timer then restart (was 150 s; costs ~1 min). Logs say `restart #N`.
  With the shared `runs\_prof` profile the restarted host usually still has `cf_clearance` and
  clears in seconds.
- Each step POST returns **302** to the next article — seeing another article means one step forward,
  not a reset (`tools\cb-watch.py` logs this).

### Destination and playback

- The patreaction page carries the token in its `#video=` fragment (1458 chars) plus base64
  `title`, `content` and a `data` id (whole URL ~2879 chars). `document.title` is
  `Stream Link | Patreaction`; the body shows the decoded title; it contains
  `<mux-player playback-token="">` and `#show-player-link` ("Click here to show the video player!").
  Decode the fragment title with `tools\decode-title.py` (`urlsafe_b64decode`, pad to ×4).
- A second destination shape exists: `https://www.patreaction.com/p/reaction.html#content=<b64>&data=<id>`
  (`document.title` = `Reaction | Patreaction`, whole URL ~1108 chars). The base64 `content` decodes to a
  Blogger post: `HAYLOANDKISS - Edited …` heading, `Embed Reaction Link: <youtu.be/…>` and a plain
  `youtube.com/embed/<id>` iframe — playback is just that YouTube embed, **no Patreaction Player
  extension needed**. The fragment's `%20` are spaces inside the b64, so a `page.url` capture can land
  1 char short of a ×4 multiple (undecodable) — read the rendered text from `destination.html` instead.
  Seen on `runs\gxMk6z\` (2026-11-29).
- HLS master `https://host.patreaction.com/stream.m3u8?token=<token>&quality=auto|high|medium|low`
  returns 200, but the Mux rendition URLs it serves answer `403 {"error":{"messages":["E184-1"],
  "type":"not_authorized"}}` (E184-2 with a referer); subtitles do return 200. So `watch.html`
  (hls.js) does **not** play and neither does yt-dlp — use the extension (see "How to watch").
- Cookies: `ctx.cookies()` from the attach helpers (or `Storage.getCookies` on the browser target).
  Chain jar = `rinku.me` (`AppSession`, `csrfToken`, `app_visitor`, `ab`, `ref<code>`) +
  `.patreaction.com sc_is_visitor_unique` + per-host `PHPSESSID`/`cf_clearance`/`adScriptCooldown` for
  every visited rotating host. `tools\cb-filter.py` does that split (68 chain of 95 total on the
  first full run). Print all of it inline (§14).

### Debug / attach helpers (same profile, CDP 9222)

```powershell
python tools\cb-open.py                 # long-lived browser on :9222, goes to rinku, keeps pumping
python tools\cb.py state                # url/title/focus/forms/buttons/countdown as JSON
python tools\cb.py html                 # saves runs\oKB09F\live.html + live-inline.js
python tools\cb.py submit sf-frm2-t     # JS form.submit() on the live page
python tools\cb.py js "expr"            # evaluate in the page
python tools\cb.py pages | tab N | close N | unfocus 20 | refocus
python tools\cb-cfpass.py               # CF only (one click + retry)
python tools\cb-watch.py                # logs requests/responses (proves 302 hops)
python tools\cb-dump.py                 # writes destination-url.txt + cookie jars
```

### Quirks

- Too many requests in one session can surface `google.com/sorry/index?continue=…` (a false
  destination) or 429 from patreaction — cool down, re-navigate, do not trust those URLs.
- Profiles persist `cf_clearance` per host, so the second run on the same profile usually passes CF
  instantly; `-Fresh` gives a clean profile when a host has gone hostile.
- The CloakBrowser profile has no Patreaction Player extension, so playback happens in the user's
  normal Edge (see "How to watch").
- If a landing host serves a plain article with only a `quizForm*` form (no `sf-frm2`), there is
  nothing to submit: `rinku.py` waits 60 s (150 s before the 2026-12-06 speed pass) and then restarts
  from the shortlink on a fresh rotating host (`stuck 60s -> restart #N`). Seen 2026-11-29 on
  `esladvice.com` for `5aOW6I`; costs ~1 min but recovers on the next host.

---

## 17. Run log — 2026-11-17 (`oKB09F` → Dorohedoro Ep 2, first full CloakBrowser run)

| hop | URL | notes |
|---|---|---|
| input | `https://rinku.me/oKB09F` | 302 to rotating hosts; CF on every `/backup/w/?get=1XyHbv&short=rinku.me` page |
| steps | `prime.poetryinurdu.pk` → `noble.ogrenciyardim.net` → `echo.cararabic.com` → `biosjourney.com` … | each host: step 1 `sf-frm2` → step 2 `sf-frm2-t` → hop |
| wrong turn (fixed) | 64-hex form submissions | endless article carousel — never submit them |
| step 2 stall | `#count` stuck at "1s remaining" | countdown had finished but submit was skipped; submitting `sf-frm2-t` resolved it |
| **destination** | `https://www.patreaction.com/p/stream-link.html#video=…&title=RFJVTVJPTExUT05ZUkVBQ1RTIC0gRG9yb2hlZG9ybyBFcCAy&content=…&data=xoN4LLGcU26u4nbujTmsRA4V` | 2879 chars, one line in `runs\oKB09F\destination-url.txt`; title decodes to **DRUMROLLTONYREACTS - Dorohedoro Ep 2** |

- Jar: 68 chain cookies (95 total in `runs\oKB09F\cookies-all.txt`) — hosts: rinku.me, .patreaction.com,
  biosjourney.com, echo.cararabic.com, esladvice.com, echo.infotipsnet.com, noble.ogrenciyardim.net,
  noble.resultlogin.com.bd, prime.poetryinurdu.pk, maxad.top. Header: 795 chars, 7 cookies.
- Timeline: ~2 h of reverse-engineering (Edge dead ends, then CloakBrowser), actual walk ~8 min once
  the three page types were identified. Re-run with `tools\rinku.py` should be 2–4 min.
- **Tool verification (same code path, clean profile, 2026-11-17 18:19–18:24 = 5 min 0 s):**
  `python tools\rinku.py https://rinku.me/oKB09F -OutDir runs\oKB09F\verify -Profile runs\oKB09F\verify\prof -Fresh -Dwell 18`
  → CF passed in round 1 on the first host (one click at `(204,330)`), CF again after the hop, every
  `sf-frm2`/`sf-frm2-t` submit advanced, reached
  `https://www.patreaction.com/p/stream-link.html#video=UStlVlJUNm4x…&data=xoN4LLGcU26u4nbujTmsRA4V`
  (same `data` id as the manual run → same episode). Fresh profile sees fewer hosts (26 cookies total,
  10 chain, header 653 chars) — chain size depends on how many rotating hosts the hop happens to use.

Runs: `rinku.me/GS6LB` → HAYLOANDKISS – The Apothecary Diaries 2x11 (`runs\GS6LB\`);
`rinku.me/oWGC` → DRUMROLLTONYREACTS – Dorohedoro Ep 1 (`runs\oWGC\`);
`rinku.me/oKB09F` → DRUMROLLTONYREACTS – Dorohedoro Ep 2 (`runs\oKB09F\`).

---

## 18. Faster runner + the dwell, fully mapped — `tools\fast-chain.py` (2026-11-17)

`tools\fast-chain.py` is the current linksflys runner: same chain as §12, **~11 s instead of ~14 s**,
and a whole batch costs about the same as one link.

```powershell
python tools\fast-chain.py https://blog.linksflys.com/<code>                # single, prints the 3 blocks (§14)
python tools\fast-chain.py <url> <url> <url> -Jobs 4 -OutRoot runs\batch1   # batch
# options: -OutDir, -SkipDest, -MaxHop, -Referer (auto = detect the gate host, §21), -q
```

What changed vs `fast-chain.ps1`:

| change | win |
|---|---|
| no primer GET (stage GET with the **current** gate host as `Referer` returns 200 + form; host auto-detected, §21) | ~0.6 s |
| one keep-alive `requests.Session` instead of one `curl.exe` per call | ~0.4 s (no spawn, TLS reused) |
| poll from **GET-start + 3.4 s**, back-to-back POSTs, no 350 ms sleeps | ~0.5 s/hop |
| batch: N links concurrently, every link's dwell overlaps | 4 links in 10.8 s instead of ~58 s |

Measured 2026-11-17 on this IP:

| run | time |
|---|---|
| `YCv6Phvz` single, old `fast-chain.ps1` | 13.0–14.4 s |
| `YCv6Phvz` single, `fast-chain.py` | 11.7–12.1 s |
| 4 links (`YCv6Phvz`, `ZB9G5`, `qvmoI`, `O0cYpFU`), `-Jobs 4 -SkipDest` | **10.78 s total** (2.7 s/link) |

All four batch destinations matched the known ones (`839893/…1x21`, `454504/…1x23`, `907837/…2x2`,
patreaction Ep 3) — batching does not change the chain.

### The dwell, exactly (probe5: 10 fresh pages, back-to-back POSTs)

- The timer row is created when the **stage page renders**. `POST /links/go` answers
  `{"status":"error","message":"Bad Request.","url":""}` (HTTP 200) until ~4.4–5.8 s after the GET
  *starts*; a successful POST returns `{"status":"success",…,"url":"…"}`.
- Last-fail→first-ok brackets over 10 runs: `(4.38..4.71)` ×5 and `(5.04..5.83)` ×5 — **bimodal**.
  The server stores the render time in whole seconds and flips on an integer-second boundary
  (`wait = 5 − frac(render)`), so a page rendered just before a boundary unlocks in ~4.1 s, one
  rendered just after takes ~5.0 s. Accepted-POST `Date` second − GET `Date` second was 4 or 5.
- Each failed POST costs one RTT (~0.33–0.35 s), so polling is bounded by RTT, not by sleep length.
  Polling from GET-start+3.4 never costs wall time (failed POSTs run during the wait) and catches the
  fast mode without waiting for the slow one.
- Stage 2 has the same dwell — its GET re-renders and creates a fresh token, so one link always pays
  **two** dwells. Single-link floor ≈ 2 × 4.1 s + ~1.5 s HTTP ≈ **9.7 s**.
- The dwell is per **form-token row**, not per session or per IP: a token rendered 20 s earlier still
  POSTs fine, a newer token must wait, and two concurrent sessions on one IP wait independently.
- Tokens are **not portable** across sessions: replaying a valid token from a fresh session returns
  `{"url":"/links/go"}` (not a destination), so they cannot be pre-generated offline.

### What cannot be bypassed (all tested, all negative)

| idea | result |
|---|---|
| primer warm-up / session age | no effect — the dwell restarts at every stage render |
| cookies `user_step`, `plan`, `alias` | no effect |
| GET params `?plan=8`, `?plan=1`, `?v=%`, `?step=3`, `?fast=1` | no effect |
| gate-style `Referer: https://jobs.jobsady.com/?sid=…&plan=8` | no effect |
| extra POST fields (`user_step`, `plan`) | CakePHP FormProtection: `The request has been black-holed` |
| `X-Forwarded-For` / `X-Real-IP` spoofing | no effect |
| public bypasser `github.com/Fyphost/adlinkfly_bypasser` (branch `feat/adlinkfly-bypasser`) | README: "The timer runs (the server also enforces a minimum wait via the session)"; its `--no-wait` only skips the client sleep |

The 4–5 s is a **server-side minimum per rendered page**. There is no client lever; the only wins are
(a) not wasting time around it and (b) overlapping dwells across links.

### Pitfalls found while building it

- The POST must send `Content-Type: application/x-www-form-urlencoded` **explicitly**; without it
  CakePHP answers `{"message":"CSRF token mismatch.","url":"\/links\/go",…}` (a `requests` str body
  does not set it).
- URL-encode form values with `%20`-style escaping (brackets → `%5B…%5D`), matching the PS
  `EscapeDataString` behaviour; all five fields must be replayed (§12).
- Batch output: `-OutRoot runs\batch1` writes `runs\batch1\<code>\{destination-url.txt, cookies.txt,
  cookie-header.txt, fast-chain.log}`; stdout is one JSON line per link.
- `-SkipDest` drops the final destination GET (0.4–0.5 s). Keep it for gojo2 links (that GET sets
  `PHPSESSID` and unlocks the hotlink); for patreaction it is verification only.
- Concurrency: 4 parallel sessions were fine (no 429, no Cloudflare pushback). Keep `-Jobs ≤ 8`.
- Probes live in `runs\YCv6Phvz\re\`: `probe.py`–`probe4.py` (thresholds, token age, XFF, concurrent
  sessions), `probe5.py` (the bimodal boundary table), `bench_transport.py` (requests vs curl_cffi h3).

---

## 19. srnky.com — third farm: ad-hardwired shortener (2026-11-17)

`srnky.com/<code>` runs the **shrinkearn.com** platform (adlinkfly/"Paid URL Shortener", CakePHP),
**no Cloudflare** — plain HTTP is enough. Unlike rinku/linksflys, the captcha form here carries the
destination in its own action (`d=`), so the hop can be read without a browser. On the first code
tested that destination is a **Taboola ad campaign**, not an episode.

```powershell
python runs\srnky-ar1\probe5.py     # GET page, parse form, POST -> prints d + 307 Location
```

Layout of `https://srnky.com/ar1Vk1hwI3m` (823 KB HTML, title "Health Shield"):

- Captcha page: Turnstile sitekey `0x4AAAAAABpMIvjgfpDTfgEj`; button `#cb39049e704` is `disabled`
  until the token arrives; an inline guard blocks **synthetic** clicks (`isTrusted`).
- `<form action="/b/<code>?d=<base64 destination>&s=<32-hex sig>" method="POST">` with hidden fields
  `url`, `token` (…<code>1711), `mysite=shrinkearn.com`, `c_d`, `c_t`, `ad_type=2`, `visit_token`,
  `alias`. The `d` param decodes to the destination (same value in browser and in plain HTTP).
- app_vars: `counter_value:15`, `captcha_short_anonymous:"1"`, `force_disable_adblock:"1"`.

**The captcha is not enforced.** POST the form (all fields) → **307** `Location: <base64-decoded d>`,
with or without a `cf-turnstile-response`, AJAX or not, at 0.3 s or at 17.9 s after load (dwell is
irrelevant here). The `s` signature is static per link, so the POST can be replayed.

For `ar1Vk1hwI3m` the `d` handed to **every** client is an ad:

```text
https://advertisingcamps.com/taboola1/landing/   (307 target, = base64 of d)
  -> 302 https://www.taboola.com  (403 on POST, 200 on GET)
  -> browser: https://t.co/7obS20MSSY (cloakbrowser) / google.com/url?sa=t… (edge)
  -> https://loanbixby.com/gold-loan-or-personal-loan-a-comparison-for-borrowers/
```

Same `d` on: 120 fresh renders (50 plain + 50 random `?v=` + 20 random `?x=`), 16 query variants
(`?m=1`, `?ep=6`, `?tg=1`, `?ref=tg`, `?utm_source=telegram`, …) at **both** GET and POST time,
`X-Requested-With`/`Accept: application/json`/fetch-mode POSTs, and the Google Translate proxy
egress (`srnky-com.translate.goog`). 307 target is identical every time; the `visit_token` and
`aabc_v`/`aabc_w` cookies carry only `{a, t, n}` timestamps and do not unlock anything.

**Real Edge click never submits the form.** `edge_probe2/3` (Edge via Playwright `channel="msedge"`)
click the enabled button at (632,520): the main tab stays on `https://srnky.com/ar1Vk1hwI3m` for
42–73 s, only a popunder opens, and `net.log` contains **no `POST /b/…`** — the ad scripts
(`llvpn.com/tag.min.js` zone 10766532, `dd133.com/vignette.min.js` zone 10793828, `ay267.com/ct`)
swallow the click and navigate a popup through `admediacore.com` → `broevo.com` →
`wherewindsmeetgame.com`. In CloakBrowser the tab itself did land on the ad (the form's own 307).

**The confirmed final result for this code is an episode page** (user-supplied, 2026-11-17):
`https://www.patreaction.com/p/stream-link.html?m=1#video=dFJqdXNpWkd3TzRKZktjSEdRUW9YZz09…&data=xoN4LLGcU26u4nbujTmsRA4V`,
title decodes to **DRUMROLLTONYREACTS - Dorohedoro Ep 6** (`runs\srnky-ar1\decode_ep6.py`). The page
is plain `patreaction.com` (200, 144 KB, `Server: GSE`, **no Set-Cookie**, no auth) — the episode is
not in the srnky HTML and cannot be derived from `d`, so the shortener hop is monetisation only; take
the stream URL from the post/another mirror.

Probes/artifacts: `runs\srnky-ar1\probe.py` (form parse + POST), `probe2.py` (redirect chain),
`probe3.py` (stability across UA/time), `probe4.py` (ad-chain GET), `probe5.py` (dwell + AJAX),
`probe6.py` (12 UA/bucket renders), `probe7.py` (sibling domains), `probe8.py` (24 referer/query
combos), `probe9.py` (post-ad cookies, CH, bots), `probe10.py` (`aabc_v`/`aabc_w` decode + POST with
them), `probe11.py` (alternate endpoints → 404), `probe12.py` (120 renders), `probe13.py` (16 params,
GET+POST), `probe14.py` (post-ad cookies + second visit), `probe15.py` (AJAX POST variants),
`edge_probe.py`/`edge_probe2.py`/`edge_probe3.py` (real Edge, network logs), `guardsrc.py` (inline
guard source = synthetic-click blocker only), `jar.py` (live 2-cookie jar), `decode_ep6.py`, plus
`landing2.html`, `script.min.js`, `browse\`, `browse2\`, `edge\`, `edge2\`, `edge3\`, `cookies-netscape.txt`,
`cookie-header.txt` (45-cookie ad jar).

---

## 20. Run log — 2026-12-06 speed pass (`rinku.py` 300 s → 80–180 s)

Question: the walk always succeeded but took 4–6 min of mostly sleeping. How little waiting does the
chain actually need?

| test | result |
|---|---|
| old default (`-Dwell 18`, per-run profile) | 300 s |
| probe: submit the instant a form appears | blocked (`bypass.php` after 3 step-2 submits 1 s apart) |
| probe: step 2 at 6 s, ignore countdown | blocked at the 4th submit — the countdown is server-enforced |
| probe: wait only for `#redirect-link` | 115 s, 8 gates, CF 26.7 s |
| `rinku.py -Fresh` / shared profile + one 520 host | 140 s / 176 s |
| shared profile, hostile run (quiz host + 136 s step-1 stall) | 597 s |
| shared profile after the caps, `bwna` | **78 s** |

Floor ≈ 80 s: 2–6 step-2 pages × 10–16 s server countdown plus ~5 s of Cloudflare per host. Cut:
flat 18 s/gate (8 gates ≈ 2.5 min), two 30 s CF sleeps, 150 s stuck timer → 60 s, unbounded step-1
token wait → 45 s fallback submit without it. Rules live in §16.

---

## 21. Run log — 2026-12-13 (`0u0wH` → Fate/Zero Ep 1, gate host rotated)

First linksflys run where the gate was **not** `jobs.jobsady.com`: the stage GET 302s to
`https://ffnicknamestyle.com/?sid=https://blog.linksflys.com/0u0wH&plan=8`, so an old
`Referer: https://jobs.jobsady.com/` gets a **585-byte decoy** and the tool stops with
`no go-link form` (1.7 s). The decoy is a JS redirect shim, not a gate:

```html
<script>window.location.href = "https://www.google.com/url?sa=t&source=web&rct=j&opi=89978449&url=https://ffnicknamestyle.com/&ved=…&usg=…";</script>
```

…which bounces back to `https://ffnicknamestyle.com/`. `jobs.jobsady.com` now serves the same style of
shim (435 B), so **plain HTTP never sees the gate any more** — only a browser (CloakBrowser on
`runs\_prof`) gets the real page, and it is the old plugin markup unchanged (`#verifyHuman` decoy,
`#initialButton`, `onVerify`, `doSomethingBeforeRedirect`, `#yuidea-snp`; title "ffnicknamestyle –
Powering Tomorrow Today"; saved as `runs\0u0wH\gate-browser.html`). It also sets the usual
`PHPSESSID` / `alias=https%3A%2F%2Fblog.linksflys.com%2F0u0wH` / `plan=8`.

The unlock is the same one-header rule with the **current** host:

```text
GET https://blog.linksflys.com/0u0wH   Referer: https://ffnicknamestyle.com/   -> 200, 14 940 B, #go-link
```

and the chain itself is unchanged: hop 1 → `https://blog.linksflys.com/yCzte`, hop 2 →
`https://gojo2.xyz/584242/ca-fate-zero-episode-1/?v=%` → destination GET 200 (160 912 B),
`blocked=False`, `post-password-form` (`wp-login.php?action=postpass`, pwbox-984646), post `984646`,
title "CA Fate Zero Episode 1". Full run **12.4 s** with `-OutDir runs\0u0wH` (artifacts there).

Two fixes in `tools\fast-chain.py`:

- **Gate auto-detect.** `-Referer` now defaults to `auto`: the first stage GET goes out unreferenced
  with `allow_redirects=False`; a 200-with-form is used as-is, a 302 whose `Location` matches
  `^https://([^/]+)/\?sid=` names the current gate host, and the page is refetched with
  `Referer: https://<host>/` (logged as `gate host detected: …`). `-Referer <url>` still pins one.
- **Literal-`%` destination GET.** `requests` normalises the lone `%` in `?v=%` to `?v=%25`, which the
  hotlink check rejects ("Not Allowed", 162 734 B). The destination hop now uses `http.client` with
  the path+query copied verbatim, so `?v=%` survives, and the `Set-Cookie`s of that unlocked request
  are merged into the jar (`PHPSESSID`, `pvc_visits[0]`). Verified both ways: `%25` → blocked,
  `%` → password form.

---

## 22. Run log — 2026-12-13 (Natalie Gold AoT S1 1x1–1x25, whole-season batch)

First **series-page batch** run: the user pasted a gojo2 series page and asked for one season only.

- Series page `https://gojo2.com/natalie-gold-attack-on-titan/` is a plain table of
  `1xN Mini → https://blog.linksflys.com/<code>` rows with `Password = gojo2.xyz` (the gojo2 post
  password, **not** the `gojo2.com` default of `unlock-gojo2.py`). S1 = 25 rows (`1x1`–`1x25`);
  S2/S3/S4 and two movie rows follow.
- Chain: `python tools\fast-chain.py -f runs\natalie-gold-aot-s1-links.txt -Jobs 6 -OutRoot runs\natalie-gold-aot-s1`
  → **25/25 resolved in 61 s** (12–13.6 s per link, 6 concurrent), every destination
  `https://gojo2.xyz/<id>/nt-aot-1xN/?v=%`.
- Unlock: `python tools\unlock-gojo2.py runs\natalie-gold-aot-s1 --password gojo2.xyz --jobs 6`
  → **25/25 unlocked** (`ok=True`, no password form left).
- Each unlocked post carries **two iframes**: `https://gojo8.rpmvid.com/#<code>` (JS player,
  "Loading…") and `https://abyssplayer.com/<code>` — the latter is the **direct video**
  (`Natalie Gold AOT 1xN.mp4`, e.g. `abyssplayer.com/jQG6kO8t8` → "Natalie - Attack on Titan 1x1.mp4").
  Use the abyssplayer iframe as the playable link; rpmvid is the secondary player.
- Artifacts: `runs\natalie-gold-aot-s1\<code>\{destination-url.txt, cookies.txt, cookie-header.txt,
  unlocked.html, cookies-unlocked.txt, players.json}` + `unlock.json` summary.
- Note: the series page's `3x9` row shows link text `Fyiq32A` but href `OvdDGB` (page typo) — trust the href.

---

## 23. Run log — 2026-12-13 (tii.la alias → srnky; code `rKEFWFg9tNu` is dead)

`https://tii.la/rKEFWFg9tNu` is a plain **301 → `https://srnky.com/rKEFWFg9tNu`** (no tii.la
interstitial, no Set-Cookie; the Location is stable across UA / Referer / Accept-Language).
`tii.la` serves the same shrinkearn alias homepage as `srnky.com`, and `shrinkearn.com/<code>`
301s to `srnky.com/<code>` as well, so **srnky.com is the canonical host** of that install.

The code itself is gone: `srnky.com/rKEFWFg9tNu` answers the app's 404 (`The requested address
'/rKEFWFg9tNu' was not found`, 3674 B, sets an `ab` cookie), byte-identical to a random code.
Codes are **case-sensitive** (`ar1Vk1hwI3m` → 200; `AR1VK1HWI3M` / `ar1vk1hwi3m` → 404).

Confirmed not a local/UA/geo problem:

| probe | result |
|---|---|
| session with srnky homepage cookies + full browser headers | 404 |
| CloakBrowser, headless and headed (real Turnstile-capable browser) | lands on srnky 404, title `Error` |
| `X-Requested-With: XMLHttpRequest` + `Accept: application/json` | `{"message":"404 Not Found","url":"/rKEFWFg9tNu","code":404}` |
| `POST /b/<code>` | 302 back to the 404 GET |
| `r.jina.ai` fetch and `srnky-com.translate.goog` proxy (other egress IPs) | 404 both |
| Wayback CDX | no capture of either URL |
| archive.today | CAPTCHA wall (no snapshot found) |
| aizernal.xyz resolver (third-party srnky/ShrinkEarn resolver, Turnstile) | "ShrinkEarn did not complete verification in time" |

Lesson: a `tii.la` link is just a srnky alias domain — follow its 301 and resolve the
`srnky.com/<code>` URL with §19's form probe. A deleted/expired code cannot be recovered: the
404 carries no destination, and the `d=` parameter only exists on the live captcha page.

---

## 24. Run log — 2026-12-23 (Natalie Gold AoT S2 2x1–2x12, whole-season batch, log season grouping)

Same series page as §22 (`https://gojo2.com/natalie-gold-attack-on-titan/`), **season 2 only**:
12 rows `2x1`–`2x12` on `blog.linksflys.com`, all still `Password = gojo2.xyz`.

- Series page is Cloudflare-challenged for `python requests` (403); `web_fetch` returns the plain
  HTML table (S2 had 12 rows; S3/S4/movies left alone).
- Chain: `python tools\fast-chain.py -f runs\natalie-gold-aot-s2-links.txt -Jobs 6 -OutRoot runs\natalie-gold-aot-s2`
  → **12/12 in 27 s**, destinations `https://gojo2.xyz/<id>/nt-aot-2xN/?v=%` for all but 2×6/2×7,
  which the uploader posted as `ng-aot-2x6` / `ng-aot-2x7` (post titles `NG – AOT 2×6/7`).
- Unlock: `python tools\unlock-gojo2.py runs\natalie-gold-aot-s2 --password gojo2.xyz --jobs 6 --out runs\natalie-gold-aot-s2\unlock.json`
  → **12/12 ok**. Same two iframes as §22; `abyssplayer.com/<code>` is the direct video
  (abyss `<title>`: `Natalie Gold AOT 2x1…`, `Natalie Gold Attack on Titan 2x3 (fixed).mp4`,
  `Natalie - AOT 2x10…2x12.mp4`).
- `runs\natalie-gold-aot-s2\episode-order.md` = 12-row table with the Wikipedia S2 titles
  (Beast Titan … Scream).
- `tools\make-log.py` gained season-aware grouping: `series` gets a ` S<season>` suffix
  (`nt-aot S1` / `nt-aot S2`) and a `season` field, read from the title when it says `2x1` and
  from the slug otherwise (`NT AOT 2×1` uses `×`, so the title regex misses it). `clean_title`
  now strips only a trailing site suffix, so `NG – AOT 2×6 – gojo2.xyz` no longer collapses to
  `NG`. `SERIES_ALIAS = {"ng-aot": "nt-aot"}` maps the typo slug onto the series.
- Rebuilt `log.html`: 90 links, groups now `nt-aot S1` (25) and `nt-aot S2` (12), plus the
  season-split `Hk Code Geass S1/S2` and `Nis Dark S2/S3` groups.

---

## 25. Sharing pages (ONE central GitHub Pages repo)

All shareable HTML pages go in a single repo — never a new repo per page (user asked for this
after the first one-off repo, 2026-12-23):

- Repo: `https://github.com/EatMyLunch/pages` (public, branch `main`, Pages from `/`)
- Hub: `https://eatmylunch.github.io/pages/` (root `index.html` card list)
- A page: `https://eatmylunch.github.io/pages/<slug>/` (folder with `index.html`)
- Staging clone: `runs\eatmylunch-pages\` (git remote `origin`, root `index.html`, `README.md`,
  empty `.nojekyll`). It has no local folder for the artifact itself; S2 is a copy of
  `C:\Users\Puranda\.dsh\artifacts\attack-on-titan-s2-natalie-gold.html`.

> **2026-12-26 status:** this repo was gone during the Carlie & Ange run —
> `gh api repos/EatMyLunch/pages` and the Hub URL both returned 404, and it was not in
> `gh repo list EatMyLunch`. No replacement repo was created; the §34 page stays local.
> Re-check before following the setup below.
- S2 page: slug `aot-s2-reaction-links` → `https://eatmylunch.github.io/pages/aot-s2-reaction-links/`.
- S3 page: slug `aot-s3-reaction-links` → `https://eatmylunch.github.io/pages/aot-s3-reaction-links/`
  (separate page built from the S2 template, hub card above S2, 2026-12-23, commit `ee1d3f3`).
- S4 page: slug `aot-s4-reaction-links` → `https://eatmylunch.github.io/pages/aot-s4-reaction-links/`
  (first 10 episodes 4×1–4×10; summaries + inline player, 2026-12-24, commit `9de85e3`).
- The old one-off repo `EatMyLunch/aot-s2-reaction-links` now only holds a meta-refresh redirect
  to the central URL (old URL `https://eatmylunch.github.io/aot-s2-reaction-links/` still works
  and lands on the S2 page). `gh repo delete` is blocked — the gh token lacks the `delete_repo`
  scope (`gh auth refresh -h github.com -s delete_repo`, or web Settings → Danger Zone).

Adding a page (no repo/Pages setup needed):

1. Put the page at `runs\eatmylunch-pages\<slug>\index.html` (self-contained HTML; `.nojekyll` is set).
2. Add a `<li><a class="card" href="<slug>/">…</a></li>` card to the root `index.html`.
3. In `runs\eatmylunch-pages\`: `git add -A`, `git commit -m "..."`, `git push` — Pages rebuilds in ~15–20 s.
4. Verify `https://eatmylunch.github.io/pages/` and `.../<slug>/` return 200 and the hub card
   click-through works (headless CloakBrowser script, `runs\_check_hub_pages.py` pattern).

Setup notes (done once, 2026-12-23): `gh repo create EatMyLunch/pages --public --source . --remote origin --push`;
enable Pages with `gh api -X POST repos/EatMyLunch/pages/pages --input payload.json` (payload
`{"source":{"branch":"main","path":"/"}}`). **Repo name `pages` collides with the Pages API
sub-resource**: repo endpoint is `repos/EatMyLunch/pages`, Pages endpoint is
`repos/EatMyLunch/pages/pages` — the wrong path gives a 404 `Not Found`. Poll
`gh api repos/EatMyLunch/pages/pages --jq .status` until `built`, then check the URLs return 200
with content hashes equal to the local files. PowerShell 5.1 `gh api --jq` with `\(...)`/double
quotes breaks — use simple filters. `gh repo create` prints progress to stderr (shows red) but
still succeeds. The GitHub account `EatMyLunch` is already signed in in Edge and the `gh` CLI
(scopes gist, read:org, repo, workflow).

There are no S3 credentials on this machine. The `dsh-artifact-uploader` plugin's
`artifact_s3_upload` / `artifact_release_publish` tools need S3 env vars / a release config and do
not apply to a plain page; `artifact_share_file` is local-only (no URL).

---

## 26. Run log — 2026-12-23 (Natalie Gold AoT S3 3x1–3x22, whole-season batch, absolute-episode slugs, shared page)

Same series page (`https://gojo2.com/natalie-gold-attack-on-titan/`), **season 3 only**: 22 rows
`3x1`–`3x22` (3x11–3x22 are labelled `3xN - Mini` on the page; the 3x9 row's link text reads
`Fyiq32A` but its href — and the resolved post — is `OvdDGB`; always trust the href). Password
`gojo2.xyz`.

- Chain: `python tools\fast-chain.py -f runs\natalie-gold-aot-s3-links.txt -Jobs 6 -OutRoot runs\natalie-gold-aot-s3`
  → **22/22**, log `runs\natalie-gold-aot-s3-batch.log`. PowerShell's `2>&1 | Tee-Object` wrapper
  reports exit code 1 with `NativeCommandError` for the stderr progress lines even when all 22 JSON
  lines say done — check the JSON lines, not the exit code.
- Unlock: `python tools\unlock-gojo2.py runs\natalie-gold-aot-s3 --password gojo2.xyz --jobs 6 --out runs\natalie-gold-aot-s3\unlock.json`
  → **22/22 ok**. Destinations `https://gojo2.xyz/<id>/nt-aot-3xN/?v=%` except:
  - 3×6 → `nt-aot-3x6`, post title `NT AOT 3×6 V2`;
  - 3×13 → `nt-aot-ep-50`, title `NT AOT Ep 50`;
  - 3×14 → `nt-aot-ep-51`, title `NT AOT Ep 51` (overall episode numbering: 50/51 = S3E13/E14).
  Their abyssplayer `<title>`s read `Natalie Gold AOT 3x3.mp4` / `Natalie Gold AOT 3x4.mp4`
  (same names as 3×3/3×4) but the durations differ (3x3 22:52 vs ep50 25:51; 3x4 23:20 vs
  ep51 23:22), so they are different videos — an uploader filename typo, not a duplicate. The
  mapping follows the gojo2 series-page row order (Wikipedia S3 titles).
- `runs\natalie-gold-aot-s3\episode-order.md` = 22-row table (`runs\_write_s3_episode_order.py`).
- `tools\make-log.py`: added `ABSOLUTE_EPISODE = {"nt-aot-ep-50": (3, 13), "nt-aot-ep-51": (3, 14)}`
  because `NT AOT Ep 50` yields series `NT AOT`, ep 50, no season and the slug has no `NxM`.
  In `scan()` after `season = ...`: `fixed = ABSOLUTE_EPISODE.get(slug); if fixed: season, ep = fixed; series = slug.rsplit("-ep-", 1)[0]`.
- Rebuilt `log.html`: **112 links**, groups `nt-aot S1` 25, `nt-aot S2` 12, `nt-aot S3` 22
  (11 groups total). `runs\_check-log.py` → cards 112, stat `112 links · 11 series`, search
  `fate zero` → 22 cards, js errors [].
- Headless probe of abyssplayer pages: top-level navigation bounces to abyss.to (use the iframe
  probe `runs\_probe_abyss_iframe.py` / `_probe_abyss_all.py`; a `http://localhost/...` host page
  with the abyss URL in an iframe is accepted and `<video>.duration` is readable). All 22 distinct
  (7/15/19 timed out once, 640×360 or 854×480).
- New separate page (not inside the S2 page): `runs\eatmylunch-pages\aot-s3-reaction-links\index.html`
  built from the S2 page by `runs\_build_s3_page.py` (22 rows, footer note about Ep 50/51 titles),
  hub card added above S2, commit `ee1d3f3` pushed → `https://eatmylunch.github.io/pages/aot-s3-reaction-links/`
  live (200, 22 rows, 22 play, 22 gojo). Live check `runs\_check_s3_live.py` → hub cards 2 (S3
  first), click-through works, S2 still 12 rows, mobile hscroll false, js errors [].
- Local check `runs\_check_s3_page_local.py` → 22 rows, copy button says `22 links copied`,
  desktop/mobile screenshots `runs\artifact-s3-desktop.png` / `runs\artifact-s3-mobile.png`.

---

## 27. Short episode summaries on the AoT S2/S3 pages (2026-12-23)

User asked to add a small summary per episode to both the S2 and S3 pages. Source is the
Wikipedia episode lists (`Attack_on_Titan_season_2` / `_season_3`); the wikitext was fetched via
the MediaWiki API (`action=parse&prop=wikitext&formatversion=2`) into `runs\_wiki_s2.txt` /
`runs\_wiki_s3.txt`, parsed to `runs\_wiki_summaries.json` (raw) and cleaned to
`runs\_wiki_summaries_clean.json` (`_fetch_wiki_wikitext.py`, `_parse_wiki_summaries.py`,
`_clean_wiki_summaries.py`).

- A background workflow (`aot-s2-s3-episode-summaries`, 4 parallel agents) condensed the cleaned
  Wikipedia plot text into 1–2 sentence, 22–38 word, present-tense summaries →
  `runs\_episode_summaries_short.json` (keys "2"/"3" → n → text). It only uses source facts.
- `runs\_apply_episode_summaries.py` applies them to both pages and is **idempotent** (strips old
  `tr.syn` rows, credit line and CSS before re-inserting). It inserts after each episode row:
  `<tr class="syn"><td colspan="4">…</td></tr>`, adds CSS
  `tr.syn td { border-top: 0; padding-top: 0; padding-bottom: .85rem; color: var(--muted); font-size: .88rem; line-height: 1.5; }`
  and a mobile override (`tr.syn { border-top: 0; padding: 0; }` /
  `tr.syn td { padding: 0 0 .25rem; font-size: .9rem; line-height: 1.5; }`), plus a footer credit
  `Episode summaries adapted from Wikipedia’s season N episode list (CC BY-SA 4.0).` It also
  updates both hub card descriptions to mention “short episode summaries”.
- Commit `b4554af` pushed. Live verified with `runs\_check_summaries_live.py`: hub 3599 B, S2
  15568 B (12 syn rows), S3 22566 B (22 syn rows); live bytes == local bytes; 22/22 and 12/12
  links intact, mobile hscroll false, js errors []. Local check `runs\_check_summaries_local.py`
  (desktop/mobile screenshots `runs\summary-s2-desktop.png`, `summary-s2-mobile.png`,
  `summary-s3-desktop.png`, `summary-s3-mobile.png`).
- ⚠ Re-running `runs\_build_s3_page.py` regenerates the S3 page from the S2 template and drops the
  summaries — run `python -X utf8 runs\_apply_episode_summaries.py` again after it (same if the
  S2/S3 page HTML is rebuilt some other way). The script also updates the hub descriptions.

---

## 28. The first gojo2 player (`gojo8.rpmvid.com`) is dead — not a cookie problem (2026-12-23)

Each unlocked gojo2 post embeds two players: `https://gojo8.rpmvid.com/#<code>` (first) and
`https://abyssplayer.com/<code>` (second, direct video). The first one shows
**"The system is under maintenance. Please try again later."** for every AoT episode.

- `https://gojo8.rpmvid.com/` is a 4.5 KB page whose JS reads `location.hash` as `file1` and calls
  `GET /api/public/resolve?file1=<code>&host=gojo8.rpmvid.com`. On a non-OK response (or missing
  `url`) it shows a Play button; clicking that button calls `showMaintenance()` — the handler is
  literally `play.addEventListener('click', showMaintenance)`.
- Probed all 59 rpmvid codes (S1 25, S2 12, S3 22): every call returns
  `404 {"ok":false,"error":"not found"}`. Same with/without `Referer`, `X-Forwarded-Host`,
  `host=` — so it is a dead code lookup on their side, not a request-shape issue.
- Cookies are irrelevant: the iframe is on `gojo8.rpmvid.com` (gojo2.xyz cookies are not sent
  cross-site), and the code is in the URL fragment (never sent to the server) — the JS resolves
  it via the API. No login/password cookie changes the 404.
- The abyssplayer iframe (`https://abyssplayer.com/<code>`) still returns 200 with the video
  title. Use the page's **Direct play** column; the gojo2 destination link is fine (the post
  loads), only its first embedded player is broken.

---

## 29. Why the abyssplayer embed feels slow (2026-12-23)

The user asked why abyssplayer lags on a 20 Mbps line (VPN? embed?). Measured from this machine:

- Line: speed.cloudflare.com 25 MB download = 19.2 Mbps (the plan's full 20). Wi-Fi link 130 Mbps.
  Cloudflare WARP is installed but `warp-cli status` = Disconnected; ProxyEnable = 0. So no VPN
  was active during the test.
- Video host: `https://<rand>.sssrr.org/sora/110250210/<b64>` answers **302** to a random
  `https://<words>.trycloudflare.com/...` quick-tunnel host (a different random host on every
  request). TTFB 0.95-1.66 s. 2 MB range samples: 6.7-9.4 Mbps; a 10 MB range: 15 Mbps avg
  (20 Mbps after the first byte). File: 110,250,210 B / 1724.27 s / 640x360 -> 0.51 Mbps avg.
- Player behaviour (CloakBrowser, iframe on localhost, 60 s play): 0 stalls, 0 dropped frames,
  buffer 0 -> 130 s. Buffer grows in ~32.8 s jumps (19 -> 64.7 -> 97.5 -> 130.3) and it fetches
  huge range requests (206 bytes 0-110250209, then 851968-110250209).
- Top-level `https://abyssplayer.com/<code>` bounces to `https://abyss.to` (the page's JS checks
  `top.location == self.location` and redirects unless the host is abyss.to/localhost). So the
  "Direct play" link only works **embedded** in an iframe; playing on the gojo2 post page works
  because there it is an iframe. Opening it in a new tab does not play.
- Conclusion: not the 20 Mbps line, not VPN, not gojo2's page (6 scripts, 2 iframes). It is the
  free host: random trycloudflare quick tunnels + the player's chunked buffer. Workarounds:
  wait 30-60 s after pressing play to build buffer, reload to get another random host, keep WARP
  off. Source is only 360p.
- Probes: `runs\_probe_abyss_network.py`, `runs\_probe_abyss_play.py`,
  `runs\_probe_abyss_play60.py`, screenshot `runs\_probe_net_2x1.png`.

---

## 30. Inline player on the AoT S2/S3 pages (2026-12-23)

The user asked for an inline player after seeing that the abyssplayer "Direct play" links bounce to
abyss.to. Both pages now have a **Watch here** column with a `▶ Play here` button that opens a
`<dialog id="player">` modal holding `<iframe id="player-frame">` pointed at the episode's
`https://abyssplayer.com/<code>` URL.

- `runs\_apply_inline_player.py` is the idempotent applier (S2 + S3 + hub card descriptions). It
  rewrites each row's play cell to
  `<td class="u watch" data-label="Watch here"><a class="u play" href="…" aria-label="Play episode N: NAME">▶ Play here</a></td>`
  (href unchanged, so "Copy direct links" still copies the 12 / 22 abyssplayer URLs), adds the
  dialog CSS/markup/JS, and changes the lede to "Press Play here to watch inside this page…".
- JS: click on `a.u.play` -> `openPlayer(a)` (title "Episode 01 — Beast Titan", `iframe.src = a.href`,
  `showModal()`); the `close` event clears `iframe.src` to `about:blank`; Close button, Escape and a
  backdrop click all close it. `a.u.gojo` links keep the old window.open/copy behaviour.
- CSS: `dialog.player { width: min(1100px, 94vw); max-height: 94vh; }`,
  `.player-frame { aspect-ratio: 16 / 9; }`, `td.u.watch { min-width: 8rem; }`, `.play` is a small
  button. On phones the dialog is 394.8 px wide at 420 px viewport and the page has no h-scroll.
- Commit `3de0cd2` "Add inline abyssplayer player to the S2 and S3 pages" on EatMyLunch/pages.
  Live (23:51 UTC+7): S2 18587 B, S3 25922 B, hub 3597 B. `runs\_check_inline_live.py`: S2 12 /
  S3 22 play links; click opens the dialog with the right iframe; video loads (S2 1724.27 s
  640x360, S3 1572.95 s 854x480); `video.muted = true; video.play()` starts; buffer grows after
  4 s; close button/backdrop/Escape work; mobile no h-scroll; js errors [].
- Local check `runs\_check_inline_local.py`; screenshots `runs\inline-s2-open.png`,
  `runs\inline-s2-mobile.png`, `runs\inline-s3-open.png`, `runs\inline-s3-mobile.png`,
  `runs\inline-s2-live-open.png`, `runs\inline-s2-live-mobile.png`, plus the page shots
  `runs\inline-s2-page-desktop.png`, `runs\inline-s2-page-mobile.png`.
- Gotcha: never put the raw abyssplayer URL in a normal link / top-level tab — it redirects to
  abyss.to (see §29). It only plays embedded. Hub card descriptions now say "an inline player"
  instead of "direct-play links"; re-running `_apply_episode_summaries.py` resets that wording, so
  run `_apply_inline_player.py` again after it (it is idempotent).

---

## 31. Attack on Titan S4 — first 10 episodes (2026-12-24)

User: "now do season 4 pls..." then "only first 10 episodeds for season 4". The series page lists
28 S4 rows; only 4×1–4×10 were done and published.

- Links saved in `runs\natalie-gold-aot-s4-links.txt`. `fast-chain.py -f ... -Jobs 6` → 10/10 in
  29.90 s; unlock 10/10, two iframes each. All destination slugs are `nt-attack-on-titan-4xN` →
  `https://gojo2.xyz/<id>/nt-attack-on-titan-4xN/?v=%`; post titles "NT Attack on Titan 4×N – gojo2.xyz".
- `tools\make-log.py`: `SERIES_ALIAS = {"ng-aot": "nt-aot", "nt-attack-on-titan": "nt-aot"}` — the
  `nt-attack-on-titan` slugs need this alias to fold into the existing `nt-aot` series. Rebuilt log:
  122 links, S4 = 10 (S1 25, S2 12, S3 22).
- Wikipedia titles: 1 The Other Side of the Sea, 2 Midnight Train, 3 The Door of Hope, 4 From One
  Hand to Another, 5 Declaration of War, 6 The War Hammer Titan, 7 Assault, 8 Assassin's Bullet,
  9 Brave Volunteers, 10 A Sound Argument. `runs\_write_s4_episode_order.py` →
  `runs\natalie-gold-aot-s4\episode-order.md` (notes "Only the first ten episodes…").
- Summaries: S4 wikitext → `runs\_wiki_s4.txt`, cleaned `runs\_wiki_s4_clean.json`;
  `runs\_s4_short_summaries.py` appended `"4"` to `runs\_episode_summaries_short.json` (10 summaries,
  23–38 words, 2 sentences each).
- Page: `runs\_build_s4_page.py` clones the final S3 page (summaries + inline player) →
  `runs\eatmylunch-pages\aot-s4-reaction-links\index.html`. `runs\_add_s4_hub.py` adds the hub card
  (first) and README row. Commit `9de85e3` → live at
  `https://eatmylunch.github.io/pages/aot-s4-reaction-links/` (200, 17501 B, 24 Dec 20:18 UTC+7).
- `runs\_check_s4_live.py` passed: 10 episode rows / 10 summaries / 10 play / 10 gojo; dialog
  "Episode 01 — The Other Side of the Sea" loads abyssplayer `WgRiPU59r`, video 1535.2 s 854×480,
  plays; close clears iframe; 420 px viewport has no h-scroll, dialog 394.8 px; Escape closes;
  js errors []; hub shows S4, S3, S2; S2/S3 regression 200. Screenshot `runs\inline-s4-live-open.png`.
- Ids (ep: gojo id / linksflys code / abyss code): 1 `632306`/`Rj9i`/`WgRiPU59r`;
  2 `939590`/`hl3V8tFJ`/`O3ZzxXV9F`; 3 `938769`/`055N`/`TzRU3yK2Z`; 4 `574507`/`h2Mc`/`st1Sz_aBy`;
  5 `227612`/`Xaq2o9`/`CJbekuoq7`; 6 `575783`/`pdlhx4Jm`/`MgOavtKjU`; 7 `683754`/`SX0YW5k`/`5ZR40yCaM`;
  8 `494005`/`e9iE`/`U_NanGxQz`; 9 `481194`/`UdeIO0`/`XsHy7mWk8`; 10 `860597`/`EepW`/`mqYm0ZAS_`.

---

## 32. Run log — 2026-12-26 (`CAsUdK` → HK Code Geass 2×10)

- Input `https://blog.linksflys.com/CAsUdK`; `tools\fast-chain.py` resolved it in **11.47 s**.
  Gate host auto-detected as `ffnicknamestyle.com`; hop 1 was `https://blog.linksflys.com/YZR1iZ`;
  destination `https://gojo2.xyz/356913/hk-code-geass-2x10/?v=%` (post `989000`, title
  "HK Code Geass 2×10"). Destination GET 200, `blocked=False`, `passwordForm=True`.
  Artifacts: `runs\CAsUdK\`.
- Environment note: `python` on PATH was the unusable Microsoft Store alias. The working
  interpreter was `C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`;
  installed `requests` into it with pip before running the resolver.

---

## 33. Run log — 2026-12-26 (`Carlie Ange Erased`, episode 1 only)

- Series page `https://gojo2.com/carlie-ange-erased/` lists episode 1 at
  `https://blog.linksflys.com/4f1w` with `Password = gojo2.com`; later episodes were skipped.
- `fast-chain.py` took **13.09 s** (gate `ffnicknamestyle.com`; hop 1 `GedFHs`) → destination
  `https://gojo2.xyz/342483/ca-erased-episode-1/?v=%` (post `988830`, title
  "CA Erased Episode 1"). `unlock-gojo2.py runs\4f1w --password gojo2.com` → `ok=True`.
  Artifacts: `runs\4f1w\` (`unlocked.html`, `cookies-unlocked.txt`, `players.json`).
- This post's two embeds are Rumble and Abyss, not gojo8. The first iframe is
  `https://rumble.com/embed/v7ggwrc/?pub=4qaiag` and currently shows "Premium Only Content".
  The free second player is `https://abyssplayer.com/FQ3etdHP_`, which returns 200 with the video
  title "Carlie and Ange Erased Episode 1.mp4" (use it embedded, as in §29).

---

## 34. Run log — 2026-12-26/27 (`Carlie & Ange Erased` 1–12, WP slug lookup, local watch-along page)

The series page `https://gojo2.com/carlie-ange-erased/` lists linksflys codes only for episodes
1–4; the 5–12 rows just point at Discord/Telegram. A Telegram channel search
(`https://t.me/s/dmex2?q=Carlie%20Ange%20Erased`) surfaced rinku codes for 5–12, but those gates
never passed Cloudflare in this session. The reliable route was the gojo2 WordPress REST API.

- **This is a reusable gojo2 pattern, not a Carlie & Ange trick.** Any time a series page exposes
  only some episode links (or points at Discord/Telegram), inspect a visible post URL to learn the
  shared slug shape, then query the missing episode numbers by exact `slug` before assuming they
  are unavailable. Usually it is `<series>-episode-<n>`, but derive the prefix from that series'
  real posts rather than assuming it. An empty `?search=` proves nothing. The API gives metadata,
  not unlocked content — you still need the series password.

- **Slug-shape cross-check — Natalie Gold AOT (69/69 on 2026-12-27).** A single naive
  `nt-aot-{season}x{n}` guess only finds 55/69: S2 2×6–2×7 are `ng-aot-2x6` / `ng-aot-2x7`;
  S3 3×13–3×14 are `nt-aot-ep-50` / `nt-aot-ep-51`; all ten S4 posts are
  `nt-attack-on-titan-4x{n}` (and `nt-aot-4x{n}` returns nothing). With the S4 prefix fixed,
  65/69; adding the four exceptions gives 69/69. The numeric path segment is a separate permalink
  prefix (e.g. post 968789 → `/951608/nt-aot-1x1/`), not the WP post ID and not guessable — use
  the `link` returned by the API.

- **New: exact-slug lookup skips the safelink gate.** `GET
  https://gojo2.xyz/wp-json/wp/v2/posts?slug=<slug>&_fields=id,slug,link,title` with a plain
  `User-Agent: Mozilla/5.0` returns the post id + permalink even while the page is
  password-protected. The REST `?search=erased` returned zero episode posts, so an empty search
  does NOT mean the post is missing. A full Chrome UA with a larger `_fields` list got a
  Hostinger hcdn `403 Checking your browser`; keep the UA plain and `_fields` minimal. The
  permalink plus `?v=%` is the destination; run `unlock-gojo2.py` with password `gojo2.com` as
  usual. Helper: `tools\wp-slug.py`:

  ```powershell
  python tools\wp-slug.py --pattern "ca-erased-episode-{n}" --start 1 --end 12 --out runs\_carlie-ange-erased\wp-episode-posts.json
  python tools\wp-slug.py ca-erased-episode-5
  ```

  It accepts a slug, a gojo2 post URL, or `--pattern` + `--end`; it writes JSON when `--out` is
  given and exits nonzero if a slug is missing. Tested 12/12 against the recorded post ids.

- **Resolved posts (all unlocked, password `gojo2.com`).** Artifacts per post are in its
  `runs\<code>\` folder (`destination-url.txt`, `unlocked.html`, `cookies-unlocked.txt`,
  `players.json`). The full metadata/build record is in `runs\_carlie-ange-erased\`.

  | ep | run folder | post id | destination |
  |---:|---|---:|---|
  | 1 | `4f1w` | 988830 | `https://gojo2.xyz/342483/ca-erased-episode-1/?v=%` |
  | 2 | `l8DUwYcP` | 988834 | `https://gojo2.xyz/839015/ca-erased-episode-2/?v=%` |
  | 3 | `4eIldB` | 988988 | `https://gojo2.xyz/497729/ca-erased-episode-3/?v=%` |
  | 4 | `dnsrI` | 988989 | `https://gojo2.xyz/565447/ca-erased-episode-4/?v=%` |
  | 5 | `riFI9z2Z` | 989367 | `https://gojo2.xyz/516101/ca-erased-episode-5/?v=%` |
  | 6 | `cHmUi` | 989368 | `https://gojo2.xyz/656774/ca-erased-episode-6/?v=%` |
  | 7 | `X6SM` | 989455 | `https://gojo2.xyz/294435/ca-erased-episode-7/?v=%` |
  | 8 | `wgGVR` | 989456 | `https://gojo2.xyz/492123/ca-erased-episode-8/?v=%` |
  | 9 | `1koKdli` | 989637 | `https://gojo2.xyz/839948/ca-erased-episode-9/?v=%` |
  | 10 | `qqAEAMA` | 989638 | `https://gojo2.xyz/885227/ca-erased-episode-10/?v=%` |
  | 11 | `IqDs5` | 989856 | `https://gojo2.xyz/514072/ca-erased-episode-11/?v=%` |
  | 12 | `qODEri` | 989857 | `https://gojo2.xyz/911920/ca-erased-episode-12/?v=%` |

- **Players:** every `players.json` has Rumble + Abyss iframes. Use the
  `https://abyssplayer.com/<code>` one (the Rumble embed is the Premium Only Content surface).
  `runs\_carlie-ange-erased\abyss-check.json` records HTTP 200 and the episode-matched title for
  all 12 Abyss players.

- **Artifact:** `runs\_carlie-ange-erased\erased-watch-along.html`, 516,659 bytes — a
  self-contained 12-episode “ERASED watch-along” page (poster, synopsis, episode cards, genre /
  episode filters, next-unwatched CTA, inline Abyss dialog, prev/next, watched checkboxes,
  keyboard/backdrop close, responsive 320–1920, `localStorage` progress). It embeds three woff2
  fonts, poster and banner art; only the Abyss iframe loads from the network, and only when the
  dialog opens. Built by `runs\_carlie-ange-erased\build_page.py` from `page-template.html`,
  `page.css`, `page.js`, `episode-page-meta.json`, `anime-metadata.json` (AniList 21234) and
  `players.json`. The old banner’s giant wordmark is behind the copy on narrow screens; the page
  now uses `closing-art.jpg` (a 750×600 right-hand crop of the banner). Do not regress that.

- **QA (all on the final 516,659-byte build):** `qa_page.py` passed behavior, dialog, filters,
  320–1920 overflow and console/page-error checks (`qa-report.json`, status `pass`);
  `qa_embeds.py` loaded all 12 Abyss embeds in the real dialog with HTTP 200, matching frame
  title and video element (`qa-embeds-report.json`); `qa_file_url.py` passed a `file://` load
  with localStorage persistence and iframe open (`qa-file-report.json`, status `pass`). The
  page is at `runs\_carlie-ange-erased\erased-watch-along.html`; the central Pages repo was
  missing (§25 status), so it was left local.
