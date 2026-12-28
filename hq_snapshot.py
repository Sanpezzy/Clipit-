"""Publish only public listing fields. No credentials or applications in snapshots."""
import json
import re
import time
from urllib.parse import urlencode
from pathlib import Path

import opportunities as jobs


def snapshot():
    original = Path("original/public-scopes.json")
    previous = Path("previous.json")
    rows = json.loads(original.read_text()) if original.exists() else []
    links = [r["url"] for r in rows] or (json.loads(previous.read_text())["original"] if previous.exists() else [])
    if len(set(links)) != 15 or not all(re.fullmatch(r"https://www\.freelancer\.com/projects/[A-Za-z0-9_/-]+",u) for u in links):
        raise ValueError("Original cohort missing")
    stamp = int(time.time())
    data = jobs.fetch(jobs.SOURCES["Freelancer"][0])
    query = urlencode([("seo_urls[]",u.split("/projects/")[1]) for u in links])
    verified = {}
    try:
        results = jobs.fetch("https://www.freelancer.com/api/projects/0.1/projects/?"+query)["result"]["projects"]
        for project in results:
            url = "https://www.freelancer.com/projects/"+str(project.get("seo_url"))
            if url in links:
                verified[url] = str(project.get("status","unknown"))[:32]
                data["result"]["projects"].append(project)
    except (OSError,ValueError,KeyError,TypeError):
        pass
    projects = []
    for p in data["result"]["projects"]:
        if list(jobs.parse("Freelancer",{"result":{"projects":[p]}},stamp)):
            projects.append({k:p.get(k) for k in ("id","seo_url","title","status","time_submitted","type")} |
                            {"budget":{"minimum":p["budget"]["minimum"]},"currency":{"code":p["currency"]["code"]}})
    Path("snapshot.json").write_text(json.dumps(dict(original=links,verified=verified,checked=stamp,projects=list({p["id"]:p for p in projects}.values()))))


if __name__=="__main__":
    snapshot()
