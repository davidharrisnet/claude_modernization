# Shared helpers for the validation-env scripts. Dot-source this file; it defines functions only.
# Windows PowerShell 5.1 compatible (no ternaries, no ?? operators).

$ErrorActionPreference = "Stop"

# Every database these scripts create, restore or drop must start with this prefix. It is the
# guard that keeps the harness away from a target's working database, whatever the config says.
$script:HarnessDbPrefix = "harness_"

function Read-TargetConfig {
    param([Parameter(Mandatory = $true)][string]$Target)

    # $Target is a target folder (containing target.json) or the path to target.json itself.
    $configPath = $Target
    if (Test-Path $Target -PathType Container) { $configPath = Join-Path $Target "target.json" }
    if (-not (Test-Path $configPath)) { throw "No target config at '$configPath'." }
    $configPath = (Resolve-Path $configPath).Path
    $targetDir = Split-Path -Parent $configPath

    $cfg = Get-Content $configPath -Raw | ConvertFrom-Json
    # Relative paths in target.json are relative to the target folder.
    $cfg | Add-Member -NotePropertyName TargetDir -NotePropertyValue $targetDir
    $cfg | Add-Member -NotePropertyName WorkDir -NotePropertyValue (Join-Path $targetDir "work")
    $cfg | Add-Member -NotePropertyName LegacyRepoPath -NotePropertyValue (Resolve-TargetPath $targetDir $cfg.legacy.repo)
    if ($cfg.upgrade -and $cfg.upgrade.repo) {
        $cfg | Add-Member -NotePropertyName UpgradeRepoPath -NotePropertyValue (Resolve-TargetPath $targetDir $cfg.upgrade.repo)
    }
    $cfg | Add-Member -NotePropertyName FrameworkRoot -NotePropertyValue ([System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\..\..")))
    return $cfg
}

function Get-DotnetPath {
    # The .NET SDK used for the upgraded app and the framework's own tools.
    param($Config)
    if ($Config.toolchain -and $Config.toolchain.dotnet) {
        $p = [Environment]::ExpandEnvironmentVariables($Config.toolchain.dotnet)
        if (Test-Path $p) { return $p }
    }
    $c = Get-Command dotnet.exe -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    throw "dotnet not found (set toolchain.dotnet in target.json)."
}

function Resolve-TargetPath {
    param([string]$Base, [string]$Path)
    if ([System.IO.Path]::IsPathRooted($Path)) { return [System.IO.Path]::GetFullPath($Path) }
    return [System.IO.Path]::GetFullPath((Join-Path $Base $Path))
}

function Find-MSBuild {
    # The legacy (.NET Framework) MSBuild: config override first, then PATH, then vswhere.
    param($Config)
    if ($Config -and $Config.toolchain -and $Config.toolchain.msbuild -and (Test-Path $Config.toolchain.msbuild)) { return $Config.toolchain.msbuild }
    $onPath = Get-Command msbuild.exe -ErrorAction SilentlyContinue
    if ($onPath) { return $onPath.Source }
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    if (Test-Path $vswhere) {
        $found = & $vswhere -latest -products * -requires Microsoft.Component.MSBuild -find "MSBuild\**\Bin\MSBuild.exe" | Select-Object -First 1
        if ($found) { return $found }
    }
    return $null
}

function Get-IisExpressPath {
    param($Config)
    if ($Config.legacy.iisExpress) { return $Config.legacy.iisExpress }
    return Join-Path $env:ProgramFiles "IIS Express\iisexpress.exe"
}

function Expand-Template {
    # Replaces {name} placeholders with values from a hashtable.
    param([string]$Template, [hashtable]$Values)
    $result = $Template
    foreach ($key in $Values.Keys) { $result = $result.Replace("{$key}", [string]$Values[$key]) }
    return $result
}

function Assert-HarnessDbName {
    param([Parameter(Mandatory = $true)][string]$Name)
    if (-not $Name.StartsWith($script:HarnessDbPrefix)) {
        throw "Refusing to touch database '$Name': harness databases must start with '$($script:HarnessDbPrefix)'."
    }
    if ($Name -notmatch '^[A-Za-z0-9_]+$') { throw "Database name '$Name' may contain only letters, digits and underscores." }
}

function Start-LocalDbIfNeeded {
    param([string]$Server)
    if ($Server -match '^\(localdb\)\\(.+)$') { & SqlLocalDB.exe start $Matches[1] | Out-Null }
}

function Invoke-Sql {
    # Runs one batch against master (or -Database) and returns the output lines. -h -1 and
    # SET NOCOUNT ON keep the output to bare values for single-value queries.
    param(
        [Parameter(Mandatory = $true)]$Config,
        [Parameter(Mandatory = $true)][string]$Query,
        [string]$Database = "master"
    )
    $sqlcmd = "sqlcmd"
    if ($Config.database.sqlcmd) { $sqlcmd = $Config.database.sqlcmd }
    $out = & $sqlcmd -S $Config.database.server -E -d $Database -b -h -1 -W -Q "SET NOCOUNT ON; $Query"
    if ($LASTEXITCODE -ne 0) { throw "sqlcmd failed (exit $LASTEXITCODE) running: $Query`n$out" }
    return $out
}

function Test-DatabaseExists {
    param($Config, [string]$Name)
    $r = Invoke-Sql -Config $Config -Query "SELECT COUNT(*) FROM sys.databases WHERE name = N'$Name'"
    return ([int](($r | Where-Object { $_ -match '\d' }) | Select-Object -First 1)) -gt 0
}

function Remove-HarnessDatabase {
    # Drops a harness database (DROP DATABASE also deletes its files while it is attached).
    param($Config, [string]$Name)
    Assert-HarnessDbName $Name
    if (Test-DatabaseExists $Config $Name) {
        Invoke-Sql -Config $Config -Query "ALTER DATABASE [$Name] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [$Name];" | Out-Null
    }
}

function Get-SnapshotPath {
    param($Config, [string]$Snapshot = "seed")
    return Join-Path (Join-Path $Config.WorkDir "snapshots") "$Snapshot.bak"
}

function Get-RunStatePath {
    param($Config, [string]$Label)
    $dir = Join-Path $Config.WorkDir "run"
    New-Item -ItemType Directory -Force $dir | Out-Null
    return Join-Path $dir "$Label.json"
}

function Wait-HttpReady {
    # Polls until the URL answers with any HTTP status (a 302 or 404 still means the server is up).
    param([string]$Url, [int]$TimeoutSeconds = 120)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $req = [System.Net.HttpWebRequest]::Create($Url)
            $req.AllowAutoRedirect = $false
            $req.Timeout = 60000
            $resp = $req.GetResponse(); $resp.Close(); return
        } catch [System.Net.WebException] {
            if ($_.Exception.Response) { $_.Exception.Response.Close(); return }
        }
        Start-Sleep -Seconds 2
    }
    throw "No HTTP response from $Url within $TimeoutSeconds seconds."
}
