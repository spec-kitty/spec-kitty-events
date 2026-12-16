---
section: Breaking
---

- **Event `type`s and the `dataschema` base move to `org.open-kitty`** (#334). Every
  CloudEvents `type` `ai.spec-kitty.<name>.v<N>` is now `org.open-kitty.<name>.v<N>`, the
  `dataschema` base `urn:ai.spec-kitty:schema:` is now `urn:org.open-kitty:schema:`, and the
  registry's `type_prefix` is `org.open-kitty`. There is no alias for the old values: an event
  carrying an `ai.spec-kitty.*` type no longer decodes. Producers, core included, and consumers
  move in the same release. ADR-0001 records the amendment. This is a contract break, so it
  ships in a major release: core's `spec-kitty-events>=11.5.0,<12` range must not pick it up in
  an 11.x. Event logs persisted with the old prefix fail closed and need rewriting before this
  version reads them.
