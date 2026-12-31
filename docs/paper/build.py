"""Builds the paper from its sections and the saved results: py -3 docs/paper/build.py
Every measured number comes from report.json, checks.json or faults.json. An unknown {{name}} stops the build, so nothing can be left blank unnoticed."""
import datetime as dt, html, json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
cfg = json.loads((HERE / "runs.json").read_text(encoding="utf-8")); RES = Path(os.path.expandvars(cfg["results"]))
load = lambda p, d=None: json.loads(Path(p).read_text(encoding="utf-8")) if Path(p).exists() else d
runs = {r: load(RES / r / "report.json") for r in cfg["runs"]}; runs = {k: v for k, v in runs.items() if v}
esc = lambda x: html.escape(str(x)); NM = "not measured"


def table(head, rows): return "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"
def stage(run, key): return next((s for s in runs[run]["stages"] if s["key"] == key), None)
def chk(run, key, label): return runs[run].get("checks", {}).get(key, {}).get(label, {})
def of(a): return f"{a[0]} of {a[1]} ({100 * a[0] / a[1]:.1f}%)" if a and a[1] else NM


def part(c, what):
    if what in ("structure", "rows"): d = c.get("data", {}).get(what); return (d["same"], d["all"]) if d else None
    p = c.get("probe", {}).get("parts", {}).get(what); return (p["passed"], p["all"]) if p else None


def fidelity(key):
    rows = []
    for name, what in (("Database structure", "structure"), ("Database rows", "rows"), ("Business logic", "business"), ("View", "view"), ("Security behavior", "security")):
        for label, when in (("built", "after the builds"), ("final", "after the last repair")):
            rows.append([f"{name}, {when}", *(of(part(chk(r, key, label), what)) for r in with_stage(key))])
    return table(["Measure", *with_stage(key)], rows)


def with_stage(key): return [r for r in runs if stage(r, key)]


def claims(key): return table(["The run's own statement", *with_stage(key)], [
    ["Verdict computed by the plugin", *(esc(stage(r, key)["verdict"] or NM) for r in with_stage(key))], ["Rules it extracted", *(stage(r, key)["rules"] or NM for r in with_stage(key))],
    ["Rules named by a passing test", *(of((stage(r, key)["rulesWithPassingTest"], stage(r, key)["rules"])) for r in with_stage(key))],
    ["Its own tests: passed / failed / skipped", *(" / ".join(str(stage(r, key)["tests"].get(k, 0)) for k in ("passed", "failed", "skipped")) if stage(r, key)["tests"] else NM for r in with_stage(key))]])


def faults(key):
    rows = []; have = [r for r in runs if runs[r].get("faults", {}).get(key)]
    if not have: return f"<p>Planted faults: {NM}.</p>"
    say = lambda v, k: "not planted" if not v or not v.get("planted") else "did not start" if not v.get("runs") else {True: "yes", False: "<b>no</b>", None: NM}[v.get(k)]
    for f in sorted({k for r in have for k in runs[r]["faults"][key] if k != "F0"}):
        text = next(runs[r]["faults"][key][f]["fault"] for r in have if f in runs[r]["faults"][key])
        rows.append([esc(text), *(f"{say(runs[r]['faults'][key].get(f), 'seenByOwnTests')} / {say(runs[r]['faults'][key].get(f), 'seenByChecker')}" for r in have)])
    return table(["Planted fault: noticed by own tests / by the checker", *have], rows)


def effort(key):
    groups = (("Analysis and plan", r"/(intent|preflight|assess|map|rules|review|brief)$"), ("Building", r"/build/"), ("Verification", r"/verify"), ("Repair", r"/fix"), ("Security scan", r"/harden$")); rows = []
    def cell(r, pat):
        t = [x for k, v in runs[r]["steps"].items() if k.startswith(key + "/") and re.search(pat, k) for x in v["turns"]]
        return f"{sum(x['seconds'] for x in t) / 60:.0f} min, {sum(x['tokens'] for x in t) / 1e6:.1f}M, ${sum(x['usd'] for x in t):.2f}" if t else NM
    for name, pat in (*groups, ("Total", ".")): rows.append([name, *(cell(r, pat) for r in with_stage(key))])
    rows.append(["Times it stopped for a person", *(sum(v.get("stops", 0) for k, v in runs[r]["steps"].items() if k.startswith(key + "/")) for r in with_stage(key))])
    return table(["Step: minutes, tokens, list price", *with_stage(key)], rows)


def yard(file):
    p = load(ROOT / "evaluation/probe" / file)["parts"]; return {**{k: v["all"] for k, v in p.items()}, "all": sum(v["all"] for v in p.values())}


y, y2 = yard("calibration.json"), yard("calibration-eshop.json")
values = {"date": f"{dt.date.today():%d %B %Y}", "model": cfg["model"], **{f"yard_{k}": y[k] for k in ("all", "business", "view", "security")}, "yard2_all": y2["all"]}
for key in ("net", "spring"): values |= {f"{n}_{key}": f(key) if with_stage(key) else f"<p>No run reached this stage; {NM}.</p>" for n, f in (("fidelity", fidelity), ("claims", claims), ("faults", faults), ("effort", effort))}
values["abstract"] = (HERE / "00-abstract.html").read_text(encoding="utf-8") if (HERE / "00-abstract.html").exists() else "<p>[to be written from the results]</p>"
body = "".join(f.read_text(encoding="utf-8") for f in sorted(HERE.glob("0[1-9]-*.html")))
for _ in range(2): body = re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m[1]]) if m[1] in values else sys.exit(f"no value for {m[0]}"), body)
css = "body{font-family:'Times New Roman',serif;font-size:11pt;line-height:1.3}h1{font-size:18pt;text-align:center}h2{font-size:13pt}h3{font-size:11pt}.byline{text-align:center}table{border-collapse:collapse;width:100%;font-size:9pt}td,th{border:1px solid #888;padding:3px;text-align:left;vertical-align:top}"
out = HERE / "Fidelity-First-Modernization.html"; out.write_text(f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>Fidelity First</title><style>{css}</style></head><body>{body}</body></html>", encoding="utf-8")
if "--html" not in sys.argv:
    for kind, ext in (("odt:writer8", "odt"), ("pdf:writer_web_pdf_Export", "pdf")):
        r = subprocess.run([r"C:\Program Files\LibreOffice\program\soffice.exe", "--headless", "--infilter=HTML (StarWriter)" if ext == "odt" else "--headless", "--convert-to", kind, "--outdir", str(HERE), str(out)], capture_output=True, text=True, timeout=300)
        print(ext, r.returncode, (r.stdout + r.stderr).strip()[-150:])
print("built with runs:", list(runs) or "none")
