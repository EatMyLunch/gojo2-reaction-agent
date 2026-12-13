# cf-probe.ps1 - calibrate OS-cursor -> page CSS coordinates for the rinku Edge window.
param([int]$Port = 9336)
$ErrorActionPreference = 'Continue'
$tools = Split-Path -Parent $MyInvocation.MyCommand.Path
$fe = Join-Path $tools 'cdp-eval.ps1'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class CfProbe {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
}
"@

function Get-RinkuWindow {
  foreach ($p in (Get-Process msedge -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })) {
    try {
      $cl = (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)").CommandLine
      if ($cl -like '*edge-profile-rinku*') { return $p }
    } catch { }
  }
  return $null
}

function Invoke-Eval([string]$ws, [string]$js) {
  $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($js))
  $raw = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $fe -WsUrl $ws -ExpressionB64 $b64
  return ($raw | Out-String).Trim()
}

$page = $null
try {
  $tl = Invoke-RestMethod "http://127.0.0.1:$Port/json/list" -TimeoutSec 4
  $page = $tl | Where-Object { $_.type -eq 'page' -and $_.url -notmatch '^devtools' } | Select-Object -First 1
} catch { }
if (-not $page) { 'NO PAGE TARGET'; exit 1 }
$ws = $page.webSocketDebuggerUrl

$w = Get-RinkuWindow
if (-not $w) { 'NO RINKU WINDOW'; exit 1 }
$h = [IntPtr]$w.MainWindowHandle
$r = New-Object CfProbe+RECT
[void][CfProbe]::GetWindowRect($h, [ref]$r)
[void][CfProbe]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 500

$setup = 'window.__mm=null;if(!window.__mmOn){window.__mmOn=true;document.addEventListener("mousemove",function(e){window.__mm=[e.clientX,e.clientY,window.devicePixelRatio,innerWidth,innerHeight];},true);}JSON.stringify({dpr:devicePixelRatio,iw:innerWidth,ih:innerHeight,url:location.href})'
"env: " + (Invoke-Eval $ws $setup)

foreach ($pt in @(@(480, 380), @(700, 500), @(420, 250))) {
  [void][CfProbe]::SetCursorPos($r.L + $pt[0], $r.T + $pt[1])
  Start-Sleep -Milliseconds 60
  [void][CfProbe]::SetCursorPos(($r.L + $pt[0] + 7), ($r.T + $pt[1] + 5))
  Start-Sleep -Milliseconds 120
  $mm = Invoke-Eval $ws 'JSON.stringify(window.__mm)'
  "screen($($r.L + $pt[0]),$($r.T + $pt[1])) -> mm=$mm"
}
"rect=$($r.L),$($r.T) size=$($r.R-$r.L)x$($r.B-$r.T)"
$cur = [CfProbe+POINT]::new()
[void][CfProbe]::GetCursorPos([ref]$cur)
"cursor=$($cur.X),$($cur.Y)"
