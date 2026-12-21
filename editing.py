"""Effects for locally approved automatic cuts."""
import json
from pathlib import Path
import os


def ass_time(value):
    ticks = round(value*100)
    return f"{ticks//360000}:{ticks//6000%60:02}:{ticks//100%60:02}.{ticks%100:02}"


def phrase_groups(words):
    """Keep a reveal in its own caption and avoid a lone word at a line break."""
    phrase = []
    for word in words:
        phrase.append(word)
        if word["text"].rstrip("”’\"").endswith((".", ",", "?", "!", ":")):
            yield from short_lines(phrase)
            phrase = []
    yield from short_lines(phrase)


def short_lines(phrase):
    while phrase:
        count = 3 if len(phrase) == 5 else 4
        yield phrase[:count]
        phrase = phrase[count:]


def caption_track(clip, transcript, *, phrases=False, variant="base"):
    start, end = clip["start_seconds"], clip["end_seconds"]
    words = [w for w in json.loads(transcript["segments"]) if start <= w["start"] < w["end"] <= end]
    if not words:
        return ""
    lines = ["""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cut,DejaVu Sans,66,&H0056FFBD,&H00FFFFFF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,2,90,90,420,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""]
    groups = phrase_groups(words) if phrases else (words[i:i+4] for i in range(0,len(words),4))
    if variant=="captions":
        groups=(group[i:i+2] for group in phrase_groups(words) for i in range(0,len(group),2))
    for group in groups:
        text = " ".join(w["text"] for w in group).translate(str.maketrans({"\\":" ", "{":"(", "}":")"}))
        text = " ".join(text.split())
        begin, finish = ass_time(group[0]["start"]-start), ass_time(group[-1]["end"]-start)
        if variant=="hook" and group[0]["start"]-start<2:
            text=r"{\fs78\c&H00BDFF&}"+text
        lines.append(f"Dialogue: 0,{begin},{finish},Cut,,0,0,0,,{{\\fad(65,60)}}{text}")
    return "\n".join(lines)+"\n"


def apply_effects(cmd, clip, transcript, folder, audio, variant="base"):
    duration = clip["end_seconds"] - clip["start_seconds"]
    filters = cmd[cmd.index("-vf")+1]
    # A short punch-in at the detected beat, with a fade at the cut boundaries.
    beat = clip["moment_seconds"] - clip["start_seconds"]
    amplitude = 16 if variant=="edit" else 36
    beats = [beat]
    if variant=="story" and duration>6:
        # Establish the scene first and bring attention back to the final reveal.
        beats = [max(1.5,min(beat,duration-4)),duration-2]
    zoom = "+".join(f"{amplitude}*pow(sin(PI*clip((t-{b})/1.2,0,1)),2)" for b in beats)
    filters += f",scale=w='2*round(540+{zoom})':h=-2:eval=frame,crop=1080:1920,setsar=1"
    filters += f",fade=in:d=0.14,fade=out:st={duration-.22}:d=0.22"
    track = caption_track(clip, transcript, phrases=True, variant=variant) if transcript else ""
    if track:
        Path(folder, "words.ass").write_text(track, encoding="utf-8")
        filters += ",ass=words.ass"
    cmd[cmd.index("-vf")+1] = filters
    music = os.getenv("CLIPIT_LICENSED_MUSIC")
    if music:
        path = Path(music)
        if not path.is_absolute() or not path.is_file():
            raise ValueError("Set CLIPIT_LICENSED_MUSIC to a licensed local audio file")
        index = cmd.index("-t")
        cmd[index:index] = ["-stream_loop","-1","-i",str(path)]
        mix = f"[1:a]volume=0.09,afade=out:st={duration-.5}:d=0.5"
        if audio:
            mix += "[bed];[0:a][bed]amix=inputs=2:duration=longest:normalize=0,alimiter"
        index = cmd.index("0:a:0?")
        cmd[index-1:index+1] = ["-filter_complex",mix+"[mixed]","-map","[mixed]"]
    return bool(track)
