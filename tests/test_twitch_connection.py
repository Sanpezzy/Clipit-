import unittest
from urllib.error import HTTPError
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

    @patch("twitch_connection.read_json")
    @patch("twitch_connection.request_json")
    def test_recent_broadcasts_are_limited_to_public_archives_of_verified_account(self, oauth, helix):
        state, proof = self.begin()
        oauth.side_effect = [{"access_token": "test-token"}, {"client_id": "id", "user_id": "42", "login": "correct_user"}]
        self.assertTrue(self.conn.complete(state, proof, "code"))
        video = {"id": "99", "user_id": "42", "viewable": "public", "type": "archive",
                 "title": "My stream", "published_at": "2026-12-18T10:00:00Z", "url": "https://example.test"}
        helix.return_value = {"data": [
            video, video, {**video, "id": "100", "user_id": "43"},
            {**video, "id": "101", "viewable": "private"},
            {**video, "id": "102", "type": "highlight"},
        ]}
        result = self.conn.videos(True)
        self.assertEqual(result["status"], "connected")
        self.assertEqual(result["videos"], [{
            "title": "My stream", "published_at": "2026-12-18T10:00:00Z",
            "url": "https://www.twitch.tv/videos/99", "rights_status": "review_required",
        }])
        self.assertNotIn("test-token", str(result))
        request = helix.call_args.args[0]
        self.assertEqual(urlparse(request.full_url).netloc, "api.twitch.tv")
        self.assertEqual(parse_qs(urlparse(request.full_url).query), {
            "user_id": ["42"], "first": ["12"], "type": ["archive"], "sort": ["time"],
        })
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(request.get_header("Client-id"), "id")

    @patch("twitch_connection.recent_broadcasts")
    @patch("twitch_connection.request_json")
    def test_recent_broadcasts_require_verified_session_and_clear_rejected_token(self, oauth, helix):
        self.assertEqual(self.conn.videos(True)["status"], "not_connected")
        self.assertEqual(self.conn.videos(False)["status"], "not_configured")
        helix.assert_not_called()
        state, proof = self.begin()
        oauth.side_effect = [{"access_token": "test-token"}, {"client_id": "id", "user_id": "42", "login": "correct_user"}]
        self.assertTrue(self.conn.complete(state, proof, "code"))
        helix.side_effect = HTTPError("https://api.twitch.tv/helix/videos", 401, "Unauthorized", {}, None)
        result = self.conn.videos(True)
        self.assertEqual(result["status"], "not_connected")
        self.assertEqual(result["videos"], [])
        self.assertIsNone(self.conn.access)
