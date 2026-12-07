---
name: inventory
description: Second gate of the investigation phase (after readiness). Produces targets/<target>/inventory.json, the machine-readable catalogue every later step works from - pages and their event handlers, services, business rules, configuration (with sensitivity), integrations, database objects - plus three scans (nondeterminism, upgrade blockers, page contract) and a low/medium/high complexity rating per item. Use before writing any characterization test or translating any code.
---

# inventory

The main way modernizations fail is omission: modules, rules and settings nobody noticed.
The inventory turns "notice everything" into "work through a list", and its ids are what the
characterization tests declare they cover, so coverage can be measured.

## Read everything

Every tracked source file of the legacy repo: pages and code-behind, shared code, class
libraries, config files and their transforms, scripts, migrations. Do not sample. Read the
legacy app's own docs, but trust the code where they disagree.

## Produce `targets/<target>/inventory.json`

| Section | One entry per | Fields |
|---|---|---|
| `pages` | page load, postback/event handler, data-binding handler, master-page behavior, unused page/control | `id` (`Page.Handler`), `source`, `kind` (page-load, postback, async-postback, binding, client-validation, security, unused), `complexity`, `notes` |
| `services` | public service/domain method with behavior | `id` (`Class.Method`), `complexity` |
| `rules` | business rule, wherever it lives | `id` (`R-Name`), `rule` (one sentence), `source` |
| `configuration` | setting (config files, transforms, code reads, database, machine level) | `id`, `where`, `readBy`, `variesByEnvironment`, `sensitive`, `upgrade` |
| `integrations` | outside system, CDN, mail, file share | `id`, `what` |
| `database` | tables, indexes, procedures, triggers, migrations | counts and names |
| `nondeterminism` | source of run-to-run variation | `what`, `where`, `handling` (how the tests neutralize it) |
| `upgradeBlockers` | thing that does not exist on the target platform | `id`, `what`, `replacement` |
| `pageContract` | per page: what the browser receives (element ids, postback style - full vs partial, redirects vs re-renders) | free-form, used by the view work |

Complexity: **low** = one method, no branching beyond a guard; **medium** = several branches or
dependencies; **high** = many branches, several services, security-sensitive or time-dependent.

Mark anything unreachable as `kind: "unused"` with the reason. It is not translated, and the
structure map lists it as removed with the same reason.

## Scans the stack profile helps with

- **Nondeterminism**: every `DateTime.Now`/`UtcNow`, `Guid.NewGuid`, `Random`, in-memory
  static state, salted hashing, tokens, and `ORDER BY`s that can tie. Each gets a handling
  entry; the mask file is built from this list, not from failing tests.
- **Upgrade blockers**: the stack profile's PROFILE.md lists the usual ones (for
  aspnet-webforms: System.Web pages and controls, UpdatePanel, validators, HttpContext.Current,
  OWIN, FriendlyUrls, Global.asax, bundling, Web.config reads, machine.config providers, culture
  data, exception-message formats).
- **Page contract**: capture each page's rendered HTML for each role (anonymous included) and
  note the element ids, form posts, auto-postbacks, partial postbacks and redirects.

## Output

`inventory.json` (committed). Coverage is measured later with
`tools/fidelity-harness` `coverage -inventory ... -scenarios ...`.
