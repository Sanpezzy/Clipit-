"""Resolve a narrated beat into reusable cast parts and stage elements."""
import re

PLACES = {
    "house": "window cottage porch",
    "kitchen": "kitchen stove table",
    "orchard": "orchard flood bell pear",
    "forest": "forest pine woods bank shore",
    "river": "ferryman ferry rail river boat lake canal",
}
COLORS = dict(blue=0x137cea, red=0xd32b34, green=0x15a685, yellow=0xf5bc30, purple=0x8837ca)
KIN = {"brother","sister","friend","sibling","cub"}
GUIDES = {"ferryman","boatman","keeper","sailor","ferrier"}


def plan(lines):
    lines[0] = lines[0][7:].strip()
    story = " ".join(lines).lower()
    def color(item, default):
        return next((v for k,v in COLORS.items() if k+" "+item in story),default)
    animals = list(dict.fromkeys(re.findall(r"\b(?:fox|bear|cat|rabbit)\b",story)))
    cast = dict(lead=animals[0] if animals else "rabbit",
                companion=animals[1] if len(animals)>1 else "rabbit",
                scarf=color("scarf",0x127eff),coat=color("coat",0xf29718))
    text = " ".join(lines)
    names = {w.lower() for w in re.findall(r"\b([A-Z][a-z]+) (?:and I|asked|said|vanished)", text)}
    named = dict(re.findall(r"\b(fox|bear|cat|rabbit) (?:named|called) ([a-z]+)",story))
    if cast["companion"] in named and cast["companion"]!=cast["lead"]:
        names.add(named[cast["companion"]])
    if len(animals)>1:
        names.add(animals[1])
    weather = "clear"
    location, previous = "forest", ["lead"]
    shots=[]
    for line in lines:
        if not line.strip():
            raise ValueError("Every World shot needs a line of narration.")
        words = set(re.findall("[a-z]+",line.lower()))
        location=next((k for k,v in PLACES.items() if words.intersection(v.split())),location)
        if words & GUIDES:
            location="river"
        if words & {"snow","snowfall","snowy","snowing"}:
            weather="snow"
        elif words & {"rain","storm","rainy","raining"}:
            weather="rain"
        elif words & {"clear","cleared","sunny"}:
            weather="clear"
        if "ghost" in previous and "called" in words:
            location="house"
        game=bool(words & {"ball","bounce","bounces","bounced"})
        actors=["lead"]
        action="run" if words & {"ran","running","raced"} else "look"
        if location=="house" and ("someone" in words or "ghost" in previous or "shadow" in words):
            actors,action=["ghost"],"call"
        elif words & GUIDES:
            actors,action=["lead","ferryman"],"cross"
        elif words & {"leaned","paid","rail"}:
            action="sacrifice"
        elif location=="orchard" and words & {"lantern","bell"}:
            actors,action=[],"sink"
        elif "vanished" in words or "rolled" in words:
            action="roll"
        elif "scarf" in words or (words & (KIN|names) and not words & {"name","missing"}):
            actors=["lead","companion"] if words & {"i","we","scarf",cast["lead"],named.get(cast["lead"])} else ["companion"]
            action="reveal" if "scarf" in words else "speak"
        elif game:
            action="bounce"
        elif "?" in line:
            actors=["companion"] if any("companion" in s["actors"] for s in shots) else previous or actors
            action="speak"
        if "played" in words and game:
            action="play"
        previous=actors
        shots.append(dict(style="world",text=line,setting=location,actors=actors,cast=cast,
                          action=action,emotion="scared" if action in ("call","roll","sacrifice") else "curious",
                          prop="ball" if game else "none",snow=weather=="snow",
                          weather=weather, trees=bool(words & {"pines","pine","trees","grove"}),
                          dusk=bool(words & {"sunset","dusk","twilight"})))
    return shots
