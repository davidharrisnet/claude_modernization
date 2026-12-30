---
name: run-conversion
description: Convert a .NET application with the code-modernization plugin, unattended, and report what was preserved and what it cost
---

Run `py -3 convert/convert.py run <settings.json> <run-id>` in the background from the repository root and wait for it to end. `$ARGUMENTS` holds the settings file and the run id; the default settings are `convert/projects/antique-repair.json`. It resumes where it stopped, waits for usage limits by itself and never needs an answer. When it ends, read `<runs folder>/_results/<run-id>/REPORT.md` and give the user its main results, including what was not measured. Never repair the generated code. Details: `convert/README.md`.
