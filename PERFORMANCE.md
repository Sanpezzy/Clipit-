# CLIPIT Performance Lab

Open **Distribution → Performance Lab**. Learning starts with new automatic cuts. Manual cuts and existing exports without a recorded experiment stay outside the comparison. No public uploads are triggered by this feature.

## How to start

1. Run an automatic cut on footage you have permission to use. The review message shows the chosen treatment. Approve the rendered clip after reviewing it.
2. Publish using your normal approved workflow. In **Record published video results**, enter a post-specific HTTPS analytics link, total views and at least one count for three-second views, completed views or likes. Use the same reporting age across posts, such as the first seven days. Use counts, not percentages. The evidence link is an operator reference and is not independently checked.
3. Review the results and sample sizes. Corrections replace totals for the same clip and platform and take priority over future automatic imports. Pausing sends newly assigned edits back to standard and stops future sync cycles. Already assigned cuts retain their treatment.

## Automatic collection

For secured, persistent hosts with native delivery configured per API_SETUP.md, set CLIPIT_ANALYTICS=1 and CLIPIT_AUTH_TOKEN with at least 32 characters, then restart. The worker checks at startup and every six hours for up to 40 accepted direct receipts scheduled in the past 30 days, prioritizing missing or older results. It matches the configured account ID to the saved destination. Upload-Post and external posts require manual reporting. Disabled publishing does not disable read-only analytics. Turn off CLIPIT_ANALYTICS to stop that worker.

- YouTube uses the authorized channel and requests public video statistics. Private videos or hidden likes may have no eligible result.
- TikTok needs user.info.basic, video.publish and video.list. Status must resolve to a public video ID.
- Instagram needs professional account media and insight permissions. Facebook needs Page video insights and reactions access. Meta fields depend on API version and account eligibility.

The adapters request views and likes. Three-second counts and completions require manual input. Native lifetime snapshots change as posts age. Failures, expired credentials, pending posts and unavailable fields do not become zeros. Refresh results reads the local database. It does not force an API call.

## Decision rules

Each new automatic source gets one treatment. Stacked highlights from that source share it. Standard cuts use up to 30 seconds with ten seconds before the strongest beat. Opening emphasis aims to reach the beat in three seconds and highlights the first caption groups. Setup and reveal allows up to 40 seconds with 15 seconds of context and a second zoom near the end. Gentle zoom reduces magnification. Two-word captions split phrases. Full animated episodes keep their timing and story text.

Only approved, quality-passed edits with at least 100 views enter comparisons. Rates are averaged per source path on each platform, then compared using medians across at least three sources per side. Hooks prioritize three-second retention. Other edits prioritize completion. Missing metrics fall back to the other retention measure and then likes per view. Each platform uses the same metric on both sides. The result is a shared editing preference across destinations.

A trial gets positive credit when at least 60% of its sources beat the control median. Any negative median difference blocks promotion. Eligible gains must average at least three percentage points. The selector initially balances source assignments. Once there are comparisons, it usually selects the best eligible treatment and samples all five randomly 20% of the time. Results are recalculated for new assignments. A change in the evidence can return the lead to standard.

These comparisons are exploratory. Audience, topic, post age, format and platform distribution can influence results. No lift is guaranteed. The system adjusts cuts, pacing and captions. It does not retrain a language model or invent new plot lines.

## Repository use and checks

Standalone extracts from GEPA a1c0d03 (epsilon-greedy candidate selection) and OpenAI Evals 8eac7a7 (binary accuracy for source win rates) are in vendor/learning with licenses. Karpathy autoresearch informed the controlled comparison and improvement threshold. No autonomous code edits or model-training jobs run. Codex, Context Mode, Agent Skills, Graphify and the unofficial Astra collection remain development references outside the application.

Run python3 -m unittest discover -s tests, python3 scripts/check-interface.py and node --test cinema/motion.test.mjs. Tests use isolated data, actual FFmpeg filters and mocked analytics endpoints. They do not publish or validate live platform access.
