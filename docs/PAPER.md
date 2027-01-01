# Nothing Has Changed: Translating a Legacy Web Forms Application with an AI Coding Agent and Checking That Its Behaviour Stayed the Same

**Draft, 2026-12-30.** Case study of one run (prompts-1). Written by Claude, the agent that did the work, from the run's log and saved outputs. A person has not yet reviewed it. Values not measured are marked [Pending].

## Abstract

We used an AI coding agent, Claude Code, to translate a small ASP.NET Web Forms application in two steps: first to .NET 10, then to Angular and Spring Boot. The goal was to change nothing a user could notice, known defects included. Before any code was translated, the agent wrote 76 business rules and a test suite that passed on the old application. The suite was then locked. All 113 tests that ran passed on all three versions. The comparisons made after that still found differences: six kinds in the .NET 10 version, which were recorded and left, and two in the Angular and Spring version, which were corrected to match the original. Smaller ones remain in both and are listed. In the final comparison, 67 of 68 page views of the Angular version had the same content as the original; the other differed by 4 pixels in the width of a chart, which did not recur in 20 repeated loads. We conclude that, in this case, a passing test suite was needed but was not enough, and that comparing complete pages on identical data was the most productive additional check. This is one run on one small application. It does not show that the method works in general, or that it is better than another.

## 1. Introduction

Old applications are often rewritten because their framework is out of date, not because they do the wrong thing. The owner then wants the same behaviour on a new base. AI agents can now do much of this work, which moves the difficulty from writing code to showing that nothing has changed.

This paper reports one such translation and asks:

- **RQ1.** Can an agent translate the application in two steps so that a test suite locked beforehand passes unchanged on each version?
- **RQ2.** Which differences remain after the suite passes, and which checks find them?
- **RQ3.** What did the person have to do?
- **RQ4.** Which parts of the work can be written down as a process for others to repeat?

The run is part of a planned comparison of three ways of working: with Anthropic's code-modernization plugin, with prompts only, and with a mix. This run used prompts only. **The comparison itself is not reported here:** the results of the other runs are [Pending].

## 2. Related work

**How well models translate code.** Pan et al. [1] tested language models on 1,700 code samples and found correct translations in 2.1% to 47.3% of cases, depending on the model. Newer work studies agents on whole repositories. In SWE Refactor Bench [2], 28 of 520 runs (5.4%) passed all three stages of its evaluation. RepoMod-Bench [3] and FreshBrew [4] are designed so that an agent cannot do well by satisfying weak or visible tests. In an industrial case, Alves et al. [5] moved 12 features from Visual Basic 6 to C# with Claude Code and measured an average equivalence of 70%.

**Changes nobody notices.** Reddy et al. [6] found that models changed the behaviour of old Python code in 39.7% of attempts on snippets chosen to be difficult. Mahmud et al. [7] found that asking a model to modernize working PHP files broke many of them. AgentModernize [8] treats modernization as keeping behaviour rather than translating syntax, and writes the business rules down first. We do the same with a plain list of rules.

**Large-scale practice.** Google has reported on using language models for its internal migrations [9, 10].

**Methods.** Tests that record what a system does now, rather than what it should do, are known as characterization tests [11]. Running the same input through two programs and comparing the answers is differential testing [12]. Our approach combines both.

We read the abstracts of [1] to [10], not the full papers. [11] and [12] are cited from general knowledge, with only their bibliographic details checked.

## 3. The application

Master Antique Repair manages repair tickets for a shop. Customers submit repairs, employees take and complete them, and managers administer accounts, search, and view an audit log and metrics. It uses Web Forms on .NET Framework 4.7.2, Entity Framework 6, ASP.NET Identity 2 and SQL Server.

| Version | Non-blank lines |
|---|---|
| Web Forms | 1,740 C#, 1,264 markup |
| .NET 10 | 3,466 C#, 1,199 Razor |
| Angular and Spring Boot | 2,768 Java, 824 TypeScript, 863 HTML |

The new versions are larger partly because they contain code for things Web Forms supplied for free, such as page state, address rules, paging and checks in the browser.

## 4. Method

### 4.1 Rules for the agent

The old application is the source of truth, defects included. The agent may not edit it, may not change a locked test, may not accept a difference, and may not fix or improve anything. The person made the last point a hard rule during the run: "Your job is to modernize and translate the application, not fix bugs."

### 4.2 Two sets of tests

- The **locked suite** answers one question: has anything changed? It was written and passed on the old application before any new code existed. Test names carry the numbers of the rules they check.
- The **optional tests** state what a user would expect where the application has a known problem. They are meant to fail. A faithful translation fails them in the same way as the original.

The second set came from the person's instruction to "let the tests fail". It keeps known problems visible without mixing repairs into the translation.

### 4.3 Steps

1. The agent listed 76 business rules with file and line. The person confirmed them.
2. It wrote the suite and ran it on the old application. The person locked it.
3. It translated the application to .NET 10 in six modules.
4. A new session, which had not built the port, verified it with new inputs.
5. It translated the .NET 10 version to Angular and Spring Boot, with the old application as the reference wherever the two differed.
6. It verified that version against the old one.

In step 5 the locked test files were compiled unchanged. Only the driver, the part that operates the application, was replaced. The original driver reads HTML from the server. An Angular page exists only after its script has run, so the new driver uses a real browser. The Angular suite therefore checks the same statements by a different route.

The Angular version keeps decisions on the server: addresses, status codes, redirects, rules and page state. Spring Security, the Angular Router and JPA were left out, because each has rules of its own that would have replaced the old ones.

### 4.4 Checks beyond the suite

- **Same data.** Both applications ran on copies of the same rows, so that pages could be compared without masking ids or times.
- **Rendered pages.** For the Angular version, a browser opened each page in both applications and compared every visible element, its text and a screenshot.
- **Unusual requests.** 117 requests that a normal visitor does not send.
- **New inputs.** Text the builder had not tried, such as emoji and control characters.
- **Planted faults.** Known errors put into a scratch copy, to see whether the suite notices.
- **Accounts.** Accounts created by the old application log in to the new one.

## 5. Results

### 5.1 RQ1: the locked suite passes on every version

| | Web Forms | .NET 10 | Angular and Spring |
|---|---|---|---|
| Passed | 113 | 113 | 113 |
| Failed | 0 | 0 | 0 |
| Skipped | 4 | 4 | 4 |
| Login limit test, run separately (one of the 4) | passed | passed | passed |

The other three skipped tests were never run: reset links older than an hour, metrics with no completed ticket, and a metrics period shorter than seven days. The second was checked by hand on both new versions. Passing tests name 75 of the 76 rules. That a rule is named does not mean all of it is tested.

These are final results. The first full run of the Angular version had one failure: charts were drawn after the page had loaded, not during loading. The application was changed; the test was not.

**Planted faults.** In the Angular and Spring version, six planted faults, one in each module, were all caught. (The system stopped that run early because memory was low, after all six had been caught.) In the .NET 10 version, at least one fault was caught in every module, but one was missed: a completion date stored one day late.

### 5.2 RQ2: what the suite did not see

**.NET 10.** All of these were found after the suite had passed:

| Difference | Found by |
|---|---|
| A user whose name contains one of 63 unusual letters, such as `µ`, can sign up but not log in | Trying 48,973 letters |
| One emoji at a certain place in a description breaks the old Search page for all managers; the new page still opens | New inputs |
| 45 of 117 unusual requests get a different answer | Unusual requests |
| Altered form posts are treated differently | New inputs |
| A null character gives an error page instead of a message | New inputs |

On ordinary pages, no difference was found: 849 page views, about 1.08 million lines, 0 different. That comparison did not run scripts. A later one in a real browser, made for the Angular version, showed a sixth difference: after a search, the .NET 10 page keeps its full title, while the old application shortens the title after such updates on the pages we could test.

**Angular and Spring.** The suite passed with 113 tests, and the rendered-page comparison then found two more differences at once: the page title after an in-place update, and the emoji problem, which the new version did not reproduce. Both were corrected to match the old application. After that:

| Check against the old application | Result |
|---|---|
| Page views with the same content | 67 of 68 (52,489 lines) |
| The other one | Chart 4 pixels wider or narrower. Not seen again in 20 loads of each application |
| Screenshots | 63 of 68 identical. The others are the chart page and four audit log views with the same rows. The one we examined was scrolled 12 pixels further |
| Unusual requests | 23 of 117 get a different status, address or encoding. By the same count, .NET 10 has 43 |
| Old accounts that log in, password hash unchanged | 15 of 15 tried |

The old Search page could not be compared, because this run had broken it (section 6). It was compared with .NET 10 instead: 377 page views, 6 different, all because of the title described above. Of those, 87 screenshots differ slightly: at most 254 pixels at the edge of a word in 86 of them, and invisible steps of 1 in 255 in the other.

**Known problems were copied.** The 21 optional tests that fail on the old application also fail on the Angular version, with the same messages.

| Optional tests | Web Forms | .NET 10 | Angular and Spring |
|---|---|---|---|
| Known problems (23) | 21 failed, 2 skipped | 20 failed, 1 passed, 2 skipped | 21 failed, 2 skipped |
| Differences from the old application (9) | 9 passed | 9 failed | 2 failed, 7 passed |
| Gap in the locked suite (1) | passed | passed | passed |

One of the seven, a form post with 1,100 extra fields, proves little: the Angular version does not read such posts.

The second translation is closer to the original than the first. We do not read this as an advantage of Spring. The agent already knew the differences found in .NET 10 and built the second version with them in mind.

### 5.3 RQ3: what the person did

The person approved the plan, confirmed the rules, locked the suite, approved the module plans, reset and seeded the database, and set the rule against fixing. They waived the stops between modules, and later the review at the end of step 1. **They have not accepted the remaining differences.** The Angular and Spring step was done without a person present, so its design decisions are the agent's and have not been reviewed.

| Work, 2026-12-30 | Clock time |
|---|---|
| Plan and rules | 08:12 to 08:17 |
| Test suite, including a wait for the database | 08:20 to 08:49 |
| .NET 10, module 1 | 18:06 to 18:16 |
| .NET 10, modules 2 to 6 | 19:35 to 20:24 |
| Verification of .NET 10 | 20:54 to 21:16 |
| Angular and Spring, until the suite passed | after 22:20 to about 22:58 |
| Verification of Angular and Spring | about 22:59 to 23:43 |
| Tokens and cost | [Pending] |

Clock times include waiting for tests. They exclude the person's reading and thinking. No human estimate for the same work exists, so no saving is claimed.

### 5.4 RQ4: what can be repeated

The steps, prompts, checks and traps are written down in [PROCESS.md](PROCESS.md). Whether another run following it reaches the same result is [Pending].

## 6. Discussion

**A passing suite was not enough.** In both steps every test passed while differences remained. The agent wrote the rules, the tests and the translation, so an omission in one is likely in all three. The checks that helped were those that did not depend on what the agent had thought of: whole pages compared line by line, and inputs chosen to be strange.

**Defects are part of the behaviour.** The .NET 10 version did not reproduce the emoji problem, and no test noticed. Under the rule "nothing changes" that is a difference, although a user would welcome it. Writing it down leaves the decision to the owner.

**The framework hides behaviour.** Many of the differences came from things no source file mentions: how the server treats a long address, how SQL Server compares letters, how Web Forms sets the title in a partial update.

**The checks can do damage.** A test input broke the Search page of the running old application, by creating two tickets that it cannot display. The page still fails, and the locked suite's Search tests would now fail there. New inputs should be tried on a copy first.

**Tools need checking too.** Several differences reported at first were faults of the comparison tool, such as logins made a minute apart, or a browser that had run out of memory.

## 7. Limits

- One small application, one run, one model. No general claim is possible, and nothing here compares ways of working.
- The agent wrote the rules, the suite, the translations, the checks and this paper. Verification of .NET 10 was done in a separate session, but by the same model. Verification of the Angular version was done **in the session that built it**, which is weaker.
- The agent was not blind to earlier work. The runbook described problems from an earlier conversion of the same application, and the database server listed databases left by earlier runs. No earlier code was opened.
- The running old application was served from a folder this run could not read, so it was not shown to be the same code as the copy that was translated.
- The final comparison opened a sample of the choices on the Administration page, and compared screenshots of those only for the upper left part of 3,000 by 2,500 pixels, because the page is over 14,000 pixels wide with this data.
- Not measured: speed, many users at once, other browsers than Chrome, accessibility, and how easy the new code is to maintain. The security problems of the old application are still present in both new versions, by instruction. Neither should go into use before its owner has read the known-issues list.
- Tokens and cost were not recorded.

## 8. Conclusion

In this run, an agent translated a small Web Forms application to .NET 10 and then to Angular and Spring Boot, and a test suite locked beforehand passed on each version. Differences remained after the tests passed. They were found by comparing whole pages on the same data and by trying unusual input. The practical advice is modest: lock tests against the old system first, keep known defects visible in tests that are meant to fail, and do not take a passing suite as proof that nothing has changed.

The next steps are to repeat the process in new runs, to score this run with a suite it has not seen, and to compare the three ways of working.

## Where the evidence is

| Claim | File in the run folder |
|---|---|
| Suite on the old application and .NET 10 | `evidence/verify/legacy-full.txt`, `new-full.txt` |
| Suite on Angular and Spring | `evidence/spring/tests-1.txt` to `tests-4.txt`, `throttle.txt` |
| Page comparisons | `evidence/verify/same-data.txt`, `evidence/spring/rendered/` |
| Unusual requests | `evidence/verify/requests.txt`, `evidence/spring/requests.txt` |
| Optional tests | `evidence/known-issues/`, `evidence/spring/known-issues/` |
| Planted faults | `evidence/new/m2-m6-planted-faults.txt`, `evidence/spring/planted-faults/` |
| Open differences and known problems | `analysis/antique-repair/SHORTFALLS.md`, `modernized/antique-repair/KNOWN-ISSUES.md` |
| Decisions, prompts and times | `LOG.md` |

## References

1. R. Pan et al. "Lost in Translation: A Study of Bugs Introduced by Large Language Models while Translating Code." ICSE 2024. [arXiv:2308.03109](https://arxiv.org/abs/2308.03109)
2. D. Hong et al. "SWE Refactor Bench: Can Coding Agents Complete a Long-Horizon, Whole-Repository Stack Migration?" 2026. [arXiv:2608.23564](https://arxiv.org/abs/2608.23564)
3. X. Li et al. "RepoMod-Bench: A Benchmark for Code Repository Modernization via Implementation-Agnostic Testing." 2026. [arXiv:2602.22518](https://arxiv.org/abs/2602.22518)
4. V. May et al. "FreshBrew: A Benchmark for Evaluating AI Agents on Java Code Migration." 2025. [arXiv:2510.04852](https://arxiv.org/abs/2510.04852)
5. I. da S. R. Alves, C. Politowski, J. E. Montandon. "Legacy System Modernization with Coding Agents: A Case Study." 2026. [arXiv:2608.28972](https://arxiv.org/abs/2608.28972)
6. G. C. P. Reddy, A. Lolla, H. Sanku. "Articulate but Wrong: Self-Review Failures in LLM-Based Code Modernization." 2026. [arXiv:2605.21537](https://arxiv.org/abs/2605.21537)
7. A. Mahmud et al. "When Modernization Breaks Working Code: A Single-File Study of LLMs on Legacy PHP." 2026. [arXiv:2610.40269](https://arxiv.org/abs/2610.40269)
8. S. N. Ahmed, M. Galib. "AgentModernize: Preserving Business Logic in Legacy Modernization with Multi-Agent LLMs and Behavioral Specification Graphs." 2026. [arXiv:2605.17535](https://arxiv.org/abs/2605.17535)
9. S. Nikolov et al. "How is Google using AI for internal code migrations?" 2025. [arXiv:2501.06972](https://arxiv.org/abs/2501.06972)
10. C. Ziftci et al. "Migrating Code At Scale With LLMs At Google." 2025. [arXiv:2504.09691](https://arxiv.org/abs/2504.09691)
11. M. C. Feathers. *Working Effectively with Legacy Code.* Prentice Hall, 2004.
12. W. M. McKeeman. "Differential Testing for Software." *Digital Technical Journal* 10(1), 100–107, 1998.
