param(
  [Parameter(Mandatory=$true)][string]$Url,
  [string]$OutDir,
  [string]$Referer = 'https://jobs.jobsady.com/',
  [int]$MaxHop = 6
)
# FAST path: no browser at all.
# linksflys only wants a Referer from jobs.jobsady to serve the stage page; the next hop
# comes from POST /links/go (full CakePHP form: csrf + ad_form_data + _Token[fields/unlocked]).
$ErrorActionPreference = 'Stop'
$ua   = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36 Edg/157.0.0.0'
$code = ($Url.TrimEnd('/') -split '/')[-1]
if (-not $OutDir) { $OutDir = "C:\Users\Puranda\source\repos\video_reaction\run-$code" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$jar  = Join-Path $OutDir 'jar.txt'
Remove-Item $jar -ErrorAction SilentlyContinue
$sw   = [Diagnostics.Stopwatch]::StartNew()
$n    = 0
function Say($m) { $script:n++; "{0,2}. [{1,6:N1}s] {2}" -f $script:n, $script:sw.Elapsed.TotalSeconds, $m }
function TmpFile { Join-Path $env:TEMP "fastchain-$([guid]::NewGuid().ToString('N')).html" }

function GetPage([string]$u, [string]$ref) {
  $out = TmpFile
  $st  = curl.exe -s -L -b $jar -c $jar -A $ua -e $ref -o $out -w "%{http_code}|%{size_download}" $u
  [pscustomobject]@{ Status = $st; File = $out; Html = (Get-Content $out -Raw -ErrorAction SilentlyContinue) }
}
function FormBody([string]$html) {
  $form = [regex]::Match($html, '(?s)<form[^>]*id="go-link".*?</form>').Value
  if (-not $form) { return $null }
  $pairs = [regex]::Matches($form, 'name="([^"]+)"[^>]*?value="([^"]*)"')
  if (-not $pairs.Count) { return $null }
  ($pairs | ForEach-Object { "{0}={1}" -f [uri]::EscapeDataString($_.Groups[1].Value), [uri]::EscapeDataString($_.Groups[2].Value) }) -join '&'
}
function PostLinksGo([string]$pageUrl, [string]$body) {
  curl.exe -s -b $jar -c $jar -A $ua -e $pageUrl -H 'X-Requested-With: XMLHttpRequest' `
           -H 'Accept: application/json, text/javascript, */*; q=0.01' -X POST --data $body `
           'https://blog.linksflys.com/links/go'
}

Say "start $Url"
# 1) plain hit -> 302 + ref<code> cookie (this is the "session primer")
curl.exe -s -b $jar -c $jar -A $ua -o NUL -w "%{http_code}" $Url | ForEach-Object { Say "primer GET -> $_" }

$cur = $Url
$dest = $null
for ($hop = 1; $hop -le $MaxHop; $hop++) {
  $p = GetPage $cur $Referer
  Say "GET $cur -> $($p.Status)"
  if ($p.Status -notmatch '^200') { Say 'unexpected status, stop'; break }
  $body = FormBody $p.Html
  if (-not $body) { Say 'no go-link form, stop'; break }
  $res  = PostLinksGo $cur $body
  $next = try { ($res | ConvertFrom-Json).url } catch { $null }
  # the first POST right after a fresh page load often answers "Bad Request." - it goes through on retry
  for ($try = 1; -not $next -and $try -le 20; $try++) {
    Start-Sleep -Milliseconds 350
    $res  = PostLinksGo $cur $body
    $next = try { ($res | ConvertFrom-Json).url } catch { $null }
  }
  Say "POST /links/go -> $next"
  if (-not $next) { Say "reply: $res"; break }
  if ($next -match 'blog\.linksflys\.com/([A-Za-z0-9]+)/?$') { $cur = $next; continue }
  $dest = $next; break
}

if (-not $dest) { Say 'NO DESTINATION'; exit 1 }
Say "destination $dest"
$p = GetPage $dest $cur
Say "destination GET -> $($p.Status) blocked=$($p.Html -match 'Not Allowed') passwordForm=$($p.Html -match 'post-password-form')"

$lines = Get-Content $jar | Where-Object { $_ -match "`t" } | ForEach-Object { $_.Replace('#HttpOnly_', '') }
$lines | Set-Content (Join-Path $OutDir 'cookies.txt') -Encoding ASCII
Say "cookies: $($lines.Count) -> $OutDir\cookies.txt  (total $([Math]::Round($sw.Elapsed.TotalSeconds,1)) s)"
$dest
