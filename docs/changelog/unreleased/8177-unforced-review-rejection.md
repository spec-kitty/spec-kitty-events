---
section: Changed
---

- `validate_transition()` no longer requires `force=True` for the three review-rejection moves that are edges of core's lane machine: `in_progress -> planned` (needs a `reason`), `in_review -> planned` and `approved -> planned` (each needs a `review_ref`) (spec-kitty/spec-kitty#8177). **This widens the accept boundary:** an event the earlier validator rejected is now valid, and a consumer that rejected such events must stop. `for_review -> planned` is not a core edge and still needs `force=True`.
  - Why: `force` is the override that also skips the status diary's `from_lane` continuity check. While every rejection had to be forced, a stale `approved -> planned` arriving after `approved -> done` reopened the completed work package. Core's write authority and the status-transition parity corpus already accepted the three edges unforced.
  - Forced events of all four moves stay valid; recorded logs replay unchanged. `diary.reduce` is unchanged.
  - Fixtures: `wp-status-changed-unforced-{in-review,in-progress,approved}-to-planned-invalid` are replaced by `...-valid` ids (same payloads, moved to `edge_cases/valid/`, `min_version` `11.6.0`). `reduce_status_events` no longer records a `TransitionAnomaly` for these events.
