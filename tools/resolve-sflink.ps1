<#
  resolve-sflink.ps1 - walk a rinku.me / sflink safelink chain to its final destination.

  The chain (observed 2026-11-17, rinku.me/GS6LB):
    rinku.me/<code> -> Cloudflare "Just a moment..." gate (/backup/w/?get=...)
      -> WordPress "sflink" article steps (each: wait N s, POST hidden form)
      -> second rinku short -> Cloudflare again -> more steps
      -> https://www.patreaction.com/p/stream-link.html#video=<token>&title=<b64>&...
         and the real media is https://host.patreaction.com/stream.m3u8?token=<token>&quality=auto

  Unlike linksflys (tools\fast-chain.ps1, pure HTTP), this farm sits behind a Cloudflare
  *interactive* Turnstile challenge: curl/curl_cffi cannot pass it even with the browser's
  cf_clearance cookie (verified: 403 "Just a moment..." with curl_cffi chrome impersonation).
  So this script drives the already-running Edge over CDP: it clicks the CF checkbox with a
  trusted mouse event, then submits the sflink form the moment the page's countdown allows it.
  No button clicks (the pages have a click-guard that punishes automation).

  Usage:
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\resolve-sflink.ps1 `
      -Url 'https://rinku.me/<code>' [-Port 9336] [-OutDir <dir>]

  Prints title, destination, HLS URL, full Netscape jar, Cookie: header, usage lines.
#>
param(
  [Parameter(Mandatory = $true)][string]$Url,
  [int]$Port = 9336,
  [string]$EdgeProfile = 'C:\Users\Puranda\AppData\Local\BrowserSkill\edge-profile-rinku',
  [string]$OutDir,
  [int]$MaxRounds = 250,
  [int]$Cx = 396,
  [int]$Cy = 348,
  # Cloudflare checkbox position differs per gate template; all points are tried in one round.
  [int[]]$CfX = @(396, 320, 370),
  [int[]]$CfY = @(348, 275, 300),
  [switch]$NoLaunch
)
$ErrorActionPreference = 'Continue'
$tools = Split-Path -Parent $MyInvocation.MyCommand.Path
$fe = Join-Path $tools 'cdp-eval.ps1'
$fc = Join-Path $tools 'cdp-call.ps1'

function EvalJs([string]$expr) {
  $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($expr))
  $raw = powershell.exe -NoProfile -ExecutionPolicy Bypass -File $fe -WsUrl $script:Ws -ExpressionB64 $b64
  if ($null -eq $raw) { return $null }
  $raw = ($raw | Out-String).Trim()
  if ($raw.StartsWith('"')) { try { return ($raw | ConvertFrom-Json) } catch { return $raw } }
  return $raw
}
function Cdp([string]$method, [hashtable]$p, [string]$ws = '') {
  $target = if ($ws) { $ws } else { $script:Ws }
  $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($p | ConvertTo-Json -Compress)))
  return (powershell.exe -NoProfile -ExecutionPolicy Bypass -File $fc -WsUrl $target -Method $method -ParamsB64 $b64 | Out-String)
}

# ---------- 1. browser ----------
$ver = $null
try { $ver = Invoke-RestMethod "http://127.0.0.1:$Port/json/version" -TimeoutSec 3 } catch { }
if (-not $ver) {
  if ($NoLaunch) { throw "No browser with CDP on port $Port" }
  $edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
  Start-Process $edge -ArgumentList @(
    "--user-data-dir=$EdgeProfile", "--remote-debugging-port=$Port", '--no-first-run',
    '--no-default-browser-check', '--disable-sync', '--window-size=1680,900',
    '--disable-blink-features=AutomationControlled', $Url
  ) | Out-Null
  for ($i = 0; $i -lt 25; $i++) {
    Start-Sleep -Seconds 1
    try { $ver = Invoke-RestMethod "http://127.0.0.1:$Port/json/version" -TimeoutSec 3; break } catch { }
  }
  if (-not $ver) { throw "Edge did not open CDP on port $Port" }
}

$list = Invoke-RestMethod "http://127.0.0.1:$Port/json/list"
$page = $list | Where-Object { $_.type -eq 'page' } | Select-Object -First 1
if (-not $page) { throw 'No page target' }
$script:Ws = $page.webSocketDebuggerUrl
Write-Output "page target: $($page.url)"

$cur = EvalJs 'location.href'
if ($cur -ne $Url) {
  Write-Output "navigate -> $Url"
  Cdp 'Page.navigate' @{ url = $Url } | Out-Null
  Start-Sleep -Seconds 4
}

$stateJs = @'
(function(){
try{document.hasFocus=function(){return true;};}catch(e){}
var cE=document.getElementById('count');if(cE&&/preparing/i.test(cE.innerText||'')){return JSON.stringify({kind:'wait-prep'});}
var u=location.href||"", t=document.title||"";
var f=document.querySelector('form[id^="sf-frm2"]');
var vis=!!(f && f.getClientRects().length>0);
var cf=/just a moment|attention required/i.test(t) && /challenge|cdn-cgi|\/backup\/w\//.test(u);
var prep=/preparing your content/i.test(document.body?document.body.innerText:"");
var c=document.getElementById("count");
var cnt=(c?c.innerText:"")||"";
var rl=document.getElementById("redirect-link");
var rlDisp=rl?getComputedStyle(rl).display:"";
var rlDone=!rl || rlDisp==="none";
var n=(cnt.match(/^(\d+)s/)||[])[1];
var counting=!!n && (+n) > 1;
var ready=vis && rlDone && !counting && !prep && !/preparing/i.test(cnt);
var body=(document.body?document.body.innerText:"").replace(/\s+/g," ").slice(0,160);
var bypass=/bypass\.php/i.test(u);
var sb=[].slice.call(document.querySelectorAll('button')).filter(function(b){return /^Step\s*\d+\/\d+$/i.test((b.textContent||'').trim()) && b.getClientRects().length})[0];
var step=sb?sb.textContent.trim():'';
var b1=document.getElementById('sf-go-btn'), b2=document.getElementById('sf-go-btn2'), lk=document.getElementById('sf-lock');
var lockVis=!!(lk && lk.getClientRects().length && getComputedStyle(lk).display!=='none');
var b2l=b2?(b2.textContent||'').trim():'';
if (/^\d+\s*s/i.test(b2l)) { ready=false; }
var ov=document.getElementById('overlay');
var ovVis=!!(ov && getComputedStyle(ov).display!=='none' && ov.getClientRects().length);
var tw=document.querySelector('.cf-turnstile');
var ti=document.querySelector('input[name="cf-turnstile-response"]');
var tok=ti?ti.value.length:0;
var cap=null;
if (vis && tw && tok===0) {
  var tr=tw.getBoundingClientRect();
  if (tr.width>0) cap={x:Math.round(tr.x+30),y:Math.round(tr.y+36),mx:Math.round(tr.x+tr.width/2),my:Math.round(tr.y+tr.height/2)};
  ready=false;
}
var patreaction=/^https?:\/\/([^\/]*\.)?patreaction\.com/i.test(u);
var gojo=/^https?:\/\/([^\/]*\.)?gojo2\.xyz/i.test(u);
return JSON.stringify({prep:prep,u:u,t:t,ready:ready,cf:cf,cnt:cnt,rl:rlDisp,vis:vis,body:body,bypass:bypass,step:step,lockv:lockVis,b2:b2l,tok:tok,ov:ovVis,cap:cap,patreaction:patreaction,gojo:gojo,rs:document.readyState});
})()
'@
$actJs = @'
(function(){
try{document.hasFocus=function(){return true;};}catch(e){}
var cE=document.getElementById('count');if(cE&&/preparing/i.test(cE.innerText||'')){return JSON.stringify({kind:'wait-prep'});}
var fcd=document.querySelector('.fc-monetization-dialog-container');
if (fcd && getComputedStyle(fcd).display!=='none') { fcd.style.setProperty('display','none','important'); return JSON.stringify({kind:'fcdialog'}); }
var ov=document.getElementById('overlay');
if (ov && getComputedStyle(ov).display!=='none' && ov.getClientRects().length) { ov.click(); return JSON.stringify({kind:'overlay'}); }
var f=[].slice.call(document.querySelectorAll('form[id^="sf-frm2"]')).filter(function(x){return x.getClientRects().length>0;})[0];
var ti=document.querySelector('input[name="cf-turnstile-response"]');
if (f && ti && !ti.value) { return JSON.stringify({kind:'need-captcha'}); }
var rl=document.getElementById('redirect-link');
if (rl && getComputedStyle(rl).display !== 'none') { return JSON.stringify({kind:'wait-rl'}); }
var b1=document.getElementById('sf-go-btn'), b2=document.getElementById('sf-go-btn2'), lk=document.getElementById('sf-lock');
// the "Next ->" button shows "4s" while its countdown runs; submitting then gets bypass.php
if (b2 && /^\d+\s*s/i.test((b2.textContent||'').trim())) { return JSON.stringify({kind:'wait-count',txt:(b2.textContent||'').trim()}); }
var lockVis=!!(lk && lk.getClientRects().length && getComputedStyle(lk).display !== 'none');
if (f && lockVis && b1 && b1.getClientRects().length) { b1.click(); return JSON.stringify({kind:'btn1'}); }
if (f && b2 && b2.getClientRects().length && /^Next/i.test((b2.textContent||'').trim())) { b2.click(); return JSON.stringify({kind:'btn2'}); }
if (f) { try{f.submit()}catch(e){}; return JSON.stringify({kind:'form'}); }
var sb=[].slice.call(document.querySelectorAll('button')).filter(function(b){return /^Step\s*\d+\/\d+$/i.test((b.textContent||'').trim()) && b.getClientRects().length})[0];
if (sb) { var txt=(sb.textContent||'').trim(); sb.click(); return JSON.stringify({kind:'step',txt:txt}); }
return JSON.stringify({kind:'none'});})()
'@

# ---------- 2. walk ----------
$visited = New-Object 'System.Collections.Generic.HashSet[string]'
$dest = $null
$unknown = 0
$cfStall = 0
$lastPage = ''; $pageAt = Get-Date
for ($r = 1; $r -le $MaxRounds; $r++) {
  if ($r % 3 -eq 1) { Cdp 'Page.bringToFront' @{} | Out-Null }
  $s = EvalJs $stateJs
  if ($null -eq $s -or $s -notmatch '"u":') { Start-Sleep -Seconds 2; continue }
  $o = $s | ConvertFrom-Json
  try { [void]$visited.Add(([uri]$o.u).Host) } catch { }
  if ($o.u -ne $lastPage) { $lastPage = $o.u; $pageAt = Get-Date }
  $dwell = ((Get-Date) - $pageAt).TotalSeconds
  if ($o.patreaction -or $o.gojo) { Write-Output ("R{0} DESTINATION {1}" -f $r, $o.u); $dest = $o.u; break }
  Write-Output ("R{0} {1} | {2} | ready={3} cf={4} cnt={5} rl={6} step={7} lock={8} b2={9}" -f $r, $o.u, $o.t, $o.ready, $o.cf, $o.cnt, $o.rl, $o.step, $o.lockv, $o.b2)

  if ($o.bypass) { Write-Output 'BLOCKED-BYPASS (submitted too early previously) - open the last article URL manually and rerun'; break }
  if ($o.t -match '5\d\d: Web server') { Write-Output '  origin 5xx, waiting 25s + reload'; Start-Sleep -Seconds 25; Cdp 'Page.reload' @{} | Out-Null; Start-Sleep -Seconds 6; continue }
  if ($o.cf) {
    $unknown = 0
    $cfStall++
    # The Turnstile widget usually lives in an out-of-process iframe (closed shadow root), and real
    # mouse events sent to the *page* target never reach it - that is why page-target clicks did
    # nothing on some hosts. Click inside the iframe target instead: it is a 300x65 page whose
    # checkbox sits at about (30,36).
    $cfIframeWs = $null
    try {
      $tl = Invoke-RestMethod "http://127.0.0.1:$Port/json/list" -TimeoutSec 4
      $it = $tl | Where-Object { $_.type -eq 'iframe' -and $_.url -match 'challenges\.cloudflare\.com' } | Select-Object -First 1
      if ($it) { $cfIframeWs = $it.webSocketDebuggerUrl }
    } catch { }
    if ($cfIframeWs) {
      Write-Output '  cf widget -> click inside its iframe target'
      Cdp 'Input.dispatchMouseEvent' @{ type = 'mouseMoved'; x = 30; y = 36 } $cfIframeWs | Out-Null
      Start-Sleep -Milliseconds 250
      Cdp 'Input.dispatchMouseEvent' @{ type = 'mousePressed'; x = 30; y = 36; button = 'left'; clickCount = 1 } $cfIframeWs | Out-Null
      Start-Sleep -Milliseconds 120
      Cdp 'Input.dispatchMouseEvent' @{ type = 'mouseReleased'; x = 30; y = 36; button = 'left'; clickCount = 1 } $cfIframeWs | Out-Null
      Start-Sleep -Seconds 8
      continue
    }
    Cdp 'Page.bringToFront' @{} | Out-Null
    Start-Sleep -Milliseconds 400
    for ($i = 0; $i -lt [Math]::Min($CfX.Count, $CfY.Count); $i++) {
      $px = $CfX[$i]; $py = $CfY[$i]
      Cdp 'Input.dispatchMouseEvent' @{ type = 'mouseMoved'; x = $px; y = $py } | Out-Null
      Start-Sleep -Milliseconds 200
      Cdp 'Input.dispatchMouseEvent' @{ type = 'mousePressed'; x = $px; y = $py; button = 'left'; clickCount = 1 } | Out-Null
      Start-Sleep -Milliseconds 100
      Cdp 'Input.dispatchMouseEvent' @{ type = 'mouseReleased'; x = $px; y = $py; button = 'left'; clickCount = 1 } | Out-Null
      Start-Sleep -Milliseconds 250
    }
    if ($cfStall -ge 8) {
      # some rotating gate hosts serve a challenge variant that ignores synthetic input; the
      # shortlink picks a new host on every hit, so start over instead of clicking forever
      Write-Output '  CF-STALL -> re-navigating for a different gate host'
      $cfStall = 0
      Cdp 'Page.navigate' @{ url = $Url } | Out-Null
      Start-Sleep -Seconds 5
      continue
    }
    Start-Sleep -Seconds 9
    continue
  }
  $cfStall = 0
  if ($o.vis -and -not $o.cf -and $dwell -lt 16) { Start-Sleep -Seconds 2; continue }
  if ($o.cap -and -not $o.ov) {
    $unknown = 0
    $useMid = ($r % 2 -eq 0)
    $px = if ($useMid) { [double]$o.cap.mx } else { [double]$o.cap.x }
    $py = if ($useMid) { [double]$o.cap.my } else { [double]$o.cap.y }
    Write-Output ("  captcha click ({0},{1}) tok={2}" -f [int]$px, [int]$py, $o.tok)
    Cdp 'Page.bringToFront' @{} | Out-Null
    Start-Sleep -Milliseconds 300
    Cdp 'Input.dispatchMouseEvent' @{ type = 'mouseMoved'; x = $px; y = $py } | Out-Null
    Start-Sleep -Milliseconds 200
    Cdp 'Input.dispatchMouseEvent' @{ type = 'mousePressed'; x = $px; y = $py; button = 'left'; clickCount = 1 } | Out-Null
    Start-Sleep -Milliseconds 120
    Cdp 'Input.dispatchMouseEvent' @{ type = 'mouseReleased'; x = $px; y = $py; button = 'left'; clickCount = 1 } | Out-Null
    Start-Sleep -Seconds 7
    continue
  }
  if ($o.ready -or $o.step -or $o.lockv -or $o.ov -or ($o.b2 -match '^Next') -or ($o.tok -eq 0 -and $o.vis)) {
    $unknown = 0
    $sub = EvalJs $actJs
    Write-Output ("  action {0}" -f $sub)
    if ($sub -match 'need-captcha') {
      if ($o.cap) {
        # the site's own Turnstile widget: a trusted click on the checkbox fills the hidden field
        Write-Output ("  site captcha click ({0},{1})" -f [int]$o.cap.x, [int]$o.cap.y)
        Cdp 'Page.bringToFront' @{} | Out-Null
        Start-Sleep -Milliseconds 200
        Cdp 'Input.dispatchMouseEvent' @{ type = 'mouseMoved'; x = [double]$o.cap.x; y = [double]$o.cap.y } | Out-Null
        Start-Sleep -Milliseconds 200
        Cdp 'Input.dispatchMouseEvent' @{ type = 'mousePressed'; x = [double]$o.cap.x; y = [double]$o.cap.y; button = 'left'; clickCount = 1 } | Out-Null
        Start-Sleep -Milliseconds 120
        Cdp 'Input.dispatchMouseEvent' @{ type = 'mouseReleased'; x = [double]$o.cap.x; y = [double]$o.cap.y; button = 'left'; clickCount = 1 } | Out-Null
        Start-Sleep -Seconds 5
      } else { Start-Sleep -Seconds 4 }
    }
    elseif ($sub -match 'wait-rl|wait-count') { Start-Sleep -Seconds 2 }
    else { Start-Sleep -Seconds 6 }
    continue
  }
  if ($o.rs -ne 'complete' -or $o.vis -or $o.counting) { $unknown = 0; Start-Sleep -Seconds 2; continue }
  $unknown++
  if ($unknown -ge 10) { Write-Output 'PAGE-NOT-A-GATE (no sflink form found)'; break }
  Start-Sleep -Seconds 3
}

if (-not $dest) {
  Write-Output ''
  Write-Output 'NO DESTINATION FOUND'
  exit 1
}

# ---------- 3. decode ----------
$title = ''
$hlsUrls = @()
$frag = ''
$hash = $dest.IndexOf('#')
if ($hash -ge 0) { $frag = $dest.Substring($hash + 1) }
$p = @{}
foreach ($pair in $frag.Split('&')) {
  $kv = $pair.Split('=', 2)
  if ($kv.Count -eq 2) { $p[$kv[0]] = $kv[1] }
}
if ($p.ContainsKey('title')) {
  try { $title = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([uri]::UnescapeDataString($p['title']))) } catch { $title = $p['title'] }
}
if ($p.ContainsKey('video')) {
  $tok = $p['video']
  foreach ($q in @('auto', 'high', 'medium', 'low')) {
    $hlsUrls += "https://host.patreaction.com/stream.m3u8?token=$tok&quality=$q"
  }
}

# ---------- 4. cookies ----------
$bws = (Invoke-RestMethod "http://127.0.0.1:$Port/json/version").webSocketDebuggerUrl
$raw = powershell.exe -NoProfile -ExecutionPolicy Bypass -File $fc -WsUrl $bws -Method 'Storage.getCookies' -ParamsB64 ([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('{}'))) | Out-String
$all = ($raw | ConvertFrom-Json).result.cookies
$keep = @()
foreach ($c in $all) {
  $cd = $c.domain.TrimStart('.')
  $match = $false
  if ($cd -eq 'patreaction.com' -or $cd -eq 'rinku.me') { $match = $true }
  foreach ($h in $visited) {
    if ($h -eq $cd -or $h.EndsWith(".$cd") -or $cd.EndsWith(".$h")) { $match = $true; break }
  }
  if ($match) { $keep += $c }
}
$keep = $keep | Sort-Object domain, name -Unique
$lines = @('# Netscape HTTP Cookie File')
$hdrParts = @()
foreach ($c in $keep) {
  $sec = if ($c.secure) { 'TRUE' } else { 'FALSE' }
  $inc = if ($c.domain.StartsWith('.')) { 'TRUE' } else { 'FALSE' }
  $exp = if ($c.expires -and $c.expires -gt 0) { [long]$c.expires } else { 0 }
  $lines += ("{0}`t{1}`t{2}`t{3}`t{4}`t{5}`t{6}" -f $c.domain, $inc, $c.path, $sec, $exp, $c.name, $c.value)
  $hdrParts += ("{0}={1}" -f $c.name, $c.value)
}
$header = 'Cookie: ' + ($hdrParts -join '; ')

# ---------- 5. report ----------
Write-Output ''
Write-Output '=== RESULT ==='
if ($title) { Write-Output "TITLE: $title" }
Write-Output "DESTINATION: $dest"
if ($hlsUrls.Count -gt 0) {
  Write-Output "HLS (auto): $($hlsUrls[0])"
  Write-Output "HLS (high): $($hlsUrls[1])"
}
Write-Output ''
Write-Output '--- cookies (Netscape) ---'
$lines | ForEach-Object { Write-Output $_ }
Write-Output ''
Write-Output '--- Cookie header ---'
Write-Output $header

if ($OutDir) {
  New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
  Set-Content -Path (Join-Path $OutDir 'destination-url.txt') -Value $dest -NoNewline
  Set-Content -Path (Join-Path $OutDir 'cookies.txt') -Value ($lines -join "`n")
  Set-Content -Path (Join-Path $OutDir 'cookie-header.txt') -Value $header -NoNewline
  if ($hlsUrls.Count -gt 0) {
    Set-Content -Path (Join-Path $OutDir 'stream-auto.m3u8.txt') -Value $hlsUrls[0] -NoNewline
    if ($p.ContainsKey('video')) { Set-Content -Path (Join-Path $OutDir 'token.txt') -Value $p['video'] -NoNewline }
    # double-clickable player: watch.html (hls.js from CDN, no install needed)
    $titleHtml = ($title -replace '&', '&amp;' -replace '<', '&lt;' -replace '>', '&gt;' -replace '"', '&quot;')
    $html = @"
<!doctype html><html><head><meta charset="utf-8"><title>$titleHtml</title>
<style>body{background:#111;color:#eee;font-family:Segoe UI,sans-serif;margin:0;padding:16px}h1{font-size:16px;font-weight:600}video{width:100%;max-width:1280px;background:#000;border-radius:6px}p{color:#888;font-size:12px}</style></head>
<body><h1>$titleHtml</h1>
<video id="v" controls autoplay playsinline></video>
<p>Stream: quality=auto. Needs internet (hls.js loaded from CDN). If it stops working, run tools\resolve-sflink.ps1 again.</p>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1/dist/hls.min.js"></script>
<script>
var src = "$($hlsUrls[0])";
var v = document.getElementById('v');
if (window.Hls && Hls.isSupported()) { var h = new Hls(); h.loadSource(src); h.attachMedia(v); h.on(Hls.Events.MANIFEST_PARSED, function(){ v.play(); }); }
else if (v.canPlayType('application/vnd.apple.mpegurl')) { v.src = src; v.play(); }
else { document.body.insertAdjacentHTML('beforeend','<p style="color:#f66">This browser cannot play HLS. Open in Edge/Chrome with internet.</p>'); }
</script></body></html>
"@
    Set-Content -Path (Join-Path $OutDir 'watch.html') -Value $html -Encoding UTF8
    Write-Output "player: $(Join-Path $OutDir 'watch.html')  (fallback only - the Mux renditions currently answer 403; use the Patreaction Player extension in Edge)"
  }
  Write-Output ''
  Write-Output "saved under $OutDir"
}





