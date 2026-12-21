"""Compile a short English script to a timeline of independently directed 3D shots."""
import re
import subprocess

MODE = "Story 3D"
PLACES = {
    "forest": "forest woods trees woodland park garden",
    "mountain": "mountain mountains hill valley summit snow peak",
    "city": "city town streets street skyline village",
    "beach": "beach shore ocean sea coast lake water",
    "sky": "sky clouds space galaxy stars moon",
    "room": "room house bedroom mirror hallway home castle",
}
CAST = {
    "fox": "fox cub",
    "rabbit": "rabbit bunny hare",
    "bear": "bear panda teddy",
    "robot": "robot android bot",
    "cat": "kitten cat kitty",
    "girl": "girl sister girls woman mother princess",
    "boy": "boy brother man father prince",
    "ghost": "ghost phantom spirit shadow monster stranger",
}
MOVES = {
    "look": "look looks watched saw found stare gazed",
    "run": "run ran running raced sprinted chased hurried",
    "jump": "jump jumped jumps leapt bounced hop hopped",
    "wave": "wave waves waved waving hello",
    "fly": "fly flew flying soared floated",
    "dance": "dance danced dances dancing celebrate celebrated",
    "throw": "throw threw toss tossed",
    "sleep": "slept sleeping asleep closed",
}
MOODS = {
    "curious": "curious wondered why",
    "happy": "happy wished smile smiled dance danced laughed celebrate waved",
    "scared": "suddenly scared afraid fear screamed lost gasped jumped sneezed",
    "sad": "sad tears cried sobbed alone lonely",
    "brave": "brave determined ran raced threw",
}
PROPS = {"none":"none","star":"star stars wish","heart":"heart love","ball":"ball marble","light":"light lantern sun"}
NAMES = re.compile(r"\b(?:named|called)\s+([a-z]+)\b")


def matches(words, library):
    return [key for word in words for key,aliases in library.items() if word in aliases.split()]


def plan(script, names=None):
    if not isinstance(script,str) or len(script)>1500:
        raise ValueError("Use a script of up to 1500 characters.")
    lines=script.strip().splitlines()
    if len(lines)==1:
        lines=re.split(r'(?<=[.!?])\s+',lines[0])
    if not 4<=len(lines)<=12:
        raise ValueError("Use 4–12 lines, one shot per line, or 4–12 sentences.")
    if lines[0].lower().startswith(("[ai]", "[lift]")):
        from director import plan
        return plan(lines)
    if lines[0].lower().startswith("[world]"):
        import world_story
        return world_story.plan(lines)
    names={} if names is None else names
    location,lead="forest","girl"
    shots=[]
    midnight = lines[0].strip().lower().startswith("[midnight ")
    if midnight:
        lead="rabbit"
    for n,line in enumerate(lines,1):
        tags,_,text=line.strip().partition("]") if line.strip().startswith("[") else ("","",line)
        text=text.strip()
        if not re.search(r'\w',text):
            raise ValueError(f"Shot {n} needs narration.")
        cues=tags[1:].lower().replace(","," ").split()
        libraries=(PLACES,CAST,MOVES,MOODS,PROPS)
        for cue in cues:
            if midnight and (cue=="empty" or (cue=="midnight" and n==1)):
                continue
            if not any(cue in lib for lib in libraries):
                raise ValueError(f"Unknown direction in shot {n}: {cue}")
        words=re.findall("[a-z]+",text.lower())
        def pick(lib,default):
            directed=[key for key in cues if key in lib]
            if midnight and not directed:
                if lib is PLACES:
                    return "forest"
                if lib is MOVES:
                    return next((k for k in matches(words,lib) if k in ("run","throw")), default)
                if lib is PROPS:
                    return "ball" if "ball" in words else default
            return (directed or matches(words,lib) or [default])[0]
        location=pick(PLACES,location)
        explicit=[key for key in cues if key in CAST]
        for found in NAMES.finditer(text.lower()):
            before=matches(re.findall("[a-z]+",text[:found.start()].lower()),CAST)
            if before or explicit:
                names[found[1]]=(before or explicit)[-1]
        roles=explicit or [role for w in words for role in ([names[w]] if w in names else matches([w],CAST))]
        if midnight and not explicit:
            roles=[role for role in roles if role in ("rabbit","ghost")]
        actors=list(dict.fromkeys(roles or [lead]))[:2]
        lead=actors[0]
        motion=pick(MOVES,"look")
        prop=pick(PROPS,"none")
        shots.append(dict(text=text,setting=location,actors=actors,action=motion,
                          emotion=pick(MOODS,"curious"),prop=prop,
                          snow=bool({"snow","snowy","snowing"} & set(words))))
        if midnight:
            if "empty" in cues:
                shots[-1]["actors"]=[]
            if (location!="forest" or set(shots[-1]["actors"])-{"rabbit","ghost"}
                    or motion not in ("look","run","throw") or prop not in ("ball","none")):
                raise ValueError(f"Shot {n}: Midnight supports forest, rabbit, ghost, empty, look, run, throw and ball.")
            shots[-1]["style"]="midnight"
    return shots


def spoken(shots):
    return "\n".join(shot["text"] for shot in shots)


def encode(shots,times,wav,output,ffmpeg):
    import pip_stage
    tempo=times[-1]/60
    if not .75<=tempo<=1.2:
        raise ValueError(f"Voice runs {times[-1]:.1f}s. Aim for 45–72 seconds to fit a minute.")
    adjusted=wav.with_suffix(".timed.wav")
    subprocess.run([ffmpeg,"-v","error","-i",str(wav),"-af",f"atempo={tempo},apad","-t","60",str(adjusted)],
                   check=True,timeout=60)
    if shots[0].get("style") in ("midnight","world","ai","lift"):
        from midnight import render
        return render(shots,[t/tempo for t in times],adjusted,output,ffmpeg)
    timeline=output.with_suffix(".shots")
    def idx(lib,key):
        return list(lib).index(key)
    with timeline.open("w") as file:
        for shot,stop in zip(shots,times[1:]):
            actors=shot["actors"]
            print(round(stop/tempo*24),idx(PLACES,shot["setting"]),idx(CAST,actors[0]),
                  idx(CAST,actors[1]) if len(actors)>1 else -1,idx(MOVES,shot["action"]),
                  idx(MOODS,shot["emotion"]),idx(PROPS,shot["prop"]),int(shot["snow"]),file=file)
    pip_stage.encode([t/tempo for t in times],adjusted,output,ffmpeg,timeline=timeline)
