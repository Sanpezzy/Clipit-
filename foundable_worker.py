"""Linux worker for CLIPIT LIVE. Only processes owner-queued jobs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import signal
import subprocess
import tempfile
import time
from urllib.parse import urlsplit
import uuid


import app
import editing

HOST = "clipit-live-2.foundable.app"
BASE = f"https://{HOST}/api/worker/v1/"
KINDS = ["probe_source", "transcribe", "detect_moments", "render_clip", "render_batch"]
LIMIT = 2 * 1024**3
HEARTBEAT = 30
NETWORK = (OSError,)


class Failure(Exception):
    def __init__(self, code, retry=False):
        self.code = code
        self.retry = retry


class Lost(Exception):
    pass


def check(condition, code="INVALID_PAYLOAD"):
    if not condition:
        raise Failure(code)


def request(method, url, **kwargs):
    import requests
    # Prepare directly so requests never adds credentials from .netrc.
    req = requests.Request(method, url, **kwargs).prepare()
    with requests.Session() as session:
        return session.send(req, timeout=(5, 120), allow_redirects=False, stream=True)


def api(route, body=None):
    headers = {} if route == "health" else {"Authorization": "Bearer " + os.environ["OPS_WORKER_TOKEN"]}
    for attempt in range(3):
        try:
            with request("GET" if body is None else "POST", BASE + route, headers=headers, json=body) as r:
                if r.status_code == 409:
                    raise Lost()
                if r.status_code == 204 and route == "jobs/claim":
                    return None
                if r.status_code == 429:
                    time.sleep(max(2, int(r.headers.get("Retry-After", 2))))
                    continue
                if r.status_code < 500:
                    check(r.status_code in (200, 201), f"API_HTTP_{r.status_code}")
                    envelope = r.json()
                    check(envelope["ok"] is True, "API_ERROR")
                    return envelope["data"]
        except NETWORK:
            pass
        time.sleep(2**attempt + random.random())
    raise Failure("API_UNAVAILABLE", True)


def storage(url):
    parts = urlsplit(url)
    hosts = {HOST, *os.getenv("CLIPIT_STORAGE_HOSTS", "").lower().split(",")}
    check(parts.scheme == "https" and parts.netloc.lower() in hosts and parts.hostname
          and parts.username is None and parts.port is None and not parts.fragment)
    return url


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def download(job, route, path):
    def source(record):
        rows = [i for i in record["inputs"] if i["input_id"] == job["payload"]["source_input_id"]]
        check(len(rows) == 1)
        return rows[0]

    item = source(job)
    size = item["size_bytes"]
    check(type(size) is int and size > 0)
    check(size <= LIMIT, "INPUT_TOO_LARGE")
    url = item["download_url"]
    refreshed = False
    for attempt in range(3):
        try:
            with request("GET", storage(url)) as r:
                if r.status_code in (403, 410):
                    check(not refreshed, "INPUT_FORBIDDEN")
                    url = source(api(route))["download_url"]
                    refreshed = True
                    continue
                if r.status_code == 200:
                    with path.open("wb") as f:
                        for chunk in r.iter_content(1024**2):
                            check(f.tell() + len(chunk) <= size, "INPUT_TOO_LARGE")
                            f.write(chunk)
                    if path.stat().st_size == size and (not item.get("sha256") or digest(path) == item["sha256"]):
                        return
        except NETWORK:
            pass
        time.sleep(1 + attempt)
    raise Failure("INPUT_DOWNLOAD_FAILED", True)


def upload(post, path, meta):
    info = dict(filename=path.name, size_bytes=path.stat().st_size, sha256=digest(path),
                content_type="video/mp4" if path.suffix == ".mp4" else "application/json")
    for _ in range(2):
        slot = post("outputs", **info)
        headers = slot["headers"]
        check(slot["method"] == "PUT" and not {"authorization", "cookie", "host", "proxy-authorization"} &
              {k.lower() for k in headers})
        try:
            with path.open("rb") as f, request("PUT", storage(slot["upload_url"]), headers=headers, data=f) as r:
                if r.status_code in (200, 204):
                    return dict(info, **meta, output_id=slot["output_id"])
                if r.status_code != 403:
                    break
        except NETWORK:
            break
    raise Failure("OUTPUT_UPLOAD_FAILED", True)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", *args],
                   check=True, stderr=subprocess.DEVNULL)


def produce(job, folder, progress):
    kind, p = job["kind"], job["payload"]
    src = folder / "media.mp4"
    # Accept standalone containers only. Never let a playlist resolve files or URLs.
    progress("probing", 15)
    ffmpeg("-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,webm",
           "-i", str(folder / "input"), "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", str(src))
    probe = app.probe_media(src)
    probe["fps"] = probe["frame_rate"]

    def document(name, value):
        path = folder / (name + ".json")
        path.write_text(json.dumps(value))
        return [(path, {"kind": name})]

    if kind == "probe_source":
        return document("probe", probe)
    if kind == "detect_moments":
        progress("detecting", 35)
        count = p.get("max_moments", 5)
        check(type(count) is int and count > 0)
        return document("moments", [dict(seconds=m["seconds"], score=m["score"], reason=", ".join(m["signals"]))
                                    for m in app.detect_moments(src)[:count]])

    options = p.get("output", {})
    defaults = dict(width=1080, height=1920, fps=30, video_codec="libx264", audio_codec="aac")
    check(all(options.get(k, v) == v for k, v in defaults.items()))
    captions = options.get("captions", "burned")
    check(captions in ("burned", "none"))
    if kind == "transcribe" or captions == "burned":
        progress("transcribing", 25)
        check(probe["has_audio"])
        try:
            transcript = app.transcribe_media(src, language=p.get("language"))
        except Exception:
            raise Failure("TRANSCRIBE_FAILED", True) from None
        if kind == "transcribe":
            return document("transcript", transcript)

    clips = [p["clip"]] if kind == "render_clip" else p["clips"]
    check(isinstance(clips, list) and 1 <= len(clips) <= 20)
    spans, files = [], []
    for index, clip in enumerate(clips, 1):
        start, end = clip["start_seconds"], clip["end_seconds"]
        check(all(type(t) in (float, int) for t in (start, end)))
        check(0 <= start < end <= probe["duration_seconds"] and probe["has_audio"])
        check(all(end <= a or start >= b for a, b in spans))
        spans.append((start, end))
        progress("rendering", 35 + int(45 * (index-1)/len(clips)))
        vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"
        if captions == "burned":
            track = editing.caption_track(clip, {"segments": json.dumps(transcript["segments"])}, phrases=True)
            check(track, "RENDER_VALIDATION_FAILED")
            (folder / "words.ass").write_text(track)
            vf += ",ass=words.ass"
        path = folder / f"clip-{index:02}.mp4"
        ffmpeg("-ss", str(start), "-i", str(src), "-t", str(end-start), "-vf", vf, "-r", "30",
               "-c:v", "libx264", "-threads", "3", "-pix_fmt", "yuv420p", "-c:a", "aac",
               "-movflags", "+faststart", "-fs", str(500*1024**2), str(path))
        data = app.probe_media(path)
        check((data["width"], data["height"], data["video_codec"], data["audio_codec"], data["frame_rate"])
              == (1080, 1920, "h264", "aac", 30) and abs(data["duration_seconds"]-(end-start)) < .15,
              "RENDER_VALIDATION_FAILED")
        files.append((path, dict(kind="clip", width=1080, height=1920, duration_seconds=data["duration_seconds"],
                                 caption=clip.get("caption", ""), clip_start_seconds=start, clip_end_seconds=end)))
        check(sum(f.stat().st_size for f, _ in files) <= LIMIT, "RENDER_VALIDATION_FAILED")
    return files


def execute(job, folder, route, post):
    last = -float("inf")
    started = time.monotonic()

    def progress(stage, percent):
        nonlocal last
        if time.monotonic() - last >= 2:
            post("progress", stage=stage, percent=percent, message=stage.capitalize())
            last = time.monotonic()

    check(job["kind"] in KINDS, "UNSUPPORTED_KIND")
    check(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFMPEG_MISSING")
    progress("downloading", 1)
    download(job, route, folder / "input")
    files = produce(job, folder, progress)
    progress("validating", 85)
    check(all(0 < f.stat().st_size <= 500*1024**2 for f, _ in files), "RENDER_VALIDATION_FAILED")
    progress("uploading", 90)
    outputs = [upload(post, f, meta) for f, meta in files]
    post("complete", outputs=outputs, result={"elapsed_ms": int((time.monotonic()-started)*1000)})


def supervise(job):
    check(re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", job["job_id"]))
    route = "jobs/" + job["job_id"]

    def post(action, **body):
        return api(route + "/" + action, dict(body, lease_token=job["lease_token"]))

    def fail(code, retry):
        post("fail", error=dict(code=code, retryable=retry, message=code.replace("_", " ").capitalize()))

    root = Path(tempfile.gettempdir()) / "clipit" / job["job_id"]
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        # Separate process group so cancellation stops FFmpeg and Whisper too.
        pid = os.fork()
        if pid == 0:
            try:
                os.setsid()
                os.chdir(tmp)
                try:
                    execute(job, Path(tmp), route, post)
                except Failure as e:
                    if not e.code.startswith("API_"):
                        fail(e.code, e.retry)
                    else:
                        print(e.code, flush=True)
                except (KeyError, TypeError, AttributeError, ValueError, IndexError):
                    fail("INVALID_PAYLOAD", False)
                except subprocess.CalledProcessError:
                    fail("FFMPEG_FAILED", True)
                except (OSError, subprocess.TimeoutExpired):
                    fail("RENDER_FAILED", True)
            except Lost:
                os._exit(0)
            except Exception as exc:
                print("Job interrupted", type(exc).__name__, flush=True)
                os._exit(1)
            os._exit(0)
        deadline = time.monotonic() + job["timeout_seconds"]
        beat = time.monotonic() + HEARTBEAT
        try:
            while True:
                finished, status = os.waitpid(pid, os.WNOHANG)
                if finished:
                    pid = None
                    check(status == 0, "CHILD_FAILED")
                    return
                if time.monotonic() >= deadline:
                    break
                if time.monotonic() >= beat:
                    post("heartbeat", extend_seconds=120)
                    beat = time.monotonic() + HEARTBEAT
                time.sleep(.25)
        finally:
            if pid:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
        fail("TIMEOUT", True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--health", action="store_true")
    args = parser.parse_args()
    if args.health:
        try:
            data = api("health")
        except (Failure, ValueError, KeyError, Lost) as exc:
            parser.error(getattr(exc, "code", "Invalid health response"))
        check(data["service"] == "clipit-worker-api" and data["api_version"] == "v1", "WRONG_SERVICE")
        print("Foundable worker API v1 reachable")
        return
    if len(os.getenv("OPS_WORKER_TOKEN", "")) < 16:
        parser.error("Set OPS_WORKER_TOKEN (at least 16 characters)")
    if not app.speech_model_ready() or not all(shutil.which(t) for t in ("ffmpeg", "ffprobe")):
        parser.error("Install FFmpeg, FFprobe and cache Whisper tiny before starting")
    worker = "clipit-" + uuid.uuid4().hex
    while True:
        try:
            job = api("jobs/claim", dict(worker_id=worker, kinds=KINDS, wait_seconds=10, lease_seconds=120))
            if job:
                supervise(job)
        except Lost:
            pass
        except (Failure, *NETWORK, ValueError, KeyError, TypeError) as exc:
            print(getattr(exc, "code", type(exc).__name__), flush=True)
            if args.once or getattr(exc, "code", "") in ("API_HTTP_401", "API_HTTP_403"):
                raise SystemExit(1)
            time.sleep(8)
        if args.once:
            return
        time.sleep(2)


if __name__ == "__main__":
    main()
