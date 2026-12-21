"""Plan local generated films without sending a script to the network."""
import json
from functools import lru_cache
import threading
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parent
CINEMA=ROOT/"cinema"


def plan(lines):
    if lines[0].lower().startswith("[lift]"):
        if "\n".join(lines)!=(CINEMA/"lift.txt").read_text().strip():
            raise ValueError("Use [ai] in place of [lift] to generate new designs for an edited story.")
        lines[0]=lines[0][6:].strip()
        places="lobby lift lobby lift hall hall hall hall lift lobby lift".split()
        roles=["Mum + Kit","Mum + Kit","Kit","Kit","Kit","Original","Kit + Original","Original","Kit + Original","Mum + Original","Kit"]
        return [dict(text=line,style="lift",actors=r.split(" + "),setting=k,action=action,emotion="",
                     prop="none",snow=False,art="lift",design={}) for line,k,r,action in zip(lines,places,roles,
                     "reach tap remember descend enter approach tap recognize invite hug descend".split())]

    lines[0]=lines[0][4:].strip()
    if not all(line.strip() for line in lines):
        raise ValueError("Write one narrated beat per line after [ai].")
    return [dict(text=line.strip(),style="ai",actors=["AI cast"],setting="AI set",
                 action="animate",emotion="",prop="none",snow=False) for line in lines]


_busy = threading.Lock()


@lru_cache(maxsize=8)
def generate(lines):
    if not _busy.acquire(blocking=False):
        raise ValueError("The AI director is busy with another script. Try again shortly.")
    try:
        result=subprocess.run(["node",str(CINEMA/"design.mjs")],input=json.dumps(lines),
                              capture_output=True,text=True,timeout=360,check=True)
        return result.stdout.strip().splitlines()[-1]
    finally:
        _busy.release()


def design(shots):
    """Run the local model once per film. Store a shared cast and set of locations."""
    lines=[s["text"] for s in shots]
    if not (ROOT/".models/director.gguf").is_file():
        raise ValueError("Install the local director model first. See cinema/README.md.")
    try:
        doc=json.loads(generate(tuple(lines)))
        if "locations" in doc:
            doc=expand(doc,lines)
        beats=doc.pop("beats")
        if len(beats)!=len(lines):
            raise ValueError("Incomplete AI shot list.")
        for shot,beat in zip(shots,beats):
            shot.update(direction=beat,action=beat['motion'],emotion=beat['feeling'],
                        setting=doc[beat['place']]['place'],
                        actors=[doc[k]['name'] for k in (['lead','second'] if beat['actor']=='both' else [beat['actor']])])
        shots[0]['design']=doc
    except (subprocess.SubprocessError, KeyError, IndexError, OSError, json.JSONDecodeError) as exc:
        raise ValueError("The local AI director could not build a film. Check the model and Node installation.") from exc


def expand(raw, lines):
    """Turn semantic sketches into reproducible geometry and block each beat."""
    import random
    import re
    words = lambda text: re.findall(r"[a-z]+", text.lower())
    palette = "brass ivory amber teal red indigo blue green purple silver rose".split()
    forms = "box cylinder cone ring sphere".split()
    story = " ".join(lines).lower()
    actors = [raw["lead"],raw["second"]]
    # In first person the speaking role takes precedence over a mentioned relative.
    if re.search(r"\b(i|my)\b", story) and actors[0]["name"].lower() in story:
        actors.reverse()
    doc = {}
    for i, role in enumerate(("lead","second")):
        item = actors[i]
        if i and item["name"].casefold()==actors[0]["name"].casefold():
            item["name"]=item["kind"]+" II"
        if i and item["body"]==actors[0]["body"]:
            item["body"]=palette[(palette.index(item["body"])+4)%len(palette)] if item["body"] in palette else "amber"
        seed=json.dumps(item,sort_keys=True)+str(i)
        rng=random.Random(seed)
        parts=[]
        for j,feature in enumerate((item["feature"],item["material"],item["kind"])):
            features=set(words(feature))
            attachment=rng.choice((("crown","antenna"),("chest","shoulder"),("ear","back"))[j])
            if features & {"eye","scar","scratch","freckles"}:
                attachment="cheek"
            form=rng.choice(forms)
            if features & {"light","glow","glass","lamp"}:
                form="sphere"
            parts.append(dict(detail=feature,form=form,attach=attachment,size=["medium","tiny","medium"][j],
                              color=rng.choice(palette)))
        doc[role]=dict(item,face=rng.choice(["ivory","amber","silver"]),build=rng.choice(["short","tall","round","slim"]),
                       details=parts,profile=[rng.randint(4,9) for _ in range(6)])
    # Prefer locations explicitly grounded in the narration over invented model places.
    anchors=[]
    for line in lines:
        for location in re.findall(r"\b(?:the|a|an|my|our) ((?:[a-z]+ ){0,2}[a-z]+)",line.lower()):
            location=location.split()[0]
            if location not in {"one","first","last","other","hands","eyes","voice","little","original","broken","face","chest","scratch","name","own","same"}:
                anchors.append(location)
    for key,place in zip("ABC",raw["locations"]):
        used={v.get("place") for v in doc.values()}
        if place["place"].lower() not in story or place["place"] in used:
            place["place"]=next((w for w in anchors if w not in used),place["place"])
        rng=random.Random(json.dumps(place,sort_keys=True)+key)
        doc[key]=dict(place,material=rng.choice(palette),ground=rng.choice(["indigo","teal","black"]),
                      profile=[rng.randint(1,9) for _ in range(6)],shape=rng.choice(forms))
    beats=[]
    location="A"
    for i,line in enumerate(lines):
        tokens=set(words(line))
        location=next((k for k in "ABC" if doc[k]["place"].lower() in line.lower()),location)
        other=bool(tokens & set(words(doc["second"]["name"]))) or bool(tokens & {"she","him","he","her","they"})
        actor="both" if other and tokens & {"i","me","my","we","us"} else "second" if other else "lead"
        motion=next((m for m,cues in [
            ("run","ran fled sprinted racing chased"),
            ("reach","hand tap hands hugged touched held reached"),
            ("recoil","broken scared died screamed scratch"),
            ("turn","turned behind doors opened"),
            ("listen","heard whispered said asked hummed humming")
        ] if tokens.intersection(cues.split())),["approach","listen","turn"][i%3])
        feeling="fear" if motion=="recoil" or i==len(lines)-1 else "sad" if tokens & {"lost","alone","died"} else "wonder"
        beats.append(dict(actor=actor,place=location,motion=motion,feeling=feeling))
    return dict(doc,beats=beats)
