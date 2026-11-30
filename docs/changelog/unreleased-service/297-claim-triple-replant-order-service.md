---
section: Fixed
---

- The write service's core-parity fold (`command-cli`, `AnnotationFold`) no longer lets an earlier annotation's `agent`, `shell_pid` or `shell_pid_created_at` replant override a later claim's triple, matching `spec_kitty_events.diary.reduce_parsed` (#297). `FoldDifferentialTest` now compares each work package's claim slots with the package reducer's as well as its lane.
