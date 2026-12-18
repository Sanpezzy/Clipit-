import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
from twitch_connection import TwitchConnection, CALLBACK
import os

class TwitchTest(unittest.TestCase):
    def setUp(self):
        self.conn = TwitchConnection()
        self.env = patch.dict(os.environ, {"CLIPIT_TWITCH_CLIENT_ID":"id", "CLIPIT_TWITCH_CLIENT_SECRET":"secret",
                         "CLIPIT_TWITCH_REDIRECT_URI":"https://example.test"+CALLBACK})
        self.env.start()
        self.addCleanup(self.env.stop)

    def begin(self, login="correct_user"):
        url, proof = self.conn.begin(login)
        q = parse_qs(urlparse(url).query, keep_blank_values=True)
        self.assertEqual(q["force_verify"], ["true"])
        self.assertEqual(q["scope"], [""])
        self.assertNotIn("secret", url)
        return q["state"][0], proof

    @patch("twitch_connection.request_json")
    def test_correct_identity_requires_state_and_cookie(self, req):
        state, proof = self.begin()
        self.assertFalse(self.conn.complete(state, "bad-proof","code"))
        req.assert_not_called()
        req.side_effect=[{"access_token":"test-token"},{"client_id":"id","user_id":"42","login":"correct_user"}]
        self.assertTrue(self.conn.complete(state,proof,"code"))
        self.assertEqual(self.conn.view(True)["login"],"correct_user")
        self.assertNotIn("test-token",str(self.conn.view(True)))
        self.assertFalse(self.conn.complete(state,proof,"code"))

    @patch("twitch_connection.request_json")
    def test_wrong_account_revoked(self, req):
        state, proof = self.begin()
        req.side_effect=[{"access_token":"test-token"},{"client_id":"id","user_id":"42","login":"wrong_user"},{}]
        self.assertFalse(self.conn.complete(state,proof,"code"))
        self.assertEqual(self.conn.view(True)["status"],"wrong_account")
        self.assertIsNone(self.conn.access)
        self.assertEqual(req.call_args.args[0],"revoke")

    @patch("twitch_connection.request_json")
    def test_disconnect_revokes(self, req):
        state, proof = self.begin()
        req.side_effect=[{"access_token":"test-token"},{"client_id":"id","user_id":"42","login":"correct_user"},{}]
        self.assertTrue(self.conn.complete(state,proof,"code"))
        self.assertTrue(self.conn.disconnect())
        self.assertEqual(self.conn.view(True)["status"],"not_connected")
        self.assertIsNone(self.conn.access)

    def test_no_secure_login_no_connection_status(self):
        self.assertFalse(self.conn.view(False)["configured"])
        with patch.dict(os.environ,{"CLIPIT_TWITCH_REDIRECT_URI":"http://example.test"+CALLBACK}):
            self.assertFalse(self.conn.view(True)["configured"])
            with self.assertRaises(ValueError): self.conn.begin("correct_user")
