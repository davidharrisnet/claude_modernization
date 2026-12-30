"""Score conversion steps with the fixed rules in evaluation/RUBRIC.md.

  py -3 evaluation/score.py evaluation/runs/<run-id>

Reads every step*.json in the folder and writes SCORE.md and SCORE.json there. Test and comparison counts are
read from the result files the step names; the rest are yes/partly/no answers, each with its source.
"""
import json, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path

DEV = Path(__file__).resolve().parents[2]  # the folder holding the sibling repos
WEIGHTS = {"rules": 30, "sameOutput": 25, "features": 20, "evidence": 15, "process": 10}
LABELS = {"rules": "Business rules tested and passing", "sameOutput": "Output matches the source app", "features": "Features present",
          "evidence": "Trustworthy evidence", "process": "Process followed"}
EVIDENCE = ["Tests passed on the source app before new code", "Rules re-checked by a second agent", "Rules reviewed by a person",
            "A planted fault was caught", "Inputs not used while building", "Every accepted difference approved by a person",
            "Verified in a fresh session", "Mutation testing"]
VALUE = {"yes": 1.0, "partly": 0.5, "no": 0.0}


def rules(r):
    ids = set(r.get("list", []))
    for f in r.get("trx", []):
        for x in ET.parse(DEV / f).iter():
            if x.tag.endswith("UnitTestResult") and x.get("outcome") == "Passed":
                ids |= {int(i) for i in re.findall(r"RULE_(\d{3})", x.get("testName"))}
    return len(ids & set(range(1, r["total"] + 1))), r["total"]


def same(s):
    d = json.loads((DEV / s["file"]).read_text(encoding="utf-8"))
    if isinstance(d["cases"], int): return d["same"], d["cases"]             # compare_data.py
    # The plugin's compare.py. A difference counts as passing only when a person approved it.
    by = {c["id"]: c.get("approvedBy") or "" for c in json.loads((DEV / s["approvals"]).read_text(encoding="utf-8"))["cases"]}
    person = lambda i: by[i].strip() and "agent" not in by[i].lower()
    return sum(c["verdict"] == "same" or bool(c["approvedDifference"] and person(c["id"])) for c in d["cases"]), len(d["cases"])


def answers(items):
    for i in items:
        if i["answer"] not in VALUE or not i.get("source"): raise SystemExit(f"needs yes/partly/no and a source: {i}")
    return sum(VALUE[i["answer"]] * i.get("count", 1) for i in items), sum(i.get("count", 1) for i in items)


def main(folder):
    out, md = [], [f"# Score: {folder.name}\n", "Written by `evaluation/score.py`; do not edit. Rules: `evaluation/RUBRIC.md`.\n"]
    for f in sorted(folder.glob("step*.json")):
        s = json.loads(f.read_text(encoding="utf-8"))
        if [e["item"] for e in s["evidence"]] != EVIDENCE: raise SystemExit(f"{f.name}: evidence items must be exactly the rubric's eight")
        got = {"rules": rules(s["rules"]), "sameOutput": same(s["sameOutput"]), "features": answers(s["features"]),
               "evidence": answers(s["evidence"]), "process": answers(s["process"])}
        points = {k: WEIGHTS[k] * a / b for k, (a, b) in got.items()}
        total = round(sum(points.values()), 1)
        out.append({"step": s["step"], "total": total, "points": {k: round(v, 1) for k, v in points.items()}, "counts": got, "blockers": s["blockers"]})
        md += [f"\n## {s['step']}: {total} / 100\n", "| Category | Measured | Points |", "|---|---|---|"]
        md += [f"| {LABELS[k]} | {got[k][0]:g} of {got[k][1]:g} | {points[k]:.1f} / {WEIGHTS[k]} |" for k in WEIGHTS]
        md += ["\n**Not releasable because:**"] + [f"- {b}" for b in s["blockers"]] if s["blockers"] else []
        for k in ("features", "evidence", "process"):
            md += [f"\n{LABELS[k]}:\n"] + [f"- {i['answer']}: {i['item']} ({i['source']})" for i in s[k]]
    (folder / "SCORE.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (folder / "SCORE.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    for o in out: print(o["total"], o["step"], o["points"])


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
