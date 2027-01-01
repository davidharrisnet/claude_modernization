# A repeatable process for translating a legacy web app with Claude

Draft 1, 2026-12-30. Written from run prompts-1. **It has been followed once, by the run that produced it, so its repeatability is not yet shown.** "Repeatable" means that a new run passes the same checks and records its differences. It does not mean the same code.

The route has two steps: Web Forms to .NET 10, then .NET 10 to Angular and Spring Boot. Step 1 follows RUNBOOK.md, sections 4.2 to 4.6. Step 2 was not in this run's copy of the runbook; it is described here as it was done, plus corrections marked **(new)** for things this run did late or not at all.

## Rules

1. The old app is the source of truth, defects included. Nobody edits it.
2. Translate. Do not fix or improve. Write each problem down.
3. Tests are written and pass on the old app before any new code exists. Then they are locked.
4. Only a person accepts a difference. "Keep going" waives a stop; it does not accept anything.
5. Every number in a report comes from a saved output. Anything else is "[Pending]".
6. Log each decision with its date, who made it and why.

Put these in `CLAUDE.md`, and enforce the first with a permission rule that denies edits to the old code.

## Two sets of tests

| Set | Question | Expected result |
|---|---|---|
| Locked suite | Has anything changed? | Passes on every version |
| Optional known-issue tests | Which known problems are still there? | **Fails** on every version that copies the problem, for the same reason |

A known-issue test that starts to pass is also a finding: something changed.

## Step 0: prepare

| Do | Check |
|---|---|
| Export the old code at a fixed commit, with a checksum for every file | File count matches the repository |
| Start the old app without a debugger, from that same code | It answers. **(new)** Confirm that the running copy is that commit; this run could not |
| Seed the database | Row counts match the seed |
| **(new)** Back up the seeded database at once | Every later database is restored from this file |
| Record tool versions, model, start time, and token count | Filled in before the first prompt. This run did not record tokens |

## Step 1: old app to .NET 10

| # | Do | Pass | Person |
|---|---|---|---|
| 1 | Plan (prompt A) | Plan and list of possible shortfalls exist | Approves the plan |
| 2 | List the business rules with file and line (prompt B) | Every cited line exists | Confirms the rules, and whether defects are copied |
| 3 | Write the test suite (prompt C) | All tests pass on the old app; every skip has a reason | Locks the suite |
| 4 | Port module by module (prompt D) | The module's tests pass. A planted fault makes a test fail | Approves module plans |
| 5 | Verify in a new session (prompt E) | See "Verification" below | Decides each open difference |

## Step 2: .NET 10 to Angular and Spring Boot

| # | Do | Why |
|---|---|---|
| 1 | Prove the database connection from Java first, with a small trial | It was the least certain part. LocalDB needed a special connector |
| 2 | Let the server keep deciding addresses, status codes, redirects and rules. Angular shows the page | The old behaviour lives in the server. Moving it to the browser changes it |
| 3 | Map each old button to one request, and keep the page's state encrypted between requests | This keeps what the old app did with stale pages and altered values |
| 4 | Leave out frameworks that bring their own rules (Spring Security, Angular Router, JPA) | Each would have to be adjusted back to the old behaviour |
| 5 | Put the page's first data in the document | Otherwise scripts that run at load find nothing |
| 6 | Replace only the test driver, with one that uses a real browser. Link the locked test files unchanged | An Angular page does not exist until its script has run |
| 7 | Run the locked suite in groups, each with its own app and database | The tests compare exact audit rows |
| 8 | Verify as below, against the **old** app | A comparison with .NET 10 alone would copy its mistakes |

## Verification

A passing suite is the start, not the end. In both steps, the comparisons below found differences after every test had passed.

| Check | Tool in this run |
|---|---|
| Locked suite from a clean build | `tools/spring_suite.sh` |
| Login limit test alone, on its own app | `RUN_THROTTLE=1` |
| Same pages, same rows, nothing masked: content | step 1 `tools/verify_same_data.py`, step 2 `tools/compare_rendered.js` |
| Screenshots of the same pages | `tools/compare_rendered.js` |
| Requests a normal visitor never sends | `tools/verify_requests.py` |
| Inputs the builder never tried | `tools/verify_inputs.py`, **only on a copy of the database** |
| Optional tests: same failures, same messages | `known-issue-tests/` |
| Accounts from the old app log in, hashes unchanged | small script |
| Planted faults, one per module | scratch copy |
| Checksums of the old code and the locked suite | `sha256sum -c` |

## Traps met in this run

| Trap | Avoid it by |
|---|---|
| A test input broke the old app for all managers | Trying new inputs on a copy of the database first |
| Logins a minute apart made two audit logs differ for good | A fresh copy of the data for each comparison, and logins in the same minute |
| The old app blocks an address after 20 logins | One app instance per test group; waiting 15 minutes on the old app |
| Starting an app from the wrong folder broke 11 tests | A start script that is always used |
| Many browsers at once used the memory and crashed one | Fewer at a time. A test that ended in a crash has no result; repeat it |
| A tool's own differences looked like the app's | Look at the first few differences by hand before counting |
| A test filter that matches nothing looks like success | Check the number of tests run, not only the failures |

## Prompts

A to C are in RUNBOOK.md, sections 4.2 and 4.4, and were used with the plugin references removed.

- **A, plan:** runbook 4.2
- **B, rules:** `List the business rules with file and line`
- **C, tests:** runbook 4.4
- **D, build:** `Port module <n>, <name>`
- **E, verify:** runbook 4.6, second prompt
- **F, optional tests** (cleaned up from the person's own words): `Problems you find stay in the new version. Add optional tests that fail because of each one. The locked tests show that nothing has changed.`
- **G, step 2 (new).** This run had no such prompt; the person only said to move on to it. For the next run:

```text
Translate the .NET 10 app in modernized/<system> to Angular and Spring Boot. The old app
stays the source of truth. Where .NET 10 and the old app differ, copy the old app.

Copy known problems. Do not fix or improve anything. Link the locked test files without
changing them; replace only the driver, with one that uses a real browser.

Prove the database connection first. When the suite passes, compare every page with the
old app on the same rows, content and screenshots. Record each difference as open.
```

The person's exact prompts are in LOG.md.

## What a run must hand over

The record sheet, LOG.md with every prompt, the rules, the locked suite and its checksums, test outputs including failed runs, the comparison outputs, the list of open differences, the known-issues list, and a statement of which stops were waived.
