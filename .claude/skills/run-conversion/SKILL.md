---
name: run-conversion
description: Run, resume or score one conversion from docs/RUNBOOK.md
argument-hint: setup <run-id> <plugin|prompts|hybrid> | next | score <run-id>
disable-model-invocation: true
---

Arguments: $ARGUMENTS

You run one conversion by the runbook, one gate at a time. Never skip a gate, never approve for the person, and never report a step as done without its evidence file.

## setup <run-id> <variant>  (run in claude_modernization)
1. Run `py -3 evaluation/setup_run.py <run-id> <variant>`. It creates `../conversion-runs/<run-id>` with the legacy source and only the runbook sections a run may see, and never overwrites a run.
2. Tell the person to open a **new** Claude Code session in that folder and type `/run-conversion next`.

## next  (run in the run's folder; keeps going until a person is needed)
1. Read `STATE.md` and `RUNBOOK.md`. If a gate is open, show what must be decided and ask. Record the answer, the person and the time.
2. Do the next step for this variant (section 11).
3. Check the step's **Pass** line against real output. If it fails, record why and stop.
4. Append to `LOG.md`: start and end time, the prompt used word for word, unplanned prompts, problems, evidence files.
5. Update `STATE.md`, then go straight on to the next step from 2. Do not ask whether to continue.
6. Stop only at a gate, a failed **Pass** line, a "fresh session" step, or something only the person can do (such as starting the legacy app). Say in a few lines what was done, what passed and what they must decide. Put every open question in that one message.

## score <run-id>  (run in claude_modernization, in a fresh session)
1. Read `evaluation/RUBRIC.md`.
2. Run the first run's acceptance suite against the result (runbook 9, item 4), and the run's own tests and comparison.
3. Write `evaluation/runs/<run-id>/step1.json` (and `step2.json`) in the format of `evaluation/runs/first-run/`, with a source for every answer. If unsure, answer "no".
4. Run `py -3 evaluation/score.py evaluation/runs/<run-id>`.
5. Write `EVALUATION.md` there: what went well, what went badly, how it compares with earlier runs, and what to change in the runbook. Propose the changes; edit the runbook only when the person agrees.
