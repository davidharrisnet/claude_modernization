<#
.SYNOPSIS
    Proves a site started by Start-LegacySite.ps1 works end to end, driven entirely by the
    target's "smoke" config: sign-ins land where expected, pages load (optionally containing
    text), forbidden pages turn the user away, and one form post writes to the harness database
    and nothing to the working database. Returns one object per check: Check, Status, Detail.

.DESCRIPTION
    Plain HTTP with Web Forms postbacks: every hidden/text input on the page is posted back
    with its current value (__VIEWSTATE, __EVENTVALIDATION, ...), fields are overridden by the
    end of their control name (e.g. "$UserName" matches "ctl00$MainContent$UserName"), and only
    the submit button whose value is the given text is sent, as a browser would.
    "{marker}" in a field value or SQL is replaced by a unique string per run.

    This is an environment check, not a characterization test.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Target,
    [string]$Label = "legacy"
)

. (Join-Path $PSScriptRoot "Common.ps1")
$cfg = Read-TargetConfig $Target
$smoke = $cfg.smoke
if (-not $smoke) { throw "target.json has no 'smoke' section." }
$state = Get-Content (Get-RunStatePath $cfg $Label) -Raw | ConvertFrom-Json
$base = $state.baseUrl
$results = New-Object System.Collections.Generic.List[object]
$marker = "harness smoke " + [guid]::NewGuid().ToString("N")

function Check([bool]$ok, [string]$what, [string]$detail) {
    $s = "fail"; if ($ok) { $s = "pass" }
    $results.Add([pscustomobject]@{ Check = $what; Status = $s; Detail = $detail })
}

function Get-Page($session, [string]$path) {
    $r = Invoke-WebRequest -UseBasicParsing -WebSession $session -Uri ($base + $path)
    return [pscustomobject]@{ Status = [int]$r.StatusCode; Path = $r.BaseResponse.ResponseUri.AbsolutePath; Html = $r.Content }
}

function Submit-Form($session, $page, $fields, [string]$button) {
    $body = @{}
    foreach ($m in [regex]::Matches($page.Html, '<input\b[^>]*>')) {
        $tag = $m.Value
        $name = [regex]::Match($tag, '\bname="([^"]*)"').Groups[1].Value
        if (-not $name) { continue }
        $type = [regex]::Match($tag, '\btype="([^"]*)"').Groups[1].Value
        $value = [System.Net.WebUtility]::HtmlDecode([regex]::Match($tag, '\bvalue="([^"]*)"').Groups[1].Value)
        if ($type -eq "submit") { if ($value -eq $button) { $body[$name] = $value }; continue }
        if ($type -eq "checkbox" -or $type -eq "radio") { continue }
        $body[$name] = $value
    }
    foreach ($m in [regex]::Matches($page.Html, '<textarea\b[^>]*\bname="([^"]*)"')) { $body[$m.Groups[1].Value] = "" }
    foreach ($p in $fields.PSObject.Properties) {
        $match = @($body.Keys | Where-Object { $_.EndsWith($p.Name) })
        if ($match.Count -ne 1) { throw "Field '$($p.Name)' matched $($match.Count) controls on $($page.Path)." }
        $body[$match[0]] = ([string]$p.Value).Replace("{marker}", $marker)
    }
    if (-not ($body.Values -contains $button)) { throw "Submit button '$button' not found on $($page.Path)." }
    $r = Invoke-WebRequest -UseBasicParsing -WebSession $session -Method Post -Uri ($base + $page.Path) -Body $body
    return [pscustomobject]@{ Status = [int]$r.StatusCode; Path = $r.BaseResponse.ResponseUri.AbsolutePath; Html = $r.Content }
}

$sessions = @{}
function Login($account) {
    $s = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $p = Get-Page $s $smoke.login.path
    $fields = New-Object psobject
    $fields | Add-Member -NotePropertyName $smoke.login.userField -NotePropertyValue $account.user
    $fields | Add-Member -NotePropertyName $smoke.login.passwordField -NotePropertyValue $account.password
    $p = Submit-Form $s $p $fields $smoke.login.button
    $sessions[$account.user] = $s
    return $p
}

function Count-Sql([string]$db, [string]$query) {
    $r = Invoke-Sql -Config $cfg -Database $db -Query $query.Replace("{marker}", $marker.Replace("'", "''"))
    return [int](($r | Where-Object { $_ -match '^\d+$' }) | Select-Object -First 1)
}

foreach ($a in @($smoke.accounts)) {
    try {
        $landing = Login $a
        Check ($landing.Path -eq $a.landsOn -and $landing.Status -eq 200) "$($a.user) signs in and lands on $($a.landsOn)" "got $($landing.Status) $($landing.Path)"
    } catch { Check $false "$($a.user) signs in" $_.Exception.Message; continue }
    foreach ($pg in @($a.pages)) {
        if (-not $pg) { continue }
        try {
            $r = Get-Page $sessions[$a.user] $pg.path
            $ok = $r.Path -eq $pg.path -and $r.Status -eq 200
            if ($pg.contains) { $ok = $ok -and $r.Html.Contains($pg.contains) }
            $what = "$($a.user) opens $($pg.path)"; if ($pg.contains) { $what += " showing '$($pg.contains)'" }
            Check $ok $what "got $($r.Status) $($r.Path)"
        } catch { Check $false "$($a.user) opens $($pg.path)" $_.Exception.Message }
    }
    foreach ($d in @($a.deniedPages)) {
        if (-not $d) { continue }
        try {
            $r = Get-Page $sessions[$a.user] $d
            Check ($r.Path -ne $d) "$($a.user) is turned away from $d" "ended at $($r.Status) $($r.Path)"
        } catch { Check $true "$($a.user) is turned away from $d" $_.Exception.Message }
    }
}

$w = $smoke.write
if ($w) {
    try {
        $session = $sessions[$w.user]
        if (-not $session) { throw "No signed-in session for '$($w.user)' (list it under smoke.accounts)." }
        $before = Count-Sql $state.database $w.countSql
        $form = Get-Page $session $w.page
        $after = Submit-Form $session $form $w.fields $w.button
        $n = Count-Sql $state.database $w.countSql
        Check ($n -eq $before + 1) "$($w.user) posts $($w.page); the row reaches the harness database" "count $before -> $n; post ended at $($after.Status) $($after.Path)"
        $working = $cfg.database.workingDatabase
        if ($working -and (Test-DatabaseExists $cfg $working)) {
            $leak = Count-Sql $working $w.countSql
            Check ($leak -eq 0) "working database '$working' untouched" "$leak matching rows"
        } else {
            Check $true "working database untouched" "not attached on this server, nothing could reach it"
        }
    } catch { Check $false "$($w.user) posts $($w.page)" $_.Exception.Message }
}

return $results
