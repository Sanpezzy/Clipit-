import base64
import json
import sqlite3
import time
import unittest

import hq_bridge as bridge


class BridgeTests(unittest.TestCase):
    def test_rules_and_repeated_import(self):
        links = [bridge.PREFIX+"category/"+k for k in bridge.DRAFTS]
        projects = [{"seo_url":url[len(bridge.PREFIX):],"currency":{"code":currency},
                     "budget":{"minimum":amount},"type":kind} for url,(currency,amount,kind) in
                    zip(links,[("USD",250,"fixed"),("USD",100000,"fixed"),("INR",700,"fixed"),("USD",75,"hourly")])]
        data = dict(original=links,projects=projects,checked=int(time.time()))
        def fetch(url):
            return {"content":base64.b64encode(json.dumps(data).encode())}
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        for _ in range(2):
            bridge.prepare(db,bridge.read(fetch))
        reasons = [r[0].split()[0] for r in db.execute("SELECT reason FROM hq_drafts WHERE draft!=''")]
        self.assertCountEqual(reasons,["Verify","Hold","Excluded","Excluded"]+["Current"]*11)
        data["checked"] -= 21601
        with self.assertRaises(ValueError):
            bridge.read(fetch)
