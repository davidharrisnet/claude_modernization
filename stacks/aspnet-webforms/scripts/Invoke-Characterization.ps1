<#
.SYNOPSIS
    Runs the target's characterization tests against one side (legacy or upgrade) and writes
    a recording folder that tools\fidelity-harness can compare.

.DESCRIPTION
    For every scenario under targets\<t>\tests (sorted by path):
      1. stop the site, restore the snapshot into harness database <namePrefix>_<side>
      2. UI scenario ("steps"): start the site, run `fidelity ui`
         model scenario ("calls"): run the model runner for that side
      3. dump the database (`fidelity dbdump`)
    plus baseline.db.json (the snapshot as restored) once. Every scenario starts from the
    same data and a freshly started process, so in-memory state (throttles, caches) never
    leaks from one scenario into the next.

.EXAMPLE
    .\Invoke-Characterization.ps1 -Target .\targets\master-antique-repair -Side legacy -OutDir .\targets\master-antique-repair\work\rec\legacy-1
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [Parameter(Mandatory = $true)][ValidateSet("legacy", "upgrade")][string]$Side,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [string]$Only = "*",
    [string]$SourceRepo,
    [switch]$SkipBuild,
    # Lets several runs of the same side proceed side by side (own database, site copy, port).
    [string]$Instance = "",
    [int]$PortOffset = 0,
    # Scenario folder; defaults to the target's locked tests (targets\<t>\tests).
    [string]$TestsDir
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target
$dotnet = Get-DotnetPath $cfg
$work = $cfg.WorkDir
$harness = Join-Path $work "harness\fidelity.dll"
$label = "$Side$Instance"
$db = "$($cfg.database.namePrefix)_$Side$Instance"
$port = $(if ($Side -eq "legacy") { [int]$cfg.legacy.port } else { [int]$cfg.upgrade.port }) + $PortOffset
$cs = Expand-Template $cfg.database.connectionStringTemplate @{ server = $cfg.database.server; database = $db }
New-Item -ItemType Directory -Force $OutDir | Out-Null
$OutDir = (Resolve-Path $OutDir).Path

# Tools: harness, and the model runner for this side.
if (-not $SkipBuild) {
    & $dotnet build (Join-Path $cfg.FrameworkRoot "tools\fidelity-harness\FidelityHarness.csproj") -nologo -v:quiet -o (Join-Path $work "harness") | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "harness build failed" }
    $runnerProj = Join-Path $cfg.FrameworkRoot "tools\model-runner\ModelRunner.csproj"
    if ($Side -eq "legacy") {
        & $dotnet build $runnerProj -f net472 -nologo -v:quiet -o (Join-Path $work "runner-legacy$Instance") | Out-Null
    } else {
        $repo = $cfg.UpgradeRepoPath; if ($SourceRepo) { $repo = (Resolve-Path $SourceRepo).Path }
        $dataProj = Resolve-TargetPath $repo $cfg.upgrade.dataProject
        & $dotnet build $runnerProj -f net10.0 "-p:UpgradedProject=$dataProj" -nologo -v:quiet -o (Join-Path $work "runner-upgrade$Instance") | Out-Null
    }
    if ($LASTEXITCODE -ne 0) { throw "model runner build failed" }
}

function Stop-Side { & (Join-Path $PSScriptRoot "Stop-Site.ps1") -Target $Target -Label $label | Out-Null }
function Start-Side([switch]$Prepare) {
    if ($Side -eq "legacy") {
        & (Join-Path $PSScriptRoot "Start-LegacySite.ps1") -Target $Target -Database $db -Label $label -Port $port -SkipPrepare:(-not $Prepare) | Out-Null
    } else {
        $a = @{ Target = $Target; Database = $db; Label = $label; Port = $port; SkipPrepare = (-not $Prepare) }
        if ($SourceRepo) { $a.SourceRepo = $SourceRepo }
        & (Join-Path $PSScriptRoot "Start-UpgradeSite.ps1") @a | Out-Null
    }
    return (Get-Content (Get-RunStatePath $cfg $label) -Raw | ConvertFrom-Json).baseUrl
}
function Restore { & (Join-Path $PSScriptRoot "Restore-Snapshot.ps1") -Target $Target -Name "$Side$Instance" | Out-Null }

Stop-Side
Restore
& $dotnet $harness dbdump -connection $cs -out (Join-Path $OutDir "baseline.db.json")
# Prepare the site once up front (copy/build or publish); this also builds the legacy class
# library the legacy model runner loads.
Start-Side -Prepare | Out-Null
Stop-Side
$prepared = $true

$testsDir = Join-Path $cfg.TargetDir "tests"
if ($TestsDir) { $testsDir = (Resolve-Path $TestsDir).Path }
$files = Get-ChildItem $testsDir -Recurse -Filter *.json | Sort-Object FullName | Where-Object { $_.BaseName -like $Only }
foreach ($f in $files) {
    $scenario = Get-Content $f.FullName -Raw | ConvertFrom-Json
    $name = $scenario.name
    $kind = "ui"; if ($scenario.calls) { $kind = "model" }
    Write-Host ("{0,-6} {1}" -f $kind, $name)

    Stop-Side
    Restore
    [ordered]@{ started = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss"); side = $Side } | ConvertTo-Json |
        Set-Content -Encoding UTF8 (Join-Path $OutDir "$name.meta.json")

    if ($kind -eq "ui") {
        $base = Start-Side -Prepare:(-not $prepared)
        $prepared = $true
        & $dotnet $harness ui -scenario $f.FullName -base-url $base -out (Join-Path $OutDir "$name.ui.json") -browser $cfg.toolchain.browser
        if ($LASTEXITCODE -ne 0) { Write-Warning "ui run failed for $name" }
        Stop-Side
    } else {
        $out = Join-Path $OutDir "$name.model.json"
        if ($Side -eq "legacy") {
            $asm = Join-Path $work ("build\{0}\{0}.dll" -f $cfg.legacy.model.assembly)
            if (-not (Test-Path $asm)) { throw "Legacy assembly $asm not built yet (start the legacy site once)." }
            & (Join-Path $work "runner-legacy$Instance\ModelRunner.exe") -scenario $f.FullName -out $out -connection-name $cfg.legacy.connectionStringName -connection $cs -assembly $asm
        } else {
            & $dotnet (Join-Path $work "runner-upgrade$Instance\ModelRunner.dll") -scenario $f.FullName -out $out -connection-name $cfg.upgrade.connectionStringName -connection $cs
        }
        if ($LASTEXITCODE -ne 0) { Write-Warning "model run failed for $name" }
    }
    & $dotnet $harness dbdump -connection $cs -out (Join-Path $OutDir "$name.db.json")
}
Stop-Side
Write-Host "Recording written to $OutDir"
