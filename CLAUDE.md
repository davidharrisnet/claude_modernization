# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## The V1 repositories

V1 is the first iteration of the paper's method. The work is split across five sibling repositories, referred to here by relative path:

| Repo | GitHub | Role |
|---|---|---|
| `claude_modernization` (this repo) | davidharrisnet/claude_modernization | The paper, the plan, and the toolkit: the plugin, skills, agents, verifier and reporting that act on the other repos. Everything used *to* upgrade the legacy app lives here, including the validation harness, the scenarios and the recorded (golden) results. It is a reusable framework (see "The toolkit") |
| `../master-antique-repair` | davidharrisnet/master-antique-repair | The legacy app (ASP.NET Web Forms 4.7.2, C#, SQL Server, ASP.NET Identity). The source of truth for behavior, and the public V1 repo |
| `../master-antique-repair-upgrade` | davidharrisnet/master-antique-repair-upgrade | Windows upgrade (step 1): the legacy app upgraded from .NET Framework 4.7.2 to modern .NET on Windows as ASP.NET Core MVC, behavior unchanged. It holds **only the upgraded app**: no skills, agents, harness, scenarios or golden files (README only so far) |
| `../master-antique-repair-spring` | davidharrisnet/master-antique-repair-spring | Spring/Angular conversion (step 2), back end: the upgraded app converted to Java 21, Spring Boot 4 (README only so far) |
| `../master-antique-repair-angular` | davidharrisnet/master-antique-repair-angular | Spring/Angular conversion (step 2), front end: the upgraded app's UI converted to Angular (empty so far) |

On the Windows machine the repos live under `C:\Users\Bilbo\Documents\dev\aspnet\`, so the legacy app is `C:\Users\Bilbo\Documents\dev\aspnet\master-antique-repair`. The Spring and Angular repos are not cloned there yet; only this repo, the legacy repo and the upgrade repo exist as siblings.

The legacy app is a repair-shop tracker. It has three roles (Customer, Employee, Manager), a `User` hierarchy mapped as table-per-hierarchy, `Ticket` (SUBMITTED → INPROGRESS → COMPLETED), add-only `Comment`, and an append-only `AuditLog`. Its own `README.md` and `CLAUDE.md` describe it in full; read them rather than relying on a summary here.

Web Forms does not exist in modern .NET, so the Windows upgrade rebuilds the UI layer rather than bumping a version. Each `.aspx` page and its code-behind become MVC controllers, actions and views. MVC was chosen because it makes the controller contract explicit before the Spring/Angular conversion maps it to Spring REST endpoints. It is also close to a literal translation here, because the legacy code-behind already acts as a thin controller (read the posted values, call one service method, bind the result). For the same reason there is no intermediate Razor Pages step. The services, repositories and domain classes carry over more directly. The legacy app uses Entity Framework 6.5.1, ASP.NET Identity 2.2.2 and OWIN cookie auth 4.0.0. Moving these to EF Core and ASP.NET Core Identity changes behavior in places, so those are where the recorded tests matter most.

### Current focus: V1, Iteration 1

**V1, Iteration 1 is the entire conversion:** Web Forms 4.7.2 → ASP.NET Core MVC on Windows → Spring Boot + Angular. It has two parts:

1. **V1, Iteration 1, Windows upgrade:** the legacy app upgraded to ASP.NET Core MVC in the upgrade repo. It focuses only on the upgrade; **security stays the same.** Security is deliberately not upgraded or improved in this part, and the modern security design below does not touch it.
2. **V1, Iteration 1, Spring/Angular conversion:** the upgraded app converted into the Spring and Angular repos, with the new security (see "Security stage").

In the Windows upgrade, the upgraded app keeps the existing users and their ASP.NET Identity 2 password hashes, so existing logins keep working and the recorded login tests pass unchanged. Roles and authorization rules carry over as they are. As built (2026-12-06), the upgrade keeps **ASP.NET Identity 2.2.2 itself** (its `UserManager`, hasher, validators, lockout and reset tokens run on .NET 10 through the compatibility shim) rather than ASP.NET Core Identity in V2-compatibility mode: more literal, and hashes stay in the Identity 2 format by construction (the tests check the format byte). Only the OWIN plumbing changed (ASP.NET Core cookie auth with the same cookie, Core Data Protection behind the reset-token provider); see `targets/master-antique-repair/decisions.md`. The paper's security fresh start (modern identity provider, forced password reset, new secrets) belongs to the Spring/Angular conversion, not the Windows upgrade.

All earlier modernization attempts in other sibling folders (`claude_modernization_beta`, `legacy_modernization`, `master-antique-repair-claude`; on the Windows machine, `../claude_modernization-beta` and `../master-antique-repair-modern-beta`) are set aside. V1 starts over from the paper; do not use them as references.

Windows upgrade decisions made (2026-12-06):
- **Target .NET version:** .NET 10 (LTS). SDK 10.0.404 is installed per-user at `%LOCALAPPDATA%\Microsoft\dotnet` (via `dotnet-install.ps1`, since `winget` is not available); it is not on PATH, so call `dotnet.exe` by full path or add it.
- **Data layer:** keep EF6 6.5.1, the most literal option. `RepairShopContext`, the mappings and the migrations carry over unchanged, with Identity 2.2.2's own EF6 user store. EF Core, if ever, is a separate, labeled step.
- **Order of work:** readiness, then inventory and characterization tests (the paper's order), then translation.
- **URLs:** keep the legacy FriendlyUrls paths (`/CustomerView`, `/Account/Login`, `/TicketDetailView?id=…`) via attribute routes, so recorded scenarios replay unchanged.
- **Validation and evaluation follow the paper's proof architecture** ("Proving fidelity" and "Case study and evaluation" in the `.odt`; applied in `MODERNIZATION.md`). Characterization tests per layer, each recorded from the legacy app and locked, both apps starting from copies of one seeded snapshot: **model** (the same service calls run by a .NET Framework runner against the legacy data library and a .NET 10 runner against the upgraded one; return values, exceptions, database afterwards), **controller** (the same HTTP requests and form posts; status, redirect, errors, page data and actions, database), **view** (Playwright on Edge by element `id`, since the MVC views keep the legacy rendered `id`s; content and actions, screenshots for review only), **security** (role-by-page matrix, unchanged rules), **configuration** (each behavior-changing setting). Values that differ every run are listed in one reviewed mask file; two legacy runs must match. A gate closes each layer: every mismatch is a defect (fix) or an accepted quirk (needs the user's decision, recorded without stopping other work). The verifier adds mutation testing, a structure check (each legacy public class/method has exactly one counterpart; anything new is on a reviewed list) and its own tests. The evaluation report gives the paper's measures: equivalence rate by layer and complexity, test coverage of the inventory, mutation score, defects vs quirks, verifier-only catches, failures by kind (omitted modules, missed rules, invented behavior), time/tokens/cost per unit, and the versions needed to reproduce. This app's tests, masks and golden files live under `targets/master-antique-repair/`.

- **Postbacks:** match the legacy app exactly. A POST re-renders the page (200) where the legacy page re-renders, and redirects only where the legacy code calls `Response.Redirect`. Pages are compared on data and actions; screenshots are kept for review but do not fail the check.
- **How the work is done:** every step runs through a skill or agent in this repo, built as it is needed and applied to `targets/master-antique-repair/`, so the result is the framework proven on a real app. The user asked for the upgrade to run to completion without review stops; secondary decisions are recorded in the target's decisions report.

Windows upgrade decisions still open:
- **Freezing the legacy repo:** a tag such as `v1-baseline` on `db40440` was recommended, so every recorded test cites one fixed reference. Note that the legacy repo's `main` has since moved past `db40440`: `79fff02` and `9cc3baf` add data-migration tooling (`Scripts/migration/*.ps1` with SQLite and MySQL dialects, `Scripts/dbmigrate.cmd`, `docs/DM*.md`) without changing the app itself. The repo also has older tags (`iteration-1`, `iteration-2`, `v1.0`–`v5.0`) from earlier attempts; none of them is the V1 baseline.
- **Recording legacy behavior:** the default is the paper's approach, running the legacy app live on Windows against a database freshly built and seeded by its `Scripts/*.ps1`.
- **What "unchanged" means (remaining parts):** postbacks becoming explicit form posts with redirects, and whether UI checks compare data and actions only or visuals too.

### Platform

Work is moving from Linux to Windows. The legacy app runs only on Windows: it needs IIS or IIS Express, SQL Server and PowerShell (its `Scripts/*.ps1` create and seed the database). Two facts from its `CLAUDE.md` matter for the upgrade: the web app is a classic ASP.NET **Website** project with no `.csproj` (defined by the `.sln`, helpers in `App_Code/`), with the domain model and the single EF6 `IdentityDbContext` (`RepairShopContext`) in the separate `MasterAntiqueRepairData` class library; and the database is SQL Server **LocalDB** (`(localdb)\MSSQLLocalDB`, `.mdf` under `App_Data/`). Recording characterization tests from the live legacy system therefore has to happen on Windows. How V1 records legacy behavior is still to be decided.

## Documents in this repo

`MODERNIZATION.md` at the repo root is the human-readable account of the process (readiness, then the upgrade) and what has been proven so far; keep it current when a phase changes. The repository also holds three LibreOffice drafts in `docs/`:

- `Fidelity-First-Modernization.odt`: the white paper and the main source of truth for the method and the planned toolkit.
- `Cover_Letter.odt`: a cover letter proposing the method. It claims the toolkit is built, tested and public, so it must not go out until that is true.
- `HandoffNotes.odt`: status and next steps (fill the bracketed placeholders in both drafts, settle the cover letter's pending suggestions, re-export LibreOffice copies after editing). It refers to a literature review and planning notes that are not in the repository.

To read an `.odt` as plain text without LibreOffice (run it in Git Bash, which has `unzip`, not PowerShell):

```bash
unzip -p "docs/Fidelity-First-Modernization.odt" content.xml | sed -e 's/<\/text:[ph]>/\n/g; s/<[^>]*>//g' | grep -v '^\s*$'
```

The drafts contain placeholders like `[X]%`, `[Name]` and `[To fill: ...]`. Never invent figures, results or names to fill them.

## The toolkit (built in this repo)

**This repo is a framework.** `master-antique-repair` is its first target, not its only one; the user will apply it to other legacy projects later. So:

- Skills, agents, the harness and scripts must stay generic: no hard-coded app names, paths, ports, page names, roles, connection strings or seed scripts. Anything app-specific comes from a per-target configuration.
- Everything specific to one target (its config, inventory output, scenarios, mask file, golden results, reports) lives under `targets/<target-name>/`, e.g. `targets/master-antique-repair/`. Applying the framework to a new project means adding a new `targets/` folder, not editing the toolkit.
- When something learned from this target looks generally useful, put the general rule in the toolkit and the specific values in the target's config.
- **Never write into a legacy repo.** Run the legacy app from a copy and build into the target's `work/` folder. (The `Makefile` in `master-antique-repair` was added at the user's request for manual use; the framework does not depend on it.)

Layout:

| Path | Holds |
|---|---|
| `skills/<name>/SKILL.md` | Stack-neutral method: steps, rules, outputs. No platform commands |
| `stacks/<stack>/PROFILE.md`, `stacks/<stack>/scripts/` | Everything specific to one legacy technology: probes, runtime scripts, known pitfalls. `aspnet-webforms` (Windows PowerShell 5.1) is the only stack so far |
| `tools/fidelity-harness/` | Stack-neutral C# tool `fidelity`: `ui` (Playwright scenario recording), `dbdump`, `compare` (per-layer checks with the mask file), `coverage` (inventory ids vs tests), `structure` (Roslyn structure check) |
| `tools/model-runner/` | Runs model-layer scenarios by reflection; built for net472 (legacy library by path) and net10.0 (upgraded project via `-p:UpgradedProject=`) |
| `targets/<target>/target.json` | Everything specific to one app; names its `stack` |
| `targets/<target>/inventory.json`, `tests/`, `masks.json`, `structure-map.json`, `mutations.json` | The inventory, the locked characterization tests, the reviewed mask file, the reviewed structure map, the mutation list |
| `targets/<target>/readiness.md`, `decisions.md`, `verification.md`, … | Generated reports and recorded decisions (committed) |
| `targets/<target>/work/` | Database files, backups with password hashes, site copies, recordings, logs (gitignored, never commit) |

Commands (run from the repo root in PowerShell):

```powershell
# Whole readiness gate; writes targets\<t>\readiness.md; exit 0 READY, 1 BLOCKED
.\stacks\aspnet-webforms\scripts\Invoke-Readiness.ps1 -Target .\targets\master-antique-repair [-ReuseSnapshot]
# Pieces, for driving the legacy app by hand
.\stacks\aspnet-webforms\scripts\Test-Toolchain.ps1 -Target .\targets\master-antique-repair | Format-Table
$db = .\stacks\aspnet-webforms\scripts\Restore-Snapshot.ps1 -Target .\targets\master-antique-repair -Name legacy
.\stacks\aspnet-webforms\scripts\Start-LegacySite.ps1 -Target .\targets\master-antique-repair -Database $db   # http://localhost:57990
.\stacks\aspnet-webforms\scripts\Stop-Site.ps1 -Target .\targets\master-antique-repair
# Characterization tests: record a side (each scenario from a fresh restore), then compare
.\stacks\aspnet-webforms\scripts\Invoke-Characterization.ps1 -Target .\targets\master-antique-repair -Side legacy -OutDir .\targets\master-antique-repair\work\rec\legacy-A [-Only "u0*"] [-Instance A -PortOffset 10]
.\stacks\aspnet-webforms\scripts\Invoke-Characterization.ps1 -Target .\targets\master-antique-repair -Side upgrade -OutDir .\targets\master-antique-repair\work\rec\upgrade-A
$f = ".\targets\master-antique-repair\work\harness\fidelity.dll"   # built by Invoke-Characterization
dotnet $f compare -scenarios .\targets\master-antique-repair\tests -legacy <rec> -upgrade <rec> -masks .\targets\master-antique-repair\masks.json -out cmp.json [-only "u1*"]
dotnet $f coverage -inventory .\targets\master-antique-repair\inventory.json -scenarios .\targets\master-antique-repair\tests -out coverage.json
dotnet $f structure -legacy ..\master-antique-repair\MasterAntiqueRepair -upgrade ..\master-antique-repair-upgrade\MasterAntiqueRepair -map .\targets\master-antique-repair\structure-map.json -out structure.json
.\stacks\aspnet-webforms\scripts\Invoke-Mutations.ps1 -Target .\targets\master-antique-repair -LegacyRecording <rec>
```

`dotnet` here is the .NET 10 SDK at `%LOCALAPPDATA%\Microsoft\dotnet\dotnet.exe` (not on PATH). The UI tests regenerate from `targets/master-antique-repair/tests/generate-ui.js` (node). Two legacy recordings must compare 100% equal before upgraded results mean anything.

Every database the stack scripts create, restore or drop must be named `harness_*`; the guard is in `Common.ps1`. Never weaken it.

The paper's deliverables map onto the repositories above:

1. The demonstration conversion, in two steps: the legacy repo is upgraded to modern .NET in the upgrade repo, and the upgraded app is then converted into the Spring and Angular repos. The original 4.7.2 app stays the source of truth for both steps: characterization tests recorded from it must pass unchanged against the upgraded app and against the Spring/Angular app. The paper's design targets an Oracle database for the modernized system, while the legacy app uses SQL Server.
2. A toolkit of Claude Code skills, run by specialist subagents under one orchestrator, shipped as a plugin from this repo: manifest at `.claude-plugin/plugin.json`, one `skills/<name>/SKILL.md` per skill, with this repo also serving as a marketplace through `.claude-plugin/marketplace.json`. The plan is to build and test the skills in the project first, load them with the plugin-dir flag, and package them only once they work.
3. A step-by-step guide and an evaluation method that produce comparable measurements across projects.

Skills built and used on master-antique-repair's Windows upgrade: **readiness**, **inventory**, **characterization-tests**, **upgrade** (layer order, translation rules, gates; the Web Forms -> MVC patterns are in `stacks/aspnet-webforms/PROFILE.md`), **verification** (re-run, mutation testing, structure check, independent tests) and **reporting** (progress view and the paper's measures). Testing and verification are two skills, so that the verifier never runs the generator's own procedure. Still planned for the Spring/Angular conversion: security (fresh start), configuration and secrets, and the per-layer model/controller/view conversion skills for that stack. The upgrade's results are in `UPGRADE.md`.

## Architecture of the method (applies across all future code)

- **The legacy system is the oracle.** Characterization tests record what the legacy system does today, quirks included. They are recorded and then locked before a layer is modernized, and the new code must pass them unchanged.
- **Order of work, from known to unknown:** database (proven by exact data match), then business rules and controller contract (characterization tests), then Web Forms code-behind (tests plus review), then the view (visual comparison, loosest tolerance). Security and "everything else" run as separate tracks.
- **One owner agent per layer** analyzes the legacy code, records tests, then modernizes. A **separate verifier agent** in a fresh context runs the locked tests, checks that they really assert something (mutation testing), and writes independent tests on the riskiest layers. No agent grades its own work.
- **Every handoff ends in an artifact on disk**, such as the inventory catalogue, a test suite or a pass/fail report. The reporting skill gathers these into one progress view (not started / in progress / passed gate / needs decision).
- **Readiness before everything.** The legacy app must build, seed and run outside its IDE, from a copy, against a restorable harness database, with the target toolchain installed (`skills/readiness`). Nothing downstream is trusted until its report says READY.
- **Inventory first (after readiness).** It produces a machine-readable catalogue of pages, code-behind, DB calls, config values (from web.config/app.config, transforms, `ConfigurationManager` reads and DB tables, each with a sensitivity flag) and integrations. Every later step works from it, because the main failure mode is omission (missed modules and implicit rules).
- **Deterministic extraction where possible:** a Roslyn-based script for class and dependency structure (emitting PlantUML/Mermaid), a simple parser for markup controls and event bindings, and a versioned C#→Java conversion table as the authority. An unmapped construct is flagged and the tool stops. Threading semantics (lock reentrancy, memory model, thread pools) are flagged for human review.
- **Security is re-architected, not translated:** a modern spec (e.g. OIDC + Spring Security), a role-by-permission matrix mined from the legacy app as the test target, a forced password reset (no hash porting), and fresh secrets in a secrets manager. This is the target for the later security stage; The Windows upgrade deliberately keeps the existing hashes (see above).
- **Out of scope:** cloud migration, which is deferred to a second paper.

## Security stage (Spring/Angular conversion target design)

This applies to the Spring/Angular app only; the Windows upgrade keeps the legacy security (see above). Security is defined fresh from a spec. **No mechanisms carry over:** no Identity 2 hashes or password rules, no OWIN cookie or lockout settings, no `RepairAuthHelper`, no external-login packages, no secrets. **Only "who may do what" carries over:** the legacy roles and permissions, including ownership rules (a Customer sees only their own tickets), become the role-by-permission matrix. That matrix is a requirement and the security test target.

**Approach: standards first, AWS as the reference provider.** The app depends only on standard OIDC and X.509, so swapping Cognito for Login.gov or Keycloak, or the AWS load balancer for nginx, changes configuration, not code. AWS deployment itself stays in paper two.

- **Identity:** Amazon Cognito for all users (OIDC, MFA, hosted sign-in). Legacy users are re-created in Cognito with forced new passwords. Customers sign in with Cognito and MFA only.
- **Sessions:** backend-for-frontend (BFF). Spring is the OAuth client and keeps the tokens; Angular gets only an HttpOnly, Secure, SameSite session cookie.
- **Client certificates (mock PIV/CAC):** a mock PKI with an offline-style root CA and an issuing CA, separate from mkcert, issues one client-auth certificate per **staff member (Employees and Managers only)** as a `.p12`. Customers get no certificates. Certificates name the person under the domain (e.g. `CN=Alice Smith`, SAN `alice@audioml.org`); they come from our own CA, never from ACM or a public CA, which cannot issue user certificates. The AWS load balancer's mutual TLS checks them against an uploaded trust store and revocation list, and passes the certificate to Spring in a header. Spring accepts that header only from the load balancer; in development a local reverse proxy (e.g. nginx) mimics it. The certificate authenticates; roles always come from the matrix. A `.p12` mocks the trust model, not smart-card key protection.
- **Staff identity binding (decided):** for staff, the certificate identity and the Cognito sign-in must be the same person, giving two independent factors from two systems. A stolen password fails without the certificate; a stolen certificate fails without Cognito. Revoking a staff member means revoking the certificate and disabling the Cognito user.
- **Transport:** in production, the public ACM certificate for `audioml.org` on the AWS load balancer; Spring must trust the load balancer's forwarded headers. The certificate proves the server's identity only; it cannot issue user certificates. In development, use a mkcert certificate for the `audioml.org` names in use plus `localhost` and `127.0.0.1`, with a hosts-file entry pointing the name at the machine. A worked example of this pattern (mkcert setup, Spring Boot reading PEM files directly, Angular dev server over HTTPS with a same-origin proxy) is in `~/certs/davidharris.net/` (`README.md`, `CONFIGURATION.md`, `setup-local-cert.sh`) on the Linux machine; it was made for `davidharris.net`, so regenerate for `audioml.org`. On Windows, regenerate with a new local mkcert CA; never copy the mkcert root key or commit any `*.pem`.

**The `audioml.org` certificate** (checked 2026-12-06): ACM, us-east-1, account 476890801645, ARN `arn:aws:acm:us-east-1:476890801645:certificate/977fcac5-b684-4c51-b010-43f0f18d4224`. It covers `audioml.org` only (no `www`, no wildcard), RSA-2048, server authentication only, DNS-validated. **It is exportable** (`Export: ENABLED`, not yet exported), so it can also be installed outside AWS, e.g. on the Windows machine for local HTTPS in place of mkcert. It is not in use (no load balancers exist in the account), and ACM reports `RenewalEligibility: INELIGIBLE`. **It expires 2027-01-09**, so it must be renewed or replaced before then. The Terraform project that last used it, with the Route 53 zone, is `~/dev/audioml/audioml.org` on the Linux machine (github.com/fazuskazoo/audioml.org); read its `CLAUDE.md` before touching AWS. The AWS CLI's default profile (`melody`) is the one for `audioml.org`.

Defense in depth, by layer:

| Layer | AWS provides | The app must still do |
|---|---|---|
| Network edge | ACM certificate on the load balancer, WAF with rate-based rules on login, Shield | HSTS; trust the load balancer's forwarded headers |
| Client certificates | Load balancer mutual TLS (trust store, revocation list, certificate header) | Accept the header only from the load balancer; map the certificate identity to a user; never treat it as a role |
| Browser / Angular | — | Strict CSP; no `bypassSecurityTrust*`; no tokens in storage; CSRF cookie with Angular's built-in handling; route guards are UX only |
| Session | Cognito: OIDC, MFA, hosted sign-in | BFF with PKCE, server-side tokens, cookie flags, idle and absolute timeouts |
| API (Spring Security) | — | Deny by default; role checks from the matrix on endpoints and methods; object-level ownership checks (404 for others' records); Bean Validation on DTOs, never entities; single origin; non-revealing errors; JSON 401 for API calls; Actuator locked down |
| Data | KMS encryption at rest, managed database | Parameterized JPA queries; least-privilege database accounts; audit log append-only through database grants |
| Secrets | Secrets Manager with rotation, KMS | All secrets fresh, read at startup, none in config files |
| Audit / monitoring | CloudTrail, CloudWatch alarms | Append-only app audit log fed by Spring Security's authentication and authorization events |
| Supply chain / testing | Image scanning if containers are used | Maven/npm dependency scanning, SBOM, static and dynamic scanning, penetration test |

Security tests: the role matrix as one parameterized test (role × endpoint → expected status), a test that fails if any mapped endpoint is missing from the matrix, a forged certificate header sent directly to Spring must be refused, a revoked certificate must be refused at the load balancer, a certificate for one staff member combined with another's Cognito sign-in must be refused, a staff route reached without a certificate must be refused, and the matrix is checked both at the API (the server refuses) and in the UI (the app hides what the role can't use).

Open decisions: which hostname the modernized app uses, the apex `audioml.org`, which the current certificate covers, or a subdomain such as `repair.audioml.org`, which needs a new or extended ACM certificate; how to handle the 2027-01-09 expiry; whether the load balancer to app hop stays plain HTTP or is re-encrypted; whether the paper presents AWS as the reference implementation of standards-based security or commits to AWS; plain OpenSSL scripts versus `step-ca` (or AWS Private CA) for the mock user CA.

## Rules for conversion work

These rules come from the paper and apply whenever code is translated:

- Translate literally. Add no new abstractions, no best-practice refactors and no unrequested features. Never add a class that does not exist in the source.
- Keep improvements as a separate, labeled step, never mixed into a translation.
- Work in small units, one file or class at a time, so that any unrequested addition shows up in a small diff.
- Add a short comment on anything non-obvious.
- Never edit locked characterization tests to make them pass.
