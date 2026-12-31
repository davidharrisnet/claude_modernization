# Repairs made to the script during trial runs

Trial runs are never scored. Generated code is never repaired; only the script, its settings or the checks are.

| # | Trial step | What went wrong | Cause | Repair |
|---|---|---|---|---|
| 1 | trial-1, intent | The session ended with no result when the terminal command that started it was cut off after two minutes | How the script was launched, not the plugin | The engine runs in the background and writes every session's events to disk as they happen |
| 2 | trial-1, any | The plugin calls `python3`, which a normal Windows Python install does not have | Plugin: assumes a Unix command name | The script supplies `python3` in the session's PATH |
| 3 | Checker, calibration | 5 of 60 checks failed on the original application | The checks: lost dashes in database output, a tab not opened, a message the original never shows | Checks corrected, then 60 of 60 twice in a row |
| 4 | Stage checks | Build commands started the Linux subsystem's shell | The script | Git's own shell is located explicitly |
| 5 | Second stage's database | A LocalDB (SQL Server 2025) backup cannot be restored into SQL Server 2022 | The script's choice of image | SQL Server 2025 image |
| 6 | Second project, preparation | The sample's first start left empty tables | The sample's own SQL scripts hard-code a database name | Names substituted in the private copy; seeding now fails loudly when a table is empty |
| 7 | trial-1, map | A turn cut short by the plan's usage limit was not counted in time, tokens and cost | The script | Every turn is recorded before the wait. trial-1's first map turn is missing from its minutes; its cost is in the next turn's total (see 9) |
| 8 | trial-1, preflight | The five preflight answers stayed open although the settings had them | Without a pop-up the plugin records open items and ends, so the script never got a question to answer | Known answers are given in the workspace's CLAUDE.md before the start, marked as not a person's |
| 9 | trial-1, build | The model part was reported as $23.84 instead of $13.17 | Claude Code reports running totals when a session is resumed, and the script added them up | Reports count only what each turn added |
| 10 | trial-1, web build | The computer ran short of memory at 23:09 and the script was stopped in the middle of a turn | A turn was recorded only when it ended, so its time was lost, and a step stopped in its first turn would have started over | Each turn is recorded when it starts and resumed after a stop. This turn was entered in trial-1's record by hand. The cost of a turn cut off this way is not reported by Claude Code, so totals can be slightly low |

Repairs 3 to 6 were found by testing the script's own parts, before the trial reached them.

## Observations about the plugin, for RQ2

Collected during the trial; each is confirmed or dropped with the scored runs.

- **O1, rules.** The plugin's main method needs Claude Code's dynamic workflows, which are off by default on the Pro plan (code.claude.com/docs/en/workflows). It fell back to three helper agents and said so, but preflight had rated the step "ready with gaps" without mentioning it.
- **O2, preflight, map.** `python3` is assumed. `scc`, `cloc` and `lizard` are missing on a normal Windows machine.
- **O3, all.** The write protection the plugin recommends, `Edit(/legacy/**)`, also blocks commands that only read (`sed -n`).
- **O4, map.** The plugin has no dependency extractor for .NET: Claude wrote one for this application (`extract_topology.py`), which was the most expensive analysis step so far.
- **O5, rules.** It found defects in the original by running its compiled code, five of them confirmed that way, and rejected three claims that only comments supported. A strength.
