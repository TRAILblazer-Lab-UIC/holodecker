# Holosmith Compute Node installer (Windows)
#   powershell -ExecutionPolicy Bypass -File install.ps1 [-Name "My PC"] [-Lan] [-Stub] [-NoService]
# Shares this PC's Ollama / OpenAI-compatible LLMs with Holosmith apps over Tailscale or LAN.
# Image->3D (TRELLIS.2) is Linux/macOS-first: on Windows run it in WSL2 (bash install.sh inside
# WSL) or plug any generator in via the HS_GEN3D_ENTRY environment variable.
param([string]$Name = $env:COMPUTERNAME, [switch]$Lan, [switch]$Stub, [switch]$NoService, [int]$Port = 47501)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (Get-Command py -ErrorAction SilentlyContinue) { $pyCmd = @("py", "-3") } else { $pyCmd = @("python") }
if (-not (Test-Path ".venv")) { & $pyCmd[0] $pyCmd[1..9] -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -q --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -q -r requirements.txt
$nodeArgs = @("node_server.py", "--port", "$Port", "--name", "`"$Name`"")
if ($Lan) { $nodeArgs += "--lan" }; if ($Stub) { $nodeArgs += "--stub" }
$cmd = "`"$PSScriptRoot\.venv\Scripts\python.exe`" " + ($nodeArgs -join " ")
Set-Content -Path run_node.cmd -Value "@echo off`r`ncd /d `"$PSScriptRoot`"`r`n$cmd" -Encoding ascii
if (-not $NoService) {
  $action = New-ScheduledTaskAction -Execute "$PSScriptRoot\run_node.cmd"
  $trigger = New-ScheduledTaskTrigger -AtLogOn
  Register-ScheduledTask -TaskName "Holosmith Node" -Action $action -Trigger $trigger -Force | Out-Null
  Start-ScheduledTask -TaskName "Holosmith Node"
  Write-Host "==> Scheduled task 'Holosmith Node' installed and started (runs at logon)."
} else { Write-Host "==> Start manually with run_node.cmd" }
Write-Host "`nPairing string (paste into Holosmith > Settings > Setup > Compute nodes):"
& .\.venv\Scripts\python.exe node_server.py --pairing --port $Port --name "$Name"
