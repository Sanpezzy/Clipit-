"""Local, single-scene narrated shorts."""
import hashlib
import subprocess
import threading
import wave
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / ".models" / "voice"
FLOWER = "https://github.com/mdn/interactive-examples/blob/main/live-examples/media/cc0-videos/flower.mp4"
_busy = threading.Lock()


def catalog(data):
    items = {"Bloom • MDN CC0": (ASSETS / "flower.mp4", FLOWER, "public_domain")}
    # Only operator-provisioned footage with a companion rights URL is eligible.
    for path in sorted((data / "stock").glob("*.mp4")):
        rights = path.with_suffix(".url")
        if path.is_symlink() or not rights.is_file() or rights.is_symlink():
            continue
        url = rights.read_text().strip()
        if url.startswith("https://") and path.stem not in items:
            items[path.stem] = (path, url, "license")
    return items


def render(source, script, output, ffmpeg, probe):
    if not _busy.acquire(blocking=False):
        raise ValueError("Another narration is rendering. Try again shortly.")
    try:
        import nightmare, pip_stage
        if isinstance(source,list) or source is None or source in (nightmare.MODE,pip_stage.MODE):
            import lantern
            voice = load_voice()
            wav = output.with_suffix(".wav")
            times = lantern.narrate(voice, script.splitlines(), str(wav))
            if isinstance(source,list):
                import story_engine
                return story_engine.encode(source,times,wav,output,ffmpeg)
            if source == nightmare.MODE:
                return nightmare.encode(script, times, wav, output, ffmpeg)
            if not 30 <= times[-1] <= 60:
                raise ValueError(f"Narration runs {times[-1]:.1f}s. Edit the six lines to fit 30–60 seconds.")
            stage = pip_stage if source == pip_stage.MODE else lantern
            stage.encode(times, wav, output, ffmpeg)
            return
        if source == ASSETS / "flower.mp4":
            if hashlib.sha256(source.read_bytes()).hexdigest() != "0cd83d944a6ca7822b4a8306cecc60a36e859b041f6702c6a1ad9ead78924451":
                raise ValueError("Footage verification failed. Run scripts/prepare-originals.sh.")
        length = probe(source)["duration_seconds"]
        voice = load_voice()
        wav = output.with_suffix(".wav")
        with wave.open(str(wav), "wb") as dest:
            voice.synthesize_wav(script, dest)
        with wave.open(str(wav)) as audio:
            duration = audio.getnframes() / audio.getframerate() + .75
        if not 3 <= duration <= 29:
            raise ValueError("Adjust the script for 3 to 29 seconds of narration.")
        speed = max(1, min(2, duration / length))
        subprocess.run([
            ffmpeg, "-v", "error", "-stream_loop", "-1", "-i", str(source),
            "-i", str(wav), "-map", "0:v", "-map", "1:a",
            "-vf", f"setpts={speed}*(PTS-STARTPTS),fps=30,scale='min(1920,iw)':-2",
            "-af", "adelay=220:all=1,apad", "-t", str(duration),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-c:a", "aac", str(output)
        ], check=True, timeout=120, capture_output=True)
    except (ImportError, FileNotFoundError) as exc:
        raise ValueError("Install captions and run scripts/prepare-originals.sh first.") from exc
    except (RuntimeError, subprocess.SubprocessError, OSError) as exc:
        raise ValueError("Narration failed. Check the voice model, footage and FFmpeg.") from exc
    finally:
        _busy.release()


def align_script(transcript, script, duration):
    """Use recognized words as timing anchors for the known narration."""
    from difflib import SequenceMatcher

    words = script.split()
    heard = transcript["segments"]
    normalize = lambda word: "".join(c for c in word.casefold() if c.isalnum())
    matcher = SequenceMatcher(None, [normalize(w) for w in words],
                              [normalize(w["text"]) for w in heard], autojunk=False)
    anchors = [(0, 0.0)]
    for i, j, count in matcher.get_matching_blocks():
        for k in range(count):
            start = heard[j+k]["start"]
            if i+k and anchors[-1][1] < start < duration:
                anchors.append((i+k, start))
    anchors.append((len(words), duration))
    segments = []
    for (i, start), (end, finish) in zip(anchors, anchors[1:]):
        step = (finish-start)/(end-i)
        for index in range(i, end):
            segments.append(dict(text=words[index], start=round(start+(index-i)*step, 3),
                                 end=round(start+(index-i+1)*step, 3)))
    transcript.update(segments=segments, text=" ".join(words), language="en",
                      model=transcript["model"] + " + original script")


def load_voice():
    """Avoid creating a thread for every host CPU in a limited container."""
    import json
    import onnxruntime as ort
    from piper_tts.voice import PiperVoice, PiperConfig
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    session = ort.InferenceSession(str(ASSETS / "voice.onnx"), sess_options=opts,
                                   providers=["CPUExecutionProvider"])
    config = PiperConfig.from_dict(json.loads((ASSETS / "voice.onnx.json").read_text()))
    return PiperVoice(session=session, config=config)


def audition(kind,script,path):
    """Render only the voice for a timing check, without creating a media asset."""
    import story_engine, nightmare, pip_stage, lantern
    if not isinstance(script,str) or not script.strip() or len(script)>1500:
        raise ValueError("Enter up to 1,500 characters of narration.")
    script=script.strip()
    animated=True
    if kind==story_engine.MODE:
        script=story_engine.spoken(story_engine.plan(script))
        limits=(45,72)
    elif kind==nightmare.MODE:
        nightmare.plan(script)
        limits=(45.6,70.8)
    elif kind in (pip_stage.MODE,'Lighthouse animation'):
        if len(script)>1300 or len(script.splitlines())!=6 or not all(s.strip() for s in script.splitlines()):
            raise ValueError('Use six nonempty lines up to 1,300 characters.')
        limits=(30,60)
    elif kind in ('Story','AI explainer') and 12<=len(script)<=300:
        animated=False
        limits=(3,29)
    else:
        raise ValueError('Choose a supported format and check the script length.')
    if not _busy.acquire(blocking=False):
        raise ValueError('Narration is busy. Try again after the current render.')
    try:
        voice=load_voice()
        if animated:
            duration=lantern.narrate(voice,script.splitlines(),path)[-1]
        else:
            with wave.open(str(path),'wb') as dest:
                voice.synthesize_wav(script,dest)
            with wave.open(str(path),'rb') as audio:
                duration=audio.getnframes()/audio.getframerate()+.75
        return duration,limits
    except (ImportError,OSError,RuntimeError) as exc:
        raise ValueError('Voice preview unavailable. Check the local Piper voice installation.') from exc
    finally:
        _busy.release()
