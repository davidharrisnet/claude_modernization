# Unattended conversion

Converts an existing .NET application with Claude Code's `code-modernization` plugin, without anyone answering questions, and writes a report of what was preserved, what was not, and what it cost.

```
py -3 convert/convert.py run convert/projects/antique-repair.json run-1     start, or resume after an interruption
py -3 convert/convert.py run convert/projects/antique-repair.json run-2 --last-stage net     only the first stage
py -3 convert/convert.py status convert/projects/antique-repair.json run-1
```

The report is `<runs folder>/_results/<run-id>/REPORT.md`. The converted code is in `<runs folder>/<run-id>/modernized/`.

## What happens
1. The source is exported at one commit into a new folder. A private copy of the old application is started on its own new database.
2. For each stage, every plugin command runs in its own Claude session: intent, preflight, assess, map, rules, review, plan, one build per part, verify, up to two rounds of fixes, security scan.
3. When the plugin stops for a person, the answer comes from `choices.json`. Each choice is logged with its options in `decisions.md` and marked as not reviewed by a person.
4. The result is measured from outside: database structure and rows, then the same browser checks as on the old application. The sessions never see these checks.
5. If the Claude plan's usage limit is reached, the script waits for the reset and continues.

## To use it on another application
- `projects/<name>.json`: where the source is, the target of each stage, its requirements and parts, ports, model, limits.
- `projects/<name>.py`: six short functions: export the source, start and stop the old application on its own database, describe it to Claude, hand one stage to the next, and name the database to measure.
- A checker for your application's behavior (`yardstick`). Without one the report still covers the database and the plugin's own evidence, but says "not measured" for behavior.
- To take another path, change `pick` and `answer` in `choices.json`, or override single choices under `choices` in the project's settings.

## Needs
Windows, Claude Code signed in with the `code-modernization` plugin installed, Python 3.12+, Git for Windows, Chrome, `sqlcmd`, and what the old and new applications need (here IIS Express, LocalDB, .NET 10, JDK 21, Maven, Node, Docker).

## Limits
- It uses Claude Code's automatic permission mode, not a bypass. A blocked action is counted in the report.
- It never pushes, and never deletes a run or a database it did not create.
- Approvals by the script are not a person's review. Do not release a converted application on the strength of this report alone.
