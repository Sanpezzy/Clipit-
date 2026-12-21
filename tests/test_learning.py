import json
import os
import random
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import app
import editing
import insights
import learning
import sourcing


class Experiments(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.row_factory=sqlite3.Row
        self.db.executescript(app.SCHEMA+learning.SCHEMA)
        self.addCleanup(self.db.close)

    def clip(self,variant,i,source=None):
        key=variant+str(i)
        self.db.execute("""INSERT INTO clips(id,title,source_path,start_seconds,end_seconds,moment_seconds,
                     status,quality,created_at) VALUES(?,?,?,0,30,10,'approved','passed','today')""",
                     (key,key,source or key))
        learning.assign(self.db,key,(variant,'test'))
        return key

    def result(self,key,rate,platform='YouTube',views=100):
        learning.record(self.db,key,platform,views,None,rate,rate//2,'https://example.org/'+key,'reported')

    def test_real_assignment_and_learning(self):
        self.assertEqual(learning.choose(self.db)[0],'base')
        for i in range(3):
            for arm in learning.LABELS:
                self.result(self.clip(arm,i),80 if arm=='hook' else 50)
        self.assertEqual(learning.choose(self.db,random.Random(0))[0],'hook')
        self.assertEqual(learning.report(self.db)['comparisons'][0]['win_rate'],100)
        self.assertEqual(learning.assign(self.db,'base0'),'base')
        for i in range(3):
            self.result('hook'+str(i),25)
        self.assertEqual(learning.report(self.db)['leader'],'base')
        self.assertEqual(learning.report(self.db)['results'],15)

    def test_sparse_outlier_platform_and_duplicates(self):
        for i in range(3):
            self.result(self.clip('base',i),30)
            self.result(self.clip('story',i),90,'TikTok')
            self.result(self.clip('captions',i,'same'),88)
            self.result(self.clip('hook',i),98,views=99)
            self.result(self.clip('edit',i),100 if not i else 20)
        report=learning.report(self.db)
        self.assertEqual(len(report['comparisons']),1)
        self.assertEqual(report['leader'],'base')
        self.db.execute('UPDATE learning_settings SET enabled=0')
        self.assertEqual(learning.choose(self.db),('base','Learning paused'))

    def test_reject_invalid(self):
        key=self.clip('base',0)
        for val in (101,-1,True,0.5):
            with self.assertRaises(ValueError):
                self.result(key,val)
        self.db.execute("UPDATE clips SET status='needs_review'")
        with self.assertRaises(ValueError):
            self.result(key,20)

    def test_clip_arcs(self):
        words=[dict(text=str(i),start=i,end=i+.5) for i in range(90)]
        def span(v):
            return sourcing.rank([dict(seconds=45,score=1)],words,90,v)[0][1:3]
        self.assertEqual(span('base'),(35,65))
        self.assertEqual(span('hook'),(42,72))
        self.assertEqual(span('story'),(30,70))

    def test_ffmpeg_all_treatments(self):
        segments=[dict(text=str(i),start=i,end=i+.85) for i in range(8)]
        transcript={'segments':json.dumps(segments)}
        clip=dict(start_seconds=0,end_seconds=8,moment_seconds=3)
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,CLIPIT_LICENSED_MUSIC=''):
            signatures=set()
            for arm in learning.LABELS:
                cmd=['ffmpeg','-v','error','-filter_threads','1','-f','lavfi','-i',
                     'color=s=90x160:r=3:d=8','-vf','scale=1080:1920','-f','null','-']
                self.assertTrue(editing.apply_effects(cmd,clip,transcript,folder,False,variant=arm))
                track=Path(folder,'words.ass').read_text()
                signatures.add((cmd[cmd.index('-vf')+1],track))
                subprocess.run(cmd,check=True,cwd=folder,timeout=30)
            self.assertEqual(len(signatures),5)

    @patch.dict(os.environ,{'CLIPIT_YOUTUBE_CLIENT_ID':'id','CLIPIT_YOUTUBE_CLIENT_SECRET':'secret',
        'CLIPIT_YOUTUBE_REFRESH_TOKEN':'refresh','CLIPIT_TIKTOK_TOKEN':'tok','CLIPIT_INSTAGRAM_TOKEN':'ig',
        'CLIPIT_FACEBOOK_TOKEN':'fb'})
    @patch('insights.direct_post.call')
    def test_native_stats(self,call):
        fixtures={
            'YouTube':[dict(access_token='token'),dict(items=[dict(snippet=dict(channelId='abc'),
                status=dict(privacyStatus='public'),statistics=dict(viewCount='120',likeCount='12'))])],
            'TikTok':[dict(data=dict(user=dict(open_id='abc'))),dict(data=dict(status='PUBLISH_COMPLETE',
                publicaly_available_post_id=[1])),dict(data=dict(videos=[dict(view_count=120,like_count=12)]))],
            'Facebook':[{'from':{'id':'abc'},'likes':{'summary':{'total_count':12}}},dict(data=[dict(values=[dict(value=120)])])],
            'Instagram':[dict(owner=dict(id='abc'),like_count=12),dict(data=[dict(values=[dict(value=120)])])]}
        for platform,records in fixtures.items():
            call.side_effect=[(r,{}) for r in records]
            self.assertEqual(insights.stats(platform,'123','abc'),(120,12))
