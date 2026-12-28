"""Read public worker snapshots and prepare private, unsent application drafts."""
import base64
import json
import re
import time

URL = "https://api.github.com/repos/Sanpezzy/Clipit-/contents/snapshot.json?ref=hq-public-feed"
PREFIX = "https://www.freelancer.com/projects/"
DRAFTS = {
    "WordPress-Tech": "I would start with a reader question, test the steps, then format a clear walkthrough with headings and internal links in WordPress. Which technology and reader level should the first post target?",
    "Engaging-Home": "I would build the homepage around one customer problem and one action, with two headline options and a mobile-friendly first section. What conversion matters most?",
    "Classic-Restaurant": "I would explore a classic wordmark and a compact emblem, then test legibility on menus and signage. What is the restaurant name and cuisine?",
    "SEO-Business": "I would map a business question to search intent, outline the article and support practical examples with sources. Which audience and market should it address?",
    "Bangla-Gaming": "I would cut around the strongest gameplay moment and time subtitles to the reaction. Can you supply a verified Bangla transcript and a preferred pacing reference?",
    "Market-Research": "I would map UK competitors and buyer segments for your SaaS product, compare B2B acquisition channels, and outline evidence and assumptions for the Innovator Founder business plan. Which customer interviews, traction data and financial projections are available?",
    "Content-Writing": "I would agree on a short style sample before drafting the full piece and checking facts and terminology. Which language and format do you need?",
    "Rename-PDFs": "I would create a dry-run mapping from the spreadsheet, flag missing or duplicate names and return a reversible rename log. Can you share redacted sample rows?",
    "International-SEO": "I would review regional search intent, indexing and language targeting, then prioritize changes against baseline performance. Which countries are first?",
    "Clean-Social": "I would trim pauses, balance dialogue levels and check captions against the voice track. Do you have a target length and a sample reel?",
    "Business-How": "I would turn one business task into numbered steps with a worked example and a final checklist. What should the reader accomplish?",
    "Behance-Portfolio": "I would organize each project around the brief, process and result, with consistent cover images and mobile crops. Which projects should lead?",
    "Corporate-Eco": "I would explore a restrained wordmark and a distinct symbol, checking both in monochrome and small sizes. Which brand assets must stay?",
    "Professional-Instagram": "I would plan the opening around the payoff, cut to the narrative beats and check text in Instagram safe areas. What action should viewers take?",
    "Reels-Editor": "I would sequence the home footage from a wide reveal to material details and a closing view, with clean vertical framing. Which spaces should stand out?",
}


def read(fetch):
    data = json.loads(base64.b64decode(fetch(URL)["content"]))
    if not 0 <= time.time()-data["checked"] <= 21600:
        raise ValueError("Worker snapshot expired")
    links = data["original"]
    if len(set(links)) != 15 or not all(u.startswith(PREFIX) and re.fullmatch('[A-Za-z0-9_/-]+',u[len(PREFIX):]) for u in links):
        raise ValueError("Invalid cohort")
    return data


def prepare(db,data):
    db.execute("CREATE TABLE IF NOT EXISTS hq_drafts(url TEXT PRIMARY KEY, checked INTEGER, reason TEXT, draft TEXT)")
    projects = {PREFIX+p["seo_url"]:p for p in data["projects"] if p.get("seo_url")}
    for url in data["original"]:
        p = projects.get(url)
        reason = "Current eligibility unverified"
        if p:
            if p["type"] != "fixed" or p["currency"]["code"] != "USD":
                reason = "Excluded by fixed-price USD rule"
            elif float(p["budget"]["minimum"]) >= 100000:
                reason = "Hold for review. Unusual advertised minimum of $100,000 or more"
            elif p["budget"].get("maximum") is not None and float(p["budget"]["maximum"]) < 50:
                reason = "Budget below minimum net"
            else:
                reason = "Verify $50 net after fees, no upfront spend and at least 3 days before bidding"
        elif data.get("verified",{}).get(url) in ("closed","frozen","cancelled","complete"):
            reason = "Listing unavailable"
        slug = url.split("/")[-1]
        draft = next((v for k,v in DRAFTS.items() if slug.startswith(k)), "")
        db.execute("INSERT OR REPLACE INTO hq_drafts VALUES(?,?,?,?)",(url,data["checked"],reason,draft))
    return {"result":{"projects":data["projects"]}}
