import io
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from youtube_connection import CHANNEL_ENDPOINT, MAX_RECENT_UPLOADS, PLAYLIST_ENDPOINT, SECRET_NAMES, TOKEN_ENDPOINT, YouTubeConnection


class YouTubeConnectionTests(unittest.TestCase):
    def setUp(self):
        self.config = dict(zip(SECRET_NAMES, ("client-id", "test-client-secret", "test-refresh-token")))
        self.connection = YouTubeConnection()

    def test_missing_secrets_or_workspace_auth_prevents_network(self):
        with patch.dict(os.environ, {}, clear=True), patch("youtube_connection.request_json") as request:
            self.assertEqual("not_connected", self.connection.check(True)["status"])
            with patch.dict(os.environ, self.config):
                self.assertEqual("not_connected", self.connection.check(False)["status"])
                self.assertEqual("unconfirmed", self.connection.status(True)["status"])
            request.assert_not_called()

    def test_oauth_refresh_and_owned_channel_check(self):
        channel_id = "UC" + "A" * 22
        with patch.dict(os.environ, self.config), patch("youtube_connection.request_json", side_effect=[
            {"access_token": "test-access-token"}, {"items": [{"id": channel_id}]},
        ]) as request:
            result = self.connection.check(True)
            self.assertEqual("connected", result["status"])
            self.assertEqual(channel_id, result["channel_id"])
            self.assertEqual(result, self.connection.status(True))
            self.assertNotIn("test-", str(result))
        token, channel = [call.args[0] for call in request.call_args_list]
        self.assertEqual(TOKEN_ENDPOINT, token.full_url)
        self.assertEqual(["refresh_token"], parse_qs(token.data.decode())["grant_type"])
        self.assertEqual(CHANNEL_ENDPOINT, channel.full_url.split("?")[0])
        self.assertEqual(["true"], parse_qs(urlsplit(channel.full_url).query)["mine"])
        self.assertEqual("Bearer test-access-token", channel.get_header("Authorization"))

    def test_revoked_grant_is_expired_without_provider_details(self):
        error = HTTPError(TOKEN_ENDPOINT, 400, "upstream error", {}, io.BytesIO(
            b'{"error":"invalid_grant","error_description":"do not return this"}'
        ))
        with patch.dict(os.environ, self.config), patch("youtube_connection.request_json", side_effect=error):
            result = self.connection.check(True)
            self.assertEqual("expired", result["status"])
            self.assertIsNone(result["channel_id"])
            self.assertNotIn("do not return this", str(result))

    def test_ambiguous_channel_does_not_connect(self):
        with patch.dict(os.environ, self.config), patch("youtube_connection.request_json", side_effect=[
            {"access_token": "test-access-token"}, {"items": [{"id": "UC" + "A" * 22}], "nextPageToken": "more"},
        ]):
            self.assertEqual("error", self.connection.check(True)["status"])

    def test_recent_uploads_use_only_owned_playlist_and_require_rights_review(self):
        video = {"snippet": {"title": "Owned upload"},
                 "contentDetails": {"videoId": "AAAAABBBBB1", "videoPublishedAt": "2026-12-18T00:00:00Z"}}
        channel = {"id": "UC" + "A" * 22, "contentDetails": {"relatedPlaylists": {"uploads": "UU-example"}}}
        with patch.dict(os.environ, self.config), patch("youtube_connection.request_json", side_effect=[
            {"access_token": "test-access-token"}, {"items": [channel]},
            {"items": [video, video, {"snippet": {"title": "Bad"}, "contentDetails": {"videoId": "../bad"}}]},
        ]) as request:
            result = self.connection.recent_uploads(True)
            self.assertEqual(result["status"], "connected")
            self.assertEqual(result["uploads"], [{
                "title": "Owned upload", "url": "https://www.youtube.com/watch?v=AAAAABBBBB1",
                "published_at": "2026-12-18T00:00:00Z", "rights_status": "review_required",
            }])
            self.assertNotIn("uploads", self.connection.status(True))
        playlist = request.call_args_list[-1].args[0]
        self.assertEqual(PLAYLIST_ENDPOINT, playlist.full_url.split("?")[0])
        query = parse_qs(urlsplit(playlist.full_url).query)
        self.assertEqual(query["playlistId"], ["UU-example"])
        self.assertEqual(query["maxResults"], [str(MAX_RECENT_UPLOADS)])

    def test_uploads_fail_closed_with_missing_connection_or_ambiguous_owner(self):
        with patch.dict(os.environ, self.config), patch("youtube_connection.request_json") as request:
            self.assertEqual(self.connection.recent_uploads(False)["uploads"], [])
            request.assert_not_called()
            request.side_effect = [{"access_token": "test-access-token"}, {"items": [{"id": "UC" + "A" * 22}] * 2}]
            result = self.connection.recent_uploads(True)
            self.assertEqual(result["status"], "error")
            self.assertEqual(result["uploads"], [])
            self.assertEqual(request.call_count, 2)
