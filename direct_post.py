"""Native opt-in delivery. Never retry a write with an unknown outcome."""
import json
import seo
import os
import re
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener
import youtube_connection as yt

PREFIX={'Instagram':'INSTAGRAM','Facebook':'FACEBOOK','YouTube':'YOUTUBE','TikTok':'TIKTOK'}


def configured(platform):
    if platform not in PREFIX:
        return None
    prefix='CLIPIT_'+PREFIX[platform]
    account=os.getenv(prefix+'_ID','')
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,120}',account):
        return None
    if platform=='YouTube':
        if not all(os.getenv(k) for k in yt.SECRET_NAMES):
            return None
    elif not os.getenv(prefix+'_TOKEN'):
        return None
    return dict(profile='Direct · '+account,page='',native=account)


def call(url,token='',data=None,headers=None,method=None):
    headers=dict(headers or {})
    if token:
        headers['Authorization']='Bearer '+token
    if isinstance(data,dict):
        headers['Content-Type']='application/json'
        data=json.dumps(data).encode()
    req=Request(url,data=data,headers=headers,method=method)
    with build_opener(yt.NoRedirect()).open(req,timeout=300) as res:
        body=res.read(1024*1024)
        return json.loads(body) if body else {}, res.headers


def checked(url,*hosts):
    u=urlsplit(url)
    if u.scheme!='https' or u.netloc not in hosts:
        raise ValueError('Unexpected upload server.')
    return url


def send(clip,platform,account):
    path=Path(clip['output_path'])
    size=path.stat().st_size
    title,description,caption,tags=seo.package(clip)
    if not size:
        raise ValueError('Missing video.')
    info={'Content-Type':'video/mp4','Content-Length':str(size)}
    if platform=='YouTube':
        client,secret,refresh=[os.environ[k] for k in yt.SECRET_NAMES]
        token=call(yt.TOKEN_ENDPOINT,data=urlencode(dict(client_id=client,client_secret=secret,
                   refresh_token=refresh,grant_type='refresh_token')).encode())[0]['access_token']
        channels=call(yt.CHANNEL_ENDPOINT+'?part=id&mine=true',token)[0]['items']
        if [c['id'] for c in channels]!=[account]:
            raise ValueError('Unexpected YouTube account.')
        _,headers=call('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status',
                       token,dict(snippet=dict(title=title,description=description,tags=tags),status=dict(privacyStatus='public')),
                       {'X-Upload-Content-Type':'video/mp4','X-Upload-Content-Length':str(size)})
        url=checked(headers['Location'],'www.googleapis.com','youtube.googleapis.com')
        with path.open('rb') as stream:
            return call(url,token,stream,info,'PUT')[0]['id']
    token=os.environ['CLIPIT_'+PREFIX[platform]+'_TOKEN']
    if platform=='TikTok':
        api='https://open.tiktokapis.com/v2/'
        def tik(endpoint,payload=None):
            body=call(api+endpoint,token,payload)[0]
            if body.get('error',{}).get('code')!='ok':
                raise ValueError('TikTok rejected request.')
            return body['data']
        if tik('user/info/?fields=open_id')['user']['open_id']!=account:
            raise ValueError('Unexpected TikTok account.')
        creator=tik('post/publish/creator_info/query/',{})
        if ('PUBLIC_TO_EVERYONE' not in creator['privacy_level_options'] or
                clip['end_seconds']-clip['start_seconds']>creator['max_video_post_duration_sec']):
            raise ValueError('Creator settings do not allow this post.')
        chunk=min(size,10*1024*1024)
        count=size//chunk
        data=tik('post/publish/video/init/',dict(
            post_info=dict(title=caption,privacy_level='PUBLIC_TO_EVERYONE',disable_duet=True,
                           disable_stitch=True,disable_comment=True),
            source_info=dict(source='FILE_UPLOAD',video_size=size,chunk_size=chunk,total_chunk_count=count)))
        url=checked(data['upload_url'],'open-upload.tiktokapis.com','open-upload-us.tiktokapis.com',
                    'open-upload-eu.tiktokapis.com','open-upload-sg.tiktokapis.com')
        with path.open('rb') as stream:
            for i in range(count):
                start=i*chunk
                end=size if i==count-1 else start+chunk
                call(url,data=stream.read(end-start),headers={'Content-Type':'video/mp4',
                     'Content-Range':f'bytes {start}-{end-1}/{size}'},method='PUT')
        return data['publish_id']
    version=os.getenv('CLIPIT_GRAPH_VERSION','v24.0')
    if not re.fullmatch(r'v\d+\.\d+',version) or not account.isdigit():
        raise ValueError('Invalid Meta configuration.')
    graph='https://graph.facebook.com/'+version+'/'
    def post(endpoint,**fields):
        return call(graph+endpoint,token,urlencode(fields).encode())[0]
    fb=platform=='Facebook'
    if fb:
        if call(graph+'me?fields=id',token)[0]['id']!=account:
            raise ValueError('Unexpected Facebook Page.')
        endpoint=account+'/video_reels'
        init=post(endpoint,upload_phase='start')
        ident=init['video_id']
        url=checked(init['upload_url'],'rupload.facebook.com')
    else:
        init=post(account+'/media',media_type='REELS',upload_type='resumable',caption=caption)
        ident=init['id']
        url=checked(init['uri'],'rupload.facebook.com')
    with path.open('rb') as stream:
        uploaded=call(url,data=stream,headers={**info,'Authorization':'OAuth '+token,
                      'offset':'0','file_size':str(size)})[0]
    if uploaded.get('success') is not True:
        raise ValueError('Upload unconfirmed.')
    if fb:
        if post(endpoint,upload_phase='finish',video_id=ident,video_state='PUBLISHED',description=caption).get('success') is not True:
            raise ValueError('Reel unconfirmed.')
        return ident
    for _ in range(30):
        status=call(graph+ident+'?fields=status_code',token)[0]['status_code']
        if status=='FINISHED':
            return post(account+'/media_publish',creation_id=ident)['id']
        if status!='IN_PROGRESS':
            break
        time.sleep(5)
    raise ValueError('Instagram processing unconfirmed.')
