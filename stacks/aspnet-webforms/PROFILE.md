# Stack profile: aspnet-webforms

ASP.NET Web Forms on .NET Framework 4.x, hosted in IIS Express, with SQL Server or LocalDB,
on Windows. Upgrade target: ASP.NET Core MVC on modern .NET. First proven on
`targets/master-antique-repair` (Web Forms 4.7.2, EF6, ASP.NET Identity 2, LocalDB).

## Scripts (`scripts/`, Windows PowerShell 5.1)

| Script | Does |
|---|---|
| `Invoke-Readiness.ps1 -Target <dir> [-ReuseSnapshot]` | The whole readiness gate; writes `readiness.md`; exit 0 READY, 1 BLOCKED |
| `Test-Toolchain.ps1 -Target <dir>` | Source and toolchain checks (legacy and upgrade side) |
| `New-Snapshot.ps1 -Target <dir>` | Seed a `harness_*` database with the legacy seed command, back it up to `work/snapshots/seed.bak` |
| `Restore-Snapshot.ps1 -Target <dir> -Name <n>` | Restore the snapshot as `<namePrefix>_<n>`, replacing any earlier copy |
| `Start-LegacySite.ps1 -Target <dir> -Database <db> [-Label l]` | Copy the site to `work/sites/<l>`, build class libraries into it, rewrite its connection string, start IIS Express |
| `Stop-Site.ps1 -Target <dir> [-Label l]` | Stop exactly that instance |
| `Invoke-SmokeTest.ps1 -Target <dir> [-Label l]` | Config-driven sign-in / pages / denied pages / one write, with Web Forms postbacks |
| `Common.ps1` | Shared helpers; holds the `harness_` guard |

## `target.json` keys

```jsonc
{
  "name": "...", "stack": "aspnet-webforms",
  "toolchain": { "netFramework": "v4.7.2", "dotnetSdk": "10.0", "dotnet": "<path, env vars ok>",
                 "browser": "msedge", "msbuild": "<optional override>" },
  "legacy": {
    "repo": "<relative to the target folder>", "siteDir": "<relative to repo>",
    "packagesDir": "<optional>", "excludeDirs": ["App_Data", "obj"],
    "build": { "projects": ["<class library .csproj files>"], "configuration": "Debug" },
    "connectionStringName": "DefaultConnection", "port": 57990, "readyPath": "/Account/Login",
    "iisExpress": "<optional override>"
  },
  "upgrade": { "repo": "<relative to the target folder>" },
  "database": {
    "server": "(localdb)\\MSSQLLocalDB", "namePrefix": "harness_<short>",
    "seedCommand": "<run in the legacy repo; {database} {dataDir} {server}>",
    "connectionStringTemplate": "Data Source={server};Initial Catalog={database};Integrated Security=SSPI",
    "workingDatabase": "<the database to prove untouched>", "sqlcmd": "<optional>", "pathPrepend": []
  },
  "smoke": {
    "login": { "path": "...", "userField": "$UserName", "passwordField": "$Password", "button": "Log in" },
    "accounts": [ { "user": "...", "password": "...", "landsOn": "/...",
                    "pages": [ { "path": "/...", "contains": "<optional text>" } ], "deniedPages": ["/..."] } ],
    "write": { "user": "...", "page": "/...", "fields": { "$Control": "{marker}" }, "button": "...",
               "countSql": "SELECT COUNT(*) FROM ... WHERE ... = N'{marker}'" }
  }
}
```

Field names in `smoke` match the **end** of the Web Forms control name
(`$UserName` matches `ctl00$MainContent$UserName`); buttons are matched by their visible value.

## What to look for in the legacy app

- **Project type.** A "Website" project has no `.csproj`; the `.sln`'s `WebsiteProperties`
  define it, pages compile on first request, and helper code lives in `App_Code/`. Class
  libraries it references (via `ProjectReferences` in the `.sln`) must be built and their DLLs
  copied into the site's `Bin` — `legacy.build.projects`. A Web Application project has a
  `.csproj` and builds as a whole.
- **Packages.** `packages.config` + a `packages/` folder. Some packages only land in `Bin` via
  their `install.ps1` (Roslyn `csc.exe`, some WebForms optimization DLLs); if the site fails
  to compile with "Could not find ...\Bin\roslyn\csc.exe", restore through Visual Studio.
- **Database creation and seeding.** EF6 `MigrateDatabaseToLatestVersion` creates the schema
  on first context use, so a seed tool that opens the context can build a database from
  nothing. Prefer seed tooling that takes a database name; scripts hard-wired to the working
  database are unusable for the harness.
- **Connection strings.** `|DataDirectory|` and `AttachDbFilename` tie the app to an `.mdf` in
  `App_Data`; the harness replaces them with a plain `Initial Catalog` on a restored database.
- **Ports.** The IDE's port is in the `.sln` (`VWDPort`) or `.vs/config/applicationhost.config`;
  give the harness a different one.

## Known pitfalls

- MSBuild for .NET Framework comes from Visual Studio / Build Tools, not the .NET SDK; it is
  found with `vswhere`. Legacy scripts often call `msbuild` by bare name: the scripts put the
  discovered one on PATH for the seed command.
- `winget` is missing on older Windows 10 installs; install the .NET SDK per-user with
  `dotnet-install.ps1 -Channel <version>` (no admin), and reference it by path.
- Windows PowerShell 5.1: no `??`/ternaries; `Set-Content` defaults to ANSI (use `-Encoding`);
  the comma operator binds tighter than `+`; native stderr redirected with `2>&1` turns into
  error records.
- IIS Express keeps in-memory state (throttles, caches, session) across requests: restart the
  site between scenarios that depend on it.
- Things that differ on every run and need masks later: `__VIEWSTATE`, `__EVENTVALIDATION`,
  `__VIEWSTATEGENERATOR`, auth cookies, salted password hashes, security stamps, timestamps
  relative to "now" (including seed data placed relative to the seed time).
- Role guards often redirect to the login page rather than returning 403; record what the
  legacy app does, do not assume.
