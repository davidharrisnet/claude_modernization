---
name: characterization-tests
description: Records what the legacy system does today, layer by layer (model, controller, view, security, configuration), as scenario files run side by side against the legacy app and later the modernized one, from one restorable snapshot. Writes targets/<target>/tests/**, the reviewed mask file, and the legacy recordings; proves the recordings are deterministic (two legacy runs must match) and locks them. Use after inventory, before any translation.
---

# characterization-tests

The legacy system is the specification. These tests say how it **does** work, quirks
included, not how it should. They are recorded from the legacy app, locked, and the
modernized app must pass them unchanged.

## Layers and scenario kinds

| Layer | Scenario file | What goes in | What is compared |
|---|---|---|---|
| model | `tests/model/*.json` with `"calls"` | the same service calls (type, method, args) | return values (shallow), exceptions and messages, every database table afterwards |
| controller | `tests/ui/*.json` with `"steps"` | the same page requests, clicks, selections, form posts | final URL, redirect hops, final status, dialogs |
| view | same UI scenarios | the same screens | title, visible text, visible controls (id, type, value, options), buttons, links |
| security | `tests/security/*.json` (`"layer": "security"`) | every role + anonymous against every URL | the controller checks above, counted as security |
| configuration | scenarios touching each behavior-changing setting | the running system | the setting's effect |

Every scenario lists the inventory ids it exercises in `"covers"`.

UI step kinds (tools/fidelity-harness `ui`): `goto`, `fill`, `select`, `check`, `click`,
`regoto` (GET the current URL again), `newContext` (fresh cookies); any step may carry
`"capture": false`. Drive pages through the **element ids** the legacy page renders; the
modernized views must keep them. Generate repetitive scenarios with a small script kept next
to them (e.g. `tests/generate-ui.js`) and commit both.

## Coverage to aim for

Every page for every role and for anonymous visitors (the security matrix, including legacy
URL forms such as `.aspx` and an unknown URL); every event handler; every rule's success and
failure paths (validation messages, lockouts, throttles, ownership, deleted accounts,
tokens); every page state that renders differently (empty/full lists, errors shown). Then run
`fidelity coverage` and either add tests or list each uncovered item as a known gap.

## The mask file (`targets/<target>/masks.json`)

Only values that legitimately differ between runs, each with a `_why`: generated control
names in postback links, tokens in URLs, ports of side-by-side runs, timestamps produced by
the run itself (`runTimeDates`), salted hashes and random stamps (`db.baselineColumns`,
`model.maskFields`). Hidden inputs are never recorded. Build it from the inventory's
nondeterminism list. Never add a mask to make an upgraded-side mismatch go away unless the
value also differs between two legacy runs or is genuinely produced by the test rig.

## Procedure

1. Write the scenarios and the mask file.
2. Record the legacy app twice (stack script `Invoke-Characterization.ps1 -Side legacy`
   into two folders) and compare the two runs with `fidelity compare`. **They must match
   100%.** Any difference is either missing determinism (fix the mask or the scenario) or a
   flaky scenario (fix it). This proves the masks are enough and no more.
3. Lock: commit the scenarios, masks and the legacy recording's summary; from now on the
   agent building the new code may not edit them. The recordings themselves live in the
   gitignored `work/` folder (they contain password hashes); re-record from the locked
   scenarios and snapshot whenever needed (same-day for date-dependent pages).

## Rules

- Record, never assert expectations by hand: the recording is the expectation.
- A scenario that fails the same way on both sides is still a match (it documents behavior).
- Keep every scenario independent: the stack scripts restore the snapshot and restart the
  app before each one.
