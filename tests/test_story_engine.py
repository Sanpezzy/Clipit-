from pathlib import Path
import json
import re
import subprocess
import tempfile
import unittest
import shutil
import story_engine as engine


class StoryTests(unittest.TestCase):
    def test_directions_and_continuity(self):
        cast = {}
        script = """A robot named Sol stood by the lake.
A fox named Bea waved.
Sol and Bea ran toward the city.
[sky rabbit jump happy heart] Suddenly, a new friend appeared!"""
        shots = engine.plan(script, cast)
        self.assertEqual(shots[1]["setting"],"beach")
        self.assertEqual(shots[2]["actors"],["robot","fox"])
        self.assertEqual(shots[2]["action"],"run")
        self.assertEqual(shots[3]["actors"],["rabbit"])
        self.assertEqual(shots[3]["prop"],"heart")
        self.assertNotIn("[",engine.spoken(shots))
        sequel = engine.plan("Bea ran. Sol smiled. He danced. She waved.",cast)
        self.assertEqual(sequel[0]["actors"],["fox"])
        self.assertEqual(sequel[1]["actors"],["robot"])

    def test_bad_directions(self):
        for script in ("Too short.", "One. Two. Three. [unknown] Oops.", "a\nb\nc\n[fox]"):
            with self.assertRaises(ValueError):
                engine.plan(script)

    def test_dashboard_example(self):
        src = (Path(__file__).parents[1]/"web"/"app.js").read_text()
        example = json.loads(re.search(r'"Story 3D": (".*"),',src)[1])
        shots=engine.plan(example)
        self.assertGreaterEqual(len(set(s['setting'] for s in shots)),5)
        self.assertEqual(shots[-1]['actors'],['fox','rabbit'])

    @unittest.skipUnless(shutil.which('g++'),'3D compiler unavailable')
    def test_render_motion(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            binary=root/'stage'
            subprocess.run(['g++','-O2','-std=c++17',str(Path(__file__).parents[1]/'story3d.cpp'),'-o',str(binary)],check=True)
            timeline=root/'shots'
            timeline.write_text('2 0 0 -1 2 2 1 0\n3 2 3 1 3 1 2 0\n')
            # A truncated timeline returns 4 after writing its three frames.
            run=subprocess.run([str(binary),str(timeline)],capture_output=True,timeout=30)
            self.assertEqual(run.returncode,4)
            size=540*960*3
            self.assertEqual(len(run.stdout),size*3)
            self.assertNotEqual(run.stdout[:size],run.stdout[size:2*size])
            self.assertNotEqual(run.stdout[:size],run.stdout[2*size:])
