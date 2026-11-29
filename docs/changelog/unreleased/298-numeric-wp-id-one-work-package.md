---
section: Fixed
---

- `spec_kitty_events.diary.StatusEvent.from_dict` now keys a transition's `wp_id` by its text, as `InnerStateChanged.from_dict` already keys an annotation's (#298). A transition and an annotation that both carry `wp_id: 1` used to reduce to two work packages, `1` (claimed) and `'1'` (uninitialized, holding the annotation's slots); they are now one work package `'1'`. A list or object transition `wp_id` stays refused (`DiaryError`), as it was when the reducer could not key it.
