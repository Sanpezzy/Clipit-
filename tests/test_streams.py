import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

import media_review
import sourcing
import streams


class Streams(unittest.TestCase):
    def test_links(self):
        for path in ['youtu.be/BaW_jenozKc?t=1', 'youtube.com/live/BaW_jenozKc',
                     'youtube.com/shorts/BaW_jenozKc', 'youtube.com/watch?v=BaW_jenozKc&list=xx']:
            self.assertEqual(streams.canonical('https://'+path),'https://www.youtube.com/watch?v=BaW_jenozKc')
        for path in ('nasa','videos/123','nasa/clip/abc'):
            self.assertEqual(streams.canonical('https://twitch.tv/'+path),'https://www.twitch.tv/'+path)
        for url in ('https://twitch.tv/videos/x', 'https://youtube.com/watch?v=file',
                    'https://user@twitch.tv/nasa', 'http://twitch.tv/test'):
            with self.assertRaises(ValueError):
                streams.canonical(url)
        self.assertIsNone(streams.canonical('https://youtube.com.example.org/video.mp4'))

    @patch('streams.subprocess.run')
    def test_endpoint(self, run):
        run.return_value.returncode=0
        for url in ('https://127.0.0.1/test', 'https://evilgooglevideo.com/', 'file:///tmp/media'):
            run.return_value.stdout=json.dumps(dict(url=url,protocol='https'))
            with self.assertRaises(ValueError):
                streams.resolve('https://www.youtube.com/watch?v=BaW_jenozKc')

    @patch("streams.subprocess.run")
    def test_split_streams(self, run):
        run.return_value.returncode = 0
        urls = ["https://cdn.googlevideo.com/video","https://cdn.googlevideo.com/audio"]
        run.return_value.stdout = json.dumps({"requested_formats":[{"url":u,"protocol":"https"} for u in urls]})
        self.assertEqual(streams.resolve("https://www.youtube.com/watch?v=BaW_jenozKc"), (urls, False))

    def test_dialogue(self):
        w=[dict(start=i,end=i+.5,text='end.' if i in (0,28) else 'word') for i in range(30)]
        self.assertEqual(sourcing.dialogue_bounds(w,0,30,10),(1,28.8))

    @unittest.skipUnless(shutil.which('openssl') and shutil.which('ffmpeg'), 'needs TLS and FFmpeg')
    def test_hls(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            run=subprocess.run
            run('openssl req -x509 -newkey rsa:2048 -nodes -keyout key -out cert -subj /CN=localhost -addext subjectAltName=DNS:localhost'.split(),cwd=root,check=True,stderr=subprocess.DEVNULL)
            run('ffmpeg -v error -f lavfi -i color=size=160x90:rate=2 -f lavfi -i sine -t 305 -c:v libx264 -g 10 -c:a aac -hls_time 30 -hls_list_size 0 index.m3u8'.split(),cwd=root,check=True)
            server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=folder))
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(root/'cert',root/'key')
            server.socket=ctx.wrap_socket(server.socket,server_side=True)
            threading.Thread(target=server.serve_forever,daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            def trusted(cmd,**kwargs):
                cmd[1:1]=['-ca_file',str(root/'cert')]
                kwargs.pop('stderr')
                return run(cmd,**kwargs)
            output=root/'test.mp4'
            with patch('streams.resolve', return_value=([f'https://localhost:{server.server_port}/index.m3u8'],True)), patch('streams.subprocess.run',side_effect=trusted):
                sourcing.download('https://twitch.tv/nasa',output,10000000)
            duration=subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',output])
            self.assertAlmostEqual(float(duration),300,delta=2)
            report=media_review.review(output)
            self.assertIn('near-still',report)
            self.assertIn('LUFS',report)
