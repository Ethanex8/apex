# Apex Couch-Mentor Calibration Log

Persistent ledger of workflow, PR hygiene, and review-loop lessons graduated into [SKILL.md](../../.agents/skills/apex-couch-mentor/SKILL.md) and `pr-review-workflow` (entries below are point-in-time historical records; current rules live in those canonical docs).

## Entry 001 — Closed-Loop Review & Single-Branch Cleanup (`brain-01`, 2026-11-16)

- **Trigger**: User inline PR review experiment establishing blind-subagent recall convergence + post-review branch cleanup.
- **Lessons & Upstream Fixes**:
  1. **Automatic Self-Healing on Critique**: Any Tier 1/Tier 2 review critique must trigger `pr-review-workflow` before patching deliverable files so missed defects never recur in future steps (`brain-02`..`sight-15`).
     - *Healed By*: Created [pr-review-workflow](../../.agents/skills/pr-review-workflow/SKILL.md) and [harvest_feedback.py](../../scripts/harvest_feedback.py); wired mandatory hook into `SKILL.md`.
  2. **Clean Branch & PR Lifecycle**: Author each atomic step cleanly on `step/<step-id>` targeting `main`, include live Pages link + `scripts/check_visuals.py` verification before requesting review, and upon `LGTM`, approve, merge, and delete `step/<step-id>` locally and remotely so only `main` remains between steps.
     - *Healed By*: Codified in `SKILL.md` Rules 2, 5, and 6.
  3. **Zero Unverified Visuals**: Static builds do not catch CSS cascade bugs (`.vp-doc p` into Mermaid SVGs, mobile MathJax overflow, active button hover contrast). Running headless Chromium visual verification (`scripts/check_visuals.py`) before review is mandatory locally and in CI.
     - *Healed By*: Added `scripts/check_visuals.py` to Pass 4 locally and in `.github/workflows/ci.yml` + `book.yml`.

## Entry 002 — Multi-Specialist Review Teams & Mandatory Post-Edit Convergence (2026-11-16)

- **Trigger**: User Chapter 1 & Python readability review (`U1..U7`) identifying regressions introduced by un-re-reviewed Round 1 fixes and attention dilution inside single-subagent Pass 3 audits.
- **Healed By**:
  1. Upgraded `technical-writing-author` Pass 3 to **3 parallel specialist subagents** (*Sequential Novice Cold-Reader*, *Editorial Pacing & Math Editor*, *Visual Pedagogy & Diagram Critic*) and `code-author` Pass 3 to **2 parallel specialist subagents** (*Architecture & Spec Auditor*, *Code Readability & Literary Clarity Critic*).
  2. Added **Mandatory Post-Edit Re-Review Convergence** across `apex-couch-mentor`, `technical-writing-author`, `code-author`, and `pr-review-workflow`: any deliverable change triggers fresh clean-room Round $r+1$ specialist audits until zero P0/P1/P2 defects remain.

## Entry 003 — Iterative Open-PR Review Loop & Active Skill Registry Sync (2026-11-17)

- **Trigger**: User workflow instruction (`W1`) on PR #4 (*"Let's keep the PR open until I give final approval. I'll leave feedback, you fix it, and we repeat until we're done. Obviously, this should become part of your repo instructions"*) + discovery that `~/.gemini` cached skills had drifted behind `.agents/skills/*/SKILL.md`.
- **Healed By**:
  1. Codified the **Iterative Open-PR Review Loop** across `GEMINI.md`, `apex-couch-mentor/SKILL.md`, and `pr-review-workflow/SKILL.md`: keep review/step PRs open across all feedback -> `pr-review-workflow` -> fix -> fast-forward push rounds (never closing/merging early and never force-pushing away reviewed commits) until explicit final user `LGTM`.
  2. Required `save_skill(skill_dir=..., overwrite=True)` in `pr-review-workflow` Step 3 whenever `.agents/skills/*` is updated so active sessions and subagents always read the latest repo skills.

## Entry 004 — Ready-for-Review PR Creation & Direct Inline Comment Replies (`brain-01`, 2026-11-18)

- **Trigger**: User critique (`U5`) on PR #5 (*"I left PR comments. Please address and reply in the PR. You didn't mark it as ready for review so I had to"*).
- **Why Missed Upstream**: Neither `GEMINI.md`, `apex-couch-mentor/SKILL.md`, nor `pr-review-workflow/SKILL.md` explicitly prohibited `--draft` on human review PRs or required posting inline replies directly on resolved PR comment threads (`pulls/<N>/comments/<id>/replies`).
- **Healed By**: Updated `GEMINI.md`, `apex-couch-mentor/SKILL.md`, and `pr-review-workflow/SKILL.md` to mandate **Ready for Review** state immediately upon opening any review/step PR and direct inline thread replies for every addressed PR comment, synced to `~/.gemini` via `save_skill`.

## Entry 005 — Channel-Complete PR Reply & Resolution Verification (`PR #9`, 2026-11-24)

- **Trigger**: Reviewer feedback on PR #9 (`6048156971` / `6048467931`) noting fixed preview/review threads remained without replies/resolution and requesting draft-staged replies in the preview overlay.
- **Why Missed Upstream**: Step 4 documented `pulls/<N>/comments/<id>/replies` and GraphQL `resolveReviewThread` for inline code threads, without explicitly covering PR review summaries, conversation comments, or preview-anchored comments, nor requiring a post-fix `harvest_feedback.py --pr <N>` zero-open verification before returning to human review.
- **Healed By**: Updated [docs/REVIEW_PROCESS.md](../../docs/REVIEW_PROCESS.md) Step 4 and [pr-review-workflow](../../.agents/skills/pr-review-workflow/SKILL.md) Step 4 (synced via `save_skill`) to mandate cross-channel replies, resolution markers (`<!-- apex-preview-reply-to: ... -->`, `<!-- apex-preview-state: ... -->`), and `harvest_feedback.py --pr <N>` zero-open verification; updated the preview review overlay to stage replies alongside new comments as pending drafts until **Submit**.

## Entry 006 — Reviewer-Controlled Resolution & Staged Top-Level PR Drafts (`PR #9`, 2026-11-24)

- **Trigger**: Reviewer feedback (`6048879548`) on PR #9 requesting the agent reply cleanly without auto-resolving threads (so responses stay immediately visible in the preview widget) and stage top-level PR comments without forcing immediate submission.
- **Why Changed**: Auto-resolving hides agent responses behind the preview drawer's `Resolved` filter (`showResolved: false`) and collapses GitHub threads before human verification; leaving answered threads open lets the reviewer read replies directly and click **Resolve** themselves.
- **Healed By**: Updated `GEMINI.md`, `docs/REVIEW_PROCESS.md`, and `pr-review-workflow/SKILL.md` (synced via `save_skill`) to post cross-channel replies while leaving resolution to the reviewer; updated `harvest_feedback.py` to group `apex-preview-reply-to` replies onto parent `review`/`issue` items; added a `Stage Draft` action for top-level PR comments in `PrReviewOverlay.vue`.

## Entry 007 — Mandatory Background PR Feedback Watcher on Open PRs (`PR #10`, 2026-11-25)

- **Trigger**: Reviewer feedback on PR #10 noting the agent repeatedly finished its turn after CI passed without waiting for incoming PR comments.
- **Why Missed Upstream**: Although [`watch_pr_feedback.py`](../../scripts/watch_pr_feedback.py) already existed, `GEMINI.md`, `docs/REVIEW_PROCESS.md`, `apex-couch-mentor/SKILL.md`, and `pr-review-workflow/SKILL.md` ended Step 4 with *"STOP for human review / await 1-tap Merge"* instead of launching the watcher asynchronously, and `watch_pr_feedback.py` did not exit cleanly when a PR was merged or closed without an accompanying review body.
- **Healed By**: Added PR merge/close polling (`_is_pr_closed` + unit test) in [`watch_pr_feedback.py`](../../scripts/watch_pr_feedback.py), updated `GEMINI.md`, `docs/REVIEW_PROCESS.md`, `apex-couch-mentor/SKILL.md`, and `pr-review-workflow/SKILL.md` (synced via `save_skill`) to require an active async background `watch_pr_feedback.py --pr <N>` task before ending any open-PR turn.
