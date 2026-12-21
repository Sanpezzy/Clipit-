from pathlib import Path
import unittest
from unittest.mock import patch

import midnight
import story_engine


class MidnightTests(unittest.TestCase):
    def test_film(self):
        shots = story_engine.plan((midnight.SCENE / "story.txt").read_text())
        self.assertEqual(len(shots), 12)
        self.assertTrue(all(s["style"] == "midnight" for s in shots))
        self.assertEqual(shots[5]["actors"], [])
        self.assertEqual(shots[8]["actors"], ["rabbit", "ghost"])
        self.assertEqual(shots[9]["action"], "run")
        self.assertNotIn("[", story_engine.spoken(shots))

    def test_invalid_shots(self):
        for cue in ("fox", "sky", "dance", "star"):
            with self.assertRaisesRegex(ValueError, "Shot 2"):
                story_engine.plan(f"[midnight rabbit] Hello.\n[{cue}] What?\nNo.\nYes.")

    def test_timeline_routes_only_opt_in(self):
        shots = story_engine.plan("[midnight rabbit] One. Two. Three. Four.")
        with patch("midnight.render") as render, patch("story_engine.subprocess.run"):
            story_engine.encode(shots,[0,12,24,36,48],Path("voice.wav"),Path("film.mp4"),"ffmpeg")
            self.assertEqual(render.call_args.args[1], [0,15,30,45,60])
        self.assertNotIn("style", story_engine.plan("One. Two. Three. Four.")[0])

    def test_missing_runtime(self):
        with patch("midnight.shutil.which",return_value=None):
            with self.assertRaisesRegex(ValueError,"Chromium"):
                midnight.render([],[],None,None,"ffmpeg")

    def test_speech_drives_animation(self):
        import tempfile
        import wave
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp)/"voice.wav"
            with wave.open(str(wav), "wb") as out:
                out.setparams((1,2,180,0,"NONE",""))
                out.writeframes(bytes(10800)+b"\x00\x20"*5400)
            plan=midnight.timeline_data([{},{}],[0,30,60],wav)
            self.assertEqual(plan[0]["voice"][50],0)
            self.assertEqual(plan[1]["voice"][50],1)
            self.assertEqual(sum(len(s["voice"]) for s in plan),1080)

    def test_dashboard_script_matches_render(self):
        import json
        import re
        src=(midnight.SCENE.parent/"web"/"app.js").read_text()
        script=json.loads(re.search(r'fields.script.value=("\[midnight .*");',src)[1])
        self.assertEqual(script,(midnight.SCENE/"story.txt").read_text().strip())

    def test_reveal_caption(self):
        from editing import phrase_groups
        words = [{"text":w} for w in "The thing whispered, I was never asleep.".split()]
        self.assertEqual(list(phrase_groups(words)),[words[:3],words[3:]])
