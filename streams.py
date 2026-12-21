"""Resolve public platform links only. Signed media URLs stay out of the database."""
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import parse_qs, urlsplit

RUNTIME = Path(__file__).resolve().parent / '.runtime'


def canonical(url):
    p = urlsplit(url)
    host = p.hostname
    if host not in {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be',
                    'twitch.tv', 'www.twitch.tv', 'm.twitch.tv', 'clips.twitch.tv'}:
        return None
    if p.scheme != 'https' or p.username is not None or p.port not in (None, 443):
        raise ValueError('Use a public HTTPS video link.')
    path = p.path.rstrip('/')
    if host.endswith('twitch.tv'):
        if host == 'clips.twitch.tv':
            if re.fullmatch(r'/[a-zA-Z0-9_-]+', path):
                return 'https://clips.twitch.tv' + path
        elif re.fullmatch(r'/(?:videos/[0-9]+|[a-zA-Z0-9_]{1,25}(?:/clip/[a-zA-Z0-9_-]+)?)', path):
            return 'https://www.twitch.tv' + path
        raise ValueError('Paste a Twitch channel, clip or video URL.')
    if host == 'youtu.be':
        video = path[1:]
    elif path == '/watch':
        video = parse_qs(p.query).get('v', [''])[0]
    else:
        match = re.fullmatch(r'/(?:shorts|live|embed)/([^/]+)', path)
        video = match[1] if match else ''
    if not re.fullmatch('[A-Za-z0-9_-]{11}', video):
        raise ValueError('Paste a YouTube video or live broadcast link.')
    return 'https://www.youtube.com/watch?v=' + video


def resolve(link):
    cmd = [sys.executable, '-E', '-s', '-m', 'yt_dlp', '--ignore-config',
           '--js-runtimes', 'node', '--no-plugin-dirs', '--no-playlist', '--no-cache-dir', '--no-remote-components',
           '--socket-timeout', '12', '--retries', '1', '--extractor-retries', '1',
           '-J', '-f', 'best[ext=mp4][height<=720]/bestvideo[ext=mp4][height<=720]+bestaudio[ext=m4a]/best[ext=mp4]', '--', link]
    try:
        result = subprocess.run(cmd, cwd=RUNTIME, capture_output=True, timeout=60)
        if result.returncode:
            if b'403' in result.stderr:
                raise ValueError('Network or platform denied access (403). Upload an authorized recording.')
            if b'offline' in result.stderr.lower():
                raise ValueError('Channel is offline. Try a recorded video link.')
            raise ValueError('Cannot resolve this broadcast. Check it is public and yt-dlp is installed, or upload an MP4.')
        info = json.loads(result.stdout)
        domains = ('.googlevideo.com',) if urlsplit(link).hostname == 'www.youtube.com' else (
            '.ttvnw.net', '.twitch.tv', '.twitchcdn.net', '.cloudfront.net')
        urls = []
        for fmt in info.get('requested_formats') or [info]:
            url = fmt['url']
            p = urlsplit(url)
            if (p.scheme != 'https' or p.username is not None or p.port not in (443, None)
                    or not re.fullmatch('[a-z0-9.-]+', p.hostname or '') or not p.hostname.endswith(domains)
                    or fmt.get('protocol') not in ('https', 'm3u8', 'm3u8_native')):
                raise ValueError('Unsupported media endpoint. Upload an authorized MP4.')
            urls.append(url)
        return urls, bool(info.get('is_live'))
    except (OSError, subprocess.TimeoutExpired, KeyError, json.JSONDecodeError) as exc:
        raise ValueError('Platform lookup failed. Check yt-dlp and network access.') from exc


def capture(link, target, limit):
    urls, live = resolve(link)
    cmd = ['ffmpeg', '-nostdin', '-v', 'error']
    for url in urls:
        cmd += ['-protocol_whitelist', 'https,tls,tcp,crypto', '-tls_verify', '1',
                '-rw_timeout', '20000000', '-i', url]
    cmd += ['-map', '0:v:0', '-map', f'{len(urls)-1}:a:0', '-c', 'copy', '-fs', str(limit)]
    if live:
        cmd += ['-t', '300']
    try:
        subprocess.run(cmd + [str(target)], timeout=420, check=True, stderr=subprocess.DEVNULL)
        if target.stat().st_size >= limit:
            raise ValueError('Recording reached 500 MB. Use a shorter video.')
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError('Stream capture failed or timed out. Try a shorter public video or upload an MP4.') from exc
