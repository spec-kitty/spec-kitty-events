---
section: Fixed
---
- The Mission Status API's conformance artifacts name the package version the service is built against, `11.5.0` ([#323](https://github.com/spec-kitty/spec-kitty-events/issues/323)). `service-v0.1.0-rc.3` was built against `11.5.0` but shipped `conformance/manifest.json` with `specKittyEventsVersion` `11.3.0`, and `StatusReducer.PORTED_EVENTS_VERSION` also said `11.3.0`, so core's conformance gate failed against an `11.5.0` install.
  - The manifest is regenerated under `11.5.0` with core's golden generator. Every golden that existed under `11.3.0` is byte-identical.
  - Port review: `11.5.0`'s `decode_actor` accepts a structured actor with the optional fifth key `profile_source` ([#263](https://github.com/spec-kitty/spec-kitty-events/issues/263)), which `11.3.0` refused. The ledger codec now serves such a Mission instead of refusing it, and still refuses an unknown `profile_source`, or one that is null while `profile` is not (or the reverse). The `11.5.0` annotation claim fold ([#297](https://github.com/spec-kitty/spec-kitty-events/issues/297)) changes only claim slots, which the service does not serve, so it is not ported.
  - Four new conformance fixtures pin both results: `malformed-rows/profile-source-actor`, `malformed-rows/profile-source-unknown`, `malformed-rows/profile-source-null-mismatch` and `interleaved/release-before-reclaim`.
