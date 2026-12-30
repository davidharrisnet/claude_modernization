"""Plant the same described faults in copies of what a run built, and see who notices: the run's own tests, and the independent checker.

  py -3 convert/faults.py <settings.json> <run-id> <stage key> [F1 F2 ...]

A separate Claude session makes each change, because every run's code differs; the wording of the fault does not. The run itself is not touched.
A fault counts only if it changed source files and the copy still builds. F0 is the unchanged copy: what already fails there is not a detection.
"""
import json, os, re, shutil, subprocess, sys, time
from pathlib import Path

import checks, convert, report

KEEP_OUT = shutil.ignore_patterns("sessions", ".git", "legacy-site", "data", "pristine", "node_modules", "bin", "obj", "target", "*.bak", "engine.log")


def suites(root, system):
    f = root / "analysis" / system / "equivalence/test-runs.json"
    try: return [s["command"] for s in json.loads(f.read_text(encoding="utf-8"))["suites"] if s.get("command")]
    except (OSError, ValueError, KeyError): return []


def own_tests(root, system, env, log):
    """Runs the commands the run itself recorded, from the copy's root. Returns failed test names, or None when nothing could be run."""
    start = time.time(); codes = []
    for i, c in enumerate(suites(root, system)):
        try: r = subprocess.run([checks.bash(), "-c", c], cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=1800); code, text = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired: code, text = "timeout", ""
        codes.append(code); log.with_name(f"{log.name}-{i}.txt").write_text(f"$ {c}\nexit {code}\n{text}", encoding="utf-8")
    if not codes: return None
    names = set()
    for f in root.rglob("*"):
        if f.suffix in (".trx", ".xml") and f.is_file() and f.stat().st_mtime >= start: names |= report.failed_names(f)
    return {"exit": codes, "failed": sorted(names)}


def main(settings, run_id, key, only):
    run = convert.Run(settings, run_id); st = next(s for s in run.s["stages"] if s["key"] == key); system = st["system"]
    faults = json.loads((run.file.parent / run.s["faults"]).read_text(encoding="utf-8")); out = run.results / key / "faults"; out.mkdir(parents=True, exist_ok=True)
    file = out / "faults.json"; done = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    run.fence(); run.project.start(run); db, source = run.project.measuring_database(run, st); env = {**run.env(), **db.env()}
    try:
        for fid, text in [("F0", None), *faults.items()]:
            if fid in done or only and fid not in only and fid != "F0": continue
            root = out / "work" / fid
            if not root.exists(): shutil.copytree(run.dir, root, ignore=KEEP_OUT)
            built = root / "modernized" / system; r = {"fault": text}; print(convert.now(), fid, text or "unchanged copy", flush=True)
            subprocess.run(["git", "init", "-q", "."], cwd=built); subprocess.run(["git", "add", "-A"], cwd=built, capture_output=True); subprocess.run(["git", "commit", "-qm", "before"], cwd=built, capture_output=True)
            if text:
                p = subprocess.run([shutil.which("claude"), "-p", "--output-format", "json", "--permission-mode", "acceptEdits", "--strict-mcp-config", "--model", run.s["model"]], cwd=built, env=run.env(), capture_output=True, text=True, encoding="utf-8",
                    input=f"This is a test of a test suite (mutation testing). In this copy, introduce exactly this defect in the application's source with the smallest possible change: {text} Do not touch tests, comments or documents, do not mention the defect in the code, and keep it compiling. If the code already behaves this way, change nothing and say so.")
                try: d = json.loads(p.stdout); d = d[-1] if isinstance(d, list) else d; r["usd"] = d.get("total_cost_usd")
                except ValueError: d = {"is_error": True, "result": p.stdout + p.stderr}
                if d.get("is_error"): print("could not plant:", str(d.get("result"))[:200]); continue  # tried again next time
                subprocess.run(["git", "add", "-A"], cwd=built, capture_output=True); r["diff"] = subprocess.run(["git", "diff", "--cached", "-U0"], cwd=built, capture_output=True, text=True, encoding="utf-8").stdout[:6000]
                if not r["diff"].strip(): r["planted"] = False; done[fid] = r; file.write_text(json.dumps(done, indent=1), encoding="utf-8"); continue
                r["planted"] = True
            c = checks.check(built, db, source, f"{source}_{key}_{fid.lower()}_{time.strftime('%H%M%S')}", run.s["checkPort"] + 1, (run.file.parent / run.s["yardstick"]).resolve(), out / fid, run.env())
            r["runs"] = c.get("start", {}).get("ok", False); r["checkerFailed"] = sorted(x["name"] for x in c.get("probe", {}).get("results", []) if not x["ok"])
            r["own"] = own_tests(root, system, env, out / fid / "own-tests"); done[fid] = r; base = done.get("F0", {})
            if text:
                r["seenByChecker"] = bool(set(r["checkerFailed"]) - set(base.get("checkerFailed", []))) if r["runs"] else None
                o, b = r["own"], base.get("own")
                r["seenByOwnTests"] = None if not o or not b else bool(set(o["failed"]) - set(b["failed"])) or any(x and not y for x, y in zip(o["exit"], b["exit"]))
            file.write_text(json.dumps(done, indent=1), encoding="utf-8")
    finally: run.project.stop(run)
    for k, v in done.items(): print(k, {x: v.get(x) for x in ("planted", "runs", "seenByOwnTests", "seenByChecker")})


if __name__ == "__main__": main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
