"""Advisory sampled frame and audio checks. See VIDEO_TOOLS.md for sources."""
import json
import math
import subprocess


def review(path):
    try:
        result = subprocess.run([
            'ffmpeg', '-nostdin', '-v', 'info', '-i', str(path),
            '-t', '60', '-vf', 'fps=4,scale=48:80:flags=area,format=gray',
            '-an', '-f', 'rawvideo', 'pipe:1',
            '-t', '60', '-vn', '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json',
            '-f', 'null', '-'], capture_output=True, timeout=45, check=True)
    except (OSError, subprocess.SubprocessError):
        return 'Motion and loudness checks unavailable'
    frames = result.stdout
    size = 48 * 80
    run = longest = jumps = 0
    for pos in range(size, len(frames), size):
        delta = [abs(a-b) for a,b in zip(frames[pos-size:pos], frames[pos:pos+size])]
        mean = sum(delta) / size
        run = run + 1 if mean < 1 else 0
        longest = max(longest, run)
        if mean > 255*.22 and sum(d > 255*.12 for d in delta) > .60*size:
            jumps += 1
    notes = [f'{jumps} large frame changes']
    if longest >= 12:
        notes.append(f'Check {longest/4:g}s of near-still video')
    try:
        log = result.stderr.decode(errors='replace')
        level = float(json.JSONDecoder().raw_decode(log[log.rindex("{"):])[0]['input_i'])
        notes.append(f'{level:g} LUFS' if math.isfinite(level) else 'Check silent audio')
    except (ValueError, KeyError):
        notes.append('Loudness unavailable')
    return ' · '.join(notes)
