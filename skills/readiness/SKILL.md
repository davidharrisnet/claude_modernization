---
name: readiness
description: First gate of the investigation phase when modernizing a legacy monolith. Proves the legacy app can be built, seeded and run outside its IDE, against an isolated and restorable copy of its data, without touching the legacy repo or its working database, and that the target toolchain is installed. Produces targets/<target>/target.json and a readiness.md report ending in READY or BLOCKED. Use when starting work on a new legacy application, or when the machine or the legacy app changes.
---

# readiness

Nothing downstream (inventory, characterization tests, translation, verification) can be
trusted until the legacy app runs reliably and repeatably under the framework's control. This
skill establishes that, for any stack, and records the result as an artifact.

The method here is stack-neutral. The commands live in a **stack profile**:
`stacks/<stack>/PROFILE.md` (what to look for, known pitfalls) and `stacks/<stack>/scripts/`
(the probes and runtime scripts). A target names its stack in `target.json` (`"stack"`).

## Inputs

- The legacy repo (read-only) and, if it exists, the empty upgrade repo.
- A stack profile. If none fits the legacy app, stop and say so: writing a new profile is
  its own task, modelled on an existing one.

## Steps

1. **Pick the stack and create the target folder.** `targets/<target-name>/` with a
   `target.json` whose `"stack"` names the profile. Read the profile's PROFILE.md first.
2. **Read the legacy app's own docs and scripts** (README, CLAUDE.md, build and database
   scripts). Look for: how it is built and run today (often only from an IDE), how its database
   is created and seeded, which seed tooling can target a database by name, and which test
   accounts exist. Reuse the legacy app's own tooling wherever it can be pointed elsewhere; do
   not write a new seeder if the app has one.
3. **Identify what must never be touched**: the working database(s), the legacy repo's tracked
   files, shared services. Record the working database in `target.json`
   (`database.workingDatabase`) so the smoke test can prove it was not written to. The stack
   scripts enforce a `harness_` name prefix on every database they create or drop.
4. **Fill in `target.json`** from what was found: source paths, build inputs, connection-string
   name, harness port (never the IDE's port), seed command, and a `smoke` section (sign-in form,
   two or more accounts with different roles, the page each lands on, pages each can open, pages
   at least one role must be turned away from, and one form post that writes a row plus the SQL
   that counts it). The stack profile lists every key.
5. **Run the gate**: `stacks/<stack>/scripts/Invoke-Readiness.ps1 -Target targets/<target>`.
   It checks the toolchain on both sides, builds a snapshot with the legacy seed tooling,
   restores it, starts the legacy app from a copy against it, runs the smoke test, stops it,
   and restores again to prove the start is repeatable.
6. **Fix and re-run until READY**, or until a blocker needs the user (a missing install needing
   admin rights, an app that cannot run outside its IDE, no seed path). For each blocker, say
   what was tried. Install tools only with the user's agreement; prefer per-user installs.
7. **Record decisions** in `targets/<target>/decisions.md`: which seed path and why, what was
   worked around, legacy quirks seen during the smoke test (they become scenarios later).

## Output (commit these)

- `targets/<target>/target.json`: everything app-specific; the scripts hold nothing app-specific.
- `targets/<target>/readiness.md`: generated report, verdict READY or BLOCKED, legacy commit,
  toolchain table, snapshot row counts, smoke results, repeatability.
- `targets/<target>/decisions.md`.

`targets/<target>/work/` (database files, backups with password hashes, site copies, logs) is
gitignored and never committed.

## Rules

- **Never write into the legacy repo.** Run it from a copy; build into `work/`. If running it
  truly needs a change there, stop and ask. Read-only git only, to record the commit.
- **Never touch the working database.** Harness databases only, enforced in code.
- **Smoke ≠ characterization.** The smoke test proves the environment. Behavior is recorded
  later, from the inventory, as locked scenarios.
- Note anything nondeterministic seen on the way (time-relative seed data, in-memory state,
  salted hashes, per-request tokens): the inventory turns it into the mask file.
