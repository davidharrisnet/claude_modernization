# Evaluation of the first run, 2026-12-30

The owner accepted the scoring weights and the comparison rule on 2026-12-29, after seeing the results. Still provisional: the session that wrote this also built part of step 2. Figures: [SCORE.md](SCORE.md).

| Step | Score |
|---|---|
| 1. Web Forms to ASP.NET Core MVC | **82.6** |
| 2. MVC to Spring Boot and Angular | **82.5** (59.4 when first scored; 60.4 once the comparison rule was accepted; 65.0 with charts and account records; 75.6 with sign-in; 81.5 with staff certificates, HTTPS and password reset; 82.5 once the owner accepted the remaining differences) |

Neither step is releasable; the blockers are in SCORE.md.

## What went well
- Step 1 reproduces legacy closely: all 63 rules have a passing test, and 70 of 78 pages are identical. The owner accepted the other 8.
- For the read-only pages built in step 2, the API now returns the same data as the .NET app in all 557 cases, running on SQL Server.
- Planted faults were caught in both steps.

## What went badly
- **Tests written from rules were not enough.** With all 122 Spring tests passing, the first comparison found differences in 289 of 540 cases. Four causes:
  1. The API did not say whether a comment came from an employee or a customer. The pages list them apart.
  2. It did not return the date an account was created.
  3. It had no list of active accounts in name order.
  4. The manager could not get the unassigned list from the endpoint meant for it.
- **One rule was marked tested when it was not.** RULE-050 is about managers, but its test signed in as an employee.
- **Step 1's quality gates were mostly skipped:** 2 of 7 process points, 3 of 8 evidence points.
- **Tests with a faked sign-in provider were not enough either.** They passed while real sign-ins still failed; only the end-to-end run against Keycloak showed it.
- **Matching data did not mean matching screens.** Every data case matched while the Angular pages were still unstyled and arranged differently; only the picture comparison showed it.
- Step 2 runs only on the development machine, and its security has had no independent review. Fifteen of the 63 rules have no passing test there, most because the sign-in provider replaced them.

## What this says about the plugin
Little, so far. Most of its workflow was not run, so step 1's result cannot be credited to it, and there is no run without it to compare against.

- **Its scripts helped:** the page comparison found real defects in the port.
- **Its verdict was too generous:** version 1.2.0 said PROVEN for the app although the human gates had been skipped.
- **Unknown:** whether its analysis steps lead to a better conversion than plain prompts.

## Changes made to the plan
1. Compare data straight after building each API slice, not at the end.
2. For each rule, check that its test signs in as the role the rule names.
3. Compare pictures of each screen as soon as it is built.
4. Run the conversion in variants, so the plugin and the prompts can be compared (runbook section 11).
