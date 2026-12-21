import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import publishing


class PublishingTests(unittest.TestCase):
    def test_disabled_until_explicitly_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(publishing.destination("YouTube"))
            os.environ.update(CLIPIT_LIVE_POSTS="1", CLIPIT_POST_PROFILE="test",
                              CLIPIT_POST_API_KEY="test", CLIPIT_AUTH_TOKEN="a"*32)
            self.assertIsNone(publishing.destination("Facebook"))
            self.assertIsNone(publishing.destination("X"))
            self.assertEqual(publishing.destination("Instagram")["profile"], "test")

    def test_streaming_requests_and_receipts(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, CLIPIT_POST_API_KEY="fake"), \
                patch.object(publishing, "build_opener") as opener:
            path = Path(root)/"output.mp4"
            path.write_bytes(b"synthetic video"*25000)
            clip = {"title":"Example", "output_path":str(path)}
            target = {"profile":"local-test","page":"123"}
            expected = {"YouTube":"privacyStatus","Facebook":"facebook_page_id",
                        "Instagram":"media_type","TikTok":"privacy_level"}
            for platform, field in expected.items():
                with self.subTest(platform=platform):
                    result = {"results":{platform.lower():{"success":True,"post_id":"post-1"}}}
                    # Consume the multipart stream while the upload file is open.
                    sent = []
                    def receive(request, timeout):
                        sent.append(b"".join(request.data))
                        return io.BytesIO(json.dumps(result).encode())
                    opener.return_value.open.side_effect = receive
                    self.assertEqual(publishing.send(clip,platform,target,"job"),"post-1")
                    request = opener.return_value.open.call_args.args[0]
                    self.assertEqual(request.full_url,"https://api.upload-post.com/api/upload")
                    body = sent[0]
                    self.assertEqual(len(body), int(request.get_header("Content-length")))
                    self.assertIn(path.read_bytes(),body)
                    self.assertIn(f'name="platform[]"\r\n\r\n{platform.lower()}\r\n'.encode(),body)
                    self.assertIn(f'name="{field}"'.encode(),body)
                    self.assertEqual(request.get_header("Idempotency-key"),"job")
            result = {"success": True}
            with self.assertRaises(ValueError):
                publishing.send(clip,"TikTok",target,"job")
