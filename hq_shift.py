"""Prepare internal scopes for advertised work. Never submit applications."""
import json
import os
import sqlite3
import time
from pathlib import Path

import opportunities


def assign(db, stamp=None):
    stamp = int(time.time()) if stamp is None else stamp
    db.execute("BEGIN IMMEDIATE")
    db.execute("""CREATE TABLE IF NOT EXISTS hq_scopes(
        lead TEXT PRIMARY KEY, department TEXT, plan TEXT, prepared INTEGER)""")
    rows = db.execute("""SELECT l.* FROM hq_leads l JOIN hq_checks c USING(provider)
        LEFT JOIN hq_scopes s ON s.lead=l.id
        WHERE s.lead IS NULL AND l.stage='review' AND l.seen=c.checked
        AND c.error='' AND c.due>? ORDER BY score DESC, posted DESC LIMIT 20""",(stamp,))
    count = 0
    for row in rows.fetchall():
        department = row["brief"].split(" · ")[0]
        if department not in PLANS:
            continue
        plan = (f"Scope for {row['title']} — {row['pay']}. " + PLANS[department]
                + " Before quoting, verify availability, workload, fees and payment milestones.")
        db.execute("INSERT INTO hq_scopes VALUES(?,?,?,?)",(row["id"],department,plan,stamp))
        count += 1
    return count


PLANS = {
    "Research":"Define the question and time period. Build a source table with dates, evidence and gaps. Cross-check conclusions.",
    "Copy desk":"Request the audience and brand guide. Draft two openings and a call to action. Check claims against sources.",
    "Marketing":"Confirm market and target pages. Group keywords by intent. Map each group to a page and measurement goal.",
    "Web":"Request the page list and supported devices. Prototype one flow. Verify forms, keyboard access and mobile layout.",
    "Design":"Confirm brand assets and usage rights. Agree on dimensions. Submit two concepts and verify export files.",
    "Operations":"Request a redacted sample. Define field formats. Return a validated table with duplicate and exception counts.",
    "Video":"Verify source rights. Prepare a timecoded cut list. Review captions and export specifications.",
}


def main():
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as folder:
        db = sqlite3.connect(str(Path(folder)/"shift.db"))
        db.row_factory = sqlite3.Row
        db.executescript(opportunities.SCHEMA)
        if os.environ.get("HQ_HOURLY") == "1":
            opportunities.SOURCES.pop("Remotive",None)
        opportunities.scan(lambda:db)
        count = db.execute("SELECT COUNT(*) FROM hq_scopes").fetchone()[0]
        checks = list(db.execute("SELECT * FROM hq_checks"))
        for check in checks:
            print(check["provider"], check["error"] or f"{check['matches']} matches")
        print(count,"internal scopes prepared")
        report = "-".join(c["provider"] + "-" + ("offline" if c["error"] else str(c["matches"])) for c in checks)
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"],"a") as output:
                print(f"report={report}-scopes-{count}",file=output)
        # Save only public Freelancer references and locally generated planning steps.
        rows = db.execute("""SELECT url,department,plan FROM hq_scopes JOIN hq_leads
            ON lead=id WHERE provider='Freelancer' ORDER BY score DESC""")
        public = [dict(r) for r in rows]
        Path("public-scopes.json").write_text(json.dumps(public,indent=2))
        if os.getenv("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as summary:
                print(f"### {count} scopes prepared for review", file=summary)
                print(report, file=summary)
                for item in public:
                    print(f'- [{item["department"]}]({item["url"]})',file=summary)
        if not any(not c["error"] for c in checks):
            raise SystemExit("All feeds unavailable")


if __name__ == "__main__":
    main()
