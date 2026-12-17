---
section: Breaking
---

- Review rejections need no `force`, and only `force` leaves a terminal lane (spec-kitty/spec-kitty#8177, #331). A major release under `contracts/versioning-and-compatibility.md`; see `COMPATIBILITY.md` `13.0.0`. These semantics are an interim operational arrangement, not a ratification of Events as the authority over Mission transitions (direction relayed by K4::Navigator, 2026-12-17).
  - `validate_transition()` accepts `in_progress -> planned` (with a `reason`), `in_review -> planned` and `approved -> planned` (each with a `review_ref`) unforced: they are edges of core's lane machine. **This widens the accept boundary.** `for_review -> planned` is not a core edge and still needs `force=True`. Forced events of all four moves stay valid.
  - `diary.reduce`: an unforced review rollback that does not continue a `done` or `canceled` lane loses on `from_lane` continuity. Up to 12.0.0 a rollback was exempt from continuity, so a stale rejection reopened completed work. The dropped row stays in the log and is logged as a `WARNING` (not surfaced in `State`). An unforced `for_review -> planned` is no longer a rollback in the fold, matching the validator. Rollback precedence (#69) is unchanged short of a terminal lane.
  - Fixtures: `wp-status-changed-unforced-{in-review,in-progress,approved}-to-planned-invalid` are replaced by `...-valid` ids (same payloads, moved to `edge_cases/valid/`, `min_version` `13.0.0`); new replay golden `status-diary-replay-terminal-lane-holds`. `reduce_status_events` no longer records a `TransitionAnomaly` for the three unforced edges.
  - The Events services' `StatusReducer` keeps the 12.0.0 fold rule until a later service release candidate ports it.
