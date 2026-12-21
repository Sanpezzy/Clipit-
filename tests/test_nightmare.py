import unittest

import nightmare


class StoryTests(unittest.TestCase):
    def test_cast_and_location_changes(self):
        shots = nightmare.plan("A ghost haunted the city.\nIt flew to the ocean.\nA man in blue raised his hand.\nA cat ran into the house.")
        self.assertEqual([(p,a) for p,a,*_ in shots], [
            ("city","ghost"),("sea","ghost"),("sea","stranger"),("house","cat")])
        self.assertEqual(shots[2][2],"#319fca")
        for shot in shots:
            self.assertNotEqual(nightmare.frame(shot,0,.1).tobytes(),nightmare.frame(shot,2,.9).tobytes())

    def test_script_bounds(self):
        for script in ("short", "line\n"*13, "one\n\nthree\nfour"):
            with self.assertRaises(ValueError):
                nightmare.plan(script)

    def test_reflection_keeps_trapped_character(self):
        shots = nightmare.plan("My sister stood in the mirror.\nShe was trapped behind the glass.\nA boy entered the bedroom.\nI raised my hand.")
        self.assertEqual(shots[-1][1], "boy")
        self.assertIn("reflection_girl", shots[-1][3])
