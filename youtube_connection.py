"""Read-only discovery for an owner-authorized YouTube channel."""

import json
import os
import re
from datetime import datetime, timezone
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


SECRET_NAMES = (
    "CLIPIT_YOUTUBE_CLIENT_ID",
    "CLIPIT_YOUTUBE_CLIENT_SECRET",
    "CLIPIT_YOUTUBE_REFRESH_TOKEN",
)
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
CHANNEL_ENDPOINT = "https://www.googleapis.com/youtube/v3/channels"
PLAYLIST_ENDPOINT = "https://www.googleapis.com/youtube/v3/playlistItems"
MAX_RECENT_UPLOADS = 12
MAX_RESPONSE = 256 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(request):
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        data = response.read(MAX_RESPONSE + 1)
    if len(data) > MAX_RESPONSE:
        raise ValueError("Unexpected response size")
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError("Unexpected response")
    return value


def link_status(status, detail, checked_at=None, channel_id=None):
    return {"platform": "YouTube", "purpose": "Source", "status": status, "detail": detail,
            "checked_at": checked_at, "channel_id": channel_id}


class YouTubeConnection:
    def __init__(self):
        self._lock = Lock()
        self._last = None

    def status(self, secured):
        if not all(os.environ.get(name) for name in SECRET_NAMES):
            return link_status("not_connected", "Add the YouTube OAuth credentials in your host's secret settings.")
        if not secured:
            return link_status("not_connected", "Enable private workspace authentication before checking YouTube.")
        with self._lock:
            return self._last or link_status("unconfirmed", "Check the connection to verify the authorized YouTube channel.")

    def check(self, secured):
        return self._lookup(secured, include_uploads=False)

    def recent_uploads(self, secured):
        return self._lookup(secured, include_uploads=True)

    def _lookup(self, secured, include_uploads):
        client_id, client_secret, refresh_token = (os.environ.get(name, "") for name in SECRET_NAMES)
        if not (secured and client_id and client_secret and refresh_token):
            status = self.status(secured)
            return {**status, "uploads": []} if include_uploads else status
        with self._lock:
            timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            result = self._check(client_id, client_secret, refresh_token, timestamp, include_uploads)
            self._last = {key: value for key, value in result.items() if key != "uploads"}
            if include_uploads:
                result.setdefault("uploads", [])
            return result

    def _check(self, client_id, client_secret, refresh_token, timestamp, include_uploads):
        token_request = Request(TOKEN_ENDPOINT, data=urlencode({
            "client_id": client_id, "client_secret": client_secret,
            "refresh_token": refresh_token, "grant_type": "refresh_token",
        }).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            token = request_json(token_request).get("access_token")
            if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
                raise ValueError("Invalid access token response")
            fields = "nextPageToken,items(id,contentDetails/relatedPlaylists/uploads)" if include_uploads else "nextPageToken,items(id)"
            query = urlencode({"part": "id,contentDetails" if include_uploads else "id",
                               "mine": "true", "maxResults": 2, "fields": fields})
            headers = {"Authorization": f"Bearer {token}"}
            channels = request_json(Request(f"{CHANNEL_ENDPOINT}?{query}", headers=headers))
            items = channels.get("items")
            if not isinstance(items, list) or len(items) != 1 or channels.get("nextPageToken"):
                return link_status("error", "Authorize the Google account for exactly one intended YouTube channel.", timestamp)
            channel = items[0]
            channel_id = channel.get("id") if isinstance(channel, dict) else None
            if not isinstance(channel_id, str) or not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", channel_id):
                raise ValueError("Invalid channel ID")
            result = link_status("connected", "Channel identity verified for read-only access.", timestamp, channel_id)
            if include_uploads:
                result["uploads"] = self._list_uploads(channel, headers)
            return result
        except HTTPError as error:
            try:
                if error.code in (400, 401):
                    payload = error.read(MAX_RESPONSE + 1)
                    try:
                        body = json.loads(payload) if len(payload) <= MAX_RESPONSE else {}
                    except (ValueError, UnicodeError):
                        body = {}
                    if isinstance(body, dict) and body.get("error") == "invalid_grant":
                        return link_status("expired", "Reauthorize CLIPIT and replace the refresh token in host secrets.", timestamp)
                if error.code == 403:
                    return link_status("error", "Check that YouTube Data API is enabled and the grant includes read access.", timestamp)
                if error.code == 429:
                    return link_status("error", "YouTube is rate limiting checks. Try again later.", timestamp)
                return link_status("error", "YouTube rejected the request. Check the OAuth client and account permission.", timestamp)
            finally:
                error.close()
        except (URLError, OSError, ValueError):
            return link_status("error", "YouTube could not be verified. Check host connectivity and try again.", timestamp)

    @staticmethod
    def _list_uploads(channel, headers):
        content = channel.get("contentDetails")
        playlists = content.get("relatedPlaylists") if isinstance(content, dict) else None
        playlist = playlists.get("uploads") if isinstance(playlists, dict) else None
        if not isinstance(playlist, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", playlist):
            raise ValueError("Invalid uploads playlist")
        query = urlencode({
            "part": "snippet,contentDetails", "playlistId": playlist,
            "maxResults": MAX_RECENT_UPLOADS,
            "fields": "items(snippet/title,contentDetails(videoId,videoPublishedAt))",
        })
        items = request_json(Request(f"{PLAYLIST_ENDPOINT}?{query}", headers=headers)).get("items", [])
        if not isinstance(items, list):
            raise ValueError("Invalid uploads response")
        uploads = []
        seen = set()
        for item in items[:MAX_RECENT_UPLOADS]:
            if not isinstance(item, dict):
                continue
            snippet, details = item.get("snippet"), item.get("contentDetails")
            if not isinstance(snippet, dict) or not isinstance(details, dict):
                continue
            title, video_id = snippet.get("title"), details.get("videoId")
            if (not isinstance(video_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id)
                    or video_id in seen or not isinstance(title, str) or not title.strip()):
                continue
            seen.add(video_id)
            published_at = details.get("videoPublishedAt")
            uploads.append({"title": title.strip()[:200], "url": f"https://www.youtube.com/watch?v={video_id}",
                            "published_at": published_at[:35] if isinstance(published_at, str) else None,
                            "rights_status": "review_required"})
        return uploads
