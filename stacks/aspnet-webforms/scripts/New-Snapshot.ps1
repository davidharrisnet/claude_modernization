<#
.SYNOPSIS
    Builds a fresh, seeded database with the target's own seed command and saves it as a
    backup (the snapshot) that every validation run restores from.

.DESCRIPTION
    1. Drops the harness seed database if it exists (harness_* names only).
    2. Runs the target's database.seedCommand in the legacy repo, with {database}, {dataDir}
       and {server} filled in, so the seed creates a new catalog under this target's work
       folder instead of the legacy app's working database.
    3. Backs that catalog up to work\snapshots\<Snapshot>.bak, writes <Snapshot>.json with
       provenance (legacy commit, time), and drops the seed catalog again.

.EXAMPLE
    .\New-Snapshot.ps1 -Target .\targets\master-antique-repair
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [string]$Snapshot = "seed"
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target

$seedDb = "$($cfg.database.namePrefix)_$Snapshot"
Assert-HarnessDbName $seedDb
$dataDir = Join-Path $cfg.WorkDir "db"
$snapDir = Join-Path $cfg.WorkDir "snapshots"
New-Item -ItemType Directory -Force $dataDir, $snapDir | Out-Null

Start-LocalDbIfNeeded $cfg.database.server
Remove-HarnessDatabase $cfg $seedDb
# Leftover files from an interrupted run would make the seed's AttachDbFilename fail.
Get-ChildItem $dataDir -Filter "$seedDb*" -ErrorAction SilentlyContinue | Remove-Item -Force

$values = @{ database = $seedDb; dataDir = $dataDir; server = $cfg.database.server }
$command = Expand-Template $cfg.database.seedCommand $values

$oldPath = $env:PATH
try {
    # Legacy seed tooling often calls msbuild by bare name; put the discovered one on PATH.
    $msbuild = Find-MSBuild $cfg
    if ($msbuild) { $env:PATH = "$(Split-Path $msbuild);$env:PATH" }
    foreach ($p in @($cfg.database.pathPrepend)) { if ($p) { $env:PATH = "$p;$env:PATH" } }
    Push-Location $cfg.LegacyRepoPath
    Write-Host "Seeding '$seedDb': $command"
    & cmd.exe /c $command
    if ($LASTEXITCODE -ne 0) { throw "Seed command failed (exit $LASTEXITCODE)." }
} finally {
    Pop-Location
    $env:PATH = $oldPath
}

if (-not (Test-DatabaseExists $cfg $seedDb)) { throw "Seed command finished but database '$seedDb' does not exist." }

$bak = Get-SnapshotPath $cfg $Snapshot
if (Test-Path $bak) { Remove-Item $bak -Force }
Invoke-Sql -Config $cfg -Query "BACKUP DATABASE [$seedDb] TO DISK = N'$bak' WITH COPY_ONLY, INIT;" | Out-Null
Remove-HarnessDatabase $cfg $seedDb

# Read-only git: records which legacy commit produced this snapshot.
$commit = (& git -C $cfg.LegacyRepoPath rev-parse HEAD).Trim()
$dirty = [bool](& git -C $cfg.LegacyRepoPath status --porcelain --untracked-files=no)
[ordered]@{
    snapshot      = $Snapshot
    createdAt     = (Get-Date).ToString("o")
    legacyCommit  = $commit
    legacyDirty   = $dirty
    seedCommand   = $command
} | ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $snapDir "$Snapshot.json")

Write-Host "Snapshot written: $bak (legacy commit $commit)"
