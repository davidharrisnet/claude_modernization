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

## Upgrade (2026-12-06)

Secondary decisions taken while translating, each with its reason. The structure map
(`structure-map.json`) lists every added class and member with the same reasons.

- **Identity 2.2.2 kept, not ASP.NET Core Identity.** CLAUDE.md anticipated ASP.NET Core
  Identity in V2-compatibility mode. Keeping Identity 2's own `UserManager` (it runs on .NET 10
  through the compatibility shim) is the more literal option: hashing, validators, lockout and
  reset tokens are the same code, so existing hashes verify, new hashes are written in the same
  V2 format (tests check the format byte), and no behavior has to be re-implemented. Only the
  OWIN plumbing around it changed: ASP.NET Core cookie authentication (same cookie name, HttpOnly,
  SameAsRequest, no SameSite), `HttpContext.SignInAsync` with the identity built by
  `UserManager.CreateIdentity`, and an adapter so `DataProtectorTokenProvider` uses ASP.NET Core
  Data Protection.
- **Microsoft.AspNet.Identity.Owin 2.2.2 + Microsoft.Owin.Security 4.0.0 referenced** only for
  `DataProtectorTokenProvider` and its `IDataProtector` interface. They pull
  Microsoft.Owin.Security.Cookies 3.0.1 transitively (unused at run time). NuGet reports known
  vulnerabilities in these and in Newtonsoft.Json 11.0.1, all the legacy versions; security is
  unchanged in this step by decision, so they are listed for the security stage, not upgraded.
- **Postbacks keep Web Forms semantics.** Every page posts to its own URL; GET is the first load,
  POST the postback; `__doPostBack`, `__EVENTTARGET` and the legacy `WebForms.js`/
  `WebUIValidation.js` are reused. Input `name`s are plain (`UserName`), element ids are the
  legacy ones (`MainContent_UserName`).
- **UpdatePanels reproduced, not replaced by full postbacks.** The first upgraded run showed the
  user-visible consequences of partial rendering (stale content outside the panels, the bare page
  title after a partial postback); `Scripts/UpdatePanel.js` reproduces them.
- **ViewState reduced to display state.** Only values that are neither posted fields nor
  re-readable data travel in `__PAGESTATE` (message literals on ManagerView, grid page on
  AuditLogView, which result each Search panel showed). It is not MAC-protected like ViewState;
  it holds no trusted data, and the anti-XSRF check is unchanged.
- **Anti-XSRF kept as the same scheme** (HttpOnly `__AntiXsrfToken` cookie, token + user name on
  every postback), not ASP.NET Core antiforgery, because security is unchanged in this step.
- **NLS culture data** (`System.Globalization.UseNls`), so dates and numbers render exactly as on
  .NET Framework.
- **`ArgumentException` messages** shown on pages are rebuilt in the .NET Framework format
  (`FrameworkCompat.Message`); the data library itself is unchanged.
- **Site.Mobile.master and ViewSwitcher not translated**: unreachable (no `*.Mobile.aspx` pages).
- **Sessions not configured**: Web.config declared InProc session state, but no page uses Session.
- **Console apps and scripts upgraded too** (Seed, Scratch, `Scripts/*.ps1`): built and run with
  `dotnet`, `DbProviderFactories` registered at start; Scratch's `App_Data` path gains one level
  (`bin\Debug\net10.0`).
- **Upgrade repo layout mirrors the legacy repo** (`MasterAntiqueRepair/<project>/`, `Scripts/`).
