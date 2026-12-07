# Decisions: master-antique-repair

Secondary decisions made while applying the framework to this target. Decisions made by the
user are in the repo's `CLAUDE.md`.

## Readiness (2026-12-06)

- **Seed with `Seed-RegressionData.ps1`, not `Initialize-Database.ps1` + `Seed-InitialUsers.ps1`.**
  It takes `-Database`/`-AppDataPath`, creates the schema itself (EF6 migrations initializer)
  and seeds a fixed dataset through the app's own services: 1 Manager, 3 Employees,
  8 Customers, 24 Tickets, 26 Comments, 77 AuditLogs. The other two scripts can only target
  the working database.
- **Snapshot = one SQL Server backup**, restored per app per run as `harness_mar_<name>`.
  The seed places timestamps relative to when it runs; the backup freezes them, so legacy and
  upgraded runs restored from one snapshot see identical dates.
- **Legacy site runs from a copy** under `work/sites/<label>` with only the `DefaultConnection`
  string rewritten (`Initial Catalog=harness_mar_<name>`, no `AttachDbFilename`). The restored
  database already holds EF's migration history, so the initializer leaves it alone.
- **`MasterAntiqueRepairData` is built into `work/build`** and copied into the site copy's
  `Bin`, since the Website project has no `.csproj`. The harness does not use the legacy
  repo's `Makefile` (added on request for manual use; the framework must not depend on files
  it added to a legacy repo). MSBuild still writes that project's gitignored `obj/` folder.
- **Harness port 57990**, so it never collides with `make run` / Visual Studio on 57962.
- **.NET 10 SDK installed per-user** (`dotnet-install.ps1`, SDK 10.0.404), because `winget` is
  not available on this machine.

## Legacy behavior seen during readiness (keep for the scenarios)

- A signed-in Customer who opens `/ManagerView` is redirected to `/Account/Login` (200 there),
  not given a 403.
- A successful `/SubmitRepair` post ends on `/CustomerView` with 200 (a redirect).
- Sign-in lands by role: manager → `/ManagerView`, customer → `/CustomerView`.

## Seen on the way, for the inventory's nondeterminism scan

- Seed timestamps are relative to the seed run; `/Metrics` uses a rolling 7-day window.
- `IpThrottle` is in-memory, per IP, 20 attempts / 15 min per scope.
- Password hashes are salted (Identity 2 PBKDF2); every page carries ViewState.
