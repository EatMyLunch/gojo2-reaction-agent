param(
  [Parameter(Mandatory=$true)][string]$WsUrl,
  [Parameter(Mandatory=$true)][string]$Method,
  [string]$ParamsJson = '{}'
)

$ws = [System.Net.WebSockets.ClientWebSocket]::new()
$ct = [System.Threading.CancellationToken]::None
$ws.ConnectAsync([Uri]$WsUrl, $ct).GetAwaiter().GetResult() | Out-Null

$msg = @{ id = 1; method = $Method; params = ($ParamsJson | ConvertFrom-Json) } | ConvertTo-Json -Depth 20 -Compress
$bytes = [System.Text.Encoding]::UTF8.GetBytes($msg)
$ws.SendAsync([ArraySegment[byte]]::new($bytes), [System.Net.WebSockets.WebSocketMessageType]::Text, $true, $ct).GetAwaiter().GetResult() | Out-Null

$buf = New-Object byte[] 262144
$sb = [System.Text.StringBuilder]::new()
do {
  $res = $ws.ReceiveAsync([ArraySegment[byte]]::new($buf), $ct).GetAwaiter().GetResult()
  [void]$sb.Append([System.Text.Encoding]::UTF8.GetString($buf, 0, $res.Count))
} while (-not $res.EndOfMessage)

$ws.Dispose()
$sb.ToString()
