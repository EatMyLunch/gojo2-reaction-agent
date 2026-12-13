# cf-osclick.ps1 - solve the Cloudflare Turnstile checkbox with REAL OS mouse input.
#
# Synthetic CDP clicks inside the widget's iframe target pass only sometimes: Cloudflare scores
# the interaction and a headless-looking click often loses. This script instead moves the real
# Windows cursor (jittery path, hover, then mouse_event LEFTDOWN/LEFTUP) onto the checkbox, so
# the browser receives genuine trusted input.
#
# Mapping: the page is rendered at devicePixelRatio 1.5 while SetCursorPos works in the same
# virtual pixels as GetWindowRect, so client (CSS px) -> screen is a constant offset. The offset
# (border + browser chrome height) is measured at runtime by moving the cursor and reading
# window.__mm from a mousemove listener.
#
# Usage: powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\cf-osclick.ps1 [-Port 9336]
param(
  [int]$Port = 9336,
  [int]$HoverMs = 650,
  [int]$Steps = 26
)
$ErrorActionPreference = 'Continue'
$tools = Split-Path -Parent $MyInvocation.MyCommand.Path
$fe = Join-Path $tools 'cdp-eval.ps1'
$fbox = Join-Path $tools 'cf-box.ps1'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class CfOs {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
}
"@

function Invoke-Eval([string]$ws, [string]$js) {
  $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($js))
  return ((& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $fe -WsUrl $ws -ExpressionB64 $b64 | Out-String).Trim())
}
function Get-RinkuWindow {
  foreach ($p in (Get-Process msedge -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })) {
    try {
      $cl = (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)").CommandLine
      if ($cl -like '*edge-profile-rinku*') { return $p }
    } catch { }
  }
  return $null
}
function Move-Human([int]$x0, [int]$y0, [int]$x1, [int]$y1, [int]$steps) {
  $rnd = [Random]::new()
  for ($i = 1; $i -le $steps; $i++) {
    $t = $i / $steps
    # ease-out curve plus a small perpendicular bow and jitter
    $e = 1 - [Math]::Pow(1 - $t, 2.2)
    $bow = [Math]::Sin($t * [Math]::PI) * 18
    $jx = ($rnd.NextDouble() - 0.5) * 3
    $jy = ($rnd.NextDouble() - 0.5) * 3
    $x = [int]($x0 + ($x1 - $x0) * $e + $jx)
    $y = [int]($y0 + ($y1 - $y0) * $e + $bow + $jy)
    [void][CfOs]::SetCursorPos($x, $y)
    Start-Sleep -Milliseconds (12 + $rnd.Next(0, 14))
  }
}

$page = $null
try { $page = (Invoke-RestMethod "http://127.0.0.1:$Port/json/list" -TimeoutSec 4) | Where-Object { $_.type -eq 'page' } | Select-Object -First 1 } catch { }
if (-not $page) { 'CF-OS: no page target'; exit 1 }
$ws = $page.webSocketDebuggerUrl
$w = Get-RinkuWindow
if (-not $w) { 'CF-OS: no rinku Edge window'; exit 1 }
$h = [IntPtr]$w.MainWindowHandle
if ([CfOs]::IsIconic($h)) { [void][CfOs]::ShowWindow($h, 9) }
[void][CfOs]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 600

$r = [CfOs+RECT]::new()
[void][CfOs]::GetWindowRect($h, [ref]$r)
Write-Output "CF-OS: window $($r.L),$($r.T) $($r.R - $r.L)x$($r.B - $r.T)"

# install the mousemove recorder
$setup = 'window.__mm=null;if(!window.__mmOn){window.__mmOn=true;document.addEventListener("mousemove",function(e){window.__mm=[e.clientX,e.clientY];},true);}location.href'
Write-Output ("CF-OS: page " + (Invoke-Eval $ws $setup))

# calibrate offset from two points (page area, away from the widget)
$cal = @()
foreach ($pt in @(@(260, 180), @(760, 520))) {
  [void][CfOs]::SetCursorPos(($r.L + $pt[0]), ($r.T + $pt[1]))
  Start-Sleep -Milliseconds 40
  [void][CfOs]::SetCursorPos(($r.L + $pt[0] + 6), ($r.T + $pt[1] + 4))
  Start-Sleep -Milliseconds 90
  $mmraw = Invoke-Eval $ws 'JSON.stringify(window.__mm)'
  try { $mm = ($mmraw | ConvertFrom-Json) } catch { $mm = $null }
  if ($mm -and $mm.Count -ge 2) { $cal += , @(($r.L + $pt[0] + 6 - $mm[0]), ($r.T + $pt[1] + 4 - $mm[1])) }
}
if ($cal.Count -lt 1) { 'CF-OS: calibration failed (no mousemove seen)'; exit 1 }
$dx = ($cal | ForEach-Object { $_[0] } | Measure-Object -Average).Average
$dy = ($cal | ForEach-Object { $_[1] } | Measure-Object -Average).Average
Write-Output ("CF-OS: offset dx={0:N1} dy={1:N1}" -f $dx, $dy)

# locate the widget
$boxraw = (& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $fbox -WsUrl $ws | Out-String).Trim()
Write-Output "CF-OS: box $boxraw"
try { $box = ($boxraw | ConvertFrom-Json) | Select-Object -First 1 } catch { $box = $null }
if (-not $box) { 'CF-OS: widget not found'; exit 1 }

$tx = [int]($dx + $box.x + 30)
$ty = [int]($dy + $box.y + 36)
$cur = [CfOs+POINT]::new(); [void][CfOs]::GetCursorPos([ref]$cur)
Write-Output "CF-OS: click target screen ($tx,$ty) from cursor ($($cur.X),$($cur.Y))"
Move-Human $cur.X $cur.Y $tx $ty $Steps
Start-Sleep -Milliseconds $HoverMs
[void][CfOs]::SetCursorPos($tx, $ty)
Start-Sleep -Milliseconds 120
[void][CfOs]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)   # LEFTDOWN
Start-Sleep -Milliseconds 90
[void][CfOs]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)   # LEFTUP
Start-Sleep -Seconds 6
Write-Output ("CF-OS: after click title=" + (Invoke-Eval $ws 'document.title') + " url=" + (Invoke-Eval $ws 'location.href'))
