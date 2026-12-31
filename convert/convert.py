"""Convert an existing .NET application with Claude Code's code-modernization plugin, unattended, and measure how it went.

  py -3 convert/convert.py run <settings.json> <run-id> [--until STEP | --last-stage KEY]   start, or resume where it stopped
  py -3 convert/convert.py status <settings.json> <run-id>
  py -3 convert/convert.py report <settings.json> <run-id>               write REPORT.md again from the saved results

Each plugin command runs in its own Claude session. The plugin stops wherever it wants a person; the engine then answers from
choices.json, resumes the session and COUNTS the stop. Those answers are never recorded as a person's review.
Whether a step is done is decided by the files it left, not by what Claude says. Everything goes into <runs folder>/<run-id>:
state.json (progress, time, cost, stops), decisions.md (every choice with its options) and sessions/ (each raw result).
It never deletes a run, never pushes, and uses Claude's "auto" permission mode, not a bypass.
"""
import argparse, datetime as dt, importlib.util, json, os, re, shutil, subprocess, sys, time, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import checks, report
ADVANCE = ("intent", "preflight", "describeNodes", "rulesDepth")
PLUGIN = "code-modernization@claude-plugins-official"
LIMIT = re.compile(r"(usage|rate|session|weekly|5-hour|hour)[ -]limit|limit (reached|will reset)|hit your .*limit|overloaded", re.I)


def now(): return dt.datetime.now().isoformat(timespec="seconds")
def unix(p): return p.drive[0].lower() + p.as_posix()[2:] if p.drive else p.as_posix().lstrip('/')
def load(p): return json.loads(Path(p).read_text(encoding="utf-8"))


class Run:
    def __init__(self, settings, run_id):
        if not re.fullmatch(r"[a-z0-9-]+", run_id): sys.exit("run id: lower-case letters, digits and - only")
        self.file = Path(settings).resolve(); self.s = load(self.file)
        self.choices = {**load(HERE / "choices.json"), **self.s.get("choices", {})}
        self.dir = Path(os.path.expandvars(self.s["runsFolder"])).resolve() / run_id
        self.results = self.dir.parent / "_results" / run_id  # outside the run: its sessions cannot read what is measured about them
        self.id, self.state_file = run_id, self.dir / "state.json"
        self.state = load(self.state_file) if self.state_file.exists() else {"run": run_id, "created": now(), "steps": {}}
        sys.path.insert(0, str(self.file.parent)); spec = importlib.util.spec_from_file_location("project", self.file.parent / self.s["project"])
        self.project = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.project)

    def save(self):
        t = self.state_file.with_suffix(".tmp"); t.write_text(json.dumps(self.state, indent=1), encoding="utf-8"); t.replace(self.state_file)

    def choose(self, key, where):
        """Look up a choice and log it with the options that were not taken."""
        c = self.choices[key]
        if c["pick"] not in c["options"]: sys.exit(f"choices: {key} picks something that is not an option")
        line = f"| {now()} | {where} | {c['question']} | {'; '.join(c['options'])} | **{c['pick']}** | {c['why']} |\n"
        f = self.dir / "decisions.md"
        if not f.exists(): f.write_text("# Decisions\n\nTaken from the choices file by the script. **None was reviewed by a person during the run.**\n\n| When | Step | Question | Options | Picked | Why |\n|---|---|---|---|---|---|\n", encoding="utf-8")
        with f.open("a", encoding="utf-8") as h: h.write(line)
        return c.get("answer", c["pick"])

    # ---- setting up -------------------------------------------------------------------------------------------------
    def setup(self):
        if self.state.get("ready"): return
        self.dir.mkdir(parents=True, exist_ok=True); (self.dir / "sessions").mkdir(exist_ok=True)
        self.state["source"] = self.project.export_source(self.s, self.dir / "legacy")
        subprocess.run(["git", "init", "-q", str(self.dir)], check=True)
        (self.dir / ".gitignore").write_text("bin/\nobj/\nnode_modules/\ntarget/\n.run/\n*.bak\n.env\n", encoding="utf-8")
        self.state["tools"] = {n: self.version(c) for n, c in self.s.get("tools", {}).items()}
        self.state["ready"] = now(); self.save()

    def fence(self):
        """What the sessions may not read or change, including every other run. report.py also searches the logs for these paths."""
        hidden = [Path(os.path.expandvars(h)).resolve() for h in self.s.get("hidden", [])] + [d for d in self.dir.parent.iterdir() if d.is_dir() and d != self.dir]
        deny = ["Edit(/legacy/**)"] + [f"{t}(//{unix(h)}/**)" for h in hidden for t in ("Read", "Edit")]
        (self.dir / ".claude").mkdir(exist_ok=True)
        (self.dir / ".claude/settings.json").write_text(json.dumps({"enabledPlugins": {PLUGIN: True}, "autoMemoryEnabled": False, **({"enableWorkflows": True} if self.choices["workflows"]["pick"] == "Turn them on" else {}), "permissions": {"deny": deny}}, indent=1), encoding="utf-8")
        self.hidden = hidden

    def version(self, cmd):
        r = subprocess.run(cmd, capture_output=True, text=True, env=self.env(), shell=True)
        return ((r.stdout + r.stderr).strip().splitlines() or ["not found"])[0][:120]

    def env(self):
        e = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
        for k in [k for k in e if k.startswith("CLAUDE")]: del e[k]  # a session started from inside another must not inherit it
        for k, v in self.s.get("env", {}).items(): e[k] = os.path.expandvars(v)
        e["PATH"] = os.pathsep.join([str(HERE / "bin"), *(os.path.expandvars(p) for p in self.s.get("path", [])), e["PATH"]])
        return e

    def rules(self, stage):
        """The workspace's CLAUDE.md: facts and the owner's requirements for this stage. Approvals are NOT in it: the plugin must ask."""
        (self.dir / "CLAUDE.md").write_text(
            f"# Conversion run {self.id}: {stage['title']}\n\nThis is an unattended run: nobody can answer pop-ups. When a command needs a person, end your turn with the question; an answer will follow.\n\n"
            "- Never edit anything under `legacy/`. Never read other projects on this machine.\n- Run every command and helper in the foreground and wait for it. Stop what you start.\n"
            "- Create new, uniquely named databases only. Never drop, reset or overwrite one you did not create in this run.\n- Never push. Never invent a number.\n"
            "- Never record an approval, sign a document or accept a difference in a person's name.\n\n## Facts\n\n" + "\n".join(f"- {x}" for x in self.project.facts(self, stage)) +
            "\n\n## Answers given in advance by the settings file\n\nFor the plugin's intent, preflight, map and rules commands. Not a person's review.\n\n" + "\n".join(f"- {self.choices[k]['question']} {self.choices[k].get('answer', self.choices[k]['pick'])}" for k in ADVANCE) +
            "\n\n## Requirements\n\n" + "\n".join(f"- {x}" for x in stage["requirements"]) + "\n", encoding="utf-8")

    # ---- one Claude session -----------------------------------------------------------------------------------------
    def claude(self, step, prompt, resume=None):
        rec = self.state["steps"].setdefault(step, {"started": now(), "turns": []})
        args = [shutil.which("claude"), "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "auto", "--strict-mcp-config", "--model", self.s["model"]]
        if self.s.get("maxUsdPerTurn"): args += ["--max-budget-usd", str(self.s["maxUsdPerTurn"])]
        session = resume or str(uuid.uuid4()); first = not resume
        while True:
            n = len(list((self.dir / "sessions").glob("*.jsonl"))) + 1; log = self.dir / "sessions" / f"{n:03d}-{re.sub('[^a-z0-9-]+', '-', step.lower())}.jsonl"
            t = time.time(); print(f"{now()} {step}: {prompt[:110]!r}", flush=True); code = None
            rec["open"] = {"session": session, "log": log.name, "prompt": prompt[:300], "began": t}; self.save()
            with log.open("w", encoding="utf-8") as out, log.with_suffix(".err").open("w+", encoding="utf-8") as err:
                p = subprocess.Popen([*args, *(["--session-id", session] if first else ["--resume", session])], stdin=subprocess.PIPE, stdout=out, stderr=err, text=True, encoding="utf-8", cwd=self.dir, env=self.env())
                try: p.communicate(prompt, timeout=self.s["maxMinutesPerTurn"] * 60); code = p.returncode
                except subprocess.TimeoutExpired: subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True) if os.name == "nt" else p.kill()
                err.seek(0); err = err.read()
            events = [json.loads(x) for x in log.read_text(encoding="utf-8", errors="replace").splitlines() if x.startswith("{") and x.endswith("}")]
            d = next((e for e in reversed(events) if e.get("type") == "result"), {"is_error": True, "result": f"no result; exit code {code}; {err[-1500:]}"})
            d["session_id"] = session; text = str(d.get("result") or ""); began = any(e.get("type") == "assistant" for e in events)
            sub = d.get("subagent_stats") or {}
            models = d.get("modelUsage") or {}
            limits = [e["rate_limit_info"].get("unifiedWindows", {}) for e in events if e.get("type") == "rate_limit_event"]
            if limits: rec["planUsed"] = {k: v.get("utilization") for k, v in limits[-1].items()}
            rec.pop("open", None)
            rec["turns"].append({"prompt": prompt[:300], "seconds": round(time.time() - t), "usd": round(d.get("total_cost_usd") or 0, 4), "error": bool(d.get("is_error")), "limit": bool(d.get("is_error") and LIMIT.search(text + err)),
                "tokens": sum(m.get(k, 0) for m in models.values() for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")),
                "outputTokens": sum(m.get("outputTokens", 0) for m in models.values()), "agents": sub.get("spawned", 0), "denied": len(d.get("permission_denials") or []), "session": session if began else resume, "exit": code, "log": log.name, "said": text[-1500:]})
            if d.get("is_error") and LIMIT.search(text + err):  # wait for the usage limit to reset, however long it takes
                rec["limitWaits"] = rec.get("limitWaits", 0) + 1; self.save()
                wait = max([600] + [e["rate_limit_info"].get("resetsAt", 0) - time.time() + 60 for e in events if e.get("type") == "rate_limit_event" and e["rate_limit_info"].get("status") not in ("allowed", "allowed_warning")])
                print(f"{now()} {step}: usage limit, waiting {wait / 60:.0f} minutes: {text[:160]}", flush=True); time.sleep(wait)
                if began or not first: first = False; prompt = "Continue where you stopped." if began else prompt
                else: session = str(uuid.uuid4())
                continue
            self.save(); return d

    def interrupted(self, rec):
        """The script itself was stopped during a turn: keep that turn on record, and its session to resume. Its cost was never reported."""
        o = rec.pop("open", None)
        if not o: return
        log = self.dir / "sessions" / o["log"]; began = log.exists() and '"type":"assistant"' in log.read_text(encoding="utf-8", errors="replace")
        rec["turns"].append({"prompt": o["prompt"], "seconds": max(0, round(log.stat().st_mtime - o["began"])) if log.exists() else 0, "usd": 0, "error": True, "limit": False, "tokens": 0, "outputTokens": 0, "agents": 0, "denied": 0,
            "session": o["session"] if began or rec["turns"] and rec["turns"][-1]["session"] == o["session"] else None, "exit": None, "log": o["log"], "said": "The script was stopped during this turn."})
        rec["interruptions"] = rec.get("interruptions", 0) + 1; self.save()

    def step(self, name, prompt, done, answers=()):
        """Run until done() finds the step's files. Each time the plugin stops first, answer from the choices file and count it."""
        rec = self.state["steps"].setdefault(name, {"started": now(), "turns": [], "stops": 0})
        if rec.get("finished"): return rec["ok"]
        self.interrupted(rec); answers = list(answers); session = rec["turns"][-1]["session"] if rec["turns"] else None
        d = self.claude(name, "Continue where you stopped." if session else prompt, session); tries = 0
        while not done() and tries < self.s["maxAnswersPerStep"]:
            tries += 1
            if d.get("is_error"): text = "The last turn failed. Continue where you stopped."
            else:
                rec["stops"] = rec.get("stops", 0) + 1
                text = self.choose(answers.pop(0) if answers else "other", name)
            d = self.claude(name, text if rec["turns"][-1]["session"] else prompt, rec["turns"][-1]["session"])
        rec.update(ok=bool(done()), finished=now()); self.save()
        print(f"{now()} {name}: {'done' if rec['ok'] else 'NOT DONE'}, {rec.get('stops', 0)} stops, ${sum(x['usd'] for x in report.added({name: rec})[name]['turns']):.2f}", flush=True)
        subprocess.run(["git", "-C", str(self.dir), "add", "-A"], capture_output=True); subprocess.run(["git", "-C", str(self.dir), "commit", "-qm", name], capture_output=True)
        return rec["ok"]

    # ---- the plugin's path ------------------------------------------------------------------------------------------
    def stage(self, st, until=None):
        sysname, a = st["system"], self.dir / "analysis" / st["system"]
        cmd = lambda c, extra="": f"/code-modernization:modernize{c} {sysname}{' ' + extra if extra else ''}"
        self.rules(st); key = st["key"]
        if not (a / "INTENT.md").exists():
            for k in (*ADVANCE, "workflows", "ruleReview"): self.choose(k, f"{key}/before the start")
        if not (self.dir / "legacy" / sysname).exists(): self.project.stage_source(self, st)
        have = lambda *f: lambda: all((a / x).exists() and (a / x).stat().st_size > 200 for x in f)
        path = [
            ("intent", cmd(""), have("INTENT.md"), ["intent"]),
            ("preflight", cmd("-preflight", f'"{st["target"]}"'), have("PREFLIGHT.md"), ["preflight"]),
            ("assess", cmd("-assess"), have("ASSESSMENT.md"), []),
            ("map", cmd("-map"), have("topology.json"), ["describeNodes"]),
            ("rules", cmd("-extract-rules"), lambda: have("BUSINESS_RULES.md")() and "RULE-" in (a / "BUSINESS_RULES.md").read_text(encoding="utf-8", errors="replace"), ["rulesDepth"]),
            ("review", cmd("-review"), lambda: True, []),
            ("brief", cmd("-brief", f'"{st["target"]}"'), lambda: bool(self.modules(a)), ["briefQuestions"]),
        ]
        for name, prompt, done, answers in path:
            if not self.step(f"{key}/{name}", prompt, done, answers): self.state.setdefault("incomplete", []).append(f"{key}/{name}"); self.save()
            if until == f"{key}/{name}": return False
        if not self.modules(a): return True  # no plan, so nothing can be built; the report says so
        self.approve(a / "MODERNIZATION_BRIEF.md", key)
        for m in self.modules(a):
            notes = self.dir / "modernized" / sysname / m / "TRANSFORMATION_NOTES.md"
            self.step(f"{key}/build/{m}", cmd("-transform", m), notes.exists, ["transformPlan", "transformTests"])
            if until == f"{key}/build/{m}": return False
        self.measure(st, "built")
        for i in range(1 + self.s["maxFixRounds"]):
            verdict = a / "VERIFICATION.json"; before = verdict.stat().st_mtime if verdict.exists() else 0
            self.step(f"{key}/verify{i + 1}", cmd("-verify"), lambda: verdict.exists() and verdict.stat().st_mtime > before, ["verifyEnvironment"])  # always a fresh session
            shutil.copy(verdict, a / f"VERIFICATION-round{i + 1}.json") if verdict.exists() and not (a / f"VERIFICATION-round{i + 1}.json").exists() else None
            if until == f"{key}/verify{i + 1}": return False
            if i == self.s["maxFixRounds"] or not verdict.exists() or '"NOT PROVEN"' not in verdict.read_text(encoding="utf-8") and '"PARTLY PROVEN"' not in verdict.read_text(encoding="utf-8"): break
            marker = a / f"FIXES-round{i + 1}.md"
            self.step(f"{key}/fix{i + 1}", f"Read analysis/{sysname}/VERIFICATION.md. Fix every reason in it that is a defect or a missing test in modernized/{sysname}, following the plugin's rules. "
                f"Do not change locked expectations, outputs or results, and do not accept differences. List what you fixed and what stays open in {marker.relative_to(self.dir).as_posix()}.", marker.exists)
        self.measure(st, "final")
        self.step(f"{key}/harden", cmd("-harden"), have("SECURITY_FINDINGS.md"), ["harden"])
        return True

    def modules(self, a):
        b = a / "MODERNIZATION_BRIEF.md"
        if not b.exists(): return []
        out = []
        for block in re.split(r"(?m)^#{2,5} Phase ", b.read_text(encoding="utf-8", errors="replace"))[1:]:
            m = re.search(r"(?m)^\W*Modules:\W*(.+)$", block)
            if "modernize-transform" in block and m: out += [x for x in (re.sub(r"\(.*?\)|[`*]", "", y).strip() for y in m[1].split(",")) if re.fullmatch(r"[\w.\-]+", x) and x not in out]
        return out

    def approve(self, brief, key):
        t = brief.read_text(encoding="utf-8")
        if "Approved by the settings file" in t: return
        self.choose("approveBrief", f"{key}/brief")
        brief.write_text(t.rstrip() + f"\n\nApproved by the settings file, on the owner's standing instruction, {now()}. **Not reviewed by a person.** Approval covers: Full plan\n", encoding="utf-8")

    def measure(self, st, label):
        """The independent checks: twice a stage, after the builds and after the last check. The run is never told the outcome."""
        file = self.results / "checks.json"; self.results.mkdir(parents=True, exist_ok=True); done = load(file) if file.exists() else {}
        if label in done.get(st["key"], {}): return
        db, source = self.project.measuring_database(self, st)
        name = f"{source}_{label}_{dt.datetime.now():%H%M%S}"
        r = checks.check(self.dir / "modernized" / st["system"], db, source, name, self.s["checkPort"], (self.file.parent / self.s["yardstick"]).resolve(), self.results / st["key"] / label, self.env())
        done.setdefault(st["key"], {})[label] = {"database": name, **r}; file.write_text(json.dumps(done, indent=1), encoding="utf-8")
        print(f"{now()} {st['key']} measured {label}", flush=True)

    def go(self, until=None, last=None):
        self.setup(); self.fence(); self.project.start(self)
        try:
            for st in self.s["stages"]:
                if not self.stage(st, until): return
                if st["key"] == last: break
            self.state["finished"] = now(); self.save()
        finally: self.project.stop(self)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["run", "status", "report"]); p.add_argument("settings"); p.add_argument("run_id"); p.add_argument("--until"); p.add_argument("--last-stage", help="stop after this stage, for example net"); o = p.parse_args()
    run = Run(o.settings, o.run_id)
    if o.last_stage and o.last_stage not in [s["key"] for s in run.s["stages"]]: p.error(f"no stage {o.last_stage} in the settings")
    if o.what == "run":
        try: run.go(o.until, o.last_stage)
        finally: report.write(run)
    if o.what == "report": report.write(run)
    for k, v in report.added(run.state["steps"]).items(): print(f"{k:34} {'ok' if v.get('ok') else 'NOT DONE' if v.get('finished') else 'running':9} stops {v.get('stops', 0)}  {sum(x['seconds'] for x in v['turns']) / 60:6.1f} min  ${sum(x['usd'] for x in v['turns']):.2f}")
