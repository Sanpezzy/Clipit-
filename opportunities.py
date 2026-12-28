"""Read public job feeds and prepare department work briefs. No bids or outbound messages."""
import hashlib
import os
import json
import math
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

SOURCES = {
    "Freelancer": ("https://www.freelancer.com/api/projects/0.1/projects/active/?limit=100", 1800),
    "Remotive": ("https://remotive.com/api/remote-jobs?limit=100", 21600),
}
DEPARTMENTS = {
    r"market research|competitor analysis|data anal": ("Research","sources, sample size and findings","research"),
    r"copywrit|content writ|blog writ|proofread": ("Copy desk","audience, word count and tone","copywriting"),
    r"\bseo\b|keyword research": ("Marketing","target market, search intent and metrics","seo"),
    r"web design|web develop|front.end|wordpress": ("Web","pages, browser support and acceptance tests","playwright"),
    r"graphic design|logo design|illustrat|motion graphics": ("Design","usage rights, concepts and export formats","design"),
    r"data entry|virtual assistant|spreadsheet": ("Operations","data access, accuracy checks and turnaround","spreadsheet"),
    r"video edit|short.form|reels? edit|youtube shorts|tiktok edit|podcast edit": ("Video","footage rights, cuts and delivery formats","video"),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS hq_checks(
 provider TEXT PRIMARY KEY, checked INTEGER, due INTEGER, error TEXT, matches INTEGER);
CREATE TABLE IF NOT EXISTS hq_leads(
 id TEXT PRIMARY KEY, provider TEXT, url TEXT UNIQUE, title TEXT, pay TEXT, brief TEXT,
 posted INTEGER, seen INTEGER, score INTEGER, stage TEXT DEFAULT 'review', task_id TEXT);
"""

def fetch(url):
    req = Request(url, headers={"Accept":"application/json", "User-Agent":"EmployeesHQ/1.0"})
    with urlopen(req, timeout=15) as response:
        raw = response.read(5_000_001)
        if len(raw)>5_000_000:
            raise ValueError("Feed too large")
        return json.loads(raw)


def clean(value):
    return " ".join(str(value or "").split())[:200]


def parse(provider, data, stamp):
    freelance = provider == "Freelancer"
    rows = data["result"]["projects"] if freelance else data["jobs"]
    if not isinstance(rows,list):
        raise ValueError("Unexpected feed")
    for row in rows:
        try:
            title = clean(row["title"])
            assignment = next((value for pattern,value in DEPARTMENTS.items() if re.search(pattern,title,re.I)),None)
            if not assignment:
                continue
            if freelance:
                if row.get("status")!="active" or row.get("selected_bids") or row.get("type") not in ("fixed","hourly"):
                    continue
                project = int(row["id"])
                url = f"https://www.freelancer.com/projects/{project}"
                slug = row.get("seo_url")
                if isinstance(slug,str) and re.fullmatch(r"[a-zA-Z0-9_/-]+",slug) and slug.strip("/"):
                    url = "https://www.freelancer.com/projects/"+slug.strip("/")
                posted = int(row["time_submitted"])
                currency = row["currency"]["code"]
                low = float(row["budget"]["minimum"])
                if not (math.isfinite(low) and low>0 and re.fullmatch("[A-Z]{3}",currency)):
                    continue
                pay = f"{currency} {low:g} minimum" + (" per hour" if row["type"]=="hourly" else " project budget")
                context = clean(row.get("preview_description"))
                key = str(project)
            else:
                url = row["url"]
                parts = urlsplit(url)
                if parts.scheme!="https" or parts.netloc not in ("remotive.com","www.remotive.com") or not parts.path.startswith("/remote-jobs/"):
                    continue
                posted = int(datetime.fromisoformat(row["publication_date"].replace("Z","+00:00")).astimezone(timezone.utc).timestamp())
                pay = clean(row.get("salary"))
                if not re.search(r"[1-9]",pay):
                    continue
                context = clean(row["company_name"])+" · "+clean(row.get("candidate_required_location"))
                key = str(row["id"])
            if re.search(r"unpaid|no pay\b|free trial|commission.only|pay to apply|volunteer",f"{title} {pay} {context}",re.I):
                continue
            if not stamp-14*86400 <= posted <= stamp:
                continue
            department,scope,term = assignment
            score = (15 if freelance else 0) + 14-(stamp-posted)//86400
            brief = f"{department} · {context}\nConfirm eligibility, payment and deadline. Plan for {scope}. Agree on revisions before accepting."
            identifier = hashlib.sha256(f"{provider}/{key}".encode()).hexdigest()[:32]
            yield (identifier,provider,url,title,pay,brief,posted,stamp,score)
        except (TypeError,KeyError,AttributeError,ValueError,OverflowError,OSError):
            continue


def scan(connect, reader=fetch, clock=time.time):
    for provider,(url,interval) in SOURCES.items():
        stamp = int(clock())
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute("SELECT due FROM hq_checks WHERE provider=?", (provider,)).fetchone()
            if previous and previous[0]>stamp:
                continue
            db.execute("""INSERT INTO hq_checks(provider,due) VALUES(?,?)
                       ON CONFLICT(provider) DO UPDATE SET due=excluded.due""", (provider,stamp+interval))
        try:
            if provider=="Freelancer" and reader is fetch and not os.getenv("GITHUB_ACTIONS"):
                import hq_bridge
                try:
                    snapshot = hq_bridge.read(reader)
                    with connect() as db:
                        feed = hq_bridge.prepare(db,snapshot)
                    stamp = snapshot["checked"]
                except (OSError, ValueError, KeyError, TypeError):
                    feed = reader(url)
            else:
                feed = reader(url)
            matches = list(parse(provider,feed,stamp))
        except (OSError,ValueError,KeyError,TypeError) as error:
            message = "Source unavailable. Check network access." if isinstance(error,OSError) else "Unexpected feed format."
            with connect() as db:
                db.execute("UPDATE hq_checks SET checked=?,error=?,matches=NULL WHERE provider=?", (stamp,message,provider))
            continue
        with connect() as db:
            db.executemany("""INSERT INTO hq_leads(id,provider,url,title,pay,brief,posted,seen,score)
                VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                url=excluded.url,title=excluded.title,pay=excluded.pay,brief=excluded.brief,
                posted=excluded.posted,seen=excluded.seen,score=excluded.score""",matches)
            db.execute("UPDATE hq_checks SET checked=?,error='',matches=? WHERE provider=?",(stamp,len(matches),provider))


    from hq_shift import assign
    with connect() as db:
        assign(db, int(clock()))


def worker(connect):
    while True:
        scan(connect)
        time.sleep(60)


def overview(db):
    checks = [dict(row) for row in db.execute("SELECT * FROM hq_checks ORDER BY provider")]
    leads = [dict(row) for row in db.execute("""SELECT l.* FROM hq_leads l JOIN hq_checks c USING(provider)
        WHERE l.stage='review' AND l.seen=c.checked AND c.error='' AND c.due>?
        ORDER BY l.score DESC,l.posted DESC LIMIT 20""",(int(time.time()),))]
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='hq_scopes'").fetchone():
        for lead in leads:
            scope = db.execute("SELECT department,plan FROM hq_scopes WHERE lead=?", (lead["id"],)).fetchone()
            if scope:
                lead.update(department=scope[0],plan=scope[1])
    drafts = []
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='hq_drafts'").fetchone():
        drafts = [dict(r) for r in db.execute("SELECT * FROM hq_drafts ORDER BY reason DESC")]
        for draft in drafts:
            if draft["checked"] < time.time()-21600:
                draft["reason"]="Expired. Refresh before applying."
    return {"checks":checks, "leads":leads, "drafts":drafts}


def decide(db, identifier, choice, add_record):
    db.execute("BEGIN IMMEDIATE")
    row = next((lead for lead in overview(db)["leads"] if lead["id"]==identifier),None)
    if not row or choice not in ("dismiss","shortlist"):
        raise ValueError("Refresh HQ and choose an available listing.")
    task_id = None
    if choice=="shortlist":
        payload = {k:row[k] for k in ("provider","title","pay","url","brief")}
        payload["plan"] = row.get("plan","")
        import hq_work
        for pattern,(department,scope,term) in DEPARTMENTS.items():
            if re.search(pattern,row["title"],re.I):
                payload["sources"]=hq_work.search(term,limit=3)["items"]
                break
        task = add_record("tasks",dict(kind="review_paid_brief",payload=json.dumps(payload),
                          status="queued", updated_at=datetime.now(timezone.utc).isoformat()),db)
        task_id = task["id"]
    db.execute("UPDATE hq_leads SET stage=?,task_id=? WHERE id=?", (choice,task_id,identifier))
    return {"task_id":task_id}
