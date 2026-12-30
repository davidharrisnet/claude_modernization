"""Create a clean folder for one step 1 conversion run (runbook section 11).

  py -3 evaluation/setup_run.py <run-id> <plugin|prompts|hybrid>

Never overwrites a run. The folder gets the legacy source at the fixed commit and only the runbook sections a
run may see: not the first run's decisions, results or scores.
"""
import datetime, io, json, re, shutil, subprocess, sys, tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEV = REPO.parent
COMMIT = "db40440"
SECTIONS = {"1", "2", "3", "4", "7", "8", "11"}  # 5, 6, 9, 10 and 12 describe the first run's answers
HIDDEN = ["master-antique-repair", "master-antique-repair-upgrade", "master-antique-repair-spring", "master-antique-repair-angular",
          "claude_modernization", "aspnet"]
PLUGIN = "code-modernization@claude-plugins-official"


def git(*a): return subprocess.run(["git", "-C", str(DEV / "master-antique-repair"), *a], capture_output=True, check=True).stdout


def main(run_id, variant):
    if not re.fullmatch(r"[a-z0-9-]+", run_id) or variant not in ("plugin", "prompts", "hybrid"): sys.exit(__doc__)
    run = DEV / "conversion-runs" / run_id
    if run.exists(): sys.exit(f"{run} exists; a run is never overwritten")
    book = (REPO / "docs/RUNBOOK.md").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^(?=## \d+\. )", book)
    kept = [p for p in parts[1:] if p.split(".")[0][3:] in SECTIONS]
    if len(kept) != len(SECTIONS): sys.exit("runbook sections changed; update SECTIONS")
    rules = re.search(r"```text\n(.*?)```", parts[1], re.S).group(1)

    legacy = run / "legacy/antique-repair"
    legacy.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(git("archive", COMMIT))) as t: t.extractall(legacy, filter="data")
    files, expected = sum(f.is_file() for f in legacy.rglob("*")), len(git("ls-tree", "-r", "--name-only", COMMIT).splitlines())
    if files != expected: sys.exit(f"exported {files} files, expected {expected}")

    (run / "RUNBOOK.md").write_text(parts[0] + "".join(kept), encoding="utf-8")
    (run / "CLAUDE.md").write_text(f"# Conversion run {run_id} ({variant})\n\nFollow RUNBOOK.md with `/run-conversion next`. Step 1 only.\n\n"
        "- Do not read sibling folders or project memory. Log any exposure to an earlier conversion in LOG.md.\n"
        + ("- Do not use the code-modernization plugin, its commands, agents or scripts.\n" if variant == "prompts" else "") + rules, encoding="utf-8")
    skill = run / ".claude/skills/run-conversion"; skill.mkdir(parents=True)
    shutil.copy(REPO / ".claude/skills/run-conversion/SKILL.md", skill)
    base = "//" + DEV.as_posix().replace(":", "", 1).replace("C/", "c/", 1)
    deny = ["Edit(/legacy/**)"] + [f"{tool}({base}/{h}/**)" for h in HIDDEN for tool in ("Read", "Edit")]
    (run / ".claude/settings.json").write_text(json.dumps(
        {"enabledPlugins": {PLUGIN: variant != "prompts"}, "autoMemoryEnabled": False, "permissions": {"deny": deny}}, indent=2), encoding="utf-8")
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    (run / "STATE.md").write_text(f"# State\n\n- Run: {run_id}\n- Variant: {variant}\n- Created: {datetime.datetime.now():%Y-%m-%d %H:%M}\n"
        f"- Legacy commit: {COMMIT} ({files} files)\n- Runbook: {book.split('Draft ')[1].split(',')[0]} (repo at {head})\n"
        "- Claude Code version, model, plugin version, SDK: [fill in at the first step]\n\n"
        "Next step: 4.2, opening prompt (4.1 is done by setup).\nOpen gate: none\n", encoding="utf-8")
    (run / "LOG.md").write_text("# Log\n\nOne entry per step: start, end, exact prompt, unplanned prompts, problems, evidence.\n", encoding="utf-8")
    print(f"{run} ready: {files} legacy files. Open a new Claude Code session there and type /run-conversion next")


if __name__ == "__main__":
    main(*sys.argv[1:]) if len(sys.argv) == 3 else sys.exit(__doc__)
