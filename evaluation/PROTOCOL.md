# Measurement protocol

**Fixed 2026-12-30, before any scored run.** Trial runs (`trial-*`) are for repairing the script and are never scored. Any later change is listed at the end with its date and reason, and every scored run is measured again.

## Design
Subject: a small ASP.NET Web Forms application, exported at one commit. Treatment: Anthropic's `code-modernization` plugin 1.2.0, driven by `convert/convert.py`, first to ASP.NET Core MVC on .NET 10, then to Spring Boot and Angular. Planned: three identical runs (`run-1` to `run-3`), then one run on a second project. If usage or time runs short, fewer runs are made, not fewer checks, and the paper says how many.

A run counts whatever its outcome. It is excluded only if the machine or the account stopped it, and the reason is reported. The generated code is never repaired by hand.

## Measures and pass marks
| Question | Measure | How | Pass mark |
|---|---|---|---|
| 1 Fidelity: model and database | Tables, columns, types, keys and indexes that exist in the new database; rows and values preserved; the same action leaves the same data | Compared by code with the original's database | 100%; deliberate omissions are listed apart and still count as missing |
| 1 Fidelity: business logic | Yardstick checks that pass, out of all | `evaluation/probe`, the same checks on old and new | 100% |
| 1 Fidelity: view | Screens reachable, main actions done in a real browser, visible text the same | `evaluation/probe` | Screens and actions 100%; text reported, no pass mark |
| 1 Fidelity: security | Findings by severity | The plugin's scan plus the yardstick's security checks | None; reported only |
| 1 Coverage | Lines of the original run by the yardstick | Coverage tool if it works on this kind of site, else "not measured" | None; reported only |
| 2 Failures | Every failed check, blocked step and manual repair of the script, traced to a plugin step | Failure log with evidence | None; reported only |
| 3 Separate checking | Defects the yardstick finds in work the run called finished; planted faults the run's own tests catch | Same planted faults in every run | None; both numbers reported |
| 4 Effort | Minutes, tokens, list-price cost, helper agents and stops for a person, per step | Claude Code's own result records | None; reported only |
| 5 Baseline | None exists | | No savings are claimed |
| 6 Repeatability | Spread of every number above across identical runs | Range, not a significance test: three runs are too few | None; reported only |

## Planted faults
Eight fixed descriptions for the main application and four for the second project (`convert/projects/*-faults.json`), written 2026-12-30 before any scored run. A separate session plants each in its own copy. A fault counts if it changed the source and the copy still starts. "Noticed" means a test fails that passes on the unchanged copy.

## Rules
- The yardstick must pass completely on the original before it is used. A check that cannot is removed for every run and listed.
- The runs cannot read the yardstick, earlier conversions or each other. Session logs are searched for those paths afterwards, and any hit is reported.
- What a run says about itself (its verdict, its rule count, its tests) is reported next to the independent result, never in place of it.
- A rule "named by a passing test" is weaker than a rule that was checked, and is labelled so.
- Something not measured is written "not measured". It is never estimated.

## Known threats
- One small main application and one plugin version. Nothing here generalizes by itself.
- The yardstick was written with Claude's help and draws on rules found in an earlier conversion of the same application, so it can share that conversion's blind spots.
- The person who ordered the study also owns the application. No decision inside a run is reviewed by a person.
- The model behind the plugin can change between runs; its name and the tool versions are recorded.
- An earlier, hand-guided conversion of the same application influenced the script's settings. It is described in the paper but not scored as plugin output.

## Changes after fixing
None.
