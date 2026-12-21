"""Read-only research inputs and transcript-grounded posting copy."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, timedelta
import io
import json
import os
import re
import threading
import time
from urllib.request import Request, build_opener


SCHEMA = """
CREATE TABLE IF NOT EXISTS research_feeds(
 provider TEXT PRIMARY KEY, items TEXT NOT NULL DEFAULT '[]',
 fetched INTEGER DEFAULT 0, attempted INTEGER NOT NULL, error TEXT NOT NULL DEFAULT '');
"""
LOCK = threading.Lock()
MCP = 'https://app.openseo.so/mcp'
STOP = set("""i we he she it they them us their her his our your you me my mine its a an the of to from in at on
by for with or and not is was has have had were this that those as out like about are if then so but too into just
why who how when what where which can may might must could should do did does there here some more than these
would will been being be never after now all one two only get got first before because very once every no up
down back again off over other still while through said says say dont don't i'm it's""".split())


def normalize(text):
    return ' '.join(re.findall(r"[\w]+(?:['’][\w]+)*",text.casefold()))


def item(term,volume=None,intent=''):
    if not isinstance(term,str) or not normalize(term) or len(term)>100:
        raise ValueError('Each keyword needs 1–100 characters.')
    if volume in (None,''):
        volume=None
    elif not re.fullmatch(r'\d{1,13}',str(volume).replace(',','')):
        raise ValueError('Volume must be a whole number or blank.')
    else:
        volume=int(str(volume).replace(',',''))
    return dict(title=' '.join(term.split()),volume=volume,intent=str(intent or '')[:64])


def parse_csv(raw):
    if not isinstance(raw,str) or len(raw)>500000:
        raise ValueError('Choose a saved-keywords CSV up to 500 KB.')
    reader=csv.DictReader(io.StringIO(raw.lstrip('\ufeff')))
    headers=reader.fieldnames or []
    if 'Keyword' not in headers:
        raise ValueError('Use an OpenSEO export with a Keyword column.')
    volume=next((v for v in headers if v=='Volume' or v.startswith('Volume (')),None)
    rows={}
    for row in reader:
        entry=item(row['Keyword'],row.get(volume),row.get('Intent'))
        rows[normalize(entry['title'])]=entry
        if len(rows)>2000:
            raise ValueError('Import up to 2,000 unique keywords.')
    if not rows:
        raise ValueError('The export contains no keywords.')
    return list(rows.values())


def saved_keywords():
    from publishing import NoRedirect
    headers={'Authorization':'Bearer '+os.environ['OPENSEO_API_KEY'],
             'Accept':'application/json, text/event-stream','Content-Type':'application/json'}
    def rpc(method,params,ident=None):
        body=dict(jsonrpc='2.0',method=method,params=params)
        if ident is not None:
            body['id']=ident
        req=Request(MCP,json.dumps(body).encode(),headers)
        with build_opener(NoRedirect()).open(req,timeout=15) as response:
            if response.headers.get('Mcp-Session-Id'):
                headers['Mcp-Session-Id']=response.headers['Mcp-Session-Id']
            if ident is None:
                return
            raw=response.read(2_000_000).decode()
            if response.headers.get('Content-Type','').startswith('text/event-stream'):
                messages=[json.loads(x[5:].strip()) for x in raw.splitlines() if x.startswith('data:')]
            else:
                messages=[json.loads(raw)]
            for msg in messages:
                if msg.get('id')==ident and 'result' in msg:
                    return msg['result']
            raise ValueError('OpenSEO did not return the requested result.')
    init=rpc('initialize',dict(protocolVersion='2025-06-18',capabilities={},clientInfo=dict(name='clipit',version='1.0')),1)
    headers['MCP-Protocol-Version']=init['protocolVersion']
    rpc('notifications/initialized',{})
    result=rpc('tools/call',dict(name='list_saved_keywords',
               arguments=dict(projectId=os.environ['CLIPIT_OPENSEO_PROJECT'],limit=250)),2)
    return [item(r['keyword'],r.get('searchVolume'),r.get('intent')) for r in result['structuredContent']['rows']]


def sources():
    import library
    names=['GitHub weekly','Wikipedia','Hacker News']
    names.extend(k for k in ('YouTube popular','Twitch live') if not library.missing(k))
    if os.getenv('CLIPIT_OPENSEO_PROJECT') and os.getenv('OPENSEO_API_KEY'):
        names.append('OpenSEO')
    return names


def pull(name):
    import library
    if name=='OpenSEO':
        return saved_keywords()
    if name=='GitHub weekly':
        since=date.today()-timedelta(days=7)
        data=library.get('https://api.github.com/search/repositories',
                         dict(q='created:>'+str(since),sort='stars',per_page=10))
        return [dict(title=r['full_name'],source=r['html_url'],detail=str(r['stargazers_count'])+' stars · created this week')
                for r in data['items']]
    return library.search(name,'')


def save(db,name,items):
    stamp=int(time.time())
    db.execute('INSERT OR REPLACE INTO research_feeds VALUES(?,?,?,?,?)',
               (name,json.dumps(items),stamp,stamp,''))


def refresh(connect,force=False):
    if not LOCK.acquire(False):
        return
    try:
        with connect() as db:
            recent=dict(db.execute('SELECT provider,attempted FROM research_feeds'))
        due=[n for n in sources() if time.time()-recent.get(n,0)>(300 if force else 21600)]
        def update(name):
            try:
                rows=pull(name)
                with connect() as db:
                    save(db,name,rows)
            except Exception:
                # Keep credentials, query strings and remote error bodies out of the UI.
                with connect() as db:
                    db.execute("""INSERT INTO research_feeds(provider,attempted,error) VALUES(?,?,?)
                        ON CONFLICT(provider) DO UPDATE SET attempted=excluded.attempted,error=excluded.error""",
                        (name,int(time.time()),'Unavailable. Check network, permissions and quota.'))
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(update,due))
    finally:
        LOCK.release()


def worker(connect):
    while True:
        try:
            refresh(connect)
        except Exception:
            print('Research refresh unavailable. Check local storage.')
        time.sleep(21600)


def feeds(db):
    return [dict(provider=name,items=json.loads(raw),fetched=stamp,error=error,
                 stale=not name.startswith('OpenSEO') and time.time()-stamp>86400)
            for name,raw,stamp,error in db.execute('SELECT provider,items,fetched,error FROM research_feeds ORDER BY provider')]


def research(db):
    # Match whole phrases only. Search volume and trend signals remain separate.
    terms={}
    for feed in feeds(db):
        if feed['stale']:
            continue
        for row in feed['items']:
            title=row['title'].split(' · ')[0]
            parts=normalize(title).split()
            if feed['provider'].startswith('OpenSEO'):
                terms[normalize(title)]=(10+(row['volume'] or 0).bit_length(),feed['provider'])
            else:
                for n in (1,2,3):
                    for i in range(len(parts)-n+1):
                        phrase=parts[i:i+n]
                        if all(len(w)>2 and w not in STOP for w in phrase):
                            terms.setdefault(' '.join(phrase),(2*n,feed['provider']))
    return terms


def draft(text,terms,fixed=''):
    import creator_tools
    clean=' '.join(text.replace('<','').replace('>','').split())
    sentences=[s for s in re.split(r'(?<=[.!?])\s+',clean) if s]
    words=normalize(clean).split()
    counts=Counter()
    for i,w in enumerate(words):
        if w in STOP or not 3<=len(w)<=40 or w.isnumeric():
            continue
        counts[w]+=1
        if i and words[i-1] not in STOP and 2<len(words[i-1])<40-len(w) and not words[i-1].isnumeric():
            counts[words[i-1]+' '+w]+=1
    haystack=' '+' '.join(words)+' '
    for term in terms:
        if 0<len(term)<=40 and ' '+term+' ' in haystack:
            counts.setdefault(term,1)
    def weight(term):
        matches=terms.get(term,(0,''))[0]
        return matches+min(5,counts[term])+(1 if ' ' in term else 0)
    chosen=[]
    for term in sorted(counts,key=weight,reverse=True):
        if " " in term and counts[term]==1 and term not in terms:
            continue
        if not any(set(term.split()) & set(k.split()) for k in chosen):
            chosen.append(term)
        if len(chosen)==5:
            break
    def relevance(s):
        line=' '+normalize(s)+' '
        return sum(weight(k) for k in chosen if ' '+k+' ' in line)+(2 if s.endswith('?') else 0)
    candidates=[s for s in sentences[:4] if 14<=len(s)<=96]
    title=fixed or max(candidates,key=relevance,default=creator_tools.title(clean))
    others=[s for s in sentences[:4] if s!=title]
    if not others and clean:
        others=[clean]
    description=' '.join(others[:2])
    if len(description)>300:
        description=description[:299].rsplit(' ',1)[0]+'…'
    return dict(title=title,description=description,keywords=chosen,
                signals={k:terms[k][1] for k in chosen if k in terms})

SCHEMA += """
CREATE TABLE IF NOT EXISTS post_copy(
 clip_id TEXT PRIMARY KEY REFERENCES clips(id) ON DELETE CASCADE,
 description TEXT NOT NULL, keywords TEXT NOT NULL, signals TEXT NOT NULL);
"""


def attach(db,clip,text,fixed=False,terms=None):
    result=draft(text,terms if terms is not None else research(db),clip['title'] if fixed else '')
    title=result['title'] or clip['title']
    db.execute('UPDATE clips SET title=? WHERE id=?',(title,clip['id']))
    db.execute('INSERT INTO post_copy VALUES(?,?,?,?)',
               (clip['id'],result['description'],json.dumps(result['keywords']),json.dumps(result['signals'])))
    clip['title']=title


def edit(db,data):
    title=data.get('title')
    desc=data.get('description')
    tags=data.get('keywords')
    if not isinstance(title,str) or not 1<=len(title.strip())<=100 or not isinstance(desc,str) or len(desc)>1000:
        raise ValueError('Enter a title up to 100 characters and a description up to 1,000.')
    if not isinstance(tags,list) or len(tags)>8 or any(not isinstance(t,str) or not 1<=len(t.strip())<=40 for t in tags):
        raise ValueError('Use up to eight keywords, each 1–40 characters.')
    if re.search(r'[<>\x00-\x1f]',title+''.join(tags)) or re.search(r'[<>\x00]',desc):
        raise ValueError('Remove angle brackets and control characters.')
    ident=str(data.get('id'))
    if not db.execute("UPDATE clips SET title=? WHERE id=? AND status='needs_review'",(title.strip(),ident)).rowcount:
        raise ValueError('Only clips awaiting review can be edited.')
    db.execute("INSERT OR REPLACE INTO post_copy VALUES(?,?,?,?)",
               (ident,desc.strip(),json.dumps(list(dict.fromkeys(t.strip() for t in tags))),'{}'))


def overview(db):
    data=feeds(db)
    groups=Counter()
    for row in db.execute('SELECT keywords FROM post_copy ORDER BY rowid DESC LIMIT 500'):
        groups.update(set(json.loads(row[0])))
    return dict(feeds=data,providers=sources(),topics=[dict(title=k,count=v) for k,v in groups.most_common(20) if v>=2],
                automatic=os.getenv('CLIPIT_RESEARCH','1')=='1')


def package(clip):
    record=dict(clip)
    title=record['title'][:100]
    description=record.get('description') or ''
    caption=title+('\n\n'+description if description and description!=title else '')
    return title,description,caption,json.loads(record.get('keywords') or '[]')
