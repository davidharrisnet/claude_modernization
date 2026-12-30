"""How master-antique-repair is exported, run and described. Another application needs its own copy of these six functions."""
import io, json, os, re, secrets, shutil, subprocess, sys, tarfile, time
from pathlib import Path

import checks

TOOL = Path(__file__).resolve().parents[1] / "bin/legacy_site.py"
SQL = r"(localdb)\MSSQLLocalDB"


def path(s): return Path(os.path.expandvars(s))
def database(run, kind="legacy"): return "aqr_" + run.id.replace("-", "_") + "_" + kind


def seed(run, db, folder):
    folder.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([str(path(run.s["seedTool"])), "--database", db, "--appDataPath", str(folder)], capture_output=True, text=True)
    (folder / "seed.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    if r.returncode: sys.exit("seeding failed:\n" + r.stdout[-1500:] + r.stderr[-1500:])


def container(run):
    """One SQL Server in Docker for the Java stage (its driver cannot reach LocalDB), holding copies of both databases."""
    home, name, port = run.dir / ".run", f"aqr-{run.id}-sql", run.s["sqlPort"]; env = home / "sql.env"
    docker = lambda *a, **k: subprocess.run(["docker", *a], capture_output=True, text=True, **k)
    if not env.exists():
        password = "Aa1-" + secrets.token_urlsafe(18)
        r = docker("run", "-d", "--name", name, "-p", f"127.0.0.1:{port}:1433", "-m", "2500m", "-e", "ACCEPT_EULA=Y", "-e", "MSSQL_PID=Developer", "-e", "MSSQL_SA_PASSWORD", "mcr.microsoft.com/mssql/server:2025-latest", env={**os.environ, "MSSQL_SA_PASSWORD": password})
        if r.returncode: sys.exit("SQL Server container: " + r.stderr[-500:])
        env.write_text(f"DB_SERVER=tcp:127.0.0.1,{port}\nDB_USER=sa\nDB_PASSWORD={password}\n", encoding="ascii")
    elif docker("inspect", "-f", "{{.State.Running}}", name).stdout.strip() != "true": docker("start", name)
    v = dict(x.split("=", 1) for x in env.read_text(encoding="ascii").split()); db = checks.Db(v["DB_SERVER"], v["DB_USER"], v["DB_PASSWORD"]); end = time.time() + 240
    while True:
        try: have = db.sql("master", "select name from sys.databases where state=0"); break
        except RuntimeError:
            if time.time() > end: raise
            time.sleep(2)
    local = checks.Db(SQL)
    for kind in ("legacy", "pristine"):
        d = database(run, kind)
        if d in have: continue
        bak = home / f"{d}.bak"; local.sql("master", f"backup database [{d}] to disk='{bak}' with copy_only, init")
        docker("cp", str(bak), f"{name}:/var/opt/mssql/data/{d}.bak", check=True); docker("exec", "-u", "0", name, "chmod", "644", f"/var/opt/mssql/data/{d}.bak", check=True)
        files = [json.loads(x) for x in local.sql(d, "select (select name,type_desc t for json path, without_array_wrapper) from sys.database_files")]
        db.sql("master", f"restore database [{d}] from disk='/var/opt/mssql/data/{d}.bak' with " + ",".join(f"move '{f['name']}' to '/var/opt/mssql/data/{d}{'.mdf' if f['t'] == 'ROWS' else '.ldf'}'" for f in files))
    return db


def measuring_database(run, stage):
    """The server a stage is measured on, and the untouched seeded copy its sessions are not told about."""
    return (checks.Db(SQL) if stage["key"] == "net" else container(run)), database(run, "pristine")


def export_source(s, folder):
    """The committed source at a fixed commit, never the working copy."""
    git = lambda *a: subprocess.run(["git", "-C", str(path(s["sourceRepo"])), *a], capture_output=True, check=True).stdout
    target = folder / s["stages"][0]["system"]; target.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(git("archive", s["sourceCommit"]))) as t: t.extractall(target, filter="data")
    files, expected = sum(f.is_file() for f in target.rglob("*")), len(git("ls-tree", "-r", "--name-only", s["sourceCommit"]).splitlines())
    if files != expected: sys.exit(f"exported {files} files, expected {expected}")
    return {"commit": s["sourceCommit"], "files": files}


def stage_source(run, stage):
    """A later stage converts what the stage before it built."""
    built = run.dir / "modernized" / stage["from"]
    shutil.copytree(built, run.dir / "legacy" / stage["system"], ignore=shutil.ignore_patterns("bin", "obj", "node_modules", "target"))


def start(run):
    """A private copy of the built site with its own freshly seeded database, so every run starts from the same rows."""
    s, home, db = run.s, run.dir / ".run", database(run); site, config = home / "legacy-site", home / "legacy.json"
    if not config.exists():
        (home / "data").mkdir(parents=True, exist_ok=True)
        shutil.copytree(path(s["builtSite"]), site, ignore=shutil.ignore_patterns("*.mdf", "*.ldf"), dirs_exist_ok=True)
        web = site / "Web.config"; text, n = re.subn(r'connectionString="[^"]*"', f'connectionString="Data Source={SQL};Initial Catalog={db};Integrated Security=SSPI"'.replace("\\", r"\\"), web.read_text(encoding="utf-8-sig"))
        if n != 1: sys.exit(f"expected one connection string, found {n}")
        web.write_text(text, encoding="utf-8")
        seed(run, db, home / "data")
        config.write_text(json.dumps({"folder": str(site), "port": s["legacyPort"], "url": f"http://localhost:{s['legacyPort']}/Default"}))
    if not (home / "pristine").exists(): seed(run, database(run, "pristine"), home / "pristine")
    subprocess.run([sys.executable, str(TOOL), "start", str(config)], check=True)


def stop(run): subprocess.run([sys.executable, str(TOOL), "stop", str(run.dir / ".run/legacy.json")])


def facts(run, stage):
    port, db = run.s["legacyPort"], database(run)
    out = [f"The original app runs at http://localhost:{port}/Default (IIS Express, Release build of this source). It is a private copy for this run: tests may write to it.",
           f"Its database is `{db}` on `{SQL}` (Windows sign-in, `sqlcmd` works). It was freshly seeded: 77 audit rows, 26 comments, 8/8/8 tickets by state. Seeded accounts are in the source README under \"Regression test accounts\".",
           "Its login limit (20 attempts in 15 minutes per address) is in memory. To reset it: `py -3 " + TOOL.as_posix() + " restart .run/legacy.json`.",
           "Make database copies with BACKUP ... WITH COPY_ONLY and RESTORE under a new name that starts with `aqr_" + run.id.replace("-", "_") + "_`.",
           "Tools: .NET 10 SDK (`dotnet`), Node 24, JDK 21, Maven, Python (`py -3`), SQL Server LocalDB, Microsoft Edge and Chrome are installed. Bash is Git Bash on Windows.",
           "Use local ports 5301 to 5389 for anything you start."]
    if stage["key"] != "net":
        container(run)
        out.append(f"SQL Server 2025 for this stage runs in Docker on 127.0.0.1,{run.s['sqlPort']}; the sign-in is in `.run/sql.env` (never print or copy the password). `{db}` was copied there. Put the new databases there too: Java's driver cannot reach LocalDB.")
        out.append(f"`legacy/{stage['system']}` is the .NET 10 app the first stage produced. The original app stays the reference for behavior: check against it, not only against the .NET 10 app. Its rules and evidence are in `analysis/{run.s['stages'][0]['system']}/`.")
    return out
