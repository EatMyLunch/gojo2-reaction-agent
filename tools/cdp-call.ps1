param(
  [Parameter(Mandatory=$true)][string]$WsUrl,
  [Parameter(Mandatory=$true)][string]$Method,
  [string]$ParamsB64 = '',
  [int]$TimeoutSec = 30
)
# One-shot raw CDP call with id filter + timeout. ParamsJson passed base64 to survive arg quoting.
$ParamsJson = if ($ParamsB64) { [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($ParamsB64)) } else { '{}' }
$ws = [System.Net.WebSockets.ClientWebSocket]::new()
$cts = [System.Threading.CancellationTokenSource]::new([TimeSpan]::FromSeconds($TimeoutSec))
try {
  $ws.ConnectAsync([Uri]$WsUrl, $cts.Token).GetAwaiter().GetResult() | Out-Null
  $msg = @{ id = 1; method = $Method; params = ($ParamsJson | ConvertFrom-Json) } | ConvertTo-Json -Depth 20 -Compress
  $bytes = [System.Text.Encoding]::UTF8.GetBytes($msg)
  $ws.SendAsync([ArraySegment[byte]]::new($bytes), [System.Net.WebSockets.WebSocketMessageType]::Text, $true, $cts.Token).GetAwaiter().GetResult() | Out-Null
  $buf = New-Object byte[] 4194304
  $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSec)
  while ([DateTime]::UtcNow -lt $deadline) {
    $sb = [System.Text.StringBuilder]::new()
    do {
      $res = $ws.ReceiveAsync([ArraySegment[byte]]::new($buf), $cts.Token).GetAwaiter().GetResult()
      [void]$sb.Append([System.Text.Encoding]::UTF8.GetString($buf, 0, $res.Count))
    } while (-not $res.EndOfMessage)
    $text = $sb.ToString()
    if ($text -match '"id":1') { $text; return }
  }
  'TIMEOUT'
} catch {
  "CDP-FAIL: $($_.Exception.Message)"
} finally {
  try { $ws.Dispose() } catch {}
  $cts.Dispose()
}
