---
section: Changed
---

- The packaged status-transition parity corpus
  (`spec_kitty_events.conformance`, `status_transition_parity/`) gains eight `oracle: protocol`
  cases for `policy_metadata.wp_window` (#229), so it has 266. No event schema, payload model or
  accept/reject boundary changes; the write service that relays the key ships on the `service-v*`
  line (`service/CHANGELOG.md`).
