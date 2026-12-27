"""Department-independent employee assignments. The catalog is data, never code."""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from functools import lru_cache
from urllib.parse import quote

import humanizer
import motion_export

ROLES = {"hq_research":"Research", "hq_copy":"Copy desk", "hq_quote":"Finance",
         "hq_audit":"Operations", "hq_motion":"Design"}


def now():
    return datetime.now(timezone.utc).isoformat()


@lru_cache(maxsize=1)
def library():
    rows=json.loads(Path(__file__).with_name("hq_catalog.json").read_text())
    entries=[]
    for name,revision,group,paths in rows:
        base=f"https://github.com/{name}"
        entries.append((name,"",base+"/tree/"+revision))
        for path in paths:
            entries.append((name,path,base+"/blob/"+revision+"/"+quote(path)))
    return entries


def search(query, offset=0, limit=15):
    terms = re.findall(r"[a-z0-9]+",query.lower())
    rows = []
    for name,path,url in library():
        text=(name+" "+path).lower()
        if all(term in text for term in terms):
            rows.append({"name":name,"skill":path,"url":url})
    return dict(count=len(rows),items=rows[offset:offset+limit])


def finance(text):
    parts = text.split(",")
    if len(parts)!=3 or not all(re.fullmatch(r"\d{1,7}(?:\.\d{1,2})?",p.strip()) for p in parts):
        raise ValueError("Enter price, costs and fees in USD, separated by commas.")
    from decimal import Decimal
    price,cost,fees=[Decimal(p.strip()) for p in parts]
    net=price-cost-fees
    margin=f"{100*net/price:.1f}%" if price else "undefined at zero price"
    return f"Estimate only. Net ${net:,.2f} · Margin {margin} · Break-even ${cost+fees:,.2f}."


def submit(db, data, add):
    kind=data.get("kind")
    if not isinstance(kind,str) or kind not in ROLES:
        raise ValueError("Choose an available employee.")
    text=data.get("brief","")
    if not isinstance(text,str) or len(text)>2000:
        raise ValueError("Provide up to 2,000 characters.")
    text=text.strip()
    if kind=="hq_quote":
        finance(text)
    elif kind=="hq_audit":
        text="Workspace review"
    elif not text:
        raise ValueError("Enter a work brief.")
    if kind=="hq_motion" and (len(text)>72 or not motion_export.ready()):
        raise ValueError("Design requires HyperFrames and a title of up to 72 characters.")
    payload=json.dumps(dict(title=text[:65],brief=text),ensure_ascii=False)
    db.execute("BEGIN IMMEDIATE")
    existing=db.execute("SELECT id FROM tasks WHERE kind=? AND payload=? AND status IN ('running','queued')",
                        (kind,payload)).fetchone()
    if existing:
        return existing[0]
    return add("tasks",dict(kind=kind,payload=payload,status="queued",updated_at=now()),db)["id"]


def audit(db):
    groups=db.execute("SELECT status,count(*) FROM tasks WHERE kind!='hq_audit' GROUP BY status").fetchall()
    return " · ".join(f"{row[1]} {row[0]}" for row in groups) or "No assignments recorded yet."


def execute(job,connect,directory,probe):
    text=json.loads(job["payload"])["brief"]
    kind=job["kind"]
    if kind=="hq_research":
        matches=search(text,limit=8)
        return dict(note=f"{matches['count']} matching resources",sources=matches["items"])
    if kind=="hq_copy":
        draft="\n".join(humanizer.edit_line(line) for line in text.splitlines())
        if re.search(r"\b(guaranteed|best|only|fastest)\b|\d+%",draft,re.I):
            draft+="\nReview the claim against supporting evidence before distribution."
        return dict(note=draft)
    if kind=="hq_quote":
        return dict(note=finance(text))
    if kind=="hq_audit":
        with connect() as db:
            return dict(note=audit(db))
    if kind=="hq_motion":
        return motion_export.render(text,directory/"design"/(job["id"]+".mp4"),probe)
    raise ValueError("Unknown employee.")


def process(connect,directory,probe):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT * FROM tasks WHERE status='queued' AND kind GLOB 'hq_*' ORDER BY rowid LIMIT 1").fetchone()
        if not row:
            return False
        db.execute("UPDATE tasks SET status='running',updated_at=? WHERE id=?",(now(),row["id"]))
    try:
        result=execute(row,connect,directory,probe)
        status,error="completed",""
    except Exception as exc:
        result,status,error={},"failed",str(exc)[:400] if isinstance(exc,ValueError) else "Execution failed ("+type(exc).__name__+")"
    with connect() as db:
        db.execute("UPDATE tasks SET status=?,error=?,result=?,updated_at=? WHERE id=?",
                   (status,error,json.dumps(result),now(),row["id"]))
    return True


def worker(connect,directory,probe):
    with connect() as db:
        db.execute("UPDATE tasks SET status='queued' WHERE kind GLOB 'hq_*' AND status='running'")
    while True:
        if not process(connect,directory,probe):
            time.sleep(2)
