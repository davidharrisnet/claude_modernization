"""Writes REPORT.md and report.json for one run, from saved files only. A figure that was not measured is shown as "not measured"."""
import json, re
import checks
import xml.etree.ElementTree as ET
from pathlib import Path


def load(p, default=None):
    try: return json.loads(Path(p).read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError): return default


def added(steps):
    """What each turn added. Claude Code reports running totals for a session, so a resumed turn repeats the turns before it."""
    out = {}; last = {}
    for name, v in steps.items():
        turns = []
        for t in v["turns"]:
            before = last.get(t.get("session"), {}) if t.get("session") else {}; new = dict(t)
            if t["usd"] or t["tokens"]:  # a turn without a result reports nothing, and the next one includes it
                for k in ("usd", "tokens", "outputTokens"): new[k] = max(0, t[k] - before.get(k, 0))
                last[t.get("session")] = t
            turns.append(new)
        out[name] = {**v, "turns": turns}
    return out


def failed_names(f):
    try: root = ET.parse(f).getroot()
    except (ET.ParseError, OSError): return set()
    tag = lambda e: e.tag.split("}")[-1]
    return {e.get("testName") for e in root.iter() if tag(e) == "UnitTestResult" and e.get("outcome") == "Failed"} | \
        {f"{e.get('classname')}.{e.get('name')}" for e in root.iter() if tag(e) == "testcase" and {tag(c) for c in e} & {"failure", "error"}}


def tests(folder):
    """Counts and rule ids from the runners' own result files (JUnit XML and .trx), newest result per test."""
    seen = {}
    files = [f for f in folder.rglob("*") if f.suffix in (".trx", ".xml") and not {"node_modules", "obj", "bin"} & set(f.parts)]
    for f in sorted(files, key=lambda f: f.stat().st_mtime):
        try: root = ET.parse(f).getroot()
        except (ET.ParseError, OSError): continue
        for e in root.iter():
            tag = e.tag.split("}")[-1]
            if tag == "UnitTestResult": seen[e.get("testName")] = {"Passed": "passed", "Failed": "failed"}.get(e.get("outcome"), "skipped")
            elif tag == "testcase":
                kids = {c.tag.split("}")[-1] for c in e}
                seen[f"{e.get('classname')}.{e.get('name')}"] = "failed" if kids & {"failure", "error"} else "skipped" if "skipped" in kids else "passed"
    ids = lambda want: {int(x) for n, o in seen.items() if o == want for x in re.findall(r"RULE[-_ ]?0*(\d+)", n or "", re.I)}
    return {k: sum(o == k for o in seen.values()) for k in ("passed", "failed", "skipped")}, ids("passed") - ids("failed")


def write(run):
    st = {**run.state, "steps": added(run.state["steps"])}; out, data = [], {"run": run.id, "stages": []}
    add = out.append
    add(f"# Conversion report: {run.id}\n")
    add(f"Started {st['created']}, {'finished ' + st['finished'] if st.get('finished') else '**not finished**'}. Source: {st.get('source')}. Tools: " + "; ".join(f"{k} {v}" for k, v in st.get("tools", {}).items()) + f". Model: {run.s['model']}.\n")
    bad = [k for k, v in st["steps"].items() if not v.get("ok")]
    add("## Not finished or not reviewed\n")
    out += [f"- Step without its result: `{k}`" for k in bad]
    add("- **No person reviewed anything during this run.** Every approval came from the choices file (`decisions.md`).")
    for s in run.s["stages"]:
        a, built = run.dir / "analysis" / s["system"], run.dir / "modernized" / s["system"]
        if not a.exists(): add(f"- Stage not started: {s['title']}"); continue
        v, eq = load(a / "VERIFICATION.json", {}), load(a / "EQUIVALENCE.json", {})
        text = (a / "BUSINESS_RULES.md").read_text(encoding="utf-8", errors="replace") if (a / "BUSINESS_RULES.md").exists() else ""
        rules = {int(x) for x in re.findall(r"(?m)^#{2,4} RULE-0*(\d+)", text)}
        counts, passed = tests(built) if built.exists() else ({}, set())
        more, p2 = tests(a / "equivalence") if (a / "equivalence").exists() else ({}, set())
        data["stages"].append({"key": s["key"], "title": s["title"], "rules": len(rules), "rulesWithPassingTest": len(rules & (passed | p2)), "tests": counts, "modules": sorted(p.name for p in built.iterdir() if p.is_dir()) if built.exists() else [],
            "verdict": v.get("overall") or v.get("verdict"), "moduleVerdicts": {m.get("module") or m.get("name"): m.get("verdict") for m in v.get("modules", []) if isinstance(m, dict)},
            "equivalence": {k: eq.get(k) for k in ("executed", "same", "differs", "differ", "missing") if k in eq}, "openQuestions": len(re.findall(r"(?m)^\s*- \[ \]", (a / "MODERNIZATION_BRIEF.md").read_text(encoding="utf-8", errors="replace"))) if (a / "MODERNIZATION_BRIEF.md").exists() else None})
    run.fence(); names = [h.name for h in run.hidden]
    leaks = {}
    for f in (run.dir / "sessions").glob("*.jsonl"):  # only what a session asked for, not what a listing happened to print
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if '"tool_use"' not in line: continue
            for n in names:
                if re.search(r"[/\\\\]" + re.escape(n) + r"(?![\w.-])", line): leaks.setdefault(n, set()).add(f.name)
    leaks.pop("aspnet", None)  # also the name of ordinary framework folders
    data["touchedHidden"] = {k: sorted(v) for k, v in leaks.items()}
    add(f"- Sessions that named a hidden folder in a command: {data['touchedHidden'] or 'none'}")
    results = load(run.results / "checks.json", {})
    data["checks"] = results; nm = "not measured"
    for s in data["stages"]:
        add(f"\n## {s['title']}\n\n| Measure | Result |\n|---|---|")
        add(f"| Plugin's verdict | {s['verdict'] or nm} {s['moduleVerdicts'] or ''} |")
        add(f"| Rules the plugin found | {s['rules'] or nm} |")
        add(f"| Rules named by a passing test (by name only) | {s['rulesWithPassingTest']} of {s['rules']} |" if s["rules"] else f"| Rules with a passing test | {nm} |")
        add(f"| The run's own tests | {s['tests'] or nm} |\n| Old and new output on the same input | {s['equivalence'] or nm} |\n| Questions left open in the plan | {nm if s['openQuestions'] is None else s['openQuestions']} |")
        for label, c in results.get(s["key"], {}).items():
            for name, x in checks.summary(c).items(): add(f"| Independent check after {'the builds' if label == 'built' else 'the last fix'}: {name} | {x['summary']} |")
    for f in sorted(run.results.glob("*/faults/faults.json")):
        d = load(f, {}); planted = {k: v for k, v in d.items() if v.get("planted") and v.get("runs")}; key = f.parent.parent.name
        yes = lambda k: f"{sum(v.get(k) is True for v in planted.values())} of {sum(v.get(k) is not None for v in planted.values())}"
        data.setdefault("faults", {})[key] = {k: {x: v.get(x) for x in ("fault", "planted", "runs", "seenByOwnTests", "seenByChecker")} for k, v in d.items()}
        add(f"\n## Faults planted on purpose: {key}\n\nThe run's own tests noticed {yes('seenByOwnTests')}; the independent checker noticed {yes('seenByChecker')}.\n\n| Fault | Own tests | Checker |\n|---|---|---|")
        out += [f"| {v['fault']} | {v.get('seenByOwnTests')} | {v.get('seenByChecker')} |" for v in planted.values()]
    for key, labels in results.items():
        for label, c in labels.items():
            failed = [x for x in c.get("probe", {}).get("results", []) if not x["ok"]]; d = c.get("data", {})
            if failed or d.get("structure", {}).get("missing") or d.get("rows", {}).get("different"):
                add(f"\n## Differences found: {key}, {label}\n"); out += [f"- [{x['part']}] {x['name']}: {x['error']}" for x in failed]
                out += [f"- Database part missing or changed: `{x}`" for x in d.get("structure", {}).get("missing", [])] + [f"- Rows not identical in {t}: {x}" for t, x in d.get("rows", {}).get("different", {}).items()]
    add("\n## Effort by step\n\n| Step | Result | Times the plugin stopped for a person | Minutes | Cost at list price | Tokens | Helper agents | Blocked actions |\n|---|---|---|---|---|---|---|---|")
    total = [0] * 6
    for k, v in st["steps"].items():
        t = v["turns"]; row = [v.get("stops", 0), sum(x["seconds"] for x in t) / 60, sum(x["usd"] for x in t), sum(x["tokens"] for x in t), sum(x["agents"] for x in t), sum(x["denied"] for x in t)]
        total = [a + b for a, b in zip(total, row)]
        add(f"| {k} | {'done' if v.get('ok') else 'not done'} | {row[0]} | {row[1]:.1f} | ${row[2]:.2f} | {row[3]:,} | {row[4]} | {row[5]} |")
    add(f"| **Total** | | {total[0]} | {total[1]:.1f} | ${total[2]:.2f} | {total[3]:,} | {total[4]} | {total[5]} |")
    add("\nList price is what the same work would cost through the API. On a subscription it is not billed separately. Minutes are the sessions' running time; waiting for usage limits is not included.")
    data["effort"] = dict(zip(("stops", "minutes", "usd", "tokens", "agents", "denied"), total)); data["steps"] = st["steps"]
    run.results.mkdir(parents=True, exist_ok=True); (run.results / "REPORT.md").write_text("\n".join(out) + "\n", encoding="utf-8"); (run.results / "report.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
