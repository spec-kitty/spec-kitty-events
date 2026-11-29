---
section: Changed
---

- `spec_kitty_events.diary.reduce` refuses a JSON float in a transition's `event_id`, `wp_id` or `at`, or an annotation's `wp_id` or `at`, with `DiaryError` (#298, operator ruling 2026-11-29). Python's `str(float)` (`1e+16`, `1e-05`, `10000000.0`) has no spelling the write service's fold reproduces, so neither reads such a log. Before, a float transition id or wp_id reduced and a float annotation `at` sorted as its `str`. No conformance fixture or corpus case carries one.
