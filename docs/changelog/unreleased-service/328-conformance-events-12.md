---
section: Changed
---

- **The Mission Status API's conformance artifacts name `spec-kitty-events` 12.0.0**
  ([#328](https://github.com/open-kitty/spec-kitty-events/issues/328)). `conformance/manifest.json`
  and `StatusReducer.PORTED_EVENTS_VERSION` said `11.5.0`, so the release gate refused a
  `service-v*` tag cut against the 12.0.0 package, and core's conformance gate failed against a
  12.0.0 install.
  - The manifest is regenerated under 12.0.0 with core's golden generator. Every golden is
    byte-identical; only `specKittyEventsVersion` moved.
  - Port review: `reduce_parsed` and its fold are unchanged between 11.5.0 and 12.0.0. The 12.0.0
    decoders refuse float and non-string scalars (#298), but the service's oracle, core's ledger
    reader, decodes rows with core's own models and not with those decoders. The ledger codec
    therefore keeps reading what the oracle reads. Every recorded ledger-line shape gets the same
    verdict from core's reader under 11.5.0 and 12.0.0.
