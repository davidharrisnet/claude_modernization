<#
.SYNOPSIS
    Restores a snapshot into a fresh harness database, replacing any earlier copy.

.DESCRIPTION
    The database is named <database.namePrefix>_<Name> (for example harness_mar_legacy) and its
    files go in the target's work\db folder. Run once per app per scenario so every run starts
    from byte-identical data. Prints the database name.

.EXAMPLE
    .\Restore-Snapshot.ps1 -Target ..\..\..\targets\master-antique-repair -Name legacy
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [Parameter(Mandatory = $true)][string]$Name,
    [string]$Snapshot = "seed"
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target

$db = "$($cfg.database.namePrefix)_$Name"
Assert-HarnessDbName $db
$bak = Get-SnapshotPath $cfg $Snapshot
if (-not (Test-Path $bak)) { throw "Snapshot '$bak' not found. Run New-Snapshot.ps1 first." }
$dataDir = Join-Path $cfg.WorkDir "db"
New-Item -ItemType Directory -Force $dataDir | Out-Null

Start-LocalDbIfNeeded $cfg.database.server
Remove-HarnessDatabase $cfg $db
Get-ChildItem $dataDir -Filter "$db.*" -ErrorAction SilentlyContinue | Remove-Item -Force
Get-ChildItem $dataDir -Filter "${db}_log.*" -ErrorAction SilentlyContinue | Remove-Item -Force

# Logical file names come from the backup; -s "|" makes the first two columns easy to split.
$sqlcmd = "sqlcmd"
if ($cfg.database.sqlcmd) { $sqlcmd = $cfg.database.sqlcmd }
$rows = & $sqlcmd -S $cfg.database.server -E -b -h -1 -W -s "|" -Q "RESTORE FILELISTONLY FROM DISK = N'$bak'"
if ($LASTEXITCODE -ne 0) { throw "RESTORE FILELISTONLY failed: $rows" }

$moves = @()
foreach ($row in $rows) {
    $cols = $row -split '\|'
    if ($cols.Count -lt 3) { continue }
    $logical = $cols[0]; $type = $cols[2]
    if ($type -eq "L") { $file = Join-Path $dataDir "${db}_log.ldf" } else { $file = Join-Path $dataDir "$db.mdf" }
    $moves += "MOVE N'$logical' TO N'$file'"
}
if ($moves.Count -lt 2) { throw "Could not read the file list of '$bak'." }

Invoke-Sql -Config $cfg -Query "RESTORE DATABASE [$db] FROM DISK = N'$bak' WITH $($moves -join ', '), RECOVERY;" | Out-Null
Write-Output $db
