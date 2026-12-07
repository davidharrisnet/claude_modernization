<#
.SYNOPSIS
    Checks that everything needed to build, run and seed the legacy Web Forms app, and to build
    the upgraded app, is present. Returns one object per check: Area, Check, Status, Detail.
    Status is "ok", "missing" (blocks readiness) or "warn".

.EXAMPLE
    .\Test-Toolchain.ps1 -Target .\targets\master-antique-repair | Format-Table
#>
[CmdletBinding()]
param([Parameter(Mandatory = $true)][string]$Target)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target
$results = New-Object System.Collections.Generic.List[object]

function Add-Result([string]$area, [string]$check, [bool]$ok, [string]$detail, [switch]$WarnOnly) {
    $status = "ok"
    if (-not $ok) { if ($WarnOnly) { $status = "warn" } else { $status = "missing" } }
    $results.Add([pscustomobject]@{ Area = $area; Check = $check; Status = $status; Detail = $detail })
}

# --- Legacy source ---
$repoOk = Test-Path $cfg.LegacyRepoPath
Add-Result "legacy" "Legacy repo" $repoOk $cfg.LegacyRepoPath
$siteDir = Resolve-TargetPath $cfg.LegacyRepoPath $cfg.legacy.siteDir
$webConfig = Join-Path $siteDir "Web.config"
Add-Result "legacy" "Site folder with Web.config" (Test-Path $webConfig) $siteDir
if (Test-Path $webConfig) {
    [xml]$xml = Get-Content $webConfig -Raw
    $cs = $xml.configuration.connectionStrings.add | Where-Object { $_.name -eq $cfg.legacy.connectionStringName }
    Add-Result "legacy" "Connection string '$($cfg.legacy.connectionStringName)'" ([bool]$cs) "in Web.config"
}
if ($cfg.legacy.packagesDir) {
    $pk = Resolve-TargetPath $cfg.LegacyRepoPath $cfg.legacy.packagesDir
    $restored = (Test-Path $pk) -and @(Get-ChildItem $pk -Directory -ErrorAction SilentlyContinue).Count -gt 0
    Add-Result "legacy" "NuGet packages restored" $restored "$pk (restore with nuget restore / Visual Studio if missing)"
}
foreach ($proj in @($cfg.legacy.build.projects)) {
    if ($proj) { Add-Result "legacy" "Project $([System.IO.Path]::GetFileName($proj))" (Test-Path (Resolve-TargetPath $cfg.LegacyRepoPath $proj)) $proj }
}

# --- Legacy toolchain ---
$msbuild = Find-MSBuild $cfg
Add-Result "legacy-tools" "MSBuild (.NET Framework)" ([bool]$msbuild) $(if ($msbuild) { $msbuild } else { "install Visual Studio or Build Tools; set toolchain.msbuild" })
$fx = $cfg.toolchain.netFramework
if ($fx) {
    $pack = Join-Path ${env:ProgramFiles(x86)} "Reference Assemblies\Microsoft\Framework\.NETFramework\$fx"
    Add-Result "legacy-tools" ".NET Framework $fx targeting pack" (Test-Path $pack) $pack
}
$iis = Get-IisExpressPath $cfg
Add-Result "legacy-tools" "IIS Express" (Test-Path $iis) $iis

# --- Database ---
$localDb = Get-Command SqlLocalDB.exe -ErrorAction SilentlyContinue
if ($cfg.database.server -match '^\(localdb\)\\(.+)$') {
    $instance = $Matches[1]
    Add-Result "database" "SqlLocalDB.exe" ([bool]$localDb) $(if ($localDb) { $localDb.Source } else { "install SQL Server Express LocalDB" })
    if ($localDb) {
        $names = & SqlLocalDB.exe info
        Add-Result "database" "LocalDB instance '$instance'" ($names -contains $instance) ($names -join ", ")
    }
}
$sqlcmdName = "sqlcmd"
if ($cfg.database.sqlcmd) { $sqlcmdName = $cfg.database.sqlcmd }
$sqlcmd = Get-Command $sqlcmdName -ErrorAction SilentlyContinue
Add-Result "database" "sqlcmd" ([bool]$sqlcmd) $(if ($sqlcmd) { $sqlcmd.Source } else { "install SQL Server command-line tools" })
if ($sqlcmd) {
    try { Start-LocalDbIfNeeded $cfg.database.server; Invoke-Sql -Config $cfg -Query "SELECT 1" | Out-Null; $conn = $true } catch { $conn = $false }
    Add-Result "database" "Connect to $($cfg.database.server)" $conn "Windows authentication"
}
if (-not $cfg.database.namePrefix.StartsWith("harness_")) { Add-Result "database" "namePrefix starts with harness_" $false $cfg.database.namePrefix }

# --- Upgrade (target) toolchain ---
$dotnet = $null
if ($cfg.toolchain.dotnet) { $dotnet = [Environment]::ExpandEnvironmentVariables($cfg.toolchain.dotnet) }
if (-not $dotnet -or -not (Test-Path $dotnet)) {
    $c = Get-Command dotnet.exe -ErrorAction SilentlyContinue
    if ($c) { $dotnet = $c.Source } else { $dotnet = Join-Path $env:LOCALAPPDATA "Microsoft\dotnet\dotnet.exe" }
}
if (Test-Path $dotnet) {
    $sdks = @(& $dotnet --list-sdks)
    $want = $cfg.toolchain.dotnetSdk
    $has = $true
    if ($want) { $has = [bool]($sdks | Where-Object { $_.StartsWith("$want") }) }
    Add-Result "upgrade-tools" ".NET SDK $want" $has "$dotnet : $($sdks -join '; ')"
} else {
    Add-Result "upgrade-tools" ".NET SDK $($cfg.toolchain.dotnetSdk)" $false "not found; install with dotnet-install.ps1 -Channel <version> (no admin) or winget"
}
if ($cfg.toolchain.browser -eq "msedge") {
    $edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    Add-Result "upgrade-tools" "Microsoft Edge (Playwright channel)" ([bool]$edge) $(if ($edge) { $edge } else { "install Edge or change toolchain.browser" })
}

return $results
