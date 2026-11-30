---
section: Added
---

- The public `spec_kitty_events.status_log` module on the package line — `sanitize_status_row`,
  `encode_status_row` and their refusals — together with the `status_append` conformance
  family, so any binding can produce and check the exact status-row bytes (#160).
- The status-transition parity corpus,
  `src/spec_kitty_events/conformance/status_transition_parity/`: a language-neutral
  `(prior log, tasks files, request) -> outcome` set generated from core's real entry points,
  with the `write-core-parity` CI job keeping it free of drift against the pinned core SHA
  (#155).
