import json
import sqlite3
import unittest
from pathlib import Path

import app
import hq_work
import opportunities
import time


class OfficeTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(app.SCHEMA + opportunities.SCHEMA)

    def run_job(self, kind, brief):
        data = dict(kind=kind, brief=brief)
        with self.db:
            key = hq_work.submit(self.db, data, app.add_record)
        with self.db:
            self.assertEqual(key, hq_work.submit(self.db, data, app.add_record))
        self.assertTrue(hq_work.process(lambda: self.db, Path("."), None))
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (key,)).fetchone()
        self.assertEqual(row["status"], "completed", row["error"])
        return json.loads(row["result"])

    def test_finance(self):
        self.assertIn("Net $75.00", self.run_job("hq_quote", "100,20,5")["note"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM ledger").fetchone()[0], 0)
        with self.assertRaises(ValueError):
            hq_work.finance("-10,100,0")

    def test_research_copy_audit(self):
        self.assertTrue(self.run_job("hq_research", "nanobot")["sources"])
        self.assertIn("evidence", self.run_job("hq_copy", "Sales rose 30%.")["note"])
        self.assertIn("2 completed", self.run_job("hq_audit", "")["note"])
        with self.assertRaises(ValueError):
            hq_work.submit(self.db, dict(kind="shell"), app.add_record)

    def test_paid_copy_brief(self):
        job = dict(title="Copywriter", id=17, status="active", type="fixed",
                   currency={"code":"USD"}, budget={"minimum":100}, time_submitted=int(time.time()))
        opportunities.scan(lambda:self.db, lambda url: {"jobs":[], "result":{"projects":[job]}})
        lead, = opportunities.overview(self.db)["leads"]
        self.assertIn("Copy desk", lead["brief"])
        self.assertEqual(lead["department"],"Copy desk")
        self.assertIn("audience",lead["plan"])
        opportunities.scan(lambda:self.db, lambda url:self.fail("early poll"))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM hq_scopes").fetchone()[0],1)
        with self.db:
            opportunities.decide(self.db, lead["id"], "shortlist", app.add_record)
        self.assertTrue(json.loads(self.db.execute("SELECT payload FROM tasks").fetchone()[0])["sources"])
