---
name: validation-env
description: Set up an isolated, repeatable runtime for validating a legacy ASP.NET (IIS Express + SQL Server/LocalDB) app and its upgraded version - seed a snapshot database with the legacy app's own seed tooling, restore byte-identical copies per run, and start the legacy site against a copy without touching the legacy repo or its working database. Use before recording or replaying characterization scenarios.
---

# validation-env

Gives every validation run the same starting point. All app-specific values come from the
target's `targets/<target>/target.json`; the scripts themselves know nothing about any app.

## Scripts (`scripts/`, Windows PowerShell 5.1)

| Script | Does |
|---|---|
| `New-Snapshot.ps1 -Target <dir>` | Runs `database.seedCommand` in the legacy repo against a new `harness_*` catalog under `<target>/work/db`, backs it up to `work/snapshots/seed.bak`, records the legacy commit in `seed.json`, drops the catalog |
| `Restore-Snapshot.ps1 -Target <dir> -Name <n>` | Restores the snapshot as `<namePrefix>_<n>` (replacing any earlier copy); prints the name |
| `Start-LegacySite.ps1 -Target <dir> -Database <db>` | Runs `legacy.buildCommand`, mirrors `legacy.siteDir` into `work/sites/<label>`, rewrites the copy's connection string, starts IIS Express on `legacy.port`, waits for `legacy.readyPath`, records the pid in `work/run/<label>.json` |
| `Stop-Site.ps1 -Target <dir>` | Stops exactly the instance recorded for the label |

Typical run:

```powershell
$t = ".\targets\<target>"
.\skills\validation-env\scripts\New-Snapshot.ps1 -Target $t          # once per recording session
$db = .\skills\validation-env\scripts\Restore-Snapshot.ps1 -Target $t -Name legacy
.\skills\validation-env\scripts\Start-LegacySite.ps1 -Target $t -Database $db
# ... drive the site ...
.\skills\validation-env\scripts\Stop-Site.ps1 -Target $t
```

## Guarantees

- **Never touches a working database.** Every database the scripts create, restore or drop
  must be named `harness_*`; anything else is refused in code, whatever the config says.
- **Never changes the legacy repo.** The site runs from a copy; only the one connection string
  differs. Git is used read-only (to record the commit a snapshot came from).
- **Byte-identical starts.** Each restore replaces the previous copy, so every run (legacy or
  upgraded) begins from the same snapshot.
- `work/` is gitignored: it holds database files and backups with password hashes.

## Target config keys used

`legacy.repo` (relative to the target folder), `legacy.siteDir`, `legacy.excludeDirs`,
`legacy.buildCommand`, `legacy.connectionStringName`, `legacy.iisExpress`, `legacy.port`,
`legacy.readyPath`; `database.server`, `database.namePrefix` (must start `harness_`),
`database.seedCommand` (placeholders `{database}`, `{dataDir}`, `{server}`),
`database.pathPrepend`, `database.connectionStringTemplate` (`{server}`, `{database}`),
optional `database.sqlcmd`, `database.workingDatabase` (only used by checks that prove it was
not touched).

## Notes

- Seed data whose timestamps depend on the seed time (e.g. rolling 7-day metrics) is frozen by
  the snapshot; compare legacy and upgraded runs restored from the same snapshot.
- In-memory app state (e.g. per-IP throttles) survives between requests: restart the site
  between scenarios that depend on it.
