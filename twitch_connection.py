"""Private-preview, identity-only Twitch OAuth. Tokens never leave server memory."""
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
CALLBACK = "/api/connections/twitch/callback"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def request_json(endpoint, data=None, token=None):
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if token is not None:
        headers["Authorization"] = "OAuth " + token
    req = Request(BASE + endpoint, data=urlencode(data).encode() if data is not None else None, headers=headers)
    with build_opener(NoRedirect()).open(req, timeout=8) as response:
        raw = response.read(65537)
    if len(raw) > 65536:
        raise ValueError("Unexpected Twitch response")
    if endpoint == "revoke":
        return {}
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Unexpected Twitch response")
    return value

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
                if validated.get("client_id") != client or not validated.get("user_id") or str(validated.get("login","")).lower() != flow[2]:
                    self.revoke(token, client)
                    self.last = status("wrong_account", "The authorized account did not match the username you entered. Switch accounts on Twitch and try again.")
                    return False
                self.access, self.login, self.checked = token, flow[2], time.monotonic()
                self.last = status("connected", "Verified by Twitch. Identity only; no publishing or discovery rights granted. Reconnect after preview restart.", self.login)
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
                if not config or valid.get("client_id") != config[0] or valid.get("login","").lower() != self.login or not valid.get("user_id"):
                    raise ValueError("Invalid account")
                self.checked = time.monotonic()
            except (HTTPError, URLError, OSError, ValueError, TypeError):
                self.access = self.login = None
                self.last = status("not_connected", "Twitch session is no longer verified. Reconnect.")
    def disconnect(self):
        with self.lock:
            config = settings()
            revoked = not self.access or bool(config and self.revoke(self.access, config[0]))
            self.access = self.login = self.flow = None
            self.last = status("not_connected","Disconnected." if revoked else "Local session cleared; remove CLIPIT on Twitch Connections to revoke access.")
            return revoked
    def monitor(self):
        while True:
            time.sleep(1800)
            self.check()
