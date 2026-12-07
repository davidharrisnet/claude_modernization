---
name: upgrade
description: Translates a legacy application layer by layer into its modernized form (for the aspnet-webforms stack, ASP.NET Web Forms on .NET Framework to ASP.NET Core MVC on modern .NET), literally and in small units, closing each layer with a gate that runs the locked characterization tests and resolves every mismatch as a defect or an accepted quirk. Use after readiness, inventory and characterization-tests have passed.
---

# upgrade

## Preconditions

`readiness.md` says READY; `inventory.json` exists; the characterization tests are recorded,
deterministic (two legacy runs match) and locked. The upgrade repo holds only the upgraded
application.

## Order of work (known to unknown)

1. **Database and model.** Carry the data/domain library over first, sources unchanged where
   the platform allows (new project file only). Proven by the model-layer tests and the
   database comparisons.
2. **Business rules and controller contract.** One controller per legacy page, the same URLs
   (legacy URL forms redirect as before), the same redirects and re-renders, the same security
   behavior. Proven by the controller and security tests.
3. **Views.** Reproduce what each page rendered: same element ids, same visible text, same
   controls and links; the look may differ. Proven by the view tests.
4. **Configuration and everything else.** Every setting from the inventory has a counterpart
   or a recorded reason it does not.

The stack profile (`stacks/<stack>/PROFILE.md`, "Upgrade patterns") gives the concrete
translation of each legacy construct and each upgrade blocker.

## Translation rules

- Literal. No new abstractions, refactors, renames or features. Keep class, method and
  handler names so the structure check can pair them.
- Small units: one class or one page at a time.
- Every unavoidable addition (a replacement for missing platform plumbing) gets a comment
  starting `Upgrade:` and an entry in `targets/<target>/structure-map.json` with its reason.
- Platform behavior differences found by the tests are fixed where the user would see them,
  with an `Upgrade:` comment, never by changing the locked tests.

## Gates

After each layer: build, run the locked tests against the upgraded app
(`Invoke-Characterization.ps1 -Side upgrade`), compare with the legacy recording
(`fidelity compare`). For every mismatch decide:

- **defect** in the new code: fix it and re-run;
- **quirk/platform difference** accepted: record it in `targets/<target>/decisions.md` under
  "Gate decisions" as *needs decision* (it is the user's call), without stopping other work.

A layer is done when its checks all match or every remaining mismatch is recorded. Record
each gate's result (checks, matched, mismatches and their resolution) for the evaluation.

## Output

The upgraded application (upgrade repo, small commits), `structure-map.json`, gate entries in
`decisions.md`, and the recordings the verifier will re-run.
