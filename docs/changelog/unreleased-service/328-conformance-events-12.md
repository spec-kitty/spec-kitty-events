---
section: Changed
---

- **The Mission Status API reads the scalars the Events contract types, and its conformance
  artifacts name `spec-kitty-events` 12.0.0**
  ([#328](https://github.com/open-kitty/spec-kitty-events/issues/328), operator ruling "Read side
  follows"). Real ledgers written by the CLI are not affected.
  - The ledger codec refuses a ledger holding a non-string annotation `wp_id`, a JSON float
    annotation `at`, or a `delta.release_runtime_claim` that is neither a boolean nor null, as
    12.0.0's decoders and core's status reader do (#298). The Mission is answered with
    `LEDGER_UNPARSEABLE`. Before, the service coerced or ignored these values and served it. A
    transition's non-string `wp_id` was already refused.
  - `conformance/manifest.json` and `StatusReducer.PORTED_EVENTS_VERSION` move from `11.5.0` to
    `12.0.0`, so the release gate accepts a tag cut against the 12.0.0 package. `reduce_parsed` is
    unchanged between the two versions.
  - The goldens are regenerated with core's golden generator, run on core with 12.0.0 and the
    #298 reader rules. Every existing golden is byte-identical. Three new fixtures pin the rules:
    `malformed-rows/non-string-annotation-wp-id`, `malformed-rows/non-boolean-release-claim` and
    `malformed-rows/float-annotation-at`.
