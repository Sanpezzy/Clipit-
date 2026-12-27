# Employees HQ

Open /hq to assign jobs. Research searches repository and skill paths. Copy desk edits supplied text using local rules. Finance estimates net and break-even in USD. Operations counts tasks by status. Design renders a three-second title. Results appear in job history. Estimates never update the ledger.

Run one app process per persistent data directory with CLIPIT_AUTH_TOKEN set in the host secret store. Start with `sh scripts/start.sh`. Hosting and a restart policy are required for continuous operation. The shared app retains its original environment variable names.

## Optional components

Install into the project from its root.

```sh
uv pip install --target .runtime/nanobot nanobot-ai==0.5.1
npm ci --prefix motion --ignore-scripts
```

Design also requires Chromium, Node, FFmpeg and ffprobe. Nanobot runs a timer in a separate Python process. The built-in scheduler takes over if the timer is unavailable. Set HQ_SCOUT=0 to disable feed polling.

Freelancer and Remotive need outbound HTTPS. The scanner filters recent listings using title patterns and stated pay, then prepares department briefs. Shortlisting adds matching library references where available. Verify terms before accepting any work. HQ does not bid, contact employers or collect money automatically.

The checked-in hq_catalog.json provides a searchable snapshot. Rebuild using `python3 scripts/index-hq.py` in the original workspace with Research-Library/manifest.json, matching checkouts and the Nanobot source archive. Third-party skills are references. Review code and licensing before enabling additional actions.
