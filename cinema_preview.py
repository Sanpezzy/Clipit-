"""Render an unpublished local Story 3D preview with synchronized captions."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import app
import editing
import originals
import story_engine


def caption(source, speech, script, target):
    transcript = app.transcribe_media(speech)
    if not transcript["segments"]:
        raise ValueError("Whisper found no speech.")
    originals.align_script(transcript, script, 60)
    track = editing.caption_track({"start_seconds":0,"end_seconds":60},
                                  {"segments":json.dumps(transcript["segments"])}, phrases=True)
    if not track:
        raise ValueError("No captions generated.")
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp,"words.ass").write_text(track.replace("&H0056FFBD","&H00D3F3FF").replace("90,90,420","90,90,275"))
        subprocess.run([app.media_binary("ffmpeg"),"-nostdin","-v","error","-i",str(source.resolve()),
                        "-vf","ass=words.ass","-c:v","libx264","-preset","veryfast","-crf","16",
                        "-c:a","copy","-movflags","+faststart",str(target.resolve())],cwd=tmp,check=True,timeout=300)


def blender_edit(movie, timeline):
    subprocess.run(["blender", "--background", "--factory-startup", "--python-exit-code", "1",
                    "--python", str(Path(__file__).parent/"cinema"/"blender_timeline.py"),
                    "--", str(movie.resolve()), str(timeline.resolve())], check=True, timeout=120)


def preview(script, target, blender=False):
    shots=story_engine.plan(script)
    if blender and (not shots[0].get("style") or target.with_suffix(".blend").exists()):
        raise ValueError("Use a Midnight or World script and a fresh Blender output path.")
    text=story_engine.spoken(shots)
    if target.exists():
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory() as tmp:
        source=Path(tmp,"film.mp4")
        originals.render(shots,text,source,app.media_binary("ffmpeg"),app.probe_media)
        caption(source,source.with_suffix(".timed.wav"),text,target)
        if blender:
            blender_edit(target,source.with_suffix(".json"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--blender",action="store_true",help="Export a Midnight or World timeline for Blender 4.3")
    args=parser.parse_args()
    preview(args.script.read_text(),args.output,args.blender)
