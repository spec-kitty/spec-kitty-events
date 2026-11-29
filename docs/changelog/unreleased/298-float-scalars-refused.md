---
section: Changed
---

- `spec_kitty_events.diary.reduce` refuses a JSON float in a transition's `event_id`, `wp_id` or `at`, or an annotation's `wp_id` or `at`, with `DiaryError` (#298, operator ruling 2026-11-29). Python's `str(float)` (`1e+16`, `1e-05`, `10000000.0`) has no spelling the write service's fold reproduces, so neither reads such a log. Before, a float transition `event_id`, `wp_id` or `at` reduced (a lone row), and a float annotation `wp_id` or `at` was keyed or sorted by its `str`. No conformance fixture carried one; the fold-differential corpus now holds a refused case for each field.
