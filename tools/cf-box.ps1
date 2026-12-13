param(
  [Parameter(Mandatory=$true)][string]$WsUrl,
  [int]$TimeoutSec = 25
)
# Find the Cloudflare Turnstile iframe inside the current page and print where it sits in CSS
# pixels. Cloudflare mounts the widget in a *closed* shadow root, so document.querySelectorAll
# cannot see it; CDP DOM with pierce:true can. Prints JSON:
#   [{ "nodeId": 12, "src": "https://challenges.cloudflare.com/...", "x": 366, "y": 312, "w": 300, "h": 65 }]
$ws = [System.Net.WebSockets.ClientWebSocket]::new()
$cts = [System.Threading.CancellationTokenSource]::new([TimeSpan]::FromSeconds($TimeoutSec))
$buf = New-Object byte[] 8388608
$nextId = 0
function Send-Cdp([string]$method, $params) {
  $script:nextId++
  $msg = @{ id = $script:nextId; method = $method; params = $params } | ConvertTo-Json -Depth 30 -Compress
  $bytes = [System.Text.Encoding]::UTF8.GetBytes($msg)
  $ws.SendAsync([ArraySegment[byte]]::new($bytes), [System.Net.WebSockets.WebSocketMessageType]::Text, $true, $cts.Token).GetAwaiter().GetResult() | Out-Null
  $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSec)
  while ([DateTime]::UtcNow -lt $deadline) {
    $sb = [System.Text.StringBuilder]::new()
    do {
      $res = $ws.ReceiveAsync([ArraySegment[byte]]::new($buf), $cts.Token).GetAwaiter().GetResult()
      [void]$sb.Append([System.Text.Encoding]::UTF8.GetString($buf, 0, $res.Count))
    } while (-not $res.EndOfMessage)
    $text = $sb.ToString()
    if ($text -match ('"id":' + $script:nextId + '\b')) { return ($text | ConvertFrom-Json) }
  }
  return $null
}
function Walk([object]$node, [System.Collections.ArrayList]$acc) {
  if ($null -eq $node) { return }
  if ($node.nodeName -eq 'IFRAME') { [void]$acc.Add($node) }
  if ($node.children) { foreach ($c in $node.children) { Walk $c $acc } }
  if ($node.shadowRoots) { foreach ($c in $node.shadowRoots) { Walk $c $acc } }
  if ($node.contentDocument) { Walk $node.contentDocument $acc }
  if ($node.pseudoElements) { foreach ($c in $node.pseudoElements) { Walk $c $acc } }
}
try {
  $ws.ConnectAsync([Uri]$WsUrl, $cts.Token).GetAwaiter().GetResult() | Out-Null
  Send-Cdp 'DOM.enable' @{} | Out-Null
  $docMsg = Send-Cdp 'DOM.getDocument' @{ depth = -1; pierce = $true }
  if ($null -eq $docMsg -or $null -eq $docMsg.result) { '[]'; return }
  $acc = New-Object 'System.Collections.ArrayList'
  Walk $docMsg.result.root $acc
  $out = @()
  foreach ($n in $acc) {
    $attrs = @($n.attributes)
    $src = ''
    for ($i = 0; $i -lt $attrs.Count - 1; $i += 2) { if ($attrs[$i] -eq 'src') { $src = $attrs[$i + 1] } }
    if ($src -notmatch 'challenges\.cloudflare\.com') { continue }
    $bm = Send-Cdp 'DOM.getBoxModel' @{ nodeId = $n.nodeId }
    if ($null -eq $bm -or $null -eq $bm.result -or $null -eq $bm.result.model) { continue }
    $q = @($bm.result.model.content)
    if ($q.Count -lt 8) { continue }
    $x = [double](@($q[0], $q[2], $q[4], $q[6]) | Measure-Object -Minimum).Minimum
    $y = [double](@($q[1], $q[3], $q[5], $q[7]) | Measure-Object -Minimum).Minimum
    $w = [double](@($q[0], $q[2], $q[4], $q[6]) | Measure-Object -Maximum).Maximum - $x
    $h = [double](@($q[1], $q[3], $q[5], $q[7]) | Measure-Object -Maximum).Maximum - $y
    $out += [pscustomobject]@{ nodeId = $n.nodeId; src = $src; x = [int]$x; y = [int]$y; w = [int]$w; h = [int]$h }
  }
  if ($out.Count -eq 0) { '[]' } else { $out | ConvertTo-Json -Compress }
} catch {
  "CF-BOX-FAIL: $($_.Exception.Message)"
} finally {
  try { $ws.Dispose() } catch {}
  $cts.Dispose()
}
