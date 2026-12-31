# Conversion runbook

Draft 2, 2026-12-29. **Status: untested.** No one has run a conversion from this document alone. Until the rehearsal in section 9 passes, treat it as a proposed procedure, not a repeatable one.

> **Superseded 2026-12-30 by the unattended script, `convert/README.md`.** This runbook describes the earlier conversion that a person steered. It is kept as the record of that work. The comparison of the plugin with plain prompts (section 11) was cancelled by the owner. The run `prompts-1` was first recorded here as abandoned, but the owner had it continue on the evening of 2026-12-30, and it finished both steps at 23:43. Its open differences are not accepted; see `LOG.md` and `STATE.md` in `../conversion-runs/prompts-1`.

It turns the Master Antique Repair conversion (Web Forms 4.7.2 → ASP.NET Core MVC → Spring Boot + Angular) into ordered steps with prompts, approval gates and pass criteria. The first run was steered interactively and skipped several steps, so this runbook is **not a transcript of it**. Section 10 lists where the two differ.

**Goal.** Evaluate Anthropic's code-modernization plugin and Claude prompts, separately and together, to determine the best way to upgrade legacy code. Section 11 describes the comparison.

**What this app alone can show:** which approach works best *here*. It is one small app, and Claude has already converted it. A general answer needs the same comparison on at least one other legacy system.

**What "repeatable" means here.** Agent output varies between runs, so the same prompts will not give the same code. The aim is that a fresh run passes the same checks, with every difference recorded.

There is no longer a command that follows this document; to use it, work through the sections by hand. Since 2026-12-30, `/run-conversion <settings.json> <run-id>` starts the unattended script instead, which does not stop at these gates (`convert/README.md`).

How to read it:

- **GATE** means a person decides. The agent stops and waits. "Keep working" does not waive a gate.
- **Pass** is the condition for moving on. If it isn't met, stop and record why.
- Prompts are cleaned-up versions, not the original wording. Replace `<...>` before use.

## 1. Rules for every step

Put these in the workspace `CLAUDE.md` before the first prompt, so they survive context summaries and new sessions.

```text
- The legacy system is the source of truth, defects included. Never edit it. Report
  defects; a person decides whether the new app reproduces each one.
- Translate literally. No new features, refactors or fixes mixed into a translation.
  An improvement is a separate, labeled step.
- Record tests against legacy and see them pass there BEFORE writing new code.
- Never edit a locked test to make new code pass. If a test is wrong, show the evidence
  and ask. Re-run a corrected test against legacy first.
- Only a person approves a difference or a gate. Never record an approval on their behalf.
- Do not delete files, or reset or drop databases, without being asked. Tests create
  uniquely named data and assert on deltas.
- Step 1 leaves the security architecture unchanged. Record security findings for step 2.
- Never invent a number. Leave unmeasured values as "[Pending]".
- Log every decision when it is made: date, decision, who decided, why.
- Commit and push only when asked.
```

## 2. Record sheet

Fill in one per run and keep it with the evidence.

| Item | First run | This run |
|---|---|---|
| Legacy commit | `db40440` | |
| Claude Code version (step 1) | 2.1.346 | |
| Model (step 1) | claude-opus-5-5 | |
| Plugin version | 1.2.0 | |
| .NET SDK | 10.0.404 | |
| JDK / Maven | Temurin 21.0.13.1 / 3.8.6 | |
| Node / Angular | 24.24.0 / 22 | |
| Start and end of each step | not recorded | |
| Tokens and cost | not recorded | |
| Every prompt sent, verbatim | not collected (in session transcripts only) | |

**Plugin version matters.** The installed 1.2.0 `compare.py` does not check who approved a difference, so an agent's approval counts toward PROVEN. A local, unsubmitted 1.3.0 (`../claude-plugins-official`, branch `code-modernization/study-findings`) adds an `approvedBy` check. Choose one before starting and record it. With 1.2.0, a person must check every `approvedDifference` by hand.

## 3. Prerequisites

| Need | Check |
|---|---|
| Legacy app runs | It answers at `http://localhost:57962/Default`, as a **Release build without the debugger**. Under the debugger, a deliberate exception was followed by timeouts in every later Employee test. |
| Legacy data | LocalDB `(localdb)\MSSQLLocalDB`, seeded with `Seed-RegressionData.ps1`: 77 audit rows, 26 comments, 8/8/8 tickets by state. Seeding requires an empty database; do not reset one without the owner's OK. |
| .NET 10 SDK | `%LOCALAPPDATA%\Microsoft\dotnet\dotnet.exe`; set `DOTNET_ROOT`. Not on PATH. |
| Python | `py -3`. Set `PYTHONIOENCODING=utf-8`, or the plugin scripts can crash on Windows. |
| JDK 21, Node 24 | Under `C:\Users\Bilbo\tools`, not on PATH. |
| Browsers | Chrome (step 1 tests) and Edge (step 2 end-to-end). |

Start each run in a **new, empty workspace**. An agent that can read the earlier port, or project memory describing it, is not an independent run. Record any exposure that can't be avoided.

## 4. Step 1: Web Forms to ASP.NET Core MVC

Uses Anthropic's code-modernization plugin. The route is `transform`: the plugin's own documentation excludes Web Forms from `uplift`. `<system>` was `antique-repair`.

### 4.1 Set up the workspace

Export the legacy source at a fixed commit, so uncommitted work can't leak in (Git Bash, from the workspace root):

```bash
mkdir -p legacy/<system>
git -C <legacy-repo> archive <commit> | tar -x -C legacy/<system>
```

Add the section 1 rules to `CLAUDE.md`. In `.claude/settings.json`, deny edits to `legacy/` and to the original legacy repo.

**Pass:** the exported file count matches `git ls-tree -r --name-only <commit>` (239 files at `db40440`).

### 4.2 Opening prompt

```text
Migrate the legacy app in legacy/<system> to ASP.NET Core MVC on .NET 10 with the
code-modernization plugin, using its transform route. Follow the plugin's steps in order
and stop at every human gate.

Observable behavior must stay the same: URLs, messages, redirects, stored data and audit
rows. The security architecture must not change; security is upgraded in a later step.

Build one acceptance suite that runs unchanged against both apps, and get it passing
against legacy before writing any new code. The running legacy app is at <url>.

Actively look for ways the new app falls short of legacy, including behavior the old
framework supplied for free. Record them in analysis/<system>/SHORTFALLS.md.
Report results skeptically, with measured figures only.

First show me your plan. Do not write code until I approve it.
```

**GATE:** approve the plan.

### 4.3 Analysis

| Order | Command | Pass or gate |
|---|---|---|
| 1 | `/code-modernization:modernize <system> --source legacy/<system>` | Intent recorded |
| 2 | `/code-modernization:modernize-preflight <system>` | **GATE:** answer its questions. The legacy app runs. |
| 3 | `/code-modernization:modernize-assess <system>` | Inventory complete |
| 4 | `/code-modernization:modernize-map <system>` | Every page and entry point appears |
| 5 | `/code-modernization:modernize-extract-rules <system> --depth thorough` | **GATE:** approve the agent count. Every rule cites file and line. |
| 6 | `/code-modernization:modernize-review <system> all` | **GATE:** a person confirms or corrects the rules, top-priority (P0) ones first |
| 7 | `/code-modernization:modernize-brief <system>` | **GATE:** approve the phases and target versions |

Rule ids must be numeric (`RULE-001`), because the plugin's trace script ignores ids such as `RULE-SEC-03`.

`/code-modernization:modernize-status <system>` shows the next step at any time.

### 4.4 Acceptance suite, before any new code

```text
Build the acceptance suite in modernized/<system>/acceptance. Write scenarios once against
a driver interface, with one driver for legacy and one for the new app, selected by TARGET.
Cover:
- HTTP: status, redirects, exact messages, listed data, role access, database changes
- Browser: the main flows, plus validation the framework runs in the browser
- Security: lockout, throttle, password rules, password reset, redirects, cookies
- Page snapshots for old/new comparison, including paging past 10 pages
Put the numeric rule id in each test name. Run it against legacy only, and show me the
results file and every failure with its cause. Do not start the port.
```

**Pass:** every test that ran passes against legacy, every skip is explained, and the results file predates the first new code.

**GATE:** approve and lock the suite.

Two traps from the first run:

- **Login throttle:** legacy blocks an IP after 20 failed logins in 15 minutes, and a run spends about 10. Wait 15 minutes between legacy runs. The throttle test itself (`RUN_THROTTLE=1`) blocks logins from the machine for 15 minutes.
- **Browser behavior:** HTTP tests cannot see validation that Web Forms runs in the browser. The first port shipped without it, and the HTTP tests still passed.

### 4.5 Build, one module at a time

For each module in the approved brief:

```text
/code-modernization:modernize-transform <system> <module>
```

1. **GATE:** approve the module plan.
2. The agent writes the module and runs the locked suite against it.
3. **Pass:** the module's tests pass, and a planted one-line fault (in a scratch copy) makes at least one test fail.
4. **GATE:** a person reviews each old/new difference side by side, then fixes or accepts it by name.

### 4.6 Verify, in a fresh session

Close the build session and open a new one in the workspace:

```text
/code-modernization:modernize-verify <system> <module>
```

```text
You did not build this. Re-run the tests from a clean build rather than trusting saved
results. Try inputs the build never used. Compare both codebases side by side and list
anything legacy does that the new app does not. Do not fix code or approve differences.
```

**Pass, all required:**

- Every built module is PROVEN. If the acceptance project is judged as a module (a known 1.2.0 problem), record that as a tool limitation; don't hide it.
- Every P0 rule has a test that ran and passed.
- No difference lacks a named person's approval.
- `legacy/` is unchanged.
- Accounts created by legacy can log in to the new app, with their stored hashes unchanged.

PROVEN covers only what was tested. It does not cover speed, capacity, concurrency or untried inputs.

**GATE:** accept step 1, including every open item in `SHORTFALLS.md`. Then commit and tag it, so step 2 has a fixed source.

## 5. Step 2: MVC to Spring Boot and Angular

The plugin was not used for this step. The original legacy app is still the source of truth.

### 5.1 Contract and decisions

```text
Read every controller in the upgraded app at <commit>. Write docs/CONTRACT-INVENTORY.md
with every route, role, input and result, and a role-by-permission matrix. Check each row
against the services and mark anything unconfirmed. Then draft docs/REST-ENDPOINT-MAP.md
and list each place REST forces a change in behavior as a numbered decision, with options
and a recommendation. Write no Spring code.
```

**GATE:** answer each decision and log it in `docs/DECISIONS.md`. The first run settled these:

| Id | Question | First run's answer |
|---|---|---|
| D1 | Action on someone else's ticket, silently ignored by legacy | Return 404 (deliberate change) |
| D2 | Employee can take a ticket another employee holds (LD-03) | Reproduce |
| D3 | Invalid completion comment gives HTTP 500 (LD-02) | Reproduce |
| D4 | How to reuse the acceptance suite | A driver was planned but didn't work; replaced by tests named after the rules |
| D5 | Replacement for HTML snapshots | Compare the data on each page (5.4) |

### 5.2 Translate the API

Run one layer per prompt, in this order: domain, repositories and services, controllers, seed data.

```text
Translate <layer> from the upgraded app at <commit> to Java 21 / Spring Boot, literally.
Keep names, messages, table and column names, sort order and defects. Write tests alongside.
Log any .NET behavior Java does not share, such as text comparison, sorting, random numbers
or dates, in docs/DECISIONS.md. Do not fake a part that must wait for security: list it.
```

**Pass:**

- Each of the 63 rules has a line in `docs/RULE-TRACE.md`: tested, partly tested, changed, deferred or not carried over.
- The seed reproduces the legacy counts (77 / 26 / 8/8/8).
- The data comparison (5.4) has run on the slice.
- Status codes are tested over **real HTTP** as well as MockMvc. MockMvc hid a bug that turned every 403, 400 and 500 into a 401.
- Validation errors are tested without a surrounding test transaction. One hid a second bug that turned 400s into 500s.

### 5.3 Translate the UI

```text
Build the Angular front end for the <role> screens from the upgraded app's views. Keep the
paths, texts, messages and order of content. The API enforces access; route guards are for
convenience only. Add unit tests, and an end-to-end test against the live, seeded API.
```

**Pass:** unit and end-to-end tests pass, and each presentation rule is traced to a test. The first run has not done that tracing.

**Match the look from the start.** The first run built plain screens and had to rebuild them. Copy the .NET app's stylesheets unchanged, translate each page's markup, and keep its addresses. Then compare pictures and visible text of every page, at desktop and phone width: `compare_data.py --pictures`, with the same `--catalog` and `--out` options as 5.4. Every difference left over needs a person's approval.

### 5.4 Compare data with the .NET app

Do this **after each API slice**, not at the end, and before security. In the first run it was built last and found four gaps that 122 passing tests had missed.

The tool is `equivalence/compare_data.py` in the Spring repo; its rule is `equivalence/EXTRACTION-RULE.md`. It copies the legacy data to a new database, gives both apps the same rows, and compares every field. From the Spring repo:

```bash
py -3 equivalence/compare_data.py --catalog <new database name> --out equivalence/runs/<new folder>
```

It needs the .NET app already built, takes about 40 seconds once the database exists, and never overwrites earlier evidence. Reusing a catalog is fine, but don't run two comparisons on one catalog at once: each login adds an audit row.

For a new conversion, build one with this prompt:

```text
Write a proposed per-page data extraction rule for the source app and the new API: which
fields each page shows, their order, and what may be made equal first. Stop for review.
Once approved, load both apps with the same rows, compare, and report every difference.
A field the page shows and the API lacks is a difference. Do not approve differences.
Then plant one fault in a scratch copy and show that the comparison fails.
```

**GATE:** approve the extraction rule, then each difference.

**Pass:** no unapproved differences, and the planted fault is detected.

**Also check the rule trace:** each rule's test must sign in as the role the rule names. RULE-050 is about managers, but its test used an employee, and it was still counted as tested.

### 5.5 Security, sign-in and passwords

The design is in this repo's `CLAUDE.md`, "Security stage". What was built, and what was left out, is in the Spring repo's `docs/DECISIONS.md`, "Sign-in built" and "HTTPS, staff certificates, password reset". Everything runs on this machine; no cloud account is needed. Needs Docker.

1. Add a sign-in provider that speaks standard OIDC. The first run used Keycloak in Docker (`identity/keycloak.py`; `start.py` starts everything).
2. Let the API do the sign-in and hold the session. The browser gets only an HttpOnly cookie, never a token.
3. Take roles only from the Users table. Bind each user to the provider's permanent id, never to a name.
4. Move the temporary test sign-in into the test sources. Check that the jar doesn't contain it, and that the app refuses to start without sign-in settings.
5. Test every role against every endpoint, and fail the build if an endpoint is missing from the matrix. `LiveServerStatusTest` must pass against the new security chain.
6. Serve the Angular app from the API, so both share one address.
7. Run the end-to-end tests with real sign-ins (`npm run e2e`): first password change, two-step code, sign-up, log off, and a deleted user losing access.
8. Re-run every API test on SQL Server and repeat the data comparison (5.4).
9. Start the packaged app on SQL Server and sign in as its first manager.
10. Put one HTTPS entry point in front of everything, and make the app refuse requests that bypass it. Use names such as `repair.localhost`, never `localhost` itself: HSTS there breaks other local sites, including the legacy app.
11. Run the provider in production mode, with its data in the permanent database.
12. Staff certificates: test a missing one, someone else's, a revoked one, and a forged certificate header. Switch off TLS session reuse, or a revoked certificate can keep working for a while.
13. Password reset by mail: check that the link alone does not get anyone in, and works only once. Keycloak's standard flow also resets the two-step code; switch that step off.
14. Start the packaged app with the one start command on a restored copy of the real data, never first on the data itself.
15. Check the libraries for known vulnerabilities.
16. Have someone who did not build it review the security. **Not done in the first run.**

Allow for this: unit tests with a faked provider passed while real sign-ins still failed. Only the run against Keycloak found the missing admin permission and the refused rename.

### 5.6 Permanent data

1. Make the audit log append-only by database permissions, and test it with the app's own login.
2. Start the app once on a new database so that it creates its tables. Copy the legacy rows with `db/copy_legacy.py <database>`. The legacy database is only read, and the script stops unless both sides are identical.
3. Back it up with `db/backup.py <database>`, which also restores the backup and compares it.

## 6. Re-running the checks on the existing conversion

This re-tests the current code without converting anything again.

**Step 1.** Run from `master-antique-repair-upgrade/modernized/antique-repair` in Git Bash, with legacy running.

```bash
export DOTNET_ROOT="$LOCALAPPDATA/Microsoft/dotnet"; D="$DOTNET_ROOT/dotnet.exe"
export PYTHONIOENCODING=utf-8
RUN="<new folder for this run's results>"     # do not overwrite earlier evidence
NEWDB="Server=(localdb)\\MSSQLLocalDB;Database=<new catalog>;Trusted_Connection=True;MultipleActiveResultSets=true;TrustServerCertificate=True"

# 1. Copy the legacy data into a NEW catalog. The source is only read.
$D run --project app/tools/MasterAntiqueRepair.DataCopy -- \
  --source "Server=(localdb)\\MSSQLLocalDB;Database=<legacy catalog>;Trusted_Connection=True;TrustServerCertificate=True" \
  --target "$NEWDB"

# 2. Build the app and the suite, then start the app and leave it running.
$D build app/src/MasterAntiqueRepair.Web
$D build acceptance/MasterAntiqueRepair.Acceptance
(cd app/src/MasterAntiqueRepair.Web && \
  ConnectionStrings__DefaultConnection="$NEWDB" ASPNETCORE_URLS=http://localhost:5262 \
  $D bin/Debug/net10.0/MasterAntiqueRepair.Web.dll)
```

In a second terminal, set the same variables, then:

```bash
EXE=acceptance/MasterAntiqueRepair.Acceptance/bin/Debug/net10.0/MasterAntiqueRepair.Acceptance.exe
NS=MasterAntiqueRepair.Acceptance

# 3. Page snapshots FIRST, while both databases hold the same rows.
#    Legacy uses the suite's default database; DB_CONNECTION must point at the new one for TARGET=new.
env -u DB_CONNECTION TARGET=legacy SNAPSHOT_DIR="$RUN/out" $EXE -class $NS.EquivalenceSnapshot
DB_CONNECTION="$NEWDB" TARGET=new  SNAPSHOT_DIR="$RUN/out" $EXE -class $NS.EquivalenceSnapshot

# 4. Then the behavior tests on both apps.
env -u DB_CONNECTION TARGET=legacy $EXE -class- $NS.EquivalenceSnapshot -class- $NS.PerfProbe -result-trx "$RUN/legacy.trx"
DB_CONNECTION="$NEWDB" TARGET=new  $EXE -class- $NS.EquivalenceSnapshot -class- $NS.PerfProbe -result-trx "$RUN/new.trx"
```

To compare the snapshots, copy `analysis/antique-repair/equivalence/cases.json` beside `$RUN/out` and run the plugin's `scripts/compare.py` on the copy:

```bash
py -3 <plugin>/scripts/compare.py "$RUN/cases.json" --out "$RUN/EQUIVALENCE.json"
```

**Expected:** 94 passed and 1 skipped on each app (the skip is the throttle test), and 78 cases with 70 the same and 8 approved pager differences. The legacy database has grown since the recorded run, so page contents will differ from the saved files. Compare the two apps with each other, not with old output.

**Step 2.** Run from the folder that holds the sibling repos.

```bash
export JAVA_HOME="C:/Users/Bilbo/tools/jdk-21.0.13.1+2"
export PATH="/c/Users/Bilbo/tools/node-v24.24.0-win-x64:$PATH"

mvn -f master-antique-repair-spring/api/pom.xml test     # recorded: 200 passed
cd master-antique-repair-angular
npm ci
npx ng test --watch=false                                # recorded: 24 passed
npm run e2e                                              # recorded: 9 passed
```

These counts are the latest in the action log (section 12, 2026-12-30). The 200 API tests were recorded on SQL Server, run in four groups, not with the single command above.

## 7. When something goes wrong

| Situation | Do this |
|---|---|
| A test fails on legacy | The test is wrong, or the environment is. Find out which before changing either. |
| A test passes on the new app but fails on legacy | Don't count the pass. In the first run this exposed 6 faulty tests. |
| Legacy tests time out | Check for an attached debugger and the login throttle. |
| Many snapshots differ | Check that both databases hold the same rows. |
| The session is cut off or summarized | Restart from the files: `CLAUDE.md`, the decision log and `modernize-status`. Not from memory. |
| Someone says "don't ask, keep going" | Continue up to the next gate, then stop. If the owner explicitly waives a gate, log it as waived, and do not claim independent verification. |

## 8. Evidence to keep

- The record sheet and every prompt, verbatim
- Test result files for each app, including failed runs
- The rules, a person's review of them, and the rule trace
- Every old/new difference and who approved it
- Planted-fault results
- The decision log and shortfall register, waived gates included

Commit these at each accepted gate. At the time of writing, step 1 is committed locally but not pushed, and the step 2 repos have no remote.

## 9. Rehearsal: is this runbook repeatable?

1. Create an empty workspace that has no access to the earlier port or its project memory.
2. Start a fresh session with only this runbook and the legacy source.
3. Follow it exactly. Log every question, workaround and unplanned prompt: each is a gap in the runbook.
4. Run the **first run's** locked acceptance suite against the new result, as well as the suite the rehearsal wrote. This check doesn't depend on the rehearsal's own tests.
5. Fix the runbook and repeat.

**Pass:** the locked suite passes, no unapproved differences remain, and no unplanned prompt was needed. One success on this small app shows the procedure can be followed again here. It does not show that it transfers to another system.

Rehearse step 1 on its own first. Section 5.5 is now written, so step 2 can be rehearsed after that. Neither rehearsal has been done.

## 10. How the first run differed

| This runbook | First run |
|---|---|
| Assess, map, review and brief are done | Skipped |
| Rules are re-checked by a second agent | One agent wrote them, with no re-check |
| Suite passes on legacy before the port | The first legacy run came after the port was written |
| One module at a time | The whole app was ported at once |
| Verification in a fresh session | The recorded scripts ran in the session that did the work |
| Only a person approves differences | The agent approved three; the owner later reviewed and accepted all eight |
| Data comparison after each API slice | Built last, after all the endpoints |
| Prompts are logged | Only in session transcripts |

## 11. Comparing the plugin with prompts

The aim is to find out which way of working converts best. One run can't show that, so run the same conversion in variants and score each with `evaluation/RUBRIC.md`.

| Variant | Step 1 analysis and build | Everything else |
|---|---|---|
| `plugin` | Plugin commands as in section 4, every gate kept | The same |
| `prompts` | No plugin. The prompts in 4.2 and 4.4 with plugin references removed; then "List the business rules with file and line", "Port `<module>`" and the 4.6 review prompt | The same |
| `hybrid` | Plugin for rules, comparison and verification; plain prompts for building | The same |

To keep the comparison fair:

- Keep the legacy commit, model, tool versions, rules (section 1) and gates the same.
- Judge every run with the **first run's** acceptance suite, which the run must not see.
- Score in a fresh session, not the one that built it.
- Run each variant more than once. Agent output varies, so a small gap between single runs means nothing.
- Record time, tokens and cost beside the score.
- Change one thing in the runbook at a time, and note its version in the record sheet.

Start with step 1 only: it has a finished suite to judge against. The first run is a reference point, not a variant, because it skipped most of the plugin's gates.

## 12. Action log

| Date | Action | Result |
|---|---|---|
| 2026-12-29 | Built the data comparison (5.4). Two setup failures first: an SQL Server option missing from `sqlcmd`, and `JAVA_HOME` not set. Both are fixed in the script. | 540 cases: 251 same, 289 different |
| 2026-12-29 | Found four gaps in the API and one mislabeled test (RULE-050). Fixed them in the API and Angular without widening any permission. | 544 of 544 the same |
| 2026-12-29 | Planted a fault (reversed ticket order) in a scratch copy | Caught: 19 cases differed |
| 2026-12-29 | Re-ran all step 2 tests. Two new tests and one end-to-end test had mistakes of their own; corrected. | 123 Spring, 11 Angular, 4 end-to-end pass |
| 2026-12-29 | Wrote the rubric and scored the first run | Step 1: 82.6. Step 2: 59.4 |
| 2026-12-29 | Owner accepted the scoring weights and the comparison rule. The comparison step now counts as done. | Step 2: 60.4 |
| 2026-12-29 | Added the `/run-conversion` command and `evaluation/setup_run.py` | Setup works; `next` and `score` not run yet |
| 2026-12-29 | Created the run `prompts-1` (plain prompts, step 1) in `../conversion-runs/prompts-1` | Legacy source exported: 239 of 239 files. Waiting for its first session |
| 2026-12-29 | Created the run `plugin-1` (plugin, step 1) in `../conversion-runs/plugin-1` | Same runbook text and legacy source as `prompts-1`. Waiting for its first session |
| 2026-12-29 | Owner chose plugin version 1.2.0, the published one, for the plugin runs | Recorded in `plugin-1/STATE.md` |
| 2026-12-29 | `/run-conversion next` now continues through steps and stops only when a person is needed | Copied to both runs before either started |
| 2026-12-29 | Added the four metrics charts to Angular. One mistake on the way: Angular rejected how the canvases were looked up; the build caught it. | All four charts drawn, seed totals right |
| 2026-12-29 | Split account management: user records now, passwords with the security stage. Decided by Claude, not reviewed by the owner. | 152 Spring, 15 Angular, 5 end-to-end pass; comparison 549 of 549 |
| 2026-12-29 | Re-scored step 2 after the charts and accounts | Step 2: 65.0 |
| 2026-12-30 | The owner cancelled the comparison and asked for one unattended script, measured results and a rewritten paper | `convert/`, `evaluation/PROTOCOL.md`, `docs/paper/` |
| 2026-12-30 | Owner chose SQL Server over TCP for the permanent database. Added it in Docker, with migrations and a separate low-permission login for the app. | 153 API and 5 end-to-end tests pass on it; comparison 541 of 541 |
| 2026-12-30 | Problems on the way: loading rows one commit at a time was too slow; three tests assumed an empty database; the server needs 10 to 15 seconds after a restart. All fixed. | Tests can be repeated on one database |
| 2026-12-30 | Built sign-in locally with Keycloak: sessions, sign-up, log off, two-step codes, temporary passwords. Decided by Claude, not reviewed by the owner or a security reviewer. | 192 API tests pass on H2 (1 skipped); on SQL Server all 192 pass, run in three groups; 17 Angular and 6 end-to-end pass; comparison 544 of 544 |
| 2026-12-30 | Problems on the way: Keycloak refused account changes until its admin scope was added; it refused renames; its data folder was not writable, so the everyday container stopped. The new matrix check found four manager endpoints that no test covered. All fixed. | Packaged app on SQL Server: first manager signed in |
| 2026-12-30 | Re-scored step 2 after sign-in | Step 2: 75.6 |
| 2026-12-30 | Made the audit log append-only, copied the legacy data into a new database, and added backups with a test restore | 1,196 rows identical; restore identical; the app's login is refused when it tries to change audit rows |
| 2026-12-30 | Compared pictures of the screens with the .NET app for the first time. They were unstyled and arranged differently, so they were rebuilt to match. | Text the same on 40 of 42 pictures; the other two are the account panels, where passwords changed on purpose |
| 2026-12-30 | The end-to-end run caught a dialog whose button did nothing; the unit tests had missed it. Fixed, with a test that presses the real button. | 23 Angular, 6 end-to-end, 193 API tests pass on SQL Server (in four groups); comparison 551 of 551 |
| 2026-12-30 | Added the HTTPS entry point, production-mode Keycloak, staff certificates and password reset by mail. Decided by Claude, not reviewed by the owner or a security reviewer. | 200 API tests pass on SQL Server (in four groups), 24 Angular, 9 end-to-end; comparison 557 of 557 |
| 2026-12-30 | Problems on the way: the test browser's certificate proxy could not find the local names; the first version of the "someone else's certificate" test never tried to log in, so it proved nothing. Both fixed. | All the design's certificate tests pass |
| 2026-12-30 | Claude's own security review: a manager's password reset left sessions open, and a link could put any text on the home page. Fixed. Remaining gaps are listed in DECISIONS.md. | No known vulnerabilities in the libraries; not an independent review |
| 2026-12-30 | Rehearsed the first real start on a restored copy of the legacy data | The copied manager signed in; `repair_live` unchanged |
| 2026-12-30 | Re-scored step 2. Five more login rules count as tested; two of them in changed wording. "Differences approved by a person" was lowered to partly. | Step 2: 81.5 |
| 2026-12-30 | Owner accepted the remaining picture and login wording differences. Re-scored. | Step 2: 82.5 |

Sources: `docs/Modernization.html`, `SHORTFALLS.md` and `PLUGIN_SHORTCOMINGS.md` in the upgrade repo; `docs/` in the Spring repo; the Angular README; saved session transcripts.
