---
section: Changed
---

- `spec_kitty_events.diary.reduce` follows the Events contract for `wp_id` and `release_runtime_claim` (#298, operator re-ruling 2026-12-01). Core's decoder coerces both; the package reader no longer does.
  - A transition or annotation whose `wp_id` is not a string (a number, boolean, `null`, list or object) raises `DiaryError`. Before, a transition kept the raw value as its key and an annotation was keyed by `str(wp_id)`, so `wp_id: 1` on both kinds reduced to two work packages, `1` and `'1'`.
  - An annotation whose `delta.release_runtime_claim` is not a boolean (`1`, `"yes"`, `0`, `""`) raises `DiaryError` instead of being read with `bool()`. `true` releases the claim; `false`, and `null` (read as absent), do not.
  - A writer that emits such rows breaks the contract and fixes its writer. No conformance fixture carries one.
