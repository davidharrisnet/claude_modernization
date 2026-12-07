<#
.SYNOPSIS
    Starts the legacy web site under IIS Express against a harness database, without changing
    anything in the legacy repo.

.DESCRIPTION
    1. Runs the target's legacy.buildCommand in the legacy repo (if any).
    2. Mirrors the legacy site folder into work\sites\<Label> (skipping legacy.excludeDirs).
    3. Rewrites the copy's Web.config connection string legacy.connectionStringName using
       database.connectionStringTemplate, pointed at -Database.
    4. Starts IIS Express on the copy, waits until it answers, and records the process in
       work\run\<Label>.json so Stop-Site.ps1 can stop exactly this instance.

    The code that runs is the legacy code byte for byte; only that one config value differs.

.EXAMPLE
    .\Start-LegacySite.ps1 -Target ..\..\..\targets\master-antique-repair -Database harness_mar_legacy
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [Parameter(Mandatory = $true)][string]$Database,
    [string]$Label = "legacy",
    [int]$Port = 0
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target
Assert-HarnessDbName $Database
if (-not (Test-DatabaseExists $cfg $Database)) { throw "Database '$Database' does not exist. Restore a snapshot first." }
if ($Port -eq 0) { $Port = [int]$cfg.legacy.port }

$statePath = Get-RunStatePath $cfg $Label
if (Test-Path $statePath) { throw "'$Label' looks like it is already running (see $statePath). Stop it with Stop-Site.ps1 first." }
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { throw "Port $Port is already in use." }

if ($cfg.legacy.buildCommand) {
    Push-Location $cfg.LegacyRepoPath
    try {
        Write-Host "Building: $($cfg.legacy.buildCommand)"
        & cmd.exe /c $cfg.legacy.buildCommand
        if ($LASTEXITCODE -ne 0) { throw "Build command failed (exit $LASTEXITCODE)." }
    } finally { Pop-Location }
}

$source = Resolve-TargetPath $cfg.LegacyRepoPath $cfg.legacy.siteDir
$copy = Join-Path (Join-Path $cfg.WorkDir "sites") $Label
New-Item -ItemType Directory -Force $copy | Out-Null
$exclude = @($cfg.legacy.excludeDirs | ForEach-Object { Join-Path $source $_ })
& robocopy $source $copy /MIR /NFL /NDL /NJH /NJS /NP /XD @exclude | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy failed (exit $LASTEXITCODE)." }
foreach ($d in @($cfg.legacy.excludeDirs)) { New-Item -ItemType Directory -Force (Join-Path $copy $d) | Out-Null }

$webConfig = Join-Path $copy "Web.config"
[xml]$xml = Get-Content $webConfig -Raw
$node = $xml.configuration.connectionStrings.add | Where-Object { $_.name -eq $cfg.legacy.connectionStringName }
if (-not $node) { throw "Connection string '$($cfg.legacy.connectionStringName)' not found in $webConfig." }
$node.connectionString = Expand-Template $cfg.database.connectionStringTemplate @{ server = $cfg.database.server; database = $Database }
$xml.Save($webConfig)

$logOut = Join-Path (Split-Path $statePath) "$Label.out.log"
$logErr = Join-Path (Split-Path $statePath) "$Label.err.log"
$iisArgs = "/path:`"$copy`" /port:$Port /clr:v4.0 /systray:false"
$proc = Start-Process -FilePath $cfg.legacy.iisExpress -ArgumentList $iisArgs -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput $logOut -RedirectStandardError $logErr

$baseUrl = "http://localhost:$Port"
[ordered]@{ label = $Label; pid = $proc.Id; port = $Port; baseUrl = $baseUrl; database = $Database; siteCopy = $copy } |
    ConvertTo-Json | Set-Content -Encoding UTF8 $statePath

try {
    Wait-HttpReady ($baseUrl + $cfg.legacy.readyPath) 180
} catch {
    Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    Remove-Item $statePath -Force
    throw
}
Write-Output $baseUrl
