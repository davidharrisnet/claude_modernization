<#
.SYNOPSIS
    End-to-end proof that the validation environment works for master-antique-repair:
    a site started by Start-LegacySite.ps1 serves signed-in pages and writes only to the
    harness database, never to the legacy app's working database.

.DESCRIPTION
    Plain HTTP with Web Forms postbacks (hidden __VIEWSTATE etc. fields are carried over).
    This is a one-off environment check, not a characterization test; the recorded
    scenarios come later from the inventory.
#>
[CmdletBinding()]
param([string]$Label = "legacy")

$ErrorActionPreference = "Stop"
$targetDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $targetDir "..\..\skills\validation-env\scripts\Common.ps1")
$cfg = Read-TargetConfig $targetDir
$state = Get-Content (Get-RunStatePath $cfg $Label) -Raw | ConvertFrom-Json
$base = $state.baseUrl
$failures = 0

function Check([bool]$ok, [string]$what) {
    if ($ok) { Write-Host "PASS  $what" } else { Write-Host "FAIL  $what"; $script:failures++ }
}

function Get-Page($session, [string]$path) {
    $r = Invoke-WebRequest -UseBasicParsing -WebSession $session -Uri ($base + $path)
    return [pscustomobject]@{ Status = [int]$r.StatusCode; Path = $r.BaseResponse.ResponseUri.AbsolutePath; Html = $r.Content }
}

# Posts the page's form back: every hidden/text input keeps its current value, $fields
# overrides by the end of the control name (e.g. '$UserName'), and only the submit button
# whose value is $button is sent, as a browser would.
function Submit-Form($session, $page, [hashtable]$fields, [string]$button) {
    $body = @{}
    foreach ($m in [regex]::Matches($page.Html, '<input\b[^>]*>')) {
        $tag = $m.Value
        $name = [regex]::Match($tag, '\bname="([^"]*)"').Groups[1].Value
        if (-not $name) { continue }
        $type = [regex]::Match($tag, '\btype="([^"]*)"').Groups[1].Value
        $value = [System.Net.WebUtility]::HtmlDecode([regex]::Match($tag, '\bvalue="([^"]*)"').Groups[1].Value)
        if ($type -eq "submit") { if ($value -eq $button) { $body[$name] = $value } ; continue }
        if ($type -eq "checkbox" -or $type -eq "radio") { continue }
        $body[$name] = $value
    }
    foreach ($m in [regex]::Matches($page.Html, '<textarea\b[^>]*\bname="([^"]*)"')) { $body[$m.Groups[1].Value] = "" }
    foreach ($key in $fields.Keys) {
        $match = @($body.Keys | Where-Object { $_.EndsWith($key) })
        if ($match.Count -ne 1) { throw "Field '$key' matched $($match.Count) controls." }
        $body[$match[0]] = $fields[$key]
    }
    if (-not ($body.Values -contains $button)) { throw "Submit button '$button' not found." }
    $r = Invoke-WebRequest -UseBasicParsing -WebSession $session -Method Post -Uri ($base + $page.Path) -Body $body
    return [pscustomobject]@{ Status = [int]$r.StatusCode; Path = $r.BaseResponse.ResponseUri.AbsolutePath; Html = $r.Content }
}

function Login([string]$user, [string]$password) {
    $s = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $p = Get-Page $s "/Account/Login"
    $p = Submit-Form $s $p @{ '$UserName' = $user; '$Password' = $password } "Log in"
    return @{ Session = $s; Page = $p }
}

function Count-Sql([string]$db, [string]$query) {
    $r = Invoke-Sql -Config $cfg -Database $db -Query $query
    return [int](($r | Where-Object { $_ -match '^\d+$' }) | Select-Object -First 1)
}

Write-Host "Site $base, database $($state.database)"

$m = Login "manager" "ManagerPass123!"
Check ($m.Page.Path -eq "/ManagerView" -and $m.Page.Status -eq 200) "manager login lands on /ManagerView (got $($m.Page.Status) $($m.Page.Path))"
$metrics = Get-Page $m.Session "/Metrics"
Check ($metrics.Path -eq "/Metrics" -and $metrics.Status -eq 200) "manager can open /Metrics (got $($metrics.Status) $($metrics.Path))"
$audit = Get-Page $m.Session "/AuditLogView"
Check ($audit.Path -eq "/AuditLogView" -and $audit.Html -match "CreateTicket") "manager sees seeded audit entries on /AuditLogView"

$c = Login "customer1" "CustomerPass111!"
Check ($c.Page.Path -eq "/CustomerView") "customer1 login lands on /CustomerView (got $($c.Page.Path))"
$denied = Get-Page $c.Session "/ManagerView"
Check ($denied.Path -ne "/ManagerView") "customer1 is turned away from /ManagerView (ended at $($denied.Path))"

$marker = "harness smoke test " + [guid]::NewGuid().ToString("N")
$before = Count-Sql $state.database "SELECT COUNT(*) FROM Tickets"
$form = Get-Page $c.Session "/SubmitRepair"
$after = Submit-Form $c.Session $form @{ '$Description' = $marker } "Submit"
Write-Host "      submit returned $($after.Status) $($after.Path)"
$n = Count-Sql $state.database "SELECT COUNT(*) FROM Tickets"
Check ($n -eq $before + 1) "ticket written to harness database ($before -> $n)"
$found = Count-Sql $state.database "SELECT COUNT(*) FROM Tickets WHERE Description = N'$marker'"
Check ($found -eq 1) "harness database holds the submitted description"

$working = $cfg.database.workingDatabase
if ($working -and (Test-DatabaseExists $cfg $working)) {
    $leak = Count-Sql $working "SELECT COUNT(*) FROM Tickets WHERE Description = N'$marker'"
    Check ($leak -eq 0) "working database '$working' untouched"
} else {
    Write-Host "SKIP  working database not attached, nothing to compare"
}

if ($failures -gt 0) { Write-Host "$failures check(s) failed."; exit 1 }
Write-Host "All checks passed."
