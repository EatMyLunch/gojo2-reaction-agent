param(
  [Parameter(Mandatory=$true)][string]$WsUrl,
  [string]$Expression,
  [string]$ExpressionB64,
  [int]$TimeoutSec = 20
)
if ($ExpressionB64) { $Expression = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($ExpressionB64)) }
if (-not $Expression) { 'NO EXPRESSION'; return }
# Evaluate a JS expression over raw CDP (bypasses bsk observation model).
# Prints the JSON-encoded result value, or an error line.
$ws = [System.Net.WebSockets.ClientWebSocket]::new()
$cts = [System.Threading.CancellationTokenSource]::new([TimeSpan]::FromSeconds($TimeoutSec))
try {
  $ws.ConnectAsync([Uri]$WsUrl, $cts.Token).GetAwaiter().GetResult() | Out-Null
  $params = @{ expression = $Expression; returnByValue = $true; awaitPromise = $true } | ConvertTo-Json -Compress -Depth 10
  $msg = @{ id = 1; method = 'Runtime.evaluate'; params = ($params | ConvertFrom-Json) } | ConvertTo-Json -Depth 20 -Compress
  $bytes = [System.Text.Encoding]::UTF8.GetBytes($msg)
  $ws.SendAsync([ArraySegment[byte]]::new($bytes), [System.Net.WebSockets.WebSocketMessageType]::Text, $true, $cts.Token).GetAwaiter().GetResult() | Out-Null
  $buf = New-Object byte[] 1048576
  $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSec)
  while ([DateTime]::UtcNow -lt $deadline) {
    $sb = [System.Text.StringBuilder]::new()
    do {
      $res = $ws.ReceiveAsync([ArraySegment[byte]]::new($buf), $cts.Token).GetAwaiter().GetResult()
      [void]$sb.Append([System.Text.Encoding]::UTF8.GetString($buf, 0, $res.Count))
    } while (-not $res.EndOfMessage)
    $text = $sb.ToString()
    if ($text -match '"id":1') {
      $obj = $text | ConvertFrom-Json
      if ($obj.error) { "CDP-ERROR: $($obj.error | ConvertTo-Json -Compress -Depth 5)"; return }
      if ($obj.result.exceptionDetails) { "JS-ERROR: $($obj.result.exceptionDetails | ConvertTo-Json -Compress -Depth 6)"; return }
      $obj.result.result.value | ConvertTo-Json -Compress -Depth 8
      return
    }
  }
  'TIMEOUT'
} catch {
  "CDP-FAIL: $($_.Exception.Message)"
} finally {
  try { $ws.Dispose() } catch {}
  $cts.Dispose()
}
