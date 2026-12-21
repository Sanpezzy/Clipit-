# CLIPIT LIVE interaction audit

The audit covers Command center, Discover, Clips, Distribution, Profit and Operations, including the sign-in gate. These changes affect browser behavior only. Existing server permissions, background jobs and publication checks remain in force.

| State | Gap | Implemented behavior |
| --- | --- | --- |
| Loading | Metrics could display zero before the first response. Refresh and several save actions gave little feedback. | Metrics start with a dash. The workspace announces startup and refresh. Save, approval, feed check and batch actions show progress and block repeat clicks. |
| Empty | Several lists were blank or used the same CSS placeholder. | Lists now use text in the document with a relevant next step. Clip analysis explains how to choose a source. |
| Failure | A failed refresh left stale results visible. Some network failures appeared only in a short notification. | Refresh labels the previous view and offers retry. Footage and video previews have their own retry controls. Forms retain rejected entries and show errors near the action. Uncertain writes are never retried automatically. |
| Success | Generic messages made it unclear what was saved. | Common record forms identify what was saved. Import reports show per-link results and a total. Distribution distinguishes local planning from public delivery. |
| Disabled | Some actions required a source, clip or rights record with no explanation. | Prerequisite notes explain how to enable the relevant controls. Disabled buttons have a distinct appearance and no hover movement. |
| Keyboard | Navigation could leave focus on the previous route. The sign-in overlay left the workspace reachable. | A skip link and heading or panel focus guide keyboard navigation. Sign-in makes the rest of the workspace inert. Visible focus rings, checkbox labels and reduced-motion styles cover shared controls. |

## Repeatable checks

With Python Playwright and Chromium installed, run `python3 scripts/check-interface.py`. The script starts an isolated temporary workspace with live publishing disabled. It exercises authentication, retry, an interrupted source save, keyboard navigation, empty controls and responsive widths. It uses simulated failures and real local save requests.

Run `HF_HUB_OFFLINE=1 python3 -m unittest discover -s tests` for the application suite with cached models. Browser checks do not establish compatibility with every screen reader, browser or mobile device. Live social posting is outside this audit.
