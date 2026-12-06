# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Current state

There is no code yet: no build, lint or test commands exist. The repository holds three LibreOffice drafts in `docs/`:

- `Fidelity-First-Modernization.odt`: the white paper and the main source of truth for the method and the planned toolkit.
- `Cover_Letter.odt`: a cover letter proposing the method. It claims the toolkit is built, tested and public, so it must not go out until that is true.
- `HandoffNotes.odt`: status and next steps (fill the bracketed placeholders in both drafts, settle the cover letter's pending suggestions, re-export LibreOffice copies after editing). It refers to a literature review and planning notes that are not in the repository.

To read an `.odt` as plain text without LibreOffice:

```bash
unzip -p "docs/Fidelity-First-Modernization.odt" content.xml | sed -e 's/<\/text:[ph]>/\n/g; s/<[^>]*>//g' | grep -v '^\s*$'
```

The drafts contain placeholders like `[X]%`, `[Name]` and `[To fill: ...]`. Never invent figures, results or names to fill them.

## What this repository is meant to become

According to the paper, the public repository will hold:

1. A demonstration conversion of a .NET Framework 4.7.2 Web Forms app (C#, Oracle database) to Java 21, Spring Boot 4 and an Angular/TypeScript front end calling REST endpoints.
2. A toolkit of Claude Code skills, run by specialist subagents under one orchestrator, shipped as a plugin: manifest at `.claude-plugin/plugin.json`, one `skills/<name>/SKILL.md` per skill, with the repo also serving as a marketplace through `.claude-plugin/marketplace.json`. The plan is to build and test the skills in the project first, load them with the plugin-dir flag, and package them only once they work.
3. A step-by-step guide and an evaluation method that produce comparable measurements across projects.

Planned skills: inventory, testing (characterization tests), model, controller, view, security, configuration and secrets, verification, and reporting. Whether testing and verification are one skill or two is still open.

## Architecture of the method (applies across all future code)

- **The legacy system is the oracle.** Characterization tests record what the legacy system does today, quirks included. They are recorded and then locked before a layer is modernized, and the new code must pass them unchanged.
- **Order of work, from known to unknown:** database (proven by exact data match), then business rules and controller contract (characterization tests), then Web Forms code-behind (tests plus review), then the view (visual comparison, loosest tolerance). Security and "everything else" run as separate tracks.
- **One owner agent per layer** analyzes the legacy code, records tests, then modernizes. A **separate verifier agent** in a fresh context runs the locked tests, checks that they really assert something (mutation testing), and writes independent tests on the riskiest layers. No agent grades its own work.
- **Every handoff ends in an artifact on disk**, such as the inventory catalogue, a test suite or a pass/fail report. The reporting skill gathers these into one progress view (not started / in progress / passed gate / needs decision).
- **Inventory first.** It produces a machine-readable catalogue of pages, code-behind, DB calls, config values (from web.config/app.config, transforms, `ConfigurationManager` reads and DB tables, each with a sensitivity flag) and integrations. Every later step works from it, because the main failure mode is omission (missed modules and implicit rules).
- **Deterministic extraction where possible:** a Roslyn-based script for class and dependency structure (emitting PlantUML/Mermaid), a simple parser for markup controls and event bindings, and a versioned C#→Java conversion table as the authority. An unmapped construct is flagged and the tool stops. Threading semantics (lock reentrancy, memory model, thread pools) are flagged for human review.
- **Security is re-architected, not translated:** a modern spec (e.g. OIDC + Spring Security), a role-by-permission matrix mined from the legacy app as the test target, a forced password reset (no hash porting), and fresh secrets in a secrets manager.
- **Out of scope:** cloud migration, which is deferred to a second paper.

## Rules for conversion work

These rules come from the paper and apply whenever code is translated:

- Translate literally. Add no new abstractions, no best-practice refactors and no unrequested features. Never add a class that does not exist in the source.
- Keep improvements as a separate, labeled step, never mixed into a translation.
- Work in small units, one file or class at a time, so that any unrequested addition shows up in a small diff.
- Add a short comment on anything non-obvious.
- Never edit locked characterization tests to make them pass.
