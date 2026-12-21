# CLIPIT video tools

Use Clips → Stack video links. Each live channel gets one capture of up to five minutes. The queue runs sequentially. A rights decision is required before auto cutting.

Install the platform resolver with `python3 -m pip install --target .runtime -r requirements-streams.txt` alongside FFmpeg and Node 22+. The other adaptations run locally without these source checkouts.

## Source checkouts

Stored under `/workspace/video-repos` using owner--project folder names.

- [blader/humanizer](https://github.com/blader/humanizer/tree/772ddef) — The local hook model reads selected instructions from vendor/humanizer/SKILL.md. Automatic edits use conservative English rules in humanizer.py. License in vendor/humanizer/LICENSE.
- [public-apis/public-apis](https://github.com/public-apis/public-apis/tree/7551f69) — Source directory for library.py and direct_post.py. See API_SETUP.md for supported services and access limits.
- [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp/tree/5069ada7332af7fa0f9ac3c770f402489621cbd7) — Runtime resolver for YouTube and Twitch. FFmpeg captures the selected tracks.
- [AgriciDaniel/claude-shorts](https://github.com/AgriciDaniel/claude-shorts/tree/a369fad9d84287edbb8fa3ab515f268e770f683b) — Adapted sentence boundary selection with inward cuts.
- [ClipsAI/clipsai](https://github.com/ClipsAI/clipsai/tree/8e73c8adc112c745b84ec240f11a91457bfd3141) — Adapted gap depth for choosing among sentence starts using word overlap. No neural ClipsAI model is installed.
- [blixvip/MotionClone](https://github.com/blixvip/MotionClone/tree/d2692d0be6cc679db3308ccd5cfbbd5f64829bcb) — Adapted frame-change thresholds on grayscale samples.
- [kurbaitaev/ghost-editor](https://github.com/kurbaitaev/ghost-editor/tree/3f0fd7dd32f78b1d75542fbc7d3ff9e673b5c130) — Adapted frame comparisons for near-still footage.
- [kajisho5/ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill/tree/69925be3fd4041630b760909738442b5b3cdc516) — Adapted loudness measurement for review.
- [derek-zhuolin/motion-skill](https://github.com/derek-zhuolin/motion-skill/tree/2a7102b186aa896d4e75d990d67c7bfdc11c9ed5) — Motion design reference. CLIPIT uses its own eased FFmpeg zoom.
- [zhuyansen/awesome-claude-video-skills](https://github.com/zhuyansen/awesome-claude-video-skills/tree/da3b41f3d44f7edcc1cd9be29d886b6d7710b3b8) — Discovery catalog from the screenshot. Entries are not automatically installed.
- [LPengYang/MotionClone](https://github.com/LPengYang/MotionClone/tree/8b3d937f005a90c2950c2ec96332fa5c34190c70) — Research reference only. No motion transfer weights installed.
- [iart-ai/motion-skills](https://github.com/iart-ai/motion-skills/tree/eaa73411fc299ef205c89ada88f0d74f018378d1) — Alternate motion reference only.
- [LottieFiles/motion-design-skill](https://github.com/LottieFiles/motion-design-skill/tree/d77a9fc8cb371cab1ba5420df5bfd232cd14c9bb) — Alternate motion reference only.

## Notices for adapted methods

### AgriciDaniel

MIT License

Copyright (c) 2026 Daniel Agrici

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


### ClipsAI

The MIT License (MIT)

Copyright (c) 2023 Clips AI, Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.


### blixvip

MIT License

Copyright (c) 2026 blixvip and MotionClone contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


### kurbaitaev

MIT License

Copyright (c) 2026 kurbaitaev

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


### kajisho5

MIT License

Copyright (c) 2026 kajisho5

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Foundable worker v1

Run on a separate, supervised Linux service (Python 3.12, FFmpeg with
libass, libx264, AAC, FFprobe, DejaVu Sans). Use an unprivileged account,
a private temporary volume with space for the original, remux and outputs,
and stop the whole process group on shutdown. Install dependencies and
cache the model once from the repository root.

```sh
python3 -m pip install -r requirements-asr.txt
python3 -c 'import app; app.speech_model()'
python3 foundable_worker.py --health
```

Health requires the v1 response from clipit-live-2.foundable.app. It does
not test authentication. Set OPS_WORKER_TOKEN in the service secret store
to match Foundable. Set CLIPIT_STORAGE_HOSTS to the comma-separated exact
hostnames used for signed GET and PUT, without spaces, schemes or paths.
Never put signed URLs or bearer credentials in logs. Restrict network
egress to the API and trusted storage. Only queue rights-approved inputs.

With an otherwise empty queue, enqueue one authorized sample in Operations.
Run `python3 foundable_worker.py --once` and check the job record and actual
uploaded file in Operations. A successful poll can also mean an empty queue.
For continuous polling run `python3 foundable_worker.py` under a service
manager. Retry scheduling and final hash verification belong to Foundable.

Use MP4 H.264/AAC for the first trial. The worker remuxes standalone
MOV/MP4 or Matroska/WebM inputs into MP4, so codecs must be compatible.
Probe metadata describes this intermediate. Moment detection ranks sound
and scene changes independently of transcript references. Renders center
crop to vertical 1080p30, require audio, and burn timed Whisper speech
by default. Use output.captions = "none" for music-only material.
The clip caption field is returned as metadata. Batch ranges must be
disjoint. A batch completes only after all files upload. No social posting
or campaign submissions are performed by this worker.
