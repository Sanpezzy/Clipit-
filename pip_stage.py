"""Local 3D short with a six-beat voice track and an original bell cue."""
import shutil
import subprocess
import wave
from pathlib import Path

MODE = "Pip 3D"


def score(times, source, target):
    import numpy as np
    with wave.open(str(source)) as speech:
        rate = speech.getframerate()
        samples = np.frombuffer(speech.readframes(speech.getnframes()), '<i2') / 32768.
    t = np.arange(len(samples)) / rate
    track = samples * .89
    for index, (start, stop) in enumerate(zip(times, times[1:])):
        pitch = (220, 196, 164.81, 293.66, 329.63, 440)[index%6]
        for n, ratio in enumerate((1, 1.5, 2, 2.5, 3, 2)):
            a = int((start + (stop-start)*n/6)*rate)
            x = t[a:a+2*rate] - t[a]
            track[a:a+len(x)] += .028*np.sin(2*np.pi*pitch*ratio*x)*np.exp(-2*x)
    for beat in (times[2]+.5, times[3], times[-2]+.4):
        a = int(beat*rate)
        x = t[a:] - t[a]
        for harmonic in (1, 2.02, 2.97, 4.17):
            track[a:] += .037*np.sin(2*np.pi*392*harmonic*x)*np.exp(-harmonic*x)
    track *= np.clip((times[-1]-t)*3,0,1)
    with wave.open(str(target),'wb') as dest:
        dest.setparams((1,2,rate,0,'NONE',''))
        dest.writeframes((np.clip(track,-1,1)*32767).astype('<i2').tobytes())


def encode(times, wav, output, ffmpeg, *, timeline=None):
    compiler = shutil.which("g++")
    if not compiler:
        raise ValueError("Install g++ to render 3D animation.")
    source = "story3d.cpp" if timeline else "pip3d.cpp"
    args = [str(timeline)] if timeline else list(map(str,times))
    binary = output.parent / 'pip-stage'
    subprocess.run([compiler, "-O3", "-ffast-math", "-std=c++17", str(Path(__file__).with_name(source)),
                    "-o",str(binary)],timeout=90,check=True)
    audio = output.with_suffix('.mix.wav')
    score(times,wav,audio)
    with subprocess.Popen([str(binary), *args],stdout=subprocess.PIPE) as movie:
        try:
            subprocess.run([ffmpeg,"-v","error","-f","rawvideo","-s","540x960","-pix_fmt","rgb24",
                            "-r","24","-i","pipe:0","-i",str(audio),"-c:v","libx264","-preset","veryfast",
                            "-pix_fmt","yuv420p","-crf","16","-c:a","aac","-movflags","+faststart",str(output)],
                           stdin=movie.stdout,timeout=600,check=True)
        finally:
            movie.stdout.close()
    if movie.returncode:
        raise ValueError("The 3D renderer stopped before the final frame.")
