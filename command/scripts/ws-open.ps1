# ws-open.ps1 <Workspace> [-IncludeDriver]
# Boot a workspace. Model: set up each servitor's tmux session HEADLESS,
# then — by default — attach a VISIBLE window to it. An instance is never left invisible.
# The working attach recipe is a direct `wsl -e tmux attach` (no bash -lc nesting, which
# silently fails to attach).
#
# Reads the boot plan from ws-common.sh (via wsl): role, agent, dir, title, tmux-wrapper, client-cmd.
param(
  [Parameter(Mandatory = $true)][string] $Workspace,
  [switch] $IncludeDriver
)
$ErrorActionPreference = "Stop"

# ===================== CONFIG =====================
$AttachLiveWindows = $true   # $true : after headless-create, open+attach a visible window per session.
                             # $false: create sessions headless only (no windows).
# =================================================

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$wslDir = (wsl.exe wslpath ("'" + $scriptDir + "'")).Trim()

$plan = wsl.exe bash -lc "cd '$wslDir' && source ./ws-common.sh && ws_boot_plan '$Workspace'"
if (-not $plan) { Write-Error "no boot plan for workspace '$Workspace' (unknown workspace or empty members)"; exit 1 }

foreach ($line in $plan) {
  if (-not $line) { continue }
  $p = $line -split "`t"
  if ($p.Count -lt 6) { continue }
  $role = $p[0]; $agent = $p[1]; $dir = $p[2]; $title = $p[3]; $tmux = $p[4]; $client = $p[5]

  if ($role -eq "command" -and -not $IncludeDriver) {
    Write-Host "skip driver $title (use -IncludeDriver to relaunch)"
    continue
  }

  if ($tmux -ne "—" -and $tmux -ne "") {
    # --- servitor: ensure a HEADLESS tmux session running the client ---
    wsl.exe -e tmux has-session -t $tmux 2>$null
    if ($LASTEXITCODE -ne 0) {
      # create detached shell in dir, then start the client (separate-Enter rule)
      $create = "tmux new-session -d -s '$tmux' -c '$dir'; sleep 1; tmux send-keys -t '$tmux' '$client'; sleep 1; tmux send-keys -t '$tmux' Enter"
      wsl.exe -e bash -lc $create
      Write-Host "created headless session $tmux  ->  $client"
    }
    else {
      Write-Host "session $tmux already up (reusing)"
    }
    # --- attach a visible window (default) ---
    if ($AttachLiveWindows) {
      Start-Process wsl.exe -ArgumentList "-e", "tmux", "attach", "-t", $tmux
      Write-Host "attached visible window -> $tmux"
    }
  }
  else {
    # --- driver / no-wrapper instance: open a plain window running the client ---
    if ($AttachLiveWindows) {
      Start-Process wsl.exe -ArgumentList "-e", "bash", "-lic", "cd '$dir' && $client"
      Write-Host "opened window -> $title ($client)"
    }
    else {
      Write-Host "skip $title (no tmux wrapper, AttachLiveWindows off)"
    }
  }
}

Write-Host ""
if ($AttachLiveWindows) { Write-Host "Windows up + attached." } else { Write-Host "Sessions created headless (AttachLiveWindows off)." }
Write-Host "From the driver, wire servator comms:  bash command/scripts/ws-link.sh $Workspace"
