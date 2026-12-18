"""Read-only health check for an owner-authorized YouTube channel."""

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
        client_id, client_secret, refresh_token = (os.environ.get(name, "") for name in SECRET_NAMES)
        if not (secured and client_id and client_secret and refresh_token):
            return self.status(secured)
        with self._lock:
            timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self._last = self._check(client_id, client_secret, refresh_token, timestamp)
            return self._last

    def _check(self, client_id, client_secret, refresh_token, timestamp):
        token_request = Request(TOKEN_ENDPOINT, data=urlencode({
            "client_id": client_id, "client_secret": client_secret,
            "refresh_token": refresh_token, "grant_type": "refresh_token",
        }).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            token = request_json(token_request).get("access_token")
            if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
                raise ValueError("Invalid access token response")
            query = urlencode({"part": "id", "mine": "true", "maxResults": 2, "fields": "nextPageToken,items(id)"})
            channels = request_json(Request(f"{CHANNEL_ENDPOINT}?{query}", headers={"Authorization": f"Bearer {token}"}))
            items = channels.get("items")
            if not isinstance(items, list) or len(items) != 1 or channels.get("nextPageToken"):
                return link_status("error", "Authorize the Google account for exactly one intended YouTube channel.", timestamp)
            channel_id = items[0].get("id") if isinstance(items[0], dict) else None
            if not isinstance(channel_id, str) or not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", channel_id):
                raise ValueError("Invalid channel ID")
            return link_status("connected", "Channel identity verified for read-only access.", timestamp, channel_id)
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
