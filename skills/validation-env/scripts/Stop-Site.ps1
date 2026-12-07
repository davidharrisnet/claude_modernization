<#
.SYNOPSIS
    Stops a site started by Start-LegacySite.ps1 (by its recorded process id, so other
    IIS Express instances are left alone).
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [string]$Label = "legacy"
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target
$statePath = Get-RunStatePath $cfg $Label
if (-not (Test-Path $statePath)) { Write-Host "'$Label' is not running."; return }

$state = Get-Content $statePath -Raw | ConvertFrom-Json
$proc = Get-Process -Id $state.pid -ErrorAction SilentlyContinue
if ($proc) { Stop-Process -Id $state.pid -Force; $proc.WaitForExit(10000) | Out-Null }
Remove-Item $statePath -Force
Write-Host "Stopped '$Label' (pid $($state.pid))."
