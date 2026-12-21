import json
from pathlib import Path
import re
import unittest

import story_engine

ROOT = Path(__file__).resolve().parents[1]


class WorldTests(unittest.TestCase):
    def test_ferry_continuity(self):
        script = (ROOT/"cinema/ferry.txt").read_text().strip()
        app = (ROOT/"web/app.js").read_text()
        self.assertEqual(json.loads(re.search(r'fields.script.value = ("\[world\].*");', app)[1]), script)
        shots = story_engine.plan(script)
        self.assertEqual(len(shots),11)
        self.assertEqual(len({s["setting"] for s in shots}),5)
        self.assertEqual(shots[3]["actors"],["lead","ferryman"])
        self.assertEqual(shots[4]["action"],"sacrifice")
        self.assertEqual(shots[5]["cast"]["scarf"],0x137cea)
        self.assertEqual(shots[-1]["setting"],"house")
        self.assertEqual(shots[-1]["actors"],["ghost"])
        self.assertEqual(story_engine.spoken(shots),script[8:])

    def test_other_story(self):
        shots=story_engine.plan("[world] A fox named Lark ran through snowy pines in a purple coat.\n"
            "A bear named Bo stood on the shore in a green scarf.\n"
            "Bo asked for help.\nLark and Bo played ball in the kitchen.")
        self.assertTrue(shots[0]["trees"])
        self.assertTrue(shots[1]["snow"])
        self.assertEqual(shots[0]["cast"],dict(lead="fox",companion="bear",coat=0x8837ca,scarf=0x15a685))
        self.assertEqual(shots[2]["actors"],["companion"])
        self.assertEqual(shots[-1]["actors"],["lead","companion"])
        self.assertEqual(shots[-1]["setting"],"kitchen")

    def test_empty(self):
        with self.assertRaises(ValueError):
            story_engine.plan("[world]\nOne.\nTwo.\nThree.")

    def test_dialogue_boundary(self):
        import editing
        words = [{"text":w} for w in 'your voice.” I leaned'.split()]
        self.assertEqual(list(editing.phrase_groups(words)), [words[:2],words[2:]])
