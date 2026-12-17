# Clipit roadmap

Clipit stays local-first, rights-first, and usable within a $0 baseline. Every phase preserves auditable records, explicit human approval gates, and a clear distinction between local/simulated/test data and externally evidenced outcomes. Secrets and platform credentials never live in the repository or documentation.

## Current baseline

- Manual source and campaign records with rights evidence and approval workflow.
- Read-only RSS/Atom metadata discovery for explicitly configured HTTPS feeds. Items stay in rights review and never download media or create permissions.
- Source-level permission triage, opportunity scoring, and campaign eligibility/rules review workflow with contract/rules digests and human acceptance.
- Local upload validation, FFmpeg moment detection, optional local speech transcription, 1080×1920 clip rendering, and human clip approval.
- Evidenced submission records and a local USD ledger with payout reconciliation.
- No connected platform accounts, no media-download intake, and no automatic publishing.

## Phase 1 — Two profit lanes

Track and reconcile two distinct lanes instead of combining all revenue into one undifferentiated total:

1. **Campaign payouts:** revenue earned from accepted campaigns and approved submissions, including evidenced views, fee deductions, payout records, minimum/budget constraints, and campaign-level reconciliation.
2. **Owned-account payouts:** revenue earned by content published to owned or explicitly authorized accounts, including platform revenue, bonuses, fees, and payout records attributed to the owned account/asset.

Planned work:

- Add explicit lane attribution to submissions, ledger entries, payouts, and reconciliations.
- Keep campaign and owned-account totals, pending amounts, and reconciliations independently visible.
- Require evidence-backed actual records for recognized profit; continue excluding legacy, unverified, simulated, and pending amounts.
- Prevent a single payout or revenue record from being counted in both lanes.

Exit criteria: both lanes can be reviewed and reconciled separately, with reports showing source, platform/account, evidence, fees, and variance.

## Phase 2 — Three-layer rules engine

Evaluate every candidate through three ordered, explainable layers:

1. **Rights gate (hard block):** active creator/source and asset permissions, scope, expiry, evidence, and campaign linkage. No platform rule or transformation may override a failed rights gate.
2. **Platform rules:** platform-specific requirements such as duration, aspect ratio, caption/text limits, disclosure requirements, music/audio rules, and account eligibility. Rules are versioned, cite evidence, and fail closed when unknown.
3. **Transformation rules:** deterministic edit and compliance operations such as trimming, cropping, caption formatting, disclosure insertion, and audio selection. Record what transformation was applied to each output.

Planned work:

- Return structured pass/block/unknown results with reason codes and evidence references per layer.
- Re-evaluate gates when rights, campaign terms, platform rules, or transformations change.
- Keep human review before approval or publication and preserve an audit trail of rule versions used.

Exit criteria: every clip/submission has a reproducible evaluation showing rights gate, platform rules, transformation record, and final human decision.

## Phase 3 — Licensed audio library

Add a local library of usable audio with explicit license records:

- Track title, source, license type/terms, allowed platforms/territories, validity period, attribution text, and evidence link.
- Attach audio only after an active license check; block or warn when the license expires or does not cover the intended platform/use.
- Preserve audio provenance in rendered clip records and surface attribution requirements.
- Recheck license state before rendering/publishing; flag or block outputs whose audio authorization is revoked.

Exit criteria: no clip can use library audio without a valid license record matching its intended platform and use, and revocations/expirations are enforced and audited.

## Phase 4 — Bulk URL intake with creator-authorized downloads only

Support pasting or importing batches of URLs for metadata triage and, only when explicitly authorized, media intake:

- Validate URLs and record source provenance, deduplication keys, and intake state.
- Check for active creator authorization with scope covering download/clipping before any media download. Unauthorized or unknown-rights URLs remain metadata-only or blocked.
- Respect platform terms, access controls, rate limits, and robots/authorization constraints; do not bypass authentication, paywalls, or DRM.
- Queue downloads persistently with retry/recovery, size/type validation, local storage outside version control, and clear error reporting.
- Keep discovery metadata intake separate from media-download approval so a metadata item cannot silently become a downloaded asset.

Exit criteria: bulk intake shows per-URL status and evidence, never downloads without verified authorization, and hands authorized assets into the existing rights-gated processing pipeline.

## Phase 5 — YouTube Shorts as the first posting platform

Connect YouTube Shorts before adding other posting platforms:

- Add explicit account authorization using OAuth/credentials stored outside the repository and never logged or committed.
- Use the platform-rules layer for current Shorts requirements and validate outputs before upload.
- Require human approval for each publication, with an idempotent upload record, platform response/evidence URL, and failure/retry handling.
- Attribute published Shorts to either the campaign-payout or owned-account-payout lane and feed evidenced outcomes into reconciliation.

Exit criteria: an approved, rights-cleared Short can be published to an authorized owned account with a recorded platform evidence URL, while all other platforms remain unavailable until explicitly implemented.

## Sequencing and guardrails

- Build Phase 1 and Phase 2 foundations before posting so revenue attribution and compliance are enforced from the first publication.
- Add the licensed audio library and authorized bulk intake as rights-gated inputs to the same rules engine and processing queue.
- Keep unsupported integrations visibly unavailable; never fabricate opportunities, earnings, views, or platform outcomes.
- Keep credentials, tokens, private media, and real financial records out of source control.
