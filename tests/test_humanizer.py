import unittest
import humanizer
import editing

class HumanizerTests(unittest.TestCase):
    def test_dialogue_and_tags(self):
        self.assertEqual(humanizer.polish("[fox] Sam: I am ready.\nI ran in order to get home."), "[fox] Sam: I'm ready.\nI ran to get home.")

    def test_protected(self):
        for draft in ['[lift] I ran in order to get home.', '“I am here in order to help.”', 'Look at https://example.org in order to check.']:
            self.assertEqual(humanizer.polish(draft),draft)

    def test_captions(self):
        words = [dict(text=s) for s in "Wait. I need you here.".split()]
        self.assertEqual(list(editing.phrase_groups(words)),[words[:1],words[1:]])

    def test_multiline_quote(self):
        script = '“I am listening.\nI ran in order to escape.\nI heard you.”'
        self.assertEqual(humanizer.polish(script),script)

    def test_review_matches_render(self):
        text = "Here's the thing: It is important to note that I ran in order to escape."
        edited = humanizer.polish(text)
        self.assertEqual(edited,'I ran to escape.')
        self.assertEqual(humanizer.polish(edited),edited)
