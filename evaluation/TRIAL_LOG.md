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
| 7 | trial-1, map | A turn cut short by the plan's usage limit was not counted in time, tokens and cost | The script | Every turn is recorded before the wait. trial-1's first map turn is missing from its totals |

Repairs 3 to 6 were found by testing the script's own parts, before the trial reached them.
