---
section: Fixed
---

- The write service's core-parity fold (`command-cli`, `AnnotationFold`) no longer erases a
  re-claim's `agent`, `shell_pid` and `shell_pid_created_at` when an earlier
  `release_runtime_claim` annotation folds (spec-kitty/spec-kitty#7794): claim, release, then a
  re-claim by another agent keeps the later claim's triple, as `spec_kitty_events.diary.reduce_parsed`
  does from package `11.5.0`. A release ordered after the claim by `(at, event_id)`, or with no
  later claim, clears as before.
