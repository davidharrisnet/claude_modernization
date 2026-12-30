"""master-antique-repair: seeded by its own console program."""
import subprocess, sys

from webforms import *


def seed(run, db, folder):
    folder.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([str(path(run.s["seedTool"])), "--database", db, "--appDataPath", str(folder)], capture_output=True, text=True)
    (folder / "seed.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    if r.returncode: sys.exit("seeding failed:\n" + r.stdout[-1500:] + r.stderr[-1500:])


def app_facts(run, tool):
    return ["Seeded: 77 audit rows, 26 comments, 8/8/8 tickets by state. The accounts are in the source README under \"Regression test accounts\".",
            f"Its login limit (20 attempts in 15 minutes per address) is in memory. To reset it: `py -3 {tool.as_posix()} restart .run/legacy.json`."]
