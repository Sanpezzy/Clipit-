"""Twitch OAuth and read-only discovery for the verified broadcaster."""
import hmac
import json
import os
import re
import secrets
import time
from threading import RLock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler

BASE = "https://id.twitch.tv/oauth2/"
VIDEOS_ENDPOINT = "https://api.twitch.tv/helix/videos"
RECENT_VIDEO_LIMIT = 12
CALLBACK = "/api/connections/twitch/callback"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def read_json(req, *, empty=False):
    with build_opener(NoRedirect()).open(req, timeout=8) as response:
        raw = response.read(65537)
    if len(raw) > 65536:
        raise ValueError("Unexpected Twitch response")
    if empty:
        return {}
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Unexpected Twitch response")
    return value

def request_json(endpoint, data=None, token=None):
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if token is not None:
        headers["Authorization"] = "OAuth " + token
    req = Request(BASE + endpoint, data=urlencode(data).encode() if data is not None else None, headers=headers)
    return read_json(req, empty=endpoint == "revoke")

def recent_broadcasts(client, token, user_id):
    query = urlencode({"user_id": user_id, "first": RECENT_VIDEO_LIMIT, "type": "archive", "sort": "time"})
    req = Request(f"{VIDEOS_ENDPOINT}?{query}", headers={
        "Accept": "application/json", "Client-Id": client, "Authorization": "Bearer " + token,
    })
    rows = read_json(req).get("data")
    if not isinstance(rows, list):
        raise ValueError("Unexpected Twitch video response")
    videos = {}
    for row in rows[:RECENT_VIDEO_LIMIT]:
        if not isinstance(row, dict) or row.get("user_id") != user_id or row.get("type") != "archive" or row.get("viewable") != "public":
            continue
        video_id, title = row.get("id"), row.get("title")
        if not isinstance(video_id, str) or not re.fullmatch(r"[0-9]{1,25}", video_id) or not isinstance(title, str) or not title.strip():
            continue
        published_at = row.get("published_at")
        videos.setdefault(video_id, {
            "title": title.strip()[:500],
            "url": f"https://www.twitch.tv/videos/{video_id}",
            "published_at": published_at[:64] if isinstance(published_at, str) else "",
            "rights_status": "review_required",
        })
    return list(videos.values())

def settings():
    client = os.environ.get("CLIPIT_TWITCH_CLIENT_ID", "")
    secret = os.environ.get("CLIPIT_TWITCH_CLIENT_SECRET", "")
    redirect = os.environ.get("CLIPIT_TWITCH_REDIRECT_URI", "")
    try:
        parsed = urlparse(redirect)
        valid = parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password and parsed.path == CALLBACK and not parsed.query and not parsed.fragment
    except ValueError:
        valid = False
    return (client, secret, redirect) if client and secret and valid else None

def status(code, detail, login=None):
    return {"status": code, "detail": detail, "login": login}

class TwitchConnection:
    def __init__(self):
        self.lock = RLock()
        self.flow = None
        self.access = None
        self.login = None
        self.user_id = None
        self.checked = 0
        self.last = status("not_connected", "Connect the intended Twitch username to verify ownership.")
    def view(self, secured):
        if not secured or not settings():
            return {**status("not_configured", "Enable private login and add Twitch client credentials and HTTPS callback in your host settings."), "configured": False}
        with self.lock:
            if self.access and time.monotonic() - self.checked >= 1800:
                self.check()
            return {**self.last, "configured": True}
    def begin(self, expected):
        config = settings()
        if not config:
            raise ValueError("Twitch credentials and HTTPS callback are not configured")
        if not isinstance(expected, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", expected.strip()):
            raise ValueError("Enter the exact Twitch username to connect.")
        with self.lock:
            if self.access:
                raise ValueError("Disconnect the existing account first.")
            client, _, redirect = config
            state, proof = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            self.flow = (state, proof, expected.strip().lower(), time.monotonic() + 600, config)
            self.last = status("pending", "Waiting for authorization.")
            url = BASE + "authorize?" + urlencode({"client_id":client,"redirect_uri":redirect,"response_type":"code","scope":"","state":state,"force_verify":"true"})
            return url, proof
    def complete(self, state, proof, code):
        with self.lock:
            flow = self.flow
            if not flow or not re.fullmatch(r"[A-Za-z0-9_-]{43}",state) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",proof) or not hmac.compare_digest(flow[0], state) or not hmac.compare_digest(flow[1], proof):
                return False
            self.flow = None
            if time.monotonic() > flow[3] or settings() != flow[4] or not code:
                self.last = status("not_connected", "Authorization was cancelled or expired. Try again.")
                return False
            client, secret, redirect = flow[4]
            token = None
            try:
                token = request_json("token", {"client_id":client,"client_secret":secret,"code":code,"grant_type":"authorization_code","redirect_uri":redirect}).get("access_token")
                if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
                    raise ValueError("Unexpected token")
                validated = request_json("validate", token=token)
                user_id = validated.get("user_id")
                if validated.get("client_id") != client or not isinstance(user_id, str) or not re.fullmatch(r"[0-9]{1,25}", user_id) or str(validated.get("login","")).lower() != flow[2]:
                    self.revoke(token, client)
                    self.last = status("wrong_account", "The authorized account did not match the username you entered. Switch accounts on Twitch and try again.")
                    return False
                self.access, self.login, self.user_id, self.checked = token, flow[2], user_id, time.monotonic()
                self.last = status("connected", "Verified by Twitch. Public broadcast metadata is available in Discover. Reconnect after preview restart.", self.login)
                return True
            except (HTTPError, URLError, OSError, ValueError, TypeError):
                if token:
                    self.revoke(token, client)
                self.last = status("error", "Twitch authorization could not be verified. Check settings and try again.")
                return False
    def revoke(self, token, client):
        try:
            request_json("revoke", {"client_id":client, "token":token})
            return True
        except (HTTPError, URLError, OSError, ValueError, TypeError):
            return False
    def check(self):
        with self.lock:
            if not self.access:
                return
            config = settings()
            try:
                valid = request_json("validate", token=self.access)
                if not config or valid.get("client_id") != config[0] or str(valid.get("login", "")).lower() != self.login or valid.get("user_id") != self.user_id:
                    raise ValueError("Invalid account")
                self.checked = time.monotonic()
            except (HTTPError, URLError, OSError, ValueError, TypeError):
                self.access = self.login = self.user_id = None
                self.last = status("not_connected", "Twitch session is no longer verified. Reconnect.")
    def videos(self, secured):
        with self.lock:
            connection = self.view(secured)
            config = settings()
            if connection["status"] != "connected" or not config:
                return {**connection, "videos": []}
            token, user_id = self.access, self.user_id
        try:
            videos = recent_broadcasts(config[0], token, user_id)
        except HTTPError as error:
            if error.code == 401:
                with self.lock:
                    if self.access == token:
                        self.access = self.login = self.user_id = None
                        self.last = status("not_connected", "Your Twitch session expired. Reconnect in Connections.")
                return {**self.view(secured), "videos": []}
            message = "Twitch is rate limiting requests. Try again shortly." if error.code == 429 else "Twitch could not return broadcasts. Try again later."
            return {**status("error", message), "videos": []}
        except (URLError, OSError, ValueError, TypeError):
            return {**status("error", "Twitch could not return broadcasts. Try again later."), "videos": []}
        with self.lock:
            if self.access != token or self.user_id != user_id:
                return {**self.view(secured), "videos": []}
            return {**connection, "videos": videos}
    def disconnect(self):
        with self.lock:
            config = settings()
            revoked = not self.access or bool(config and self.revoke(self.access, config[0]))
            self.access = self.login = self.user_id = self.flow = None
            self.last = status("not_connected","Disconnected." if revoked else "Local session cleared; remove CLIPIT on Twitch Connections to revoke access.")
            return revoked
    def monitor(self):
        while True:
            time.sleep(1800)
            self.check()
