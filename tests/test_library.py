import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import library
import originals
import direct_post
import publishing


class LibraryTests(unittest.TestCase):
    def setUp(self):
        library.hits.clear()
        library.cached.cache_clear()
        self.addCleanup(library.cached.cache_clear)

    @patch.dict(os.environ,{},clear=True)
    def test_no_key_or_forged_link(self):
        with self.assertRaisesRegex(ValueError,'PEXELS_KEY'):
            library.search('Pexels','forest')
        with self.assertRaises(ValueError):
            library.save('https://localhost',None,None)

    @patch.dict(os.environ,CLIPIT_PEXELS_KEY='private')
    @patch('library.get')
    def test_private_download_url(self,get):
        get.return_value={'videos':[dict(user={'name':'Alex'},duration=4,url='https://pexels.com/video/1',
                                video_files=[dict(file_type='video/mp4',width=720,link='https://localhost/private')])]}
        result=library.search('Pexels','fox')[0]
        self.assertNotIn('private',json.dumps(result))
        with self.assertRaisesRegex(ValueError,'host'):
            library.save(result['key'],None,None)

    @patch.dict(os.environ,CLIPIT_YOUTUBE_API_KEY='key',CLIPIT_TWITCH_CLIENT_ID='id',CLIPIT_TWITCH_TOKEN='token')
    def test_trends_no_download(self):
        for provider,body in [('YouTube popular',dict(items=[dict(id='id',snippet=dict(title='ABC'))])),
                              ('Twitch live',dict(data=[dict(title='ABC',user_login='a',viewer_count=53)])),
                              ('Wikipedia',dict(items=[dict(articles=[dict(article='ABC',views=2)])]))]:
            with patch('library.get',return_value=body):
                row=library.search(provider,'abc')[0]
                self.assertEqual(row['kind'],'trend')
                self.assertNotIn('key',row)
        with patch('library.get',side_effect=[[1],dict(id=1,title='Headline')]):
            self.assertEqual(library.search('Hacker News','')[0]['title'],'Headline')

    @patch.dict(os.environ,CLIPIT_FREESOUND_KEY='key',CLIPIT_FREESOUND_USE_APPROVED='1',CLIPIT_PIXABAY_KEY='key')
    def test_media(self):
        with patch('library.get',return_value=dict(results=[dict(license='noncommercial'),
                dict(license='https://creativecommons.org/publicdomain/zero/1.0/',name='Rain',
                     url='https://freesound.org/s/1',previews={'preview-hq-mp3':'https://cdn.freesound.org/test.mp3'})])):
            self.assertEqual(len(library.search('Freesound CC0','rain')),1)
        with patch('library.get',return_value=dict(hits=[dict(tags='Rain',user='A',pageURL='https://pixabay.com/1',
                videos={'medium':{'url':'https://cdn.pixabay.com/test.mp4'}})])):
            self.assertEqual(library.search('Pixabay','rain')[0]['kind'],'video')

    @unittest.skipUnless(shutil.which('ffmpeg'),'needs ffmpeg')
    def test_real_download_processing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            video=root/'short.mp4'
            sound=root/'sound.mp3'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=size=160x90:duration=2',
                            '-f','lavfi','-i','sine=duration=2','-c:v','libx264','-c:a','aac',video],check=True)
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=duration=1',sound],check=True)
            for name,path in [('NASA video',video),('NASA audio',sound)]:
                records={'collection':{'items':[{'data':[dict(nasa_id='abc',title='Moon')]}]}}
                assets={'collection':{'items':[{'href':'https://images-assets.nasa.gov/test'+path.suffix}]}}
                with patch('library.get',side_effect=[records,assets]),patch('library.build_opener') as opener:
                    opener.return_value.open.return_value=io.BytesIO(path.read_bytes())
                    hit=library.search(name,'Moon')[0]
                    saved=library.save(hit['key'],root,'ffmpeg')
                if name=='NASA video':
                    self.assertEqual(originals.catalog(root)[saved['name']][1],hit['source'])
            before=video.read_bytes()
            library.mix(video,library.effects(root)[saved['name']],'ffmpeg')
            self.assertNotEqual(before,video.read_bytes())
            self.assertEqual(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type',
                '-of','csv=p=0',video]).split(),[b'video',b'audio'])


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        env={'CLIPIT_DIRECT_PLATFORMS':','.join(publishing.CHANNELS),'CLIPIT_LIVE_POSTS':'1','CLIPIT_AUTH_TOKEN':'x'*32}
        for p in publishing.CHANNELS:
            env['CLIPIT_'+p.upper()+'_ID']='123'
            env['CLIPIT_'+p.upper()+'_TOKEN']='private'
        env.update(dict.fromkeys(direct_post.yt.SECRET_NAMES,'private'))
        ctx=patch.dict(os.environ,env,clear=True)
        ctx.start()
        self.addCleanup(ctx.stop)
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path=Path(folder.name)/'clip.mp4'
        path.write_bytes(b'video')
        self.clip=dict(title='Moon',output_path=str(path),start_seconds=0,end_seconds=20)

    @patch('direct_post.call')
    def test_all_destinations(self,call):
        ok=lambda **d:dict(error=dict(code='ok'),data=d)
        for platform,responses in {
            'YouTube':[{'access_token':'access'},{'items':[dict(id='123')]},({},dict(Location='https://www.googleapis.com/upload')),dict(id='post')],
            'TikTok':[ok(user=dict(open_id='123')),ok(privacy_level_options=['PUBLIC_TO_EVERYONE'],max_video_post_duration_sec=60),
                      ok(upload_url='https://open-upload.tiktokapis.com/upload',publish_id='post'),{}],
            'Facebook':[dict(id='123'),dict(upload_url='https://rupload.facebook.com/upload',video_id='post'),dict(success=True),dict(success=True)],
            'Instagram':[dict(id='container',uri='https://rupload.facebook.com/upload'),dict(success=True),dict(status_code='FINISHED'),dict(id='post')]
        }.items():
            with self.subTest(platform=platform):
                call.side_effect=[r if isinstance(r,tuple) else (r,{}) for r in responses]
                target=publishing.destination(platform)
                self.assertNotIn('private',json.dumps(target))
                self.assertEqual(publishing.send(self.clip,platform,target,'id'),'post')

    @patch('direct_post.call',return_value=({'id':'other'},{}))
    def test_mismatch(self,call):
        with self.assertRaises(ValueError):
            direct_post.send(self.clip,'Facebook','123')
        self.assertEqual(call.call_count,1)
        with self.assertRaises(ValueError):
            direct_post.checked('https://rupload.facebook.com.bad/','rupload.facebook.com')
        os.environ['CLIPIT_LIVE_POSTS']='0'
        self.assertIsNone(publishing.destination('TikTok'))
