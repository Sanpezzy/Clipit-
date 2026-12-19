# Clipit-
CLIPIT — AI-powered content discovery, clipping, distribution, and revenue management.

## CLIPIT LIVE

CLIPIT LIVE is a local-first operations application. It stores records in SQLite and uploaded media under `data/`. Its server uses the Python standard library, and free local FFmpeg/FFprobe binaries provide video processing. It does not call paid services.

### Run locally

Requirements: Python 3.10–3.12. Video processing uses local `ffmpeg` and `ffprobe` executables. When system packages are unavailable, the no-root `static-ffmpeg` bundle can provide them:

```sh
python3 -m pip install --user requests filelock progress "docutils==0.19" "twine==4.0.2" "readme-renderer==37.3"
python3 -m pip install --user --no-deps static-ffmpeg==3.0
python3 -c 'from static_ffmpeg.run import get_or_fetch_platform_executables_else_raise; print(get_or_fetch_platform_executables_else_raise())'
```

The first command installs the wrapper's runtime dependencies; the second avoids its unrelated package-publishing extra. The third fetches free platform binaries. Confirm both tools with `ffmpeg -version` and `ffprobe -version`. The dashboard runs a synthetic render and probe before it reports media processing as operational. Upload validation requires FFprobe and fails closed if a file cannot be decoded or has no video stream.

For free, local automatic speech captions, install the optional CPU runtime into the isolated project directory:

```sh
python3 -m pip install --target .runtime -r requirements-asr.txt
```

The multilingual tiny model downloads to `.models/` on the first rights-approved transcription task. Transcription stays on the workspace; no hosted AI or paid API is used. Without the optional package, manual captions remain available.

```sh
./scripts/start.sh
```

Port **3001** is the designated development port. The launcher checks that port before startup: it reuses a healthy CLIPIT instance, starts the server when the port is free, and exits with an error if an unhealthy or unrelated process occupies it. It never falls back to port 3000. Recovery uses the same checks and configured port:

```sh
./scripts/recover.sh
```

Set `CLIPIT_PORT` to choose another port (it takes precedence over the legacy `PORT` variable); unset values default to 3001. Both commands use the same port selection. Set `CLIPIT_HOST` to choose the bind address, or `CLIPIT_DATA_DIR` to store SQLite and uploads outside the repository. The default host is `0.0.0.0` for hosted development previews. Do not expose this development server to an untrusted network: authentication is an optional single-token gate and production deployment hardening is not implemented.

For a private preview, set `CLIPIT_AUTH_TOKEN` to a randomly generated URL-safe secret of at least 32 characters before starting the server. The dashboard then requires a token login and uses an HTTP-only, same-site session cookie; the token is never sent back by the API. Keep the token in your shell or secret manager and out of source control. Authentication is optional for local development, so an unset token leaves API routes open and the server must stay behind a trusted development proxy.

Run the automated API and full video/ASR pipeline tests after installing the optional ASR runtime above. The test generates synthetic video and uses the speech fixture in `tests/fixtures/`:

```sh
python3 -m unittest discover -s tests -v
```

### Current capabilities

- Record sources and campaigns, including a GTA 6 campaign idea. Feed discovery only runs for HTTPS RSS/Atom sources explicitly added by the operator; no sources are preloaded.
- Public metadata discovery polls up to 20 explicitly configured HTTPS RSS/Atom feeds every 30 minutes. YouTube channel RSS feeds and gaming podcast feeds can be added as RSS sources. Items are deduplicated and stored with title, URL, summary, publication date, and source provenance. Feed requests reject non-public hosts and cap responses at 2 MB. Items without an enabled automatic source and a compatible video enclosure remain metadata records. Twitch, Kick, and YouTube account/search APIs are not connected and require a separately authorized integration.
- To enable automatic clip drafts, configure private authentication, install the local ASR runtime, and set `CLIPIT_MEDIA_IMPORT_HOSTS` to exact storage hostnames and `CLIPIT_AUTO_IMPORT_SOURCE_IDS` to recorded RSS/Atom source IDs (comma-separated). Each enabled feed needs standing approved clipping rights with an HTTPS evidence URL. A supported feed supplies a stable direct HTTPS video enclosure on an approved host. CLIPIT queues up to three new originals per scan, fetches each file, finds an audio/scene highlight, makes timed captions, and renders one vertical draft for review. For a YouTube channel feed, set `CLIPIT_YOUTUBE_ORIGINALS_BASE_URL` to an approved HTTPS storage directory containing creator-supplied originals named `<YouTube video ID>.mp4`. The channel in the feed entry must match the configured channel. CLIPIT discovers uploads from YouTube and fetches the matching MP4 from this storage. If storage returns 404, Autopilot waits for the original and tries again on a later feed scan. Studio also accepts a direct authorized file URL for an approved discovery. The private Render preview disables both import modes.
- Upload MP4, MOV, MKV, WebM, and M4V media up to 500 MB. The server stores uploads locally and checks extension, file signature, decodability, and video stream presence. It extracts and persists duration, dimensions, codecs, frame rate, container, byte size, and bitrate with FFprobe.
- Uploads and source permission requests now create persistent rights records. Human approval requires a documented scope and HTTPS evidence link; expired or unapproved upload rights block moment analysis, clip creation, rendering, and approval. The evidence itself remains user supplied and is not independently validated with the rights holder.
- When token authentication is enabled, API records, rendered video, and caption tracks require a valid session or bearer token. Static application assets remain available to show the login screen.
- Once rights are approved, FFmpeg moment detection analyzes audio activity and visual scene changes. Candidate timestamps, signals, and scores are stored in SQLite for human review. They are editing suggestions, not viral predictions or automatic clip approvals. If the optional ASR runtime is installed, the same rights approval queues local multilingual Whisper transcription; timestamped draft captions are stored in SQLite for review.
- Set a detected or manual moment and create a clip window starting up to 20 seconds before it and ending at a configurable offset (12 seconds by default), bounded by source duration. Rendering runs as a persistent SQLite background job and produces a 1080×1920 H.264 MP4 with a 9:16 crop and fast-start metadata, preserving source audio as AAC when present. FFprobe verifies video and audio streams, codecs, dimensions, duration, and output size before the clip enters review.
- A clip serves timestamped WebVTT captions from the local transcript when available, or a manual caption override. The dashboard attaches the track to the video preview. Speech recognition can make mistakes, so each output stays in review until a person inspects and approves it; approval does not publish content.
- Keep a clip in review until a person approves it. Approval does not publish content.
- Prepare a local distribution record. A submitted, published, or rejected outcome is stored only after a person confirms it and provides an HTTPS evidence URL. No platform API is connected.
- Record revenue, expenses, fees, and payouts with actual or simulated classification, a status, and optional evidence. Net profit includes only evidence-backed actual revenue, expenses, and fees in recognized statuses. Pending payouts are shown separately; only verified payouts marked paid count as received. Reconciliation compares eligible campaign revenue less fees with a verified paid payout.
- Existing ledger rows are preserved by additive schema migration and marked legacy/unverified, so they do not silently enter profit totals. Simulated and unverified amounts remain visible in the ledger but are excluded from actual totals. Evidence links are user supplied and are not independently checked by CLIPIT.
- Track pending human approvals and manual tasks. A local background worker processes queued moment-detection, transcription (when installed), and rendering jobs, recovers interrupted jobs after restart, and rechecks active rights before processing. Other manual tasks are records only; there is no general scheduler, automatic creator intake, or always-on hosted service.

### Important limits

This is a runnable local development build, not a production deployment. Authentication is an optional single-token access gate, not user or role management. It has no account integrations, broad creator search, campaign marketplace discovery, general background scheduler, or confirmed platform publishing. Feed polling and the video queue run only while the host is running. Tiny-model transcripts can be inaccurate, and scene/audio activity are heuristics; both require human review. Do not upload media unless you have the rights to do so, and do not treat user-entered financial evidence or platform outcomes as independently verified by the external service. Keep real media and financial records out of public repositories.

### Private $0 test preview (not production)
The Dockerfile is a new isolated, read-only preview of the existing six-screen
application, not a production service. It requires a strong random
`CLIPIT_AUTH_TOKEN` (32+ URL-safe characters) configured in the **host's secret
settings**, never committed. It uses a throwaway SQLite database under /tmp;
all business-record writes, uploads, external publishing and background jobs
are blocked. There is no production data migration. Free hosts can sleep,
restart, or delete local data; do not use the preview for real business records.

For a Render free web service: connect this repository, choose Docker runtime
and the Free plan; set health path `/api/health/startup`. Supply the required
login token using the environment/secret settings. Render supplies PORT;
never select a paid plan or attach a paid disk for this preview.

To verify a Twitch account, register your app's *exact* HTTPS redirect URL:
`https://<your-deployed-host>/api/connections/twitch/callback` in the official
Twitch developer console and add CLIPIT_TWITCH_CLIENT_ID,
CLIPIT_TWITCH_CLIENT_SECRET and CLIPIT_TWITCH_REDIRECT_URI to the host secret
settings. In Operations, enter the expected Twitch username, select Connect
Twitch and authorize. A wrong account is rejected. This preview requests no
additional Twitch scopes and verifies only the OAuth identity; it does not
discover or publish clips. Tokens stay in process memory and are not persisted;
reconnect after a restart or token expiration. The user can disconnect on
the dashboard or in Twitch settings. The permanent deployment still requires
durable storage, secure credential lifecycle, operational hardening and review.
