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

## Characterization and verification scripts

| Script | Does |
|---|---|
| `Invoke-Characterization.ps1 -Target <dir> -Side legacy\|upgrade -OutDir <dir> [-Only <wildcard>] [-Instance X -PortOffset N] [-SourceRepo <dir>] [-SkipBuild]` | Runs every scenario under `tests/` against one side, each from a fresh snapshot restore and a fresh process; writes a recording folder |
| `Start-UpgradeSite.ps1 -Target <dir> -Database <db>` | Publishes the upgraded web project into `work/sites/<label>`, rewrites its `App.config` connection string, runs it with `dotnet` |
| `Invoke-Mutations.ps1 -Target <dir> -LegacyRecording <dir>` | Mutation testing from `mutations.json` on throw-away copies of the upgrade repo |

Comparison, coverage and structure are stack-neutral: `tools/fidelity-harness`
(`fidelity compare | coverage | structure | ui | dbdump`) and `tools/model-runner`.

## Upgrade patterns (Web Forms on .NET Framework -> ASP.NET Core MVC on .NET)

Proven on master-antique-repair (every pattern here passed the locked tests).

| Legacy construct | Upgrade |
|---|---|
| Class library (domain, EF6, Identity 2) | Same sources, SDK-style project on `net10.0`, `GenerateAssemblyInfo=false`, same package versions. EF6 6.4+ and Identity 2.2.x run on .NET through the compatibility shim (NU1701) |
| `.aspx` + code-behind | One controller per page (`[Route("Page")]`, one action accepting GET and POST); GET = first load, POST = postback; handler methods keep their names and become private methods called from the action |
| Several small pages in one folder (`Account/*`) | One controller, one action per page |
| `Site.master` code-behind | A `PageController : Controller` base (IsPostBack, `__EVENTTARGET` dispatch, posted values, anti-XSRF check, LoginStatus log-off) |
| `Site.master` markup | `_Layout.cshtml` with one `<form method="post" action="<current URL>">` around the body, the legacy `__doPostBack` inline script and `WebForms.js` |
| Server controls | Same HTML: same element ids (`MainContent_X`), same visible text; input `name`s may be plain (`X`) since the browser never shows them |
| Validators | Same unobtrusive `data-val-*` spans + legacy `WebUIValidation.js` (self-initializing from the attributes) + the validators' server rules for `IsValid` |
| `asp:Button` with validators | `onclick="WebForm_DoPostBackWithOptions(...)"` exactly as rendered, form `onsubmit="return WebForm_OnSubmit()"` only on pages with validators |
| GridView `RowCommand` | Submit button named `Command$Argument` |
| GridView paging | `__doPostBack('Grid','Page$N')` links rendered with GridView's NumericFirstLast algorithm; page index/size in a small page-state field |
| `AutoPostBack` drop-down | `onchange="setTimeout('__doPostBack(\'Name\',\'\')', 0)"` |
| `UpdatePanel` (UpdateMode=Always) | `Scripts/UpdatePanel.js`: background POST from inside a panel, replace every panel's content and the hidden state fields, set `document.title` to the bare page title (ScriptManager did), leave the rest of the page stale exactly as an async postback did |
| ViewState that matters (literal texts, grid page, panel contents) | A `__PAGESTATE` hidden field (base64 JSON) holding only display state; data is re-read |
| Response.Redirect (ends the request) | `return Redirect(...)` or set the redirect and return an empty result |
| `HttpContext.Current` | A static `IHttpContextAccessor` set once in `Program.cs` |
| OWIN cookie auth + `CreatePerOwinContext` + `SignInManager` | ASP.NET Core cookie auth with the same cookie name/flags; per-request objects in `HttpContext.Items`; `UserManager.CreateIdentity` + `HttpContext.SignInAsync` |
| `DataProtectorTokenProvider` (reset tokens) | Same provider, fed by ASP.NET Core Data Protection through a 10-line OWIN `IDataProtector` adapter |
| FriendlyUrls (AutoRedirectMode.Permanent) | Attribute routes + middleware: `Page.aspx` -> 301 `/Page` (query kept) for known pages |
| `httpErrors` 404 / `Application_Error` | `MapFallback` redirect to `/` |
| `Application_BeginRequest` | Middleware in `Program.cs` |
| Bundling | Direct `<script>`/`<link>` tags to the same files |
| `Web.config` connection strings / EF section | `App.config` (published as `<App>.dll.config`), read by EF6 via `System.Configuration.ConfigurationManager` |
| ADO.NET providers in machine.config | `DbProviderFactories.RegisterFactory("System.Data.SqlClient", ...)` at startup (web app, consoles, test runners) |
| `|DataDirectory|` | `AppDomain.SetData("DataDirectory", <content root>\App_Data)` |
| Culture formatting | `System.Globalization.UseNls=true` (.NET defaults to ICU) |
| `ArgumentException.Message` shown to users | Rebuild the .NET Framework text where shown (`msg + NewLine + "Parameter name: x"`) |
| Console apps run by scripts | `dotnet build` / `dotnet <dll>` (an apphost needs the runtime in the default location or `DOTNET_ROOT`) |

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
- Razor tag helpers are not registered unless `_ViewImports` adds them; `<partial>` then
  renders as an unknown element. Use `Html.PartialAsync` (or register tag helpers knowing they
  also rewrite `<form>` and `<a>`).
- Web Forms grids bind inside the service's `using` block, so lazy loading works; Razor renders
  after the action returns. Copy what the view needs (comments, names) into row models first.
- UpdatePanel quirks users can see: content outside the panels stays as it was (e.g. a
  drop-down outside a panel keeps its old items until the next full postback), and the
  browser title loses the master page suffix after the first partial postback.
- Driving partial postbacks in a browser: wait for background (XHR/fetch) requests to drain;
  Playwright's network-idle state does not cover requests made after the page loaded.
- Literal Text set in code persists across postbacks (ViewState); a message shown after one
  action stays visible after the next unless the handler clears it.
- `double.ToString("R")` differs between .NET Framework and .NET; use `G17` when comparing.
