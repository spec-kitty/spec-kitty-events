---
section: Changed
---

- **The services' folds judge `from_lane` continuity only; a review rejection no longer outranks
  an approval** (spec-kitty/spec-kitty#8177, [#331](https://github.com/open-kitty/spec-kitty-events/pull/331)).
  Both Java ports of `diary.reduce_parsed` follow `spec-kitty-events` 13.0.0: the read service's
  `StatusReducer` (`service/event-log`) and the write service's `TransitionFold`
  (`service/command-cli`). This is an interim arrangement under the Operation Event Horizon
  allocation (open-kitty/wayfinder ADR-0008, proposed): Events records and keeps the record
  consistent; it does not decide which transitions are legitimate.
  - A rejection (`in_review -> planned|claimed|in_progress`, or a `for_review` exit with a
    `review_ref`) that does not continue the lane in force is dropped like any other transition.
    Up to 12.0.0 it was exempt from continuity and won same-`at` races, so a stale rejection
    could reopen completed work. A rejection seed no longer holds the lane against the real
    approval it branched beside (events#81).
  - Forced rows and the reconstruction-seed rules are unchanged: a real event may break
    continuity against a lane a seed set, a seed never may.
  - The write service's own fold now agrees with the package on these logs. Its transition rules
    (`LaneMachine`, `Guards`) and its stale-`from_lane` refusal are unchanged.
  - `StatusReducer.PORTED_EVENTS_VERSION` and `conformance/manifest.json` move to `13.0.0`, so the
    release gate accepts a tag cut against the 13.0.0 package. One golden changes:
    `interleaved/reconstruction-seeds` (WP02 `planned` becomes `approved`; lane counts and
    `weightedPercentage` 1.25 → 21.25). It was updated by hand from `diary.reduce` 13.0.0, because
    core's oracle still pins `spec-kitty-events<12`. Every other golden is byte-identical.
