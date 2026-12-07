# Readiness: master-antique-repair

**Verdict: READY**  
Run 2026-12-06 21:04 on DESKTOP-RNVC3Q2, stack `aspnet-webforms`, by `stacks/aspnet-webforms/scripts/Invoke-Readiness.ps1`.
Legacy commit `9cc3baf39db3596a435ca89134d15b8ab2abb1a9`.

## Toolchain and source

| Area | Check | Status | Detail |
|---|---|---|---|
| legacy | Legacy repo | ok | C:\Users\Bilbo\Documents\dev\aspnet\master-antique-repair |
| legacy | Site folder with Web.config | ok | C:\Users\Bilbo\Documents\dev\aspnet\master-antique-repair\MasterAntiqueRepair\MasterAntiqueRepair |
| legacy | Connection string 'DefaultConnection' | ok | in Web.config |
| legacy | NuGet packages restored | ok | C:\Users\Bilbo\Documents\dev\aspnet\master-antique-repair\MasterAntiqueRepair\packages (restore with nuget restore / Visual Studio if missing) |
| legacy | Project MasterAntiqueRepairData.csproj | ok | MasterAntiqueRepair/MasterAntiqueRepairData/MasterAntiqueRepairData.csproj |
| legacy-tools | MSBuild (.NET Framework) | ok | C:\Program Files (x86)\Microsoft Visual Studio\2017\Community\MSBuild\15.0\Bin\MSBuild.exe |
| legacy-tools | .NET Framework v4.7.2 targeting pack | ok | C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.7.2 |
| legacy-tools | IIS Express | ok | C:\Program Files\IIS Express\iisexpress.exe |
| database | SqlLocalDB.exe | ok | C:\Program Files\Microsoft SQL Server\150\Tools\Binn\SqlLocalDB.exe |
| database | LocalDB instance 'MSSQLLocalDB' | ok | MSSQLLocalDB, ProjectsV13 |
| database | sqlcmd | ok | C:\Program Files\Microsoft SQL Server\110\Tools\Binn\SQLCMD.EXE |
| database | Connect to (localdb)\MSSQLLocalDB | ok | Windows authentication |
| upgrade-tools | .NET SDK 10.0 | ok | C:\Users\Bilbo\AppData\Local\Microsoft\dotnet\dotnet.exe : 10.0.404 [C:\Users\Bilbo\AppData\Local\Microsoft\dotnet\sdk] |
| upgrade-tools | Microsoft Edge (Playwright channel) | ok | C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe |

## Snapshot

Seeded with the legacy app's own tooling: `powershell -NoProfile -ExecutionPolicy Bypass -File Scripts\Seed-RegressionData.ps1 -Database harness_mar_seed -AppDataPath "C:\Users\Bilbo\Documents\dev\aspnet\claude_modernization\targets\master-antique-repair\work\db"`, created 2026-12-06T21:03:25.1571070-05:00.

Row counts after restore: `__MigrationHistory=10`, `AuditLogs=77`, `Comments=26`, `Roles=3`, `Tickets=24`, `UserClaims=0`, `UserLogins=0`, `UserRoles=12`, `Users=12`.

## Smoke test (legacy site from a copy, harness database)

| Check | Status | Detail |
|---|---|---|
| manager signs in and lands on /ManagerView | pass | got 200 /ManagerView |
| manager opens /Metrics | pass | got 200 /Metrics |
| manager opens /AuditLogView showing 'CreateTicket' | pass | got 200 /AuditLogView |
| customer1 signs in and lands on /CustomerView | pass | got 200 /CustomerView |
| customer1 is turned away from /ManagerView | pass | ended at 200 /Account/Login |
| customer1 posts /SubmitRepair; the row reaches the harness database | pass | count 0 -> 1; post ended at 200 /CustomerView |
| working database 'aspnet-MasterAntiqueRepair-e93a6129-7f74-4486-97e8-8d4ab1a709b4' untouched | pass | 0 matching rows |

## Repeatable start

A second restore after the smoke test's write gave identical row counts in every table.

