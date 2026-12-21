"""Optional server-side transport for explicitly armed publishing requests."""
import json
import seo
import direct_post
import os
from pathlib import Path
from uuid import uuid4
from urllib.request import Request, build_opener, HTTPRedirectHandler

CHANNELS = ("YouTube", "TikTok", "Instagram", "Facebook")
ENDPOINT = "https://api.upload-post.com/api/upload"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def destination(platform):
    """Bind each approval to the selected profile and Facebook Page."""
    if platform in os.getenv("CLIPIT_DIRECT_PLATFORMS","").split(","):
        if os.getenv("CLIPIT_LIVE_POSTS")=="1" and len(os.getenv("CLIPIT_AUTH_TOKEN",""))>=32:
            return direct_post.configured(platform)
        return None
    profile = os.getenv("CLIPIT_POST_PROFILE", "").strip()
    page = os.getenv("CLIPIT_FACEBOOK_PAGE_ID", "").strip() if platform == "Facebook" else ""
    if (platform not in CHANNELS or not profile or (platform == "Facebook" and not page)
            or not os.getenv("CLIPIT_POST_API_KEY") or os.getenv("CLIPIT_LIVE_POSTS") != "1"
            or len(os.getenv("CLIPIT_AUTH_TOKEN", "")) < 32):
        return None
    return {"profile": profile, "page": page}


def send(clip, platform, target, key):
    """Stream a single file. Never automatically retry an ambiguous upload."""
    if "native" in target:
        if destination(platform)!=target:
            raise ValueError("Destination changed.")
        receipt=direct_post.send(clip,platform,target["native"])
        if not receipt:
            raise ValueError("No platform receipt.")
        return str(receipt)[:120]
    params = {
        "YouTube": {"privacyStatus": "public"},
        "TikTok": {"privacy_level": "PUBLIC_TO_EVERYONE"},
        "Instagram": {"media_type": "REELS"},
        "Facebook": {"facebook_media_type": "REELS", "facebook_page_id": target["page"]},
    }
    name = platform.lower()
    title,description,caption,tags=seo.package(clip)
    if platform=="YouTube" and description:
        params[platform]["youtube_description"]=description
    fields = {"user": target["profile"], "title": title if platform=="YouTube" else caption, "platform[]": name,
              "async_upload": "false", **params[platform]}
    boundary = uuid4().hex
    prefix = "".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
                     for k, v in fields.items())
    prefix += f'--{boundary}\r\nContent-Disposition: form-data; name="video"; filename="clip.mp4"\r\nContent-Type: video/mp4\r\n\r\n'
    start, end = prefix.encode(), f"\r\n--{boundary}--\r\n".encode()
    path = Path(clip["output_path"])
    with path.open("rb") as media:
        def chunks():
            yield start
            yield from iter(lambda: media.read(256 * 1024), b"")
            yield end
        request = Request(ENDPOINT, method="POST", data=chunks(), headers={
            "Content-Type": "multipart/form-data; boundary=" + boundary,
            "Content-Length": str(len(start) + os.fstat(media.fileno()).st_size + len(end)),
            "Authorization": "Apikey " + os.environ["CLIPIT_POST_API_KEY"],
            "Idempotency-Key": key,
        })
        with build_opener(NoRedirect()).open(request, timeout=600) as response:
            body = json.loads(response.read(1024 * 1024))
    result = body.get("results", {}).get(name, {})
    if result.get("success") is not True or body.get("success") is False:
        raise ValueError("Unconfirmed provider response")
    # A provider receipt alone does not establish publication or earnings.
    return str(result.get("post_id") or body.get("request_id") or "")[:120]
