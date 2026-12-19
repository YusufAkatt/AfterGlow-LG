"""Launch the LG hub at user sign-in without a console or a second server."""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG = Path(tempfile.gettempdir()) / "afterglow-startup.log"

def launch():
    if LOG.exists() and LOG.stat().st_size > 2000000:
        LOG.replace(LOG.with_suffix(".old"))
    with LOG.open("a", encoding="utf-8") as output:
        def log(message):
            print(time.strftime("%Y-%m-%d %H:%M:%S"), message, file=output, flush=True)
        os.environ.update(PYTHONUTF8="1", AG_PORT="8787")
        packages = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WinGet/Packages"
        ffmpeg = shutil.which("ffmpeg") or next(packages.glob("Gyan.FFmpeg*/**/bin/ffmpeg.exe"), None)
        if ffmpeg:
            os.environ["AG_FFMPEG"] = str(ffmpeg)
        os.environ["PATH"] += os.pathsep + str(Path(os.environ["ProgramFiles"]) / "nodejs")
        for delay in (0, 5, 15, 30):
            time.sleep(delay)
            try:
                with socket.create_connection(("127.0.0.1",8787),timeout=1):
                    log("8787 already in use; skipping")
                    return
            except OSError:
                pass
            log("Starting AfterGlow LG")
            proc = subprocess.Popen([str(Path(sys.executable).with_name("python.exe")), "-u", "hub.py"],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                return
            log("Early exit %d" % proc.returncode)

if __name__ == "__main__":
    launch()
