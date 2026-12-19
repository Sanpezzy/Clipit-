"""Download creator-provided files from configured HTTPS storage."""

import http.client
import ipaddress
import os
import socket
import ssl
import time
from urllib.parse import urlsplit


def allowed_media_hosts():
    return {host.strip().lower() for host in os.getenv("CLIPIT_MEDIA_IMPORT_HOSTS", "").split(",") if host.strip()}


def media_location(url):
    parts = urlsplit(url)
    if (
        parts.scheme != "https" or parts.port not in (None, 443) or parts.username is not None
        or parts.password is not None or parts.fragment or parts.hostname not in allowed_media_hosts()
        or not parts.path.startswith("/") or any(ord(char) <= 32 or ord(char) >= 127 for char in url)
    ):
        raise ValueError("Use a direct HTTPS video URL on an approved storage host")
    return parts


def copy_video(stream, target, limit, *, deadline=None):
    total = 0
    read = stream.read1 if deadline is not None else stream.read
    while True:
        if deadline is not None and time.monotonic() >= deadline:
            raise ValueError("Video import timed out")
        chunk = read(1024 * 1024)
        if not chunk:
            return total
        total += len(chunk)
        if total > limit:
            raise ValueError("Video exceeds 500 MB")
        target.write(chunk)


def fetch_video(location, target, limit):
    host = location.hostname
    deadline = time.monotonic() + 90
    connection = http.client.HTTPSConnection(host, timeout=10)
    try:
        resolved = socket.getaddrinfo(host, 443, family=socket.AF_INET, type=socket.SOCK_STREAM)
        addresses = [ipaddress.ip_address(entry[4][0]) for entry in resolved]
        if not addresses or any(not address.is_global or address.is_multicast for address in addresses):
            raise ValueError("Approved storage must resolve to public addresses")
        # Connect to a vetted address and authenticate TLS against the configured hostname.
        with socket.create_connection((str(addresses[0]), 443), timeout=10) as raw_socket:
            connection.sock = ssl.create_default_context().wrap_socket(raw_socket, server_hostname=host)
            path = location.path + ("?" + location.query if location.query else "")
            connection.request("GET", path, headers={"Accept": "video/*, application/octet-stream"})
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ValueError(f"Storage returned HTTP {response.status}; use a direct file link")
                declared = response.getheader("Content-Length")
                if declared is not None and (not declared.isdecimal() or not 0 < int(declared) <= limit):
                    raise ValueError("Storage reported an invalid video size")
                total = copy_video(response, target, limit, deadline=deadline)
                if declared is not None and total != int(declared):
                    raise ValueError("The video transfer ended before the complete file arrived")
                return total
    except (OSError, http.client.HTTPException) as exc:
        raise ValueError("Could not fetch the video from approved storage") from exc
    finally:
        connection.close()
