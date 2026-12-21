"""Read-only platform statistics for accepted, account-bound native receipts."""
import json
import os
import re
import sqlite3
import time
from urllib.parse import urlencode
import direct_post
import learning

STATUS={'last':None,'updated':0,'failed':0}


def stats(platform,ident,account):
    if not re.fullmatch(r'[\w.~:-]{1,120}',ident,re.ASCII):
        raise ValueError('Invalid receipt')
    call=direct_post.call
    if platform=='YouTube':
        client,secret,refresh=[os.environ[k] for k in direct_post.yt.SECRET_NAMES]
        token=call(direct_post.yt.TOKEN_ENDPOINT,data=urlencode(dict(client_id=client,client_secret=secret,
                   refresh_token=refresh,grant_type='refresh_token')).encode())[0]['access_token']
        video=call('https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics,status&id='+ident,token)[0]['items'][0]
        if video['snippet']['channelId']!=account or video['status']['privacyStatus']!='public':
            raise ValueError('Channel or visibility mismatch')
        return int(video['statistics']['viewCount']),int(video['statistics']['likeCount'])
    token=os.environ['CLIPIT_'+platform.upper()+'_TOKEN']
    if platform=='TikTok':
        root='https://open.tiktokapis.com/v2/'
        if call(root+'user/info/?fields=open_id',token)[0]['data']['user']['open_id']!=account:
            raise ValueError('Creator mismatch')
        result=call(root+'post/publish/status/fetch/',token,{'publish_id':ident})[0]['data']
        if result['status']!='PUBLISH_COMPLETE':
            raise ValueError('Pending')
        ids=result.get('publicaly_available_post_id') or result['publicly_available_post_id']
        video=call(root+'video/query/?fields=view_count,like_count',token,
                   {'filters':{'video_ids':[str(ids[0])]}})[0]['data']['videos'][0]
        return int(video['view_count']),int(video['like_count'])
    version=os.getenv('CLIPIT_GRAPH_VERSION','v24.0')
    if not re.fullmatch(r'v\d+\.\d+',version):
        raise ValueError('Invalid version')
    url=f'https://graph.facebook.com/{version}/{ident}'
    if platform=='Instagram':
        item=call(url+'?fields=owner,like_count',token)[0]
        if item['owner']['id']!=account:
            raise ValueError('Owner mismatch')
        views=call(url+'/insights?metric=views',token)[0]['data'][0]['values'][0]['value']
        return int(views),int(item['like_count'])
    item=call(url+'?fields=from,likes.limit(0).summary(true)',token)[0]
    if item['from']['id']!=account:
        raise ValueError('Page mismatch')
    views=call(url+'/video_insights?metric=total_video_views',token)[0]['data'][0]['values'][0]['value']
    return int(views),int(item['likes']['summary']['total_count'])


def sync(connect):
    with connect() as db:
        if not db.execute('SELECT enabled FROM learning_settings').fetchone()[0]:
            return
        jobs=db.execute("""SELECT r.platform,r.clip_id,d.receipt,d.target FROM distribution_requests r
            JOIN dispatches d ON d.request_id=r.id JOIN experiments e ON e.clip_id=r.clip_id
            LEFT JOIN performance p ON p.clip_id=r.clip_id AND p.platform=r.platform
            WHERE d.state='accepted' AND r.cancelled_at IS NULL AND d.receipt!=''
            AND json_extract(d.target,'$.native') IS NOT NULL
            AND (p.origin IS NULL OR p.origin='native') AND datetime(r.scheduled_at)>=datetime('now','-30 days')
            ORDER BY p.updated,random() LIMIT 40""").fetchall()
    updated=failed=0
    for platform,clip,receipt,target in jobs:
        account=json.loads(target).get('native')
        if not account or os.getenv('CLIPIT_'+platform.upper()+'_ID')!=account:
            continue
        try:
            views,likes=stats(platform,receipt,account)
            with connect() as db:
                learning.record(db,clip,platform,views,likes,None,None,'native:'+receipt,'native')
            updated+=1
        except (OSError,ValueError,IndexError,KeyError,TypeError,sqlite3.Error):
            failed+=1
    STATUS.update(last=int(time.time()),updated=updated,failed=failed)


def worker(connect):
    while True:
        try:
            sync(connect)
        except Exception:
            STATUS.update(last=int(time.time()),updated=0,failed=1)
        time.sleep(21600)
