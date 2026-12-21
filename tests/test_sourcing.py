import unittest
import sourcing


class StackTests(unittest.TestCase):
    def test_duration_and_overlap(self):
        moments=[dict(seconds=i*30+10,score=.9) for i in range(30)]
        segments=[dict(start=i,end=i+.5,text=f"token{i}") for i in range(900)]
        moments.append(dict(seconds=20,score=.4))
        for length in (30,120,900):
            cuts=sourcing.rank([m for m in moments if m['seconds']<length],segments,length)
            self.assertEqual(len(cuts),length//30)
            for i,cut in enumerate(cuts):
                for other in cuts[:i]:
                    self.assertTrue(cut[1]>=other[2] or cut[2]<=other[1])

    def test_repeat_story(self):
        story="A young woman stood at the edge of the sea and waved."
        self.assertTrue(sourcing.similar(story,story.upper().replace("SEA","LAKE")))
        self.assertFalse(sourcing.similar(story,"Yesterday I discovered a hidden room under my stairs."))

    def test_private_link_blocked(self):
        with self.assertRaises(ValueError):
            sourcing.download("https://127.0.0.1/clip.mp4",None,1000)
