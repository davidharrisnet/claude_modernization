<#
.SYNOPSIS
    Starts the legacy web site under IIS Express against a harness database, without changing
    anything in the legacy repo.

.DESCRIPTION
    1. Mirrors the legacy site folder into work\sites\<Label> (skipping legacy.excludeDirs).
    2. Builds each class library in legacy.build.projects with MSBuild into work\build and
       copies its assembly (and .pdb) into the copy's Bin. A classic "Website" project has no
       .csproj: Visual Studio normally does this copy through the .sln's ProjectReferences.
       MSBuild still writes the projects' own obj\ folders, which are gitignored build output.
    3. Rewrites the copy's Web.config connection string legacy.connectionStringName using
       database.connectionStringTemplate, pointed at -Database.
    4. Starts IIS Express on the copy, waits until legacy.readyPath answers, and records the
       process in work\run\<Label>.json so Stop-Site.ps1 can stop exactly this instance.

    The code that runs is the legacy code; only that one config value differs.

.EXAMPLE
    .\Start-LegacySite.ps1 -Target .\targets\master-antique-repair -Database harness_mar_legacy
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [Parameter(Mandatory = $true)][string]$Database,
    [string]$Label = "legacy",
    [int]$Port = 0,
    # Reuse the site copy from an earlier start (same database): only start IIS Express.
    [switch]$SkipPrepare
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target
Assert-HarnessDbName $Database
if (-not (Test-DatabaseExists $cfg $Database)) { throw "Database '$Database' does not exist. Restore a snapshot first." }
if ($Port -eq 0) { $Port = [int]$cfg.legacy.port }

$statePath = Get-RunStatePath $cfg $Label
if (Test-Path $statePath) { throw "'$Label' looks like it is already running (see $statePath). Stop it with Stop-Site.ps1 first." }
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { throw "Port $Port is already in use." }

# 1. Copy the site.
$source = Resolve-TargetPath $cfg.LegacyRepoPath $cfg.legacy.siteDir
$copy = Join-Path (Join-Path $cfg.WorkDir "sites") $Label
if ($SkipPrepare -and -not (Test-Path (Join-Path $copy "Web.config"))) { $SkipPrepare = $false }
if (-not $SkipPrepare) {
New-Item -ItemType Directory -Force $copy | Out-Null
$exclude = @($cfg.legacy.excludeDirs | ForEach-Object { Join-Path $source $_ })
& robocopy $source $copy /MIR /NFL /NDL /NJH /NJS /NP /XD @exclude | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy failed (exit $LASTEXITCODE)." }
foreach ($d in @($cfg.legacy.excludeDirs)) { New-Item -ItemType Directory -Force (Join-Path $copy $d) | Out-Null }

# 2. Build referenced class libraries into work\build and drop their assemblies into the copy.
$projects = @()
if ($cfg.legacy.build -and $cfg.legacy.build.projects) { $projects = @($cfg.legacy.build.projects) }
if ($projects.Count -gt 0) {
    $msbuild = Find-MSBuild $cfg
    if (-not $msbuild) { throw "MSBuild not found (set toolchain.msbuild in target.json)." }
    $configuration = "Debug"
    if ($cfg.legacy.build.configuration) { $configuration = $cfg.legacy.build.configuration }
    $bin = Join-Path $copy "Bin"
    New-Item -ItemType Directory -Force $bin | Out-Null
    foreach ($proj in $projects) {
        $projPath = Resolve-TargetPath $cfg.LegacyRepoPath $proj
        [xml]$projXml = Get-Content $projPath -Raw
        $assembly = @($projXml.Project.PropertyGroup | ForEach-Object { $_.AssemblyName } | Where-Object { $_ })[0]
        if (-not $assembly) { $assembly = [System.IO.Path]::GetFileNameWithoutExtension($projPath) }
        $outDir = Join-Path (Join-Path $cfg.WorkDir "build") $assembly
        Write-Host "Building $assembly"
        & $msbuild $projPath "/p:Configuration=$configuration" "/p:OutDir=$outDir\" /nologo /v:minimal | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "MSBuild failed for $projPath (exit $LASTEXITCODE)." }
        foreach ($ext in ".dll", ".pdb") {
            $f = Join-Path $outDir "$assembly$ext"
            if (Test-Path $f) { Copy-Item $f $bin -Force }
        }
    }
}

# 3. Point the copy at the harness database.
$webConfig = Join-Path $copy "Web.config"
[xml]$xml = Get-Content $webConfig -Raw
$node = $xml.configuration.connectionStrings.add | Where-Object { $_.name -eq $cfg.legacy.connectionStringName }
if (-not $node) { throw "Connection string '$($cfg.legacy.connectionStringName)' not found in $webConfig." }
$node.connectionString = Expand-Template $cfg.database.connectionStringTemplate @{ server = $cfg.database.server; database = $Database }
$xml.Save($webConfig)
}

# 4. Start IIS Express.
$logOut = Join-Path (Split-Path $statePath) "$Label.out.log"
$logErr = Join-Path (Split-Path $statePath) "$Label.err.log"
$iisArgs = "/path:`"$copy`" /port:$Port /clr:v4.0 /systray:false"
$proc = Start-Process -FilePath (Get-IisExpressPath $cfg) -ArgumentList $iisArgs -PassThru -WindowStyle Hidden `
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
