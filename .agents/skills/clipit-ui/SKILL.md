---
name: clipit-ui
description: Use when designing or reviewing CLIPIT dashboards, score displays, navigation and responsive layouts.
---

Use web/index.html and web/app.js as the working template. Keep IDs, form behavior, permissions and hash navigation intact. Use the tokens in web/style.css for dark neutral surfaces, muted supporting text, tabular figures and a single lime accent.

Keep eligibility separate from score. Use explicit pass/fail labels with color as reinforcement. Leave unknown states neutral. When comparable percentile data exists, lead with percentile and show raw counts second. Show negative weights separately as deductions. Never fabricate rankings, trends or activity.

Start the local development server from the repository root with `CLIPIT_HOST=127.0.0.1 CLIPIT_PORT=3001 ./scripts/start.sh`. With Python Playwright and Chromium installed, run `.agents/skills/clipit-ui/scripts/render.sh` against an unauthenticated local development instance. Inspect the temporary desktop and mobile screenshots for clipping, contrast, empty states and visible focus. Check populated states separately with approved test data. Keep screenshots out of version control.
