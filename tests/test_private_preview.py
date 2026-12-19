import json
import os
import secrets
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from http.client import HTTPConnection
import app

class PrivatePreviewTests(unittest.TestCase):
    def test_preview_requires_token_and_denies_business_records(self):
        token = secrets.token_urlsafe(32)
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(app, DATA_DIR=Path(tmp), UPLOAD_DIR=Path(tmp)/"uploads", DB_PATH=Path(tmp)/"clipit.sqlite3"), patch.dict(os.environ,{"CLIPIT_TEST_PREVIEW":"1","CLIPIT_AUTH_TOKEN":token}):
            app.init_db()
            server=app.ThreadingHTTPServer(("127.0.0.1",0),app.Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            def req(method,path,auth=False,body=None):
                c=HTTPConnection("127.0.0.1",server.server_port,timeout=5)
                headers={"Content-Type":"application/json"}
                if auth: headers["Authorization"]="Bearer "+token
                c.request(method,path,body=json.dumps(body) if body is not None else None,headers=headers)
                res=c.getresponse(); raw=res.read(); c.close()
                return res.status,raw
            try:
                self.assertEqual(req("GET","/api/health/startup")[0],200)
                self.assertEqual(req("GET","/api/summary")[0],401)
                self.assertEqual(req("GET","/api/connections/twitch")[0],401)
                self.assertEqual(req("GET","/api/connections/twitch/videos")[0],401)
                with patch.object(app.twitch_connection, "videos", return_value={"status":"connected","videos":[]}) as videos:
                    status, payload = req("GET","/api/connections/twitch/videos",True)
                    self.assertEqual(status,200)
                    self.assertEqual(json.loads(payload)["videos"],[])
                    videos.assert_called_once_with(True)
                self.assertEqual(req("GET","/api/summary",True)[0],200)
                self.assertEqual(req("POST","/api/sources",True,{"name":"Never saved"})[0],403)
                self.assertEqual(req("POST","/api/upload",True,{})[0],403)
                self.assertEqual(req("POST","/api/connections/youtube/uploads")[0],401)
                with patch.object(app.youtube_connection, "recent_uploads", return_value={"status":"connected","uploads":[]}):
                    status, payload = req("POST","/api/connections/youtube/uploads",True,{})
                    self.assertEqual(status,200)
                    self.assertEqual(json.loads(payload)["uploads"],[])
                self.assertEqual(json.loads(req("GET","/api/discoveries",True)[1]),[])
                self.assertEqual(json.loads(req("GET","/api/sources",True)[1]),[])
                self.assertIn(b"Connect Twitch",req("GET","/")[1])
            finally:
                server.shutdown(); server.server_close(); thread.join()
        with patch.dict(os.environ,{"CLIPIT_TEST_PREVIEW":"1","CLIPIT_AUTH_TOKEN":""}):
            with self.assertRaises(SystemExit): app.main()
