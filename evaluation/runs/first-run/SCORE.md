# Score: first-run

Written by `evaluation/score.py`; do not edit. Rules: `evaluation/RUBRIC.md`.


## Step 1: Web Forms to ASP.NET Core MVC: 82.6 / 100

| Category | Measured | Points |
|---|---|---|
| Business rules tested and passing | 63 of 63 | 30.0 / 30 |
| Output matches the source app | 78 of 78 | 25.0 / 25 |
| Features present | 23 of 24 | 19.2 / 20 |
| Trustworthy evidence | 3 of 8 | 5.6 / 15 |
| Process followed | 2 of 7 | 2.9 / 10 |

**Not releasable because:**
- Overall plugin verdict is NOT PROVEN (VERIFICATION.md)
- Production key storage for sign-in cookies is not configured (SF-SEC-04)

Features present:

- yes: 23 routes (Spring docs/CONTRACT-INVENTORY.md)
- no: Mobile view (SHORTFALLS.md SF-UI-05)

Trustworthy evidence:

- no: Tests passed on the source app before new code (Modernization.html 5.3: the first legacy run came after the port)
- no: Rules re-checked by a second agent (Modernization.html Table 3)
- no: Rules reviewed by a person (Modernization.html Table 3)
- yes: A planted fault was caught (Modernization.html 5.4)
- yes: Inputs not used while building (VERIFICATION.md: 24 fresh inputs)
- yes: Every accepted difference approved by a person (cases.json approvedBy: all 8)
- no: Verified in a fresh session (Modernization.html Table 3)
- no: Mutation testing (SHORTFALLS.md SF-TEST-02)

Process followed:

- partly: Intent and preflight (Modernization.html Table 3)
- no: Assess and map (Modernization.html Table 3)
- partly: Extract rules (Modernization.html Table 3)
- no: Review rules (Modernization.html Table 3)
- no: Brief (Modernization.html Table 3)
- partly: Transform per module (Modernization.html Table 3)
- partly: Verify (Modernization.html Table 3)

## Step 2: MVC to Spring Boot and Angular: 81.5 / 100

| Category | Measured | Points |
|---|---|---|
| Business rules tested and passing | 48 of 63 | 22.9 / 30 |
| Output matches the source app | 557 of 557 | 25.0 / 25 |
| Features present | 23 of 23 | 20.0 / 20 |
| Trustworthy evidence | 2.5 of 8 | 4.7 / 15 |
| Process followed | 4.5 of 5 | 9.0 / 10 |

**Not releasable because:**
- No independent security review of the sign-in and staff certificates
- Runs only on the development machine: no production hosting, public certificate or real mail
- A person has not approved the remaining picture differences

Features present:

- yes: Home; customer, employee and manager pages; search; audit log (routes 1, 11 to 19, 21, 22) (ManagerController, TicketsController, app.routes.ts)
- yes: Metrics (route 23) (metrics-view.ts: the four charts and every figure)
- yes: Login, sign-up, log off (5 routes) (SecurityConfig, identity/, end-to-end run)
- yes: Self-service forgot and reset password (4 routes) (identity/keycloak.py, end-to-end run; by mail to a local catcher, for users who gave an address)
- yes: Manage employees and customers (route 20) (AccountsController, accounts-view.ts, end-to-end run)

Trustworthy evidence:

- no: Tests passed on the source app before new code (the comparison was built after the API)
- no: Rules re-checked by a second agent (Spring docs/RULE-TRACE.md)
- no: Rules reviewed by a person (inherited from step 1, never reviewed)
- yes: A planted fault was caught (equivalence/runs/04-planted-fault: 19 cases failed)
- yes: Inputs not used while building (EXTRACTION-RULE.md: ids and searches added for the comparison)
- partly: Every accepted difference approved by a person (DECISIONS.md: D1 to D3 delegated by the owner; the picture and login wording differences are not approved)
- no: Verified in a fresh session (same session built, fixed and compared)
- no: Mutation testing (not run)

Process followed:

- yes: Contract and decisions (Spring docs/DECISIONS.md)
- yes: Translate the API (AccountService done with the sign-in provider)
- yes: Translate the UI (all screens; pictures compared in equivalence/runs/12-final-pictures)
- yes: Compare data with the .NET app (557 of 557 match, with the API on SQL Server; the owner accepted the rule on 2026-12-29, after the comparison was built)
- partly: Security and accounts (sign-in, roles, accounts, staff certificates and HTTPS done; no independent review)
