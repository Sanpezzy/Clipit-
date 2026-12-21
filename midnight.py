"""Midnight forest preset for Story 3D."""
import json
from pathlib import Path
import shutil
import subprocess
import wave

SCENE = Path(__file__).parent / "cinema"


def score(wav, target, shots, hits, ffmpeg="ffmpeg"):
    import numpy as np
    with wave.open(str(wav)) as src:
        rate = src.getframerate()
        track = np.frombuffer(src.readframes(src.getnframes()), "<i2") / 40000.
    voice = track
    track = np.zeros_like(voice)
    t = np.arange(track.size) / rate
    tau = np.pi * 2
    track += (.034 + .017*np.sin(t*2)) * (np.sin(tau*55*t)+np.sin(tau*55.6*t))
    track += .02*np.sin(tau*164.81*t + np.sin(t*1.4))
    for shot in shots:
        start=shot["start"]/18
        x=t[int(start*rate):]-start
        if "ghost" in shot["actors"]:
            track[-len(x):] += .13*np.sin(tau*(49*x+9*np.sin(x*2)))*np.exp(-x*.64)
        else:
            track[-len(x):] += .036*np.cos(tau*659*x)*np.exp(-x*1.7)
    for hit in hits:
        x=t[int(hit*rate):]-hit
        track[-len(x):] += .3*np.sin(tau*(78*x-2*np.exp(-34*x)))*np.exp(-x*12)
    if shots[0].get("style") in ("world","ai"):
        world_audio(shots,rate,voice,track,ffmpeg)
    if shots[0].get("art")=="lift":
        lift_audio(shots,rate,voice,track)
    analyzer = SCENE / ".venv/bin/python"
    if analyzer.exists():
        levels = json.loads(subprocess.check_output(
            [str(analyzer), str(SCENE/"levels.py"), str(wav)], timeout=180))
        track *= 1 - .62 * np.interp(t, np.arange(len(levels))*512/rate, levels)
    final = shots[-1]
    if final.get("style")!="world" and "ghost" in final["actors"] and "voice" in final["text"].lower():
        # Shift the creature's reply after the last pause, keeping the narrator dry.
        pauses = [i for i, level in enumerate(final["voice"]) if level < .035
                  and .35*len(final["voice"]) < i < .8*len(final["voice"])]
        if pauses and "rubberband" in subprocess.check_output(
                [ffmpeg,"-v","error","-filters"], text=True):
            offset = int(rate * (final["start"] + pauses[-1])/18)
            part = voice[offset:]
            raw = subprocess.check_output(
                [ffmpeg,"-v","error","-f","f32le","-ar",str(rate),"-ac","1","-i","-",
                 "-af","rubberband=pitch=0.69,aecho=0.92:0.88:94:0.25","-f","f32le","-"],
                input=part.astype("<f4").tobytes())
            altered = np.frombuffer(raw, "<f4")[:len(part)]
            cross = np.minimum(1., np.arange(len(altered))/(rate*.025))
            part[:len(altered)] += cross*(1.15*altered-.87*part[:len(altered)])
            track[offset:] *= .18
    track += voice
    with wave.open(str(target),"wb") as dst:
        dst.setparams((1,2,rate,0,"NONE",""))
        dst.writeframes((np.clip(track,-1,1)*np.clip((60-t)*3,0,1)*32767).astype("<i2").tobytes())


def render(shots,times,wav,output,ffmpeg):
    chrome=shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome or not shutil.which("node") or not (SCENE/"node_modules").exists():
        raise ValueError("Midnight needs Chromium, Node and npm ci in cinema.")
    if shots[0].get("style")=="ai":
        from director import design
        design(shots)
    plan=timeline_data(shots,times,wav)
    timeline=output.with_suffix(".json")
    timeline.write_text(json.dumps(plan))
    silent=output.with_suffix(".silent.mp4")
    mix=output.with_suffix(".mix.wav")
    with subprocess.Popen(["node",str(SCENE/"render.mjs"),str(timeline),chrome],stdout=subprocess.PIPE) as proc:
        try:
            subprocess.run([ffmpeg,"-v","error","-f","mjpeg","-framerate","18","-i","pipe:0",
                            "-c:v","libx264","-crf","16","-preset","veryfast","-pix_fmt","yuv420p",str(silent)],
                           stdin=proc.stdout,check=True,timeout=1200)
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
    if proc.returncode:
        raise ValueError("Midnight failed to render. Check Chromium WebGL support.")
    hits=json.loads(timeline.with_suffix(".json.hits").read_text())
    if "one bounce" in shots[-1]["text"].lower():
        hits.append(plan[-1]["start"]/18 + .8)
    score(wav,mix,plan,hits,ffmpeg)
    subprocess.run([ffmpeg,"-v","error","-i",str(silent),"-i",str(mix),"-c:v","copy","-c:a","aac",
                    "-movflags","+faststart",str(output)],check=True,timeout=60)


def timeline_data(shots, times, wav):
    """Attach smoothed narration energy to each animation frame."""
    import numpy as np
    with wave.open(str(wav)) as src:
        pcm = np.frombuffer(src.readframes(src.getnframes()), '<i2').astype(float)
    energy = [min(1., float(np.sqrt(np.mean(x*x))) / 3500) for x in np.array_split(pcm, 1080)]
    levels = np.convolve(energy, [.18,.64,.18], 'same').round(3).tolist()
    frames = [round(t*18) for t in times]
    return [dict(s,start=a,end=b,voice=levels[a:b]) for s,a,b in zip(shots,frames,frames[1:])]


def world_audio(shots, rate, voice, score, ffmpeg):
    """Build location cues and mix distinct voices from the local performance."""
    import numpy as np
    rng = np.random.default_rng(241)
    pitch = "rubberband" in subprocess.check_output([ffmpeg, "-v", "error", "-filters"],text=True)
    for shot in shots:
        start = round(shot["start"]*rate/18)
        stop = round(shot["end"]*rate/18)
        t = np.arange(stop-start)/rate
        fade = np.minimum(1,np.minimum(t,t[-1]-t)*6)
        bed = score[start:stop]
        action = shot["action"]
        if shot["setting"] in {"river","orchard","house"}:
            water = np.convolve(rng.normal(size=t.size),np.ones(24)/24,"same")
            bed += water*fade*(.029+.014*np.sin(t*3))
        if action=="sink":
            for when in (.8,2.22):
                x=np.maximum(t-when,0)
                for harmonic in (1,2.02,2.71,4.23):
                    bed += .065*fade*np.sin(2*np.pi*276*harmonic*x)*np.exp(-harmonic*x)
        if action=="sacrifice":
            bed += fade*.043*np.sin(2*np.pi*(890*t-285*t*t/t[-1]))*np.sin(13*t)
        if action=="roll":
            bed += fade*.018*rng.normal(size=t.size)*np.exp(-t*.42)
        ratio = {"cross":.74,"speak":1.13}.get(action)
        if pitch and ratio:
            part=voice[start:stop]
            raw=subprocess.check_output([ffmpeg,"-v","error","-f","f32le","-ar",str(rate),
                "-ac","1","-i","-","-af",f"rubberband=pitch={ratio}","-f","f32le","-"],
                input=part.astype("<f4").tobytes())
            altered=np.frombuffer(raw,"<f4")[:len(part)]
            part[:len(altered)] = altered * 1.08
        if action=="call":
            delay=int(rate*.18)
            bed[delay:] += .21*voice[start:stop-delay]


def lift_audio(shots, rate, voice, bed):
    """Two knocks identify the lift keeper before the doors shut."""
    import numpy as np
    def chime(time, pitch, decay, level):
        begin=round(time*rate)
        x=np.arange(len(bed)-begin)/rate
        envelope=np.exp(-x*decay)*np.minimum(1,x*260)
        bed[begin:]+=level*envelope*(np.sin(2*np.pi*pitch*x)+.48*np.sin(2*np.pi*pitch*2.09*x))
    for i in (1,6,10):
        start=shots[i]["start"]/18
        for hit in (.33,.62):
            chime(start+1.76*hit,277,15,.22)
            chime(start+1.76*hit,881,27,.075)
    for i in (3,4,8,10):
        start=shots[i]["start"]/18
        chime(start,649 if i!=10 else 325,2,.074)
        chime(start+.34,410 if i!=10 else 205,1.7,.056)
        chime(start,47,.92,.069)
    for i in (2,4,9):
        start=shots[i]["start"]/18
        for k,note in enumerate([440,523,494,330]):
            chime(start+k*.62,note,2,.036)
    # A progressively darker mechanical hum while the car descends.
    x=np.arange(len(bed))/rate
    bed+=.028*np.sin(2*np.pi*(96*x-.32*x*x))*np.clip((x-55)/3,0,1)
