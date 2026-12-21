import sqlite3
import time
import unittest

import app
import opportunities as scout


class ScoutTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(app.SCHEMA+scout.SCHEMA)
        self.now = int(time.time())
        self.project = dict(id=42,title="Reels editor",time_submitted=self.now-100,
                            currency={"code":"USD"},budget={"minimum":90},status="active",type="fixed")

    def feed(self,url):
        if "remotive" in url:
            return {"jobs":[]}
        return {"result":{"projects":[self.project]}}

    def test_filters(self):
        for change in (dict(status="closed"),dict(time_submitted=self.now-16*86400),
                       dict(title="Unpaid reels editor"),dict(budget={"minimum":0})):
            rows={"result":{"projects":[dict(self.project,**change)]}}
            self.assertEqual(list(scout.parse("Freelancer",rows,self.now)),[])

    def test_due_dedup_and_shortlist(self):
        scout.scan(lambda:self.db,self.feed)
        scout.scan(lambda:self.db,lambda _:self.fail("Polled early"))
        lead,=scout.overview(self.db)["leads"]
        with self.db:
            scout.decide(self.db,lead["id"],"shortlist",app.add_record)
        with self.assertRaises(ValueError),self.db:
            scout.decide(self.db,lead["id"],"shortlist",app.add_record)
        scout.scan(lambda:self.db,self.feed,lambda:self.now+2200)
        self.assertFalse(scout.overview(self.db)["leads"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM tasks").fetchone()[0],1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM ledger").fetchone()[0],0)

    def test_hide_after_failure(self):
        scout.scan(lambda:self.db,self.feed)
        def unavailable(url):
            raise OSError()
        scout.scan(lambda:self.db,unavailable,lambda:self.now+2200)
        self.assertFalse(scout.overview(self.db)["leads"])

    def test_remotive_domain(self):
        item=dict(title="Video editor",id=2,company_name="Example",salary="$40/hour",
                  publication_date=scout.datetime.now(scout.timezone.utc).isoformat())
        jobs=[dict(item,url=f"https://{host}/remote-jobs/editor") for host in ("remotive.com","example.org")]
        self.assertEqual(len(list(scout.parse("Remotive",{"jobs":jobs},self.now))),1)
