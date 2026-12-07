<#
.SYNOPSIS
    Mutation testing of the characterization tests: applies each mutation in
    targets\<t>\mutations.json to a throw-away copy of the upgrade repo, runs the affected
    scenarios against it, and compares with the legacy recording. A mutant is killed when at
    least one check mismatches. Writes work\mutation-results.json and prints the score.

.EXAMPLE
    .\Invoke-Mutations.ps1 -Target .\targets\master-antique-repair -LegacyRecording .\targets\master-antique-repair\work\rec\legacy-1
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [Parameter(Mandatory = $true)][string]$LegacyRecording,
    [string]$Only = "*"
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target
$dotnet = Get-DotnetPath $cfg
$harness = Join-Path $cfg.WorkDir "harness\fidelity.dll"
$LegacyRecording = (Resolve-Path $LegacyRecording).Path
$mutations = (Get-Content (Join-Path $cfg.TargetDir "mutations.json") -Raw | ConvertFrom-Json).mutations
$results = @()

foreach ($m in $mutations | Where-Object { $_.id -like $Only }) {
    Write-Host "== $($m.id): $($m.what)"
    $copy = Join-Path $cfg.WorkDir "mutants\$($m.id)"
    if (Test-Path $copy) { Remove-Item -Recurse -Force $copy }
    & robocopy $cfg.UpgradeRepoPath $copy /MIR /NFL /NDL /NJH /NJS /NP /XD bin obj .git .vs | Out-Null

    $file = Join-Path $copy $m.file
    $text = [System.IO.File]::ReadAllText($file)
    $regex = New-Object System.Text.RegularExpressions.Regex($m.find)
    if (-not $regex.IsMatch($text)) {
        Write-Warning "pattern not found in $($m.file); mutation not applied"
        $results += [pscustomobject]@{ id = $m.id; what = $m.what; applied = $false; killed = $false; mismatches = 0; checks = 0 }
        continue
    }
    [System.IO.File]::WriteAllText($file, $regex.Replace($text, $m.replace, 1))

    $out = Join-Path $cfg.WorkDir "rec\mutant-$($m.id)"
    & (Join-Path $PSScriptRoot "Invoke-Characterization.ps1") -Target $Target -Side upgrade -OutDir $out -Only $m.scenarios -SourceRepo $copy -SkipBuild *> (Join-Path $cfg.WorkDir "mutant-$($m.id).log")
    $report = Join-Path $cfg.WorkDir "cmp-mutant-$($m.id).json"
    & $dotnet $harness compare -scenarios (Join-Path $cfg.TargetDir "tests") -legacy $LegacyRecording -upgrade $out -masks (Join-Path $cfg.TargetDir "masks.json") -out $report -only $m.scenarios | Out-Null
    $r = Get-Content $report -Raw | ConvertFrom-Json
    $mismatches = @($r.mismatches).Count
    $killed = $mismatches -gt 0
    Write-Host ("   {0}  ({1} of {2} checks mismatched)" -f $(if ($killed) { "KILLED" } else { "SURVIVED" }), $mismatches, $r.total.checks)
    $results += [pscustomobject]@{ id = $m.id; what = $m.what; applied = $true; killed = $killed; mismatches = $mismatches; checks = $r.total.checks; firstMismatch = $(if ($killed) { "$($r.mismatches[0].scenario): $($r.mismatches[0].check)" } else { $null }) }
}

$applied = @($results | Where-Object { $_.applied })
$killedCount = @($applied | Where-Object { $_.killed }).Count
$summary = [ordered]@{ generated = (Get-Date).ToString("s"); mutants = $applied.Count; killed = $killedCount; score = $(if ($applied.Count) { [math]::Round(100.0 * $killedCount / $applied.Count, 1) } else { 0 }); results = $results }
$summary | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 (Join-Path $cfg.WorkDir "mutation-results.json")
Write-Host "Mutation score: $killedCount / $($applied.Count)"
