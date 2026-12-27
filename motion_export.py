"""Render only the bundled title template. Never interpolate HTML from external skills."""
from pathlib import Path
import html
import os
import shutil
import subprocess
import tempfile

BASE = Path(__file__).resolve().parent / "motion"
CLI = BASE / "node_modules/.bin/hyperframes"
GSAP = BASE / "node_modules/gsap/dist/gsap.min.js"


def ready():
    return CLI.is_file() and GSAP.is_file() and all(shutil.which(x) for x in ("chromium","node","ffmpeg","ffprobe"))


def render(title, destination, probe):
    if not ready():
        raise ValueError("Install the motion dependencies and Chromium first.")
    if not isinstance(title,str) or not 1 <= len(title.strip()) <= 72:
        raise ValueError("Enter a title of 1 to 72 characters.")
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        work=Path(folder).resolve()
        (work/"index.html").write_text((BASE/"title.html").read_text().replace("__TITLE__",html.escape(title)))
        shutil.copyfile(GSAP,work/"gsap.min.js")
        out=work/"output.mp4"
        env=dict(PATH=os.environ["PATH"],HOME=str(work),DO_NOT_TRACK="1",HYPERFRAMES_TELEMETRY_DISABLED="1",
                 HYPERFRAMES_BROWSER_PATH=shutil.which("chromium"))
        result=subprocess.run([str(CLI),"render",".","--output",str(out),"--workers","1","--fps","24",
                               "--no-browser-gpu","--quiet"],cwd=work,env=env,timeout=240,capture_output=True)
        if result.returncode:
            raise ValueError("HyperFrames failed: "+(result.stderr or result.stdout).decode(errors="replace")[-350:])
        info=probe(out)
        if (info["width"],info["height"],info["video_codec"])!=(1080,1920,"h264") or abs(info["duration_seconds"]-3)>.1:
            raise ValueError("Title video failed validation.")
        out.replace(destination)
        return {"duration_seconds":info["duration_seconds"],"engine":"HyperFrames"}
