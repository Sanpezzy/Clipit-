import json
import os
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DurableWorkspaceTests(unittest.TestCase):
    def test_restart_recovers_render_and_retains_upload_and_rights(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg or not shutil.which("ffprobe"):
            self.skipTest("FFmpeg and FFprobe are required")
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "clipit-data"
            source = data / "uploads" / "original.mp4"
            source.parent.mkdir(parents=True)
            subprocess.run(
                [ffmpeg, "-v", "error", "-f", "lavfi", "-i",
                 "testsrc2=size=160x90:rate=15", "-t", "2", "-c:v", "libx264", str(source)],
                capture_output=True, check=True, timeout=20,
            )
            original = source.read_bytes()
            token = secrets.token_urlsafe(32)
            with socket.socket() as socket_for_port:
                socket_for_port.bind(("127.0.0.1", 0))
                port = socket_for_port.getsockname()[1]
            env = {**os.environ, "CLIPIT_DATA_DIR": str(data), "CLIPIT_PORT": str(port),
                   "CLIPIT_HOST": "127.0.0.1", "CLIPIT_AUTH_TOKEN": token, "CLIPIT_TEST_PREVIEW": "0"}
            seed = """
import os
import app

app.init_db()
source = app.UPLOAD_DIR / "original.mp4"
app.add_record("permissions", {
    "asset_id": source.name, "rights_basis": "original_work", "scope": "Test fixture",
    "evidence_url": "https://example.com/fixture", "status": "approved", "decided_at": app.now(),
})
clip = app.add_record("clips", {
    "title": "Restart fixture", "source_name": source.name, "source_path": str(source),
    "start_seconds": 0, "end_seconds": 2, "moment_seconds": 1, "status": "queued",
})
app.enqueue_task("render_clip", {"clip_id": clip["id"]})
assert app.claim_next_video_task()["kind"] == "render_clip"
os._exit(23)
"""
            interrupted = subprocess.run(
                [sys.executable, "-c", seed], cwd=ROOT, env=env, capture_output=True, timeout=10,
            )
            self.assertEqual(interrupted.returncode, 23, interrupted.stderr.decode())

            def uploads(authenticated):
                conn = HTTPConnection("127.0.0.1", port, timeout=2)
                try:
                    headers = {"Authorization": f"Bearer {token}"} if authenticated else {}
                    conn.request("GET", "/api/uploads", headers=headers)
                    response = conn.getresponse()
                    return response.status, json.loads(response.read())
                finally:
                    conn.close()

            with (Path(tmp) / "server.log").open("w+") as logs:
                process = subprocess.Popen([sys.executable, "app.py"], cwd=ROOT, env=env, stdout=logs,
                                           stderr=subprocess.STDOUT)
                try:
                    deadline = time.monotonic() + 20
                    state, error = "running", ""
                    while time.monotonic() < deadline and process.poll() is None:
                        with sqlite3.connect(data / "clipit.sqlite3") as db:
                            state, error = db.execute("SELECT status,error FROM tasks").fetchone()
                        if state in {"completed", "failed", "blocked"}:
                            break
                        time.sleep(0.05)
                    logs.seek(0)
                    self.assertEqual(state, "completed", error or logs.read())
                    self.assertEqual(uploads(False)[0], 401)
                    status, records = uploads(True)
                    self.assertEqual(status, 200)
                    self.assertEqual([(row["id"], row["rights_status"]) for row in records],
                                     [(source.name, "approved")])
                    self.assertEqual(source.read_bytes(), original)
                    self.assertEqual(len(list(source.parent.glob("*-vertical.mp4"))), 1)
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.wait(timeout=5)
