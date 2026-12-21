import io
import json
import os
import sqlite3
import unittest
from unittest.mock import patch

import seo


class ResearchTests(unittest.TestCase):
    def test_csv(self):
        rows=seo.parse_csv('Keyword,Volume,Intent\nfloor thirteen,"1,240",informational\nlight,,\n')
        self.assertEqual([r['volume'] for r in rows],[1240,None])
        with self.assertRaises(ValueError):
            seo.parse_csv('Keyword,Volume\nlight,unknown')

    @patch.dict(os.environ,OPENSEO_API_KEY='fixture',CLIPIT_OPENSEO_PROJECT='test')
    @patch('seo.build_opener')
    def test_read_only(self,opener):
        def reply(data):
            response=io.BytesIO(json.dumps(data).encode())
            response.headers={'Mcp-Session-Id':'abc'}
            return response
        send=opener.return_value.open
        send.side_effect=[reply(dict(id=1,result=dict(protocolVersion='2025-06-18'))),reply({}),
                          reply(dict(id=2,result=dict(structuredContent=dict(rows=[dict(keyword='light',searchVolume=20)]))))]
        self.assertEqual(seo.saved_keywords()[0]['volume'],20)
        calls=[json.loads(c.args[0].data) for c in send.call_args_list]
        self.assertEqual([c['method'] for c in calls],['initialize','notifications/initialized','tools/call'])
        self.assertEqual(calls[-1]['params']['name'],'list_saved_keywords')

    def test_matching(self):
        text='What happened here? The elevator skipped floor thirteen.'
        terms={'floor thirteen':(10,'CSV'),'new cars':(100,'CSV')}
        result=seo.draft(text,terms)
        self.assertEqual(result['title'],'The elevator skipped floor thirteen.')
        self.assertEqual(result['signals'],{'floor thirteen':'CSV'})
        self.assertEqual(seo.draft(text,terms,'Episode I')['title'],'Episode I')

    def test_approval_locks_copy(self):
        db=sqlite3.connect(':memory:')
        db.row_factory=sqlite3.Row
        db.executescript("CREATE TABLE clips(id TEXT PRIMARY KEY,title TEXT,status TEXT); INSERT INTO clips VALUES('1','First','needs_review');"+seo.SCHEMA)
        data=dict(id='1',title='Last',description='Story',keywords=['floor','floor'])
        seo.edit(db,data)
        row=db.execute('SELECT * FROM clips JOIN post_copy ON clips.id=post_copy.clip_id').fetchone()
        self.assertEqual(seo.package(row),('Last','Story','Last\n\nStory',['floor']))
        db.execute("UPDATE clips SET status='approved'")
        with self.assertRaises(ValueError):
            seo.edit(db,data)
