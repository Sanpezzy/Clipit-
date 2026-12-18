import io
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from youtube_connection import CHANNEL_ENDPOINT, SECRET_NAMES, TOKEN_ENDPOINT, YouTubeConnection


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
