# Scoring rubric

**Status: weights accepted by David Harris (owner), 2026-12-29,** after the first run was scored and before any comparison run. They are a judgement. Changing them means re-scoring every run.

`score.py` computes the score. Each step gets 0 to 100:

| Category | Points | Measured as |
|---|---|---|
| Business rules tested and passing | 30 | rules with a passing test, out of all recorded rules (63 here). Partly tested counts as no. |
| Output matches the source app | 25 | comparison cases that match, out of all cases. A difference counts only if a named person approved it. |
| Features present | 20 | the source app's routes that work; partly = half |
| Trustworthy evidence | 15 | eight fixed yes/no questions |
| Process followed | 10 | planned steps done; partly = half |

The eight evidence questions: tests passed on the source app before new code; rules re-checked by a second agent; rules reviewed by a person; planted fault caught; inputs not used while building; every accepted difference approved by a person; verified in a fresh session; mutation testing.

**Blockers** are listed beside the score, not averaged into it. A high score with a blocker is still not releasable.

## Limits
- "Output matches" covers only what was built. An app with one perfect page gets full marks there, so read it with "Features present".
- Yes/partly/no answers are entered by whoever evaluates. Someone other than the builder should check them.
- Scores compare runs of the same app. They say nothing about another system.
- Time, tokens and cost are recorded beside the score, not in it.
