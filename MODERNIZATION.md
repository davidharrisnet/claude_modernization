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

The method, its proof architecture and its evaluation come from the white paper,
`docs/Fidelity-First-Modernization.odt` ("Proving fidelity" and "Case study and evaluation").
This document applies them to the first upgrade.

Two terms are kept apart, as in the paper. **Validation** asks whether we built the right
thing: does the new system behave as the old one did for its users? Characterization tests
answer it. **Verification** asks whether we built it right: does the output match its
specification, such as the class diagram and the rule that nothing is added? Structure checks
answer it. A passing test suite alone is not the finished argument.

## The phases

| # | Phase | What it produces | Status |
|---|---|---|---|
| 0 | **Readiness** | Proof the legacy app builds, seeds and runs under our control; `readiness.md` | **Done: READY** |
| 1 | Inventory | Catalogue of pages, controls, events, role guards, database calls, config, integrations; scans for nondeterminism, upgrade blockers and the page contract; each feature rated low, medium or high complexity | Next |
| 2 | Characterization tests | Tests for each layer (model, controller, view, security, configuration), run against the legacy app, recorded and locked | Planned |
| 3 | Upgrade, layer by layer | The ASP.NET Core MVC app in `master-antique-repair-upgrade`. Each layer is translated, then passes a gate before the next starts | Planned |
| 4 | Verification | An independent verifier runs the locked tests, checks they assert something (mutation testing), runs the structure check and adds its own tests on the riskiest layers | Planned |
| 5 | Evaluation and reporting | One progress view, and an evaluation report with the paper's measures | Planned |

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

## Phases 1–5: The upgrade and its evaluation (to be built as skills)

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
modernizations fail is by missing something (in the VB6 study the paper builds on, most
errors were code the agent never found). It lists every page with its code-behind, every
event handler and postback, every role guard, every business rule, every database call, every
configuration value (with where it is defined, what reads it, and whether it is sensitive) and
every integration. Each feature is rated **low, medium or high complexity** by size, number of
methods and dependencies, so results can later be reported by complexity.

It also includes three scans that readiness showed are needed:

- **What changes between runs**: anything that uses the current time, random values or new
  IDs, in-memory state (such as the per-IP login throttle), and sorting that is not fixed.
  This becomes the first draft of the list of values a comparison may ignore.
- **Upgrade blockers**: everything that does not exist on .NET 10 (`System.Web`, OWIN,
  FriendlyUrls, ScriptManager, bundling, the session provider, EF6 settings in `Web.config`)
  and the planned replacement for each.
- **The page contract**: for each page, the element IDs and control names the browser
  receives, the hidden postback mechanics (grid paging, drop-downs that post back on change),
  and which actions redirect and which re-render.

A structure extract (classes, public members and dependencies of the legacy code, as a
Mermaid class diagram) is produced at the same time. It is the specification the structure
check verifies against.

### Characterization tests, by layer (phase 2)

In every layer the same input goes into the old and the new system and the outputs are
compared; only what is compared changes. Every test is recorded from the legacy app first,
then locked: from then on, the agent building the new code cannot edit it.

| Layer | What goes in | What is compared | How it runs |
|---|---|---|---|
| **Model** | The same records and the same service calls (for example `TicketService.SubmitTicket` with a given customer and description) | Return values, exceptions and validation messages, and the full database contents afterwards | One scenario file, run by two small runners: one built against the legacy data library (.NET Framework 4.7.2), one against the upgraded library (.NET 10). Both start from the same restored snapshot |
| **Controller** | The same requests: every page request and form post, for each role | Status, redirect target, error handling, the data and actions on the resulting page, and the database afterwards | Plain HTTP, side by side against both apps. Form fields are matched by control name, so one script drives a Web Forms postback and an MVC form post |
| **View** | The same screens, in the states that matter (empty and full lists, each role, validation errors shown) | Content and behavior: visible text, tables, form fields and their options, links and buttons. The look may differ if information and actions match | A browser (Playwright, Edge) drives both apps by the same element IDs. Screenshots are kept for review and do not fail a test |
| **Security** (unchanged in this upgrade) | Every role, plus anonymous visitors and a deleted account, against every page and action | Who can reach what: allowed, redirected to sign-in, or refused, and the lockout and throttle rules | One role-by-page matrix test, recorded from the legacy app |
| **Configuration** | The running new system | Every setting in the inventory has a counterpart with the same effect (for example the HTTPS-redirect switch) | One test per setting that changes behavior |

Values that legitimately differ on every run (ViewState, anti-forgery tokens, salted
password hashes, security stamps) are listed in one reviewed file and ignored. Running the
legacy app twice must give identical results for every test, which proves that list is
enough and no more. Pages that depend on today's date (the `/Metrics` page uses a rolling
7-day window) are re-recorded from the legacy app on the day of each comparison.

**Coverage** is reported, not assumed. The paper calls the completeness of these tests the
weakest link in the argument, so each inventory item (page, event, rule, database operation,
setting) is mapped to the tests that exercise it, and anything with no test is listed.

### Upgrade, layer by layer, with gates (phase 3)

The order is the paper's, from what can be proven exactly to what needs judgment:

1. **Database and model.** The data library (domain classes, repositories, services,
   `RepairShopContext`) on EF6, unchanged schema. Proven by an exact data match.
2. **Business rules and controller contract.** One MVC controller per legacy page, keeping
   URLs, plus ASP.NET Core Identity reading the existing Identity 2 users and hashes.
   Proven by the controller and security tests.
3. **Views.** Razor views per page, keeping element IDs. Proven by the view tests.
4. **Configuration.** Proven by the configuration tests.

Translation is literal and in small units (one class or one page at a time), so any
unrequested change shows up in a small diff. No new classes, abstractions or improvements.

**A gate closes each layer.** The layer's locked tests run against the new code, and a gate
report lists every match and mismatch. Each mismatch is resolved as either a **defect** in
the new code (fixed, then re-run) or a **quirk** of the old system whose difference is
accepted as a documented exception. Only an accepted difference needs a person's decision;
it is recorded as "needs decision" without stopping other work. The next layer starts when
the gate passes.

### Verification (phase 4)

A separate verifier agent, starting in a fresh context, which can read the new code but not
change it:

- **Runs the locked tests** itself and confirms the gate results.
- **Checks the tests assert something**, by mutation testing: it breaks the new code on
  purpose (removes a role check, changes a validation limit, drops a database write) and
  confirms the tests fail. The share of breakages caught is the mutation score.
- **Runs the structure check**: every public class and method in the legacy code has exactly
  one counterpart in the upgraded code, and anything new (controllers replacing pages, the
  Identity store adapter) appears on a reviewed list with its reason. Anything else added is
  flagged as invented.
- **Writes its own tests** on the riskiest areas (sign-in, role guards, data writes) and
  reports defects they find that the layer's own tests missed.

No agent grades its own work.

### Evaluation and reporting (phase 5)

The reporting skill gathers every artifact (inventory, test results, gate reports, verifier
report, decisions) into one progress view, with each piece marked not started, in progress,
passed its gate, or needs a decision. It also writes the evaluation report, which answers the
paper's research questions with its measures:

| Measure | Source |
|---|---|
| Equivalence rate, separately for model, controller and view, and by complexity | Gate reports and verifier runs |
| Coverage of the characterization tests | Inventory items mapped to tests |
| Mutation score of the tests | Verifier |
| Mismatches resolved as defects, and as accepted quirks | Gate reports and decisions |
| Defects caught by the verifier's own tests that the layer's tests missed | Verifier |
| Failures by kind: omitted modules, missed rules, invented behavior | Gate reports and structure check |
| Time, tokens and cost per unit (page, endpoint, table) | Agent telemetry |

For reproducibility, the report records the exact agent and model versions, the framework
commit, the skills and rules used, and the legacy commit every test was recorded from.

### What "done" means

The upgraded app passes every locked test in every layer unchanged, or with differences that
have been explicitly accepted; the verifier confirms it, catches its deliberate breakages and
finds no invented structure; coverage gaps are listed; and the evaluation report is written.
The same locked tests are then the reference for the Spring/Angular conversion, since the
original 4.7.2 app stays the source of truth for both steps.

## Still open

- Whether characterization testing and verification are one skill or two.
- How coverage of the legacy code itself (not only of the inventory) is measured.
