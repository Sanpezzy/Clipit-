# CLIPIT Live handoff

## Local workflow

Use Python 3.12 on Linux with FFmpeg, FFprobe, libass and DejaVu Sans.
Install requirements-asr.txt into a virtual environment and run
`sh scripts/prepare-captions.sh` to verify Whisper tiny.

```sh
python3 local_batch.py --approved-source /path/to/authorized.mp4 --out drafts/new-batch
```

Append `--already-captioned` for footage with embedded subtitles.
Each run uses a temporary loopback queue with its own random credentials.
It probes the video, transcribes speech, finds audiovisual peaks, ranks
non-overlapping cuts and returns up to 20 vertical drafts, plus metadata.
This single-source tool does not keep a cross-run duplicate history.
Check captions and rights before publishing. Production needs persistent
storage and a separate worker process.

## Paste into Foundable with the v1 contract

Update CLIPIT LIVE Operations in preview. Preserve owner authentication,
existing records, checkout and landing page. Implement the full
clipit-video-worker-api-v1.md contract using hosted server routes and
private storage. Keep OPS_WORKER_TOKEN server-side. Use atomic leases,
signed transfers, hash checks, scoped permissions, idempotency, retry
limits and cancellation. Only enqueue rights-approved inputs. Chain
probe_source, transcribe and detect_moments. Join their results by source
and use sourcing.py rank and dialogue_bounds as the selection reference.
Reserve unique non-overlapping spans transactionally across earlier cuts.
Queue render_batch in groups of up to 20. Use output.captions "none"
for pre-captioned videos and "burned" otherwise. Write verified outputs
to Clips for owner review. Show real job progress, failures, retry and
cancel, and indicate when no worker is connected. Do not post, charge or
submit campaigns. Test public health, unauthorized access, simultaneous
claims, expired leases and a signed file round trip. Return the preview
URL, exact signed storage hostnames and test results without secrets.
Do not publish until reviewed.

## Hosting

See VIDEO_TOOLS.md for checks. The optional systemd template assumes
an existing unprivileged clipit account, checkout at /opt/clipit with a
prepared .venv and readable .models, and root-only /etc/clipit-worker.env
containing OPS_WORKER_TOKEN and CLIPIT_STORAGE_HOSTS. Use the permanent
Foundable domain for the worker. A preview-only deployment will need a
reviewed change to HOST before running against it. No Render dependency.

## Employees HQ

The source branch is `clipit/foundable-worker-v1`. The local dashboard now
includes `/hq`. In the Foundable preview, preserve the existing owner guard
and implement these changes against its hosted storage.

- Read worker activity from authenticated worker check-ins and leases. Mark
  an expired worker offline. Local thread supervision in supervisor.py only
  applies to the Python service. Never infer a worker is online from HTTP 200.
- Persist the owner's auto edit setting. When enabled, explicit approval
  of a standalone source queues editing once. Pause affects future approvals.
  Preserve campaign checks and all publishing controls.
- Show live progress, errors, next actions and completed drafts. Keep manual
  tasks separate. Only a manual task can be marked done by its owner.
- Add optional task_id to the ledger. Keep USD cents as integers. Deduplicate
  verified transactions by kind and nonempty reference. Count verified actual
  revenue less costs and fees. Display verified paid payouts separately.
  Never treat a job, checkout click, expected campaign payment or test record
  as money received. This version records owner evidence manually. It does
  not connect to Whop balances or initiate transfers.
- Test in an isolated preview. Return the authenticated HQ review link and
  the worker health URL. Leave the public checkout and landing page intact.

Run `sh scripts/verify-hq.sh` on the Python host with Whisper tiny cached,
FFmpeg, Chromium, Playwright, Node and the test dependencies installed.
The script creates temporary test databases. Test payment entries are synthetic.

## Employees HQ as the home page

Open the authenticated dashboard at / or /hq. Department 01 is CLIPIT
Live at /command. The website must keep its own authentication guard.
Use the same server and persistent database for the dashboard and supervisor.
If hosting the UI separately, proxy the authenticated backend over TLS.
Static hosting alone cannot run the Python scheduler or video pipeline.

On a persistent Linux machine with systemd, install the checkout at
/opt/clipit under a non-root clipit account. Prepare a Python 3.12 virtual
environment at .venv with requirements-asr.txt, FFmpeg, FFprobe, fonts and
cached Whisper weights. Provide CLIPIT_AUTH_TOKEN (at least 32 random
URL-safe characters) and CLIPIT_LIVE_POSTS=0 in /etc/employees-hq.env
with permissions 0600. Install deploy/employees-hq.service under
/etc/systemd/system and run systemctl daemon-reload followed by
systemctl enable --now employees-hq. Inspect journalctl -u employees-hq.
The service binds loopback for a TLS reverse proxy. Persist and back up
/var/lib/employees-hq. A new host starts with an empty database unless
migrated. Run only one service per database. The Foundable v1 worker is
separate and only needed for a Foundable-managed queue.

Allow outbound HTTPS to www.freelancer.com and remotive.com. The scout
checks public video projects every 30 minutes and remote editing jobs
every six hours. HQ_SCOUT=0 disables it when launching app.py directly.
Results require stated pay, matching titles and dates within 14 days.
Inspect provider terms, pay, eligibility and source rights on the listing.
A shortlist creates an internal review task only. No messages, bids,
campaign commitments, payment transfers or public posts are authorized by
shortlisting. Money enters the ledger only through a separate evidence step.
