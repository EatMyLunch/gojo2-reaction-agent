# cf-osmove.ps1 - clear a Cloudflare "Just a moment..." Turnstile with REAL cursor movement only.
#
# Verified 2026-11-17 (see docs/PLAYBOOK.md §16): the interactive Turnstile on this farm clears when the
# real Windows cursor simply wanders over the page a few times. Clicking the checkbox (synthetic
# OR manual) drives it into an endless re-challenge loop, so this script NEVER clicks.
#
# Usage: powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\cf-osmove.ps1 [-Port 9336]
#        [-Passes 6] [-MaxSeconds 90] [-BoxX 381 -BoxY 304]   # widget CSS box from tools\cf-box.ps1
param(
  [int]$Port = 9336,
  [int]$Passes = 6,
  [int]$MaxSeconds = 90,
  [int]$BoxX = -1,
  [int]$BoxY = -1,
  [int]$BoxW = 300,
  [int]$BoxH = 65
)
$ErrorActionPreference = 'Continue'
$tools = Split-Path -Parent $MyInvocation.MyCommand.Path
$fe = Join-Path $tools 'cdp-eval.ps1'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class CfMove {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
}
"@

function Find-RinkuWindow {
  foreach ($p in (Get-Process msedge -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })) {
    try {
      $cl = (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)").CommandLine
      if ($cl -like '*edge-profile-rinku*') { return $p }
    } catch { }
  }
  return $null
}
function Get-PageWs([int]$port) {
  $list = Invoke-RestMethod "http://127.0.0.1:$port/json/list" -TimeoutSec 4
  $page = $list | Where-Object { $_.type -eq 'page' } | Select-Object -First 1
  if ($page) { return $page.webSocketDebuggerUrl }
  return $null
}
function Invoke-Eval([string]$ws, [string]$js) {
  $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($js))
  return ((& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $fe -WsUrl $ws -ExpressionB64 $b64 | Out-String).Trim())
}
function Move-Path([int]$x0, [int]$y0, [int]$x1, [int]$y1, [int]$steps, [int]$delayMin) {
  $rnd = [Random]::new()
  for ($i = 1; $i -le $steps; $i++) {
    $t = $i / $steps
    $e = 1 - [Math]::Pow(1 - $t, 2.0)
    $bow = [Math]::Sin($t * [Math]::PI) * (5 + $rnd.NextDouble() * 12)
    $jx = ($rnd.NextDouble() - 0.5) * 3
    $jy = ($rnd.NextDouble() - 0.5) * 3
    $x = [int]($x0 + ($x1 - $x0) * $e + $jx)
    $y = [int]($y0 + ($y1 - $y0) * $e + $bow + $jy)
    [void][CfMove]::SetCursorPos($x, $y)
    Start-Sleep -Milliseconds ($delayMin + $rnd.Next(0, 18))
  }
}

$w = Find-RinkuWindow
if (-not $w) { 'CF-MOVE: no rinku Edge window'; exit 1 }
$h = [IntPtr]$w.MainWindowHandle
if ([CfMove]::IsIconic($h)) { [void][CfMove]::ShowWindow($h, 9) }
[void][CfMove]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 700

$r = [CfMove+RECT]::new()
[void][CfMove]::GetWindowRect($h, [ref]$r)
Write-Output "CF-MOVE: window $($r.L),$($r.T) $($r.R - $r.L)x$($r.B - $r.T)"

$ws = Get-PageWs $Port
if (-not $ws) { 'CF-MOVE: no page target'; exit 1 }

# measured 2026-11-17 in this profile: client = screen - (22,137), 1:1 pixels
$dx = 22; $dy = 137
$rnd = [Random]::new()
$start = Get-Date
$cleared = $false

function Test-Cleared([string]$ws) {
  $t = (Invoke-Eval $ws 'document.title').Trim('"')
  $u = (Invoke-Eval $ws 'location.href').Trim('"')
  if ($t -notmatch 'Just a moment|Attention Required') { return "CLEARED|$t|$u" }
  return ''
}

$cur = [CfMove+POINT]::new(); [void][CfMove]::GetCursorPos([ref]$cur)
$x = $cur.X; $y = $cur.Y

if ($BoxX -ge 0) {
  # --- deliberate mode: approach the widget slowly, hover just left of the checkbox, drift over it
  $cx = $dx + $BoxX + 30
  $cy = $dy + $BoxY + 32
  Write-Output "CF-MOVE: widget screen centre ($cx,$cy)"
  Move-Path $x $y ($cx - 260) ($cy + 120) 34 20
  Start-Sleep -Milliseconds 400
  Move-Path ($cx - 260) ($cy + 120) ($cx - 40) ($cy + 6) 26 22
  for ($i = 0; $i -lt 3; $i++) {
    $jx = $cx - 40 + $rnd.Next(-28, 28)
    $jy = $cy + 6 + $rnd.Next(-10, 10)
    Move-Path ($cx - 40) ($cy + 6) $jx $jy 16 26
    Start-Sleep -Milliseconds (500 + $rnd.Next(0, 400))
    $st = Test-Cleared $ws
    if ($st) { Write-Output "CF-MOVE: $st"; $cleared = $true; break }
  }
  if (-not $cleared) {
    # slow drift across the widget face (still no click), left edge to right edge and back
    for ($k = 0; $k -lt 4 -and -not $cleared; $k++) {
      Move-Path ($cx - 40) ($cy + 6) ($cx + 150) ($cy - 4) 30 24
      Start-Sleep -Milliseconds 350
      $st = Test-Cleared $ws
      if ($st) { Write-Output "CF-MOVE: $st"; $cleared = $true; break }
      Move-Path ($cx + 150) ($cy - 4) ($cx - 40) ($cy + 14) 30 24
      Start-Sleep -Milliseconds 350
      $st = Test-Cleared $ws
      if ($st) { Write-Output "CF-MOVE: $st"; $cleared = $true; break }
      if (((Get-Date) - $start).TotalSeconds -gt $MaxSeconds) { break }
    }
  }
}

# --- fallback / general: wander the page body
if (-not $cleared) {
  $xMin = $r.L + 120; $xMax = $r.R - 120
  $yMin = $r.T + 190; $yMax = $r.B - 80
  for ($pass = 1; $pass -le $Passes -and -not $cleared; $pass++) {
    for ($k = 0; $k -lt 5; $k++) {
      $tx = $rnd.Next($xMin, $xMax)
      $ty = $rnd.Next($yMin, $yMax)
      Move-Path $x $y $tx $ty (16 + $rnd.Next(0, 10)) 18
      $x = $tx; $y = $ty
      Start-Sleep -Milliseconds (150 + $rnd.Next(0, 250))
      $st = Test-Cleared $ws
      if ($st) { Write-Output "CF-MOVE: $st"; $cleared = $true; break }
    }
    if (-not $cleared -and ((Get-Date) - $start).TotalSeconds -gt $MaxSeconds) { Write-Output 'CF-MOVE: time budget exhausted'; break }
  }
}

if (-not $cleared) {
  $title = (Invoke-Eval $ws 'document.title')
  $url = (Invoke-Eval $ws 'location.href')
  Write-Output "CF-MOVE: NOT CLEARED title=$title url=$url"
  exit 2
}
