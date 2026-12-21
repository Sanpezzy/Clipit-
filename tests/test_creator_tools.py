import io
import json
import os
import unittest
from unittest.mock import patch
import creator_tools as tools
import humanizer


class Tools(unittest.TestCase):
    def test_title(self):
        self.assertEqual(tools.title('The light went out. Then it spoke.'),'The light went out.')
        self.assertLessEqual(len(tools.title('Blue sky '*100)),96)

    def test_brief(self):
        self.assertEqual(tools.brief('auto','story'),tools.brief('story','base'))
        self.assertIn('unexpected',tools.brief('story','base'))
        for mode in tools.MODES:
            self.assertTrue(tools.brief(mode,'base'))
        with self.assertRaises(ValueError):
            tools.brief('custom','base')

    @patch('creator_tools.build_opener')
    @patch.dict(os.environ,CLIPIT_HOOK_MODEL='local',CLIPIT_HOOK_PROVIDER='ollama')
    def test_ollama(self,opener):
        msg=dict(content=json.dumps(dict(hook='I heard 3 knocks.')))
        opener.return_value.open.return_value=io.BytesIO(json.dumps(dict(message=msg)).encode())
        draft='[ai] There were 3 knocks.\nShe stayed.'
        self.assertEqual(humanizer.suggest(draft,'story'),'[ai] I heard 3 knocks.\nShe stayed.')
        request=opener.return_value.open.call_args.args[0]
        self.assertNotIn(b'She stayed',request.data)
        self.assertEqual(request.full_url,'http://127.0.0.1:11434/api/chat')

    @patch('creator_tools.build_opener')
    @patch.dict(os.environ,CLIPIT_HOOK_MODEL='local',CLIPIT_HOOK_PROVIDER='omniroute',CLIPIT_ALLOW_ROUTED_TEXT='')
    def test_routing(self,opener):
        with self.assertRaises(ValueError):
            tools.external_hook('secret','story')
        opener.assert_not_called()
        with patch.dict(os.environ,CLIPIT_ALLOW_ROUTED_TEXT='1',CLIPIT_OMNIROUTE_KEY='token'):
            reply=dict(choices=[dict(message=dict(content=json.dumps(dict(hook='The wind stopped.'))))])
            opener.return_value.open.return_value=io.BytesIO(json.dumps(reply).encode())
            self.assertEqual(tools.external_hook('The wind went still.','story'),'The wind stopped.')

    @patch('creator_tools.build_opener')
    @patch.dict(os.environ,CLIPIT_TRYPOST_KEY='test')
    def test_metrics(self,opener):
        post='9d3c1f2a-6b4e-4c8a-9f1e-2a7b5c8d0e41'
        snapshot=dict(views_count=None,impressions_count=1200,reactions_count=51,date='2026-11-01')
        data=dict(post_id=post,publish_status='published',platform='instagram-facebook',
                  platform_url='https://www.instagram.com/reel/test',metrics=dict(available=True,snapshot=snapshot))
        for count in (None,300):
            snapshot['views_count']=count
            opener.return_value.open.return_value=io.BytesIO(json.dumps(data).encode())
            if count:
                result=tools.trypost(post)
                self.assertEqual(result['platform'],'Instagram')
                self.assertIsNone(result['likes'])
                self.assertEqual(result['views'],300)
            else:
                with self.assertRaises(ValueError):
                    tools.trypost(post)
        with self.assertRaises(ValueError):
            tools.trypost('../bad')
