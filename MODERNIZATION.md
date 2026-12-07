# Modernization

How this framework modernizes a legacy monolith, what each phase does, and what has been
proven so far. The first application is **master-antique-repair**, an ASP.NET Web Forms
4.7.2 app (C#, SQL Server LocalDB, Entity Framework 6, ASP.NET Identity 2). Its first
modernization step is an upgrade to **ASP.NET Core MVC on .NET 10**, with behavior unchanged.

*Last updated 2026-12-06.*

## The principle

**The legacy system is the oracle.** We do not decide what the new system should do by
reading the old code and guessing. We run the old system, record what it actually does
(quirks included), lock those recordings, and require the new system to reproduce them
exactly. Anything we deliberately change is a separate, labelled step, never mixed into the
translation.

That only works if we can run the legacy system reliably, repeatably and safely, which is
why the process starts with readiness.

## The phases

| # | Phase | What it produces | Status |
|---|---|---|---|
| 0 | **Readiness** | Proof the legacy app builds, seeds and runs under our control; `readiness.md` | **Done: READY** |
| 1 | Inventory | Catalogue of pages, controls, events, role guards, database calls, config, integrations; scans for nondeterminism, upgrade blockers and the page contract | Next |
| 2 | Characterization tests | Scenarios run against the legacy app, recorded and locked as golden results | Planned |
| 3 | Upgrade (translation) | The ASP.NET Core MVC app in `master-antique-repair-upgrade`, built one small unit at a time | Planned |
| 4 | Verification | An independent verifier replays the locked scenarios against the upgraded app and checks the checks | Planned |
| 5 | Reporting | One progress and decisions view across phases | Planned |

Each phase is a **skill** (a written method in `skills/`), carried out with the scripts of a
**stack profile** (`stacks/aspnet-webforms/` for Web Forms on Windows), against one
**target** (`targets/master-antique-repair/`). The skills hold the method, the stack profile
holds the technology-specific commands, and the target holds everything specific to one
application. Applying the framework to another Web Forms app means writing a new target
config; applying it to another technology means adding a stack profile.

---

## Phase 0: Readiness (skill: `skills/readiness`)

### Why it exists

Before this phase, nobody had run the legacy app outside Visual Studio, and the machine was
not ready for the upgrade either. Finding that out by trying was the first real piece of work:

- **The machine lacked the target toolchain.** No .NET SDK was installed and the Windows
  package manager (`winget`) was not available. The .NET 10 SDK was installed per-user with
  Microsoft's install script, with no admin rights needed.
- **The app had only ever been started with F5.** It is a classic "Website" project with no
  project file. Running it from the command line needs one hand-made step: build the data
  library and copy its DLL into the site's `Bin` folder.
- **Every default pointed at the developer's working database**: the site's `Web.config`,
  the database scripts, and the `App_Data` folder. One wrong command would have overwritten
  real data.
- **The legacy repo already had the most useful tool.** Its regression seed script builds a
  database from nothing, under any name, through the app's own services, and prints the
  exact counts it should produce. Reusing it gave us a trustworthy starting dataset without
  writing a seeder.

### What it does

1. **Checks the toolchain on both sides**: the legacy build tools (MSBuild, .NET Framework
   4.7.2 targeting pack, IIS Express), the database (LocalDB, `sqlcmd`, a live connection),
   and the upgrade tools (.NET 10 SDK, Microsoft Edge for browser-driven tests).
2. **Builds a snapshot**: seeds a fresh database with the legacy app's own seed tooling and
   saves it as a single backup file.
3. **Restores the snapshot** into a throw-away database.
4. **Starts the legacy app from a copy** of its site folder, with only its connection string
   changed to point at that throw-away database, on its own port.
5. **Runs a smoke test**: signs in as two roles, opens pages, checks one role is turned away
   from another's page, submits a form, and checks the new row reached the throw-away
   database and *not* the working one.
6. **Restores again** and checks every table's row count matches the first restore, which
   proves each run can start from identical data.
7. **Writes `readiness.md`**, ending in READY or BLOCKED with the reasons.

### Safety guarantees

- **The working database cannot be touched.** Every database the scripts create, restore or
  drop must be named `harness_*`; anything else is refused in code, whatever the config says.
- **The legacy repo is never changed.** The app runs from a copy and is built into the
  framework's own `work/` folder. Git is used read-only, to record which legacy commit each
  snapshot came from.
- **Sensitive files stay local.** Database files and backups contain password hashes; they
  live in a `work/` folder that is never committed.

### Result for master-antique-repair

Verdict **READY** (legacy commit `9cc3baf`). Full report: `targets/master-antique-repair/readiness.md`.

- All 14 toolchain and source checks passed.
- The snapshot matched the counts the legacy README documents: 12 users, 24 tickets,
  26 comments, 77 audit-log entries.
- All 7 smoke checks passed, including the write reaching only the throw-away database.
- A second restore after the write gave identical row counts in every table.

Legacy behavior noticed on the way, which the recorded scenarios will have to preserve:

- A signed-in Customer who opens the Manager page is sent to the login page rather than
  shown an "access denied" error.
- Sign-in lands each role on its own page (Manager → `/ManagerView`, Customer → `/CustomerView`).
- Submitting a repair request redirects back to the Customer page.

### How to run it

```powershell
.\stacks\aspnet-webforms\scripts\Invoke-Readiness.ps1 -Target .\targets\master-antique-repair
```

Re-run it whenever the machine or the legacy app changes. To start the legacy app by hand
against a throw-away database, see the commands in `stacks/aspnet-webforms/PROFILE.md`.

---

## Phases 1–4: The upgrade (to be built as skills)

The upgrade turns the Web Forms app into an ASP.NET Core MVC app that behaves exactly the
same. The new app lives in `master-antique-repair-upgrade`, which holds only that app; all
tooling, scenarios and recorded results stay in this repository.

### Decisions already made

| Question | Decision |
|---|---|
| Target platform | .NET 10 (long-term support), ASP.NET Core MVC |
| Data layer | Keep Entity Framework 6.5.1: the most literal translation. Moving to EF Core, if ever, is a separate, labelled step |
| Security | Unchanged in this step. Existing users and their ASP.NET Identity 2 password hashes keep working; hashes are not rewritten |
| URLs | Identical to the legacy app (`/CustomerView`, `/Account/Login`, `/TicketDetailView?id=…`) |
| Form posts | Behave exactly like the legacy postbacks: re-render where the legacy page re-renders, redirect only where it redirects |
| Page checks | Compare data and actions; screenshots are kept for review but do not fail a check |

### Inventory (phase 1)

A machine-readable catalogue that every later step works from, because the main way
modernizations fail is by missing something. Beyond pages, events, role guards, database
calls, configuration and integrations, it will include three scans that readiness showed are
needed:

- **What changes between runs**: anything that uses the current time, random values or new
  IDs, in-memory state (such as the per-IP login throttle), and sorting that is not fixed.
  This becomes the first draft of the list of values a comparison may ignore.
- **Upgrade blockers**: everything that does not exist on .NET 10 (`System.Web`, OWIN,
  FriendlyUrls, ScriptManager, bundling, the session provider, EF6 settings in `Web.config`)
  and the planned replacement for each.
- **The page contract**: for each page, the element IDs and control names the browser
  receives, the hidden postback mechanics (grid paging, drop-downs that post back on change),
  and which actions redirect and which re-render.

### Characterization tests (phase 2)

A side-by-side comparison. Both apps run against identical copies of the readiness snapshot.
One browser script per scenario drives both apps through the same steps, finding elements by
the same IDs. At every step it records the URL, status and redirects, a cleaned-up model of
the page (visible text, tables, form fields, links, validation messages), the cookies set,
and a full dump of the database. The legacy results are saved and locked as golden files;
anything excluded from comparison (such as ViewState or salted password hashes) is listed in
one reviewed file. Running the legacy app twice must give identical results, which proves the
exclusions are enough and no more.

Scenarios cover every page for every role and for anonymous visitors, every button and grid
command, and the failure paths: validation messages, lockout after five failed sign-ins, the
per-IP throttle, unknown URLs, sign-in by a deleted account, and the password-reset link.

### Translation (phase 3)

One small unit at a time, so any unrequested change shows up in a small diff:

1. The data library (domain classes, repositories, services, `RepairShopContext`) on EF6.
2. ASP.NET Core Identity reading the existing Identity 2 users and hashes.
3. One controller and its views per legacy page, keeping URLs and element IDs.

No new classes, abstractions or improvements are added during translation.

### Verification (phase 4)

A separate verifier, working in a fresh context, runs the locked scenarios against the
upgraded app. It also breaks the upgraded app on purpose (for example, removing a role
check) to confirm the scenarios catch it, and writes its own tests for the riskiest areas:
sign-in, role guards and data writes. No agent grades its own work.

### What "done" means

The upgraded app passes every locked scenario unchanged, the verifier's deliberate breakages
are all caught, and every decision taken along the way is recorded in
`targets/master-antique-repair/decisions.md`.

## Still open

- Whether characterization testing and verification are one skill or two.
- How locked results handle pages that depend on today's date (the `/Metrics` page uses a
  rolling 7-day window over seed data placed relative to the seed time). The current plan is
  to re-record those pages from the legacy app on the same day as each comparison.
