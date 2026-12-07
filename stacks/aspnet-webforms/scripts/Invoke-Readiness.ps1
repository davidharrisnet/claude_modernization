<#
.SYNOPSIS
    Runs the readiness gate for an ASP.NET Web Forms target and writes targets\<t>\readiness.md.

.DESCRIPTION
    1. Toolchain and source checks (Test-Toolchain.ps1). Anything "missing" stops here.
    2. Snapshot: seed a fresh harness database with the legacy app's own seed tooling, back it up.
    3. Restore the snapshot and record per-table row counts.
    4. Start the legacy site from a copy against it and run the config-driven smoke test.
    5. Stop the site, restore again, and check the row counts match step 3 (repeatable start).
    The report ends in READY or BLOCKED. Exit code 0 = READY, 1 = BLOCKED.

.EXAMPLE
    .\stacks\aspnet-webforms\scripts\Invoke-Readiness.ps1 -Target .\targets\master-antique-repair
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [switch]$ReuseSnapshot
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target
$label = "readiness"
$blockers = New-Object System.Collections.Generic.List[string]
$started = Get-Date

function Get-RowCounts([string]$db) {
    $rows = Invoke-Sql -Config $cfg -Database $db -Query @"
SELECT t.name + '=' + CAST(SUM(p.rows) AS varchar(20)) FROM sys.tables t
JOIN sys.partitions p ON p.object_id = t.object_id AND p.index_id IN (0,1)
GROUP BY t.name ORDER BY t.name
"@
    return @($rows | Where-Object { $_ -match '=' })
}

function Format-Table-Md($items, [string[]]$cols) {
    # Parenthesized: in PowerShell the comma operator binds tighter than +.
    $lines = @(("| " + ($cols -join " | ") + " |"), ("|" + (($cols | ForEach-Object { "---" }) -join "|") + "|"))
    foreach ($i in $items) { $lines += "| " + (($cols | ForEach-Object { ([string]$i.$_).Replace("|", "\|") }) -join " | ") + " |" }
    return $lines
}

# 1. Toolchain
Write-Host "== Toolchain"
$tool = & (Join-Path $PSScriptRoot "Test-Toolchain.ps1") -Target $Target
$tool | ForEach-Object { Write-Host ("{0,-8} {1}" -f $_.Status, $_.Check) }
$tool | Where-Object { $_.Status -eq "missing" } | ForEach-Object { $blockers.Add("Toolchain: $($_.Check) - $($_.Detail)") }

$snapInfo = $null; $counts1 = @(); $counts2 = @(); $smoke = @(); $errorText = $null
if ($blockers.Count -eq 0) {
    try {
        # 2. Snapshot
        $snapJson = Join-Path (Join-Path $cfg.WorkDir "snapshots") "seed.json"
        if (-not ($ReuseSnapshot -and (Test-Path (Get-SnapshotPath $cfg)))) {
            Write-Host "== Snapshot"
            & (Join-Path $PSScriptRoot "New-Snapshot.ps1") -Target $Target | Out-Host
        }
        $snapInfo = Get-Content $snapJson -Raw | ConvertFrom-Json

        # 3. Restore
        Write-Host "== Restore"
        $db = & (Join-Path $PSScriptRoot "Restore-Snapshot.ps1") -Target $Target -Name $label
        $counts1 = Get-RowCounts $db

        # 4. Start + smoke
        Write-Host "== Start legacy site"
        & (Join-Path $PSScriptRoot "Start-LegacySite.ps1") -Target $Target -Database $db -Label $label | Out-Host
        try {
            Write-Host "== Smoke test"
            $smoke = & (Join-Path $PSScriptRoot "Invoke-SmokeTest.ps1") -Target $Target -Label $label
            $smoke | ForEach-Object { Write-Host ("{0,-5} {1}" -f $_.Status, $_.Check) }
        } finally {
            & (Join-Path $PSScriptRoot "Stop-Site.ps1") -Target $Target -Label $label | Out-Host
        }
        $smoke | Where-Object { $_.Status -ne "pass" } | ForEach-Object { $blockers.Add("Smoke: $($_.Check) - $($_.Detail)") }

        # 5. Repeatable start
        Write-Host "== Restore again"
        $db = & (Join-Path $PSScriptRoot "Restore-Snapshot.ps1") -Target $Target -Name $label
        $counts2 = Get-RowCounts $db
        if (($counts1 -join ";") -ne ($counts2 -join ";")) { $blockers.Add("Restore is not repeatable: row counts differ between two restores.") }
        Remove-HarnessDatabase $cfg $db
    } catch {
        $errorText = $_.Exception.Message
        $blockers.Add("Error: $errorText")
    }
}

# Report
$verdict = "READY"; if ($blockers.Count -gt 0) { $verdict = "BLOCKED" }
$md = New-Object System.Collections.Generic.List[string]
$md.Add("# Readiness: $($cfg.name)")
$md.Add("")
$md.Add("**Verdict: $verdict**  ")
$md.Add("Run $($started.ToString('yyyy-MM-dd HH:mm')) on $env:COMPUTERNAME, stack ``$($cfg.stack)``, by ``stacks/$($cfg.stack)/scripts/Invoke-Readiness.ps1``.")
if ($snapInfo) { $md.Add("Legacy commit ``$($snapInfo.legacyCommit)``$(if ($snapInfo.legacyDirty) { ' (tracked files modified)' })."); }
$md.Add("")
if ($blockers.Count -gt 0) {
    $md.Add("## Blockers"); $md.Add("")
    foreach ($b in $blockers) { $md.Add("- $b") }
    $md.Add("")
}
$md.Add("## Toolchain and source"); $md.Add("")
foreach ($l in (Format-Table-Md $tool @("Area", "Check", "Status", "Detail"))) { $md.Add($l) }
$md.Add("")
if ($snapInfo) {
    $md.Add("## Snapshot"); $md.Add("")
    $md.Add("Seeded with the legacy app's own tooling: ``$($snapInfo.seedCommand)``, created $($snapInfo.createdAt).")
    $md.Add(""); $md.Add("Row counts after restore: " + (($counts1 | ForEach-Object { "``$_``" }) -join ", ") + ".")
    $md.Add("")
}
if (@($smoke).Count -gt 0) {
    $md.Add("## Smoke test (legacy site from a copy, harness database)"); $md.Add("")
    foreach ($l in (Format-Table-Md $smoke @("Check", "Status", "Detail"))) { $md.Add($l) }
    $md.Add("")
}
if (@($counts2).Count -gt 0) {
    $same = ($counts1 -join ";") -eq ($counts2 -join ";")
    $md.Add("## Repeatable start"); $md.Add("")
    $md.Add($(if ($same) { "A second restore after the smoke test's write gave identical row counts in every table." } else { "A second restore gave different row counts: " + ($counts2 -join ", ") }))
    $md.Add("")
}
$reportPath = Join-Path $cfg.TargetDir "readiness.md"
$md | Set-Content -Encoding UTF8 $reportPath

Write-Host "== $verdict - report: $reportPath"
if ($verdict -ne "READY") { exit 1 }
