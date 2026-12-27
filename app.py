"""CLIPIT LIVE local-first application server (Python standard library only)."""
from __future__ import annotations

import json
import hmac
import ipaddress
import xml.etree.ElementTree as ET
import hashlib
import mimetypes
import media_review
import humanizer
import creator_tools
import library
import learning
import insights
import seo
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import socket
from urllib.error import HTTPError, URLError
from urllib.request import urlopen, Request, build_opener, HTTPRedirectHandler
from functools import lru_cache
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import originals
import nightmare
import pip_stage
import story_engine
import sourcing
import editing
import publishing
import supervisor
import opportunities
import hq_clock
import hq_work

MANAGER = None
from youtube_connection import YouTubeConnection

youtube_connection = YouTubeConnection()

ROOT = Path(__file__).resolve().parent
RUNTIME_DIR=ROOT/".runtime"
if RUNTIME_DIR.is_dir() and str(RUNTIME_DIR) not in sys.path:
    sys.path.insert(0,str(RUNTIME_DIR))
DATA_DIR = Path(os.environ.get("CLIPIT_DATA_DIR", ROOT / "data")).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "clipit.sqlite3"
MAX_UPLOAD = 500 * 1024 * 1024
MAX_BODY = 1024 * 1024
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, url TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'manual', authorized INTEGER NOT NULL DEFAULT 0, notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS discoveries(id TEXT PRIMARY KEY, source_id TEXT NOT NULL, external_id TEXT NOT NULL, title TEXT NOT NULL, url TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '', published_at TEXT NOT NULL DEFAULT '', rights_status TEXT NOT NULL DEFAULT 'review_required', discovered_at TEXT NOT NULL, FOREIGN KEY(source_id) REFERENCES sources(id) ON DELETE CASCADE, UNIQUE(source_id,external_id));
CREATE TABLE IF NOT EXISTS source_permissions(id TEXT PRIMARY KEY, source_id TEXT NOT NULL, creator TEXT NOT NULL, permission_type TEXT NOT NULL CHECK(permission_type IN ('clipping_allowed','campaign','unknown','restricted')), evidence_url TEXT NOT NULL DEFAULT '', evidence_text TEXT NOT NULL DEFAULT '', captured_at TEXT NOT NULL, expires_at TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')), created_at TEXT NOT NULL, decided_at TEXT NOT NULL DEFAULT '', FOREIGN KEY(source_id) REFERENCES sources(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS campaigns(id TEXT PRIMARY KEY, name TEXT NOT NULL, platform TEXT NOT NULL DEFAULT '', creator TEXT NOT NULL DEFAULT '', source_id TEXT, status TEXT NOT NULL DEFAULT 'discovered', terms TEXT NOT NULL DEFAULT '', external_id TEXT NOT NULL DEFAULT '', campaign_url TEXT NOT NULL DEFAULT '', rules_url TEXT NOT NULL DEFAULT '', rules_json TEXT NOT NULL DEFAULT '{}', rate_cents INTEGER, rate_basis TEXT NOT NULL DEFAULT '', max_budget_cents INTEGER, minimum_payout_cents INTEGER, required_views INTEGER, submission_conditions TEXT NOT NULL DEFAULT '', deadline_at TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, FOREIGN KEY(source_id) REFERENCES sources(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS clips(id TEXT PRIMARY KEY, title TEXT NOT NULL, source_name TEXT NOT NULL DEFAULT '', source_path TEXT NOT NULL, output_path TEXT NOT NULL DEFAULT '', start_seconds REAL NOT NULL, end_seconds REAL NOT NULL, moment_seconds REAL NOT NULL, caption TEXT NOT NULL DEFAULT '', campaign_id TEXT, status TEXT NOT NULL DEFAULT 'needs_review', quality TEXT NOT NULL DEFAULT 'pending', error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, FOREIGN KEY(campaign_id) REFERENCES campaigns(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS ledger(id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('revenue','expense','fee','payout')), amount_cents INTEGER, currency TEXT NOT NULL DEFAULT 'USD', campaign_id TEXT, reference TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'recorded', record_type TEXT NOT NULL DEFAULT 'legacy', verification TEXT NOT NULL DEFAULT 'unverified', evidence_url TEXT NOT NULL DEFAULT '', occurred_at TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, FOREIGN KEY(campaign_id) REFERENCES campaigns(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL DEFAULT '{}', result TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'queued', error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS media_assets(asset_id TEXT PRIMARY KEY, metadata TEXT NOT NULL, validation_status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS media_moments(id TEXT PRIMARY KEY, asset_id TEXT NOT NULL, seconds REAL NOT NULL, score REAL NOT NULL, signals TEXT NOT NULL, method TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS media_transcripts(asset_id TEXT PRIMARY KEY, language TEXT NOT NULL, model TEXT NOT NULL, transcript TEXT NOT NULL, segments TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY, kind TEXT NOT NULL, target_id TEXT NOT NULL DEFAULT '', details TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL, decided_at TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS permissions(id TEXT PRIMARY KEY, source_id TEXT, asset_id TEXT, rights_basis TEXT NOT NULL, scope TEXT NOT NULL, evidence_url TEXT NOT NULL DEFAULT '', expires_at TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL, decided_at TEXT NOT NULL DEFAULT '', FOREIGN KEY(source_id) REFERENCES sources(id) ON DELETE CASCADE, CHECK(source_id IS NOT NULL OR asset_id IS NOT NULL));
CREATE TABLE IF NOT EXISTS submissions(id TEXT PRIMARY KEY, clip_id TEXT NOT NULL, campaign_id TEXT, platform TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'prepared', evidence_url TEXT NOT NULL DEFAULT '', confirmation_note TEXT NOT NULL DEFAULT '', views_count INTEGER, views_evidence_url TEXT NOT NULL DEFAULT '', estimated_payout_cents INTEGER, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, FOREIGN KEY(clip_id) REFERENCES clips(id) ON DELETE CASCADE, FOREIGN KEY(campaign_id) REFERENCES campaigns(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS distribution_requests(
    id TEXT PRIMARY KEY,
    clip_id TEXT NOT NULL REFERENCES clips(id) ON DELETE CASCADE,
    permission_id TEXT NOT NULL REFERENCES permissions(id) ON DELETE RESTRICT,
    platform TEXT NOT NULL,
    scheduled_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    cancelled_at TEXT,
    UNIQUE(clip_id, platform)
);
CREATE TABLE IF NOT EXISTS dispatches(
    request_id TEXT PRIMARY KEY REFERENCES distribution_requests(id) ON DELETE CASCADE,
    target TEXT NOT NULL, state TEXT NOT NULL, receipt TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS ranked_cuts(clip_id TEXT PRIMARY KEY REFERENCES clips(id) ON DELETE CASCADE, score INTEGER, spoken TEXT);
CREATE TABLE IF NOT EXISTS hq_policy(id INTEGER PRIMARY KEY CHECK(id=1), auto_edit INTEGER NOT NULL);
INSERT OR IGNORE INTO hq_policy VALUES(1,0);
CREATE TABLE IF NOT EXISTS auto_edits(
    permission_id TEXT PRIMARY KEY REFERENCES permissions(id),
    clip_id TEXT UNIQUE REFERENCES clips(id)
);
CREATE TABLE IF NOT EXISTS reconciliations(id TEXT PRIMARY KEY, payout_id TEXT NOT NULL UNIQUE, campaign_id TEXT, expected_cents INTEGER, received_cents INTEGER, difference_cents INTEGER, status TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, FOREIGN KEY(payout_id) REFERENCES ledger(id) ON DELETE CASCADE, FOREIGN KEY(campaign_id) REFERENCES campaigns(id) ON DELETE SET NULL);
"""

class SourceAdapter:
    """Extension point for future source providers; adapters must expose truthful connection state."""
    kind="unknown"
    label="Unknown source"
    configured=False
    supports_discovery=False
    def discover(self, query):
        raise NotImplementedError

class ManualAdapter(SourceAdapter):
    kind="manual"; label="Manual records"; configured=True
    def discover(self, query):
        return []

SOURCE_ADAPTERS={}
def register_source_adapter(adapter):
    if not isinstance(adapter,SourceAdapter) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}",adapter.kind):
        raise ValueError("Adapter must be a SourceAdapter with a safe kind identifier")
    SOURCE_ADAPTERS[adapter.kind]=adapter

register_source_adapter(ManualAdapter())
for _kind,_label in (("youtube","YouTube"),("twitch","Twitch"),("kick","Kick")):
    _adapter=SourceAdapter(); _adapter.kind=_kind; _adapter.label=_label
    register_source_adapter(_adapter)

class RSSAdapter(SourceAdapter):
    kind="rss"; label="RSS / YouTube channel feeds"; configured=True; supports_discovery=True
    def discover(self, url):
        validate_public_feed_url(url)
        request=Request(url,headers={"User-Agent":"CLIPIT-LIVE/1.0 (+read-only RSS discovery)","Accept":"application/rss+xml, application/atom+xml, application/xml, text/xml"})
        with build_opener(PublicFeedRedirect()).open(request,timeout=12) as response:
            if response.status!=200: raise ValueError(f"Feed returned HTTP {response.status}")
            data=response.read(2*1024*1024+1)
        if len(data)>2*1024*1024: raise ValueError("Feed exceeds the 2 MB limit")
        return parse_feed(data)

def parse_feed(data):
    """Parse RSS/Atom metadata only; never follow enclosure/media URLs."""
    root=ET.fromstring(data)
    def local(tag): return tag.rsplit("}",1)[-1].lower()
    rows=[]
    for entry in root.iter():
        if local(entry.tag) not in {"item","entry"}: continue
        fields={}
        for child in entry:
            key=local(child.tag)
            if key=="link":
                href=child.attrib.get("href","")
                rel=child.attrib.get("rel","")
                if href and rel not in {"enclosure","media"}: fields.setdefault("url",href)
                elif (child.text or "").strip(): fields.setdefault("url",child.text.strip())
            elif key in {"guid","id","title","description","summary","published","pubdate","date","encoded"}:
                fields.setdefault(key,("".join(child.itertext())).strip())
        url=fields.get("url","")
        if not valid_web_url(url,{"https"}): continue
        external_id=fields.get("guid") or fields.get("id") or url
        title=fields.get("title","")[:500]
        if not title: continue
        summary=re.sub(r"<[^>]*>"," ",fields.get("description") or fields.get("summary") or fields.get("encoded") or "")
        rows.append({"external_id":external_id[:1000],"title":title,"url":url[:2000],"summary":" ".join(summary.split())[:4000],"published_at":fields.get("published") or fields.get("pubdate") or fields.get("date") or ""})
    return rows[:100]

SOURCE_ADAPTERS["rss"]=RSSAdapter()

def validate_public_feed_url(url):
    parsed=urlparse(url)
    if not valid_web_url(url,{"https"}) or not parsed.hostname:
        raise ValueError("Discovery feeds must use HTTPS")
    import socket
    try: addresses={ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(parsed.hostname,None)}
    except OSError as exc: raise ValueError("Feed hostname could not be resolved") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("Feed hostname must resolve only to public IP addresses")

class PublicFeedRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        validate_public_feed_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

@lru_cache(maxsize=2)
def media_binary(name):
    """Find system tools first, then free locally installed Python bundles."""
    if name not in {"ffmpeg","ffprobe"}: return None
    system=shutil.which(name)
    if system: return system
    try:
        from static_ffmpeg.run import get_or_fetch_platform_executables_else_raise
        ffmpeg,ffprobe=get_or_fetch_platform_executables_else_raise()
        candidate=ffmpeg if name=="ffmpeg" else ffprobe
        if Path(candidate).is_file() and os.access(candidate,os.X_OK): return candidate
    except (ImportError,OSError,RuntimeError):
        pass
    if name=="ffmpeg":
        try:
            import imageio_ffmpeg
            candidate=imageio_ffmpeg.get_ffmpeg_exe()
            if Path(candidate).is_file() and os.access(candidate,os.X_OK): return candidate
        except (ImportError,OSError,RuntimeError):
            pass
    return None

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def webvtt_timestamp(seconds):
    millis=max(0,int(float(seconds)*1000)); hours=millis//3600000; minutes=(millis%3600000)//60000; secs=(millis%60000)//1000; remainder=millis%1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{remainder:03d}"

def webvtt_escape(text):
    return " ".join(str(text).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("-->","—>").splitlines())

def valid_web_url(value, schemes):
    parsed=urlparse(str(value or ""))
    try: parsed.port
    except ValueError: return False
    return parsed.scheme in schemes and bool(parsed.hostname) and not parsed.username and not parsed.password

def https_evidence(value):
    return valid_web_url(value,{"https"})

def validate_expiry(value):
    value=str(value or "")
    if value:
        try: parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
        except ValueError: raise ValueError("expires_at must be an ISO 8601 date and time")
        if parsed.tzinfo is None: raise ValueError("expires_at must include a timezone")
    return value

def permission_is_active(row):
    if not row or row["status"]!="approved": return False
    expiry=row["expires_at"]
    if not expiry: return True
    try: return datetime.fromisoformat(expiry.replace("Z","+00:00")) > datetime.now(timezone.utc)
    except (ValueError, TypeError): return False

SOURCE_PERMISSION_TYPES={"clipping_allowed","campaign","unknown","restricted"}
def source_permission_valid(permission):
    if not permission or permission.get("status")!="approved": return False
    if permission.get("permission_type") not in {"clipping_allowed","campaign"}: return False
    if not (permission.get("evidence_url") or permission.get("evidence_text"," ").strip()): return False
    expiry=permission.get("expires_at","")
    if not expiry: return True
    try: return datetime.fromisoformat(expiry.replace("Z","+00:00"))>datetime.now(timezone.utc)
    except (ValueError,TypeError): return False

def latest_source_permission(db,source_id):
    return rowdict(db.execute("SELECT * FROM source_permissions WHERE source_id=? ORDER BY captured_at DESC,created_at DESC,id DESC LIMIT 1",(source_id,)).fetchone())

def calculate_opportunity_score(expected_earnings_cents,production_cost_cents,campaign_reliability,rights_risk,production_hours):
    """Return an auditable expected net-profit-per-hour score, with cents as the currency unit."""
    try:
        gross=int(expected_earnings_cents); cost=int(production_cost_cents)
        reliability=float(campaign_reliability); risk=float(rights_risk); hours=float(production_hours)
    except (TypeError,ValueError,OverflowError) as exc: raise ValueError("Score inputs must be numeric; earnings and costs use integer cents") from exc
    if gross<0 or cost<0: raise ValueError("Expected earnings and production cost cannot be negative")
    if not (0<=reliability<=1) or not (0<=risk<=1): raise ValueError("Campaign reliability and rights risk must be from 0 to 1")
    if not (0<hours<=10000): raise ValueError("Production hours must be greater than 0 and at most 10000")
    collectible=round(gross*reliability)
    risk_adjusted=round(collectible*(1-risk))
    net=risk_adjusted-cost
    return {"inputs":{"expected_earnings_cents":gross,"production_cost_cents":cost,"campaign_reliability":reliability,"rights_risk":risk,"production_hours":hours},"expected_collectible_earnings_cents":collectible,"risk_adjusted_earnings_cents":risk_adjusted,"expected_net_profit_cents":net,"profit_per_production_hour_cents":round(net/hours,2),"score_formula":"(expected_earnings_cents × campaign_reliability × (1 - rights_risk) - production_cost_cents) / production_hours"}

CAMPAIGN_RATE_BASES={"flat","per_view","per_1000_views"}
CAMPAIGN_EXCEPTION_CODES={"budget_exceeded"}

def campaign_rules_digest(campaign):
    raw=campaign.get("rules_json") or "{}"
    try: rules=json.loads(raw) if isinstance(raw,str) else raw
    except (TypeError,json.JSONDecodeError): rules=None
    payload=json.dumps({"rules":rules,"url":campaign.get("rules_url","")},sort_keys=True,separators=(",",":"))
    return hashlib.sha256(payload.encode()).hexdigest()

def campaign_contract_digest(campaign):
    fields=("name","platform","creator","source_id","external_id","campaign_url","rules_url","rules_json","rate_cents","rate_basis","max_budget_cents","minimum_payout_cents","required_views","submission_conditions","deadline_at")
    payload={field:campaign.get(field) for field in fields}
    return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()

def campaign_payout_estimate(campaign, views):
    rate=campaign.get("rate_cents")
    basis=campaign.get("rate_basis")
    if rate is None: return None
    if basis=="flat": return rate
    if views is None: return None
    if basis=="per_view": return rate*views
    if basis=="per_1000_views": return rate*((views+999)//1000)
    return None

def campaign_eligibility(campaign, db=None):
    """Evaluate only recorded facts. Missing facts remain unknown and block acceptance."""
    owns_db=db is None
    connection=connect() if owns_db else db
    reasons=[]; unknown=[]; ineligible=[]
    def add_unknown(code,message,field=None):
        item={"code":code,"message":message}
        if field: item["field"]=field
        reasons.append(item); unknown.append(item)
    def add_ineligible(code,message):
        item={"code":code,"message":message}; reasons.append(item); ineligible.append(item)
    required=(
        ("platform","Platform is unknown"),("creator","Creator or organization is unknown"),
        ("source_id","Authorized source association is unknown"),
        ("rate_cents","Rate is unknown"),("rate_basis","Rate basis is unknown"),
        ("max_budget_cents","Maximum budget is unknown"),("minimum_payout_cents","Minimum payout is unknown"),
        ("required_views","Required views are unknown"),("submission_conditions","Submission conditions are unknown"),
        ("deadline_at","Campaign deadline is unknown"),
    )
    for field,message in required:
        if campaign.get(field) in (None,""): add_unknown("unknown_"+field,message,field)
    if not campaign.get("campaign_url") and not campaign.get("external_id"):
        add_unknown("unknown_campaign_reference","Campaign URL or source campaign ID is unknown","campaign_url")
    try: rules=json.loads(campaign.get("rules_json") or "{}")
    except (TypeError,json.JSONDecodeError): rules={}
    if not isinstance(rules,dict) or not rules:
        add_unknown("unknown_campaign_rules","Structured campaign rules are unknown","rules_json")
    else:
        approved=db.execute("SELECT details FROM approvals WHERE kind='campaign_rules' AND target_id=? AND status='approved' ORDER BY decided_at DESC,created_at DESC",(campaign["id"],)).fetchall()
        digest=campaign_rules_digest(campaign)
        verified=False
        for row in approved:
            try: details=json.loads(row["details"] or "{}")
            except json.JSONDecodeError: continue
            if isinstance(details,dict) and details.get("rules_digest")==digest: verified=True; break
        if not campaign.get("rules_url") or not verified:
            add_unknown("unknown_campaign_rules_verification","Campaign rules have not been approved against their HTTPS evidence","rules_url")
    if campaign.get("rate_basis") and campaign["rate_basis"] not in CAMPAIGN_RATE_BASES:
        add_ineligible("invalid_rate_basis","Rate basis is unsupported")
    if campaign.get("source_id"):
        source=rowdict(db.execute("SELECT * FROM sources WHERE id=?",(campaign["source_id"],)).fetchone())
        if not source:
            add_ineligible("source_missing","Associated source does not exist")
        else:
            permissions=[rowdict(row) for row in db.execute("SELECT * FROM permissions WHERE source_id=? ORDER BY created_at DESC,id DESC",(source["id"],)).fetchall()]
            active=next((permission for permission in permissions if permission_is_active(permission)),None)
            if not active:
                latest=permissions[0] if permissions else None
                if not latest or latest["status"]=="pending":
                    add_unknown("unknown_source_rights","Source rights are not approved","source_id")
                elif latest["status"]=="approved":
                    add_ineligible("source_rights_expired","Source rights approval has expired")
                else:
                    add_ineligible("source_rights_denied","Source rights are not approved")
            elif not active["scope"].strip() or not https_evidence(active["evidence_url"]):
                add_ineligible("source_rights_incomplete","Source approval lacks a documented scope or HTTPS evidence")
    if campaign.get("deadline_at"):
        try:
            deadline=datetime.fromisoformat(campaign["deadline_at"].replace("Z","+00:00"))
            if deadline.tzinfo is None: add_unknown("unknown_deadline_timezone","Campaign deadline must include a timezone","deadline_at")
            elif deadline<=datetime.now(timezone.utc): add_ineligible("campaign_expired","Campaign deadline has passed")
        except (TypeError,ValueError): add_ineligible("invalid_deadline","Campaign deadline is invalid")
    estimate=campaign_payout_estimate(campaign,campaign.get("required_views"))
    if campaign.get("max_budget_cents") is not None:
        if campaign["max_budget_cents"]<=0: add_ineligible("invalid_maximum_budget","Maximum budget must be greater than zero")
        if campaign.get("minimum_payout_cents") is not None and campaign["minimum_payout_cents"]>campaign["max_budget_cents"]:
            add_ineligible("minimum_payout_exceeds_budget","Minimum payout exceeds the campaign maximum budget")
        if estimate is not None and estimate>campaign["max_budget_cents"]:
            add_ineligible("budget_exceeded","Payout at the required view threshold exceeds the campaign maximum budget")
    status="expired" if any(item["code"]=="campaign_expired" for item in ineligible) else "ineligible" if ineligible else "unknown" if unknown else "eligible"
    result={"status":status,"eligible":status=="eligible","reasons":reasons,"unknown_fields":[item.get("field") for item in unknown if item.get("field")],"estimated_payout_cents":estimate}
    if owns_db: connection.close()
    return result

def campaign_exception_is_approved(campaign, eligibility, db):
    codes={item["code"] for item in eligibility["reasons"]}
    if eligibility["status"]!="ineligible" or not codes or not codes.issubset(CAMPAIGN_EXCEPTION_CODES): return False
    rows=db.execute("SELECT details FROM approvals WHERE kind='campaign_exception' AND target_id=? AND status='approved' ORDER BY decided_at DESC,created_at DESC",(campaign["id"],)).fetchall()
    digest=campaign_contract_digest(campaign)
    for row in rows:
        try: details=json.loads(row["details"] or "{}")
        except json.JSONDecodeError: continue
        if details.get("contract_digest")==digest and set(details.get("reason_codes",[]))==codes: return True
    return False

def campaign_can_be_accepted(campaign, db):
    eligibility=campaign_eligibility(campaign,db)
    return eligibility,eligibility["eligible"] or campaign_exception_is_approved(campaign,eligibility,db)

def campaign_is_accepted(campaign_id, db=None):
    owns_db=db is None
    connection=connect() if owns_db else db
    campaign=rowdict(connection.execute("SELECT * FROM campaigns WHERE id=?",(campaign_id,)).fetchone())
    if not campaign or campaign["status"]!="accepted":
        if owns_db: connection.close()
        return False
    acceptance_rows=connection.execute("SELECT details FROM approvals WHERE kind='campaign_acceptance' AND target_id=? AND status='approved' ORDER BY decided_at DESC,created_at DESC",(campaign_id,)).fetchall()
    digest=campaign_contract_digest(campaign)
    explicitly_accepted=False
    for row in acceptance_rows:
        try: details=json.loads(row["details"] or "{}")
        except json.JSONDecodeError: continue
        if isinstance(details,dict) and details.get("contract_digest")==digest: explicitly_accepted=True; break
    if not explicitly_accepted:
        if owns_db: connection.close()
        return False
    eligibility=campaign_eligibility(campaign,connection)
    accepted=eligibility["eligible"] or campaign_exception_is_approved(campaign,eligibility,connection)
    if owns_db: connection.close()
    return accepted

def normalize_campaign_url(value):
    parsed=urlparse(value)
    host=(parsed.hostname or "").lower()
    port=f":{parsed.port}" if parsed.port and parsed.port not in (443 if parsed.scheme=="https" else 80,) else ""
    return f"{parsed.scheme.lower()}://{host}{port}{parsed.path.rstrip('/') or '/'}"+(f"?{parsed.query}" if parsed.query else "")

def campaign_duplicate(db, source_id, external_id, campaign_url, exclude_id=None):
    if external_id and source_id:
        query="SELECT id FROM campaigns WHERE source_id=? AND lower(external_id)=lower(?)"; args=[source_id,external_id]
        if exclude_id: query+=" AND id!=?"; args.append(exclude_id)
        row=db.execute(query,args).fetchone()
        if row: return row["id"]
    if campaign_url:
        normalized=normalize_campaign_url(campaign_url)
        for row in db.execute("SELECT id,campaign_url FROM campaigns WHERE campaign_url!=''"):
            if row["id"]!=exclude_id and normalize_campaign_url(row["campaign_url"])==normalized: return row["id"]
    return None

def parse_campaign_fields(data, partial=False):
    fields={}
    text_limits={"platform":80,"creator":160,"external_id":200,"campaign_url":1000,"rules_url":1000,"terms":4000,"submission_conditions":2000}
    for field,limit in text_limits.items():
        if partial and field not in data: continue
        value=data.get(field,"")
        if not isinstance(value,str): raise ValueError(f"{field} must be text")
        fields[field]=value.strip()[:limit]
    for field in ("campaign_url","rules_url"):
        if fields.get(field) and not https_evidence(fields[field]): raise ValueError(f"{field} must be a valid https URL without credentials")
    for field in ("rate_cents","max_budget_cents","minimum_payout_cents","required_views"):
        if partial and field not in data: continue
        value=data.get(field)
        if value in (None,""):
            fields[field]=None; continue
        if isinstance(value,bool): raise ValueError(f"{field} must be a non-negative integer or unknown")
        try: parsed=int(value)
        except (TypeError,ValueError): raise ValueError(f"{field} must be a non-negative integer or unknown")
        if str(parsed)!=str(value).strip() or parsed<0 or parsed>100_000_000_000:
            raise ValueError(f"{field} must be a non-negative integer within range or unknown")
        fields[field]=parsed
    if not partial or "rate_basis" in data:
        basis=data.get("rate_basis","")
        if not isinstance(basis,str): raise ValueError("rate_basis must be text")
        basis=basis.strip()
        if basis and basis not in CAMPAIGN_RATE_BASES: raise ValueError("rate_basis must be flat, per_view, or per_1000_views")
        fields["rate_basis"]=basis
    if (not partial or "rate_cents" in data or "rate_basis" in data) and fields.get("rate_cents") is not None and fields.get("rate_basis") not in CAMPAIGN_RATE_BASES:
        raise ValueError("A known rate requires a supported rate_basis")
    if not partial or "deadline_at" in data:
        deadline=data.get("deadline_at","")
        if not isinstance(deadline,str): raise ValueError("deadline_at must be ISO 8601 text or unknown")
        fields["deadline_at"]=validate_expiry(deadline.strip())
    if not partial or "rules" in data:
        rules=data.get("rules",{})
        if not isinstance(rules,dict): raise ValueError("rules must be an object; use null values for unknown rules")
        serialized=json.dumps(rules,ensure_ascii=False,sort_keys=True,separators=(",",":"))
        if len(serialized)>8000: raise ValueError("rules object is too large")
        fields["rules_json"]=serialized
    if "source_id" in data or not partial:
        source_id=data.get("source_id") or None
        if source_id is not None and (not isinstance(source_id,str) or len(source_id)>80): raise ValueError("source_id must be a valid source ID or unknown")
        fields["source_id"]=source_id
    return fields

def campaign_with_status(campaign, db):
    result=dict(campaign)
    try: result["rules"]=json.loads(result.pop("rules_json") or "{}")
    except (TypeError,json.JSONDecodeError): result["rules"]={}
    result["eligibility"]=campaign_eligibility(campaign,db)
    approvals=db.execute("SELECT id,status,details FROM approvals WHERE kind='campaign_rules' AND target_id=? ORDER BY created_at DESC,id DESC",(campaign["id"],)).fetchall()
    digest=campaign_rules_digest(campaign); matching=None
    for approval in approvals:
        try: details=json.loads(approval["details"] or "{}")
        except json.JSONDecodeError: continue
        if isinstance(details,dict) and details.get("rules_digest")==digest:
            matching=approval; break
    result["rules_review_status"]=matching["status"] if matching else "unknown"
    result["rules_review_approval_id"]=matching["id"] if matching and matching["status"]=="pending" else None
    result["acceptance_pending"]=bool(db.execute("SELECT 1 FROM approvals WHERE kind='campaign_acceptance' AND target_id=? AND status='pending' LIMIT 1",(campaign["id"],)).fetchone())
    return result

def active_asset_permission(asset_id):
    with connect() as db:
        rows=db.execute("SELECT * FROM permissions WHERE asset_id=? AND status='approved' ORDER BY created_at DESC",(asset_id,)).fetchall()
    return next((rowdict(row) for row in rows if permission_is_active(row)),None)

def active_campaign_asset_permission(asset_id, campaign_id, db=None):
    owns_db=db is None
    connection=connect() if owns_db else db
    campaign=rowdict(connection.execute("SELECT source_id FROM campaigns WHERE id=?",(campaign_id,)).fetchone())
    if not campaign or not campaign["source_id"]:
        if owns_db: connection.close()
        return None
    rows=[rowdict(row) for row in connection.execute("SELECT * FROM permissions WHERE source_id=? AND asset_id=? ORDER BY created_at DESC,id DESC",(campaign["source_id"],asset_id)).fetchall()]
    permission=next((row for row in rows if permission_is_active(row)),None)
    if owns_db: connection.close()
    return permission

def source_has_active_permission(source_id, db):
    rows=db.execute("SELECT * FROM permissions WHERE source_id=? ORDER BY created_at DESC,id DESC",(source_id,)).fetchall()
    return any(permission_is_active(rowdict(row)) for row in rows)

def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.executescript(SCHEMA + learning.SCHEMA + seo.SCHEMA + opportunities.SCHEMA)
        # Additive migrations preserve records created by earlier CLIPIT LIVE builds.
        ledger_columns = {row[1] for row in db.execute("PRAGMA table_info(ledger)")}
        for name, definition in (
            ("task_id", "TEXT REFERENCES tasks(id) ON DELETE SET NULL"),
            ("record_type", "TEXT NOT NULL DEFAULT 'legacy'"),
            ("verification", "TEXT NOT NULL DEFAULT 'unverified'"),
            ("evidence_url", "TEXT NOT NULL DEFAULT ''"),
        ):
            if name not in ledger_columns:
                db.execute(f"ALTER TABLE ledger ADD COLUMN {name} {definition}")
        task_columns={row[1] for row in db.execute("PRAGMA table_info(tasks)")}
        if "result" not in task_columns:
            db.execute("ALTER TABLE tasks ADD COLUMN result TEXT NOT NULL DEFAULT '{}'")
        migrations={
            "campaigns":(
                ("external_id","TEXT NOT NULL DEFAULT ''"),("campaign_url","TEXT NOT NULL DEFAULT ''"),("rules_url","TEXT NOT NULL DEFAULT ''"),("rules_json","TEXT NOT NULL DEFAULT '{}'"),("rate_cents","INTEGER"),("rate_basis","TEXT NOT NULL DEFAULT ''"),("max_budget_cents","INTEGER"),("minimum_payout_cents","INTEGER"),("required_views","INTEGER"),("submission_conditions","TEXT NOT NULL DEFAULT ''"),("deadline_at","TEXT NOT NULL DEFAULT ''"),
            ),
            "clips":(("campaign_id","TEXT"),),
            "submissions":(("views_count","INTEGER"),("views_evidence_url","TEXT NOT NULL DEFAULT ''"),("estimated_payout_cents","INTEGER"),),
        }
        for table,columns in migrations.items():
            present={row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            for name,definition in columns:
                if name not in present: db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS campaigns_duplicate_key_idx ON campaigns(source_id,external_id) WHERE external_id!=''")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS campaigns_url_idx ON campaigns(campaign_url) WHERE campaign_url!=''")
        db.execute("CREATE INDEX IF NOT EXISTS tasks_queue_idx ON tasks(status,kind,created_at)")
        db.execute("CREATE INDEX IF NOT EXISTS moments_asset_idx ON media_moments(asset_id,seconds)")
        discovery_columns={row[1] for row in db.execute("PRAGMA table_info(discoveries)")}
        if "processing_status" not in discovery_columns: db.execute("ALTER TABLE discoveries ADD COLUMN processing_status TEXT NOT NULL DEFAULT 'rights_review'")
        if "score_json" not in discovery_columns: db.execute("ALTER TABLE discoveries ADD COLUMN score_json TEXT NOT NULL DEFAULT '{}'")
        db.execute("CREATE INDEX IF NOT EXISTS discoveries_recent_idx ON discoveries(discovered_at DESC)")
        db.execute("CREATE INDEX IF NOT EXISTS source_permissions_latest_idx ON source_permissions(source_id,captured_at DESC,created_at DESC)")

def rowdict(row):
    return dict(row) if row else None

def add_record(table, fields, db=None):
    key = str(uuid.uuid4())
    stamp = now()
    record = {"id": key, **fields, "created_at": stamp}
    cols = list(record)
    if db is not None:
        db.execute(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", list(record.values()))
    else:
        with connect() as connection:
            connection.execute(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", list(record.values()))
    return record

def import_media_link(data):
    url = required(data, "url", 4096)
    evidence = required(data, "evidence", 2000)
    if not https_evidence(evidence):
        raise ValueError("Provide an HTTPS rights record.")
    safe = uuid.uuid4().hex + ".mp4"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target = UPLOAD_DIR / safe
    with tempfile.TemporaryDirectory(dir=DATA_DIR) as folder:
        temp = Path(folder) / safe
        sourcing.download(url, temp, MAX_UPLOAD)
        valid, message = check_video(temp)
        if not valid:
            raise ValueError(message)
        metadata = dict(probe_media(temp))
        if not metadata["has_audio"]:
            raise ValueError("Highlight scoring needs a source with speech.")
        metadata.update(stack=True, sha256=sourcing.digest(temp), host=urlparse(url).hostname)
        try:
            with connect() as db:
                db.execute("BEGIN IMMEDIATE")
                sourcing.unique_file(db,metadata["sha256"])
                grant = add_record("permissions", dict(source_id=None,asset_id=safe,
                    rights_basis="license",scope=f"URL stack • {metadata['host']} • review editing and posting rights",
                    evidence_url=evidence,expires_at="",status="pending",decided_at=""),db)
                db.execute("INSERT INTO media_assets VALUES(?,?,?,?,?)",
                           (safe,json.dumps(metadata),"validated",now(),now()))
                temp.replace(target)
        except Exception:
            target.unlink(missing_ok=True)
            raise
    return {"id":safe,"permission_id":grant["id"]}


def queue_ranked(db,source,permission_id,moments,duration,segments):
    previous = [r[0] for r in db.execute("SELECT spoken FROM ranked_cuts")]
    ids = []
    decision=learning.choose(db)
    terms=seo.research(db)
    for score,start,end,beat,text in sourcing.rank(moments,segments,duration,variant=decision[0]):
        if any(sourcing.similar(text,old) for old in previous):
            continue
        if sourcing.overlaps(db,source,start,end):
            continue
        clip = add_record("clips",dict(source_path=str(source),source_name=source.name,
            title=creator_tools.title(text),start_seconds=start,end_seconds=end,
            moment_seconds=beat,status="queued"),db)
        learning.assign(db,clip["id"],decision)
        seo.attach(db,clip,text,terms=terms)
        ids.append(clip["id"])
        db.execute("INSERT INTO ranked_cuts VALUES(?,?,?)",(clip["id"],score,text))
        add_record("tasks",dict(kind="render_clip",payload=json.dumps({"clip_id":clip["id"]}),
                    result="{}",status="queued",error="",updated_at=now()),db)
    if not ids:
        raise ValueError("No fresh spoken highlights. Check Whisper transcription and prior cuts.")
    db.execute("UPDATE auto_edits SET clip_id=? WHERE permission_id=?",(ids[0],permission_id))
    return ids[0]


def queue_series(data):
    title = required(data,"title",64)
    scripts = data.get("episodes")
    channels = data.get("platforms")
    evidence = required(data,"evidence",2000)
    if not isinstance(scripts,list) or not 4<=len(scripts)<=6:
        raise ValueError("Choose four to six episodes.")
    if not isinstance(channels,list) or not channels or not all(c in publishing.CHANNELS for c in channels):
        raise ValueError("Select at least one supported platform.")
    if not https_evidence(evidence) or data.get("confirmed") is not True:
        raise ValueError("Confirm local production rights and supply HTTPS evidence.")
    if not speech_model_ready():
        raise ValueError("Prepare Whisper captions before starting a series.")
    mode = data.get("mode",nightmare.MODE)
    if mode not in (nightmare.MODE,story_engine.MODE):
        raise ValueError("Choose a supported animation format.")
    if data.get("humanize", True):
        scripts = [humanizer.polish(s,mode) for s in scripts]
    cast = {}
    season = str(uuid.uuid4())
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        queued = [json.loads(r[0])["script"] for r in db.execute(
            "SELECT payload FROM tasks WHERE kind='animate_episode' AND status IN ('queued','running')")]
        for n,script in enumerate(scripts,1):
            if not isinstance(script,str) or len(script)>1500:
                raise ValueError("Each episode supports up to 1500 characters.")
            if mode == story_engine.MODE:
                script = story_engine.spoken(story_engine.plan(script,cast))
            else:
                nightmare.plan(script)
            sourcing.unique_story(db,script)
            if any(sourcing.similar(script,old) for old in queued):
                raise ValueError(f"Episode {n} repeats a queued story.")
            queued.append(script)
            series = dict(id=season,title=title,number=n,total=len(scripts),platforms=channels)
            payload = dict(kind=mode, script=script, evidence=evidence, series=series)
            if mode == story_engine.MODE:
                payload.update(directed=scripts[n-1],cast=cast)
            add_record("tasks", dict(kind="animate_episode",payload=json.dumps(payload),
                       result="{}",status="queued",error="",updated_at=now()),db)
    return {"id":season,"count":len(scripts)}


def create_original(data, series=None):
    kind = data.get("kind")
    script = data.get("script")
    if not series and data.get("humanize",True):
        script = humanizer.polish(script,kind)
    scene = data.get("scene")
    shots = None
    if kind == story_engine.MODE:
        shots = story_engine.plan(data["directed"],data["cast"]) if series else story_engine.plan(script)
        script = story_engine.spoken(shots)
        scene = "3D story"
        source, evidence, basis = shots, data.get("evidence"), "original_work"
        if not isinstance(evidence,str) or not https_evidence(evidence):
            raise ValueError("Provide an HTTPS link documenting production rights.")
    elif kind == nightmare.MODE:
        if not isinstance(script,str) or len(script)>1500:
            raise ValueError("Use at most 1500 characters.")
        nightmare.plan(script)
        scene = "Animated horror"
        source, evidence, basis = nightmare.MODE, data.get("evidence"), "original_work"
        if not isinstance(evidence,str) or not https_evidence(evidence):
            raise ValueError("Provide an HTTPS link documenting your script and animation rights.")
    elif kind in ("Lighthouse animation",pip_stage.MODE):
        if not isinstance(script, str) or len(script)>1300 or len(script.strip().splitlines()) != 6 or not all(
                line.strip() for line in script.strip().splitlines()):
            raise ValueError("Write six nonempty lines, up to 1300 characters total.")
        scene = "Pip and the lighthouse"
        source = pip_stage.MODE if kind == pip_stage.MODE else None
        evidence, basis = data.get("evidence"), "original_work"
        if not isinstance(evidence, str) or not https_evidence(evidence):
            raise ValueError("Provide an HTTPS link documenting your script and animation rights.")
    else:
        if kind not in ("Story", "AI explainer") or not isinstance(script, str) or not 12 <= len(script.strip()) <= 300:
            raise ValueError("Choose a format and write 12 to 300 characters.")
        items = originals.catalog(DATA_DIR)
        if not isinstance(scene, str) or scene not in items:
            raise ValueError("Choose available footage.")
        source, evidence, basis = items[scene]
    if not https_evidence(evidence):
        raise ValueError("Missing footage rights URL.")
    with connect() as db:
        sourcing.unique_story(db,script)
    safe = f"{uuid.uuid4()}.mp4"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target = UPLOAD_DIR / safe
    with tempfile.TemporaryDirectory(dir=DATA_DIR) as folder:
        output = Path(folder) / safe
        effect = library.effects(DATA_DIR).get(str(data.get("effect"))) if data.get("effect") else None
        if data.get("effect") and not effect:
            raise ValueError("Select a saved sound effect.")
        originals.render(source, script.strip(), output, media_binary("ffmpeg"), probe_media)
        if effect:
            library.mix(output,effect,media_binary("ffmpeg"))
        metadata = dict(probe_media(output))
        if effect:
            metadata["sound_url"]=effect.with_suffix(".url").read_text().strip()
        if not metadata["has_audio"] or output.stat().st_size > MAX_UPLOAD:
            raise ValueError("Invalid narrated video.")
        metadata.update(sha256=sourcing.digest(output),kind=kind, script=script.strip(), scene=scene, footage_url=evidence)
        if shots:
            metadata["shots"] = shots
        if series:
            metadata["series"] = series
            scene = f"{series['title']} • Part {series['number']}/{series['total']}"
        output.replace(target)
        try:
            with connect() as db:
                db.execute("BEGIN IMMEDIATE")
                sourcing.unique_story(db,script)
                permission = add_record("permissions", dict(
                    source_id=None, asset_id=safe, rights_basis=basis, scope=f"{kind} • {scene} • {script.strip()[:100]}" + (" • Sound rights "+metadata["sound_url"] if effect else ""),
                    evidence_url=evidence, expires_at="", status="pending", decided_at=""), db)
                db.execute("INSERT INTO media_assets(asset_id,metadata,validation_status,created_at,updated_at) VALUES(?,?,?,?,?)",
                           (safe, json.dumps(metadata), "validated", now(), now()))
                if series:
                    db.execute("UPDATE permissions SET status='approved',decided_at=? WHERE id=?", (now(),permission["id"]))
                    db.execute("INSERT INTO auto_edits(permission_id) VALUES(?)",(permission["id"],))
                    for step in ("transcribe_asset","detect_moments"):
                        job = dict(asset_id=safe,auto_permission=permission["id"])
                        add_record("tasks",dict(kind=step,payload=json.dumps(job),result="{}",status="queued",
                                   error="",updated_at=now()),db)
        except Exception:
            target.unlink(missing_ok=True)
            raise
    return {"id": safe, "permission_id": permission["id"], "rights_status": "approved" if series else "pending"}


def check_video(path: Path):
    if not path.is_file() or path.stat().st_size <= 0:
        return False, "File is missing or empty"
    if path.suffix.lower() not in VIDEO_EXTS:
        return False, "Unsupported video extension"
    try:
        with path.open("rb") as stream:
            header = stream.read(16)
        ext = path.suffix.lower()
        signatures = {
            ".mp4": len(header) >= 12 and header[4:8] == b"ftyp",
            ".mov": len(header) >= 12 and header[4:8] == b"ftyp",
            ".m4v": len(header) >= 12 and header[4:8] == b"ftyp",
            ".webm": header.startswith(b"\x1a\x45\xdf\xa3"),
            ".mkv": header.startswith(b"\x1a\x45\xdf\xa3"),
        }
        if not signatures[ext]:
            return False, "File signature does not match the video extension"
    except OSError:
        return False, "Unable to read uploaded video"
    try:
        metadata=probe_media(path)
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        return False,str(exc)
    return True,f"validated · {metadata['width']}×{metadata['height']} · {metadata['duration_seconds']:.2f}s · {metadata['video_codec']}"

def probe_media(path: Path):
    """Read the actual container and stream metadata; reject unprobeable media."""
    probe=media_binary("ffprobe")
    if not probe: raise ValueError("FFprobe is unavailable; media cannot be validated")
    try:
        result=subprocess.run([probe,"-v","error","-show_format","-show_streams","-of","json",str(path)],capture_output=True,text=True,timeout=30,check=True)
        raw=json.loads(result.stdout)
        video=next((stream for stream in raw.get("streams",[]) if stream.get("codec_type")=="video"),None)
        if not video: raise ValueError("Media has no video stream")
        duration=float(raw.get("format",{}).get("duration") or video.get("duration") or 0)
        width=int(video.get("width") or 0); height=int(video.get("height") or 0)
        if duration<=0 or width<=0 or height<=0: raise ValueError("Video duration or dimensions are invalid")
        def fraction(value):
            try:
                numerator,denominator=str(value).split("/",1)
                return round(float(numerator)/float(denominator),3) if float(denominator) else None
            except (ValueError,ZeroDivisionError): return None
        audio=next((stream for stream in raw.get("streams",[]) if stream.get("codec_type")=="audio"),None)
        return {
            "duration_seconds":round(duration,3),"width":width,"height":height,
            "video_codec":str(video.get("codec_name") or "unknown"),"audio_codec":str(audio.get("codec_name") or "") if audio else None,
            "frame_rate":fraction(video.get("avg_frame_rate") or video.get("r_frame_rate")),
            "format_name":str(raw.get("format",{}).get("format_name") or "unknown"),
            "size_bytes":path.stat().st_size,"bit_rate":int(raw.get("format",{}).get("bit_rate") or 0) or None,
            "has_audio":audio is not None,
        }
    except subprocess.CalledProcessError as exc:
        detail=(exc.stderr or "").strip()[-300:]
        raise ValueError(f"FFprobe could not read this video{': '+detail if detail else ''}") from exc
    except (json.JSONDecodeError,TypeError,KeyError) as exc:
        raise ValueError("FFprobe returned invalid media metadata") from exc

def verify_vertical_video(path: Path, expected_duration: float, expected_audio=False):
    """Return (quality_passed, message), where None means only a human can verify."""
    probe=media_binary("ffprobe")
    if not probe: return None,"ffprobe unavailable; inspect the rendered preview manually"
    try:
        result=subprocess.run([probe,"-v","error","-show_entries","format=duration:stream=codec_type,codec_name,width,height","-of","json",str(path)],capture_output=True,text=True,timeout=15,check=True)
        metadata=json.loads(result.stdout)
        video=next((stream for stream in metadata.get("streams",[]) if stream.get("codec_type")=="video"),None)
        if not video: return False,"Rendered file has no video stream"
        audio=next((stream for stream in metadata.get("streams",[]) if stream.get("codec_type")=="audio"),None)
        if expected_audio and not audio: return False,"Rendered output lost the source audio stream"
        if audio and audio.get("codec_name")!="aac": return False,"Rendered audio is not AAC"
        width=int(video.get("width",0)); height=int(video.get("height",0))
        if not width or not height or abs(width/height-9/16)>0.01: return False,"Rendered video is not 9:16 vertical"
        if (width,height)!=(1080,1920): return False,"Rendered video does not match the required 1080×1920 output"
        if video.get("codec_name")!="h264": return False,"Rendered video is not H.264"
        duration=float(metadata.get("format",{}).get("duration",0))
        if duration<=0 or duration<expected_duration-1.5: return False,"Rendered clip is shorter than the configured clip window"
        if not path.is_file() or path.stat().st_size<1024: return False,"Rendered video is empty or incomplete"
        return True,f"H.264 · {width}×{height} (9:16) · {duration:.2f}s · output size verified"
    except (ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        return False,f"Output metadata validation failed: {exc}"

@lru_cache(maxsize=1)
def media_toolchain_self_test():
    """Render and probe a short original test pattern once per server process."""
    ffmpeg=media_binary("ffmpeg"); ffprobe=media_binary("ffprobe")
    if not ffmpeg or not ffprobe: return False,"FFmpeg and FFprobe are both required"
    try:
        with tempfile.TemporaryDirectory(prefix="clipit-media-health-") as folder:
            source=Path(folder)/"synthetic-source.mp4"
            output=Path(folder)/"vertical-check.mp4"
            subprocess.run([ffmpeg,"-nostdin","-hide_banner","-v","error","-f","lavfi","-i","testsrc2=size=160x90:rate=10","-t","3","-an","-c:v","libx264","-pix_fmt","yuv420p",str(source)],capture_output=True,timeout=60,check=True)
            subprocess.run([ffmpeg,"-nostdin","-hide_banner","-v","error","-y","-i",str(source),"-t","2","-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920","-c:v","libx264","-preset","ultrafast","-movflags","+faststart",str(output)],capture_output=True,timeout=60,check=True)
            valid,message=check_video(output)
            if not valid: return False,message
            quality,message=verify_vertical_video(output,2)
            return (True,message) if quality else (False,message)
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        return False,f"Local media self-test failed: {str(exc)[:300]}"

def parse_audio_activity(text):
    """Extract loud audio windows from ffmpeg astats metadata for human review."""
    frames=[]; timestamp=None
    for line in text.splitlines():
        time_match=re.search(r"pts_time:([0-9]+(?:\.[0-9]+)?)",line)
        if time_match: timestamp=float(time_match.group(1))
        level_match=re.search(r"lavfi\.astats\.Overall\.RMS_level=([-+0-9.]+|-inf)",line)
        if level_match and timestamp is not None:
            try: level=float(level_match.group(1))
            except ValueError: level=-120.0
            frames.append((timestamp,level)); timestamp=None
    if len(frames)<3: return []
    levels=sorted(level for _,level in frames)
    threshold=levels[min(len(levels)-1,int(len(levels)*.8))]
    peaks=[]
    for i,(stamp,level) in enumerate(frames):
        before=frames[max(0,i-1)][1]; after=frames[min(len(frames)-1,i+1)][1]
        if level>=threshold and level>=before and level>=after and level>-100:
            peaks.append({"seconds":round(stamp,1),"activity_db":round(level,1)})
    peaks.sort(key=lambda item:item["activity_db"],reverse=True)
    selected=[]
    for peak in peaks:
        if all(abs(peak["seconds"]-item["seconds"])>=20 for item in selected): selected.append(peak)
        if len(selected)>=max(10,int(frames[-1][0]/20)+1): break
    return sorted(selected,key=lambda item:item["seconds"])

def suggest_audio_moments(source: Path):
    ffmpeg=media_binary("ffmpeg")
    if not ffmpeg: return None
    command=[ffmpeg,"-nostdin","-hide_banner","-nostats","-v","error","-i",str(source),"-vn","-af","aresample=44100,asetnsamples=n=22050:p=1,astats=metadata=1:reset=1,ametadata=mode=print:file=-","-f","null","-"]
    try:
        result=subprocess.run(command,capture_output=True,text=True,timeout=900,check=True)
    except subprocess.SubprocessError as exc:
        raise ValueError("Audio analysis failed; source may not contain a readable audio stream") from exc
    return parse_audio_activity(result.stdout+"\n"+result.stderr)

def detect_scene_changes(source: Path):
    """Use FFmpeg's scene-change score to locate visual edits in real footage."""
    ffmpeg=media_binary("ffmpeg")
    if not ffmpeg: raise ValueError("FFmpeg is unavailable for visual moment detection")
    command=[ffmpeg,"-nostdin","-hide_banner","-nostats","-v","info","-i",str(source),"-vf","select='gt(scene,0.25)',showinfo","-an","-f","null","-"]
    try:
        result=subprocess.run(command,capture_output=True,text=True,timeout=900,check=True)
    except subprocess.SubprocessError as exc:
        raise ValueError("Visual scene analysis failed") from exc
    return sorted({round(float(value),1) for value in re.findall(r"pts_time:([0-9]+(?:\.[0-9]+)?)",result.stderr) if float(value)>0})

def detect_moments(source: Path):
    """Combine audio activity peaks and visual scene boundaries for human review."""
    metadata=probe_media(source)
    audio=suggest_audio_moments(source) if metadata["has_audio"] else []
    scenes=detect_scene_changes(source)
    candidates=[]
    for moment in audio or []:
        candidates.append({"seconds":float(moment["seconds"]),"score":min(1.0,max(0.1,(moment["activity_db"]+60)/60)),"signals":["audio"]})
    for second in scenes:
        candidates.append({"seconds":second,"score":0.75,"signals":["scene_change"]})
    clusters=[]
    for candidate in sorted(candidates,key=lambda row:row["seconds"]):
        match=next((group for group in clusters if abs(candidate["seconds"]-group["seconds"])<=5),None)
        if match:
            match["seconds"]=round((match["seconds"]+candidate["seconds"])/2,1)
            match["score"]=round(max(match["score"],candidate["score"])+0.1,3)
            match["signals"]=sorted(set(match["signals"]+candidate["signals"]))
        else: clusters.append(candidate.copy())
    clusters=[row for row in clusters if 0<row["seconds"]<metadata["duration_seconds"]]
    clusters.sort(key=lambda row:(row["score"],row["seconds"]),reverse=True)
    return [{**row,"score":round(min(1.0,row["score"]),3)} for row in clusters[:max(20,int(metadata["duration_seconds"]/5)+1)]]

def speech_model_available():
    try:
        import importlib.util
        return importlib.util.find_spec("faster_whisper") is not None
    except (ImportError,ValueError): return False

def cached_whisper_path():
    root = ROOT / ".models"
    snapshots = root / "models--Systran--faster-whisper-tiny" / "snapshots"
    for folder in [root, *sorted(snapshots.glob("*"))]:
        if all((folder / name).is_file() for name in ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")):
            return folder
    return None

def speech_model_ready():
    return speech_model_available() and cached_whisper_path() is not None

@lru_cache(maxsize=1)
def speech_model():
    """Prefer local weights so a cached model works without network access."""
    if not speech_model_available(): raise ValueError("Local speech captions are unavailable; install requirements-asr.txt")
    from faster_whisper import WhisperModel
    model_dir = ROOT / ".models"
    model_dir.mkdir(parents=True, exist_ok=True)
    cached = cached_whisper_path()
    try:
        return WhisperModel(str(cached) if cached else "tiny", device="cpu", compute_type="int8",
                            cpu_threads=min(4, os.cpu_count() or 1), num_workers=1, download_root=str(model_dir))
    except Exception as exc:
        # Hub clients use different transport exceptions. Keep signed URLs out of task records.
        hint = "Check cached weights in .models." if cached else "Check Hugging Face download access and the .models cache."
        raise ValueError(f"Whisper could not load ({type(exc).__name__}). {hint}") from exc

def transcribe_media(source: Path, language=None):
    model=speech_model()
    rows,info=model.transcribe(str(source),**({"language":language} if language else {}),beam_size=5,vad_filter=True,word_timestamps=True)
    segments=[]
    for row in rows:
        words=list(getattr(row,"words",[]) or [])
        if words:
            for word in words:
                text=str(word.word or "").strip()
                start=max(0.0,float(word.start)); end=max(start,float(word.end))
                if text and end>start: segments.append({"start":round(start,3),"end":round(end,3),"text":text})
        else:
            text=str(row.text or "").strip()
            start=max(0.0,float(row.start)); end=max(start,float(row.end))
            if text and end>start: segments.append({"start":round(start,3),"end":round(end,3),"text":text})
    return {"language":str(info.language or "unknown"),"model":"faster-whisper tiny multilingual int8 CPU","segments":segments,"text":" ".join(row["text"] for row in segments)}

VIDEO_TASK_KINDS={"detect_moments","transcribe_asset","render_clip"}
WORKER_THREAD=None
WORKER_LOCK=threading.Lock()

def enqueue_task(kind, payload):
    if kind not in VIDEO_TASK_KINDS: raise ValueError("Unsupported background task")
    task=add_record("tasks",{"kind":kind,"payload":json.dumps(payload,separators=(",",":"))[:4000],"result":"{}","status":"queued","error":"","updated_at":now()})
    return task

def enqueue_campaign_moment_analysis(asset_id, campaign_id):
    payload={"asset_id":asset_id,"campaign_id":campaign_id}
    serialized=json.dumps(payload,separators=(",",":"))
    with connect() as db:
        existing=rowdict(db.execute("SELECT * FROM tasks WHERE kind='detect_moments' AND payload=? AND status IN ('queued','running') ORDER BY created_at LIMIT 1",(serialized,)).fetchone())
        if existing: return existing
        return add_record("tasks",{"kind":"detect_moments","payload":serialized,"result":"{}","status":"queued","error":"","updated_at":now()},db)

def queue_auto_edit(source, moments, permission_id):
    duration = probe_media(source)["duration_seconds"]
    if duration < 1:
        raise ValueError("Auto cut needs at least one second of video")
    moment = max(moments, key=lambda m:m["score"])["seconds"] if moments else min(duration/2, 15)
    start = max(0, min(moment-10, duration-30))
    end = min(duration, start+30)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        grant = db.execute("SELECT * FROM permissions WHERE id=? AND asset_id=?", (permission_id,source.name)).fetchone()
        if not permission_is_active(grant):
            raise ValueError("Upload rights expired before editing")
        asset = db.execute("SELECT metadata FROM media_assets WHERE asset_id=?", (source.name,)).fetchone()
        if asset and json.loads(asset["metadata"]).get("kind") in ("Lighthouse animation",nightmare.MODE,pip_stage.MODE,story_engine.MODE):
            start, end = 0, duration
        plan = db.execute("SELECT clip_id FROM auto_edits WHERE permission_id=?", (permission_id,)).fetchone()
        if not plan:
            raise ValueError("Missing automatic editing plan")
        if plan["clip_id"]:
            return plan["clip_id"]
        transcript = db.execute("SELECT segments FROM media_transcripts WHERE asset_id=?", (source.name,)).fetchone()
        if asset and json.loads(asset["metadata"]).get("stack"):
            return queue_ranked(db,source,permission_id,moments,duration,json.loads(transcript["segments"]) if transcript else [])
        decision=learning.choose(db)
        if end-start<duration and decision[0] in ("hook","story"):
            span,lead=(30,3) if decision[0]=="hook" else (40,15)
            start=max(0,min(moment-lead,duration-span))
            end=min(duration,start+span)
        if sourcing.overlaps(db,source,start,end):
            raise ValueError("This cut overlaps a previous clip.")
        words = [w["text"] for w in json.loads(transcript["segments"]) if start <= w["start"] < end] if transcript else []
        title = creator_tools.title(" ".join(words)) or f"Highlight at {moment:.1f}s"
        series = json.loads(asset["metadata"]).get("series") if asset else None
        if series:
            if not words:
                raise ValueError("No captions for this episode. Check Whisper.")
            title = f"{series['title']} • Part {series['number']}/{series['total']}"
        clip = add_record("clips", {"source_path":str(source),"source_name":source.name,"title":title,
            "start_seconds":start,"end_seconds":end,"moment_seconds":moment,"status":"queued"}, db)
        learning.assign(db,clip["id"],decision)
        seo.attach(db,clip," ".join(words),fixed=bool(series))
        db.execute("UPDATE auto_edits SET clip_id=? WHERE permission_id=?", (clip["id"],permission_id))
        add_record("tasks",{"kind":"render_clip","payload":json.dumps({"clip_id":clip["id"]}),
                   "result":"{}","status":"queued","error":"","updated_at":now()},db)
        return clip["id"]


def claim_next_video_task():
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT * FROM tasks WHERE status='queued' AND kind IN ('detect_moments','transcribe_asset','render_clip','animate_episode') ORDER BY created_at,rowid LIMIT 1").fetchone()
        if not row: return None
        cursor=db.execute("UPDATE tasks SET status='running',updated_at=? WHERE id=? AND status='queued'",(now(),row["id"]))
        return dict(row) if cursor.rowcount else None

def process_next_video_task():
    task=claim_next_video_task()
    if not task: return None
    status="completed"; error=""
    try:
        payload=json.loads(task["payload"] or "{}")
        if task["kind"]=="animate_episode":
            result=create_original(payload,series=payload["series"])
        elif task["kind"]=="render_clip":
            result=render_clip(payload["clip_id"])
            if result["status"] in {"blocked","failed"}:
                status=result["status"]; error=result.get("error","")
        elif task["kind"]=="detect_moments":
            asset_id=payload["asset_id"]
            source=(UPLOAD_DIR/asset_id).resolve()
            if not source.is_relative_to(UPLOAD_DIR.resolve()) or not source.is_file(): raise ValueError("Uploaded source is unavailable")
            if not active_asset_permission(asset_id):
                status="blocked"; error="An active approved rights record is required for moment analysis"
                result={"moments":[]}
            elif payload.get("campaign_id") and (not campaign_is_accepted(payload["campaign_id"]) or not active_campaign_asset_permission(asset_id,payload["campaign_id"])):
                status="blocked"; error="An eligible, human-accepted campaign with active source rights is required"
                result={"moments":[]}
            else:
                valid,message=check_video(source)
                if not valid: raise ValueError(message)
                moments=detect_moments(source)
                with connect() as db:
                    db.execute("DELETE FROM media_moments WHERE asset_id=?",(asset_id,))
                    for moment in moments:
                        db.execute("INSERT INTO media_moments(id,asset_id,seconds,score,signals,method,created_at) VALUES(?,?,?,?,?,?,?)",(str(uuid.uuid4()),asset_id,moment["seconds"],moment["score"],json.dumps(moment["signals"]),"ffmpeg_audio_and_scene_analysis",now()))
                result={"asset_id":asset_id,"moments":moments,"method":"FFmpeg audio activity and visual scene-change analysis"}
                if payload.get("auto_permission"):
                    result["clip_id"]=queue_auto_edit(source,moments,payload["auto_permission"])
        elif task["kind"]=="transcribe_asset":
            asset_id=payload["asset_id"]
            source=(UPLOAD_DIR/asset_id).resolve()
            if not source.is_relative_to(UPLOAD_DIR.resolve()) or not source.is_file(): raise ValueError("Uploaded source is unavailable")
            if not active_asset_permission(asset_id):
                status="blocked"; error="An active approved rights record is required for transcription"
                result={"segments":[]}
            else:
                valid,message=check_video(source)
                if not valid: raise ValueError(message)
                transcript=transcribe_media(source)
                with connect() as db:
                    asset = db.execute("SELECT metadata FROM media_assets WHERE asset_id=?", (asset_id,)).fetchone()
                    metadata = json.loads(asset["metadata"]) if asset else {}
                    if metadata.get("script"):
                        originals.align_script(transcript, metadata["script"], metadata["duration_seconds"])
                    db.execute("INSERT INTO media_transcripts(asset_id,language,model,transcript,segments,created_at,updated_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(asset_id) DO UPDATE SET language=excluded.language,model=excluded.model,transcript=excluded.transcript,segments=excluded.segments,updated_at=excluded.updated_at",(asset_id,transcript["language"],transcript["model"],transcript["text"],json.dumps(transcript["segments"],separators=(",",":")),now(),now()))
                result={"asset_id":asset_id,"language":transcript["language"],"segment_count":len(transcript["segments"]),"transcript":transcript["text"][:1000],"model":transcript["model"]}
        else: raise ValueError("Unsupported video task")
    except (ValueError,KeyError,TypeError,RuntimeError,sqlite3.Error,OSError,subprocess.SubprocessError) as exc:
        status="failed"; error=str(exc)[:500]; result={}
    encoded = json.dumps(result,separators=(",",":"))
    if len(encoded)>16000 and "moments" in result:
        encoded = json.dumps({**result,"moments":result["moments"][:60],"moment_count":len(result["moments"])})
    with connect() as db:
        db.execute("UPDATE tasks SET status=?,error=?,result=?,updated_at=? WHERE id=?",(status,error,encoded,now(),task["id"]))
    return {**task,"status":status,"error":error,"result":result}

def background_worker(stop_event=None, poll_seconds=0.5):
    stop_event=stop_event or threading.Event()
    while not stop_event.is_set():
        try:
            if process_next_video_task() is None: stop_event.wait(poll_seconds)
        except Exception as exc:
            print(f"CLIPIT video worker error: {str(exc)[:300]}",flush=True)
            stop_event.wait(poll_seconds)

def recover_interrupted_video_tasks():
    with connect() as db:
        cursor=db.execute("UPDATE tasks SET status='queued',error='',updated_at=? WHERE status='running' AND kind IN ('detect_moments','transcribe_asset','render_clip','animate_episode')",(now(),))
        return cursor.rowcount

def start_background_worker():
    global WORKER_THREAD
    with WORKER_LOCK:
        if WORKER_THREAD and WORKER_THREAD.is_alive(): return WORKER_THREAD
        recover_interrupted_video_tasks()
        WORKER_THREAD=threading.Thread(target=background_worker,name="clipit-video-worker",daemon=True)
        WORKER_THREAD.start()
        return WORKER_THREAD

DISCOVERY_THREAD=None
DISCOVERY_STOP_EVENT=None
def run_discovery_cycle(source_id=None):
    """Poll at most 20 explicitly configured public feeds; retain metadata for human triage."""
    with connect() as db:
        if source_id:
            sources=db.execute("SELECT * FROM sources WHERE id=? AND kind='rss' AND url!=''",(source_id,)).fetchall()
        else:
            sources=db.execute("SELECT * FROM sources WHERE kind='rss' AND url!='' ORDER BY created_at LIMIT 20").fetchall()
    report={"checked":0,"new_items":0,"errors":[]}
    for source in sources:
        report["checked"]+=1
        try:
            items=SOURCE_ADAPTERS["rss"].discover(source["url"])
            with connect() as db:
                for item in items:
                    cur=db.execute("INSERT OR IGNORE INTO discoveries(id,source_id,external_id,title,url,summary,published_at,rights_status,discovered_at) VALUES(?,?,?,?,?,?,?,'review_required',?)",(str(uuid.uuid4()),source["id"],item["external_id"],item["title"],item["url"],item["summary"],item["published_at"],now()))
                    report["new_items"]+=cur.rowcount
                db.execute("UPDATE sources SET status='monitoring' WHERE id=?",(source["id"],))
        except Exception as exc:
            message=str(exc)[:300]
            report["errors"].append({"source_id":source["id"],"error":message})
            with connect() as db: db.execute("UPDATE sources SET status='discovery_error',notes=CASE WHEN notes='' THEN ? ELSE substr(notes||' | '||?,1,1000) END WHERE id=?",(f"Discovery: {message}",f"Discovery: {message}",source["id"]))
    return report

def discovery_rights_snapshot(db,source_id):
    permission=latest_source_permission(db,source_id)
    if not permission: return None,"unknown",False,False
    if permission["permission_type"]=="restricted": return permission,"restricted",False,False
    if permission["permission_type"]=="unknown": return permission,"unknown",False,False
    if permission["status"]=="rejected": return permission,"rejected",False,False
    if permission["status"]!="approved": return permission,"pending_review",False,False
    if not (permission["evidence_url"] or permission["evidence_text"].strip()): return permission,"missing_evidence",False,False
    if permission["expires_at"] and not source_permission_valid(permission): return permission,"expired",False,False
    if not source_permission_valid(permission): return permission,"invalid",False,False
    return permission,"approved",True,permission["permission_type"]=="campaign"

def decorate_discovery(row,db):
    item=dict(row)
    try: item["score"]=json.loads(item.pop("score_json") or "{}")
    except (TypeError,json.JSONDecodeError): item["score"]={}
    permission,status,can_process,can_monetize=discovery_rights_snapshot(db,item["source_id"])
    item["permission_type"]=permission["permission_type"] if permission else "unknown"
    item["permission_status"]=status
    item["source_permission_id"]=permission["id"] if permission else None
    item["permission_evidence_url"]=permission["evidence_url"] if permission else ""
    item["permission_evidence_text"]=permission["evidence_text"] if permission else ""
    item["permission_expires_at"]=permission["expires_at"] if permission else ""
    item["can_process"]=can_process
    item["can_monetize"]=can_monetize
    if item.get("processing_status")=="approved_for_processing" and not can_process:
        item["processing_status"]="blocked_rights"
    return item

def discovery_scheduler(stop_event=None,interval=1800):
    stop_event=stop_event or threading.Event()
    while not stop_event.is_set():
        try: run_discovery_cycle()
        except Exception as exc: print(f"CLIPIT discovery scheduler error: {str(exc)[:300]}",flush=True)
        stop_event.wait(interval)

def start_discovery_scheduler(interval=1800):
    global DISCOVERY_THREAD,DISCOVERY_STOP_EVENT
    if not DISCOVERY_THREAD or not DISCOVERY_THREAD.is_alive():
        DISCOVERY_STOP_EVENT=threading.Event()
        DISCOVERY_THREAD=threading.Thread(target=discovery_scheduler,args=(DISCOVERY_STOP_EVENT,interval),name="clipit-rss-discovery",daemon=True)
        DISCOVERY_THREAD.start()
    return DISCOVERY_THREAD

def stop_discovery_scheduler(timeout=2):
    global DISCOVERY_THREAD,DISCOVERY_STOP_EVENT
    if DISCOVERY_STOP_EVENT: DISCOVERY_STOP_EVENT.set()
    if DISCOVERY_THREAD: DISCOVERY_THREAD.join(timeout=timeout)
    if DISCOVERY_THREAD and not DISCOVERY_THREAD.is_alive(): DISCOVERY_THREAD=None

DISTRIBUTION_PLATFORMS = {"YouTube", "TikTok", "Instagram", "Facebook", "Snapchat", "X"}

def distribution_block_reason(db, clip, permission, platform, scheduled_at):
    output = Path(clip["output_path"]).resolve() if clip["output_path"] else None
    if (clip["status"] != "approved" or clip["quality"] != "passed" or
        not output or not output.is_relative_to(UPLOAD_DIR.resolve()) or not output.is_file()):
        return "Approve a rendered clip with a passed quality check."
    asset_id = Path(clip["source_path"]).name
    if (not permission or permission["asset_id"] != asset_id or not permission_is_active(permission)
        or not permission["scope"].strip() or not https_evidence(permission["evidence_url"])):
        return "Review and approve current rights evidence for this clip."
    if permission["expires_at"] and datetime.fromisoformat(permission["expires_at"].replace("Z", "+00:00")) <= scheduled_at:
        return "Renew rights before the scheduled time."
    if clip["campaign_id"]:
        campaign = db.execute("SELECT platform,deadline_at FROM campaigns WHERE id=?", (clip["campaign_id"],)).fetchone()
        if not campaign or campaign["platform"].casefold() != platform.casefold():
            return "Use the platform specified in the campaign rules."
        if not campaign_is_accepted(clip["campaign_id"], db) or not active_campaign_asset_permission(asset_id, clip["campaign_id"], db):
            return "Restore campaign acceptance and source-linked rights."
        if datetime.fromisoformat(campaign["deadline_at"].replace("Z", "+00:00")) <= scheduled_at:
            return "Choose a time before the campaign deadline."
    existing = db.execute(
        "SELECT 1 FROM submissions WHERE clip_id=? AND lower(trim(platform))=lower(?) AND status IN ('submitted','published')",
        (clip["id"], platform),
    ).fetchone()
    if existing:
        return "A confirmed platform outcome is already recorded for this clip."
    return ""

def distribution_request_view(db, request):
    result = dict(request)
    dispatch = db.execute("SELECT * FROM dispatches WHERE request_id=?", (request["id"],)).fetchone()
    if dispatch:
        result.pop("target", None)
        reasons = {"accepted": "Provider accepted the upload. Verify publication separately.",
                   "unconfirmed": "Verify provider history before taking further action.",
                   "sending": "Transfer in progress. Cancellation locked.",
                   "paused": "Recheck account and rights, then cancel and reschedule."}
        if dispatch["state"] in reasons:
            return {**result,"status":dispatch["state"],"reason":reasons[dispatch["state"]],"receipt":dispatch["receipt"]}
    clip = db.execute("SELECT * FROM clips WHERE id=?", (request["clip_id"],)).fetchone()
    result["clip_title"] = clip["title"]
    if request["cancelled_at"]:
        return {**result, "status": "cancelled", "reason": ""}
    permission = db.execute("SELECT * FROM permissions WHERE id=?", (request["permission_id"],)).fetchone()
    reason = distribution_block_reason(
        db, clip, permission, request["platform"], datetime.fromisoformat(request["scheduled_at"]),
    )
    if reason:
        return {**result, "status": "blocked", "reason": reason}
    if dispatch:
        if publishing.destination(request["platform"]) != json.loads(dispatch["target"]):
            return {**result, "status":"paused", "reason":"Publishing profile changed or disabled."}
        return {**result, "status":"scheduled", "reason":"Public upload authorized at the scheduled time."}
    if publishing.destination(request["platform"]):
        return {**result, "status":"local", "reason":"Local plan only. No upload authorized."}
    return {**result, "status": "not_connected", "reason": "Connect an approved publishing account for this platform."}

def schedule_season(data):
    from datetime import timedelta
    season_id = required(data,"id",64)
    first = datetime.fromisoformat(validate_expiry(required(data,"scheduled_at",80)).replace("Z","+00:00"))
    first = first.astimezone(timezone.utc)
    interval = data.get("interval")
    if interval not in (12,24,48):
        raise ValueError("Choose 12, 24 or 48 hours.")
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        rows = db.execute("""SELECT m.metadata, a.clip_id, p.id AS grant_id FROM media_assets m
            JOIN permissions p ON p.asset_id=m.asset_id JOIN auto_edits a ON a.permission_id=p.id
            WHERE json_extract(m.metadata,'$.series.id')=? ORDER BY json_extract(m.metadata,'$.series.number')""",
            (season_id,)).fetchall()
        if not rows:
            raise ValueError("Unknown series.")
        results = []
        for index,row in enumerate(rows):
            series = json.loads(row["metadata"])["series"]
            if len(rows)!=series["total"] or series["number"]!=index+1 or not row["clip_id"]:
                raise ValueError("All episodes must be ready before scheduling.")
            if data.get("platforms")!=series["platforms"]:
                raise ValueError("Review your series destinations.")
            request = dict(data,clip_id=row["clip_id"],permission_id=row["grant_id"],
                           scheduled_at=(first+timedelta(hours=index*interval)).isoformat())
            saved,_ = save_distribution(request,db)
            results.extend(saved)
        return results


def save_distribution(data,transaction=None):
    from contextlib import nullcontext
    clip_id = required(data, "clip_id", 80)
    permission_id = required(data, "permission_id", 80)
    if not isinstance(data,dict): raise ValueError("Expected a publishing request")
    platforms = data.get("platforms", [data.get("platform")])
    if (not isinstance(platforms, list) or not platforms or
        any(not isinstance(p, str) or p not in DISTRIBUTION_PLATFORMS for p in platforms)
        or len(set(platforms)) != len(platforms)):
        raise ValueError("Choose distinct supported destinations.")
    if data.get("scope_confirmed") is not True:
        raise ValueError("Review the grant for every destination.")
    raw_time = validate_expiry(required(data, "scheduled_at", 80))
    scheduled = datetime.fromisoformat(raw_time.replace("Z", "+00:00")).astimezone(timezone.utc)
    if scheduled <= datetime.now(timezone.utc):
        raise ValueError("Choose a publishing time in the future.")
    armed = data.get("publish_publicly") is True
    results = []
    with (nullcontext(transaction) if transaction is not None else connect()) as db:
        if transaction is None:
            db.execute("BEGIN IMMEDIATE")
        clip = db.execute("SELECT * FROM clips WHERE id=?", (clip_id,)).fetchone()
        if not clip:
            raise ValueError("Clip not found.")
        permission = db.execute("SELECT * FROM permissions WHERE id=?", (permission_id,)).fetchone()
        for platform in platforms:
            reason = distribution_block_reason(db, clip, permission, platform, scheduled)
            if reason:
                raise PermissionError(reason)
            target = publishing.destination(platform)
            if armed and platform=="Facebook" and clip["end_seconds"]-clip["start_seconds"]>90:
                raise ValueError("Select a clip up to 90 seconds for Facebook Reels.")
            if armed and (not target or not isinstance(data.get("targets"),dict) or data["targets"].get(platform) != target):
                raise PermissionError("Review the current publishing profile before scheduling.")
            existing = db.execute("SELECT * FROM distribution_requests WHERE clip_id=? AND platform=?",
                                  (clip_id, platform)).fetchone()
            if existing and not existing["cancelled_at"]:
                raise FileExistsError("An active request already exists for " + platform)
            if existing:
                request_id = existing["id"]
                db.execute("UPDATE distribution_requests SET permission_id=?,scheduled_at=?,cancelled_at=NULL WHERE id=?",
                           (permission_id, scheduled.isoformat(), request_id))
            else:
                request_id = add_record("distribution_requests", {
                    "clip_id": clip_id, "permission_id": permission_id, "platform": platform,
                    "scheduled_at": scheduled.isoformat()}, db)["id"]
            if armed:
                db.execute("INSERT INTO dispatches(request_id,target,state) VALUES(?,?,'scheduled')",
                           (request_id, json.dumps(target)))
            row = db.execute("SELECT * FROM distribution_requests WHERE id=?", (request_id,)).fetchone()
            results.append(distribution_request_view(db, row))
    return (results if "platforms" in data else results[0]), (200 if existing and len(results)==1 else 201)


def dispatch_due():
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT r.*,d.target FROM distribution_requests r JOIN dispatches d ON r.id=d.request_id
            WHERE d.state='scheduled' AND r.cancelled_at IS NULL AND r.scheduled_at<=?
            ORDER BY r.scheduled_at LIMIT 1""", (datetime.now(timezone.utc).isoformat(),)).fetchone()
        if not row:
            return False
        target = publishing.destination(row["platform"])
        view = distribution_request_view(db, row)
        if view["status"] != "scheduled" or target != json.loads(row["target"]):
            db.execute("UPDATE dispatches SET state='paused' WHERE request_id=?", (row["id"],))
            return True
        clip = db.execute("SELECT clips.*,p.description,p.keywords FROM clips LEFT JOIN post_copy p ON p.clip_id=clips.id WHERE clips.id=?", (row["clip_id"],)).fetchone()
        db.execute("UPDATE dispatches SET state='sending' WHERE request_id=?", (row["id"],))
    try:
        receipt = publishing.send(clip, row["platform"], target, row["id"])
        state = "accepted"
    except Exception:
        state, receipt = "unconfirmed", ""
    with connect() as db:
        db.execute("UPDATE dispatches SET state=?,receipt=? WHERE request_id=?", (state, receipt, row["id"]))
    return True


def publishing_worker():
    while True:
        try:
            if dispatch_due():
                continue
        except (OSError, sqlite3.Error, ValueError):
            print("Publishing queue unavailable. Check local storage.", flush=True)
        time.sleep(10)


def render_clip(clip_id):
    """Render via locally installed ffmpeg. Never reports success before output validation."""
    ffmpeg = media_binary("ffmpeg")
    with connect() as db:
        clip = rowdict(db.execute("SELECT * FROM clips WHERE id=?", (clip_id,)).fetchone())
    if not clip:
        raise ValueError("Clip not found")
    source = Path(clip["source_path"]).resolve()
    if not source.is_relative_to(UPLOAD_DIR.resolve()):
        raise ValueError("Source path is outside the managed upload directory")
    if not active_asset_permission(source.name):
        message="An active approved rights record is required for rendering"
        with connect() as db: db.execute("UPDATE clips SET status='blocked',error=? WHERE id=?",(message,clip_id))
        return {"status":"blocked","error":message}
    if clip.get("campaign_id") and not campaign_is_accepted(clip["campaign_id"]):
        message="Campaign is no longer eligible or accepted, or its source rights are inactive"
        with connect() as db: db.execute("UPDATE clips SET status='blocked',error=? WHERE id=?",(message,clip_id))
        return {"status":"blocked","error":message}
    if clip.get("campaign_id") and not active_campaign_asset_permission(source.name,clip["campaign_id"]):
        message="The uploaded asset lacks an active permission linked to this campaign's authorized source"
        with connect() as db: db.execute("UPDATE clips SET status='blocked',error=? WHERE id=?",(message,clip_id))
        return {"status":"blocked","error":message}
    if not ffmpeg:
        with connect() as db:
            db.execute("UPDATE clips SET status='blocked',error=? WHERE id=?", ("Local ffmpeg is not installed; rendering unavailable", clip_id))
        return {"status": "blocked", "error": "Local ffmpeg is not installed; rendering unavailable"}
    valid,validation=check_video(source)
    if not valid:
        with connect() as db: db.execute("UPDATE clips SET status='failed',error=? WHERE id=?",(validation,clip_id))
        return {"status":"failed","error":validation}
    source_metadata=probe_media(source)
    if clip["start_seconds"]<0 or clip["start_seconds"]>=source_metadata["duration_seconds"]:
        raise ValueError("Clip start is outside the source video's duration")
    duration=min(clip["end_seconds"],source_metadata["duration_seconds"])-clip["start_seconds"]
    if duration<1 or duration>120: raise ValueError("Clip duration is outside the supported 1–120 second range")
    duration = clip["end_seconds"] - clip["start_seconds"]
    output = UPLOAD_DIR / f"{clip_id}-vertical.mp4"
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-y", "-ss", str(clip["start_seconds"]), "-i", str(source), "-t", str(duration), "-map", "0:v:0", "-map", "0:a:0?", "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output)]
    try:
        with connect() as db:
            ranked = db.execute("SELECT 1 FROM ranked_cuts WHERE clip_id=?", (clip_id,)).fetchone()
            automatic = ranked or db.execute("SELECT 1 FROM auto_edits WHERE clip_id=?", (clip_id,)).fetchone()
            transcript = db.execute("SELECT segments FROM media_transcripts WHERE asset_id=?", (source.name,)).fetchone()
            variant=learning.assign(db,clip_id) if automatic else 'base'
        with tempfile.TemporaryDirectory(prefix="clipit-edit-") as folder:
            burned = automatic and editing.apply_effects(cmd, clip, transcript, folder, source_metadata["has_audio"],variant=variant)
            if ranked and not burned:
                raise ValueError("Ranked clips require timed captions.")
            subprocess.run(cmd, check=True, capture_output=True, timeout=600, cwd=folder)
        valid, message = check_video(output)
        if not valid:
            raise ValueError(message)
        quality_ok,quality_message=verify_vertical_video(output,duration,expected_audio=bool(source_metadata["has_audio"] or (automatic and os.getenv("CLIPIT_LICENSED_MUSIC"))))
        if quality_ok is not True: raise ValueError(quality_message)
        if automatic:
            quality_message += " · " + ("Captions embedded" if burned else "No embedded captions")
            quality_message += " · " + learning.LABELS[variant] + " · " + media_review.review(output)
        with connect() as db:
            db.execute("UPDATE clips SET output_path=?,status='needs_review',quality='passed',error=? WHERE id=?", (str(output),quality_message,clip_id))
        return {"status": "rendered", "path": str(output),"quality":"passed","message":quality_message}
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        output.unlink(missing_ok=True)
        with connect() as db:
            db.execute("UPDATE clips SET status='failed',error=? WHERE id=?", (str(exc)[:500], clip_id))
        return {"status": "failed", "error": str(exc)[:500]}

class Handler(BaseHTTPRequestHandler):
    server_version = "ClipitLive/0.1"

    def end_headers(self):
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Permissions-Policy","camera=(), microphone=(), geolocation=()")
        super().end_headers()

    def log_message(self, fmt, *args):
        print(f"[{now()}] {self.address_string()} {fmt % args}")

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        try:
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # A navigation can cancel in-flight dashboard polls.
            self.close_connection = True

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_BODY: raise ValueError("Request body too large")
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw)
        if not isinstance(data, dict): raise ValueError("JSON body must be an object")
        return data

    def auth_token(self):
        return os.environ.get("CLIPIT_AUTH_TOKEN", "")

    def authenticated(self):
        expected=self.auth_token()
        if not expected: return True
        authorization=self.headers.get("Authorization", "")
        supplied=authorization[7:] if authorization.startswith("Bearer ") else ""
        if supplied: return hmac.compare_digest(supplied,expected)
        cookies=self.headers.get("Cookie", "")
        for part in cookies.split(";"):
            name,sep,value=part.strip().partition("=")
            if not sep or name!="clipit_session": continue
            expiry,separator,signature=value.partition(".")
            if not separator or not expiry.isdigit() or int(expiry)<=int(time.time()): return False
            expected_signature=hmac.new(expected.encode(),expiry.encode(),hashlib.sha256).hexdigest()
            return hmac.compare_digest(signature,expected_signature)
        return False

    def require_auth(self):
        if self.auth_token() and not self.authenticated():
            self.send_json({"error":"Authentication required"},401)
            return False
        return True

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/auth/status":
            self.send_json({"required":bool(self.auth_token()),"authenticated":self.authenticated()}); return
        if path.startswith("/api/") and path not in {"/api/health", "/api/health/startup"} and not self.require_auth(): return
        if path == "/api/hq/tools":
            query=parse_qs(urlparse(self.path).query)
            page=query.get("page",["0"])[0]
            offset=int(page)*15 if re.fullmatch(r"[0-9]{1,4}",page) else 0
            data=hq_work.search(query.get("q",[""])[0][:100],offset)
            entries=hq_work.library()
            projects=sum(1 for _,skill,_ in entries if not skill)
            self.send_json(dict(data,projects=projects,skills=len(entries)-projects))
            return
        if re.fullmatch(r"/api/hq/design/[a-f0-9-]{36}",path):
            target=DATA_DIR/"design"/(path.split("/")[-1]+".mp4")
            if not target.is_file():
                self.send_json({"error":"Design unavailable"},404)
                return
            self.send_response(200)
            self.send_header("Content-Type","video/mp4")
            self.send_header("Content-Length",str(target.stat().st_size))
            self.send_header("Content-Disposition",'attachment; filename="HQ-design.mp4"')
            self.end_headers()
            with target.open("rb") as file:
                shutil.copyfileobj(file,self.wfile)
            return
        if path == "/api/health/startup":
            try:
                with connect() as db:
                    storage_ok=db.execute("PRAGMA quick_check").fetchone()[0]=="ok"
            except sqlite3.Error:
                storage_ok=False
            self.send_json({"ok":storage_ok,"app":"CLIPIT LIVE"}, 200 if storage_ok else 503); return
        if path == "/api/health":
            ffmpeg_installed=bool(media_binary("ffmpeg"))
            ffprobe_installed=bool(media_binary("ffprobe"))
            media_operational,media_test_detail=media_toolchain_self_test()
            try:
                with connect() as db:
                    storage_ok=db.execute("PRAGMA quick_check").fetchone()[0]=="ok"
            except sqlite3.Error:
                storage_ok=False
            storage_state="operational" if storage_ok else "unavailable"
            self.send_json({
                "ok":storage_ok,"app":"CLIPIT LIVE","mode":"local",
                "ffmpeg":ffmpeg_installed,"ffprobe":ffprobe_installed,
                "authentication_required":bool(self.auth_token()),
                "capabilities":{
                    "application":{"state":"operational","detail":"HTTP health endpoint responded"},
                    "persistent_storage":{"state":storage_state,"detail":"SQLite quick_check passed" if storage_ok else "SQLite health check failed"},
                    "manual_sources_and_campaigns":{"state":storage_state if storage_ok else "blocked","detail":"Local source/campaign records plus configured read-only RSS metadata discovery"},
                    "live_discovery":{"state":"operational" if DISCOVERY_THREAD and DISCOVERY_THREAD.is_alive() else "ready","detail":"Configured public HTTPS RSS and YouTube channel feeds are polled every 30 minutes; items remain rights-review only"},
                    "ffmpeg":{"state":"installed" if ffmpeg_installed else "unavailable","operational":media_operational,"detail":media_test_detail},
                    "ffprobe":{"state":"installed" if ffprobe_installed else "unavailable","operational":media_operational,"detail":media_test_detail},
                    "automatic_captions":{"state":"operational" if speech_model_ready() else "download required" if speech_model_available() else "unavailable","detail":"Free multilingual tiny Whisper model is cached for local CPU transcription" if speech_model_ready() else "Free local transcription will cache its model on the first rights-approved task" if speech_model_available() else "Install requirements-asr.txt for local transcription; manual WebVTT captions remain available"},
                    "video_rendering":{"state":"operational" if media_operational else "blocked","operational":media_operational,"detail":media_test_detail},
                    "background_processing":{"state":"operational" if WORKER_THREAD and WORKER_THREAD.is_alive() else "unavailable","detail":"Persistent SQLite video task queue is running" if WORKER_THREAD and WORKER_THREAD.is_alive() else "No worker is running"},
                    "publishing":{"state":"configured" if any(map(publishing.destination,publishing.CHANNELS)) else "unavailable","detail":"Live publishing requires a secured profile and explicit per-request approval"},
                },
                "timestamp":now(),
            }); return
        if path == "/api/distribution-requests":
            with connect() as db:
                requests = db.execute("SELECT * FROM distribution_requests ORDER BY cancelled_at IS NOT NULL, scheduled_at DESC LIMIT 500").fetchall()
                rows = [distribution_request_view(db, request) for request in requests]
            self.send_json(rows); return
        if path == "/api/research":
            with connect() as db:
                self.send_json(seo.overview(db))
            return
        if path == "/api/learning":
            with connect() as db:
                report=learning.report(db)
                report["clips"]=[dict(r) for r in db.execute("""SELECT c.id,c.title,e.variant,e.reason
                    FROM experiments e JOIN clips c ON c.id=e.clip_id
                    WHERE c.status='approved' AND c.quality='passed' ORDER BY e.rowid DESC""")]
                report["recent"]=[dict(r) for r in db.execute("""SELECT p.*,c.title FROM performance p
                    JOIN clips c ON c.id=p.clip_id ORDER BY updated DESC LIMIT 10""")]
            report["trypost"]=bool(os.getenv("CLIPIT_TRYPOST_KEY"))
            report["sync"]=insights.STATUS if os.getenv("CLIPIT_ANALYTICS")=="1" else None
            self.send_json(report); return
        if path == "/api/publishing":
            self.send_json({name: publishing.destination(name) for name in publishing.CHANNELS}); return
        if path == "/api/connections/youtube":
            self.send_json(youtube_connection.status(len(self.auth_token()) >= 32)); return
        if path == "/api/adapters":
            self.send_json([{"kind":a.kind,"label":a.label,"status":"available" if a.configured else "not_connected","manual_entry":a.kind=="manual","discovery_enabled":bool(a.supports_discovery and a.configured)} for a in SOURCE_ADAPTERS.values()]); return
        if path == "/api/discoveries":
            with connect() as db:
                rows=[decorate_discovery(r,db) for r in db.execute("SELECT d.*,s.name AS source_name,s.kind AS source_kind FROM discoveries d JOIN sources s ON s.id=d.source_id ORDER BY COALESCE(NULLIF(d.published_at,''),d.discovered_at) DESC,d.discovered_at DESC LIMIT 500").fetchall()]
            self.send_json(rows); return
        if path == "/api/source-permissions":
            with connect() as db:
                rows=[dict(r) for r in db.execute("SELECT p.*,s.name AS source_name FROM source_permissions p JOIN sources s ON s.id=p.source_id ORDER BY p.captured_at DESC,p.created_at DESC LIMIT 500").fetchall()]
            for permission in rows:
                if permission["permission_type"] in {"unknown","restricted"}: permission["effective_status"]=permission["permission_type"]
                elif permission["status"]=="approved" and permission["expires_at"] and not source_permission_valid(permission): permission["effective_status"]="expired"
                else: permission["effective_status"]=permission["status"]
            self.send_json(rows); return
        if path == "/api/sources":
            with connect() as db:
                rows=[dict(r) for r in db.execute("SELECT * FROM sources ORDER BY created_at DESC LIMIT 500").fetchall()]
                for source in rows:
                    rights=db.execute("SELECT * FROM permissions WHERE source_id=? ORDER BY created_at DESC",(source["id"],)).fetchall()
                    active=next((r for r in rights if permission_is_active(r)),None)
                    latest=rights[0] if rights else None
                    source["authorized"]=int(bool(active))
                    source["rights_status"]="approved" if active else ("expired" if latest and latest["status"]=="approved" else latest["status"] if latest else "unverified")
                    source["permission_expires_at"]=active["expires_at"] if active else latest["expires_at"] if latest else ""
            self.send_json(rows); return
        if path == "/api/campaigns":
            with connect() as db:
                rows=[campaign_with_status(rowdict(row),db) for row in db.execute("SELECT * FROM campaigns ORDER BY created_at DESC LIMIT 500").fetchall()]
            self.send_json(rows); return
        if path == "/api/summary":
            with connect() as db:
                board = opportunities.overview(db)
                auto_edit = bool(db.execute("SELECT auto_edit FROM hq_policy").fetchone()[0])
                counts = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("sources", "campaigns", "clips", "tasks", "approvals", "permissions")}
                totals = db.execute("SELECT task_id,kind,record_type,verification,status,SUM(amount_cents) AS cents FROM ledger WHERE amount_cents IS NOT NULL GROUP BY task_id,kind,record_type,verification,status").fetchall()
                health = db.execute("SELECT status,COUNT(*) AS n FROM tasks GROUP BY status").fetchall()
            amounts = {"revenue":0,"expense":0,"fee":0,"payout":0,"simulated_revenue":0,"simulated_expense":0,"simulated_fee":0,"simulated_payout":0}
            jobs = {}
            pending_payouts = 0
            for row in totals:
                cents = row["cents"] or 0
                if row["record_type"] == "simulated":
                    amounts[f"simulated_{row['kind']}"] += cents
                if row["record_type"] == "actual" and row["kind"] == "payout" and row["status"] in {"pending","approved"}:
                    pending_payouts += cents
                if row["record_type"] != "actual" or row["verification"] != "verified":
                    continue
                task_id = row["task_id"]
                if task_id:
                    job = jobs.setdefault(task_id, {"profit":0,"payout":0})
                if row["kind"] == "revenue" and row["status"] in {"approved","paid","recorded"}:
                    amounts["revenue"] += cents
                    if task_id: job["profit"] += cents
                elif row["kind"] in {"expense","fee"} and row["status"] in {"paid","recorded"}:
                    amounts[row["kind"]] += cents
                    if task_id: job["profit"] -= cents
                elif row["kind"] == "payout" and row["status"] == "paid":
                    amounts["payout"] += cents
                    if task_id: job["payout"] += cents
            revenue = amounts["revenue"]; expense = amounts["expense"]; fees = amounts["fee"]
            self.send_json({"clock":hq_clock.STATUS,"motion_ready":hq_work.motion_export.ready(),"opportunities":board,"jobs":jobs,"auto_edit":auto_edit,"supervisor": MANAGER.snapshot() if MANAGER else None, "counts": counts, "revenue_cents": revenue, "expenses_cents": expense, "fees_cents": fees, "profit_cents": revenue-expense-fees, "payouts_cents": amounts["payout"], "pending_payout_cents": pending_payouts, "simulated_revenue_cents": amounts["simulated_revenue"], "simulated_expenses_cents": amounts["simulated_expense"], "simulated_fees_cents": amounts["simulated_fee"], "simulated_payouts_cents": amounts["simulated_payout"], "task_status": {r["status"]: r["n"] for r in health}, "currency": "USD", "note": "Profit includes only evidence-backed actual records in recognized statuses. Legacy, unverified, simulated, and pending amounts are excluded."}); return
        if path == "/api/library/sound":
            name=parse_qs(urlparse(self.path).query).get("name",[""])[0]
            sound=library.effects(DATA_DIR).get(name)
            if not sound:
                self.send_error(404); return
            self.send_response(200)
            self.send_header("Content-Type","audio/wav")
            self.send_header("Content-Length",str(sound.stat().st_size))
            self.send_header("Cache-Control","private, no-store")
            self.end_headers()
            with sound.open("rb") as audio:
                shutil.copyfileobj(audio,self.wfile)
            return
        if path == "/api/library":
            self.send_json(dict(providers={p:library.missing(p) for p in library.KEYS},
                                sounds=list(library.effects(DATA_DIR)))); return
        if path == "/api/footage":
            self.send_json(list(originals.catalog(DATA_DIR))); return
        if path == "/api/uploads":
            files=[]
            if UPLOAD_DIR.exists():
                for item in UPLOAD_DIR.iterdir():
                    if item.is_file() and item.suffix.lower() in VIDEO_EXTS and not item.name.endswith("-vertical.mp4"):
                        with connect() as db:
                            permission=rowdict(db.execute("SELECT id,status,expires_at FROM permissions WHERE asset_id=? ORDER BY created_at DESC LIMIT 1",(item.name,)).fetchone())
                            asset=rowdict(db.execute("SELECT metadata FROM media_assets WHERE asset_id=?",(item.name,)).fetchone())
                            transcript=db.execute("SELECT language FROM media_transcripts WHERE asset_id=?",(item.name,)).fetchone()
                        rights_status=permission["status"] if permission else "unverified"
                        if permission and rights_status=="approved" and not permission_is_active(permission): rights_status="expired"
                        files.append({"id":item.name,"filename":item.name,"bytes":item.stat().st_size,"metadata":json.loads(asset["metadata"]) if asset else None,"transcribed":bool(transcript),"transcript_language":transcript["language"] if transcript else None,"permission_id":permission["id"] if permission else None,"rights_status":rights_status,"permission_expires_at":permission["expires_at"] if permission else ""})
            self.send_json(sorted(files,key=lambda x:x["filename"])); return
        if path == "/api/moments":
            asset_id=parse_qs(urlparse(self.path).query).get("source_id",[""])[0]
            with connect() as db:
                rows=db.execute("SELECT seconds,score,signals,method,created_at FROM media_moments WHERE asset_id=? ORDER BY score DESC,seconds",(asset_id,)).fetchall()
            self.send_json([{"seconds":row["seconds"],"score":row["score"],"signals":json.loads(row["signals"]),"method":row["method"],"created_at":row["created_at"]} for row in rows]); return
        if path == "/api/permissions":
            with connect() as db: rows=[dict(r) for r in db.execute("SELECT p.*,s.name AS source_name FROM permissions p LEFT JOIN sources s ON s.id=p.source_id ORDER BY p.created_at DESC LIMIT 500").fetchall()]
            for permission in rows:
                permission["effective_status"]="expired" if permission["status"]=="approved" and not permission_is_active(permission) else permission["status"]
            self.send_json(rows); return
        if path == "/api/submissions":
            with connect() as db: rows=[dict(r) for r in db.execute("SELECT * FROM submissions ORDER BY created_at DESC LIMIT 500").fetchall()]
            self.send_json(rows); return
        if path == "/api/reconciliations":
            with connect() as db: rows=[dict(r) for r in db.execute("SELECT r.*,l.reference AS payout_reference FROM reconciliations r JOIN ledger l ON l.id=r.payout_id ORDER BY r.created_at DESC LIMIT 500").fetchall()]
            self.send_json(rows); return
        # Media and caption files can contain private creator content. Keep
        # them behind the same session gate as the API when auth is enabled.
        if path.startswith("/media/") and not self.require_auth(): return
        if path.startswith("/media/"):
            clip_id=Path(path.removeprefix("/media/")).stem
            with connect() as db: clip=rowdict(db.execute("SELECT output_path,caption,start_seconds,end_seconds,source_path,campaign_id FROM clips WHERE id=?",(clip_id,)).fetchone())
            if not clip or not clip["output_path"]: self.send_error(404); return
            if not active_asset_permission(Path(clip["source_path"]).name): self.send_error(403,"Active rights approval required"); return
            if clip.get("campaign_id") and (not campaign_is_accepted(clip["campaign_id"]) or not active_campaign_asset_permission(Path(clip["source_path"]).name,clip["campaign_id"])): self.send_error(403,"Active campaign and source-linked rights approval required"); return
            if path.endswith(".vtt"):
                duration=max(0,float(clip["end_seconds"])-float(clip["start_seconds"]))
                cues=[]
                if clip["caption"].strip():
                    cues.append((0,duration,clip["caption"]))
                else:
                    asset_id=Path(clip["source_path"]).name
                    with connect() as db: transcript=db.execute("SELECT segments FROM media_transcripts WHERE asset_id=?",(asset_id,)).fetchone()
                    if transcript:
                        group=[]
                        def flush_caption_words():
                            if group:
                                start=max(0,float(group[0]["start"])-float(clip["start_seconds"]))
                                end=min(duration,float(group[-1]["end"])-float(clip["start_seconds"]))
                                text=" ".join(word["text"] for word in group)
                                if end>start: cues.append((start,end,text))
                                group.clear()
                        for segment in json.loads(transcript["segments"]):
                            absolute_start=float(segment["start"]); absolute_end=float(segment["end"])
                            if absolute_start<float(clip["start_seconds"]) or absolute_end>float(clip["end_seconds"]):
                                flush_caption_words(); continue
                            group.append(segment)
                            if len(group)>=5 or re.search(r"[.!?][\"']?$",segment["text"].strip()): flush_caption_words()
                        flush_caption_words()
                lines=["WEBVTT"]
                for index,(start,end,text) in enumerate(cues,1):
                    lines.extend(["",str(index),f"{webvtt_timestamp(start)} --> {webvtt_timestamp(end)}",webvtt_escape(text)])
                body=("\n".join(lines)+"\n").encode()
                self.send_response(200); self.send_header("Content-Type","text/vtt; charset=utf-8"); self.send_header("Content-Length",str(len(body))); self.send_header("X-Content-Type-Options","nosniff"); self.end_headers(); self.wfile.write(body); return
            target=Path(clip["output_path"]).resolve()
            if not target.is_relative_to(UPLOAD_DIR.resolve()) or not target.is_file(): self.send_error(404); return
            self.send_response(200); self.send_header("Content-Type","video/mp4"); self.send_header("Content-Length",str(target.stat().st_size)); self.send_header("X-Content-Type-Options","nosniff"); self.send_header("Accept-Ranges","bytes"); self.end_headers()
            with target.open("rb") as stream: shutil.copyfileobj(stream,self.wfile)
            return
        if path.startswith("/api/"):
            table = {"sources": "sources", "campaigns": "campaigns", "clips": "clips", "ledger": "ledger", "tasks": "tasks", "approvals": "approvals", "permissions":"permissions"}.get(path.removeprefix("/api/"))
            if table:
                query = ("SELECT clips.*, ranked_cuts.score AS highlight_score,p.description,p.keywords,p.signals FROM clips LEFT JOIN ranked_cuts ON ranked_cuts.clip_id=clips.id LEFT JOIN post_copy p ON p.clip_id=clips.id"
                         if table=="clips" else f"SELECT * FROM {table}")
                with connect() as db:
                    rows = [dict(r) for r in db.execute(query+" ORDER BY created_at DESC LIMIT 500")]
                if table=="tasks":
                    for row in rows:
                        for field in ("payload","result"):
                            try: row[field]=json.loads(row[field])
                            except (TypeError,json.JSONDecodeError): row[field]={}
                self.send_json(rows); return
            self.send_json({"error": "Not found"}, 404); return
        self.serve_static(path)

    def serve_static(self, path):
        pages = {"/command", "/discover", "/clips", "/distribution", "/profit", "/operations", "/hq"}
        rel = "index.html" if path == "/" or path.removesuffix("/") in pages else path.lstrip("/")
        target = (ROOT / "web" / rel).resolve()
        webroot = (ROOT / "web").resolve()
        if not target.is_relative_to(webroot) or not target.is_file():
            self.send_error(404); return
        content = target.read_bytes(); self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(target))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(content))); self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; media-src 'self' blob:; style-src 'self'; script-src 'self'; connect-src 'self'")
        self.end_headers(); self.wfile.write(content)

    def do_POST(self):
        path = urlparse(self.path).path
        origin=self.headers.get("Origin")
        forwarded_host=self.headers.get("X-Forwarded-Host","").split(",",1)[0].strip()
        expected_host=forwarded_host or self.headers.get("Host","")
        if origin and urlparse(origin).netloc.lower()!=expected_host.lower():
            self.send_json({"error":"Cross-origin requests are not allowed"},403); return
        try:
            if path == "/api/auth/session":
                expected=self.auth_token()
                if not expected:
                    self.send_json({"error":"Authentication is not configured"},409); return
                supplied=self.read_json().get("token", "")
                if not isinstance(supplied,str) or not hmac.compare_digest(supplied,expected):
                    self.send_json({"error":"Invalid access token"},401); return
                secure="; Secure" if urlparse(origin or "").scheme=="https" or self.headers.get("X-Forwarded-Proto","").split(",",1)[0].strip().lower()=="https" else ""
                expiry=str(int(time.time())+28800); signature=hmac.new(expected.encode(),expiry.encode(),hashlib.sha256).hexdigest()
                self.send_response(204); self.send_header("Set-Cookie",f"clipit_session={expiry}.{signature}; Path=/; HttpOnly; SameSite=Strict; Max-Age=28800{secure}"); self.send_header("Cache-Control","no-store"); self.end_headers(); return
            if path == "/api/auth/logout":
                secure="; Secure" if urlparse(origin or "").scheme=="https" or self.headers.get("X-Forwarded-Proto","").split(",",1)[0].strip().lower()=="https" else ""
                self.send_response(204); self.send_header("Set-Cookie",f"clipit_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0{secure}"); self.send_header("Cache-Control","no-store"); self.end_headers(); return
            if path.startswith("/api/") and not self.require_auth(): return
            if path == "/api/hq/assign":
                data=self.read_json()
                with connect() as db:
                    task_id=hq_work.submit(db,data,add_record)
                self.send_json({"task_id":task_id},202)
                return
            if path == "/api/hq/leads":
                data=self.read_json()
                with connect() as db:
                    decision=opportunities.decide(db,required(data,"id",32),required(data,"choice",16),add_record)
                self.send_json(decision)
                return
            if path == "/api/hq/policy":
                enabled = self.read_json().get("auto_edit")
                if type(enabled) is not bool:
                    raise ValueError("Choose whether to edit newly approved uploads.")
                with connect() as db:
                    db.execute("UPDATE hq_policy SET auto_edit=? WHERE id=1", (enabled,))
                self.send_json({"auto_edit":enabled})
                return
            if path == "/api/series/schedule":
                try:
                    self.send_json(schedule_season(self.read_json()),201)
                except FileExistsError as exc:
                    self.send_json({"error":str(exc)},409)
                return
            if path == "/api/learning":
                d=self.read_json()
                with connect() as db:
                    if type(d.get("enabled")) is bool:
                        db.execute("UPDATE learning_settings SET enabled=?",(int(d["enabled"]),))
                    else:
                        evidence=required(d,"evidence",1000)
                        if not https_evidence(evidence) or d.get("confirmed") is not True:
                            raise ValueError("Confirm publication and supply an HTTPS analytics link.")
                        learning.record(db,required(d,"clip_id",80),required(d,"platform",20),
                            d.get("views"),d.get("likes"),d.get("held"),d.get("completed"),evidence,"reported")
                self.send_json({"saved":True}); return
            if path == "/api/library/search":
                d=self.read_json()
                self.send_json(library.search(d.get("provider"),d.get("query",""))); return
            if path == "/api/library/save":
                d=self.read_json()
                if d.get("licensed") is not True:
                    raise ValueError("Review the source terms before saving.")
                self.send_json(library.save(d.get("key"),DATA_DIR,media_binary("ffmpeg")),201); return
            if path == "/api/research":
                d=self.read_json()
                if d.get("action")=="refresh":
                    seo.refresh(connect,force=True)
                elif d.get("action")=="import":
                    rows=seo.parse_csv(d.get("csv"))
                    with connect() as db:
                        seo.save(db,"OpenSEO CSV",rows)
                else:
                    raise ValueError("Choose refresh or import.")
                with connect() as db:
                    self.send_json(seo.overview(db))
                return
            if path in ("/api/audition","/api/draft-copy"):
                d=self.read_json()
                kind=required(d,"kind",50)
                script=required(d,"script",1500)
                if d.get("humanize",True):
                    script=humanizer.polish(script,kind)
                if path=="/api/draft-copy":
                    if kind==story_engine.MODE:
                        script=story_engine.spoken(story_engine.plan(script))
                    with connect() as db:
                        self.send_json(seo.draft(script,seo.research(db)))
                    return
                with tempfile.TemporaryDirectory() as tmp:
                    audio=Path(tmp)/"voice.wav"
                    duration,(low,high)=originals.audition(kind,script,audio)
                    self.send_response(200)
                    self.send_header("Content-Type","audio/wav")
                    self.send_header("Cache-Control","no-store")
                    self.send_header("Content-Length",str(audio.stat().st_size))
                    self.send_header("X-Voice-Timing",json.dumps([duration,low,high]))
                    self.end_headers()
                    with audio.open("rb") as src:
                        shutil.copyfileobj(src,self.wfile)
                return
            if path == "/api/post-copy":
                with connect() as db:
                    seo.edit(db,self.read_json())
                self.send_json({"saved":True}); return
            if path == "/api/trypost/metrics":
                result=creator_tools.trypost(self.read_json().get("post"))
                if not https_evidence(result["evidence"]):
                    raise ValueError("Missing valid published post URL.")
                self.send_json(result); return
            if path == "/api/humanize":
                d = self.read_json()
                script = required(d,"script",1500)
                if d.get("hook"):
                    with connect() as db:
                        lab=learning.report(db)
                    revised=humanizer.suggest(script,d.get("mode","auto"),lab["leader"] if lab["enabled"] else "base")
                else:
                    revised=humanizer.polish(script,d.get("kind"))
                self.send_json({"script":revised}); return
            if path == "/api/story-preview":
                from cinema_preview import preview
                d = self.read_json()
                script = humanizer.polish(d.get("script"),story_engine.MODE) if d.get("humanize",True) else d.get("script")
                if not speech_model_ready():
                    raise ValueError("Prepare local Whisper captions before rendering a preview.")
                with tempfile.TemporaryDirectory() as folder:
                    movie = Path(folder) / "preview.mp4"
                    try:
                        preview(script, movie)
                    except (ImportError, OSError, subprocess.SubprocessError) as exc:
                        raise ValueError("Preview failed. Check local voice, renderer and FFmpeg setup.") from exc
                    self.send_response(200)
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Type", "video/mp4")
                    self.send_header("Content-Length", str(movie.stat().st_size))
                    self.end_headers()
                    with movie.open("rb") as stream:
                        shutil.copyfileobj(stream, self.wfile)
                return
            if path == "/api/story-plan":
                d = self.read_json()
                shots = story_engine.plan(humanizer.polish(d.get("script"),story_engine.MODE) if d.get("humanize",True) else d.get("script"))
                if shots[0].get("style") == "ai":
                    import director
                    director.design(shots)
                self.send_json(shots); return
            if path == "/api/series":
                self.send_json(queue_series(self.read_json()),202); return
            if path == "/api/import-video":
                self.send_json(import_media_link(self.read_json()),201); return
            if path == "/api/originals":
                self.send_json(create_original(self.read_json()), 201); return
            if path == "/api/source-permissions":
                d=self.read_json(); source_id=d.get("source_id")
                if not isinstance(source_id,str) or not source_id: raise ValueError("source_id is required")
                with connect() as db: source=rowdict(db.execute("SELECT * FROM sources WHERE id=?",(source_id,)).fetchone())
                if not source: raise ValueError("Unknown source")
                permission_type=d.get("permission_type","unknown")
                if permission_type not in SOURCE_PERMISSION_TYPES: raise ValueError("Unsupported permission_type")
                evidence_url=str(d.get("evidence_url", ""))[:1000]
                evidence_text=str(d.get("evidence_text", ""))[:4000]
                if evidence_url and not https_evidence(evidence_url): raise ValueError("Evidence URL must be HTTPS")
                if permission_type in {"clipping_allowed","campaign"} and not (evidence_url or evidence_text.strip()): raise ValueError("Allowed permissions require evidence URL or evidence text")
                captured_at=str(d.get("captured_at") or now())
                try:
                    captured_dt=datetime.fromisoformat(captured_at.replace("Z","+00:00"))
                    if not captured_dt.tzinfo: raise ValueError("captured_at must include a timezone")
                except (TypeError,ValueError) as exc: raise ValueError("captured_at must be an ISO 8601 date and time with timezone") from exc
                expires_at=validate_expiry(d.get("expires_at", ""))
                record=add_record("source_permissions",{"source_id":source_id,"creator":str(d.get("creator") or source["name"])[:160],"permission_type":permission_type,"evidence_url":evidence_url,"evidence_text":evidence_text,"captured_at":captured_dt.astimezone(timezone.utc).isoformat(timespec="seconds"),"expires_at":expires_at,"status":"pending","decided_at":""})
                self.send_json(record,201); return
            if path.startswith("/api/source-permissions/") and path.endswith("/decide"):
                permission_id=path.split("/")[-2]; d=self.read_json(); decision=d.get("decision")
                if decision not in {"approved","rejected"}: raise ValueError("decision must be approved or rejected")
                with connect() as db:
                    permission=rowdict(db.execute("SELECT * FROM source_permissions WHERE id=?",(permission_id,)).fetchone())
                    if not permission: self.send_json({"error":"Source permission not found"},404); return
                    if permission["permission_type"]=="unknown" and decision=="approved": raise ValueError("Unknown rights cannot be approved; record clipping_allowed, campaign, or restricted after review")
                    if decision=="approved" and permission["permission_type"] in {"clipping_allowed","campaign"}:
                        if not (permission["evidence_url"] or permission["evidence_text"].strip()): raise ValueError("Allowed permissions require evidence")
                        if permission["expires_at"] and not source_permission_valid({**permission,"status":"approved"}): raise ValueError("Permission is expired")
                    db.execute("UPDATE source_permissions SET status=?,decided_at=? WHERE id=?",(decision,now(),permission_id))
                    result=rowdict(db.execute("SELECT * FROM source_permissions WHERE id=?",(permission_id,)).fetchone())
                self.send_json(result); return
            match=re.fullmatch(r"/api/discoveries/([^/]+)/(score|approve-processing)",path)
            if match:
                item_id,action=match.groups(); d=self.read_json()
                with connect() as db:
                    item=rowdict(db.execute("SELECT * FROM discoveries WHERE id=?",(item_id,)).fetchone())
                    if not item: self.send_json({"error":"Discovery item not found"},404); return
                    permission,rights_status,can_process,can_monetize=discovery_rights_snapshot(db,item["source_id"])
                    if action=="score":
                        if not isinstance(d.get("expected_earnings_cents"),int) or isinstance(d.get("expected_earnings_cents"),bool): raise ValueError("expected_earnings_cents must be an integer")
                        if not isinstance(d.get("production_cost_cents"),int) or isinstance(d.get("production_cost_cents"),bool): raise ValueError("production_cost_cents must be an integer")
                        risk=0.0 if can_process else 1.0
                        score=calculate_opportunity_score(d["expected_earnings_cents"],d["production_cost_cents"],d.get("campaign_reliability"),risk,d.get("production_hours"))
                        db.execute("UPDATE discoveries SET score_json=? WHERE id=?",(json.dumps(score,separators=(",",":")),item_id))
                        score["rights_status"]=rights_status; score["monetization_allowed"]=can_monetize
                        self.send_json(score); return
                    if not can_process:
                        blocked="blocked_restricted" if rights_status=="restricted" else "blocked_expired" if rights_status=="expired" else "rights_review"
                        db.execute("UPDATE discoveries SET processing_status=? WHERE id=?",(blocked,item_id))
                        self.send_json({"error":"Active, evidence-backed clipping_allowed or campaign permission is required","rights_status":rights_status,"processing_status":blocked},403); return
                    db.execute("UPDATE discoveries SET processing_status='approved_for_processing' WHERE id=?",(item_id,))
                    self.send_json({"id":item_id,"processing_status":"approved_for_processing","permission_id":permission["id"],"monetization_allowed":can_monetize}); return
            if path == "/api/sources":
                d=self.read_json(); name=required(d,"name",120); kind=required(d,"kind",40)
                if kind not in {"manual","rss","youtube","twitch","kick","upload"}: raise ValueError("Unsupported source kind")
                url=str(d.get("url", ""))[:1000]
                if url and not valid_web_url(url,{"http","https"}): raise ValueError("Source URL must be a valid http or https URL without credentials")
                authorized=d.get("authorized",False)
                if not isinstance(authorized,bool): raise ValueError("authorized must be a boolean")
                permission_expiry=validate_expiry(d.get("expires_at","")) if authorized else ""
                evidence=str(d.get("evidence_url",""))[:1000] if authorized else ""
                if evidence and not https_evidence(evidence): raise ValueError("Evidence URL must be a valid https URL without credentials")
                if kind=="rss" and url and not https_evidence(url): raise ValueError("RSS discovery feeds must use HTTPS")
                source=add_record("sources", {"name":name,"kind":kind,"url":url,"status":"monitoring" if kind=="rss" and url else "manual" if kind in {"manual","upload"} else "not_connected","authorized":0,"notes":str(d.get("notes", ""))[:1000]})
                if authorized:
                    source["permission_id"]=add_record("permissions",{"source_id":source["id"],"asset_id":None,"rights_basis":"creator_authorization","scope":str(d.get("permission_scope",d.get("notes","")))[:1000],"evidence_url":evidence,"expires_at":permission_expiry,"status":"pending","decided_at":""})["id"]
                self.send_json(source,201); return
            if path == "/api/discoveries/run":
                d=self.read_json()
                source_id=d.get("source_id")
                if source_id:
                    with connect() as db:
                        if not db.execute("SELECT 1 FROM sources WHERE id=? AND kind='rss'",(source_id,)).fetchone(): raise ValueError("Unknown RSS discovery source")
                self.send_json(run_discovery_cycle(source_id)); return
            if path == "/api/permissions":
                d=self.read_json(); source_id=d.get("source_id") or None; asset_id=d.get("asset_id") or None
                if not source_id and not asset_id: raise ValueError("Provide a source_id, asset_id, or both to link a creator source to a specific uploaded asset")
                if source_id and not isinstance(source_id,str): raise ValueError("source_id must be a string")
                if source_id:
                    with connect() as db:
                        if not db.execute("SELECT 1 FROM sources WHERE id=?",(source_id,)).fetchone(): raise ValueError("Unknown source")
                if asset_id and (not isinstance(asset_id,str) or Path(asset_id).name!=asset_id or not (UPLOAD_DIR/asset_id).is_file()): raise ValueError("Unknown uploaded asset")
                basis=d.get("rights_basis","creator_authorization")
                if not isinstance(basis,str) or basis not in {"original_work","creator_authorization","license","public_domain"}: raise ValueError("Unsupported rights basis")
                scope=required(d,"scope",1000)
                evidence=str(d.get("evidence_url", ""))[:1000]
                if evidence and not https_evidence(evidence): raise ValueError("Evidence URL must be a valid https URL without credentials")
                expires_at=validate_expiry(d.get("expires_at",""))
                permission=add_record("permissions",{"source_id":source_id,"asset_id":asset_id,"rights_basis":basis,"scope":scope,"evidence_url":evidence,"expires_at":expires_at,"status":"pending","decided_at":""})
                self.send_json(permission,201); return
            if path == "/api/campaigns":
                d=self.read_json(); name=required(d,"name",160); fields=parse_campaign_fields(d)
                if json.loads(fields["rules_json"] or "{}") and not https_evidence(fields["rules_url"]): raise ValueError("An HTTPS rules evidence URL is required for human review")
                if fields["source_id"]:
                    with connect() as db:
                        if not db.execute("SELECT 1 FROM sources WHERE id=?",(fields["source_id"],)).fetchone(): raise ValueError("Unknown source association")
                        duplicate=campaign_duplicate(db,fields["source_id"],fields["external_id"],fields["campaign_url"])
                    if duplicate:
                        self.send_json({"error":"Duplicate campaign reference already exists","duplicate_id":duplicate},409); return
                record=add_record("campaigns",{"name":name,"status":"discovered","terms":fields.pop("terms"),**fields})
                rules=json.loads(record["rules_json"] or "{}")
                if rules:
                    approval=add_record("approvals",{"kind":"campaign_rules","target_id":record["id"],"details":json.dumps({"campaign":record["name"],"platform":record["platform"],"review":"Verify these structured rules against the linked HTTPS evidence","rules_digest":campaign_rules_digest(record),"rules_url":record["rules_url"],"rules":rules},separators=(",",":")),"status":"pending","decided_at":""})
                    record["rules_review_approval_id"]=approval["id"]
                with connect() as db: record=campaign_with_status(rowdict(db.execute("SELECT * FROM campaigns WHERE id=?",(record["id"],)).fetchone()),db)
                self.send_json(record,201); return
            if path.startswith("/api/campaigns/") and path.endswith("/details"):
                campaign_id=path.split("/")[3]; d=self.read_json(); fields=parse_campaign_fields(d,partial=True)
                with connect() as db:
                    campaign=rowdict(db.execute("SELECT * FROM campaigns WHERE id=?",(campaign_id,)).fetchone())
                    if not campaign: raise ValueError("Campaign not found")
                    if campaign["status"] in {"accepted","acceptance_pending"}: raise ValueError("Accepted or pending campaigns cannot be edited")
                    merged={**campaign,**fields}
                    if merged.get("source_id") and not db.execute("SELECT 1 FROM sources WHERE id=?",(merged["source_id"],)).fetchone(): raise ValueError("Unknown source association")
                    duplicate=campaign_duplicate(db,merged.get("source_id"),merged.get("external_id",""),merged.get("campaign_url",""),campaign_id)
                    if duplicate:
                        self.send_json({"error":"Duplicate campaign reference already exists","duplicate_id":duplicate},409); return
                    if fields:
                        assignments=",".join(f"{field}=?" for field in fields)
                        db.execute(f"UPDATE campaigns SET {assignments} WHERE id=?",(*fields.values(),campaign_id))
                        if "rules_url" in fields:
                            db.execute("UPDATE approvals SET status='superseded',decided_at=? WHERE kind='campaign_rules' AND target_id=? AND status='pending'",(now(),campaign_id))
                    campaign=rowdict(db.execute("SELECT * FROM campaigns WHERE id=?",(campaign_id,)).fetchone())
                    response=campaign_with_status(campaign,db)
                self.send_json(response); return
            if path.startswith("/api/campaigns/") and path.endswith("/rules"):
                campaign_id=path.split("/")[3]; d=self.read_json(); rules=d.get("rules")
                if not isinstance(rules,dict) or not rules: raise ValueError("Provide structured campaign rules; unknown values must remain null")
                rules_json=json.dumps(rules,ensure_ascii=False,sort_keys=True,separators=(",",":"))
                if len(rules_json)>8000: raise ValueError("Rules object is too large")
                rules_url=str(d.get("rules_url", ""))[:1000]
                if not https_evidence(rules_url): raise ValueError("An HTTPS rules evidence URL is required")
                with connect() as db:
                    campaign=rowdict(db.execute("SELECT * FROM campaigns WHERE id=?",(campaign_id,)).fetchone())
                    if not campaign: raise ValueError("Campaign not found")
                    if campaign["status"] in {"accepted","acceptance_pending"}: raise ValueError("Accepted or pending campaigns cannot change rules")
                    db.execute("UPDATE approvals SET status='superseded',decided_at=? WHERE kind='campaign_rules' AND target_id=? AND status='pending'",(now(),campaign_id))
                    db.execute("UPDATE campaigns SET rules_json=?,rules_url=? WHERE id=?",(rules_json,rules_url,campaign_id))
                    updated=rowdict(db.execute("SELECT * FROM campaigns WHERE id=?",(campaign_id,)).fetchone())
                    approval=add_record("approvals",{"kind":"campaign_rules","target_id":campaign_id,"details":json.dumps({"campaign":updated["name"],"platform":updated["platform"],"review":"Verify these structured rules against the linked HTTPS evidence","rules_digest":campaign_rules_digest(updated),"rules_url":rules_url,"rules":rules},separators=(",",":")),"status":"pending","decided_at":""},db)
                self.send_json({"approval_id":approval["id"],"status":"pending","note":"Rules remain unknown until a human approves this evidence."},202); return
            if path.startswith("/api/campaigns/") and path.endswith("/exceptions"):
                campaign_id=path.split("/")[3]; d=self.read_json(); reason=required(d,"reason",1000)
                with connect() as db:
                    campaign=rowdict(db.execute("SELECT * FROM campaigns WHERE id=?",(campaign_id,)).fetchone())
                    if not campaign: raise ValueError("Campaign not found")
                    eligibility=campaign_eligibility(campaign,db)
                    codes={item["code"] for item in eligibility["reasons"]}
                    if eligibility["status"]!="ineligible" or not codes or not codes.issubset(CAMPAIGN_EXCEPTION_CODES):
                        raise ValueError("Exceptions can only request human review of a known budget-rule failure; unknown rights or terms cannot be waived")
                    pending=db.execute("SELECT 1 FROM approvals WHERE kind='campaign_exception' AND target_id=? AND status='pending' LIMIT 1",(campaign_id,)).fetchone()
                    if pending: raise ValueError("A campaign exception review is already pending")
                    details={"campaign":campaign["name"],"platform":campaign["platform"],"reason":reason,"reason_codes":sorted(codes),"maximum_budget_cents":campaign["max_budget_cents"],"estimated_payout_cents":eligibility["estimated_payout_cents"],"contract_digest":campaign_contract_digest(campaign)}
                    approval=add_record("approvals",{"kind":"campaign_exception","target_id":campaign_id,"details":json.dumps(details,separators=(",",":")),"status":"pending","decided_at":""},db)
                self.send_json({"approval_id":approval["id"],"status":"pending","note":"A separate human acceptance approval is still required."},202); return
            if path.startswith("/api/campaigns/") and path.endswith("/accept"):
                campaign_id=path.split("/")[3]; d=self.read_json()
                if d.get("confirmed") is not True: raise ValueError("A human must explicitly confirm the campaign acceptance request")
                with connect() as db:
                    campaign=rowdict(db.execute("SELECT * FROM campaigns WHERE id=?",(campaign_id,)).fetchone())
                    if not campaign: raise ValueError("Campaign not found")
                    if campaign["status"] in {"accepted","acceptance_pending"}: raise ValueError("Campaign is already accepted or awaiting human approval")
                    eligibility,can_accept=campaign_can_be_accepted(campaign,db)
                    if not can_accept:
                        self.send_json({"error":"Campaign cannot be accepted while required information, rights, rules review, or budget approval is unknown or ineligible","eligibility":eligibility},409); return
                    approval_details={"campaign":campaign["name"],"platform":campaign["platform"],"creator":campaign["creator"],"source_id":campaign["source_id"],"campaign_url":campaign["campaign_url"],"rules_url":campaign["rules_url"],"terms":campaign["terms"],"rate_cents":campaign["rate_cents"],"rate_basis":campaign["rate_basis"],"maximum_budget_cents":campaign["max_budget_cents"],"minimum_payout_cents":campaign["minimum_payout_cents"],"required_views":campaign["required_views"],"submission_conditions":campaign["submission_conditions"],"deadline_at":campaign["deadline_at"],"contract_digest":campaign_contract_digest(campaign)}
                    approval=add_record("approvals",{"kind":"campaign_acceptance","target_id":campaign_id,"details":json.dumps(approval_details,separators=(",",":")),"status":"pending","decided_at":""},db)
                    db.execute("UPDATE campaigns SET status='acceptance_pending' WHERE id=?",(campaign_id,))
                self.send_json({"approval_id":approval["id"],"status":"pending","eligibility":eligibility,"note":"No campaign was accepted; a separate human approval is required."},202); return
            if path == "/api/clips":
                d=self.read_json(); source_id=required(d,"source_id",80); title=required(d,"title",160)
                campaign_id=d.get("campaign_id") or None
                try: moment=float(d["moment_seconds"])
                except (KeyError,TypeError,ValueError): raise ValueError("moment_seconds must be a number")
                if not (0 <= moment <= 86400): raise ValueError("Moment must be between 0 and 24 hours")
                source=(UPLOAD_DIR / source_id).resolve()
                if not source.is_relative_to(UPLOAD_DIR.resolve()) or not source.is_file(): raise ValueError("Unknown uploaded source")
                if not active_asset_permission(source_id): raise PermissionError("Clip blocked: an active, approved rights record is required before processing")
                if campaign_id:
                    with connect() as db:
                        if not campaign_is_accepted(campaign_id,db): raise PermissionError("Campaign clip blocked: campaign must be eligible, accepted by a human, and within its approved budget")
                        if not active_campaign_asset_permission(source_id,campaign_id,db): raise PermissionError("Campaign clip blocked: approve rights linking this exact asset to the campaign's authorized source")
                valid,validation=check_video(source)
                if not valid: raise ValueError(validation)
                metadata=probe_media(source)
                if moment>=metadata["duration_seconds"]: raise ValueError("Moment must be inside the source video's duration")
                start=max(0,moment-20); end=min(moment+float(d.get("after_seconds",12)),metadata["duration_seconds"])
                if not 1 <= end-start <= 120: raise ValueError("Clip duration must be between 1 and 120 seconds")
                with connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    if sourcing.overlaps(db,source,start,end):
                        raise ValueError("This cut shares footage with a previous clip.")
                    record=add_record("clips", {"title":title,"source_name":str(d.get("source_name", "Manual upload"))[:160],"source_path":str(source),"output_path":"","start_seconds":start,"end_seconds":end,"moment_seconds":moment,"caption":str(d.get("caption", ""))[:2000],"campaign_id":campaign_id,"status":"needs_review","quality":"pending","error":""},db)
                    transcript=db.execute("SELECT segments FROM media_transcripts WHERE asset_id=?",(source_id,)).fetchone()
                    text=" ".join(w["text"] for w in json.loads(transcript[0]) if start<=w["start"]<end) if transcript else ""
                    seo.attach(db,record,text or record["caption"],fixed=True)
                self.send_json(record,201); return
            if path == "/api/discover/moments":
                d=self.read_json(); source_id=required(d,"source_id",100)
                campaign_id=d.get("campaign_id") or None
                source=(UPLOAD_DIR/source_id).resolve()
                if not source.is_relative_to(UPLOAD_DIR.resolve()) or not source.is_file(): raise ValueError("Unknown uploaded source")
                if not active_asset_permission(source_id): raise PermissionError("Moment analysis blocked until an active rights record is approved")
                if campaign_id:
                    with connect() as db:
                        if not campaign_is_accepted(campaign_id,db): raise PermissionError("Campaign moment analysis requires an eligible, human-accepted campaign")
                        if not active_campaign_asset_permission(source_id,campaign_id,db): raise PermissionError("Campaign moment analysis requires approved rights linking this asset to its authorized source")
                if not media_binary("ffmpeg"):
                    self.send_json({"error":"Local ffmpeg is not installed; moment suggestions are unavailable"},503); return
                valid,message=check_video(source)
                if not valid: raise ValueError(message)
                task=enqueue_campaign_moment_analysis(source_id,campaign_id) if campaign_id else enqueue_task("detect_moments",{"asset_id":source_id})
                self.send_json({"task_id":task["id"],"status":"queued","note":"FFmpeg audio and visual analysis is queued; review all candidates and confirm rights before use."},202); return
            if path == "/api/ledger":
                d=self.read_json(); kind=required(d,"kind",20)
                if kind not in {"revenue","expense","fee","payout"}: raise ValueError("Unsupported ledger kind")
                cents=d.get("amount_cents")
                if cents is not None and (isinstance(cents,bool) or not isinstance(cents,int) or not 0<=cents<=100_000_000_000): raise ValueError("amount_cents must be a non-negative integer within range, or null if unknown")
                currency=str(d.get("currency", "USD")).upper()
                if currency!="USD": raise ValueError("Only USD records are supported; currency conversion is not estimated")
                occurred_at=str(d.get("occurred_at",now()))[:50]
                try: datetime.fromisoformat(occurred_at.replace("Z","+00:00"))
                except ValueError: raise ValueError("occurred_at must be an ISO 8601 date and time")
                status=d.get("status","recorded")
                if not isinstance(status,str) or status not in {"pending","approved","paid","failed","recorded"}: raise ValueError("Unsupported financial record status")
                record_type=d.get("record_type","actual")
                if not isinstance(record_type,str) or record_type not in {"actual","simulated"}: raise ValueError("record_type must be actual or simulated")
                verification=d.get("verification","unverified")
                if not isinstance(verification,str) or verification not in {"unverified","verified"}: raise ValueError("verification must be unverified or verified")
                evidence_url=str(d.get("evidence_url", ""))[:1000]
                if evidence_url and not https_evidence(evidence_url): raise ValueError("Evidence URL must be a valid https URL without credentials")
                if verification == "verified" and not evidence_url: raise ValueError("Verified financial records require an https evidence URL")
                if record_type == "simulated" and verification == "verified": raise ValueError("Simulated records cannot be verified actuals")
                task_id=d.get("task_id") or None
                reference=str(d.get("reference","")).strip()
                if len(reference)>160:
                    raise ValueError("Use a reference up to 160 characters.")
                if verification=="verified" and cents is None:
                    raise ValueError("Enter the amount from the payment evidence.")
                with connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    if task_id and (not isinstance(task_id,str) or not db.execute("SELECT 1 FROM tasks WHERE id=?",(task_id,)).fetchone()):
                        raise ValueError("Select an existing job.")
                    if verification=="verified" and reference and db.execute(
                            """SELECT 1 FROM ledger WHERE verification='verified' AND record_type='actual'
                               AND kind=? AND reference=? AND status!='failed'""",(kind,reference)).fetchone():
                        raise ValueError("This transaction reference has already been recorded for that entry type.")
                    record=add_record("ledger", {"task_id":task_id,"kind":kind,"amount_cents":cents,"currency":currency,"campaign_id":d.get("campaign_id") or None,"reference":reference,"status":status,"record_type":record_type,"verification":verification,"evidence_url":evidence_url,"occurred_at":occurred_at,"notes":str(d.get("notes", ""))[:1000]},db)
                self.send_json(record,201); return
            if re.fullmatch(r"/api/tasks/[a-f0-9-]+/complete", path):
                self.read_json()
                with connect() as db:
                    changed = db.execute("""UPDATE tasks SET status='completed', updated_at=?
                        WHERE id=? AND status='queued' AND kind NOT GLOB 'hq_*' AND kind NOT IN
                        ('detect_moments','transcribe_asset','animate_episode','render_clip')""",
                        (now(), path.split("/")[3])).rowcount
                    if not changed:
                        raise ValueError("Only open manual tasks can be marked done.")
                self.send_json({"status":"completed"})
                return
            if path == "/api/tasks":
                d=self.read_json(); kind=required(d,"kind",50)
                if kind.startswith("hq_") or kind in VIDEO_TASK_KINDS or kind=="animate_episode":
                    raise ValueError("Start video tasks through Clips or the series workflow.")
                if len(json.dumps(d.get("payload",{}))) > 4000:
                    raise ValueError("Task details exceed 4000 characters.")
                task=add_record("tasks", {"kind":kind,"payload":json.dumps(d.get("payload",{}))[:4000],"status":"queued","error":"","updated_at":now()})
                self.send_json(task,201); return
            if path == "/api/approvals":
                d=self.read_json(); kind=required(d,"kind",50)
                if kind in {"campaign_rules","campaign_exception","campaign_acceptance"}: raise ValueError("Campaign approvals must be created through the campaign review workflow")
                approval=add_record("approvals", {"kind":kind,"target_id":str(d.get("target_id", ""))[:100],"details":str(d.get("details", ""))[:2000],"status":"pending","decided_at":""})
                self.send_json(approval,201); return
            if path.startswith("/api/permissions/") and path.endswith("/evidence"):
                permission_id=path.split("/")[3]; d=self.read_json(); evidence=str(d.get("evidence_url",""))[:1000]
                if evidence and not https_evidence(evidence): raise ValueError("Evidence URL must be a valid https URL without credentials")
                with connect() as db:
                    current=db.execute("SELECT expires_at FROM permissions WHERE id=? AND status='pending'",(permission_id,)).fetchone()
                    if not current: raise ValueError("Pending permission request not found")
                    scope=required(d,"scope",1000); expires_at=validate_expiry(d.get("expires_at",current["expires_at"]))
                    cur=db.execute("UPDATE permissions SET evidence_url=?,scope=?,expires_at=? WHERE id=? AND status='pending'",(evidence,scope,expires_at,permission_id))
                    if cur.rowcount==0: raise ValueError("Pending permission request not found")
                self.send_json({"id":permission_id,"status":"pending","evidence_url":evidence,"scope":scope,"expires_at":expires_at}); return
            if path.startswith("/api/permissions/") and path.endswith("/renew"):
                permission_id=path.split("/")[3]
                with connect() as db:
                    previous=rowdict(db.execute("SELECT * FROM permissions WHERE id=?",(permission_id,)).fetchone())
                if not previous: raise ValueError("Permission record not found")
                if previous["status"]=="approved" and permission_is_active(previous): raise ValueError("This permission is still active")
                renewed=add_record("permissions",{"source_id":previous["source_id"],"asset_id":previous["asset_id"],"rights_basis":previous["rights_basis"],"scope":previous["scope"],"evidence_url":"","expires_at":"","status":"pending","decided_at":""})
                if previous["source_id"]:
                    with connect() as db: db.execute("UPDATE sources SET authorized=0 WHERE id=?",(previous["source_id"],))
                self.send_json(renewed,201); return
            if path.startswith("/api/permissions/") and path.endswith("/decide"):
                permission_id=path.split("/")[3]; d=self.read_json(); decision=d.get("decision")
                if not isinstance(decision,str) or decision not in {"approved","rejected"}: raise ValueError("decision must be approved or rejected")
                with connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    permission=rowdict(db.execute("SELECT * FROM permissions WHERE id=? AND status='pending'",(permission_id,)).fetchone())
                    if not permission: raise ValueError("Pending permission request not found")
                    if decision=="approved":
                        if not permission["scope"].strip() or not https_evidence(permission["evidence_url"]): raise ValueError("Add an https evidence URL and scope before approving rights")
                        if permission["expires_at"] and not permission_is_active({**permission,"status":"approved"}): raise ValueError("Permission expiry must be in the future")
                    automatic = bool(db.execute("SELECT auto_edit FROM hq_policy").fetchone()[0])
                    standalone = bool(permission["asset_id"] and not permission["source_id"])
                    auto_cut = decision=="approved" and (d.get("auto_cut") is True or
                               ("auto_cut" not in d and automatic and standalone))
                    if auto_cut:
                        if not permission["asset_id"] or permission["source_id"]:
                            raise ValueError("Automatic cuts require a standalone upload.")
                        db.execute("INSERT INTO auto_edits(permission_id) VALUES(?)",(permission_id,))
                        for kind in (["transcribe_asset"] if speech_model_ready() else []) + ["detect_moments"]:
                            payload = {"asset_id":permission["asset_id"],"auto_permission":permission_id}
                            add_record("tasks",{"kind":kind,"payload":json.dumps(payload),"result":"{}",
                                       "status":"queued","error":"","updated_at":now()},db)
                    db.execute("UPDATE permissions SET status=?,decided_at=? WHERE id=?",(decision,now(),permission_id))
                    if permission["source_id"]:
                        db.execute("UPDATE sources SET authorized=? WHERE id=?",(int(source_has_active_permission(permission["source_id"],db)),permission["source_id"]))
                if decision=="approved" and permission["asset_id"] and not auto_cut:
                    accepted_campaigns=[]
                    if permission["source_id"]:
                        with connect() as db: accepted_campaigns=[row["id"] for row in db.execute("SELECT id FROM campaigns WHERE source_id=? AND status='accepted'",(permission["source_id"],)).fetchall()]
                    accepted_campaigns=[campaign_id for campaign_id in accepted_campaigns if campaign_is_accepted(campaign_id) and active_campaign_asset_permission(permission["asset_id"],campaign_id)]
                    if accepted_campaigns:
                        for campaign_id in accepted_campaigns: enqueue_campaign_moment_analysis(permission["asset_id"],campaign_id)
                    else:
                        enqueue_task("detect_moments",{"asset_id":permission["asset_id"]})
                    if speech_model_available(): enqueue_task("transcribe_asset",{"asset_id":permission["asset_id"]})
                self.send_json({"id":permission_id,"status":decision,"auto_cut":auto_cut}); return
            if path == "/api/submissions":
                d=self.read_json(); clip_id=required(d,"clip_id",80); platform=required(d,"platform",80)
                status=d.get("status","prepared")
                if not isinstance(status,str) or status not in {"prepared","submitted","published","rejected"}: raise ValueError("Unsupported submission status")
                evidence=str(d.get("evidence_url", ""))[:1000]; note=str(d.get("confirmation_note", ""))[:500]
                if evidence and not https_evidence(evidence): raise ValueError("Evidence URL must be a valid https URL without credentials")
                if status in {"submitted","published","rejected"} and (not https_evidence(evidence) or d.get("confirmed") is not True):
                    raise ValueError("For a platform outcome, confirm it and provide an https evidence URL")
                views=d.get("views_count")
                if views is not None and (isinstance(views,bool) or not isinstance(views,int) or views<0): raise ValueError("views_count must be a non-negative integer or unknown")
                views_evidence=str(d.get("views_evidence_url", ""))[:1000]
                if views_evidence and not https_evidence(views_evidence): raise ValueError("views_evidence_url must be a valid https URL")
                if views is not None and not views_evidence: raise ValueError("Reported views require an HTTPS evidence URL; unknown views must remain blank")
                estimated_payout=None
                with connect() as db:
                    clip=rowdict(db.execute("SELECT * FROM clips WHERE id=?",(clip_id,)).fetchone())
                    if not clip: raise ValueError("Clip not found")
                    campaign_id=d.get("campaign_id") or clip.get("campaign_id") or None
                    if clip.get("campaign_id") and campaign_id!=clip["campaign_id"]: raise ValueError("Submission campaign must match the campaign attached to the clip")
                    if campaign_id:
                        campaign=rowdict(db.execute("SELECT * FROM campaigns WHERE id=?",(campaign_id,)).fetchone())
                        if not campaign: raise ValueError("Campaign not found")
                        if campaign.get("source_id") is None or not campaign_is_accepted(campaign_id,db): raise PermissionError("Campaign submission blocked: campaign must be eligible and human-accepted")
                        if platform.casefold()!=campaign["platform"].casefold(): raise ValueError("Submission platform does not match the verified campaign platform")
                        if clip.get("campaign_id")!=campaign_id: raise ValueError("Clip must be created under this accepted campaign")
                        output_path=Path(clip["output_path"]).resolve() if clip["output_path"] else None
                        if clip["status"]!="approved" or clip["quality"]!="passed" or not output_path or not output_path.is_relative_to(UPLOAD_DIR.resolve()) or not output_path.is_file(): raise PermissionError("Campaign submission requires a rendered, quality-checked clip with human approval")
                        asset_id=Path(clip["source_path"]).name
                        if not active_asset_permission(asset_id) or not active_campaign_asset_permission(asset_id,campaign_id,db): raise PermissionError("Campaign submission requires active asset and source-linked rights approvals")
                        if status in {"submitted","published"} and db.execute("SELECT 1 FROM submissions WHERE campaign_id=? AND clip_id=? AND status IN ('submitted','published') LIMIT 1",(campaign_id,clip_id)).fetchone(): raise ValueError("This clip already has a submitted campaign outcome")
                        if status in {"submitted","published"}:
                            if campaign["required_views"] and (views is None or views<campaign["required_views"]): raise ValueError("Submission is ineligible until evidenced views meet the campaign requirement")
                            if campaign["required_views"] and not views_evidence: raise ValueError("Required views need a separate HTTPS evidence URL")
                            if d.get("conditions_confirmed") is not True: raise ValueError("A human must confirm the verified campaign submission conditions")
                        payout_views=views if views is not None else campaign["required_views"]
                        estimated_payout=campaign_payout_estimate(campaign,payout_views)
                        if status in {"submitted","published"}:
                            if estimated_payout is None: raise ValueError("Campaign payout remains unknown")
                            if estimated_payout<campaign["minimum_payout_cents"]: raise ValueError("Submission does not meet the campaign minimum payout")
                            committed=db.execute("SELECT COALESCE(SUM(estimated_payout_cents),0) FROM submissions WHERE campaign_id=? AND status IN ('submitted','published')",(campaign_id,)).fetchone()[0]
                            if committed+estimated_payout>campaign["max_budget_cents"]: raise ValueError("Submission exceeds the campaign maximum budget")
                    elif status in {"submitted","published","rejected"} and clip.get("campaign_id"):
                        raise PermissionError("Campaign clip cannot be submitted without its accepted campaign")
                    record=add_record("submissions", {"clip_id":clip_id,"campaign_id":campaign_id,"platform":platform,"status":status,"evidence_url":evidence,"confirmation_note":note,"views_count":views,"views_evidence_url":views_evidence,"estimated_payout_cents":estimated_payout if status in {"submitted","published"} else None,"updated_at":now()},db)
                self.send_json(record,201); return
            if path == "/api/reconciliations":
                d=self.read_json(); payout_id=required(d,"payout_id",80)
                with connect() as db:
                    payout=rowdict(db.execute("SELECT * FROM ledger WHERE id=? AND kind='payout' AND record_type='actual' AND verification='verified' AND status='paid'",(payout_id,)).fetchone())
                    if not payout: raise ValueError("Choose a verified actual payout marked paid")
                    if payout["amount_cents"] is None: raise ValueError("Payout amount is unknown and cannot be reconciled")
                    campaign_id=payout["campaign_id"]
                    expected=None
                    if campaign_id:
                        entries=db.execute("SELECT kind,amount_cents FROM ledger WHERE campaign_id=? AND record_type='actual' AND verification='verified' AND ((kind='revenue' AND status IN ('approved','paid','recorded')) OR (kind='fee' AND status IN ('paid','recorded'))) ",(campaign_id,)).fetchall()
                        revenue=[r["amount_cents"] for r in entries if r["kind"]=="revenue"]
                        fees=[r["amount_cents"] for r in entries if r["kind"]=="fee"]
                        if revenue and all(v is not None for v in revenue+fees): expected=sum(revenue)-sum(fees)
                    received=payout["amount_cents"]
                    difference=received-expected if received is not None and expected is not None else None
                    status="unavailable" if difference is None else ("matched" if difference==0 else "variance")
                    existing=db.execute("SELECT id FROM reconciliations WHERE payout_id=?",(payout_id,)).fetchone()
                    record={"id":existing["id"] if existing else str(uuid.uuid4()),"payout_id":payout_id,"campaign_id":campaign_id,"expected_cents":expected,"received_cents":received,"difference_cents":difference,"status":status,"notes":str(d.get("notes", ""))[:1000],"created_at":now()}
                    db.execute("INSERT INTO reconciliations (id,payout_id,campaign_id,expected_cents,received_cents,difference_cents,status,notes,created_at) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(payout_id) DO UPDATE SET campaign_id=excluded.campaign_id,expected_cents=excluded.expected_cents,received_cents=excluded.received_cents,difference_cents=excluded.difference_cents,status=excluded.status,notes=excluded.notes,created_at=excluded.created_at",tuple(record.values()))
                self.send_json(record,201); return
            if path == "/api/upload":
                length=int(self.headers.get("Content-Length","0"))
                if length<=0 or length>MAX_UPLOAD+4096: raise ValueError("Upload is empty or exceeds 500 MB")
                ctype=self.headers.get("Content-Type", "")
                if "multipart/form-data" not in ctype: raise ValueError("Expected multipart video upload")
                import cgi
                form=cgi.FieldStorage(fp=self.rfile,headers=self.headers,environ={"REQUEST_METHOD":"POST","CONTENT_TYPE":ctype,"CONTENT_LENGTH":str(length)})
                rights=form.getfirst("rights_confirmed", "")
                if rights!="yes": raise PermissionError("Confirm you own or are authorized to use this media before uploading")
                basis=form.getfirst("rights_basis","creator_authorization")
                if basis not in {"original_work","creator_authorization","license","public_domain"}: raise ValueError("Unsupported rights basis")
                scope=required({"scope":form.getfirst("rights_scope","")},"scope",1000)
                evidence=form.getfirst("evidence_url","")[:1000]
                if evidence and not https_evidence(evidence): raise ValueError("Evidence URL must be a valid https URL without credentials")
                expires_at=validate_expiry(form.getfirst("expires_at",""))
                item=form["video"] if "video" in form else None
                if isinstance(item,list): raise ValueError("Upload exactly one video at a time")
                if item is None or not item.filename: raise ValueError("Select a video file")
                ext=Path(item.filename).suffix.lower()
                if ext not in VIDEO_EXTS: raise ValueError("Allowed video types: mp4, mov, mkv, webm, m4v")
                UPLOAD_DIR.mkdir(parents=True,exist_ok=True); safe=uuid.uuid4().hex+ext; target=UPLOAD_DIR/safe
                total=0
                with target.open("xb") as out:
                    while True:
                        chunk=item.file.read(1024*1024)
                        if not chunk: break
                        total+=len(chunk)
                        if total>MAX_UPLOAD: out.close(); target.unlink(missing_ok=True); raise ValueError("Upload exceeds 500 MB")
                        out.write(chunk)
                valid,msg=check_video(target)
                if not valid: target.unlink(missing_ok=True); raise ValueError(msg)
                metadata=probe_media(target)
                metadata["sha256"]=sourcing.digest(target)
                permission=None
                try:
                    permission=add_record("permissions",{"source_id":None,"asset_id":safe,"rights_basis":basis,"scope":scope,"evidence_url":evidence,"expires_at":expires_at,"status":"pending","decided_at":""})
                    with connect() as db:
                        db.execute("BEGIN IMMEDIATE")
                        sourcing.unique_file(db,metadata["sha256"])
                        db.execute("INSERT INTO media_assets(asset_id,metadata,validation_status,created_at,updated_at) VALUES(?,?,?,?,?) ON CONFLICT(asset_id) DO UPDATE SET metadata=excluded.metadata,validation_status=excluded.validation_status,updated_at=excluded.updated_at",(safe,json.dumps(metadata,separators=(",",":")),"validated",now(),now()))
                except Exception:
                    if permission:
                        with connect() as db: db.execute("DELETE FROM permissions WHERE id=?",(permission["id"],))
                    target.unlink(missing_ok=True); raise
                self.send_json({"id":safe,"filename":Path(item.filename).name,"bytes":total,"validation":msg,"metadata":metadata,"permission_id":permission["id"],"rights_status":"pending"},201); return
            if path.startswith("/api/clips/") and path.endswith("/render"):
                clip_id=path.split("/")[3]
                with connect() as db: clip=rowdict(db.execute("SELECT source_path,campaign_id FROM clips WHERE id=?",(clip_id,)).fetchone())
                if not clip: raise ValueError("Clip not found")
                if not active_asset_permission(Path(clip["source_path"]).name): raise PermissionError("Rendering blocked until an active, approved rights record is available")
                if clip.get("campaign_id") and (not campaign_is_accepted(clip["campaign_id"]) or not active_campaign_asset_permission(Path(clip["source_path"]).name,clip["campaign_id"])): raise PermissionError("Campaign rendering blocked: accepted campaign and active source-linked asset permission are required")
                with connect() as db:
                    if not db.execute("UPDATE clips SET status='queued',quality='pending',error='' WHERE id=? AND status NOT IN ('approved','queued')",(clip_id,)).rowcount:
                        raise ValueError("This clip is already approved or queued")
                    task=add_record("tasks",{"kind":"render_clip","payload":json.dumps({"clip_id":clip_id}),
                        "result":"{}","status":"queued","error":"","updated_at":now()},db)
                self.send_json({"task_id":task["id"],"status":"queued","clip_id":clip_id},202); return
            if path.startswith("/api/clips/") and path.endswith("/approve"):
                clip_id=path.split("/")[3]
                with connect() as db:
                    clip=rowdict(db.execute("SELECT source_path,campaign_id FROM clips WHERE id=?",(clip_id,)).fetchone())
                    if not clip or not active_asset_permission(Path(clip["source_path"]).name): raise PermissionError("Clip approval blocked: an active, approved rights record is required")
                    if clip.get("campaign_id") and (not campaign_is_accepted(clip["campaign_id"],db) or not active_campaign_asset_permission(Path(clip["source_path"]).name,clip["campaign_id"],db)): raise PermissionError("Campaign clip approval blocked: campaign and source-linked rights must remain active")
                    cur=db.execute("UPDATE clips SET status='approved' WHERE id=? AND quality='passed' AND status='needs_review' AND output_path!=''",(clip_id,))
                    if cur.rowcount==0: raise ValueError("Clip must be rendered and quality checked before approval")
                self.send_json({"status":"approved","id":clip_id}); return
            if path == "/api/connections/youtube/check":
                self.send_json(youtube_connection.check(len(self.auth_token()) >= 32)); return
            if path == "/api/distribution-requests":
                try:
                    result, code = save_distribution(self.read_json())
                except FileExistsError as exc:
                    self.send_json({"error":str(exc)},409); return
                self.send_json(result,code); return
            match = re.fullmatch(r"/api/distribution-requests/([^/]+)/cancel", path)
            if match:
                with connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    dispatch = db.execute("SELECT state FROM dispatches WHERE request_id=?", (match[1],)).fetchone()
                    if dispatch and dispatch["state"] not in ("scheduled", "paused"):
                        self.send_json({"error":"Already handed off. Verify the post with the provider."},409); return
                    db.execute("DELETE FROM dispatches WHERE request_id=?", (match[1],))
                    request = db.execute("UPDATE distribution_requests SET cancelled_at=COALESCE(cancelled_at,?) WHERE id=? RETURNING *", (now(), match[1])).fetchone()
                    if not request:
                        self.send_json({"error": "Publishing request not found."}, 404); return
                    result = distribution_request_view(db, request)
                self.send_json(result); return
            if path.startswith("/api/clips/") and path.endswith("/publish"):
                raise PermissionError("Publishing integrations are not connected. No publication was attempted.")
            if path.startswith("/api/approvals/") and path.endswith("/decide"):
                approval_id=path.split("/")[3]; d=self.read_json(); decision=d.get("decision")
                if not isinstance(decision,str) or decision not in {"approved","rejected"}: raise ValueError("decision must be approved or rejected")
                accepted_assets=[]
                with connect() as db:
                    approval=rowdict(db.execute("SELECT * FROM approvals WHERE id=? AND status='pending'",(approval_id,)).fetchone())
                    if not approval: raise ValueError("Pending approval not found")
                    if approval["kind"] in {"campaign_rules","campaign_exception","campaign_acceptance"}:
                        campaign=rowdict(db.execute("SELECT * FROM campaigns WHERE id=?",(approval["target_id"],)).fetchone())
                        if not campaign: raise ValueError("Campaign approval target no longer exists")
                        try: details=json.loads(approval["details"] or "{}")
                        except json.JSONDecodeError: details={}
                        if not isinstance(details,dict): details={}
                        if decision=="approved" and approval["kind"]=="campaign_rules":
                            if details.get("rules_digest")!=campaign_rules_digest(campaign) or not https_evidence(campaign["rules_url"]): raise ValueError("Campaign rules changed; create a new human review against current HTTPS evidence")
                        if decision=="approved" and approval["kind"]=="campaign_exception":
                            eligibility=campaign_eligibility(campaign,db)
                            codes={item["code"] for item in eligibility["reasons"]}
                            if (eligibility["status"]!="ineligible" or not codes or not codes.issubset(CAMPAIGN_EXCEPTION_CODES)
                                or details.get("contract_digest")!=campaign_contract_digest(campaign) or set(details.get("reason_codes",[]))!=codes):
                                raise ValueError("Campaign exception no longer matches a known budget-only failure")
                        if approval["kind"]=="campaign_acceptance":
                            if campaign["status"]!="acceptance_pending": raise ValueError("Campaign is no longer awaiting acceptance approval")
                            if decision=="approved":
                                eligibility,can_accept=campaign_can_be_accepted(campaign,db)
                                if details.get("contract_digest")!=campaign_contract_digest(campaign) or not can_accept:
                                    raise ValueError("Campaign eligibility or evidence changed; acceptance remains blocked")
                                db.execute("UPDATE campaigns SET status='accepted' WHERE id=?",(campaign["id"],))
                                accepted_assets=[row["asset_id"] for row in db.execute("SELECT asset_id FROM permissions WHERE source_id=? AND asset_id IS NOT NULL AND status='approved'",(campaign["source_id"],)).fetchall()]
                            else:
                                db.execute("UPDATE campaigns SET status='rejected' WHERE id=?",(campaign["id"],))
                    db.execute("UPDATE approvals SET status=?,decided_at=? WHERE id=? AND status='pending'",(decision,now(),approval_id))
                for asset_id in accepted_assets:
                    if active_campaign_asset_permission(asset_id,campaign["id"]): enqueue_campaign_moment_analysis(asset_id,campaign["id"])
                self.send_json({"id":approval_id,"status":decision}); return
            self.send_json({"error":"Not found"},404)
        except PermissionError as exc: self.send_json({"error":str(exc)},403)
        except (ValueError,KeyError,json.JSONDecodeError) as exc: self.send_json({"error":str(exc)},400)
        except sqlite3.IntegrityError as exc: self.send_json({"error":"Invalid related record"},400)

    def do_OPTIONS(self):
        self.send_response(204); self.send_header("Allow","GET,POST,OPTIONS"); self.end_headers()

def required(data,key,limit):
    value=str(data.get(key, "")).strip()
    if not value or len(value)>limit: raise ValueError(f"{key} is required and must be at most {limit} characters")
    return value

def existing_instance_is_healthy(host, port, timeout=5):
    """Return whether the configured address serves a healthy CLIPIT instance."""
    probe_host="127.0.0.1" if host in {"0.0.0.0", ""} else host
    authority=f"[{probe_host}]" if ":" in probe_host else probe_host
    for path, request_timeout in (("/api/health/startup",timeout),("/api/health",30)):
        try:
            with urlopen(f"http://{authority}:{port}{path}", timeout=request_timeout) as response:
                payload=json.loads(response.read().decode("utf-8"))
                return response.status==200 and payload.get("app")=="CLIPIT LIVE" and payload.get("ok") is True
        except HTTPError as exc:
            if exc.code==404 and path=="/api/health/startup":
                continue
            return False
        except (OSError, URLError, ValueError, json.JSONDecodeError):
            return False
    return False

def port_is_occupied(host, port):
    """Check the intended bind address without taking over an existing listener."""
    probe_host="127.0.0.1" if host in {"0.0.0.0", ""} else host
    try:
        with socket.create_connection((probe_host,port),timeout=0.5):
            return True
    except OSError:
        return False

def configured_port():
    """Use the CLIPIT-specific override, then legacy PORT, then dev default."""
    return int(os.environ.get("CLIPIT_PORT",os.environ.get("PORT","3001")))

def main():
    token=os.environ.get("CLIPIT_AUTH_TOKEN", "")
    if token and not re.fullmatch(r"[A-Za-z0-9._~-]{32,}",token): raise SystemExit("CLIPIT_AUTH_TOKEN must be at least 32 URL-safe characters")
    host=os.environ.get("CLIPIT_HOST","0.0.0.0"); port=configured_port()
    if port_is_occupied(host,port):
        if existing_instance_is_healthy(host,port):
            print(f"CLIPIT LIVE is already healthy on {host}:{port}; reusing existing instance",flush=True)
            return
        raise SystemExit(f"Port {port} is occupied by an unhealthy or unrelated process; refusing to launch a duplicate")
    init_db()
    server=ThreadingHTTPServer((host,port),Handler)
    global MANAGER
    with connect() as db:
        db.execute("UPDATE dispatches SET state='unconfirmed' WHERE state='sending'")
    starters = {
        "HQ assignments": lambda: supervisor.launch("hq-assignments", hq_work.worker, connect, DATA_DIR, probe_media),
        "Editing & animation": start_background_worker,
        "Feed discovery": start_discovery_scheduler,
        "Scheduled delivery": lambda: supervisor.launch("clipit-delivery", publishing_worker),
    }
    if os.getenv("CLIPIT_ANALYTICS")=="1" and len(token)>=32:
        starters["Analytics"] = lambda: supervisor.launch("clipit-analytics", insights.worker, connect)
    if os.getenv("CLIPIT_RESEARCH","1")=="1":
        starters["Keyword research"] = lambda: supervisor.launch("clipit-research", seo.worker, connect)
    if os.getenv("HQ_SCOUT","1")=="1":
        starters["Paid opportunities"] = lambda: supervisor.launch("hq-scout", hq_clock.worker, connect, DATA_DIR)
    MANAGER = supervisor.Supervisor(starters)
    MANAGER.check()
    supervisor.launch("clipit-supervisor", MANAGER.run)
    print(f"CLIPIT LIVE listening on http://{host}:{port}; local data: {DATA_DIR}",flush=True)
    server.serve_forever()

if __name__ == "__main__": main()
