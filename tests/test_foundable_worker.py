import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import foundable_worker as w


def response(status, content=b""):
    r = Mock(status_code=status)
    r.__enter__ = lambda self: self
    r.__exit__ = lambda *args: False
    r.iter_content.return_value = [content]
    return r


class Worker(unittest.TestCase):
    def test_storage(self):
        for bad in ("http://" + w.HOST, "https://127.0.0.1", "https://user@" + w.HOST):
            with self.assertRaises(w.Failure):
                w.storage(bad)

    def test_lost(self):
        with patch.object(w, "request", return_value=response(409)), patch.dict(os.environ, OPS_WORKER_TOKEN="test"):
            with self.assertRaises(w.Lost):
                w.api("jobs/test/heartbeat", {})

    def test_refresh(self):
        job = dict(payload=dict(source_input_id="s"), inputs=[dict(input_id="s", size_bytes=3, download_url=w.BASE)])
        with tempfile.TemporaryDirectory() as tmp, patch.object(w, "api", return_value=job) as api, \
                patch.object(w, "request", side_effect=[response(403), response(200, b"abc")]):
            w.download(job, "jobs/test", Path(tmp)/"file")
            api.assert_called_once_with("jobs/test")

    @unittest.skipUnless(w.app.speech_model_ready(), "Whisper weights required")
    def test_media(self):
        speech = Path(__file__).parent.resolve() / "fixtures/jfk.flac"
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "sample.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=30",
                            "-i", str(speech), "-t", "5", "-c:a", "aac", str(source)], check=True)
            content = source.read_bytes()
            item = dict(input_id="s", size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(), download_url=w.BASE)
            clips = [dict(start_seconds=0, end_seconds=2.5), dict(start_seconds=2.5, end_seconds=5)]
            payload = dict(source_input_id="s", language="en", clip=clips[0], clips=clips)
            for kind in w.KINDS:
                with self.subTest(kind=kind):
                    work = folder/kind
                    work.mkdir()
                    uploads = []
                    def post(action, **body):
                        if action == "outputs":
                            return dict(method="PUT", headers={}, upload_url=w.BASE, output_id=str(len(uploads)))
                        if action == "complete":
                            self.assertEqual(len(body["outputs"]), 2 if kind == "render_batch" else 1)
                            for meta, raw in zip(body["outputs"], uploads, strict=True):
                                self.assertEqual(meta["sha256"], hashlib.sha256(raw).hexdigest())
                                if kind == "transcribe":
                                    self.assertTrue(json.loads(raw)["segments"])
                    def transfer(method, url, **kwargs):
                        self.assertNotIn("Authorization", kwargs.get("headers", {}))
                        if method == "GET":
                            return response(200, content)
                        uploads.append(kwargs["data"].read())
                        return response(204)
                    with patch.object(w, "request", transfer):
                        previous = Path.cwd()
                        try:
                            os.chdir(work)
                            w.execute(dict(kind=kind, payload=payload, inputs=[item]), work, "jobs/test", post)
                        finally:
                            os.chdir(previous)

    def test_cancel_during_job(self):
        import time
        job = dict(job_id="cancel-test", lease_token="dummy", timeout_seconds=10)
        with patch.object(w, "HEARTBEAT", .1), patch.object(w, "execute", lambda *args: time.sleep(5)), \
                patch.object(w, "api", side_effect=w.Lost) as api:
            with self.assertRaises(w.Lost):
                w.supervise(job)
            api.assert_called_once_with("jobs/cancel-test/heartbeat", dict(lease_token="dummy", extend_seconds=120))

    def test_skip_incomplete_opening(self):
        import sourcing
        words = [{"text": "in", "start": 1}, {"text": "case.", "start": 2},
                 {"text": "Last", "start": 3}, {"text": "night.", "start": 8, "end": 9}]
        self.assertEqual(sourcing.dialogue_bounds(words, 1, 25, 6)[0], 3)
