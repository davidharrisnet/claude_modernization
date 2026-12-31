"""Builds the folder to share: py -3 convert/package.py [output.zip]
Only committed files on the list below go in, as they are in the last commit. It refuses to build when a file looks private."""
import getpass, re, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAKE = ["LICENSE", "convert", "evaluation/probe", "evaluation/PROTOCOL.md", "evaluation/TRIAL_LOG.md", "docs/paper", ".claude/skills/run-conversion"]
git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, check=True).stdout
NEVER = re.compile(r"\.(pem|p12|pfx|key|bak|mdf|ldf|env)$|(^|/)\.env|CLAUDE\.md$", re.I)
PRIVATE = [re.compile(p, re.I) for p in (r"[A-Z]:[\\/]+Users[\\/]+(?!%)\w+", r"[\w.+-]+@(?!example\.)[\w-]+\.(com|net|org)\b", r"-----BEGIN [A-Z ]*PRIVATE KEY", rf"\b{re.escape(getpass.getuser())}\b")]
ALLOWED = {"noreply@anthropic.com"}


def main(out):
    files = [f for f in git("ls-tree", "-r", "--name-only", "HEAD", "--", *TAKE).decode().splitlines()]; bad = [f"{f}: must never be shared" for f in files if NEVER.search(f)]; data = {}
    for f in files:
        data[f] = git("show", f"HEAD:{f}")
        blobs = [data[f]]
        if f.endswith((".odt", ".zip")):
            import io
            with zipfile.ZipFile(io.BytesIO(data[f])) as z: blobs = [z.read(n) for n in z.namelist()]
        for b in blobs:
            for p in PRIVATE: bad += [f"{f}: {m[0]}" for m in p.finditer(b.decode("utf-8", "ignore")) if m[0] not in ALLOWED]
    if bad: sys.exit("Not built. Private content:\n  " + "\n  ".join(sorted(set(bad))))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f, b in data.items(): z.writestr(f"dotnet-conversion/{f}", b)
        z.writestr("dotnet-conversion/README.md", data["convert/README.md"])
    print(f"{out}: {len(files)} files, from commit {git('rev-parse', '--short', 'HEAD').decode().strip()}")


if __name__ == "__main__": main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "dotnet-conversion.zip")
