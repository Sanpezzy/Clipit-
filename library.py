"""Server-only provider requests. The browser can select only recent search hits."""
import functools
import json
import os
import re
import secrets
import subprocess
import tempfile
import time
from datetime import date, timedelta
from urllib.parse import urlencode, quote, urlsplit
from urllib.request import Request, build_opener
from urllib.error import HTTPError
from publishing import NoRedirect

KEYS = {'NASA video':(), 'NASA audio':(), 'Wikipedia':(), 'Hacker News':(),
        'Pexels':('PEXELS_KEY',), 'Pixabay':('PIXABAY_KEY',),
        'Freesound CC0':('FREESOUND_KEY','FREESOUND_USE_APPROVED'),
        'YouTube popular':('YOUTUBE_API_KEY',), 'Twitch live':('TWITCH_CLIENT_ID','TWITCH_TOKEN')}
HOSTS = {'NASA video':{'images-assets.nasa.gov'},'NASA audio':{'images-assets.nasa.gov'},
         'Pexels':{'videos.pexels.com','player.vimeo.com'},'Pixabay':{'cdn.pixabay.com','videos.pixabay.com'},
         'Freesound CC0':{'cdn.freesound.org','freesound.org'}}
hits = {}


def missing(provider):
    return ['CLIPIT_'+k for k in KEYS[provider] if not os.getenv('CLIPIT_'+k)
            or (k.endswith('APPROVED') and os.getenv('CLIPIT_'+k)!='1')]


def fetch(url, params=None, headers=None, limit=4_000_000):
    req = Request(url + ('?'+urlencode(params) if params else ''),
                  headers={'User-Agent':'CLIPIT/1.0 (https://github.com/Sanpezzy/Clipit-)', **(headers or {})})
    try:
        with build_opener(NoRedirect()).open(req, timeout=12) as response:
            body = response.read(limit+1)
    except HTTPError as e:
        raise ValueError(f'Provider returned HTTP {e.code}. Check access and quota.') from None
    except OSError:
        raise ValueError('Provider unreachable. Check network access.') from None
    if len(body)>limit:
        raise ValueError('Provider response exceeds the size limit.')
    return body


def get(url, params=None, headers=None):
    try:
        return json.loads(fetch(url,params,headers))
    except (json.JSONDecodeError,UnicodeError):
        raise ValueError('Provider returned invalid data.') from None


def records(provider,q):
    env=os.environ
    if provider.startswith('NASA'):
        kind=provider.split()[1]
        items=get('https://images-api.nasa.gov/search',dict(q=q,media_type=kind,page_size=8))
        for item in items['collection']['items']:
            row=item['data'][0]
            ident=quote(row['nasa_id'],safe='')
            yield row['title'], 'https://images.nasa.gov/details/'+ident, ident
    elif provider=='Pexels':
        for row in get('https://api.pexels.com/videos/search',dict(query=q,per_page=8),
                       {'Authorization':env['CLIPIT_PEXELS_KEY']})['videos']:
            files=[f for f in row['video_files'] if f['file_type']=='video/mp4' and f.get('width')]
            if files:
                yield f"{row['user']['name']} · {row['duration']}s",row['url'],min(files,key=lambda f:abs(f['width']-1080))['link']
    elif provider=='Pixabay':
        for row in get('https://pixabay.com/api/videos/',dict(key=env['CLIPIT_PIXABAY_KEY'],q=q,safesearch='true',per_page=8))['hits']:
            yield row['tags']+' · '+row['user'],row['pageURL'],row['videos']['medium']['url']
    elif provider=='Freesound CC0':
        params=dict(query=q,filter='license:"Creative Commons 0" duration:[0.2 TO 15]',fields='name,license,url,previews',page_size=8)
        for row in get('https://freesound.org/apiv2/search/text/',params,
                       {'Authorization':'Token '+env['CLIPIT_FREESOUND_KEY']})['results']:
            if 'creativecommons.org/publicdomain/zero/' in row['license']:
                yield row['name'],row['url'],row['previews']['preview-hq-mp3']
    elif provider=='YouTube popular':
        params=dict(part='snippet,statistics',chart='mostPopular',regionCode='US',maxResults=30)
        for row in get('https://www.googleapis.com/youtube/v3/videos',params,{'X-Goog-Api-Key':env['CLIPIT_YOUTUBE_API_KEY']})['items']:
            yield row['snippet']['title'],'https://www.youtube.com/watch?v='+row['id'],None
    elif provider=='Twitch live':
        headers={'Client-Id':env['CLIPIT_TWITCH_CLIENT_ID'],'Authorization':'Bearer '+env['CLIPIT_TWITCH_TOKEN']}
        for row in get('https://api.twitch.tv/helix/streams',{'first':30},headers)['data']:
            yield f"{row['title']} · {row['viewer_count']} watching",'https://www.twitch.tv/'+row['user_login'],None
    elif provider=='Wikipedia':
        day=(date.today()-timedelta(days=2)).strftime('%Y/%m/%d')
        for row in get('https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/'+day)['items'][0]['articles'][:100]:
            name=row['article']
            if name!='Main_Page' and ':' not in name:
                yield f"{name.replace('_',' ')} · {row['views']} views on {day}",'https://en.wikipedia.org/wiki/'+quote(name),None
    else:
        from concurrent.futures import ThreadPoolExecutor
        root='https://hacker-news.firebaseio.com/v0/'
        ids=get(root+'topstories.json')[:8]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for row in pool.map(lambda i:get(root+f'item/{int(i)}.json'),ids):
                if row and row.get('title'):
                    yield row['title'],'https://news.ycombinator.com/item?id='+str(row['id']),None


@functools.lru_cache(maxsize=64)
def cached(provider,q,period):
    return list(records(provider,q))


def search(provider,q):
    if not isinstance(provider,str) or provider not in KEYS or not isinstance(q,str) or len(q)>90:
        raise ValueError('Choose a provider and enter up to 90 characters.')
    if missing(provider):
        raise ValueError('Configure '+', '.join(missing(provider))+' on the host.')
    q=q.strip()
    if provider in HOSTS and not q:
        raise ValueError('Enter a footage or sound search term.')
    kind='audio' if provider in ('NASA audio','Freesound CC0') else 'video' if provider in HOSTS else 'trend'
    rows=[]
    try:
        period=86400 if provider=='Pixabay' else 300
        for title,source,media in cached(provider,q if kind!='trend' else '',int(time.time()/period)):
            if not source.startswith('https://') or (kind=='trend' and q.casefold() not in title.casefold()):
                continue
            row=dict(title=title[:220],source=source,kind=kind)
            if media:
                key=secrets.token_hex(16)
                hits[key]=(time.monotonic(),provider,media,row.copy())
                row['key']=key
                while len(hits)>256:
                    hits.pop(next(iter(hits)),None)
            rows.append(row)
            if len(rows)==8:
                break
    except (KeyError,IndexError,TypeError,AttributeError):
        raise ValueError('Provider format changed. Try another source.') from None
    return rows


def save(key,data,ffmpeg):
    hit=hits.get(str(key))
    if not hit or time.monotonic()-hit[0]>900:
        raise ValueError('Search again to refresh this selection.')
    _,provider,url,row=hit
    audio=row['kind']=='audio'
    suffix='.mp3' if audio else '.mp4'
    if provider.startswith('NASA'):
        files=get('https://images-api.nasa.gov/asset/'+url)
        links=[i['href'] for i in files['collection']['items'] if i['href'].lower().endswith(suffix)]
        if not links:
            raise ValueError('No compatible NASA file. Choose another result.')
        url=min(links,key=lambda s:0 if '~medium' in s else 1).replace('http://','https://',1)
    parts=urlsplit(url)
    if parts.scheme!='https' or parts.netloc not in HOSTS[provider]:
        raise ValueError('Unsupported media host. Choose another result.')
    folder=data/('effects' if audio else 'stock')
    folder.mkdir(exist_ok=True,parents=True)
    name=provider+' - '+re.sub(r'[^\w -]','',row['title'])[:48]+' '+key[:6]
    target=folder/(name+('.wav' if audio else '.mp4'))
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        from pathlib import Path
        raw=Path(tmp)/('source'+suffix)
        try:
            with build_opener(NoRedirect()).open(Request(url,headers={'User-Agent':'CLIPIT/1.0'}), timeout=25) as response, raw.open('wb') as out_file:
                limit=16_000_000 if audio else 100_000_000
                deadline=time.monotonic()+120
                while block:=response.read(256*1024):
                    if out_file.tell()+len(block)>limit or time.monotonic()>deadline:
                        raise ValueError('Media exceeds size or time limit. Choose another item.')
                    out_file.write(block)
        except OSError:
            raise ValueError('Media unavailable. Refresh the search or try another file.') from None
        out=Path(tmp)/target.name
        args=['-t','15','-ac','1','-ar','44100','-vn','-c:a','pcm_s16le'] if audio else ['-t','90','-an','-map','0:v:0','-c:v','copy']
        try:
            subprocess.run([ffmpeg,'-nostdin','-v','error','-protocol_whitelist','file','-f','mp3' if audio else 'mov','-i',str(raw),*args,str(out)],
                           check=True,capture_output=True,timeout=60)
            if out.stat().st_size<1000:
                raise ValueError('No playable media found.')
        except (OSError,subprocess.SubprocessError):
            raise ValueError('Cannot decode this item. Check FFmpeg or choose another.') from None
        target.with_suffix('.url').write_text(row['source'])
        out.replace(target)
    return dict(name=name,kind=row['kind'],source=row['source'])


def effects(data):
    return {p.stem:p for p in (data/'effects').glob('*.wav') if not p.is_symlink() and p.with_suffix('.url').is_file()}


def mix(movie,sound,ffmpeg):
    output=movie.with_suffix('.mixed.mp4')
    try:
        subprocess.run([ffmpeg,'-v','error','-i',str(movie),'-i',str(sound),'-filter_complex',
                    '[1:a]volume=0.18,afade=t=in:d=0.04[fx];[0:a][fx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.96[a]',
                    '-map','0:v','-map','[a]','-c:v','copy','-c:a','aac',str(output)],check=True,timeout=120,capture_output=True)
    except (OSError, subprocess.SubprocessError):
        raise ValueError('Sound mixing failed. Check FFmpeg and the selected effect.') from None
    output.replace(movie)
