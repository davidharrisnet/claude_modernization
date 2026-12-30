"""Independent checks of what a stage built. They use only the handover file the build must leave (modernized/<system>/run.json), start the
app on a new database and compare it with the original from outside. The sessions that build and verify never see this or its results.

run.json: {"build": "...", "prepare": "...", "start": "...", "stop": "(optional)"}; commands run in modernized/<system> and may use {source_db}, {db}
and {port}. DB_SERVER, DB_USER and DB_PASSWORD are in the environment (no user means Windows sign-in).
"""
import json, os, shutil, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

SHAPE = """select t.name+'.'+c.name+' '+y.name+'('+cast(c.max_length as varchar)+','+cast(c.precision as varchar)+','+cast(c.scale as varchar)+')'+iif(c.is_nullable=1,' null','')+iif(c.is_identity=1,' identity','')
 from sys.tables t join sys.columns c on c.object_id=t.object_id join sys.types y on y.user_type_id=c.user_type_id where t.is_ms_shipped=0 and t.name not like '%Migration%' and t.name<>'flyway_schema_history';
select 'KEY '+t.name+' ('+string_agg(c.name,',') within group (order by k.key_ordinal)+')'+iif(max(cast(i.is_primary_key as int))=1,' primary',iif(max(cast(i.is_unique as int))=1,' unique',''))+isnull(' where '+max(i.filter_definition),'')
 from sys.tables t join sys.indexes i on i.object_id=t.object_id and i.type>0 join sys.index_columns k on k.object_id=i.object_id and k.index_id=i.index_id join sys.columns c on c.object_id=k.object_id and c.column_id=k.column_id
 where t.is_ms_shipped=0 and t.name not like '%Migration%' and t.name<>'flyway_schema_history' group by t.name,i.index_id;
select 'REF '+t.name+'.'+c.name+' -> '+r.name+'.'+rc.name+' on delete '+f.delete_referential_action_desc collate database_default from sys.foreign_keys f join sys.foreign_key_columns k on k.constraint_object_id=f.object_id
 join sys.tables t on t.object_id=f.parent_object_id join sys.columns c on c.object_id=t.object_id and c.column_id=k.parent_column_id join sys.tables r on r.object_id=f.referenced_object_id join sys.columns rc on rc.object_id=r.object_id and rc.column_id=k.referenced_column_id"""


def bash():
    """Git's bash. On Windows a plain "bash" can be the Linux subsystem's, which cannot run these commands."""
    git = shutil.which("git"); found = [d / "bin/bash.exe" for d in Path(git).resolve().parents if (d / "bin/bash.exe").exists() and (d / "usr/bin").exists()] if git else []
    return str(found[0]) if found else "bash"


class Db:
    def __init__(self, server, user="", password=""): self.server, self.user, self.password = server, user, password
    def env(self): return {"DB_SERVER": self.server, "DB_USER": self.user, "DB_PASSWORD": self.password}
    def sql(self, db, text):
        auth = ["-U", self.user, "-C"] if self.user else ["-E"]
        r = subprocess.run(["sqlcmd", "-S", self.server, "-d", db, *auth, "-b", "-I", "-x", "-y", "0", "-f", "65001"], input=("set nocount on;\n" + text + "\nGO\n").encode(),
                           capture_output=True, env={**os.environ, **({"SQLCMDPASSWORD": self.password} if self.user else {})})
        if r.returncode: raise RuntimeError((r.stdout + r.stderr).decode("utf-8", "replace")[-800:])
        return [x for x in r.stdout.decode("utf-8", "replace").splitlines() if x.strip()]
    def shape(self, db): return set(self.sql(db, SHAPE))
    def tables(self, db): return self.sql(db, "select name from sys.tables where is_ms_shipped=0 and name not like '%Migration%' and name<>'flyway_schema_history' order by name")
    def rows(self, db, table):
        cols = self.sql(db, f"select name from sys.columns where object_id=object_id('[{table}]') order by name")
        body = ",".join(f"convert(nvarchar(max),[{c}],121) as [{c}]" for c in cols)
        return {json.dumps({k: v for k, v in json.loads(x).items()}, sort_keys=True) for x in self.sql(db, f"select (select {body} for json path, without_array_wrapper) from [{table}]")}


def data(db, old, new):
    """Share of the original's structure and rows found again in the new database."""
    a, b = db.shape(old), db.shape(new); low = {x.lower() for x in b}; missing = sorted(x for x in a if x.lower() not in low)
    total = same = 0; lost = {}
    have = {t.lower(): t for t in db.tables(new)}
    for t in db.tables(old):
        x = db.rows(old, t); total += len(x)
        y = {frozenset(json.loads(r).items()) for r in db.rows(new, have[t.lower()])} if t.lower() in have else set()
        cols = {k for r in y for k, _ in r}
        hit = sum(1 for r in x if frozenset(json.loads(r).items()) in y or any(frozenset(json.loads(r).items()) <= r2 for r2 in y)); same += hit
        if hit < len(x): lost[t] = f"{len(x) - hit} of {len(x)}"
    extra = sorted(x for x in b if x.lower() not in {y.lower() for y in a})
    return {"structure": {"same": len(a) - len(missing), "all": len(a), "missing": missing, "added": extra}, "rows": {"same": same, "all": total, "different": lost}}


def stop_tree(p):
    if p and p.poll() is None: subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True) if os.name == "nt" else p.terminate()


def probe(node, script, base, db, name, out, env):
    e = {**env, **({"SQLCMDUSER": db.user, "SQLCMDPASSWORD": db.password} if db.user else {})}
    r = subprocess.run([node, str(script), "--base", base, "--db", name, "--server", db.server, "--out", str(out)], capture_output=True, text=True, encoding="utf-8", env=e, timeout=600)
    if not out.exists(): raise RuntimeError("the checker did not run: " + (r.stdout + r.stderr)[-600:])
    return json.loads(out.read_text(encoding="utf-8"))


def check(folder, db, source, name, port, script, out, env, attempt="1"):
    """Everything for one built stage. Returns what was measured and why anything was not."""
    out.mkdir(parents=True, exist_ok=True); env = {**env, **db.env()}; result = {}; p = None
    try: how = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e: return {"handover": {"ok": False, "why": f"run.json: {e}"}}
    fill = lambda c: c.replace("{source_db}", source).replace("{db}", name).replace("{port}", str(port))
    def cmd(what, minutes):
        r = subprocess.run([bash(), "-c", fill(how[what])], cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=minutes * 60)
        (out / f"{what}.log").write_text(r.stdout + r.stderr, encoding="utf-8"); return r.returncode, (r.stdout + r.stderr)[-500:]
    for what in ("build", "prepare"):
        if not how.get(what): continue
        code, tail = cmd(what, 15); result[what] = {"ok": code == 0, "why": "" if code == 0 else tail}
        if code: return result
    try: result["data"] = data(db, source, name)
    except (RuntimeError, ValueError) as e: result["data"] = {"error": str(e)}
    log = (out / "app.log").open("w", encoding="utf-8")
    try:
        p = subprocess.Popen([bash(), "-c", fill(how["start"])], cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log); end = time.time() + 180
        while True:
            try: urllib.request.urlopen(f"http://localhost:{port}/", timeout=10).read(); break
            except urllib.error.HTTPError: break
            except OSError:
                if time.time() > end or p.poll() is not None: result["start"] = {"ok": False, "why": (out / "app.log").read_text(encoding="utf-8", errors="replace")[-500:]}; return result
                time.sleep(1)
        result["start"] = {"ok": True}
        result["probe"] = probe(shutil.which("node", path=env["PATH"]), script, f"http://localhost:{port}", db, name, out / "probe.json", env)
    finally: stop_tree(p); log.close()
    return result


def summary(r):
    s = {}
    for k in ("handover", "build", "prepare", "start"):
        if k in r and not r[k]["ok"]: s[k] = {"summary": "FAILED: " + " ".join(r[k]["why"].split())[-200:]}
    d = r.get("data", {})
    if "structure" in d: s["database structure"] = {"summary": f"{d['structure']['same']} of {d['structure']['all']} parts found again"}; s["database rows"] = {"summary": f"{d['rows']['same']} of {d['rows']['all']} rows identical"}
    for k, v in r.get("probe", {}).get("parts", {}).items(): s[f"yardstick, {k}"] = {"summary": f"{v['passed']} of {v['all']} passed"}
    return s
