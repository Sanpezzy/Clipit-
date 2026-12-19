from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from app import parse_feed
from media_import import copy_video, fetch_video, media_location, youtube_original_url


class MediaImportTests(TestCase):
    @patch.dict("os.environ", {
        "CLIPIT_MEDIA_IMPORT_HOSTS": "media.example.com",
        "CLIPIT_YOUTUBE_ORIGINALS_BASE_URL": "https://media.example.com/originals/",
    })
    def test_youtube_original_matches_the_feed_channel_and_video(self):
        channel = "UC" + "a" * 22
        video = "ABC123_def-"
        feed = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel}"
        entry = f"""<feed xmlns="http://www.w3.org/2005/Atom"
            xmlns:yt="http://www.youtube.com/xml/schemas/2015"><entry>
            <id>yt:video:{video}</id><yt:channelId>{channel}</yt:channelId>
            <title>Original</title><link href="http://www.youtube.com/watch?v={video}" />
            </entry></feed>"""
        item = parse_feed(entry.encode())[0]
        self.assertEqual(youtube_original_url(feed, item), f"https://media.example.com/originals/{video}.mp4")
        self.assertEqual(youtube_original_url(feed.replace("/feeds/", "/xml/feeds/"), item), f"https://media.example.com/originals/{video}.mp4")
        self.assertEqual(youtube_original_url(feed, {**item, "external_id": "different"}), "")
        self.assertEqual(youtube_original_url(feed, {**item, "youtube_channel_id": "different"}), "")
        self.assertEqual(youtube_original_url(feed.replace("www.youtube.com", "feeds.example.com"), item), "")

    def test_atom_retains_video_enclosure_and_ignores_audio_enclosure(self):
        items = parse_feed(b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Original</title>
            <link href="https://example.com/watch" />
            <link rel="enclosure" href="https://media.example.com/audio.mp3" type="audio/mpeg" />
            <link rel="enclosure" href="https://media.example.com/original.mp4" type="video/mp4" />
            </entry></feed>""")
        self.assertEqual(items[0]["url"], "https://example.com/watch")
        self.assertEqual(items[0]["media_url"], "https://media.example.com/original.mp4")

    @patch.dict("os.environ", {"CLIPIT_MEDIA_IMPORT_HOSTS": "media.example.com"})
    def test_only_direct_approved_https_storage_is_accepted(self):
        self.assertEqual(media_location("https://media.example.com/original.mp4").hostname, "media.example.com")
        for url in (
            "https://www.youtube.com/watch?v=example",
            "http://media.example.com/original.mp4",
            "https://media.example.com:444/original.mp4",
            "https://user@media.example.com/original.mp4",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                media_location(url)

    @patch.dict("os.environ", {"CLIPIT_MEDIA_IMPORT_HOSTS": "media.example.com"})
    def test_nonpublic_storage_resolution_fails_before_connection(self):
        location = media_location("https://media.example.com/original.mp4")
        records = [(2, 1, 6, "", ("127.0.0.1", 443))]
        with patch("media_import.socket.getaddrinfo", return_value=records), patch("media_import.socket.create_connection") as connect:
            with self.assertRaisesRegex(ValueError, "public addresses"):
                fetch_video(location, BytesIO(), 50)
            connect.assert_not_called()

    def test_stream_size_limit_is_checked_before_writing(self):
        target = BytesIO()
        with self.assertRaises(ValueError):
            copy_video(BytesIO(b"video"), target, 2)
        self.assertEqual(target.getvalue(), b"")
