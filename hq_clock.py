"""Nanobot supplies timing only. No model, plugins, agent tools or external messaging."""
import asyncio
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
DEPS = ROOT / ".runtime/nanobot"
STATUS = {"engine":"Waiting for first check"}


async def ticker(directory, interval=60000, once=False):
    parent=os.getppid()
    sys.path.insert(0, str(DEPS))
    from nanobot.cron.service import CronService
    from nanobot.cron.types import CronJob, CronSchedule, CronPayload
    done = asyncio.Event()

    async def tick(job):
        if job.id == "hq-scout" and job.payload.kind == "system_event":
            print("scan",flush=True)
            if once:
                done.set()
        return "tick"

    directory.mkdir(parents=True,exist_ok=True)
    clock = CronService(directory / "jobs.json", on_job=tick)
    await clock.start()
    try:
        clock.register_system_job(CronJob(id="hq-scout", name="HQ source checks",
            payload=CronPayload(kind="system_event"),schedule=CronSchedule(kind="every",every_ms=interval)))
        if not once:
            print("scan",flush=True)
            while os.getppid()==parent:
                await asyncio.sleep(5)
        else:
            await done.wait()
    finally:
        clock.stop()


def worker(connect, directory):
    import opportunities
    # Only fixed events cross the boundary, never payloads or instructions.
    if (DEPS / "nanobot/cron/service.py").exists():
        try:
            with subprocess.Popen([sys.executable,"-I",__file__,str(directory / "nanobot-clock")],
                    env={"PATH":os.environ["PATH"],"HOME":str(directory)},stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL) as child:
                try:
                    with selectors.DefaultSelector() as selector:
                        selector.register(child.stdout,selectors.EVENT_READ)
                        while selector.select(timeout=100):
                            if child.stdout.readline()!=b"scan\n":
                                break
                            STATUS.update(engine="Nanobot 0.5.1",tick=int(time.time()))
                            opportunities.scan(connect)
                finally:
                    if child.poll() is None:
                        child.kill()
        except OSError:
            pass
    STATUS.update(engine="Built-in scheduler")
    opportunities.worker(connect)


if __name__=="__main__":
    asyncio.run(ticker(Path(sys.argv[1])))
