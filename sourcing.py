"""Bounded direct-media imports, repeat detection and editorial ranking."""
from bisect import bisect_left
import hashlib
import http.client
import ipaddress
import json
import re
import socket
import streams
import time
from urllib.parse import urlsplit
from urllib.request import getproxies
from difflib import SequenceMatcher


def download(url, target, limit):
    link = streams.canonical(url)
    if link:
        return streams.capture(link, target, limit)
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.port not in (443,None)
            or parsed.username is not None or len(url)>4096 or '%' in parsed.hostname):
        raise ValueError("Use a public HTTPS link to a video file.")
    conn = http.client.HTTPSConnection(parsed.hostname, timeout=20)
    try:
        proxy = urlsplit(getproxies().get("https",""))
        # A managed proxy can be the only resolver. Only trust known media
        # hosts in this mode, since the proxy determines the destination IP.
        if proxy.scheme == 'http' and parsed.hostname in {
                'raw.githubusercontent.com','storage.googleapis.com','videos.pexels.com',
                'upload.wikimedia.org','interactive-examples.mdn.mozilla.net'}:
            conn = http.client.HTTPSConnection(proxy.hostname,proxy.port or 80,timeout=20)
            conn.set_tunnel(parsed.hostname,443)
        else:
            addresses = [ipaddress.ip_address(row[4][0]) for row in socket.getaddrinfo(
                parsed.hostname,443,type=socket.SOCK_STREAM)]
            if not addresses or any(not ip.is_global or ip.is_multicast for ip in addresses):
                raise ValueError("Video host must be public.")
            # Connect to the validated IP, retaining the original TLS name and Host.
            conn._create_connection = lambda addr,*args,**kwargs: socket.create_connection(
                (str(addresses[0]),443),timeout=20)
        path = (parsed.path or "/") + ("?"+parsed.query if parsed.query else "")
        conn.request("GET",path,headers={"Accept":"video/mp4,application/octet-stream"})
        with conn.getresponse() as response:
            if response.status != 200 or response.headers.get_content_type() not in (
                    "video/mp4","application/octet-stream"):
                raise ValueError("Direct MP4 required. Web pages and redirects aren't supported.")
            if int(response.getheader('Content-Length','0'))>limit:
                raise ValueError("Video exceeds 500 MB.")
            deadline=time.monotonic()+180
            with target.open('wb') as dest:
                while chunk:=response.read1(256*1024):
                    if dest.tell()+len(chunk)>limit or time.monotonic()>deadline:
                        raise ValueError("Video exceeds 500 MB or download time limit.")
                    dest.write(chunk)
    except (OSError,http.client.HTTPException,UnicodeError) as exc:
        raise ValueError("Unable to download the direct HTTPS video.") from exc
    finally:
        conn.close()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def words(text):
    return re.findall(r'\w+',text.casefold())


def similar(left,right):
    a,b=words(left),words(right)
    if not a or not b:
        return False
    if a==b:
        return True
    if min(len(a),len(b))<8:
        return False
    matcher=SequenceMatcher(None,a,b,autojunk=False)
    return matcher.quick_ratio()>=.86 and matcher.ratio()>=.86


def unique_story(db,script):
    for row in db.execute("SELECT metadata FROM media_assets WHERE metadata LIKE '%\"script\"%'"):
        if similar(script,json.loads(row[0]).get('script','')):
            raise ValueError("This script matches a previous original. Write a different story.")


def dialogue_bounds(window, start, end, beat):
    # Claude Shorts sentence snapping, constrained inward to preserve disjoint cuts.
    stops = [i for i,w in enumerate(window) if w['text'].rstrip().endswith(('.', '?', '!'))]
    if not stops:
        return start, end
    # ClipsAI gap depth with lexical similarity instead of neural embeddings.
    sentences = []
    first = 0
    for i in stops + [len(window)-1]:
        if i >= first:
            sentences.append(set(words(' '.join(w['text'] for w in window[first:i+1]))))
        first = i+1
    gaps = [len(a & b)/max(1,len(a | b)) for a,b in zip(sentences,sentences[1:])]
    def depth(i):
        left = right = i
        while left and gaps[left-1] >= gaps[left]:
            left -= 1
        while right+1 < len(gaps) and gaps[right+1] >= gaps[right]:
            right += 1
        return (gaps[left]+gaps[right])/2 - gaps[i]
    # Allow a longer lead-in trim when the first spoken word looks mid-sentence.
    trim = 4 if window[0]["text"].lstrip()[:1].islower() and end-start >= 15 else 1.5
    choices = [j for j,i in enumerate(stops) if i+1 < len(window)
               and window[i+1]['start'] <= min(start+trim,beat)]
    if choices:
        start = window[stops[max(choices,key=depth)]+1]['start']
    for i in reversed(stops):
        finish = window[i].get('end',window[i]['start'])
        if max(beat+.1,end-3) <= finish <= end:
            following = window[i+1]['start'] if i+1<len(window) else end
            end = min(end,finish+.3,max(following,finish))
            break
    return start, end


def rank(moments,segments,duration,variant="base"):
    """Rank peaks and spoken hooks, then suppress intersecting time windows."""
    segments=sorted(segments,key=lambda w:w["start"])
    timestamps=[w["start"] for w in segments]
    peaks={m["seconds"]:m["score"] for m in moments}
    hook=re.compile(r"\?|\b(why|how|never|secret|imagine|wait|first|nobody)\b",re.I)
    # Quiet interviews can have compelling speech without scene cuts.
    for w in segments:
        if hook.search(w["text"]):
            peaks.setdefault(w["start"],0)
    if not peaks and segments:
        for w in segments[::50]:
            peaks[w["start"]]=0
    candidates=[]
    for beat,activity in peaks.items():
        span,lead={"hook":(30,3),"story":(40,15)}.get(variant,(30,10))
        start=max(0,min(beat-lead,duration-span))
        end=min(duration,start+span)
        window=segments[bisect_left(timestamps,start):bisect_left(timestamps,end)]
        if end-start >= 10:
            start,end=dialogue_bounds(window,start,end,beat)
        text=' '.join(w['text'] for w in window if w['start']>=start and w.get('end',w['start'])<=end)
        count=len(words(text))
        if count<min(6,max(1,int(duration/3))):
            continue
        score=round(60*activity+25*min(1,count/55)+15*bool(hook.search(text[:140])))
        candidates.append((score,start,end,beat,text))
    chosen=[]
    for item in sorted(candidates,key=lambda x:-x[0]):
        if any(item[1]<old[2] and item[2]>old[1] for old in chosen):
            continue
        if any(similar(item[4],old[4]) for old in chosen):
            continue
        chosen.append(item)
    return chosen


def unique_file(db,checksum):
    if db.execute("SELECT 1 FROM media_assets WHERE json_extract(metadata,'$.sha256')=?", (checksum,)).fetchone():
        raise ValueError("This exact video is already in your library.")


def overlaps(db,source,start,end):
    return db.execute("""SELECT 1 FROM clips WHERE source_path=?
        AND start_seconds < ? AND end_seconds > ?""",(str(source),end,start)).fetchone()
