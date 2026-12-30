"""Start, stop or restart one private copy of a Web Forms site under IIS Express: py -3 legacy_site.py start|stop|restart <config.json>
The config holds folder, port and url. Only the process this script started is ever stopped."""
import json, os, subprocess, sys, time, urllib.request
from pathlib import Path

EXE = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "IIS Express/iisexpress.exe"


def answers(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as r: return r.status == 200
    except OSError: return False


def main(what, config):
    c = json.loads(Path(config).read_text()); pidfile = Path(config).with_suffix(".pid")
    if what in ("stop", "restart") and pidfile.exists():
        pid = pidfile.read_text().strip()
        if "iisexpress" in subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True).stdout.lower(): subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
        pidfile.unlink()
    if what in ("start", "restart"):
        if pidfile.exists() and answers(c["url"]): return print("already running")
        log = open(Path(config).with_suffix(".log"), "w")
        p = subprocess.Popen([str(EXE), f"/path:{Path(c['folder'])}", f"/port:{c['port']}", "/clr:v4.0", "/systray:false"], stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)
        pidfile.write_text(str(p.pid)); end = time.time() + 90
        while not answers(c["url"]):
            if time.time() > end or p.poll() is not None: sys.exit("the site did not start; see " + log.name)
            time.sleep(1)
        print("running at", c["url"])


if __name__ == "__main__": main(*sys.argv[1:3])
