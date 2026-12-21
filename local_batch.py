"""Process one approved source through a private, temporary worker v1 queue."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading

import creator_tools
import foundable_worker as worker
import sourcing


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never log signed paths.

    def reply(self, status, data=None):
        body = b"" if data is None else json.dumps({"ok": True, "data": data}).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        s = self.server
        if self.path != s.download or self.headers.get("Authorization"):
            return self.reply(403)
        self.send_response(200)
        self.send_header("Content-Length", str(s.source.stat().st_size))
        self.end_headers()
        with s.source.open("rb") as src:
            shutil.copyfileobj(src, self.wfile)

    def do_PUT(self):
        s = self.server
        slot = s.slots.pop(self.path, None)
        if not slot or self.headers.get("Authorization"):
            return self.reply(403)
        size = int(self.headers["Content-Length"])
        if size != slot["size_bytes"] or not 0 < size <= 500*1024**2:
            return self.reply(422)
        path = s.folder / slot["filename"]
        with path.open("xb") as out:
            while size:
                block = self.rfile.read(min(size, 1024**2))
                if not block:
                    return self.reply(422)
                out.write(block)
                size -= len(block)
        if worker.digest(path) != slot["sha256"]:
            return self.reply(422)
        s.uploads[slot["output_id"]] = slot
        self.reply(204)

    def do_POST(self):
        s = self.server
        if not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + s.token):
            return self.reply(401)
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/worker/v1/jobs/claim":
            if s.claimed or s.job["kind"] not in body["kinds"]:
                return self.reply(204)
            s.claimed = True
            return self.reply(200, s.job)
        prefix = "/api/worker/v1/jobs/" + s.job["job_id"] + "/"
        if not self.path.startswith(prefix) or body.pop("lease_token", None) != s.job["lease_token"] or s.result:
            return self.reply(409)
        action = self.path[len(prefix):]
        if action == "outputs":
            name = body["filename"]
            if Path(name).name != name or not name.endswith((".mp4", ".json")):
                return self.reply(422)
            key = "/" + secrets.token_hex(24)
            identifier = secrets.token_hex(12)
            s.slots[key] = dict(body, output_id=identifier)
            return self.reply(201, dict(output_id=identifier, method="PUT", upload_url=s.origin+key,
                                        headers={"Content-Type": body["content_type"]}))
        if action == "complete":
            if not body["outputs"] or any(s.uploads.get(row["output_id"]) != {
                    k: row[k] for k in ("output_id", "filename", "content_type", "size_bytes", "sha256")
                    } for row in body["outputs"]):
                return self.reply(422)
            s.result = body
        elif action == "fail":
            s.result = body
        elif action == "progress":
            print(s.job["kind"], body["stage"], flush=True)
        elif action != "heartbeat":
            return self.reply(404)
        self.reply(200, {})


def run(server, kind, **payload):
    server.result = None
    server.claimed = False
    server.uploads = {}
    server.slots = {}
    server.download = "/" + secrets.token_hex(24)
    server.job = dict(kind=kind, job_id=secrets.token_hex(12), lease_token=secrets.token_hex(32),
                      timeout_seconds=1800, payload=dict(source_input_id="source", **payload),
                      inputs=[dict(input_id="source", size_bytes=server.source.stat().st_size,
                                   sha256=server.sha, download_url=server.origin+server.download)])
    env = dict(os.environ, OPS_WORKER_TOKEN="", CLIPIT_LOCAL_KEY=server.token, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    subprocess.run([sys.executable, __file__, "--local-port", str(server.server_port)], env=env, check=True)
    if not server.result or "error" in server.result:
        raise RuntimeError((server.result or {}).get("error", {}).get("code", "Worker did not complete"))
    return server.result["outputs"]


def batch(source, destination, already_captioned=False):
    if destination.exists():
        raise FileExistsError("Choose a new output directory to protect previous drafts.")
    if not 0 < source.stat().st_size <= worker.LIMIT:
        raise ValueError("Provide a nonempty video up to 2 GiB.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    sha = worker.digest(source)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp, HTTPServer(("127.0.0.1", 0), Handler) as s:
        s.origin = f"http://127.0.0.1:{s.server_port}"
        s.token = secrets.token_hex(32)
        s.source, s.sha, s.folder = source, sha, Path(tmp)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            def read(kind):
                file = run(s, kind)[0]["filename"]
                return json.loads((s.folder / file).read_text())
            probe = read("probe_source")
            transcript = read("transcribe")
            moments = read("detect_moments")
            ranked = sourcing.rank(moments, transcript["segments"], probe["duration_seconds"])
            clips = [dict(title=creator_tools.title(text), start_seconds=start, end_seconds=end,
                          caption=text, score=score) for score, start, end, _, text in ranked[:20]]
            if not clips:
                raise ValueError("No distinct spoken highlights found.")
            outputs = run(s, "render_batch", clips=clips, output={"captions": "none" if already_captioned else "burned"})
            manifest = dict(source_sha256=sha, clips=clips, outputs=outputs)
            (s.folder / "manifest.json").write_text(json.dumps(manifest, indent=2))
            s.folder.rename(destination)
            print(len(outputs), "drafts ready in", destination)
        finally:
            s.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-port", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--approved-source", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--already-captioned", action="store_true")
    args = parser.parse_args()
    if args.local_port:
        os.environ["OPS_WORKER_TOKEN"] = os.environ.pop("CLIPIT_LOCAL_KEY")
        origin = f"http://127.0.0.1:{args.local_port}/"
        worker.BASE = origin + "api/worker/v1/"

        def local_storage(url):
            worker.check(url.startswith(origin))
            return url

        worker.storage = local_storage
        sys.argv = [__file__, "--once"]
        worker.main()
    elif args.approved_source and args.out:
        batch(args.approved_source.resolve(), args.out.resolve(), args.already_captioned)
    else:
        parser.error("Supply --approved-source and --out")
