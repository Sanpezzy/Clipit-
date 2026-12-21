# Clipit-

[Media sources, API keys and direct four-platform scheduling](API_SETUP.md)

CLIPIT — AI-powered content discovery, clipping, distribution, and revenue management.

## CLIPIT LIVE

CLIPIT LIVE is a local-first operations application. It stores records in SQLite and uploaded media under `data/`. Its server uses the Python standard library, and free local FFmpeg/FFprobe binaries provide video processing. Local editing is free. Optional public delivery through Upload-Post can incur provider fees.

### Hosted dashboard

Deploy the repository root as one persistent Python 3.12 web service. Use the Procfile or set the start command to `sh scripts/hosted.sh`. The host supplies `PORT`. Set `CLIPIT_AUTH_TOKEN` as a private server secret generated with `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`. Keep it out of browser code and logs. Use HTTPS and set `CLIPIT_DATA_DIR` to a writable persistent volume. Run one instance for SQLite and background jobs. Video jobs also need FFmpeg, FFprobe and the relevant dependencies below.

Route the entire origin to that process, including /api/ and /media/. A static web/ deployment alone cannot run CLIPIT. Check /api/health/startup for CLIPIT LIVE and ok=true, then /api/auth/status for required=true. A 404 or HTML response indicates the request did not reach the expected API handler. Check the host's service logs and routing before publishing.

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
python3 -m pip install --upgrade --target .runtime -r requirements-asr.txt
./scripts/prepare-captions.sh
```

The preparation script caches the multilingual tiny model in `.models/`, verifies its SHA-256 checksum and loads it locally. Run it before Auto cut to include speech captions. Transcription stays on the workspace; no hosted AI or paid API is used. Without the optional package, manual captions remain available.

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

- Record sources and campaigns. No feeds are preloaded.
- Public metadata discovery polls up to 20 explicitly configured HTTPS RSS/Atom feeds every 30 minutes. YouTube channel RSS feeds and gaming podcast feeds can be added as RSS sources. Items are deduplicated and stored with title, URL, summary, publication date, and source provenance. Discovery fetches metadata only, rejects non-public feed hosts and unsafe redirects, caps responses at 2 MB, and never follows media enclosures. New items always require rights review; discovery never creates permission or processing records. Twitch, Kick, and YouTube account/search APIs are not connected and require a separately authorized integration.
- Upload MP4, MOV, MKV, WebM, and M4V media up to 500 MB. The server stores uploads locally and checks extension, file signature, decodability, and video stream presence. It extracts and persists duration, dimensions, codecs, frame rate, container, byte size, and bitrate with FFprobe.
- Uploads and source permission requests now create persistent rights records. Human approval requires a documented scope and HTTPS evidence link; expired or unapproved upload rights block moment analysis, clip creation, rendering, and approval. The evidence itself remains user supplied and is not independently validated with the rights holder.
- When token authentication is enabled, API records, rendered video, and caption tracks require a valid session or bearer token. Static application assets remain available to show the login screen.
- Once rights are approved, FFmpeg moment detection analyzes audio activity and visual scene changes. Candidate timestamps, signals, and scores are stored in SQLite for human review. They are editing suggestions, not viral predictions or automatic clip approvals. If the optional ASR runtime is installed, the same rights approval queues local multilingual Whisper transcription; timestamped draft captions are stored in SQLite for review.
- Set a detected or manual moment and create a clip window starting up to 20 seconds before it and ending at a configurable offset (12 seconds by default), bounded by source duration. Rendering runs as a persistent SQLite background job and produces a 1080×1920 H.264 MP4 with a 9:16 crop and fast-start metadata, preserving source audio as AAC when present. FFprobe verifies video and audio streams, codecs, dimensions, duration, and output size before the clip enters review.
- A clip serves timestamped WebVTT captions from the local transcript when available, or a manual caption override. The dashboard attaches the track to the video preview. Speech recognition can make mistakes, so each output stays in review until a person inspects and approves it; approval does not publish content.
- Keep a clip in review until a person approves it. Approval does not publish content.
- Prepare a local distribution record. A submitted, published, or rejected outcome is stored only after a person confirms it and provides an HTTPS evidence URL. A provider receipt alone never creates an earnings or verified publication record.
- Record revenue, expenses, fees, and payouts with actual or simulated classification, a status, and optional evidence. Net profit includes only evidence-backed actual revenue, expenses, and fees in recognized statuses. Pending payouts are shown separately; only verified payouts marked paid count as received. Reconciliation compares eligible campaign revenue less fees with a verified paid payout.
- Existing ledger rows are preserved by additive schema migration and marked legacy/unverified, so they do not silently enter profit totals. Simulated and unverified amounts remain visible in the ledger but are excluded from actual totals. Evidence links are user supplied and are not independently checked by CLIPIT.
- Track pending human approvals and manual tasks. A local background worker processes queued moment-detection, transcription (when installed), and rendering jobs, recovers interrupted jobs after restart, and rechecks active rights before processing. Other manual tasks are records only; there is no general scheduler, automatic creator intake, or always-on hosted service.

### Personal production workflow

1. Upload authorized footage in Clips and record the scope, evidence and expiry. Choose **Review rights**. Use **Approve + auto cut** for standalone assets. Campaign assets follow the separate campaign acceptance workflow.
2. Auto cut selects the strongest FFmpeg audio or scene signal, or the opening window if no signal is found. It renders one vertical draft of up to 30 seconds, with a punch-in and edge fades. FFmpeg needs libass for animated caption overlays. A cached Whisper tiny model supplies timed captions and the first nine spoken words as a suggested title. Without cached weights the draft renders without speech captions. Optionally set `CLIPIT_LICENSED_MUSIC` to an absolute path to an audio file licensed for every intended destination.
3. Review the output in Clips. Approval unlocks **Prepare delivery**. Pick destinations and a future local time. Confirm that the grant covers every selection. A batch is saved atomically. One invalid destination or conflict blocks the batch. Local plans never become public when configuration changes.
4. Cancel pending requests in Distribution. After handoff, check the provider before taking any further action. Verify each post and record supporting evidence before crediting revenue.

### Optional public delivery

Live uploads are disabled by default. The provider adapter follows the Upload-Post 2.29.0 SDK multipart format. It sends each approved MP4 and the first 100 characters of its title separately to `api.upload-post.com`. This is an independent integration from the read-only YouTube health check. Snapchat and X remain local only.

Use a secured, always-running single instance. Connect the intended accounts in an Upload-Post profile first. Check account permissions, privacy, audience settings, provider fees and any required commercial disclosures. Leave delivery off for posts requiring options this form cannot express. Set these server variables securely and restart the app.

- `CLIPIT_AUTH_TOKEN` must be a private URL-safe value of at least 32 characters.
- `CLIPIT_POST_API_KEY` is the provider API key. Keep it out of source control and browser code.
- `CLIPIT_POST_PROFILE` is the connected profile username. Set `CLIPIT_FACEBOOK_PAGE_ID` for Facebook Reels.
- Set `CLIPIT_LIVE_POSTS=1` only after checking the linked accounts. The UI shows configuration, which does not verify the provider credentials.

Public delivery requires a separate explicit authorization on the scheduling form. The worker checks every ten seconds, revalidates rights and the configured profile at dispatch, and sends destinations sequentially. A sleeping host may deliver late on restart. A changed destination or expired grant pauses the request. Unconfirmed transfers require manual investigation and are never automatically retried. Never change linked accounts under a profile with pending deliveries. Cancel pending deliveries first.

### Important limits

This is a runnable local development build, not a production deployment. Authentication is an optional single-token access gate, not user or role management. It lacks broad creator search, automatic paid-campaign marketplace discovery, subscription billing and independent verification of platform outcomes. Feed polling and the video queue run only while the host is running. Tiny-model transcripts can be inaccurate, and scene/audio activity are heuristics; both require human review. Do not upload media unless you have the rights to do so, and do not treat user-entered financial evidence or platform outcomes as independently verified by the external service. Keep real media and financial records out of public repositories.

### Narrated originals

After installing the caption dependencies and preparing Whisper, run
`./scripts/prepare-originals.sh` and restart CLIPIT. The script installs
[Piper](https://github.com/OHF-Voice/piper1-gpl), downloads the
[LJSpeech voice](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/ljspeech/medium)
and caches the [MDN CC0 flower video](https://github.com/mdn/interactive-examples/tree/main/live-examples/media/cc0-videos).
Review their licenses before redistribution.

Choose **Create original** from Command center. Edit either English sample
or enter your own 3–29 second script. To add footage, put a trusted MP4 and
a matching plain text file containing the HTTPS rights evidence URL in
`$CLIPIT_DATA_DIR/stock` (default `data/stock`), e.g. `river.mp4` and
`river.url`. Reopen Discover to reload the catalog. Use footage licensed
for editing and distribution. The renderer replaces the original audio
and slows or loops a single scene to fit. Check facts, rights, and the
resulting captions yourself. In Operations choose **Approve + auto cut**,
review the vertical draft in Clips, then use Distribution. Generating a
draft never authorizes a live post.

**Lighthouse animation** uses Pillow and the same local Piper voice. Rerun
`scripts/prepare-originals.sh` to install the animation dependency. Write
six lines for the six fixed story beats and supply an HTTPS rights record.
The total audio including pauses must run 30–60 seconds. Auto cut preserves
the full story. The artwork is drawn at 540×960, 24 fps and the final
vertical export scales to 1080×1920. Editing text changes the voice and
timing while keeping the lighthouse, boat and firefly choreography.

**Story animation** creates a one-minute gothic short locally. Enter 4–12
English lines, one shot per line, and provide an HTTPS rights record. Aim
for 46–70 seconds of spoken narration including pauses. CLIPIT adjusts
tempo to fit exactly one minute and synthesizes an ambient score. Use the
caption and originals setup above for NumPy, Pillow, Piper and Whisper.

The renderer matches words to a library of procedural drawings and actions.
Settings include woods, house, hallway, mirror, city and sea. Characters
include a girl, boy, stranger, cat and ghost. Specify red, green, yellow
or blue coats. Words such as “smiled”, “raised”, “screamed” or “cracked”
cue motion. Omitted or unrecognized cues inherit the previous shot's cast
and location. The renderer does not synthesize arbitrary objects or infer
every narrative detail. Check the finished story before distribution.

### Video link stacks

Under Clips, stack up to ten direct public HTTPS MP4s, YouTube watch, Shorts or live video links, and Twitch channels, clips or VODs. Use one rights record per batch. Keep the tab open. Links run in sequence. Live captures start when each link is processed and stop after five minutes. Use recordings under 500 MB with speech.

For platform links install FFmpeg, Node 22+ and run `python3 -m pip install --target .runtime -r requirements-streams.txt`. See [video tools](VIDEO_TOOLS.md). Both metadata and CDN traffic need network access. Sign-in, private videos and unattended continuous recording are unsupported.

Choose Approve + auto cut in Operations for each cleared source.
Install Whisper before approving. CLIPIT ranks candidate windows of up
to 30 seconds using activity and scene changes, speech density and hook
words. The score is a heuristic. There is no fixed clip count per source.
Intersecting windows are skipped, including overlaps with previous cuts.
New imports are compared by SHA-256. Ranked cut transcripts and original
scripts are compared using normalized word sequences, with an 86%
similarity threshold for texts of eight or more words. These checks
cannot identify every re-edit, translation or paraphrase.

### Series studio

Open Discover → Series studio, choose 4–6 episodes and review the supplied
Red Coat scripts or write replacements. The selector adds middle chapters
while keeping the opener and finale. Scripts are editorial templates. The
renderer does not write new story arcs or verify plot continuity.

Choose intended destinations and confirm production rights with an HTTPS
record. One submission queues all episodes on the server. The worker handles
animation, captions and vertical drafts. Check Operations for failed jobs.
Approve finished clips individually. In Distribution, choose the first
release in local time and 12, 24 or 48 hours between parts. Intervals use
elapsed hours. The entire series schedule is saved in a single transaction.
Destination selection alone cannot arm public uploads. Public scheduling
requires all selected destinations configured, publication rights confirmation
and explicit authorization. Configure the provider as described above.

### Pip 3D · Bell rescue

Under Create original, choose **Pip 3D · Bell rescue**. Install the caption
and originals dependencies plus a C++17 compiler named g++. The local CPU
renderer compiles in the temporary job directory, which must allow execution.
The six narration lines drive the timing of the lookout, approaching boat,
rope pull, surprise, rescue and celebration. Keep total speech with pauses
between 30 and 60 seconds. The output includes narration and original
synthesized music. Review the rights record and choose Auto cut for captions.

The renderer draws depth-tested ellipsoids with animated poses, lighting,
glow and highlights at 540×960 and 24 fps. It has a fixed cast and sequence.
It does not convert existing 2D videos or generate arbitrary new 3D models.

### Story 3D

Choose Create original → Story 3D, or choose Story 3D in Series studio.
Use the Pip 3D prerequisites. Write 4–12 English lines, one shot per
line, or a paragraph of 4–12 sentences. Aim for 45–72 seconds of narration
with pauses. The engine fits that range to one minute. Preview shot list
shows the staging before rendering a single story.

The engine uses keyword matching and a local library of articulated
characters and settings. Unrecognized descriptions inherit the last
setting and lead (initially a girl in a forest). Introduce names as
“a fox named Finn” to reuse the character later in a season.
Use an optional bracketed direction at the beginning of a line to
control the shot, e.g. `[city robot cat dance happy star] The friends celebrated.`
Directions stay out of speech, captions and script duplicate checks.
See Direct a shot for all available choices. Up to two distinct character
types appear together and share the shot action. This renderer cannot
generate arbitrary meshes, voices or actions outside its vocabulary.

### Humanizer

In the original video editor, **Clean up script** previews the local rules that run by default before narration and shot planning. The series editor has its own switch. Turn cleanup off to keep the draft verbatim. The rules trim common English introductions and wordy phrases and contract some speaker-labelled dialogue. They skip quoted lines and the locked lift story. Check pacing after edits, especially for timed animations.

**Suggest AI hook** uses the optional local director setup and Humanizer guidance. It proposes a replacement for the first line (up to 300 characters). Check names, meaning and tone before applying. Scripts stay local. Original captions use the narrated text with Whisper timing. Imported recordings retain their recognized wording, with punctuation-aware line breaks.

### Performance Lab

See [the learning and analytics guide](PERFORMANCE.md) for experiments, read permissions, evidence requirements and controls.

[Topic research, voice previews and posting copy](RESEARCH.md)
