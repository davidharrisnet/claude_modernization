# Decisions: master-antique-repair

Secondary decisions made while applying the framework to this target. Decisions made by the
user are in the repo's `CLAUDE.md`.

## Validation environment (2026-12-06)

- **Seed with `Seed-RegressionData.ps1`, not `Initialize-Database.ps1` + `Seed-InitialUsers.ps1`.**
  It takes `-Database`/`-AppDataPath`, creates the schema itself (EF6 migrations initializer)
  and seeds a fixed dataset through the app's own services: 1 Manager, 3 Employees,
  8 Customers, 24 Tickets, 26 Comments, 77 AuditLogs. The other two scripts can only target
  the working database.
- **Snapshot = one SQL Server backup**, restored per app per run as `harness_mar_<name>`.
  The seed places timestamps relative to when it runs; the backup freezes them, so legacy and
  upgraded runs restored from one snapshot see identical dates.
- **Legacy site runs from a copy** under `work/sites/legacy` with only the `DefaultConnection`
  string rewritten (`Initial Catalog=harness_mar_legacy`, no `AttachDbFilename`). The restored
  database already holds EF's migration history, so the initializer leaves it alone.
- **`make build`** (the legacy repo's Makefile) builds `MasterAntiqueRepairData` and copies it
  into the site's `Bin`, since the Website project has no `.csproj`.
- **Harness port 57990**, so it never collides with `make run` / Visual Studio on 57962.

## Proven (2026-12-06, legacy commit 9cc3baf)

`smoke/Invoke-SmokeTest.ps1` against the copied site on a restored snapshot: manager login
lands on `/ManagerView`; `/Metrics` and `/AuditLogView` load with seeded data; customer1 lands
on `/CustomerView`; submitting `/SubmitRepair` wrote a ticket to `harness_mar_legacy`
(24 -> 25) and nothing to the working database. A second restore returned the count to 24.

Observed legacy behavior worth keeping for the scenarios: a signed-in Customer who opens
`/ManagerView` is redirected to `/Account/Login` (not a 403), and a successful
`/SubmitRepair` post ends on `/CustomerView` with 200.
