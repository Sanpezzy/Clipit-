import json
import tempfile
import threading
import socket
import unittest
from unittest.mock import patch
from http.client import HTTPConnection
from pathlib import Path
from datetime import datetime, timedelta, timezone

import app


class ApiTests(unittest.TestCase):
    TEST_METADATA={"duration_seconds":300.0,"width":320,"height":180,"video_codec":"h264","audio_codec":"aac","frame_rate":30.0,"format_name":"mov,mp4","size_bytes":4096,"bit_rate":100000,"has_audio":True}
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        app.DATA_DIR = Path(cls.temp.name)
        app.UPLOAD_DIR = app.DATA_DIR / "uploads"
        app.DB_PATH = app.DATA_DIR / "clipit.sqlite3"
        app.init_db()
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.temp.cleanup()

    def request(self, method, path, data=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=15)
        body = json.dumps(data).encode() if data is not None else None
        headers = {"Content-Type": "application/json"} if body else {}
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        result = response.read()
        conn.close()
        return response.status, json.loads(result) if result else None

    def approve_asset(self, asset_id):
        return app.add_record("permissions",{"source_id":None,"asset_id":asset_id,"rights_basis":"original_work","scope":"Short-form editing and distribution","evidence_url":"https://evidence.example/rights/1","expires_at":"","status":"approved","decided_at":app.now()})

    def create_verified_campaign_source(self,name="Authorized campaign creator"):
        status,source=self.request("POST","/api/sources",{"name":name,"kind":"manual","authorized":True,"permission_scope":"Campaign edits and submissions","evidence_url":"https://evidence.example/creator-grant"})
        self.assertEqual(status,201,source)
        status,result=self.request("POST",f"/api/permissions/{source['permission_id']}/decide",{"decision":"approved"})
        self.assertEqual(status,200,result)
        return source

    def campaign_payload(self,source_id,**overrides):
        deadline=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat(timespec="seconds")
        payload={"name":"Verified local campaign","platform":"YouTube","creator":"Authorized campaign creator","source_id":source_id,"external_id":"offer-001","campaign_url":"https://campaign.example/offers/offer-001","rules_url":"https://campaign.example/offers/offer-001/rules","rules":{"regions":["US"],"account_requirements":None,"prohibited_content":["unauthorized clips"]},"rate_cents":10,"rate_basis":"per_view","max_budget_cents":5000,"minimum_payout_cents":100,"required_views":100,"submission_conditions":"Use approved source footage and include campaign disclosure.","deadline_at":deadline,"terms":"Test data supplied directly by this regression test."}
        payload.update(overrides)
        return payload

    def create_campaign_record(self,source_id,**overrides):
        status,campaign=self.request("POST","/api/campaigns",self.campaign_payload(source_id,**overrides))
        self.assertEqual(status,201,campaign)
        if campaign.get("rules_review_approval_id"):
            status,decision=self.request("POST",f"/api/approvals/{campaign['rules_review_approval_id']}/decide",{"decision":"approved"})
            self.assertEqual(status,200,decision)
        _,rows=self.request("GET","/api/campaigns")
        return next(row for row in rows if row["id"]==campaign["id"])

    def accept_campaign_humanly(self,campaign_id):
        status,pending=self.request("POST",f"/api/campaigns/{campaign_id}/accept",{"confirmed":True})
        self.assertEqual(status,202,pending)
        status,decision=self.request("POST",f"/api/approvals/{pending['approval_id']}/decide",{"decision":"approved"})
        self.assertEqual(status,200,decision)
        return pending

    def create_campaign_asset_permission(self,source_id,campaign_id):
        app.UPLOAD_DIR.mkdir(parents=True,exist_ok=True)
        asset=app.UPLOAD_DIR/f"campaign-asset-{campaign_id}.mp4"
        asset.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00")
        self.approve_asset(asset.name)
        status,permission=self.request("POST","/api/permissions",{"source_id":source_id,"asset_id":asset.name,"rights_basis":"creator_authorization","scope":"This asset may be edited and submitted only under this campaign.","evidence_url":"https://evidence.example/asset-campaign-grant"})
        self.assertEqual(status,201,permission)
        status,decision=self.request("POST",f"/api/permissions/{permission['id']}/decide",{"decision":"approved"})
        self.assertEqual(status,200,decision)
        return asset

    def create_reviewed_campaign_clip_fixture(self,asset,campaign_id,index=1):
        output=app.UPLOAD_DIR/f"reviewed-campaign-output-{campaign_id}-{index}.mp4"
        output.write_bytes(b"isolated test fixture; endpoint guard only")
        return app.add_record("clips",{"title":"Synthetic approved test clip","source_name":"Synthetic authorized creator","source_path":str(asset),"output_path":str(output),"start_seconds":0,"end_seconds":10,"moment_seconds":2,"caption":"","campaign_id":campaign_id,"status":"approved","quality":"passed","error":""})

    def setUp(self):
        app.media_toolchain_self_test.cache_clear()
        app.media_binary.cache_clear()
        with app.connect() as db:
            for table in ("auto_edits", "reconciliations", "submissions", "approvals", "tasks", "ledger", "clips", "campaigns", "permissions", "source_permissions", "discoveries", "sources"):
                db.execute(f"DELETE FROM {table}")
        if app.UPLOAD_DIR.exists():
            for item in app.UPLOAD_DIR.iterdir():
                if item.is_file(): item.unlink()

    def tearDown(self):
        app.media_toolchain_self_test.cache_clear()
        app.media_binary.cache_clear()

    def test_original_caption_timing_uses_script(self):
        transcript = {"model":"test","segments":[{"text":"A","start":0},{"text":"beer","start":0.5},{"text":"today","start":2}]}
        app.originals.align_script(transcript,"A bee arrived today",3)
        words = transcript["segments"]
        self.assertEqual([word["text"] for word in words], ["A","bee","arrived","today"])
        self.assertEqual(words[-1]["start"],2)
        self.assertEqual(words[-1]["end"],3)
        self.assertTrue(all(word["start"] < word["end"] for word in words))

    def test_polish_before_voice(self):
        _, scenes = self.request("GET","/api/footage")
        draft = "Here's the thing: I ran in order to escape."
        with patch("originals.render",side_effect=lambda source,text,path,*args:path.write_bytes(b"render")), patch("app.probe_media",return_value=self.TEST_METADATA.copy()):
            status,asset=self.request("POST","/api/originals",dict(kind="Story",scene=scenes[0],script=draft))
            self.assertEqual(status,201)
            self.assertEqual(app.originals.render.call_args.args[1],"I ran to escape.")
        with app.connect() as db:
            row=db.execute("SELECT metadata FROM media_assets WHERE asset_id=?",(asset["id"],)).fetchone()
            self.assertEqual(json.loads(row["metadata"])["script"],"I ran to escape.")

    def test_original_requires_catalog_and_script(self):
        for scene,script in [("../../file","A short original story"),("Bloom • MDN CC0","")]:
            status,_=self.request("POST","/api/originals",dict(kind="Story",scene=scene,script=script))
            self.assertEqual(status,400)

    def test_narrated_original_requires_review(self):
        status,scenes=self.request("GET","/api/footage")
        self.assertEqual(status,200)
        def render(source,script,path,*args):
            path.write_bytes(b"test")
        for kind in ("Story","AI explainer"):
            with patch("originals.render",side_effect=render), patch("app.probe_media",return_value=self.TEST_METADATA.copy()):
                status,asset=self.request("POST","/api/originals",dict(kind=kind,scene=scenes[0],script=kind+" test script."))
            self.assertEqual(status,201)
            self.assertEqual(asset["rights_status"],"pending")
            self.assertFalse(app.active_asset_permission(asset["id"]))
            with app.connect() as db:
                row=db.execute("SELECT metadata FROM media_assets WHERE asset_id=?",(asset["id"],)).fetchone()
                self.assertEqual(json.loads(row["metadata"])["kind"],kind)
                self.assertEqual(db.execute("SELECT count(*) FROM tasks").fetchone()[0],0)

    def test_four_platform_delivery(self):
        app.UPLOAD_DIR.mkdir(exist_ok=True)
        asset = app.UPLOAD_DIR / "four.mp4"
        grant = self.approve_asset(asset.name)
        clip = self.create_reviewed_campaign_clip_fixture(asset, None)
        body = dict(clip_id=clip["id"], permission_id=grant["id"], scope_confirmed=True,
                    platforms=list(app.publishing.CHANNELS),
                    scheduled_at=(datetime.now(timezone.utc)+timedelta(hours=2)).isoformat())
        target = {"profile":"isolated", "page":""}
        with patch.object(app.publishing, "destination", return_value=target), patch.object(app.publishing,"send",return_value="receipt") as send:
            body.update(publish_publicly=True,targets={p:target for p in body["platforms"]})
            rows,code = app.save_distribution(body)
            self.assertEqual(code,201)
            self.assertEqual([r["status"] for r in rows], ["scheduled"]*4)
            self.assertFalse(app.dispatch_due())
            with app.connect() as db:
                db.execute("UPDATE distribution_requests SET scheduled_at=?", (app.now(),))
            for _ in range(4): self.assertTrue(app.dispatch_due())
            self.assertFalse(app.dispatch_due())
            self.assertEqual({call.args[1] for call in send.call_args_list},set(body["platforms"]))
            self.assertEqual(send.call_count,4)
            self.assertEqual(self.request("GET","/api/submissions")[1],[])

    def test_batch_rollback_and_expired_rights(self):
        app.UPLOAD_DIR.mkdir(exist_ok=True)
        asset = app.UPLOAD_DIR / "four.mp4"
        grant = self.approve_asset(asset.name)
        clip = self.create_reviewed_campaign_clip_fixture(asset, None)
        target = {"profile":"isolated", "page":""}
        body = dict(clip_id=clip["id"],permission_id=grant["id"],scope_confirmed=True,
                    platforms=["Instagram","Facebook"],publish_publicly=True,targets={"Instagram":target},
                    scheduled_at=(datetime.now(timezone.utc)+timedelta(hours=2)).isoformat())
        with patch.object(app.publishing,"destination",return_value=target), patch.object(app.publishing,"send") as send:
            with self.assertRaises(PermissionError): app.save_distribution(body)
            self.assertEqual(self.request("GET","/api/distribution-requests")[1],[])
            body["targets"]["Facebook"]=target
            rows,_=app.save_distribution(body)
            self.assertEqual(self.request("POST","/api/distribution-requests/"+rows[0]["id"]+"/cancel",{})[0],200)
            with app.connect() as db:
                db.execute("UPDATE distribution_requests SET scheduled_at=?", (app.now(),))
                db.execute("UPDATE permissions SET status='rejected'")
            self.assertTrue(app.dispatch_due())
            self.assertFalse(app.dispatch_due())
            send.assert_not_called()

    def test_series_atomic_delivery(self):
        scripts=["\n".join(f"{name} {name} {name} {name} {name} {i}" for i in range(6))
                 for name in ("Rain","Moon","Water","House")]
        data=dict(title="Season",episodes=scripts,confirmed=True,platforms=["YouTube","Facebook"],
                  evidence="https://example.org/rights")
        with patch("app.speech_model_ready",return_value=True):
            status,result=self.request("POST","/api/series",data)
            self.assertEqual(status,202,result)
            self.assertEqual(self.request("POST","/api/series",data)[0],400)
        schedule=dict(id=result["id"],scheduled_at=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat(),
                      interval=24,platforms=data["platforms"],scope_confirmed=True)
        with patch("originals.render",side_effect=lambda s,t,path,*a:path.write_bytes(t.encode())), patch("app.probe_media",return_value=dict(self.TEST_METADATA,duration_seconds=60)):
            for _ in scripts:
                task=app.process_next_video_task()
                self.assertEqual(task["status"],"completed",task)
                asset=task["result"]["id"]
                permission=task["result"]["permission_id"]
                with app.connect() as db:
                    db.execute("INSERT INTO media_transcripts VALUES(?,?,?,?,?,?,?)",
                       (asset,"en","fixture","",json.dumps([dict(start=1,end=2,text="Opening")]),app.now(),app.now()))
                clip=app.queue_auto_edit(app.UPLOAD_DIR/asset,[],permission)
                with app.connect() as db:
                    db.execute("UPDATE clips SET status='approved',quality='passed',output_path=? WHERE id=?",
                               (str(app.UPLOAD_DIR/asset),clip))
        with app.connect() as db:
            db.execute("UPDATE clips SET status='needs_review' WHERE id=?",(clip,))
        self.assertEqual(self.request("POST","/api/series/schedule",schedule)[0],403)
        with app.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM distribution_requests").fetchone()[0],0)
            db.execute("UPDATE clips SET status='approved' WHERE id=?",(clip,))
        status,requests=self.request("POST","/api/series/schedule",schedule)
        self.assertEqual(status,201,requests)
        self.assertEqual(len(requests),8)
        self.assertEqual(len(set(r["scheduled_at"] for r in requests)),4)
        with app.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM dispatches").fetchone()[0],0)
            db.execute("DELETE FROM distribution_requests")

    def test_imports_rank_and_reject_reuploads(self):
        data=dict(url="https://example.org/a.mp4",evidence="https://example.org/rights")
        def fake(url,path,limit):
            path.write_bytes(b'video content')
        with patch("sourcing.download",side_effect=fake), patch("app.check_video",return_value=(True,"ok")), patch("app.probe_media",return_value=self.TEST_METADATA):
            status,item=self.request("POST","/api/import-video",data)
            self.assertEqual(status,201,item)
            data["url"]="https://example.org/b.mp4"
            self.assertEqual(self.request("POST","/api/import-video",data)[0],400)
            grant=item["permission_id"]
            segments=[dict(start=i,end=i+.5,text=f"word{i}") for i in range(120)]
            with app.connect() as db:
                db.execute("UPDATE permissions SET status='approved' WHERE id=?",(grant,))
                db.execute("INSERT INTO auto_edits(permission_id) VALUES(?)",(grant,))
                db.execute("INSERT INTO media_transcripts VALUES(?,?,?,?,?,?,?)",
                           (item["id"],"en","fixture","",json.dumps(segments),app.now(),app.now()))
            moments=[dict(seconds=i,score=.95) for i in (10,40,70,100)]
            app.queue_auto_edit(app.UPLOAD_DIR/item["id"],moments,grant)
            with app.connect() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM ranked_cuts").fetchone()[0],4)
                self.assertEqual(db.execute("SELECT count(*) FROM tasks WHERE kind='render_clip'").fetchone()[0],4)

    def test_directed_story(self):
        script = "[city robot wave] Hello there.\nThe robot ran.\nA fox appeared.\nThey danced."
        data = dict(kind="Story 3D", script=script, evidence="https://example.org/rights")
        status,shots=self.request("POST","/api/story-plan", data)
        self.assertEqual(status,200)
        self.assertEqual(shots[0]["actors"],["robot"])
        def fake(shots,script,path,*args):
            path.write_bytes(b"demo")
        with patch("originals.render",side_effect=fake) as renderer, patch("app.probe_media",return_value=dict(self.TEST_METADATA,duration_seconds=60)):
            status,result=self.request("POST","/api/originals",data)
            self.assertEqual(status,201,result)
            self.assertEqual(renderer.call_args.args[0],shots)
            self.assertNotIn("[",renderer.call_args.args[1])
            self.assertEqual(result["rights_status"],"pending")
            data["script"]=script.replace("city","forest")
            self.assertEqual(self.request("POST","/api/originals",data)[0],400)

    def test_pip_stage_selection_and_review(self):
        data = dict(kind="Pip 3D", evidence="https://example.org/rights",
                    script="The harbor slept.\nA boat approached.\nPip pulled.\nA sound!\nLights appeared.\nA rescue.")
        def render(source,script,path,*args):
            path.write_bytes(b"test")
        with patch("originals.render",side_effect=render) as renderer, patch("app.probe_media",return_value=dict(self.TEST_METADATA,duration_seconds=37)):
            status,result=self.request("POST","/api/originals",data)
            self.assertEqual(status,201,result)
            self.assertEqual(renderer.call_args.args[0],"Pip 3D")
            self.assertEqual(result["rights_status"],"pending")
            permission=result["permission_id"]
            with app.connect() as db:
                db.execute("UPDATE permissions SET status='approved' WHERE id=?",(permission,))
                db.execute("INSERT INTO auto_edits(permission_id) VALUES(?)",(permission,))
            clip=app.queue_auto_edit(app.UPLOAD_DIR/result["id"],[],permission)
            with app.connect() as db:
                row=db.execute("SELECT start_seconds,end_seconds FROM clips WHERE id=?",(clip,)).fetchone()
                self.assertEqual(tuple(row),(0,37))

    def test_animation_preserves_ending(self):
        data = dict(kind="Lighthouse animation", evidence="https://example.org/rights", script="short")
        self.assertEqual(self.request("POST","/api/originals",data)[0],400)
        data["script"] = "\n".join(["A firefly flashes."]*6)
        meta = dict(self.TEST_METADATA, duration_seconds=43.1)
        with patch("originals.render",side_effect=lambda s,t,p,*a:p.write_bytes(b"test")), patch("app.probe_media",return_value=meta):
            status, result = self.request("POST","/api/originals",data)
            self.assertEqual(status,201,result)
            permission = result["permission_id"]
            with app.connect() as db:
                db.execute("UPDATE permissions SET status='approved' WHERE id=?", (permission,))
                db.execute("INSERT INTO auto_edits(permission_id) VALUES(?)", (permission,))
            clip = app.queue_auto_edit(app.UPLOAD_DIR/result["id"],[],permission)
            with app.connect() as db:
                row = db.execute("SELECT start_seconds,end_seconds FROM clips WHERE id=?", (clip,)).fetchone()
                self.assertEqual(tuple(row),(0,43.1))

    def test_performance_feedback_api_and_sync(self):
        app.UPLOAD_DIR.mkdir(exist_ok=True)
        asset=app.UPLOAD_DIR/"learning.mp4"
        grant=self.approve_asset(asset.name)
        clip=self.create_reviewed_campaign_clip_fixture(asset,None)
        payload=dict(clip_id=clip["id"],platform="YouTube",views=250,held=210,completed=150,
                     evidence="https://example.org/post/clip",confirmed=True)
        self.assertEqual(self.request("POST","/api/learning",payload)[0],400)
        with app.connect() as db:
            app.learning.assign(db,clip["id"])
            req=app.add_record("distribution_requests",dict(clip_id=clip["id"],permission_id=grant["id"],
                      platform="YouTube",scheduled_at=app.now()),db)
            db.execute("INSERT INTO dispatches VALUES(?,?,?,?)",
                       (req["id"],json.dumps({"native":"channel"}),"accepted","receipt"))
        with patch.dict("os.environ",CLIPIT_YOUTUBE_ID="channel"), patch("insights.stats",return_value=(500,20)) as stats:
            app.insights.sync(app.connect)
            stats.assert_called_once_with("YouTube","receipt","channel")
            self.assertEqual(self.request("GET","/api/learning")[1]["recent"][0]["likes"],20)
            self.assertEqual(self.request("POST","/api/learning",dict(payload,confirmed=False))[0],400)
            self.assertEqual(self.request("POST","/api/learning",payload)[0],200)
            app.insights.sync(app.connect)
            self.assertEqual(stats.call_count,1)
        report=self.request("GET","/api/learning")[1]
        self.assertEqual(report["results"],1)
        self.assertEqual(report["recent"][0]["completed"],150)
        self.assertEqual(report["recent"][0]["origin"],"reported")

    def test_hq_links_real_records_without_counting_payout_twice(self):
        _,task=self.request("POST","/api/tasks",dict(kind="client_batch"))
        self.assertEqual(self.request("POST","/api/tasks",dict(kind="render_clip"))[0],400)
        complete=f"/api/tasks/{task['id']}/complete"
        self.assertEqual(self.request("POST",complete,{})[0],200)
        self.assertEqual(self.request("POST",complete,{})[0],400)
        for kind,amount in (("revenue",9000),("fee",500),("expense",300),("payout",8500)):
            entry=dict(task_id=task["id"],kind=kind,amount_cents=amount,reference="receipt-1",
                       status="paid",verification="verified",evidence_url="https://example.org/proof")
            self.assertEqual(self.request("POST","/api/ledger",entry)[0],201)
            self.assertEqual(self.request("POST","/api/ledger",entry)[0],400)
        self.request("POST","/api/ledger",dict(task_id=task["id"],kind="revenue",amount_cents=7000,record_type="simulated"))
        summary=self.request("GET","/api/summary")[1]
        self.assertEqual(summary["jobs"][task["id"]],dict(profit=8200,payout=8500))
        self.assertEqual(summary["profit_cents"],8200)

    def test_hq_controls_only_new_approved_work(self):
        self.addCleanup(self.request,"POST","/api/hq/policy",{"auto_edit":False})
        self.assertEqual(self.request("POST","/api/hq/policy",{"auto_edit":"yes"})[0],400)
        self.assertEqual(self.request("POST","/api/hq/policy",{"auto_edit":True})[0],200)
        for decision in ("rejected","approved"):
            grant=self.approve_asset(decision+".mp4")
            with app.connect() as db:
                db.execute("UPDATE permissions SET status='pending' WHERE id=?",(grant["id"],))
            code,result=self.request("POST",f"/api/permissions/{grant['id']}/decide",dict(decision=decision))
            self.assertEqual(code,200)
            self.assertEqual(result["auto_cut"],decision=="approved")
        jobs=self.request("GET","/api/tasks")[1]
        self.assertTrue(jobs)
        self.assertTrue(all(job["payload"]["asset_id"]=="approved.mp4" for job in jobs))
        self.assertEqual(self.request("POST",f"/api/tasks/{jobs[0]['id']}/complete",{})[0],400)

    def test_auto_cut_render(self):
        app.UPLOAD_DIR.mkdir(exist_ok=True)
        asset = app.UPLOAD_DIR / "scene.mp4"
        import subprocess
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=red:s=360x640:d=2:r=12",str(asset)],check=True)
        grant = self.approve_asset(asset.name)
        with app.connect() as db:
            db.execute("UPDATE permissions SET status='pending'")
        with patch.object(app,"speech_model_ready",return_value=False):
            result,_=self.request("POST",f"/api/permissions/{grant['id']}/decide",{"decision":"approved","auto_cut":True})
            self.assertEqual(result,200)
        task=app.process_next_video_task()
        self.assertEqual(task["status"],"completed",task)
        clip_id=task["result"]["clip_id"]
        self.assertEqual(app.queue_auto_edit(asset,[],grant["id"]),clip_id)
        with app.connect() as db:
            db.execute("INSERT OR REPLACE INTO media_transcripts VALUES(?,?,?,?,?,?,?)",
                       (asset.name,"en","fixture","Test",json.dumps([{"start":0,"end":1,"text":"Test"}]),app.now(),app.now()))
        rendered=app.process_next_video_task()
        self.assertEqual(rendered["status"],"completed",rendered)
        self.assertIsNone(app.process_next_video_task())
        clips=self.request("GET","/api/clips")[1]
        self.assertEqual(len(clips),1)
        self.assertEqual(clips[0]["status"],"needs_review")
        self.assertIn("Captions embedded",clips[0]["error"])

    def test_distribution_request_persists_blocks_duplicates_and_rechecks_rights(self):
        app.UPLOAD_DIR.mkdir(exist_ok=True)
        asset = app.UPLOAD_DIR / "distribution-source.mp4"
        permission = self.approve_asset(asset.name)
        clip = self.create_reviewed_campaign_clip_fixture(asset, None)
        endpoint = "/api/distribution-requests"
        scheduled = (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat()
        body = {
            "clip_id": clip["id"], "permission_id": permission["id"], "platform": "YouTube",
            "scheduled_at": scheduled, "scope_confirmed": True,
        }
        self.assertEqual(self.request("POST", endpoint, {**body, "scope_confirmed": False})[0], 400)
        self.assertEqual(self.request("POST", endpoint, {**body, "scheduled_at": "2020-01-01T00:00:00+00:00"})[0], 400)
        with app.connect() as db:
            db.execute("UPDATE clips SET quality='failed' WHERE id=?", (clip["id"],))
        self.assertEqual(self.request("POST", endpoint, body)[0], 403)
        with app.connect() as db:
            db.execute("UPDATE clips SET quality='passed' WHERE id=?", (clip["id"],))
            expires = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
            db.execute("UPDATE permissions SET expires_at=? WHERE id=?", (expires, permission["id"]))
        self.assertEqual(self.request("POST", endpoint, body)[0], 403)
        with app.connect() as db:
            db.execute("UPDATE permissions SET expires_at='' WHERE id=?", (permission["id"],))
        status, saved = self.request("POST", endpoint, body)
        self.assertEqual(status, 201, saved)
        self.assertEqual(saved["status"], "not_connected")
        self.assertEqual(saved["scheduled_at"], scheduled)
        self.assertEqual(self.request("POST", endpoint, body)[0], 409)
        app.init_db()
        self.assertEqual(self.request("GET", endpoint)[1], [saved])
        with app.connect() as db:
            db.execute("UPDATE permissions SET status='rejected' WHERE id=?", (permission["id"],))
        self.assertEqual(self.request("GET", endpoint)[1][0]["status"], "blocked")
        status, cancelled = self.request("POST", f"{endpoint}/{saved['id']}/cancel", {})
        self.assertEqual(status, 200, cancelled)
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(self.request("POST", endpoint, body)[0], 403)
        body["permission_id"] = self.approve_asset(asset.name)["id"]
        status, rescheduled = self.request("POST", endpoint, body)
        self.assertEqual(status, 200, rescheduled)
        self.assertEqual(rescheduled["id"], saved["id"])
        self.assertEqual(rescheduled["status"], "not_connected")
        self.assertEqual(self.request("GET", "/api/submissions")[1], [])

    def test_rss_parser_keeps_metadata_and_ignores_enclosures(self):
        feed=b'''<?xml version="1.0"?><rss version="2.0"><channel><item><guid>video-1</guid><title>GTA RP highlight</title><link>https://video.example/watch/1</link><description>Funny moment</description><enclosure url="https://video.example/media.mp4" type="video/mp4"/></item></channel></rss>'''
        items=app.parse_feed(feed)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]["title"],"GTA RP highlight")
        self.assertEqual(items[0]["url"],"https://video.example/watch/1")
        self.assertNotIn("media.mp4",json.dumps(items))

    def test_discovery_cycle_deduplicates_and_never_authorizes_items(self):
        _,source=self.request("POST","/api/sources",{"name":"Test feed","kind":"rss","url":"https://feeds.example/gta.xml"})
        item={"external_id":"item-1","title":"GTA 6 VOD","url":"https://video.example/watch/1","summary":"Public metadata","published_at":"2026-12-15T10:00:00Z"}
        with patch.object(app.SOURCE_ADAPTERS["rss"],"discover",return_value=[item]):
            first=app.run_discovery_cycle(source["id"])
            second=app.run_discovery_cycle(source["id"])
        self.assertEqual(first["new_items"],1)
        self.assertEqual(second["new_items"],0)
        status,items=self.request("GET","/api/discoveries")
        self.assertEqual(status,200)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]["rights_status"],"review_required")
        with app.connect() as db: self.assertEqual(db.execute("SELECT COUNT(*) FROM permissions").fetchone()[0],0)

    def test_source_permissions_crud_and_decisions(self):
        _, source = self.request("POST", "/api/sources", {"name": "Discovery creator", "kind": "rss", "url": "https://feeds.example/creator.xml"})
        self.assertEqual(self.request("POST", "/api/source-permissions", {"source_id": "missing", "permission_type": "unknown"})[0], 400)
        self.assertEqual(self.request("POST", "/api/source-permissions", {"source_id": source["id"], "permission_type": "clipping_allowed"})[0], 400)
        self.assertEqual(self.request("POST", "/api/source-permissions", {"source_id": source["id"], "permission_type": "clipping_allowed", "evidence_url": "http://insecure.example/grant"})[0], 400)

        status, unknown_perm = self.request("POST", "/api/source-permissions", {"source_id": source["id"], "permission_type": "unknown", "evidence_text": "Needs review"})
        self.assertEqual(status, 201, unknown_perm)
        self.assertEqual(unknown_perm["status"], "pending")
        self.assertEqual(self.request("POST", f"/api/source-permissions/{unknown_perm['id']}/decide", {"decision": "approved"})[0], 400)
        self.assertEqual(self.request("POST", "/api/source-permissions/missing-id/decide", {"decision": "rejected"})[0], 404)
        status, rejected = self.request("POST", f"/api/source-permissions/{unknown_perm['id']}/decide", {"decision": "rejected"})
        self.assertEqual(status, 200)
        self.assertEqual(rejected["status"], "rejected")

        future = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(timespec="seconds")
        status, allowed_perm = self.request("POST", "/api/source-permissions", {
            "source_id": source["id"],
            "permission_type": "clipping_allowed",
            "evidence_url": "https://evidence.example/clipping-grant",
            "expires_at": future,
        })
        self.assertEqual(status, 201, allowed_perm)
        status, approved = self.request("POST", f"/api/source-permissions/{allowed_perm['id']}/decide", {"decision": "approved"})
        self.assertEqual(status, 200)
        self.assertEqual(approved["status"], "approved")

        status, listed = self.request("GET", "/api/source-permissions")
        self.assertEqual(status, 200)
        by_id = {row["id"]: row for row in listed}
        self.assertEqual(by_id[unknown_perm["id"]]["effective_status"], "unknown")
        self.assertEqual(by_id[allowed_perm["id"]]["effective_status"], "approved")
        self.assertEqual(by_id[allowed_perm["id"]]["source_name"], "Discovery creator")

    def test_discovery_scoring_and_processing_approval_gates(self):
        _, source = self.request("POST", "/api/sources", {"name": "Feed creator", "kind": "rss", "url": "https://feeds.example/feed.xml"})
        item = {"external_id": "ep-1", "title": "Stream highlight", "url": "https://video.example/watch/ep-1", "summary": "Metadata only", "published_at": "2026-12-16T10:00:00Z"}
        with patch.object(app.SOURCE_ADAPTERS["rss"], "discover", return_value=[item]):
            app.run_discovery_cycle(source["id"])
        discovery_id = self.request("GET", "/api/discoveries")[1][0]["id"]

        # Unapproved discovery cannot be approved for processing and scores with rights_risk=1.0.
        status, blocked = self.request("POST", f"/api/discoveries/{discovery_id}/approve-processing", {})
        self.assertEqual(status, 403)
        self.assertEqual(blocked["processing_status"], "rights_review")
        self.assertEqual(self.request("POST", f"/api/discoveries/{discovery_id}/score", {"expected_earnings_cents": 100.5, "production_cost_cents": 10, "campaign_reliability": 1.0, "production_hours": 1.0})[0], 400)
        status, high_risk_score = self.request("POST", f"/api/discoveries/{discovery_id}/score", {
            "expected_earnings_cents": 10000,
            "production_cost_cents": 2000,
            "campaign_reliability": 0.8,
            "production_hours": 2.0,
        })
        self.assertEqual(status, 200, high_risk_score)
        self.assertEqual(high_risk_score["inputs"]["rights_risk"], 1.0)
        self.assertEqual(high_risk_score["expected_net_profit_cents"], -2000)
        self.assertFalse(high_risk_score["monetization_allowed"])

        # Restricted permission blocks processing with blocked_restricted.
        _, restricted = self.request("POST", "/api/source-permissions", {"source_id": source["id"], "permission_type": "restricted", "evidence_text": "No reuploads"})
        self.request("POST", f"/api/source-permissions/{restricted['id']}/decide", {"decision": "approved"})
        status, blocked_restricted = self.request("POST", f"/api/discoveries/{discovery_id}/approve-processing", {})
        self.assertEqual(status, 403)
        self.assertEqual(blocked_restricted["processing_status"], "blocked_restricted")

        # Approved campaign permission unlocks scoring with rights_risk=0.0, monetization_allowed=True, and processing approval.
        _, campaign_perm = self.request("POST", "/api/source-permissions", {
            "source_id": source["id"],
            "permission_type": "campaign",
            "evidence_url": "https://evidence.example/campaign-grant",
            "captured_at": (datetime.now(timezone.utc) + timedelta(seconds=2)).isoformat(timespec="seconds"),
        })
        self.assertEqual(self.request("POST", f"/api/source-permissions/{campaign_perm['id']}/decide", {"decision": "approved"})[0], 200)
        status, scored = self.request("POST", f"/api/discoveries/{discovery_id}/score", {
            "expected_earnings_cents": 10000,
            "production_cost_cents": 2000,
            "campaign_reliability": 0.8,
            "production_hours": 2.0,
        })
        self.assertEqual(status, 200, scored)
        self.assertEqual(scored["inputs"]["rights_risk"], 0.0)
        self.assertEqual(scored["expected_net_profit_cents"], 6000)
        self.assertEqual(scored["profit_per_production_hour_cents"], 3000.0)
        self.assertTrue(scored["monetization_allowed"])

        status, approved_proc = self.request("POST", f"/api/discoveries/{discovery_id}/approve-processing", {})
        self.assertEqual(status, 200, approved_proc)
        self.assertEqual(approved_proc["processing_status"], "approved_for_processing")
        self.assertTrue(approved_proc["monetization_allowed"])
        stored = self.request("GET", "/api/discoveries")[1][0]
        self.assertEqual(stored["processing_status"], "approved_for_processing")
        self.assertEqual(stored["score"]["expected_net_profit_cents"], 6000)

    def test_health_and_empty_summary_are_honest(self):
        startup_status, startup_health = self.request("GET", "/api/health/startup")
        self.assertEqual(startup_status, 200)
        self.assertEqual(startup_health, {"ok": True, "app": "CLIPIT LIVE"})
        status, health = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["mode"], "local")
        self.assertEqual(health["capabilities"]["persistent_storage"]["state"],"operational")
        self.assertIn(health["capabilities"]["video_rendering"]["state"],{"operational","blocked"})
        self.assertEqual(health["capabilities"]["video_rendering"]["operational"],health["capabilities"]["video_rendering"]["state"]=="operational")
        self.assertEqual(health["capabilities"]["publishing"]["state"],"unavailable")
        _, summary = self.request("GET", "/api/summary")
        self.assertEqual(summary["profit_cents"], 0)
        self.assertIn("evidence-backed actual records", summary["note"])

    def test_health_reports_blocked_when_ffmpeg_or_ffprobe_missing(self):
        with patch("app.media_binary", return_value=None):
            status, health = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertFalse(health["ffmpeg"])
        self.assertFalse(health["ffprobe"])
        self.assertEqual(health["capabilities"]["ffprobe"]["state"], "unavailable")
        self.assertEqual(health["capabilities"]["video_rendering"]["state"], "blocked")
        self.assertFalse(health["capabilities"]["video_rendering"]["operational"])

    def test_startup_reuses_a_healthy_instance_on_the_configured_port(self):
        with patch.dict("os.environ", {"CLIPIT_PORT": str(self.port)}, clear=True), \
             patch("app.init_db", side_effect=AssertionError("must not initialize a duplicate")), \
             patch("app.ThreadingHTTPServer", side_effect=AssertionError("must not bind a duplicate")):
            app.main()

    def test_development_port_defaults_to_3001_and_explicit_port_wins(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(app.configured_port(), 3001)
        with patch.dict("os.environ", {"PORT":"3000"}, clear=True):
            self.assertEqual(app.configured_port(), 3000)
        with patch.dict("os.environ", {"PORT":"3000", "CLIPIT_PORT":"3001"}, clear=True):
            self.assertEqual(app.configured_port(), 3001)

    def test_startup_refuses_an_occupied_unhealthy_port_without_fallback(self):
        occupied = socket.socket()
        occupied.bind(("127.0.0.1", 0))
        occupied.listen(1)
        port = occupied.getsockname()[1]
        try:
            with patch.dict("os.environ", {"CLIPIT_PORT": str(port)}, clear=True), \
                 patch("app.init_db", side_effect=AssertionError("must not initialize on an occupied port")), \
                 patch("app.ThreadingHTTPServer", side_effect=AssertionError("must not launch on an occupied port")):
                with self.assertRaisesRegex(SystemExit, "occupied by an unhealthy or unrelated process"):
                    app.main()
        finally:
            occupied.close()

    def test_database_records_persist_after_reopening_connection(self):
        source = app.add_record("sources", {"name":"Persistent startup check","kind":"manual","url":"","status":"manual","authorized":0,"notes":"","created_at":app.now()})
        with app.connect() as db:
            stored = db.execute("SELECT name FROM sources WHERE id=?", (source["id"],)).fetchone()
        self.assertEqual(stored["name"], "Persistent startup check")

    def test_persistent_media_queue_recovers_interrupted_work(self):
        task=app.enqueue_task("transcribe_asset",{"asset_id":"source.mp4"})
        with app.connect() as db: db.execute("UPDATE tasks SET status='running' WHERE id=?",(task["id"],))
        self.assertEqual(app.recover_interrupted_video_tasks(),1)
        with app.connect() as db:
            stored=db.execute("SELECT status,payload FROM tasks WHERE id=?",(task["id"],)).fetchone()
        self.assertEqual(stored["status"],"queued")
        self.assertEqual(json.loads(stored["payload"]),{"asset_id":"source.mp4"})

    def test_optional_access_token_protects_api_with_http_only_session(self):
        token="local-test-token-"+"x"*32
        with patch.dict("os.environ",{"CLIPIT_AUTH_TOKEN":token}):
            status, session=self.request("GET","/api/auth/status")
            self.assertEqual(status,200)
            self.assertTrue(session["required"])
            self.assertFalse(session["authenticated"])
            status, denied=self.request("GET","/api/sources")
            self.assertEqual(status,401)
            self.assertIn("Authentication",denied["error"])

            conn=HTTPConnection("127.0.0.1",self.port,timeout=3)
            body=json.dumps({"token":"wrong-token"}).encode()
            conn.request("POST","/api/auth/session",body,{"Content-Type":"application/json"})
            response=conn.getresponse(); response.read(); conn.close()
            self.assertEqual(response.status,401)

    def test_media_and_caption_files_require_the_configured_session(self):
        token="media-session-test-"+"x"*32
        app.UPLOAD_DIR.mkdir(parents=True,exist_ok=True)
        output=app.UPLOAD_DIR/"private-preview.mp4"
        output.write_bytes(b"private creator preview")
        self.approve_asset(output.name)
        clip=app.add_record("clips",{
            "title":"Private preview","source_name":"fixture","source_path":str(output),
            "output_path":str(output),"start_seconds":0,"end_seconds":12,"moment_seconds":4,
            "caption":"Private caption","status":"needs_review","quality":"manual_check","error":"",
        })
        with patch.dict("os.environ",{"CLIPIT_AUTH_TOKEN":token}):
            for suffix in (".mp4",".vtt"):
                status,_=self.request("GET",f"/media/{clip['id']}{suffix}")
                self.assertEqual(status,401)
            conn=HTTPConnection("127.0.0.1",self.port,timeout=3)
            body=json.dumps({"token":token}).encode()
            conn.request("POST","/api/auth/session",body,{"Content-Type":"application/json"})
            response=conn.getresponse(); cookie=response.getheader("Set-Cookie").split(";",1)[0]; response.read(); conn.close()
            self.assertEqual(response.status,204)
            for suffix in (".mp4",".vtt"):
                conn=HTTPConnection("127.0.0.1",self.port,timeout=3)
                conn.request("GET",f"/media/{clip['id']}{suffix}",headers={"Cookie":cookie})
                response=conn.getresponse(); body=response.read(); conn.close()
                self.assertEqual(response.status,200)
                if suffix==".mp4": self.assertEqual(body,b"private creator preview")
                else: self.assertIn(b"Private caption",body)

    def test_rendered_media_is_denied_after_creator_rights_are_revoked(self):
        app.UPLOAD_DIR.mkdir(parents=True,exist_ok=True)
        source=app.UPLOAD_DIR/"revoked-source.mp4"; output=app.UPLOAD_DIR/"revoked-output.mp4"
        source.write_bytes(b"source fixture"); output.write_bytes(b"rendered fixture")
        permission=self.approve_asset(source.name)
        clip=app.add_record("clips",{"title":"Rights-gated preview","source_name":"fixture","source_path":str(source),"output_path":str(output),"start_seconds":0,"end_seconds":5,"moment_seconds":1,"caption":"test","status":"needs_review","quality":"passed","error":""})
        app.enqueue_task("detect_moments",{"asset_id":source.name})
        conn=HTTPConnection("127.0.0.1",self.port,timeout=3); conn.request("GET",f"/media/{clip['id']}.vtt"); response=conn.getresponse(); response.read(); status=response.status; conn.close()
        self.assertEqual(status,200)
        with app.connect() as db: db.execute("UPDATE permissions SET status='rejected' WHERE id=?",(permission["id"],))
        blocked=app.process_next_video_task()
        self.assertEqual(blocked["status"],"blocked")
        conn=HTTPConnection("127.0.0.1",self.port,timeout=3); conn.request("GET",f"/media/{clip['id']}.vtt"); response=conn.getresponse(); response.read(); status=response.status; conn.close()
        self.assertEqual(status,403)

    def test_source_and_campaign_saves_require_session_and_preserve_rights_and_manual_data(self):
        import hashlib
        import hmac
        import time
        token="save-workflow-test-"+"x"*32

        def request_with_headers(method,path,data=None,headers=None):
            conn=HTTPConnection("127.0.0.1",self.port,timeout=3)
            body=json.dumps(data).encode() if data is not None else None
            req_headers={"Content-Type":"application/json"} if body else {}
            req_headers.update(headers or {})
            conn.request(method,path,body,req_headers)
            response=conn.getresponse(); raw=response.read(); status=response.status; conn.close()
            return status,json.loads(raw) if raw else None,response.getheader("Set-Cookie")

        with patch.dict("os.environ",{"CLIPIT_AUTH_TOKEN":token}):
            source_data={"name":"User entered creator","kind":"manual","authorized":True,"permission_scope":"Short-form edits"}
            campaign_data={"name":"User entered campaign","platform":"Twitch","creator":"User entered creator","terms":"Use only approved clips"}

            status,denied,_=request_with_headers("POST","/api/sources",source_data)
            self.assertEqual(status,401)
            self.assertIn("Authentication required",denied["error"])
            status,denied,_=request_with_headers("POST","/api/campaigns",campaign_data)
            self.assertEqual(status,401)
            self.assertIn("Authentication required",denied["error"])

            expired=str(int(time.time())-1)
            expired_signature=hmac.new(token.encode(),expired.encode(),hashlib.sha256).hexdigest()
            expired_headers={"Cookie":f"clipit_session={expired}.{expired_signature}"}
            self.assertEqual(request_with_headers("POST","/api/sources",source_data,expired_headers)[0],401)
            self.assertEqual(request_with_headers("POST","/api/campaigns",campaign_data,expired_headers)[0],401)

            status,_,cookie=request_with_headers("POST","/api/auth/session",{"token":token})
            self.assertEqual(status,204)
            session_cookie=cookie.split(";",1)[0]
            headers={"Cookie":session_cookie,"Origin":"https://preview.example","X-Forwarded-Host":"preview.example"}

            status,source,_=request_with_headers("POST","/api/sources",source_data,headers)
            self.assertEqual(status,201)
            self.assertEqual(source["name"],source_data["name"])
            self.assertEqual(source["authorized"],0)
            self.assertIn("permission_id",source)

            status,permissions,_=request_with_headers("GET","/api/permissions",headers=headers)
            self.assertEqual(status,200)
            self.assertEqual(len(permissions),1)
            self.assertEqual(permissions[0]["status"],"pending")

            campaign_data["source_id"]=source["id"]
            status,campaign,_=request_with_headers("POST","/api/campaigns",campaign_data,headers)
            self.assertEqual(status,201)
            self.assertEqual(campaign["name"],campaign_data["name"])
            self.assertEqual(campaign["creator"],campaign_data["creator"])
            self.assertEqual(campaign["source_id"],source["id"])
            self.assertEqual(campaign["status"],"discovered")

            status,sources,_=request_with_headers("GET","/api/sources",headers=headers)
            self.assertEqual(status,200)
            self.assertEqual([item["name"] for item in sources],[source_data["name"]])
            status,campaigns,_=request_with_headers("GET","/api/campaigns",headers=headers)
            self.assertEqual(status,200)
            self.assertEqual([item["name"] for item in campaigns],[campaign_data["name"]])

            conn=HTTPConnection("127.0.0.1",self.port,timeout=3)
            body=json.dumps({"token":token}).encode()
            conn.request("POST","/api/auth/session",body,{"Content-Type":"application/json"})
            response=conn.getresponse(); cookie=response.getheader("Set-Cookie"); response.read(); conn.close()
            self.assertEqual(response.status,204)
            self.assertIn("HttpOnly",cookie)
            self.assertIn("SameSite=Strict",cookie)
            self.assertNotIn(token,cookie)

            conn=HTTPConnection("127.0.0.1",self.port,timeout=3)
            conn.request("GET","/api/sources",headers={"Cookie":cookie.split(";",1)[0]})
            response=conn.getresponse(); response.read(); conn.close()
            self.assertEqual(response.status,200)
            conn=HTTPConnection("127.0.0.1",self.port,timeout=3)
            conn.request("GET","/api/sources",headers={"Cookie":"clipit_session=1.invalid"})
            response=conn.getresponse(); response.read(); conn.close()
            self.assertEqual(response.status,401)

    def test_source_adapters_report_unconnected_providers_honestly(self):
        status, adapters = self.request("GET", "/api/adapters")
        self.assertEqual(status, 200)
        by_kind = {adapter["kind"]: adapter for adapter in adapters}
        self.assertTrue(by_kind["manual"]["manual_entry"])
        self.assertFalse(by_kind["youtube"]["discovery_enabled"])
        self.assertEqual(by_kind["twitch"]["status"], "not_connected")
        self.assertEqual(by_kind["kick"]["status"], "not_connected")

    def test_kick_source_can_be_recorded_as_not_connected(self):
        status, source = self.request("POST", "/api/sources", {"name": "Kick creator", "kind": "kick", "url": "https://kick.com/example"})
        self.assertEqual(status, 201, source)
        self.assertEqual(source["kind"], "kick")
        self.assertEqual(source["status"], "not_connected")
        self.assertEqual(source["authorized"], 0)

    def test_frontend_assets_are_served_with_product_marker(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=15)
        conn.request("GET", "/")
        response = conn.getresponse()
        page = response.read().decode()
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertIn("Employees HQ — Business operations", page)
        self.assertIn("source-permission-form", page)
        self.assertIn("/app.js", page)
        conn = HTTPConnection("127.0.0.1", self.port, timeout=15)
        conn.request("GET", "/app.js")
        response = conn.getresponse()
        script = response.read().decode()
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertIn("/api/reconciliations", script)
        self.assertIn("/api/source-permissions", script)
        self.assertIn("/approve-processing", script)

    def test_records_campaign_and_reconciles_only_recorded_money(self):
        status, source = self.request("POST", "/api/sources", {"name": "Example creator", "kind": "manual", "authorized": True})
        self.assertEqual(status, 201)
        status, campaign = self.request("POST", "/api/campaigns", {"name": "GTA 6 launch", "platform": "Twitch", "source_id": source["id"]})
        self.assertEqual(status, 201)
        evidence = "https://evidence.example/transaction/1"
        for kind, cents in (("revenue", 5000), ("expense", 1000), ("fee", 250)):
            self.assertEqual(self.request("POST", "/api/ledger", {"kind": kind, "amount_cents": cents, "campaign_id": campaign["id"], "verification": "verified", "evidence_url": evidence})[0], 201)
        self.assertEqual(self.request("POST", "/api/ledger", {"kind": "payout", "amount_cents": None, "campaign_id": campaign["id"]})[0], 201)
        _, summary = self.request("GET", "/api/summary")
        self.assertEqual(summary["profit_cents"], 3750)
        self.assertEqual(summary["payouts_cents"], 0)
        status, rows = self.request("GET", "/api/ledger")
        self.assertEqual(status, 200)
        self.assertTrue(any(row["kind"] == "payout" and row["amount_cents"] is None for row in rows))

    def test_campaign_incomplete_information_stays_unknown_and_blocks_acceptance(self):
        status,campaign=self.request("POST","/api/campaigns",{"name":"Incomplete offer"})
        self.assertEqual(status,201,campaign)
        self.assertEqual(campaign["rate_cents"],None)
        self.assertEqual(campaign["max_budget_cents"],None)
        self.assertEqual(campaign["eligibility"]["status"],"unknown")
        self.assertIn("rate_cents",campaign["eligibility"]["unknown_fields"])
        status,error=self.request("POST",f"/api/campaigns/{campaign['id']}/accept",{"confirmed":True})
        self.assertEqual(status,409)
        self.assertIn("unknown",error["error"])

    def test_campaign_unverified_source_rights_remain_unknown(self):
        status,source=self.request("POST","/api/sources",{"name":"Rights not reviewed","kind":"manual","authorized":True,"permission_scope":"Campaign use","evidence_url":"https://evidence.example/pending"})
        self.assertEqual(status,201)
        campaign=self.create_campaign_record(source["id"])
        self.assertEqual(campaign["eligibility"]["status"],"unknown")
        self.assertIn("unknown_source_rights",{reason["code"] for reason in campaign["eligibility"]["reasons"]})
        self.assertEqual(self.request("POST",f"/api/campaigns/{campaign['id']}/accept",{"confirmed":True})[0],409)

    def test_campaign_expiry_blocks_acceptance(self):
        source=self.create_verified_campaign_source()
        expired=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat(timespec="seconds")
        campaign=self.create_campaign_record(source["id"],deadline_at=expired)
        self.assertEqual(campaign["eligibility"]["status"],"expired")
        self.assertIn("campaign_expired",{reason["code"] for reason in campaign["eligibility"]["reasons"]})
        self.assertEqual(self.request("POST",f"/api/campaigns/{campaign['id']}/accept",{"confirmed":True})[0],409)

    def test_campaign_budget_limit_requires_exception_and_separate_acceptance(self):
        source=self.create_verified_campaign_source()
        campaign=self.create_campaign_record(source["id"],rate_cents=100,rate_basis="per_view",required_views=100,max_budget_cents=5000)
        self.assertEqual(campaign["eligibility"]["status"],"ineligible")
        self.assertEqual(campaign["eligibility"]["estimated_payout_cents"],10000)
        status,error=self.request("POST",f"/api/campaigns/{campaign['id']}/accept",{"confirmed":True})
        self.assertEqual(status,409)
        status,exception=self.request("POST",f"/api/campaigns/{campaign['id']}/exceptions",{"reason":"Human review of rate versus configured cap"})
        self.assertEqual(status,202,exception)
        self.assertEqual(self.request("POST",f"/api/approvals/{exception['approval_id']}/decide",{"decision":"approved"})[0],200)
        status,acceptance=self.request("POST",f"/api/campaigns/{campaign['id']}/accept",{"confirmed":True})
        self.assertEqual(status,202,acceptance)
        self.assertEqual(self.request("POST",f"/api/approvals/{acceptance['approval_id']}/decide",{"decision":"approved"})[0],200)
        with app.connect() as db:
            stored=db.execute("SELECT status FROM campaigns WHERE id=?",(campaign["id"],)).fetchone()
        self.assertEqual(stored["status"],"accepted")

    def test_duplicate_campaign_external_reference_is_rejected(self):
        source=self.create_verified_campaign_source()
        campaign=self.create_campaign_record(source["id"])
        duplicate=self.campaign_payload(source["id"],name="Duplicate record")
        status,error=self.request("POST","/api/campaigns",duplicate)
        self.assertEqual(status,409)
        self.assertEqual(error["duplicate_id"],campaign["id"])

    def test_campaign_submission_rejects_view_threshold_shortfall(self):
        source=self.create_verified_campaign_source()
        campaign=self.create_campaign_record(source["id"])
        self.accept_campaign_humanly(campaign["id"])
        asset=self.create_campaign_asset_permission(source["id"],campaign["id"])
        clip=self.create_reviewed_campaign_clip_fixture(asset,campaign["id"])
        status,error=self.request("POST","/api/submissions",{"clip_id":clip["id"],"platform":"YouTube","status":"published","confirmed":True,"conditions_confirmed":True,"evidence_url":"https://evidence.example/submission","views_count":50,"views_evidence_url":"https://evidence.example/views"})
        self.assertEqual(status,400)
        self.assertIn("views meet",error["error"])
        _,submissions=self.request("GET","/api/submissions")
        self.assertEqual(submissions,[])

    def test_campaign_submission_enforces_minimum_payout_and_total_budget(self):
        source=self.create_verified_campaign_source()
        campaign=self.create_campaign_record(source["id"],rate_cents=10,rate_basis="per_view",required_views=100,max_budget_cents=5000,minimum_payout_cents=1500)
        self.accept_campaign_humanly(campaign["id"])
        asset=self.create_campaign_asset_permission(source["id"],campaign["id"])
        first=self.create_reviewed_campaign_clip_fixture(asset,campaign["id"],1)
        minimum_status,minimum_error=self.request("POST","/api/submissions",{"clip_id":first["id"],"platform":"YouTube","status":"published","confirmed":True,"conditions_confirmed":True,"evidence_url":"https://evidence.example/submission-min","views_count":100,"views_evidence_url":"https://evidence.example/views-min"})
        self.assertEqual(minimum_status,400)
        self.assertIn("minimum payout",minimum_error["error"])
        campaign=self.create_campaign_record(source["id"],name="Second test offer",external_id="offer-002",campaign_url="https://campaign.example/offers/offer-002",rate_cents=10,rate_basis="per_view",required_views=100,max_budget_cents=5000,minimum_payout_cents=100)
        self.accept_campaign_humanly(campaign["id"])
        # Link a distinct asset permission to the second campaign using another test file.
        asset2=self.create_campaign_asset_permission(source["id"],campaign["id"])
        for index in range(1,6):
            clip=self.create_reviewed_campaign_clip_fixture(asset2,campaign["id"],index+10)
            status,result=self.request("POST","/api/submissions",{"clip_id":clip["id"],"platform":"YouTube","status":"published","confirmed":True,"conditions_confirmed":True,"evidence_url":f"https://evidence.example/submission-{index}","views_count":100,"views_evidence_url":f"https://evidence.example/views-{index}"})
            self.assertEqual(status,201,result)
            self.assertEqual(result["estimated_payout_cents"],1000)
        sixth=self.create_reviewed_campaign_clip_fixture(asset2,campaign["id"],16)
        status,error=self.request("POST","/api/submissions",{"clip_id":sixth["id"],"platform":"YouTube","status":"published","confirmed":True,"conditions_confirmed":True,"evidence_url":"https://evidence.example/submission-6","views_count":100,"views_evidence_url":"https://evidence.example/views-6"})
        self.assertEqual(status,400)
        self.assertIn("maximum budget",error["error"])

    def test_campaign_with_denied_source_rights_is_not_eligible(self):
        status,source=self.request("POST","/api/sources",{"name":"Denied creator","kind":"manual","authorized":True,"permission_scope":"Campaign use","evidence_url":"https://evidence.example/denied"})
        self.assertEqual(status,201)
        self.assertEqual(self.request("POST",f"/api/permissions/{source['permission_id']}/decide",{"decision":"rejected"})[0],200)
        campaign=self.create_campaign_record(source["id"])
        self.assertEqual(campaign["eligibility"]["status"],"ineligible")
        self.assertIn("source_rights_denied",{reason["code"] for reason in campaign["eligibility"]["reasons"]})
        self.assertEqual(self.request("POST",f"/api/campaigns/{campaign['id']}/accept",{"confirmed":True})[0],409)

    def test_campaign_acceptance_requires_human_confirmation_and_approval(self):
        source=self.create_verified_campaign_source()
        campaign=self.create_campaign_record(source["id"])
        self.assertEqual(campaign["eligibility"]["status"],"eligible")
        self.assertEqual(self.request("POST",f"/api/campaigns/{campaign['id']}/accept",{})[0],400)
        status,pending=self.request("POST",f"/api/campaigns/{campaign['id']}/accept",{"confirmed":True})
        self.assertEqual(status,202)
        self.assertEqual(pending["status"],"pending")
        self.assertEqual(app.campaign_is_accepted(campaign["id"]),False)
        self.assertEqual(self.request("POST","/api/approvals",{"kind":"campaign_acceptance","target_id":campaign["id"]})[0],400)
        self.assertEqual(self.request("POST",f"/api/approvals/{pending['approval_id']}/decide",{"decision":"approved"})[0],200)
        self.assertTrue(app.campaign_is_accepted(campaign["id"]))

    def test_campaign_rules_require_human_evidence_review_before_eligibility(self):
        source=self.create_verified_campaign_source()
        status,campaign=self.request("POST","/api/campaigns",self.campaign_payload(source["id"]))
        self.assertEqual(status,201)
        self.assertEqual(campaign["rules_review_status"],"pending")
        self.assertEqual(campaign["eligibility"]["status"],"unknown")
        self.assertEqual(self.request("POST",f"/api/campaigns/{campaign['id']}/accept",{"confirmed":True})[0],409)
        status,replacement=self.request("POST",f"/api/campaigns/{campaign['id']}/rules",{"rules":{"regions":["US"],"account_requirements":None,"prohibited_content":["unauthorized clips"],"disclosures":["campaign tag"]},"rules_url":"https://campaign.example/offers/offer-001/rules"})
        self.assertEqual(status,202)
        self.assertEqual(self.request("POST",f"/api/approvals/{campaign['rules_review_approval_id']}/decide",{"decision":"approved"})[0],400)
        with app.connect() as db:
            old=db.execute("SELECT status FROM approvals WHERE id=?",(campaign["rules_review_approval_id"],)).fetchone()
        self.assertEqual(old["status"],"superseded")
        self.assertEqual(self.request("POST",f"/api/approvals/{replacement['approval_id']}/decide",{"decision":"approved"})[0],200)
        _,rows=self.request("GET","/api/campaigns")
        verified=next(row for row in rows if row["id"]==campaign["id"])
        self.assertEqual(verified["eligibility"]["status"],"eligible")

    def test_accepted_campaign_links_approved_asset_to_persistent_video_queue(self):
        source=self.create_verified_campaign_source()
        campaign=self.create_campaign_record(source["id"])
        self.accept_campaign_humanly(campaign["id"])
        asset=self.create_campaign_asset_permission(source["id"],campaign["id"])
        with app.connect() as db:
            task=db.execute("SELECT payload FROM tasks WHERE kind='detect_moments' AND status='queued' ORDER BY created_at DESC LIMIT 1").fetchone()
        self.assertIsNotNone(task)
        self.assertEqual(json.loads(task["payload"]),{"asset_id":asset.name,"campaign_id":campaign["id"]})
        with patch("app.check_video",return_value=(True,"test video validated")),patch("app.probe_media",return_value=self.TEST_METADATA):
            status,clip=self.request("POST","/api/clips",{"source_id":asset.name,"campaign_id":campaign["id"],"title":"Campaign review clip","moment_seconds":60})
        self.assertEqual(status,201,clip)
        self.assertEqual(clip["campaign_id"],campaign["id"])
        status,queued=self.request("POST",f"/api/clips/{clip['id']}/render",{})
        self.assertEqual(status,202,queued)
        with app.connect() as db:
            task=db.execute("SELECT kind,payload FROM tasks WHERE id=?",(queued["task_id"],)).fetchone()
        self.assertEqual(task["kind"],"render_clip")
        self.assertEqual(json.loads(task["payload"]),{"clip_id":clip["id"]})

    def test_upload_validation_and_clip_window(self):
        app.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        source = app.UPLOAD_DIR / "fixture.mp4"
        source.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00")
        self.approve_asset(source.name)
        with patch("app.check_video", return_value=(True,"test video validated")), patch("app.probe_media",return_value=self.TEST_METADATA):
            status, clip = self.request("POST", "/api/clips", {"source_id": source.name, "title": "Moment", "moment_seconds": 60, "after_seconds": 12})
        self.assertEqual(status, 201)
        self.assertEqual(clip["start_seconds"], 40)
        self.assertEqual(clip["end_seconds"], 72)
        self.assertEqual(clip["status"], "needs_review")
        bad_status, bad = self.request("POST", "/api/clips", {"source_id": "../escape.mp4", "title": "Bad", "moment_seconds": 1})
        self.assertEqual(bad_status, 400)
        self.assertIn("Unknown uploaded source", bad["error"])

    def test_clip_render_is_blocked_without_ffmpeg_and_cannot_be_approved(self):
        app.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        source = app.UPLOAD_DIR / "unrendered.mp4"
        source.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00")
        self.approve_asset(source.name)
        with patch("app.check_video", return_value=(True,"test video validated")), patch("app.probe_media",return_value=self.TEST_METADATA):
            _, clip = self.request("POST", "/api/clips", {"source_id": source.name, "title": "Needs render", "moment_seconds": 30})
        with patch("app.media_binary", return_value=None):
            result = app.render_clip(clip["id"])
        self.assertEqual(result["status"], "blocked")
        self.assertIn("ffmpeg is not installed", result["error"])
        status, error = self.request("POST", f"/api/clips/{clip['id']}/approve", {})
        self.assertEqual(status, 400)
        self.assertIn("rendered and quality checked", error["error"])

    def test_quality_probe_checks_vertical_aspect_and_duration(self):
        import json
        from types import SimpleNamespace
        rendered=Path(self.temp.name)/"rendered.mp4"
        rendered.write_bytes(b"x"*2048)
        metadata={"streams":[{"codec_type":"video","codec_name":"h264","width":1080,"height":1920}],"format":{"duration":"32.0"}}
        with patch("app.shutil.which", return_value="/usr/bin/ffprobe"), patch("app.subprocess.run", return_value=SimpleNamespace(stdout=json.dumps(metadata))):
            passed, message=app.verify_vertical_video(rendered,32.0)
        self.assertTrue(passed)
        self.assertIn("9:16", message)
        metadata["streams"][0]["width"]=1920
        with patch("app.shutil.which", return_value="/usr/bin/ffprobe"), patch("app.subprocess.run", return_value=SimpleNamespace(stdout=json.dumps(metadata))):
            passed, message=app.verify_vertical_video(rendered,32.0)
        self.assertFalse(passed)
        self.assertIn("9:16", message)

    def test_real_authorized_video_is_extracted_and_rendered_vertical(self):
        ffmpeg=app.media_binary("ffmpeg"); ffprobe=app.media_binary("ffprobe")
        if not ffmpeg or not ffprobe: self.skipTest("FFmpeg and FFprobe are not installed")
        app.UPLOAD_DIR.mkdir(parents=True,exist_ok=True)
        source=app.UPLOAD_DIR/"synthetic-original-fixture.mp4"
        subprocess=app.subprocess
        subprocess.run([ffmpeg,"-nostdin","-hide_banner","-v","error","-y","-f","lavfi","-i","testsrc2=size=320x180:rate=20","-f","lavfi","-i","sine=frequency=440:sample_rate=44100","-t","4","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(source)],capture_output=True,timeout=60,check=True)
        self.approve_asset(source.name)
        clip=app.add_record("clips",{
            "title":"Authorized synthetic test","source_name":"Original test pattern","source_path":str(source),
            "output_path":"","start_seconds":0,"end_seconds":4,"moment_seconds":2,"caption":"Original test pattern",
            "status":"needs_review","quality":"pending","error":"",
        })
        result=app.render_clip(clip["id"])
        self.assertEqual(result["status"],"rendered",result)
        self.assertEqual(result["quality"],"passed",result)
        metadata=json.loads(subprocess.run([ffprobe,"-v","error","-show_entries","stream=codec_type,width,height:format=duration","-of","json",result["path"]],capture_output=True,text=True,timeout=15,check=True).stdout)
        video=next(row for row in metadata["streams"] if row["codec_type"]=="video")
        self.assertEqual((video["width"],video["height"]),(1080,1920))

    def test_whisper_download_failure_finishes_task(self):
        app.UPLOAD_DIR.mkdir(exist_ok=True)
        asset = app.UPLOAD_DIR / "caption-test.mp4"
        asset.touch()
        self.approve_asset(asset.name)
        task = app.enqueue_task("transcribe_asset", {"asset_id": asset.name})
        app.speech_model.cache_clear()
        with patch.object(app, "check_video", return_value=(True, "")), \
             patch.object(app, "cached_whisper_path", return_value=None), \
             patch("faster_whisper.WhisperModel", side_effect=RuntimeError("private download URL")):
            result = app.process_next_video_task()
        self.assertEqual(result["id"], task["id"])
        self.assertEqual(result["status"], "failed")
        self.assertIn("download access", result["error"])
        self.assertNotIn("private download URL", result["error"])

    def test_end_to_end_authorized_video_queue_detection_render_and_captions(self):
        ffmpeg=app.media_binary("ffmpeg"); ffprobe=app.media_binary("ffprobe")
        if not ffmpeg or not ffprobe: self.skipTest("FFmpeg and FFprobe are not installed")
        if not app.speech_model_available(): self.fail("Install requirements-asr.txt to verify real automatic caption inference")
        app.UPLOAD_DIR.mkdir(parents=True,exist_ok=True)
        source=Path(self.temp.name)/"end-to-end-authorized-source.mp4"
        import subprocess
        subprocess.run([ffmpeg,"-nostdin","-hide_banner","-v","error","-y",
            "-f","lavfi","-i","color=c=blue:s=320x180:r=20:d=3",
            "-f","lavfi","-i","color=c=red:s=320x180:r=20:d=3",
            "-f","lavfi","-i","color=c=green:s=320x180:r=20:d=3",
            "-f","lavfi","-i","color=c=yellow:s=320x180:r=20:d=3",
            "-i",str(Path(__file__).parent/"fixtures"/"jfk.flac"),
            "-filter_complex","[0:v][1:v][2:v][3:v]concat=n=4:v=1:a=0[v]",
            "-map","[v]","-map","4:a:0","-shortest","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(source)],capture_output=True,timeout=60,check=True)
        valid,message=app.check_video(source)
        self.assertTrue(valid,message)
        metadata=app.probe_media(source)
        self.assertEqual((metadata["width"],metadata["height"]),(320,180))
        self.assertGreater(metadata["duration_seconds"],10)
        self.assertTrue(metadata["has_audio"])

        # Upload generated FFmpeg test patterns as original footage, then pass the real human rights gate.
        boundary="ENDTOENDCLIPIT"
        fields=[("rights_confirmed","yes"),("rights_basis","license"),("rights_scope","Automated test-only synthetic video and upstream Whisper speech fixture"),("evidence_url","https://github.com/openai/whisper/blob/main/tests/test_transcribe.py")]
        body=b"".join(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode() for key,value in fields)
        body+=f"--{boundary}\r\nContent-Disposition: form-data; name=\"video\"; filename=\"generated-original.mp4\"\r\nContent-Type: video/mp4\r\n\r\n".encode()+source.read_bytes()+f"\r\n--{boundary}--\r\n".encode()
        upload_conn=HTTPConnection("127.0.0.1",self.port,timeout=10)
        upload_conn.request("POST","/api/upload",body,{"Content-Type":f"multipart/form-data; boundary={boundary}","Content-Length":str(len(body))})
        upload_response=upload_conn.getresponse(); upload=json.loads(upload_response.read()); upload_conn.close()
        self.assertEqual(upload_response.status,201,upload)
        self.assertEqual(upload["metadata"]["video_codec"],"h264")
        asset_id=upload["id"]
        source=app.UPLOAD_DIR/asset_id
        with app.connect() as db:
            asset=db.execute("SELECT validation_status,metadata FROM media_assets WHERE asset_id=?",(asset_id,)).fetchone()
        self.assertEqual(asset["validation_status"],"validated")
        self.assertEqual(json.loads(asset["metadata"])["width"],320)
        self.assertEqual(self.request("POST","/api/discover/moments",{"source_id":asset_id})[0],403)
        self.assertEqual(self.request("POST",f"/api/permissions/{upload['permission_id']}/evidence",{"scope":"Automated test-only synthetic video and upstream Whisper speech fixture","evidence_url":"https://github.com/openai/whisper/blob/main/tests/test_transcribe.py"})[0],200)
        stop_worker=threading.Event()
        worker=threading.Thread(target=app.background_worker,args=(stop_worker,.05),daemon=True)
        worker.start()
        self.addCleanup(lambda:(stop_worker.set(),worker.join(timeout=2)))
        self.assertEqual(self.request("POST",f"/api/permissions/{upload['permission_id']}/decide",{"decision":"approved"})[0],200)
        with app.connect() as db: detection_task=db.execute("SELECT id FROM tasks WHERE kind='detect_moments' ORDER BY created_at DESC LIMIT 1").fetchone()["id"]
        import time
        deadline=time.time()+20
        while time.time()<deadline:
            with app.connect() as db: task_state=db.execute("SELECT status,error FROM tasks WHERE id=?",(detection_task,)).fetchone()
            if task_state["status"] in {"completed","failed","blocked"}: break
            time.sleep(.05)
        self.assertEqual(task_state["status"],"completed",task_state["error"])
        with app.connect() as db: transcription_task=db.execute("SELECT id FROM tasks WHERE kind='transcribe_asset' ORDER BY created_at DESC LIMIT 1").fetchone()["id"]
        deadline=time.time()+120
        while time.time()<deadline:
            with app.connect() as db: transcript_state=db.execute("SELECT status,error FROM tasks WHERE id=?",(transcription_task,)).fetchone()
            if transcript_state["status"] in {"completed","failed","blocked"}: break
            time.sleep(.1)
        self.assertEqual(transcript_state["status"],"completed",transcript_state["error"])
        with app.connect() as db: transcript_record=db.execute("SELECT language,model,segments FROM media_transcripts WHERE asset_id=?",(asset_id,)).fetchone()
        self.assertIn("faster-whisper",transcript_record["model"])
        transcript_segments=json.loads(transcript_record["segments"])
        self.assertTrue(transcript_segments)
        recognized=" ".join(segment["text"] for segment in transcript_segments).lower()
        self.assertIn("my fellow americans",recognized)
        self.assertTrue(all(segment["start"]<segment["end"] for segment in transcript_segments))
        self.assertTrue(app.speech_model_ready())
        moments=self.request("GET",f"/api/moments?source_id={source.name}")[1]
        self.assertTrue(any("scene_change" in row["signals"] for row in moments),moments)
        self.assertTrue(any("audio" in row["signals"] for row in moments),moments)

        status,clip=self.request("POST","/api/clips",{"source_id":source.name,"title":"Authorized pipeline output","moment_seconds":4.5,"after_seconds":3.8,"caption":""})
        self.assertEqual(status,201,clip)
        render_status,queued=self.request("POST",f"/api/clips/{clip['id']}/render",{})
        self.assertEqual(render_status,202,queued)
        deadline=time.time()+120
        while time.time()<deadline:
            with app.connect() as db: render_state=db.execute("SELECT status,error FROM tasks WHERE id=?",(queued["task_id"],)).fetchone()
            if render_state["status"] in {"completed","failed","blocked"}: break
            time.sleep(.05)
        self.assertEqual(render_state["status"],"completed",render_state["error"])
        with app.connect() as db: stored=dict(db.execute("SELECT * FROM clips WHERE id=?",(clip["id"],)).fetchone())
        self.assertEqual(stored["quality"],"passed")
        self.assertEqual(stored["status"],"needs_review")
        output_meta=app.probe_media(Path(stored["output_path"]))
        self.assertEqual((output_meta["width"],output_meta["height"]),(1080,1920))
        self.assertEqual(output_meta["video_codec"],"h264")
        self.assertEqual(output_meta["audio_codec"],"aac")
        self.assertAlmostEqual(output_meta["duration_seconds"],stored["end_seconds"]-stored["start_seconds"],delta=.2)
        vtt_conn=HTTPConnection("127.0.0.1",self.port,timeout=5)
        vtt_conn.request("GET",f"/media/{clip['id']}.vtt"); vtt_response=vtt_conn.getresponse(); vtt=vtt_response.read().decode(); vtt_conn.close()
        self.assertEqual(vtt_response.status,200)
        self.assertIn("my fellow americans",vtt.lower())
        self.assertIn("ask not what your country",vtt.lower())
        self.assertIn("can do for you",vtt.lower())
        video_conn=HTTPConnection("127.0.0.1",self.port,timeout=10)
        video_conn.request("GET",f"/media/{clip['id']}.mp4"); video_resp=video_conn.getresponse(); video_bytes=video_resp.read(); video_conn.close()
        self.assertEqual(video_resp.status,200)
        self.assertIn(b"ftyp",video_bytes[:16])
        self.assertEqual(app.active_asset_permission(asset_id)["id"],upload["permission_id"])

    def test_audio_activity_parser_suggests_candidates_for_human_review(self):
        samples="\n".join([f"frame:{i} pts:{i*1102500} pts_time:{i*25:.1f}\nlavfi.astats.Overall.RMS_level={level}" for i,level in enumerate((-40,-20,-40,-10,-50,-30))])
        moments=app.parse_audio_activity(samples)
        self.assertEqual([m["seconds"] for m in moments],[25.0,75.0])

    def test_moment_suggestions_report_missing_ffmpeg(self):
        app.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        source=app.UPLOAD_DIR/"no-analysis.mp4"
        source.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00")
        self.approve_asset(source.name)
        with patch("app.media_binary",return_value=None), patch("app.check_video",return_value=(True,"test validated")), patch("app.probe_media",return_value=self.TEST_METADATA):
            status,result=self.request("POST","/api/discover/moments",{"source_id":source.name})
        self.assertEqual(status,503)
        self.assertIn("ffmpeg is not installed",result["error"])

    def test_multipart_upload_checks_signature_and_is_listed(self):
        boundary = "CLIPITTESTBOUNDARY"
        media = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00"
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"rights_confirmed\"\r\n\r\nyes\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"rights_basis\"\r\n\r\noriginal_work\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"rights_scope\"\r\n\r\nShort-form editing and distribution\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"video\"; filename=\"sample.mp4\"\r\nContent-Type: video/mp4\r\n\r\n".encode() + media + f"\r\n--{boundary}--\r\n".encode())
        conn = HTTPConnection("127.0.0.1", self.port, timeout=15)
        with patch("app.check_video", return_value=(True,"test signature validated")), patch("app.probe_media",return_value=self.TEST_METADATA):
            conn.request("POST", "/api/upload", body, {"Content-Type": f"multipart/form-data; boundary={boundary}", "Content-Length": str(len(body))})
            response = conn.getresponse()
            upload = json.loads(response.read())
        conn.close()
        self.assertEqual(response.status, 201)
        self.assertIn("validated", upload["validation"])
        self.assertEqual(upload["rights_status"],"pending")
        _, files = self.request("GET", "/api/uploads")
        self.assertTrue(any(item["id"] == upload["id"] for item in files))
        status, blocked=self.request("POST","/api/clips",{"source_id":upload["id"],"title":"Must wait for rights","moment_seconds":10})
        self.assertEqual(status,403)
        self.assertIn("approved",blocked["error"])
        self.assertEqual(self.request("POST",f"/api/permissions/{upload['permission_id']}/evidence",{"scope":"Short-form editing and distribution","evidence_url":"https://evidence.example/permission/1"})[0],200)
        status, approved=self.request("POST",f"/api/permissions/{upload['permission_id']}/decide",{"decision":"approved"})
        self.assertEqual(status,200)
        self.assertEqual(approved["status"],"approved")
        with patch("app.check_video",return_value=(True,"test fixture accepted for rights workflow")), patch("app.probe_media",return_value=self.TEST_METADATA):
            _, clip=self.request("POST","/api/clips",{"source_id":upload["id"],"title":"Authorized test clip","moment_seconds":10})
        self.assertEqual(clip["status"],"needs_review")

    def test_upload_requires_rights_confirmation(self):
        boundary = "CLIPITNOCONSENT"
        body = f"--{boundary}\r\nContent-Disposition: form-data; name=\"video\"; filename=\"sample.mp4\"\r\nContent-Type: video/mp4\r\n\r\n\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00\r\n--{boundary}--\r\n".encode("latin-1")
        conn = HTTPConnection("127.0.0.1", self.port, timeout=15)
        conn.request("POST", "/api/upload", body, {"Content-Type": f"multipart/form-data; boundary={boundary}", "Content-Length": str(len(body))})
        response = conn.getresponse()
        result = json.loads(response.read())
        conn.close()
        self.assertEqual(response.status, 403)
        self.assertIn("Confirm you own", result["error"])

    def test_upload_rejects_wrong_file_signature(self):
        app.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        path = app.UPLOAD_DIR / "bad.mp4"
        path.write_bytes(b"not actually an mp4")
        valid, message = app.check_video(path)
        self.assertFalse(valid)
        self.assertIn("signature", message)

    def test_external_publish_is_never_claimed(self):
        status, data = self.request("POST", "/api/clips/abc/publish", {})
        self.assertEqual(status, 403)
        self.assertIn("not connected", data["error"])

    def test_submission_outcome_requires_explicit_confirmation_and_evidence(self):
        app.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        source = app.UPLOAD_DIR / "submission-source.mp4"
        source.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00")
        self.approve_asset(source.name)
        with patch("app.check_video", return_value=(True,"test video validated")), patch("app.probe_media",return_value=self.TEST_METADATA):
            _, clip = self.request("POST", "/api/clips", {"source_id": source.name, "title": "Prepared clip", "moment_seconds": 40})
        status, error = self.request("POST", "/api/submissions", {"clip_id": clip["id"], "platform": "YouTube", "status": "published"})
        self.assertEqual(status, 400)
        self.assertIn("confirm it", error["error"])
        status, prepared = self.request("POST", "/api/submissions", {"clip_id": clip["id"], "platform": "YouTube", "status": "prepared"})
        self.assertEqual(status, 201)
        self.assertEqual(prepared["status"], "prepared")

    def test_financial_api_rejects_mixed_currency_and_negative_amounts(self):
        status, error = self.request("POST", "/api/ledger", {"kind": "revenue", "amount_cents": 100, "currency": "EUR"})
        self.assertEqual(status, 400)
        self.assertIn("Only USD", error["error"])
        status, error = self.request("POST", "/api/ledger", {"kind": "revenue", "amount_cents": -100})
        self.assertEqual(status, 400)
        self.assertIn("non-negative", error["error"])
        status, error = self.request("POST", "/api/ledger", {"kind": "expense", "amount_cents": 50, "occurred_at": "last Tuesday"})
        self.assertEqual(status, 400)
        self.assertIn("ISO 8601", error["error"])
        status, error = self.request("POST", "/api/ledger", {"kind":"revenue","amount_cents":100,"status":["paid"]})
        self.assertEqual(status, 400)
        self.assertIn("status", error["error"])
        status, error = self.request("POST", "/api/ledger", {"kind":"revenue","amount_cents":100,"evidence_url":"javascript:alert(1)"})
        self.assertEqual(status, 400)
        self.assertIn("https URL", error["error"])

    def test_permission_flag_must_be_a_boolean(self):
        status, error = self.request("POST", "/api/sources", {"name": "Ambiguous source", "kind": "manual", "authorized": "false"})
        self.assertEqual(status, 400)
        self.assertIn("boolean", error["error"])

    def test_source_permission_stays_unverified_until_evidence_is_approved(self):
        status,source=self.request("POST","/api/sources",{"name":"Test creator","kind":"manual","authorized":True,"permission_scope":"Short-form edits"})
        self.assertEqual(status,201)
        self.assertEqual(source["authorized"],0)
        status,error=self.request("POST",f"/api/permissions/{source['permission_id']}/decide",{"decision":"approved"})
        self.assertEqual(status,400)
        self.assertIn("evidence URL",error["error"])
        self.assertEqual(self.request("POST",f"/api/permissions/{source['permission_id']}/evidence",{"scope":"Short-form edits","evidence_url":"https://evidence.example/creator-grant"})[0],200)
        status,result=self.request("POST",f"/api/permissions/{source['permission_id']}/decide",{"decision":"approved"})
        self.assertEqual(status,200)
        self.assertEqual(result["status"],"approved")
        _,sources=self.request("GET","/api/sources")
        self.assertEqual(next(row for row in sources if row["id"]==source["id"])["authorized"],1)

    def test_expired_asset_rights_block_clipping_and_can_be_renewed(self):
        app.UPLOAD_DIR.mkdir(parents=True,exist_ok=True)
        asset=app.UPLOAD_DIR/"expired.mp4"
        asset.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00")
        permission=app.add_record("permissions",{"source_id":None,"asset_id":asset.name,"rights_basis":"license","scope":"Short-form edits","evidence_url":"https://evidence.example/old-license","expires_at":"2020-01-01T00:00:00+00:00","status":"approved","decided_at":app.now()})
        _,uploads=self.request("GET","/api/uploads")
        self.assertEqual(next(row for row in uploads if row["id"]==asset.name)["rights_status"],"expired")
        status,error=self.request("POST","/api/clips",{"source_id":asset.name,"title":"Expired rights","moment_seconds":10})
        self.assertEqual(status,403)
        self.assertIn("rights record",error["error"])
        status,renewed=self.request("POST",f"/api/permissions/{permission['id']}/renew",{})
        self.assertEqual(status,201)
        self.assertEqual(renewed["status"],"pending")

    def test_payout_reconciliation_compares_campaign_revenue_less_fees(self):
        _, campaign = self.request("POST", "/api/campaigns", {"name": "Payout test"})
        evidence = "https://evidence.example/transaction/2"
        self.request("POST", "/api/ledger", {"kind": "revenue", "amount_cents": 8000, "campaign_id": campaign["id"], "verification": "verified", "evidence_url": evidence})
        self.request("POST", "/api/ledger", {"kind": "fee", "amount_cents": 500, "campaign_id": campaign["id"], "verification": "verified", "evidence_url": evidence})
        _, payout = self.request("POST", "/api/ledger", {"kind": "payout", "amount_cents": 7500, "campaign_id": campaign["id"], "status": "paid", "verification": "verified", "evidence_url": evidence})
        status, match = self.request("POST", "/api/reconciliations", {"payout_id": payout["id"]})
        self.assertEqual(status, 201)
        self.assertEqual(match["expected_cents"], 7500)
        self.assertEqual(match["difference_cents"], 0)
        self.assertEqual(match["status"], "matched")
        self.request("POST", "/api/ledger", {"kind": "fee", "amount_cents": 200, "campaign_id": campaign["id"], "verification": "verified", "evidence_url": evidence})
        _, variance = self.request("POST", "/api/reconciliations", {"payout_id": payout["id"]})
        self.assertEqual(variance["status"], "variance")
        self.assertEqual(variance["difference_cents"], 200)
        self.assertEqual(variance["id"], match["id"])

    def test_financial_totals_exclude_unverified_and_simulated_records(self):
        _, _ = self.request("POST", "/api/ledger", {"kind": "revenue", "amount_cents": 12000})
        _, _ = self.request("POST", "/api/ledger", {"kind": "revenue", "amount_cents": 5000, "record_type": "simulated"})
        _, _ = self.request("POST", "/api/ledger", {"kind":"revenue","amount_cents":3000,"verification":"verified","evidence_url":"https://evidence.example/pending","status":"pending"})
        _, _ = self.request("POST", "/api/ledger", {"kind":"payout","amount_cents":1000,"status":"pending"})
        _, _ = self.request("POST", "/api/ledger", {"kind":"payout","amount_cents":2000,"verification":"verified","evidence_url":"https://evidence.example/paid","status":"paid"})
        _, summary = self.request("GET", "/api/summary")
        self.assertEqual(summary["revenue_cents"], 0)
        self.assertEqual(summary["simulated_revenue_cents"], 5000)
        self.assertEqual(summary["payouts_cents"], 2000)
        self.assertEqual(summary["pending_payout_cents"], 1000)

    def test_legacy_ledger_migration_preserves_and_excludes_old_records(self):
        import sqlite3
        legacy_path=Path(self.temp.name)/"legacy.sqlite3"
        with sqlite3.connect(legacy_path) as db:
            db.execute("CREATE TABLE ledger(id TEXT PRIMARY KEY,kind TEXT NOT NULL,amount_cents INTEGER,currency TEXT NOT NULL DEFAULT 'USD',campaign_id TEXT,reference TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'recorded',occurred_at TEXT NOT NULL,notes TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL)")
            db.execute("INSERT INTO ledger(id,kind,amount_cents,occurred_at,created_at) VALUES('old-1','revenue',9900,'2025-01-01T00:00:00+00:00','2025-01-01T00:00:00+00:00')")
        original_path=app.DB_PATH
        try:
            app.DB_PATH=legacy_path
            app.init_db()
            with app.connect() as db:
                row=db.execute("SELECT amount_cents,record_type,verification FROM ledger WHERE id='old-1'").fetchone()
            self.assertEqual(tuple(row),(9900,"legacy","unverified"))
        finally:
            app.DB_PATH=original_path

    def test_cross_origin_mutations_are_rejected(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=15)
        body = json.dumps({"name": "Forged"}).encode()
        conn.request("POST", "/api/sources", body, {"Content-Type": "application/json", "Origin": "https://attacker.example"})
        response = conn.getresponse()
        result = json.loads(response.read())
        conn.close()
        self.assertEqual(response.status, 403)
        self.assertIn("Cross-origin", result["error"])

    def test_same_origin_preview_mutations_accept_forwarded_host(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=15)
        body = json.dumps({"name": "Preview source", "kind": "manual"}).encode()
        conn.request("POST", "/api/sources", body, {"Content-Type": "application/json", "Origin": "https://preview.example", "X-Forwarded-Host": "preview.example"})
        response = conn.getresponse()
        result = json.loads(response.read())
        conn.close()
        self.assertEqual(response.status, 201)
        self.assertEqual(result["name"], "Preview source")

    def test_rights_approval_requires_human_decision(self):
        status, approval = self.request("POST", "/api/approvals", {"kind": "rights_exception", "details": "Review rights"})
        self.assertEqual(status, 201)
        self.assertEqual(approval["status"], "pending")
        status, decided = self.request("POST", f"/api/approvals/{approval['id']}/decide", {"decision": "approved"})
        self.assertEqual(status, 200)
        self.assertEqual(decided["status"], "approved")


if __name__ == "__main__":
    unittest.main()
