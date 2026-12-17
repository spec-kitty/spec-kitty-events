---
section: Fixed
---

- The write service's core-parity fold (`command-cli`) and `diary.reduce` now read the same hand-written scalar edge cases, both following the Events contract (#298, operator rulings 2026-11-29 and 2026-12-01). `StatusRowShape` applies each rule at the edge and on read-back:
  - A non-string `wp_id` on a transition or an annotation is refused. Before, the fold keyed a number by its text (package 11.5.0 kept the raw value).
  - A non-boolean `delta.release_runtime_claim` is refused. Before, the fold ignored it (package 11.5.0 released on `bool()`).
  - A JSON float in a transition's `event_id` or `wp_id` and in an annotation's `wp_id` or `at` is refused, instead of spelled as Java does (`1.0E16`).
  - Each case is in the fold-differential corpus.
  - The read side (`StatusReducer`, the `event-log` codec) does not take these rules: its oracle, core's ledger reader, decodes rows with core's own models (#328).
