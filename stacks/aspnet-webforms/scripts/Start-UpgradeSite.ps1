<#
.SYNOPSIS
    Starts the upgraded (ASP.NET Core) site against a harness database, without changing
    anything in the upgrade repo.

.DESCRIPTION
    1. Publishes upgrade.webProject into work\sites\<Label> (skipped with -SkipPrepare).
    2. Rewrites the connection string upgrade.connectionStringName in the published
       upgrade.configFile (the app's App.config, which Entity Framework 6 reads) using
       database.connectionStringTemplate.
    3. Starts the app with the .NET SDK's dotnet on upgrade.port, waits for
       legacy.readyPath, and records the process in work\run\<Label>.json.

.EXAMPLE
    .\Start-UpgradeSite.ps1 -Target .\targets\master-antique-repair -Database harness_mar_upgrade
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [Parameter(Mandatory = $true)][string]$Database,
    [string]$Label = "upgrade",
    [int]$Port = 0,
    [switch]$SkipPrepare,
    # Publish from this folder instead of upgrade.repo (used for mutation testing).
    [string]$SourceRepo
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target
Assert-HarnessDbName $Database
if (-not (Test-DatabaseExists $cfg $Database)) { throw "Database '$Database' does not exist. Restore a snapshot first." }
if ($Port -eq 0) { $Port = [int]$cfg.upgrade.port }
$dotnet = Get-DotnetPath $cfg

$statePath = Get-RunStatePath $cfg $Label
if (Test-Path $statePath) { throw "'$Label' looks like it is already running (see $statePath). Stop it with Stop-Site.ps1 first." }
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { throw "Port $Port is already in use." }

$out = Join-Path (Join-Path $cfg.WorkDir "sites") $Label
$configPath = Join-Path $out $cfg.upgrade.configFile
if ($SkipPrepare -and -not (Test-Path $configPath)) { $SkipPrepare = $false }
if (-not $SkipPrepare) {
    $repo = $cfg.UpgradeRepoPath
    if ($SourceRepo) { $repo = (Resolve-Path $SourceRepo).Path }
    $project = Resolve-TargetPath $repo $cfg.upgrade.webProject
    if (Test-Path $out) { Remove-Item -Recurse -Force $out }
    Write-Host "Publishing $project"
    & $dotnet publish $project -c Release -o $out -nologo -v:quiet | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "dotnet publish failed (exit $LASTEXITCODE)." }

    [xml]$xml = Get-Content $configPath -Raw
    $node = $xml.configuration.connectionStrings.add | Where-Object { $_.name -eq $cfg.upgrade.connectionStringName }
    if (-not $node) { throw "Connection string '$($cfg.upgrade.connectionStringName)' not found in $configPath." }
    $node.connectionString = Expand-Template $cfg.database.connectionStringTemplate @{ server = $cfg.database.server; database = $Database }
    $xml.Save($configPath)
}

$logOut = Join-Path (Split-Path $statePath) "$Label.out.log"
$logErr = Join-Path (Split-Path $statePath) "$Label.err.log"
$dll = Join-Path $out $cfg.upgrade.entryAssembly
$baseUrl = "http://localhost:$Port"
$env:ASPNETCORE_ENVIRONMENT = "Production"
$proc = Start-Process -FilePath $dotnet -ArgumentList "`"$dll`" --urls $baseUrl" -WorkingDirectory $out -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput $logOut -RedirectStandardError $logErr

[ordered]@{ label = $Label; pid = $proc.Id; port = $Port; baseUrl = $baseUrl; database = $Database; siteCopy = $out } |
    ConvertTo-Json | Set-Content -Encoding UTF8 $statePath

try {
    Wait-HttpReady ($baseUrl + $cfg.legacy.readyPath) 120
} catch {
    Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    Remove-Item $statePath -Force
    throw
}
Write-Output $baseUrl
