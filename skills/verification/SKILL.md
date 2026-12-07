---
name: verification
description: Independent verification of an upgraded layer or application, by an agent that did not write the code - re-runs the locked characterization tests, checks they assert something by mutation testing (deliberate breakages must be caught), runs the structure check (every legacy class and public member has exactly one counterpart; additions are on the reviewed list), and adds its own tests on the riskiest areas. Use after the upgrade skill's gates pass, in a fresh context.
---

# verification

Whoever writes the code never grades it. The verifier works from the locked tests, the
recordings and the source, and may not change the upgraded code (mutants are made in a
throw-away copy).

## 1. Re-run the locked tests

Record the upgraded app again from the snapshot and compare with the legacy recording. The
result must equal the gate results; a difference means the gate was wrong or something
changed since.

## 2. Mutation testing (do the tests catch breakage?)

`stacks/<stack>/scripts/Invoke-Mutations.ps1 -Target <dir>` copies the upgrade repo into
`work/mutants/<id>`, applies one mutation from `targets/<target>/mutations.json` (a literal
find/replace in one file), runs the scenarios the mutation should affect against it, and
compares with the legacy recording. A mutant is **killed** if at least one check mismatches.

Choose mutations on the riskiest behavior: a removed role check, a changed validation limit,
a dropped database write, a wrong redirect, a changed lockout threshold, a swapped message,
an off-by-one in paging, a changed date format. Mutation score = killed / total. Every
surviving mutant is a finding (a missing test or an equivalent mutation, explained).

## 3. Structure check

`fidelity structure -legacy <src> -upgrade <src> -map targets/<target>/structure-map.json`
(Roslyn, syntax only). Zero problems is the gate; each reviewed addition must have a reason a
reader can check.

## 4. Independent tests on the riskiest areas

Write tests the layer's own suite does not have (sign-in, role guards, data writes, security
settings), record them on the legacy app, run them on the upgraded app, and report any defect
they find that the locked suite missed.

## Output

`targets/<target>/verification.md`: re-run result, mutation table (mutation, scenarios,
killed?), structure result, independent tests and findings. Commit it.
