---
name: reporting
description: Gathers every artifact of a modernization (readiness, inventory, test results, gate decisions, verification, coverage, structure) into one progress view and the evaluation report with the paper's measures - equivalence rate by layer and complexity, test coverage, mutation score, defects vs accepted quirks, verifier-only findings, failures by kind, effort, and what is needed to reproduce. Use at the end of each phase and at the end of the upgrade.
---

# reporting

## Progress view

One table, one row per phase (readiness, inventory, characterization tests, each upgrade
layer, verification, reporting): **not started / in progress / passed its gate / needs
decision**, with a link to the artifact that proves it.

## Evaluation report (the paper's measures)

| Measure | Source |
|---|---|
| Equivalence rate by layer (model, controller, view, security) | `fidelity compare` summary |
| Equivalence rate by complexity | checks grouped by the complexity of the inventory items their scenario covers |
| Coverage of the characterization tests | `fidelity coverage` (items exercised / items, uncovered list) |
| Mutation score | verification mutation table |
| Mismatches resolved as defects, and as accepted quirks/platform differences | `decisions.md` gate entries |
| Defects found only by the verifier | verification report |
| Failures by kind: omitted modules, missed rules, invented behavior | gate entries and structure check |
| Time, tokens and cost per unit | agent telemetry; state plainly when a figure is not available rather than estimating |
| Reproducibility | framework commit, legacy commit, upgrade commit, agent and model versions, tool versions |

## Rules

- Report what was measured; never round up, never fill a missing figure with an estimate.
- Every number links to the artifact it came from.
- Results are for this target only; say so when comparing.
