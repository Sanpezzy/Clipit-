import unittest
import json
from unittest.mock import patch
import director
import story_engine


class DirectorTests(unittest.TestCase):
    def test_authored_and_auto(self):
        script=(director.CINEMA/'lift.txt').read_text()
        art=story_engine.plan(script)
        auto=story_engine.plan(script.replace('[lift]','[ai]'))
        self.assertEqual(story_engine.spoken(auto),story_engine.spoken(art))
        self.assertEqual(len(auto),11)
        self.assertNotIn('art',auto[0])
        self.assertEqual(art[0]['art'],'lift')
        with self.assertRaises(ValueError):
            story_engine.plan(script+" Edited.")

    def test_model_controls_design(self):
        shots=story_engine.plan("[ai] A jellyfish detective woke. It found a clue. A broken lock. Someone was inside.")
        plan=dict(lead=dict(name='Bell'),second=dict(name='Key'),A=dict(place='Ice vault'),
                  beats=[dict(actor='both',motion='turn',place='A',feeling='fear')]*4)
        with patch('director.generate',return_value=json.dumps(plan)),patch('director.Path.is_file',return_value=True):
            director.design(shots)
        self.assertEqual(shots[2]['actors'],['Bell','Key'])
        self.assertEqual(shots[3]['setting'],'Ice vault')

    def test_bad_output(self):
        with patch('director.generate',return_value='{}'),patch('director.Path.is_file',return_value=True):
            with self.assertRaises(ValueError):
                director.design([dict(text="No instructions")])
